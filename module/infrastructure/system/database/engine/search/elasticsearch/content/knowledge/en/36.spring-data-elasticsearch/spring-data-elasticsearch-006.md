# SearchHit, SearchPage, Aggregations, and Result Metadata

## 1. Objectives and scope

In the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, a search response does not contain only a list of documents. Applications may also need to know which index a document came from, its ID and routing, what score it received, what values it was sorted by, which text fragments were highlighted, whether total hits are exact or a lower bound, execution duration, shard statistics, and accompanying aggregations.

Spring Data Elasticsearch wraps this information through the following result types:

- `SearchHit<T>`: metadata attached to a single document.
- `SearchHits<T>`: the collection of hits and shared metadata for a search execution.
- `SearchPage<T>`: a `Page` containing `SearchHit<T>`, commonly used in repository paging.
- `SearchHitsIterator<T>` and `SearchScrollHits<T>`: result types for streaming or scrolling.
- `AggregationsContainer<?>`: aggregation container provided by the client implementation.

This lesson focuses on reading and using this metadata in `ElasticsearchOperations`, repositories, and `NativeQuery`; building `terms`/metric/date histogram aggregations; and choosing appropriate pagination.

After this lesson, learners will be able to:

1. Explain the relationship between `SearchHit`, `SearchHits`, and `SearchPage`.
2. Read document content along with ID, index, routing, score, sort values, highlights, inner hits, and explanation.
3. Read total hits, total hits relation, max score, execution duration, suggest, PIT ID, and shard statistics.
4. Write repository methods returning `SearchHits<T>` or `SearchPage<T>`.
5. Use `NativeQuery` to combine queries, `Pageable`, sorting, and aggregations.
6. Read aggregation results via `ElasticsearchAggregations` and `ElasticsearchAggregation`.
7. Distinguish bucket aggregations from metric aggregations and understand `terms` aggregation limits.
8. Use `search_after` with sort values and Point in Time (PIT) for deep pagination.
9. Choose between page/offset, `search_after`, scroll, and streaming by use case.
10. Avoid common mistakes when transforming search results into DTOs/API responses.

API examples in this lesson are based on Spring Data Elasticsearch 6.2.0 and the Elasticsearch Java API Client integrated with that version. When using another version, cross-reference the corresponding API Javadoc; do not mix classes from legacy clients with the current `client.elc`.

## 2. Data model used in examples

### 2.1. Product document

We use the `products` index with fields for searching, filtering, sorting, and aggregations:

```http
PUT /products
{
  "mappings": {
    "properties": {
      "sku": {
        "type": "keyword"
      },
      "name": {
        "type": "text",
        "fields": {
          "keyword": {
            "type": "keyword"
          }
        }
      },
      "description": {
        "type": "text"
      },
      "category": {
        "type": "keyword"
      },
      "brand": {
        "type": "keyword"
      },
      "price": {
        "type": "double"
      },
      "status": {
        "type": "keyword"
      },
      "created_at": {
        "type": "date"
      }
    }
  }
}
```

Mappings must pick the right data types:

- `name` and `description` are `text` for full-text search.
- `name.keyword`, `category`, `brand`, `status` are `keyword` for exact matches, sorting, and `terms` aggregations.
- `price` is numeric for `sum`/`avg`/`stats`.
- `created_at` is `date` for sorting and `date_histogram`.

`terms` aggregations on `text` are generally unsuitable because fielddata is disabled by default. For `category`/`brand`, use `keyword`.

### 2.2. Java Entity

```java
import java.time.Instant;
import org.springframework.data.annotation.Id;
import org.springframework.data.elasticsearch.annotations.Document;
import org.springframework.data.elasticsearch.annotations.Field;
import org.springframework.data.elasticsearch.annotations.FieldType;
import org.springframework.data.elasticsearch.annotations.InnerField;
import org.springframework.data.elasticsearch.annotations.MultiField;

@Document(indexName = "products")
public class Product {
    @Id
    private String id;

    @Field(type = FieldType.Keyword)
    private String sku;

    @MultiField(
        mainField = @Field(type = FieldType.Text),
        otherFields = {
            @InnerField(suffix = "keyword", type = FieldType.Keyword)
        }
    )
    private String name;

    @Field(type = FieldType.Text)
    private String description;

    @Field(type = FieldType.Keyword)
    private String category;

    @Field(type = FieldType.Keyword)
    private String brand;

    @Field(type = FieldType.Double)
    private Double price;

    @Field(type = FieldType.Keyword)
    private String status;

    @Field(name = "created_at", type = FieldType.Date)
    private Instant createdAt;

    // Constructors, getters and setters omitted.
}
```

To have the `name.keyword` multi-field, declare the mapping via an index template or multi-field annotations supported by your Spring Data version. The abbreviated example above illustrates entity fields; the actual mapping in Elasticsearch determines whether aggregations/sorting can execute.

## 3. Search result structure

### 3.1. Relationship between the three main types

```mermaid
flowchart TD
    A["Search response"] --> B["SearchHits<T>"]
    B --> C["SearchHit<T> #1"]
    B --> D["SearchHit<T> #2"]
    B --> E["SearchHit<T> ..."]
    B --> F["Shared metadata"]
    F --> F1["totalHits + relation"]
    F --> F2["maxScore + executionDuration"]
    F --> F3["aggregations + suggest"]
    F --> F4["PIT ID + shard statistics"]
    G["SearchPage<T>"] --> H["Page<SearchHit<T>>"]
    G --> B
```

A `SearchHit<T>` describes one result. `SearchHits<T>` holds the set of hits and metadata for the entire search. `SearchPage<T>` adds Spring Data Commons' `Page` interface to access page number, page size, sort, total elements, and page navigation; it also provides `getSearchHits()` to access the underlying search metadata.

