# Reading Hits, Aggregations, Highlights, and Paginated Results

The Elasticsearch Java API Client returns search results via `SearchResponse<TDocument>`. From this response, an application can read the list of documents in `hits`, the total result count, relevance scores, aggregations, highlight fragments, and pagination data. Reading these sections properly lets backend APIs return accurate data to the UI without loading excessive documents or misinterpreting result counts.

A single search request can both retrieve documents and compute aggregations. However, when only summary statistics are needed, set `size(0)` to avoid fetching unnecessary hits. For pagination, `from/size` fits early pages; when deep traversal is required or data changes continuously, use `search_after` together with Point in Time (PIT).

## 1. SearchResponse Structure

With the Java API Client, a typical search request looks like:

```java
SearchResponse<Product> response = client.search(s -> s
        .index("products")
        .query(q -> q.match(m -> m
            .field("name")
            .query("wireless keyboard")
        )),
    Product.class
);
```

`Product` is a POJO or record defined by the application to map `_source`. The response contains several groups of information:

| Component | Meaning |
|---|---|
| `response.hits()` | List of hits and total result count metadata |
| `response.hits().hits()` | Actual documents returned for the current page |
| `response.hits().total()` | Total matching documents, if the request asked Elasticsearch to track totals |
| `response.aggregations()` | Named aggregation results requested |
| `response.timedOut()` | Indicates whether the search exceeded its timeout |
| `response.shards()` | Successful/failed shard statistics |
| `response.took()` | Time Elasticsearch spent processing the request, in milliseconds |

Reading `hits` does not mean every matching document has been returned. The response contains only up to `size` hits; the remainder must be retrieved via pagination. Total hits and aggregations may also be computed under different limits.

## 2. Reading Hits and `_source`

Each `Hit<TDocument>` provides metadata and the deserialized document:

```java
import co.elastic.clients.elasticsearch.core.SearchResponse;
import co.elastic.clients.elasticsearch.core.search.Hit;

SearchResponse<Product> response = client.search(s -> s
        .index("products")
        .size(20)
        .query(q -> q.match(m -> m
            .field("name")
            .query("wireless keyboard")
        )),
    Product.class
);

for (Hit<Product> hit : response.hits().hits()) {
    System.out.println("id=" + hit.id());
    System.out.println("score=" + hit.score());
    System.out.println("source=" + hit.source());
}
```

Commonly used properties:

| Property | Meaning |
|---|---|
| `hit.id()` | Document ID (`_id`) |
| `hit.index()` | Index containing the document |
| `hit.score()` | Relevance score `_score`, which may lack meaningful values on non-scoring queries |
| `hit.source()` | `_source` document deserialized into `Product` |
| `hit.sort()` | Sort values for the hit, needed for `search_after` |
| `hit.highlight()` | Map of field name to list of highlight fragments |
| `hit.fields()` | Values returned via `fields` or doc values when requested |

`_source` may be disabled in the mapping or restricted by the request, so never assume `hit.source()` is always non-`null`. When the application needs only specific fields, use source filtering to reduce payload size:

```java
SearchResponse<Product> response = client.search(s -> s
        .index("products")
        .size(20)
        .source(src -> src
            .filter(f -> f
                .includes("name", "price", "category")
                .excludes("internal_notes")
            )
        )
        .query(q -> q.matchAll(m -> m)),
    Product.class
);
```

Source filtering shrinks the `_source` returned to the client, but does not replace mappings or field-level security. If the application handles sensitive fields, control access permissions and data design directly in Elasticsearch.

## 3. Reading Total Hits and Exactness Relation

`response.hits().total()` provides the count of matching documents. For example:

```java
var totalHits = response.hits().total();

if (totalHits != null) {
    System.out.println("Total: " + totalHits.value());
    System.out.println("Relation: " + totalHits.relation());
}
```

The `relation` field indicates whether the total is exact or a lower bound:

- `eq`: the count is exact.
- `gte`: the count is at least the returned value; Elasticsearch may stop exact counting past a configured threshold.

By default, Elasticsearch caps total hit counting work to reduce overhead. If the UI requires an exact count, request `track_total_hits`:

```java
SearchResponse<Product> response = client.search(s -> s
        .index("products")
        .trackTotalHits(t -> t.enabled(true))
        .query(q -> q.matchAll(m -> m)),
    Product.class
);
```

Counting exact totals over large datasets can consume more resources. Enable it only when business requirements truly need an exact figure; for typical pagination UIs, a lower-bound total is often sufficient.