Do not equate `SearchHits<T>` with `List<T>`:

- `List<T>` holds only entity content.
- `List<SearchHit<T>>` holds per-document metadata.
- `SearchHits<T>` holds both the `SearchHit<T>` list and search-level metadata.
- `SearchPage<T>` holds paging information alongside `SearchHits<T>`.

If `SearchHits<T>` is converted into `List<T>` too early, the application loses scores, highlights, sort values, and details needed to explain results or fetch the next page.

### 3.2. SearchHit<T>: per-document metadata

`SearchHit<T>` provides important information:

| Method | Meaning | Use case |
| --- | --- | --- |
| `getContent()` | Entity mapped to type `T` | Return product data to the business layer. |
| `getId()` | Elasticsearch document ID | Detail links or document operations. |
| `getIndex()` | Index containing the document | Searching across aliases/multi-index wildcards. |
| `getRouting()` | Routing value if present | Debugging or building tenant-scoped links/operations. |
| `getScore()` | Relevance score of the hit | Displaying/investigating ranking when query computes scores. |
| `getSortValues()` | Sort values of the hit | Cursor for `search_after`. |
| `getHighlightFields()` | Map of field -> list of highlighted snippets | Displaying snippets on search pages. |
| `getInnerHits()` | Nested/inner hits by name | Displaying matching child elements inside parent documents. |
| `getNestedMetaData()` | Nested hit position metadata | Identifying nested path/offset. |
| `getExplanation()` | Explanation if requested | Debugging why a document received its score. |
| `getMatchedQueries()` | Matched named queries and scores | Rendering labels/badges by matched query clauses. |

Example reading metadata:

```java
SearchHits<Product> searchHits = operations.search(query, Product.class);

for (SearchHit<Product> hit : searchHits) {
    Product product = hit.getContent();

    System.out.println("id       = " + hit.getId());
    System.out.println("index    = " + hit.getIndex());
    System.out.println("routing  = " + hit.getRouting());
    System.out.println("score    = " + hit.getScore());
    System.out.println("product  = " + product.getName());
    System.out.println("sort     = " + hit.getSortValues());

    List<String> snippets = hit.getHighlightField("description");
    snippets.forEach(snippet -> System.out.println("highlight = " + snippet));
}
```

`getHighlightField("description")` returns an empty list when the field has no highlights; it can be used directly without null checks. `getExplanation()` can be null if the query does not enable `explain`. `getRouting()` and `getNestedMetaData()` may also be absent.

`getScore()` does not always carry ranking meaning. If a query only filters or results are sorted by a field, score may not be useful depending on the request. Do not treat scores as probabilities.

### 3.3. SearchHits<T>: shared search metadata

`SearchHits<T>` provides:

| Method | Meaning |
| --- | --- |
| `getSearchHits()` / `getSearchHit(index)` | List of hits or a hit by position. |
| `getTotalHits()` | Total matching documents according to configured tracking. |
| `getTotalHitsRelation()` | Indicates whether total hits are exact or only a lower bound. |
| `getMaxScore()` | Highest score among results. |
| `getExecutionDuration()` | Search execution duration returned by Elasticsearch. |
| `getAggregations()` / `hasAggregations()` | Aggregation results if requested. |
| `getSuggest()` / `hasSuggest()` | Suggest response if the request includes suggest. |
| `getPointInTimeId()` | Updated PIT ID returned during PIT searches. |
| `getSearchShardStatistics()` | Search shard statistics if present. |

Example:

```java
System.out.println("total hits = " + searchHits.getTotalHits());
System.out.println("relation   = " + searchHits.getTotalHitsRelation());
System.out.println("max score  = " + searchHits.getMaxScore());
System.out.println("duration   = " + searchHits.getExecutionDuration());
System.out.println("has aggs   = " + searchHits.hasAggregations());
System.out.println("has suggest= " + searchHits.hasSuggest());
System.out.println("shards     = " + searchHits.getSearchShardStatistics());
```

### 3.4. Total hits relation: exact vs lower bound

`getTotalHits()` must be read alongside `getTotalHitsRelation()`:

- `EQUAL_TO`: Elasticsearch counted the exact total number of hits.
- `GREATER_THAN_OR_EQUAL_TO`: the returned number is a lower bound; the true total may be higher.
- `OFF`: total hits tracking is disabled; the total hits value should not be used as a complete figure.

Counting all hits can be resource-intensive. If a query sets a `track_total_hits_up_to` limit, Elasticsearch may stop counting past the threshold. In that case, the UI must not say "exact N results" when relation is `GREATER_THAN_OR_EQUAL_TO`; display "N+ results" or an appropriate message instead.

If business requirements demand an exact number, configure tracking accordingly and accept the cost. Do not demand exact totals by default for every search page.

### 3.5. Execution duration and shard statistics

`getExecutionDuration()` reflects execution time reported by Elasticsearch, not the total time a user waits in the browser. It does not replace application-measured latency, which also includes network, queuing, serialization, and post-search processing.

`getSearchShardStatistics()` helps observe participating/successful/failed shard counts and shard errors if any. When results are missing or unstable, inspect shard failures rather than looking only at hit counts. Shard metadata may be null depending on execution path/response.

## 4. Querying with repositories and ElasticsearchOperations

### 4.1. Repositories returning SearchHits

Repository methods can return `SearchHits<T>`, `List<SearchHit<T>>`, or `Stream<SearchHit<T>>` when per-document metadata is needed:

```java
import org.springframework.data.elasticsearch.repository.ElasticsearchRepository;
import org.springframework.data.elasticsearch.core.SearchHits;
import org.springframework.data.elasticsearch.annotations.Highlight;
import org.springframework.data.elasticsearch.annotations.HighlightField;

public interface ProductRepository
        extends ElasticsearchRepository<Product, String> {

    SearchHits<Product> findByStatus(String status);

    @Highlight(fields = {
        @HighlightField(name = "description")
    })
    SearchHits<Product> findByNameOrDescription(String name, String description);
}
```

Example calling the repository:

```java
SearchHits<Product> hits = productRepository.findByStatus("published");

for (SearchHit<Product> hit : hits) {
    Product product = hit.getContent();
    System.out.printf(
        "id=%s score=%f name=%s%n",
        hit.getId(),
        hit.getScore(),
        product.getName()
    );
}
```

If returning only `List<Product>`, the application loses `SearchHit` metadata. Choose the return type based on caller needs; do not carry metadata unnecessarily if the use case only needs entities.

### 4.2. Repositories returning SearchPage

When pagination following the Spring Data `Page` model is needed while preserving search metadata:

```java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.elasticsearch.core.SearchPage;

public interface ProductRepository
        extends ElasticsearchRepository<Product, String> {

    SearchPage<Product> findByStatus(String status, Pageable pageable);
}

Pageable pageable = PageRequest.of(0, 20);
SearchPage<Product> page =
    productRepository.findByStatus("published", pageable);

System.out.println("page number = " + page.getNumber());
System.out.println("page size   = " + page.getSize());
System.out.println("total pages = " + page.getTotalPages());
System.out.println("total items = " + page.getTotalElements());

SearchHits<Product> searchMetadata = page.getSearchHits();
System.out.println("max score   = " + searchMetadata.getMaxScore());
System.out.println("total rel.  = " + searchMetadata.getTotalHitsRelation());

for (SearchHit<Product> hit : page.getContent()) {
    System.out.println(hit.getId() + " " + hit.getContent().getName());
}
```

`SearchPage<T>` is parameterized by entity type `T`, yet the `Page` content is `SearchHit<T>`. Therefore, loops receive `SearchHit<Product>`, not `Product`. Call `getSearchHits()` to access search-level metadata like aggregations and execution duration.

### 4.3. Using ElasticsearchOperations with CriteriaQuery

`CriteriaQuery` fits simple conditions expressible with `Criteria`:

```java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.elasticsearch.core.ElasticsearchOperations;
import org.springframework.data.elasticsearch.core.SearchHits;
import org.springframework.data.elasticsearch.core.mapping.IndexCoordinates;
import org.springframework.data.elasticsearch.core.query.Criteria;
import org.springframework.data.elasticsearch.core.query.CriteriaQuery;
import org.springframework.data.elasticsearch.core.query.Query;

Criteria criteria = new Criteria("status").is("published")
    .and("price").lessThanEqual(500.0);

Query query = new CriteriaQuery(criteria);
query.setPageable(PageRequest.of(0, 20));

SearchHits<Product> hits = operations.search(
    query,
    Product.class,
    IndexCoordinates.of("products")
);
```

The Criteria API expresses conditions by property and Spring Data translates them into Elasticsearch queries. Remember that `Criteria` AND/OR translate to `bool` `must`/`should`; verify semantics when combining multiple sub-criteria.

### 4.4. When to use NativeQuery?

`NativeQuery` is the choice for complex queries or when direct use of Elasticsearch Java API Client query/aggregation builders is needed. Examples:

- Multi-branch `bool` queries, `nested` queries, or `function_score`.
- `terms`/`date_histogram`/metric aggregations.
- Highlights, rescore, field collapse, or search extensions.
- `search_after` and Point in Time.

`StringQuery` takes Query DSL as a JSON string, useful when a JSON query already exists, though less type-safe than `NativeQuery`. `CriteriaQuery` is readable for simple conditions. Do not force `NativeQuery` for every query.

## 5. Advanced per-hit metadata

### 5.1. Highlight fields

Highlighting returns text snippets marked up by Elasticsearch based on the query. Using repository annotations:

```java
@Highlight(fields = {
    @HighlightField(name = "name"),
    @HighlightField(name = "description")
})
SearchHits<Product> findByNameOrDescription(String name, String description);
```

Reading highlights:

```java
for (SearchHit<Product> hit : hits) {
    List<String> nameSnippets = hit.getHighlightField("name");
    List<String> descriptionSnippets = hit.getHighlightField("description");

    nameSnippets.forEach(System.out::println);
    descriptionSnippets.forEach(System.out::println);
}
```

Highlights are display metadata, not modified source data. Do not write highlight snippets back into the document. Default marker tags may need frontend-aligned configuration; if rendering HTML, escape untrusted content and only allow controlled markup.

### 5.2. Inner hits and nested metadata

When a `nested` query includes `inner_hits`, the parent `SearchHit` can contain child `SearchHits` keyed by inner hit name. Use `getInnerHits(name)` to read them. Each inner hit has its own content and metadata.

Inner hits are helpful when an order has many line items and a query matches only a few line items. The application can display the exact matched items instead of the entire array.

Do not assume every `SearchHit` has inner hits. If the query omits `inner_hits` or a document has no matching nested objects, the corresponding value may be absent.

### 5.3. Explanation and matched queries

If the query requests `explain`, `SearchHit` can provide an `Explanation`. Explanations help debug scoring, but add overhead and should not be enabled for all production requests.

Named queries can be returned in `getMatchedQueries()`. This identifies which query branches matched, such as a product matching a "popular" or "discounted" label. Name the queries in the `NativeQuery` DSL before reading this metadata.

### 5.4. Source filtering and DTOs

Source filtering reduces payload size returned over the wire:

```java
import org.springframework.data.elasticsearch.annotations.SourceFilters;

@SourceFilters(includes = {"name", "price", "category"})
SearchHits<Product> findByStatus(String status);
```

When only certain fields are included, the remaining entity properties may be null. Do not pass such entities into update requests because missing fields could overwrite existing data. For API responses, map to a DTO containing only the requested fields rather than treating a source-filtered entity as a complete document.