If a request disables total hit tracking, `total()` may be absent. Applications should handle `null` rather than calling `.value()` unconditionally.

## 4. Reading Relevance Scores and Result Ordering

For scoring queries such as `match`, Elasticsearch computes `_score` to rank hits. The Java client reads the score via `hit.score()`:

```java
for (Hit<Product> hit : response.hits().hits()) {
    Double score = hit.score();
    if (score != null) {
        System.out.printf("%s -> %.3f%n", hit.id(), score);
    }
}
```

Do not interpret `_score` as a probability or match percentage. Scores are relative to the specific query, analyzer, dataset, and participating shards. Two different queries can produce completely different score scales.

For filter-only queries or queries without relevance scoring, `score` may be `null`, `0`, or carry no ranking meaning. If business logic needs stable ordering by timestamp, price, or product code, declare `sort` instead of relying on `_score`.

## 5. Aggregations: Computing Over Result Sets

Aggregations group and compute statistics over data without pulling every document into Java. One request can define multiple named aggregations; the response returns `Map<String, Aggregate>`.

Example counting products by category and calculating average price:

```java
SearchResponse<Product> response = client.search(s -> s
        .index("products")
        .size(0)
        .aggregations("by_category", a -> a
            .terms(t -> t
                .field("category.keyword")
                .size(10)
            )
        )
        .aggregations("average_price", a -> a
            .avg(v -> v.field("price"))
        ),
    Product.class
);
```

`size(0)` requests zero hits because this example only needs aggregation results. Reading the results:

```java
import co.elastic.clients.elasticsearch._types.aggregations.StringTermsAggregate;
import co.elastic.clients.elasticsearch._types.aggregations.StringTermsBucket;

StringTermsAggregate categories = response.aggregations()
    .get("by_category")
    .sterms();

for (StringTermsBucket bucket : categories.buckets().array()) {
    String category = bucket.key().stringValue();
    long count = bucket.docCount();
    System.out.printf("%s: %d%n", category, count);
}

double averagePrice = response.aggregations()
    .get("average_price")
    .avg()
    .value();
```

In the example, `sterms()` reads a terms aggregation over a keyword field; `avg()` reads a metric aggregation. The aggregate accessor must match the declared aggregation type. If the aggregation name is wrong or the variant type does not match, accessing it will fail.

### Terms aggregation and bucket limits

Terms aggregations return buckets for the most frequent values of a field. `size(10)` only asks for up to the top 10 buckets; it does not mean every category value is returned.

```java
.aggregations("by_status", a -> a
    .terms(t -> t.field("status.keyword").size(20))
)
```

Buckets are selected by default based on document count. For terms aggregations distributed across multiple shards, top buckets can be affected by `shard_size` and distributed approximation error. If exact results are needed across all high-cardinality values, consider a `composite` aggregation paginated with `after_key` instead of raising `size` too high.

### Combining filters and aggregations

Aggregations run by default over the document set remaining after the search query/filter is applied. For example, aggregating only active products:

```java
SearchResponse<Product> response = client.search(s -> s
        .index("products")
        .size(0)
        .query(q -> q.term(t -> t
            .field("status")
            .value("ACTIVE")
        ))
        .aggregations("by_category", a -> a
            .terms(t -> t.field("category.keyword").size(10))
        ),
    Product.class
);
```

If you need multiple statistics over different subsets within the same query, use `filter` aggregations or `filters` (named filters). Distinguish query-level filters (filtering both hits and aggregations) from aggregation-level filters (filtering only a specific aggregation).

## 6. Highlighting: Reading Matched Text Fragments

Highlighting returns snippets of text fields containing matches for the query. It is useful on search results pages to emphasize phrases entered by users.

Example requesting highlights on the `description` field:

```java
SearchResponse<Product> response = client.search(s -> s
        .index("products")
        .size(10)
        .query(q -> q.match(m -> m
            .field("description")
            .query("wireless keyboard")
        ))
        .highlight(h -> h
            .preTags("<mark>")
            .postTags("</mark>")
            .fields("description", f -> f
                .numberOfFragments(3)
                .fragmentSize(120)
            )
        ),
    Product.class
);
```

Reading fragments from each hit:

```java
for (Hit<Product> hit : response.hits().hits()) {
    Map<String, List<String>> highlight = hit.highlight();
    List<String> fragments = highlight == null
        ? List.of()
        : highlight.getOrDefault("description", List.of());

    for (String fragment : fragments) {
        System.out.println(fragment);
    }
}
```