## 6. SearchPage and standard pagination

### 6.1. PageRequest, Sort, and SearchPage

`SearchPage` supports familiar navigation:

```java
Pageable pageable = PageRequest.of(
    0,
    20,
    Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.asc("sku")
    )
);

SearchPage<Product> firstPage =
    productRepository.findByStatus("published", pageable);

if (firstPage.hasNext()) {
    SearchPage<Product> secondPage =
        productRepository.findByStatus(
            "published",
            firstPage.nextPageable()
        );
}
```

Sort properties must be compatible with the mapping. For `text` fields, sort on a `keyword` subfield rather than directly on analyzed text. Property names in Spring Data may be translated into field names according to mappings/converters; verify field mappings when sorting fails.

### 6.2. from/size limits and deep pagination

`PageRequest` is typically translated into `from`/`size`. Elasticsearch caps the total hits accessible via this mechanism using `index.max_result_window` (commonly defaulting to 10,000). Raising the limit significantly increases memory and per-shard cost because Elasticsearch must retain candidate hits before the coordinating node merges them.

Page/offset fits:

- The first page of results and pages near the beginning.
- UIs needing to jump to a specific page number.
- Moderate datasets where counting total hits is reasonable.

For exports or scanning hundreds of thousands/millions of documents, do not raise `max_result_window` indefinitely. Use `search_after` with PIT or streaming/scroll instead.

### 6.3. Sorting must be deterministic

With offset pagination, documents indexed or deleted while a user paginates can cause duplicates or skipped items. Sorting by a non-unique field can also yield unstable ordering across search calls.

Add a unique tie-breaker, such as `createdAt` followed by `sku` or ID. For deep pagination, `search_after` requires deterministic sorting and a cursor from the last hit of the previous page.

## 7. Aggregations in Spring Data Elasticsearch

### 7.1. What are aggregations used for?

Aggregations summarize documents matching a query into buckets or metrics. Search hits answer "which documents match?", while aggregations answer "how are matching documents distributed?" or "what is the aggregated value?".

Common categories:

| Category | Examples | Result |
| --- | --- | --- |
| Bucket | `terms`, `date_histogram`, `range`, `filters` | Groups documents by values or time intervals. |
| Metric | `avg`, `sum`, `min`, `max`, `stats`, `cardinality` | Computes calculations over a field. |
| Pipeline | `derivative`, `moving_fn`, `cumulative_sum` | Computes over results of other aggregations. |

Common use cases:

- Facet counts of products by category/brand.
- Computing average/min/max price for a result set.
- Charting order counts by day or month.
- Analyzing counts by status, tenant, or region.

Aggregations are typically placed alongside a query in a single request. The query defines the input document set; the aggregation processes all matching documents. Hit page size does not restrict the documents aggregated.

### 7.2. Using NativeQuery to build aggregations

`CriteriaQuery` suits simple conditions. When aggregations are needed, `NativeQuery` lets you use the Elasticsearch Java API Client builders:

```java
import co.elastic.clients.elasticsearch._types.aggregations.Aggregation;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.elasticsearch.client.elc.NativeQuery;
import org.springframework.data.elasticsearch.core.SearchHits;

NativeQuery query = NativeQuery.builder()
    .withQuery(q -> q
        .bool(b -> b
            .filter(f -> f
                .term(t -> t.field("status").value("published"))
            )
            .must(m -> m
                .match(mm -> mm
                    .field("name")
                    .query("wireless")
                )
            )
        )
    )
    .withAggregation("by_category", Aggregation.of(a -> a
        .terms(t -> t
            .field("category")
            .size(10)
        )
    ))
    .withAggregation("average_price", Aggregation.of(a -> a
        .avg(avg -> avg.field("price"))
    ))
    .withPageable(PageRequest.of(0, 10))
    .build();

SearchHits<Product> result =
    operations.search(query, Product.class, IndexCoordinates.of("products"));
```

The query above returns up to 10 `SearchHit<Product>` items, plus `terms` buckets by `category` and the average `price`. Aggregations are not limited to the 10 displayed hits; they are computed across all documents matching the query, unless an aggregation defines its own filter.

### 7.3. Aggregation-only queries

If only metrics are needed without returning documents:

```java
NativeQuery aggregationOnly = NativeQuery.builder()
    .withQuery(q -> q
        .term(t -> t.field("status").value("published"))
    )
    .withAggregation("by_brand", Aggregation.of(a -> a
        .terms(t -> t.field("brand").size(20))
    ))
    .withAggregation("total_price", Aggregation.of(a -> a
        .sum(sum -> sum.field("price"))
    ))
    .withMaxResults(0)
    .build();

SearchHits<Product> aggregationResult =
    operations.search(aggregationOnly, Product.class);
```

Setting max results to 0 requests no search hits; aggregations are still returned in `SearchHits` metadata. This reduces payload transfer when the screen only displays charts/facets.

### 7.4. Reading the aggregation container

`SearchHits.getAggregations()` returns `AggregationsContainer<?>` and can be null if the request has no aggregations. With the current client implementation, the concrete container is `ElasticsearchAggregations`:

```java
import org.springframework.data.elasticsearch.core.AggregationsContainer;
import org.springframework.data.elasticsearch.client.elc.ElasticsearchAggregations;
import org.springframework.data.elasticsearch.client.elc.ElasticsearchAggregation;

AggregationsContainer<?> container = result.getAggregations();

if (container instanceof ElasticsearchAggregations aggregations) {
    ElasticsearchAggregation categoryAggregation =
        aggregations.get("by_category");

    if (categoryAggregation != null) {
        // Read the typed Aggregate underneath.
    }
}
```

Do not cast the container without checking the client implementation. `AggregationsContainer` is a Spring Data abstraction; other client implementations may provide different concrete types.

### 7.5. Reading terms aggregations by data type

`ElasticsearchAggregation` wraps a Spring Data `Aggregation` wrapper; call `getAggregate()` to retrieve the `Aggregate` from the Elasticsearch Java API Client. Then check the variant before reading:

```java
import co.elastic.clients.elasticsearch._types.aggregations.Aggregate;
import co.elastic.clients.elasticsearch._types.aggregations.StringTermsBucket;

if (container instanceof ElasticsearchAggregations aggregations) {
    ElasticsearchAggregation categoryAggregation =
        aggregations.get("by_category");

    if (categoryAggregation != null) {
        Aggregate aggregate =
            categoryAggregation.aggregation().getAggregate();

        if (aggregate.isSterms()) {
            for (StringTermsBucket bucket :
                    aggregate.sterms().buckets().array()) {
                String category = bucket.key().stringValue();
                long documentCount = bucket.docCount();

                System.out.printf(
                    "category=%s count=%d%n",
                    category,
                    documentCount
                );
            }
        }
    }
}
```

`Aggregate` is a tagged union: string `terms` return the `sterms` variant, while numeric `terms` return other corresponding variants. Always check `isSterms()`/`isLterms()`/`isDterms()` before calling the accessor. Calling the wrong accessor throws `IllegalStateException`.

Buckets can be represented as an array or a keyed map depending on aggregation type/configuration. Standard `terms` aggregations use `array`. For aggregations with keyed buckets, check the `Buckets` variant before calling `array()` or `keyed()`.

### 7.6. Reading metric aggregations

Metric aggregations return a single value or a set of statistics rather than a bucket list. Example reading average price:

```java
if (container instanceof ElasticsearchAggregations aggregations) {
    ElasticsearchAggregation averageAggregation =
        aggregations.get("average_price");

    if (averageAggregation != null) {
        Aggregate aggregate =
            averageAggregation.aggregation().getAggregate();

        if (aggregate.isAvg()) {
            Double averagePrice = aggregate.avg().value();
            if (averagePrice != null) {
                System.out.println("average price = " + averagePrice);
            }
        }
    }
}
```

For `sum`, use `isSum()`/`sum().value()`; for `min`/`max`, use their respective variants. Metric values can be null when no matching documents/values exist; check the result before treating it as a valid number.

### 7.7. Date histogram aggregations

Date histograms group documents into time intervals. Example counting products created per month:

```java
import co.elastic.clients.elasticsearch._types.aggregations.Aggregation;
import co.elastic.clients.elasticsearch._types.aggregations.CalendarInterval;
import org.springframework.data.elasticsearch.client.elc.NativeQuery;
import org.springframework.data.elasticsearch.core.SearchHits;

NativeQuery monthlyQuery = NativeQuery.builder()
    .withAggregation("products_per_month", Aggregation.of(a -> a
        .dateHistogram(h -> h
            .field("created_at")
            .calendarInterval(CalendarInterval.Month)
            .timeZone("Asia/Ho_Chi_Minh")
        )
    ))
    .withMaxResults(0)
    .build();

SearchHits<Product> monthlyResult =
    operations.search(monthlyQuery, Product.class);
```

Date histograms can use calendar intervals (calendar days/months/years) or fixed intervals (fixed durations). Choose according to business meaning; calendar months do not have a fixed number of milliseconds. Time zones affect bucket boundaries, especially when reporting by business days in a specific region.

### 7.8. Nested aggregations and filter scope

Nested aggregations allow multi-level breakdowns, such as `category` then `brand`. Each child bucket only aggregates documents residing in its parent bucket. Filter aggregations can create distinct subsets within the same request.

When reading nested aggregations, traverse the result tree accurately: parent aggregation -> bucket -> child aggregation. Do not assume every bucket has the same child aggregation type or contains data.

## 8. Aggregation metadata and accuracy

### 8.1. Terms aggregations do not always have exact counts

`terms` aggregations are distributed across shards. Each shard sends candidate buckets to the coordinating node for reduction. With high cardinality and small `size`, some terms may miss a shard's candidate list, introducing error into global bucket counts.

Fields to inspect:

- `doc_count`: number of documents recorded in the bucket.
- `doc_count_error_upper_bound`: upper bound on count error when computed/returned.
- `sum_other_doc_count`: total document count of buckets omitted from the top bucket list.
- `size`: maximum number of buckets returned.
- `shard_size`: number of candidate buckets fetched from each shard; increasing it improves accuracy at higher memory/network cost.

Do not use small-sized `terms` aggregations to infer a complete list of all high-cardinality values. When iterating through all buckets is needed, look into `composite` aggregations and pagination.

### 8.2. Cardinality is approximate

The `cardinality` aggregation uses an approximation algorithm to count unique values. The `precision_threshold` setting tunes the trade-off between accuracy and memory, but does not turn `cardinality` into an exact count in all cases.

If business logic requires exact reconciliation, consider normalized data, `composite` aggregations, or an appropriate transactional data source rather than relying solely on `cardinality`.

### 8.3. Query, hit count, and aggregation scope

A single query can return all three:

- Search hits: governed by `from`/`size`/`Pageable`.
- Total hits: governed by `track_total_hits`.
- Aggregations: typically computed over all documents matching the query, not just the current page of hits.

If an aggregation needs a subset different from the main query, use a `filter` aggregation or an appropriate query/aggregation structure. Do not take the current page's hit count as the denominator for global aggregations.

## 9. Deep pagination with search_after and PIT

### 9.1. Why avoid page offsets for large datasets?

`PageRequest` relies on `from`/`size`. As `from` grows large, each shard must retain and process many hits before the coordinator can extract the target slice. This drives up memory, CPU, and network usage.