Highlights are separate hit metadata and do not modify `_source` or stored content. A field has no fragments if there is no match, highlighting was not requested for it, or the highlighter could not produce fragments under the configuration.

### Common highlight options

| Option | Meaning |
|---|---|
| `preTags` | String inserted before matched text |
| `postTags` | String inserted after matched text |
| `numberOfFragments` | Maximum number of fragments per field |
| `fragmentSize` | Target character length of each fragment |
| `fields` | Fields to highlight |

Highlighters are usually used on `text` fields. If data is stored across multi-fields, choose the subfield containing the analyzed text content. Highlighting can be CPU- and memory-intensive, especially across many fields or large documents; enable it only for fields that are actually displayed.

**UI security note:** fragments may contain user-supplied content. When rendering HTML, escape untrusted text and allow only controlled highlight markup. Never assume fragment strings are safe HTML.

## 7. Basic Pagination with `from` and `size`

For early pages, `from` and `size` provide straightforward pagination:

```java
int page = 2;
int pageSize = 20;
int from = page * pageSize;

SearchResponse<Product> response = client.search(s -> s
        .index("products")
        .from(from)
        .size(pageSize)
        .sort(sort -> sort.field(f -> f
            .field("created_at")
            .order(SortOrder.Desc)
        ))
        .sort(sort -> sort.field(f -> f
            .field("product_id")
            .order(SortOrder.Asc)
        )),
    Product.class
);
```

In the example, `page` is zero-based. `created_at` defines the primary order; `product_id` acts as a unique tie-breaker to stabilize ordering when multiple documents share the same timestamp.

`from/size` suits shallow pagination, such as page 1 through the first few pages. Elasticsearch enforces a default `index.max_result_window` limit (typically 10,000) on `from + size`. Raising this limit too high forces each shard to retain and sort large intermediate result sets, consuming heap and CPU.

Do not raise `max_result_window` just to support a "last page" button over millions of documents. For deep pagination, use `search_after` and PIT.

## 8. Deep Pagination with `search_after`

`search_after` uses the sort values of the last hit from the previous page as the starting point for the next page. Subsequent requests must keep the exact same query and sort to continue in the same order.

First page example:

```java
SearchResponse<Product> firstPage = client.search(s -> s
        .index("products")
        .size(100)
        .query(q -> q.matchAll(m -> m))
        .sort(sort -> sort.field(f -> f
            .field("created_at")
            .order(SortOrder.Asc)
        ))
        .sort(sort -> sort.field(f -> f
            .field("product_id")
            .order(SortOrder.Asc)
        )),
    Product.class
);

List<Hit<Product>> hits = firstPage.hits().hits();
if (!hits.isEmpty()) {
    List<FieldValue> searchAfter = hits.get(hits.size() - 1).sort();
    // Pass searchAfter into the next request.
}
```

Next request:

```java
SearchResponse<Product> nextPage = client.search(s -> s
        .index("products")
        .size(100)
        .query(q -> q.matchAll(m -> m))
        .sort(sort -> sort.field(f -> f
            .field("created_at")
            .order(SortOrder.Asc)
        ))
        .sort(sort -> sort.field(f -> f
            .field("product_id")
            .order(SortOrder.Asc)
        ))
        .searchAfter(searchAfter),
    Product.class
);
```

`searchAfter` must come from `hit.sort()` of the last hit on the previous page. Do not synthesize sort values manually and do not alter the query or sort between pages.

### Why is a stable sort required?

If multiple documents share the same sort values, their relative order can shift. A unique tie-breaker field such as `product_id` distinguishes documents. Fields used for sorting should have appropriate types with doc values enabled; do not sort on an analyzed `text` field without a `keyword` subfield.

`search_after` does not create a consistent data snapshot. If the index changes between requests, new documents or updated sort values can cause results to be skipped or duplicated. When traversal needs a consistent view of data, combine `search_after` with Point in Time.

## 9. Using Point in Time (PIT) with `search_after`

PIT preserves a consistent point-in-time view of an index for a specified duration. Combining PIT and `search_after` fits exports, batch processing, or UIs scrolling deeply through many pages while the index continues receiving writes.

Opening a PIT:

```java
var pitResponse = client.openPointInTime(o -> o
    .index("products")
    .keepAlive(t -> t.time("2m"))
);

String pitId = pitResponse.id();
```

Once a PIT is open, search requests specify the PIT instead of the index name while keeping the same query and sort:

```java
SearchResponse<Product> page = client.search(s -> s
        .pit(p -> p
            .id(pitId)
            .keepAlive(t -> t.time("2m"))
        )
        .size(100)
        .query(q -> q.matchAll(m -> m))
        .sort(sort -> sort.field(f -> f
            .field("created_at")
            .order(SortOrder.Asc)
        ))
        .sort(sort -> sort.field(f -> f
            .field("product_id")
            .order(SortOrder.Asc)
        )),
    Product.class
);
```

Example iterating over multiple pages with `SearchRequest.Builder`:

```java
import co.elastic.clients.elasticsearch.core.SearchRequest;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import co.elastic.clients.elasticsearch.core.search.Hit;
import co.elastic.clients.elasticsearch._types.FieldValue;
import co.elastic.clients.elasticsearch._types.SortOrder;

String currentPitId = pitId;
List<FieldValue> searchAfter = null;

try {
    while (true) {
        final String requestPitId = currentPitId;

        SearchRequest.Builder request = new SearchRequest.Builder()
            .pit(p -> p
                .id(requestPitId)
                .keepAlive(t -> t.time("2m"))
            )
            .size(100)
            .query(q -> q.matchAll(m -> m))
            .sort(sort -> sort.field(f -> f
                .field("created_at")
                .order(SortOrder.Asc)
            ))
            .sort(sort -> sort.field(f -> f
                .field("product_id")
                .order(SortOrder.Asc)
            ));

        if (searchAfter != null) {
            request.searchAfter(searchAfter);
        }

        SearchResponse<Product> response = client.search(
            request.build(), Product.class
        );

        if (response.pitId() != null) {
            currentPitId = response.pitId();
        }

        List<Hit<Product>> pageHits = response.hits().hits();
        if (pageHits.isEmpty()) {
            break;
        }

        for (Hit<Product> hit : pageHits) {
            process(hit.source());
        }

        searchAfter = pageHits.get(pageHits.size() - 1).sort();
    }
} finally {
    final String pitIdToClose = currentPitId;
    client.closePointInTime(c -> c.id(pitIdToClose));
}
```

The code illustrates the loop; `Product` and `process(...)` are application types/methods. In production implementations, enforce timeouts and batch duration limits, handle errors if the PIT expires, and resume only using a saved `searchAfter` paired with its corresponding PIT.

Key reminders:

- Each request can extend `keep_alive`; pick a duration long enough to cover pauses between pages without holding the PIT longer than necessary.
- Use the updated PIT ID returned in the search response if provided.
- Close the PIT with `closePointInTime` when finished or when the batch is cancelled.
- PIT consumes resources by retaining segments needed for the consistent view; do not open too many PITs or hold them too long.
- With PIT, Elasticsearch automatically adds an internal `_shard_doc` tie-breaker; still keep explicit business sort keys so result ordering stays predictable.

## 10. Combining Hits, Aggregations, and Highlights in One Response

A product search page may need hits for display, total counts for pagination, aggregations for category filters, and highlights for keyword emphasis:

```java
SearchResponse<Product> response = client.search(s -> s
        .index("products")
        .from(0)
        .size(10)
        .trackTotalHits(t -> t.enabled(true))
        .query(q -> q.match(m -> m
            .field("description")
            .query("wireless keyboard")
        ))
        .sort(sort -> sort.score(sc -> sc.order(SortOrder.Desc)))
        .highlight(h -> h
            .preTags("<mark>")
            .postTags("</mark>")
            .fields("description", f -> f
                .numberOfFragments(2)
                .fragmentSize(150)
            )
        )
        .aggregations("categories", a -> a
            .terms(t -> t.field("category.keyword").size(10))
        ),
    Product.class
);
```

Reading each section:

```java
// 1. Hits
for (Hit<Product> hit : response.hits().hits()) {
    Product product = hit.source();
    Map<String, List<String>> highlight = hit.highlight();
    List<String> fragments = highlight == null
        ? List.of()
        : highlight.getOrDefault("description", List.of());
    renderProduct(product, fragments);
}

// 2. Total hits
var total = response.hits().total();
if (total != null) {
    showTotal(total.value(), total.relation());
}

// 3. Category buckets
var categoryAgg = response.aggregations().get("categories").sterms();
for (var bucket : categoryAgg.buckets().array()) {
    showCategory(bucket.key().stringValue(), bucket.docCount());
}
```