For large datasets, `search_after` uses the sort values of the previous page's last hit as a cursor. The next request resumes right after that cursor without skipping a large offset.

### 9.2. Search_after requires deterministic sorting

The query must have an explicit sort. If the sort field is not unique, add a unique tie-breaker so no two documents share the same sort position:

```java
import co.elastic.clients.elasticsearch._types.SortOrder;
import org.springframework.data.elasticsearch.client.elc.NativeQuery;
import org.springframework.data.elasticsearch.client.elc.NativeQueryBuilder;
import org.springframework.data.elasticsearch.core.SearchHit;
import org.springframework.data.elasticsearch.core.SearchHits;

NativeQuery firstQuery = NativeQuery.builder()
    .withQuery(q -> q
        .term(t -> t.field("status").value("published"))
    )
    .withSort(s -> s.field(f -> f
        .field("created_at")
        .order(SortOrder.Desc)
    ))
    .withSort(s -> s.field(f -> f
        .field("sku")
        .order(SortOrder.Asc)
    ))
    .withMaxResults(100)
    .build();

SearchHits<Product> firstPage =
    operations.search(firstQuery, Product.class, IndexCoordinates.of("products"));

if (firstPage.hasSearchHits()) {
    SearchHit<Product> lastHit =
        firstPage.getSearchHit(firstPage.getSearchHits().size() - 1);

    List<Object> cursor = lastHit.getSortValues();
    // Pass this cursor into withSearchAfter(...) on the next query.
}
```

Sort values must be taken from the last `SearchHit` on the page, preserving the exact order and data types returned by Elasticsearch. Do not manually construct a cursor from entity fields because they may differ from the server's sort value formatting.

### 9.3. PIT maintains a stable snapshot

If the index keeps receiving writes/deletes during traversal, `search_after` pages without a snapshot can see shifting data across requests. Point in Time (PIT) creates a consistent view for a `keep-alive` duration.

Workflow:

1. Open a PIT for the target index/alias.
2. Send the first search with the PIT and deterministic sort.
3. Extract the sort values of the page's last hit.
4. Send the next request with `search_after` and the latest PIT ID returned by the response.
5. Renew `keep-alive` on subsequent requests.
6. Close the PIT in a `finally` block when finished or aborted.

Implementation skeleton:

```java
import java.time.Duration;
import java.util.List;
import co.elastic.clients.elasticsearch._types.SortOrder;
import org.springframework.data.elasticsearch.client.elc.NativeQuery;
import org.springframework.data.elasticsearch.client.elc.NativeQueryBuilder;
import org.springframework.data.elasticsearch.core.SearchHit;
import org.springframework.data.elasticsearch.core.SearchHits;
import org.springframework.data.elasticsearch.core.mapping.IndexCoordinates;
import org.springframework.data.elasticsearch.core.query.Query;

Duration keepAlive = Duration.ofMinutes(1);
String pitId = operations.openPointInTime(
    IndexCoordinates.of("products"),
    keepAlive
);

try {
    List<Object> searchAfter = null;
    boolean hasMore = true;

    while (hasMore) {
        NativeQueryBuilder queryBuilder = NativeQuery.builder()
            .withQuery(q -> q
                .term(t -> t.field("status").value("published"))
            )
            .withSort(s -> s.field(f -> f
                .field("created_at")
                .order(SortOrder.Desc)
            ))
            .withSort(s -> s.field(f -> f
                .field("sku")
                .order(SortOrder.Asc)
            ))
            .withPointInTime(new Query.PointInTime(pitId, keepAlive))
            .withMaxResults(100);

        if (searchAfter != null) {
            queryBuilder.withSearchAfter(searchAfter);
        }

        SearchHits<Product> page = operations.search(
            queryBuilder.build(),
            Product.class
        );

        List<SearchHit<Product>> pageHits = page.getSearchHits();
        for (SearchHit<Product> hit : pageHits) {
            process(hit.getContent());
        }

        if (page.getPointInTimeId() != null) {
            pitId = page.getPointInTimeId();
        }

        if (pageHits.isEmpty()) {
            hasMore = false;
        } else {
            searchAfter = pageHits.get(pageHits.size() - 1).getSortValues();
        }
    }
} finally {
    operations.closePointInTime(pitId);
}
```

This is an illustrative skeleton for a batch reader; add cancellation, time limits, and error handling as required by the application. If the response returns a new PIT ID, use that new ID for the next request and close the latest ID at the end.

PIT holds resources and has a timeout. Do not open a PIT and let users hold cursors indefinitely. Set a reasonable keep-alive, always close PITs, and monitor abnormally terminated jobs.

### 9.4. Scroll and SearchHitsIterator

`SearchOperations.searchForStream` returns `SearchHitsIterator<T>`. This iterator is backed by a scroll context and must be closed:

```java
import org.springframework.data.elasticsearch.core.SearchHit;
import org.springframework.data.elasticsearch.core.SearchHitsIterator;
import org.springframework.data.elasticsearch.core.mapping.IndexCoordinates;
import org.springframework.data.elasticsearch.core.query.Query;

Query exportQuery = Query.findAll();

try (SearchHitsIterator<Product> iterator =
        operations.searchForStream(
            exportQuery,
            Product.class,
            IndexCoordinates.of("products")
        )) {

    while (iterator.hasNext()) {
        SearchHit<Product> hit = iterator.next();
        export(hit.getId(), hit.getContent());
    }
}
```

Scroll suits sequential batch export/reindex tasks, not default interactive search pages. Always close the iterator to release the scroll context. For deep pagination requiring snapshots and explicit cursors, prefer PIT + `search_after`.

### 9.5. Comparing pagination approaches

| Approach | Strengths | Limits/use cases |
| --- | --- | --- |
| `PageRequest` (`from`/`size`) | Easy integration with `Page`/`SearchPage`, jumping to specific pages | Unsuitable for very deep offsets; bounded by `max_result_window`. |
| `search_after` | Efficient sequential traversal without skipping large offsets | Requires deterministic sort and holding cursor state. |
| PIT + `search_after` | Stable cursor when the index receives concurrent writes during traversal | Must manage PIT lifecycle and keep-alive. |
| Scroll/`SearchHitsIterator` | Sequential large batch scanning with an iterator | Holds scroll context; must be closed; not meant for standard UI pagination. |

## 10. Troubleshooting

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Cannot read score | Query uses filter or sorts by field | Only use score when the request actually performs relevance scoring; do not interpret NaN/0 as ranking. |
| Empty highlights | Query did not enable highlighting, field did not match, or field does not support highlighting | Check highlight annotations/query and field mapping. |
| Sort on text fails | `text` field lacks suitable doc values/fielddata | Use a `keyword` multi-field. |
| `SearchPage` has empty content | Query matches nothing or page offset exceeds result count | Check total hits, page number, query, and time filters. |
| Total hits displays inaccurately | Relation is `GREATER_THAN_OR_EQUAL_TO` due to tracking limit | Read `getTotalHitsRelation` and display lower bound; enable exact tracking when needed. |
| Aggregation missing | Query did not request aggregation or read wrong container | Check `hasAggregations` and client container type. |
| Class cast reading aggregation | Casting container to another implementation type | Check `instanceof ElasticsearchAggregations` and import the right package. |
| `IllegalStateException` reading buckets | Calling wrong `Aggregate` variant or `Buckets` variant | Check `isSterms`/`isLterms`/`isAvg` and `isArray`/`isKeyed` before accessors. |
| `terms` aggregation missing buckets | Small `size`/`shard_size` or high field cardinality | Increase candidate sizes carefully or use `composite` aggregation. |
| `terms` bucket counts off | Distributed `terms` aggregation has count error | Inspect `doc_count_error_upper_bound` and `sum_other_doc_count`. |
| Average/sum is null or missing | No valid documents/values in bucket | Check query scope, field mapping, and missing values. |
| `search_after` repeats or skips documents | Non-unique sort or manually fabricated cursor | Add a unique tie-breaker; use raw `sortValues` from the page's last hit. |
| PIT search fails after a while | PIT keep-alive expired or stale ID used | Renew keep-alive, update PIT ID from responses, and close the final ID. |
| Scroll context held too long | Iterator not closed or job stalled | Use try-with-resources and monitor job duration. |
| Slow aggregations | High cardinality, too many buckets, or large sub-aggregations | Reduce bucket size, filter data, use `composite`, or separate reporting. |

## 11. Lab: product search, pagination, and facets

This lab uses a dedicated index `products-spring-search-lab`. Run it in a test cluster.

### Step 1 — Create index and data

```http
PUT /products-spring-search-lab
{
  "mappings": {
    "properties": {
      "sku": {
        "type": "keyword"
      },
      "name": {
        "type": "text",
        "fields": {
          "keyword": {
            "type": "keyword"
          }
        }
      },
      "description": {
        "type": "text"
      },
      "category": {
        "type": "keyword"
      },
      "brand": {
        "type": "keyword"
      },
      "price": {
        "type": "double"
      },
      "status": {
        "type": "keyword"
      },
      "created_at": {
        "type": "date"
      }
    }
  }
}

POST /products-spring-search-lab/_bulk?refresh=true
{"index":{"_id":"p-001"}}
{"sku":"P-001","name":"Wireless Keyboard","description":"Compact wireless keyboard","category":"accessories","brand":"Acme","price":49.9,"status":"published","created_at":"2026-11-01T10:00:00Z"}
{"index":{"_id":"p-002"}}
{"sku":"P-002","name":"Mechanical Keyboard","description":"Mechanical keyboard with tactile switches","category":"accessories","brand":"Northwind","price":89.0,"status":"published","created_at":"2026-11-02T10:00:00Z"}
{"index":{"_id":"p-003"}}
{"sku":"P-003","name":"USB-C Hub","description":"Multiport laptop adapter","category":"adapters","brand":"Acme","price":39.5,"status":"published","created_at":"2026-11-03T10:00:00Z"}
{"index":{"_id":"p-004"}}
{"sku":"P-004","name":"Desk Lamp","description":"LED lamp with adjustable arm","category":"home","brand":"Lumen","price":35.0,"status":"draft","created_at":"2026-11-04T10:00:00Z"}
{"index":{"_id":"p-005"}}
{"sku":"P-005","name":"Wireless Mouse","description":"Ergonomic wireless mouse","category":"accessories","brand":"Acme","price":25.0,"status":"published","created_at":"2026-11-05T10:00:00Z"}
```

### Step 2 — Create repository

```java
public interface ProductRepository
        extends ElasticsearchRepository<Product, String> {

    SearchPage<Product> findByStatus(String status, Pageable pageable);
}
```

### Step 3 — Read SearchHit metadata

Call the repository with page size 2, print ID, score, index, sort values, and content. Inspect `SearchPage.getSearchHits()` to read total hits relation and execution duration.

### Step 4 — Create facet aggregations

```java
NativeQuery facetQuery = NativeQuery.builder()
    .withQuery(q -> q
        .term(t -> t.field("status").value("published"))
    )
    .withAggregation("categories", Aggregation.of(a -> a
        .terms(t -> t.field("category").size(10))
    ))
    .withAggregation("average_price", Aggregation.of(a -> a
        .avg(avg -> avg.field("price"))
    ))
    .withMaxResults(0)
    .build();

SearchHits<Product> facetHits = operations.search(
    facetQuery,
    Product.class,
    IndexCoordinates.of("products-spring-search-lab")
);
```