`renderProduct`, `showTotal`, and `showCategory` are application UI helpers. The example shows how a single response can drive multiple UI elements without separate requests. However, if aggregations are heavy or statistics change infrequently, consider splitting or caching aggregation requests to cut cost whenever users flip pages.

## 11. Checking Partial Results and Shard Errors

Do not read `hits` and ignore the request status. A search can time out or fail on some shards while still returning partial results.

```java
if (response.timedOut()) {
    logger.warn("Elasticsearch search timed out");
}

if (response.shards() != null && response.shards().failed() > 0) {
    logger.error("Search failed on {} shards", response.shards().failed());
}
```

If business requirements cannot tolerate missing shards, disable partial search results on the request:

```java
SearchResponse<Product> response = client.search(s -> s
        .index("products")
        .allowPartialSearchResults(false)
        .query(q -> q.matchAll(m -> m)),
    Product.class
);
```

With partial results disabled, the request fails if any required shard is unavailable. Choose behavior according to the use case: exploratory dashboards may accept partial results with a warning banner; financial reports or integrity checks may require complete data.

## 12. Optimizing Payloads and Query Costs

Practices that help the Java client and Elasticsearch process results efficiently:

- Choose `size` just large enough for the UI; avoid returning hundreds or thousands of documents when displaying one page.
- Use source filtering or `fields` to limit returned data.
- Set `size(0)` when only aggregations are needed.
- Request highlights only for fields actually shown, and cap fragment counts.
- Enable exact total hits only when exact numbers are required.
- Use `from/size` for shallow pagination; use PIT + `search_after` for deep traversal.
- Use stable sorting on fields with appropriate doc values.
- Avoid running unnecessary high-cardinality aggregations on every request.
- Enforce timeouts and concurrency bounds in the application layer.
- Monitor response size, `took`, shard failures, timeouts, and client-side latency.

Returning excessive `_source` puts pressure on application heap, GC, and network. Raising `size` also increases top-hit collection work on shards and the coordinating node. Measure actual response size and latency rather than looking only at document counts.

## 13. Common Errors When Reading Responses

| Symptom | Possible cause | Resolution |
|---|---|---|
| `hit.source()` is `null` | `_source` disabled or request excluded source | Check mapping and source filtering; use `fields` if appropriate |
| Total does not match actual document count | `relation` is `gte`, total tracking capped or disabled | Check `total.relation`; enable exact tracking when required |
| Missing highlights | Field did not match query, highlighting unconfigured, or incompatible field | Check field mapping, query, and highlight config |
| Highlight fragment contains unexpected HTML | Source content contains markup or untrusted characters | Escape content before rendering; allow only controlled tags |
| Aggregation cannot be read via `sterms()` | Reading wrong aggregate variant or aggregation name | Check the declared aggregation name and type |
| Terms aggregation missing categories | `size` limits bucket count or shard top-term distribution | Adjust `size`/`shard_size` or use composite aggregation |
| Deep page rejected | `from + size` exceeds `index.max_result_window` | Switch to `search_after` and PIT |
| Duplicate or skipped hits during pagination | Unstable sort or data mutated between requests | Add a unique tie-breaker and use PIT |
| Search response has results but missing data | Timeout or shard failure | Check `timedOut`, `_shards.failed`, and consider disabling partial results |

## 14. Implementation Checklist

- [ ] Use `SearchResponse<T>` with a document class matching the mapping.
- [ ] Check `hit.id()`, `hit.score()`, `hit.source()`, and nullability.
- [ ] Check `hits.total()` and `relation` before displaying total counts.
- [ ] Name aggregations clearly and read the matching union variant.
- [ ] Use `size(0)` when only statistics are needed.
- [ ] Highlight only necessary text fields and escape fragments when rendering HTML.
- [ ] Use `from/size` for initial pages; never raise the result window arbitrarily.
- [ ] Use `search_after` with a stable sort for deep pagination.
- [ ] Use PIT when traversing consistently over changing data.
- [ ] Close PITs when finished and handle errors/timeouts within the PIT lifecycle.
- [ ] Check `timedOut` and failed shard count before treating results as complete.
- [ ] Bound payload size, aggregations, highlights, and total tracking according to needs.

The Java API Client lets applications read hits, aggregations, highlights, and pagination from a single typed API. Check total hit relations, read matching aggregation types, render highlights safely, and choose pagination mechanisms based on depth. For large or continuously changing datasets, PIT combined with `search_after` provides stable traversal and avoids the high cost of deep `from/size`.