Read `categories` via `ElasticsearchAggregations`, then verify the `Aggregate` variant is string `terms` before iterating buckets. Read `average_price` via the `avg` variant. Expected results include categories `accessories` and `adapters`; category `home` does not appear because that document has status `draft`.

### Step 5 — Add highlighting

Add highlighting for `description` and invoke the corresponding repository/search query. Print `getHighlightField("description")` and compare with the original content.

### Step 6 — Pagination and search_after

Read the first page with two hits and grab the sort values of the last hit. Send the next request with the same query/sort and `search_after` cursor. Add a PIT if running the lab concurrently with ingestion; close the PIT upon completion.

### Step 7 — Pass criteria

- Distinguish entity content from `SearchHit` metadata.
- Read ID, index, score, sort values, and highlights.
- Read total hits relation and execution duration.
- Create `SearchPage` and navigate pages.
- Build `terms` and metric aggregations using `NativeQuery`.
- Read `ElasticsearchAggregations` properly and check `Aggregate` variants.
- Explain why facets only count documents matching the query.
- Use sort values for `search_after` and close PIT/iterators after use.

## 12. Pre-production checklist for search APIs

### Result metadata

1. Does the API truly need `SearchHit` metadata or only entity content?
2. Does the response distinguish exact total hits from lower bounds?
3. Is score meaningful for the current query/sort?
4. Are highlights escaped before rendering?
5. Is `explain` enabled only for debugging or controlled use cases?
6. Does source filtering leave missing fields on entities that could accidentally be used in updates?

### Pagination

1. Is page size reasonably bounded?
2. Does sorting use mapping-compatible fields and a deterministic tie-breaker?
3. Is overly deep offset pagination avoided?
4. Does `search_after` use raw sort values from the last hit?
5. Do PITs have an adequate keep-alive and get closed reliably?
6. Are `SearchHitsIterator`/scroll contexts always closed?

### Aggregations

1. Do aggregated fields have proper `keyword`/numeric/date mappings?
2. Are `terms` `size`/`shard_size` suitable for cardinality and memory?
3. Are `doc_count_error_upper_bound` and `sum_other_doc_count` checked when necessary?
4. Is it understood that `cardinality` is an approximation?
5. Are aggregations scoped by business-appropriate queries/filters?
6. Does response handling check container/variant before casting and calling accessors?

## 13. Reinforcement exercises

1. Write repository methods returning `SearchHits` and `SearchPage`; compare the metadata readable from each type.
2. Create highlights for `name` and `description`; map snippets into `SearchResultDto`.
3. Enable `explain` on a query and read the `Explanation` of each hit.
4. Create named queries and read `matchedQueries`.
5. Create a nested query with `inner_hits`; display matched nested items.
6. Create `terms` aggregations by `brand` and `category`; read each bucket.
7. Combine `terms` aggregations with `avg`/`sum`/`min`/`max` on `price`.
8. Create `date_histogram` by day and by month, comparing calendar intervals with fixed intervals.
9. Create an aggregation-only query and verify no search hits are returned.
10. Observe `totalHitsRelation` when limiting `track_total_hits`.
11. Traverse 100,000 documents using PIT + `search_after` and close the PIT properly.
12. Compare scroll iterator vs `search_after` for a batch export.
13. Write an API DTO retaining `totalHitsRelation`, page metadata, hit ID, score, and highlights.
14. Analyze `terms` aggregation error bounds and select appropriate `size`/`shard_size`.

**Completion criteria:** learners accurately read and convert `SearchHit`/`SearchHits`/`SearchPage` metadata, create and read typed aggregations, understand total hits relations and `terms`/`cardinality` limits, and choose the right pagination strategy among `Page`, `search_after`/PIT, and scroll.

## 14. Official references

- [Spring Data Elasticsearch — Elasticsearch Operations](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/template.html)
- [Spring Data Elasticsearch — SearchHits API](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/core/SearchHits.html)
- [Spring Data Elasticsearch — SearchHit API](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/core/SearchHit.html)
- [Spring Data Elasticsearch — SearchPage API](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/core/SearchPage.html)
- [Spring Data Elasticsearch — TotalHitsRelation API](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/core/TotalHitsRelation.html)
- [Spring Data Elasticsearch — SearchOperations API](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/core/SearchOperations.html)
- [Spring Data Elasticsearch — SearchHitsIterator API](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/core/SearchHitsIterator.html)
- [Spring Data Elasticsearch — NativeQueryBuilder API](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/client/elc/NativeQueryBuilder.html)
- [Spring Data Elasticsearch — ElasticsearchAggregations API](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/client/elc/ElasticsearchAggregations.html)
- [Spring Data Elasticsearch — ElasticsearchAggregation API](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/client/elc/ElasticsearchAggregation.html)
- [Spring Data Elasticsearch — Query methods and return types](https://docs.spring.io/spring-data/elasticsearch/reference/6.2/elasticsearch/repositories/elasticsearch-repository-queries.html)
- [Spring Data Elasticsearch — Point in Time support](https://docs.spring.io/spring-data/elasticsearch/reference/6.2/elasticsearch/misc.html)
- [Elasticsearch Java API Client — StringTermsAggregate](https://artifacts.elastic.co/javadoc/co/elastic/clients/elasticsearch-java/9.5.0/co/elastic/clients/elasticsearch/_types/aggregations/StringTermsAggregate.html)
- [Elasticsearch Java API Client — Buckets](https://artifacts.elastic.co/javadoc/co/elastic/clients/elasticsearch-java/9.5.0/co/elastic/clients/elasticsearch/_types/aggregations/Buckets.html)

APIs and response shapes depend on the Spring Data Elasticsearch/client version. Use Javadoc matching your actual dependency version, verify mappings, and run integration tests on the target cluster version before release. This content focuses on reading and using results; it does not replace tuning queries/aggregations for actual cardinality and workload.
