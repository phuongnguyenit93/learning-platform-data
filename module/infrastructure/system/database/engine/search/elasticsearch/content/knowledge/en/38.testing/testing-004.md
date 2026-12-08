# Testing Queries with Expected Result Sets and Boundary Cases

An Elasticsearch query can return HTTP 200 and still violate business requirements: missing documents, extra documents, unstable sorting, mishandling documents with `null` fields, or matching nested conditions across different elements. Therefore, query testing must verify the result set, ordering when ordering is part of the contract, response metadata, and behavior at data boundaries.

This lesson builds a fixed product dataset and validates queries against expected results. The examples use real Elasticsearch via Testcontainers, the Java API Client, and some Spring Data Elasticsearch. The approach applies to full-text search, filters, ranges, nested queries, pagination, and aggregations.

## 1. Objectives of query testing

A good query test answers four questions:

1. Does the query find the right documents according to requirements?
2. Does the query exclude documents that should not match?
3. Do the results match the ordering, total count, aggregations, and metadata promised by the API?
4. Does behavior remain accurate on boundary cases such as empty filter lists, missing fields, `null`, exact boundary dates, duplicate values, or multiple nested elements?

Do not merely assert that the response is non-null or the HTTP status is 200. Even when a query erroneously returns zero results, one wrong document, or the wrong order, the application can still execute without throwing an error.

## 2. Choosing the right test layer

| Layer | What to verify | Suitable tools |
|---|---|---|
| Unit test | Rules converting input into Query DSL, field allowlists, default sort, empty input handling | JUnit, AssertJ, Mockito |
| Integration test | Mapping, analyzer, Query DSL, nested semantics, range, sort, pagination, aggregation | Real Elasticsearch, Testcontainers |
| API contract test | JSON response, total hits, ordering, validation errors, status codes | Spring Boot test, MockMvc/WebTestClient |
| Performance test | Throughput, latency, cardinality, concurrency, query cost | Load testing tools and dedicated cluster |

Mocking the Elasticsearch client only confirms the application called a method or built a request. It does not prove Elasticsearch interprets the analyzer, mapping, or Query DSL as expected. Query semantics checks must run against real Elasticsearch.

## 3. Designing fixed fixtures

A fixture is a small set of documents with stable IDs chosen to clearly distinguish each condition. For example, using five products:

| ID | Name | Category | Price | Active | Created at (UTC) |
|---|---|---|---:|---|---|
| SKU-101 | Cà phê Arabica | beverage | 120 | true | 2025-01-10 09:00 |
| SKU-102 | Trà xanh | beverage | 80 | true | 2025-01-11 00:00 |
| SKU-103 | Máy xay cà phê | appliance | 950 | true | 2025-01-12 12:00 |
| SKU-104 | Cà phê Robusta | beverage | 90 | false | 2025-01-10 23:59:59 |
| SKU-105 | Cà phê Decaf | beverage | 120 | true | 2025-01-10 10:00 |

The documents also include `tags`, `description`, and nested `variants`. The fixture set is purposefully crafted:

- SKU-101 and SKU-105 share the same price to test sort tie-breakers.
- SKU-102 has an empty string `description`.
- SKU-104 has a `null` `description`.
- SKU-101 has two variants: `black`/`250g` and `brown`/`500g`. There is no `black`/`500g` variant.
- SKU-104 is inactive to test boolean filtering.
- SKU-102 sits right at the end boundary of a date range.
- Product names contain Vietnamese diacritics to test the analyzer.

Keep the dataset small enough to compute expected results by hand. When adding fixtures, update the expected results table alongside the test; never change the dataset while leaving assertions against stale expectations.

## 4. Mapping as part of the test condition

Query tests are only meaningful when the mapping matches what the application intends to use. The same string can match differently depending on whether a field is `keyword` or `text`, its analyzer, normalizer, and nested mapping.

Example mapping:

~~~http
PUT products-query-test
Content-Type: application/json

{
  "settings": {
    "analysis": {
      "analyzer": {
        "vi_folded": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase", "asciifolding"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "sku": { "type": "keyword" },
      "name": { "type": "text", "analyzer": "vi_folded" },
      "category": { "type": "keyword" },
      "price": { "type": "double" },
      "active": { "type": "boolean" },
      "createdAt": { "type": "date" },
      "description": { "type": "keyword" },
      "tags": { "type": "keyword" },
      "variants": {
        "type": "nested",
        "properties": {
          "color": { "type": "keyword" },
          "size": { "type": "keyword" },
          "stock": { "type": "integer" }
        }
      }
    }
  }
}
~~~

Here:

- `name` is `text` analyzed by a lowercasing and accent-folding analyzer.
- `category`, `sku`, `tags`, `description`, and `variants` properties are `keyword` (and `stock` is `integer`).
- `price` is `double`; `active` is `boolean`; `createdAt` is `date`.
- `variants` is `nested` so `color`/`size` conditions must match within the same element.

If the production mapping changes, review the fixtures and tests. Do not reuse an old index whose mapping no longer reflects the current configuration.

## 5. Creating an Elasticsearch test instance with Testcontainers

Integration tests should run against a pinned Elasticsearch version close to production. Testcontainers creates and destroys the container within the test lifecycle, avoiding dependence on shared clusters on developer machines.

Common Maven dependencies:

~~~xml
<dependencies>
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>elasticsearch</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>junit-jupiter</artifactId>
    <scope>test</scope>
</dependency>
</dependencies>
~~~

Manage Testcontainers versions with a BOM in your project's dependency management. Do not mix Testcontainers modules at different versions.

Example Spring Boot test configuration:

~~~java
import org.junit.jupiter.api.Test;
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.elasticsearch.ElasticsearchContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers(disabledWithoutDocker = true)
@SpringBootTest
class ProductSearchQueryIT {

    @Container
    static final ElasticsearchContainer ELASTICSEARCH =
        new ElasticsearchContainer(
            DockerImageName.parse(
                "docker.elastic.co/elasticsearch/elasticsearch:8.18.1"
            )
        ).withEnv("xpack.security.enabled", "false");

    @DynamicPropertySource
    static void elasticsearchProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.elasticsearch.uris",
            ELASTICSEARCH::getHttpHostAddress);
    }

    @Autowired
    ElasticsearchClient client;
}
~~~

The example uses image `8.18.1` for illustration and disables security in the test container to focus on query semantics. Testing authentication/TLS requires a separate configuration. Substitute your project's selected version and verify compatibility with Spring Data Elasticsearch/Spring Boot. Docker must be available to run the test.

## 6. Creating a dedicated index per test

Do not let multiple tests write into the same fixed index if tests may run in parallel. Use a unique index name per test, create the mapping before loading fixtures, and delete the index after the test finishes.

~~~java
import java.io.IOException;
import java.io.StringReader;
import java.util.UUID;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;

private String index;

@BeforeEach
void createIndex() throws IOException {
    index = "products-query-it-" +
        UUID.randomUUID().toString().replace("-", "");

    client.indices().create(request -> request
        .index(index)
        .withJson(new StringReader(MAPPING_JSON))
    );
}

@AfterEach
void deleteIndex() throws IOException {
    if (index != null) {
        client.indices().delete(request -> request.index(index));
    }
}
~~~

Declare `MAPPING_JSON` with the settings and mappings JSON from the previous section, for example using a Java text block. Creating randomized index names keeps tests independent, repeatable, and isolated from other tests' data.

If you reuse a single fixed index to save time, serialize the tests sharing that index and clear all fixtures before each run. Never run tests in parallel against the same index with mutable data.

## 7. Loading fixtures and waiting for data to become searchable

The Bulk API is suitable for loading multiple documents in tests. Choose an explicit refresh policy. You can pass `refresh=wait_for` in the bulk request or call refresh after loading.

Example document model:

~~~java
import java.util.List;

public record Variant(
    String color,
    String size,
    int stock
) {}

public record ProductDocument(
    String sku,
    String name,
    String category,
    double price,
    boolean active,
    String createdAt,
    String description,
    List<String> tags,
    List<Variant> variants
) {}
~~~

Loading the fixture:

~~~java
import co.elastic.clients.elasticsearch._types.Refresh;
import co.elastic.clients.elasticsearch.core.BulkResponse;
import static org.assertj.core.api.Assertions.assertThat;

BulkResponse response = client.bulk(bulk -> bulk
    .refresh(Refresh.WaitFor)
    .operations(op -> op.index(i -> i.index(index).id("SKU-101")
        .document(new ProductDocument(
            "SKU-101", "Cà phê Arabica", "beverage", 120, true,
            "2025-01-10T09:00:00Z", "Hạt Arabica",
            List.of("coffee", "arabica"),
            List.of(
                new Variant("black", "250g", 8),
                new Variant("brown", "500g", 0)
            )
        )))
    )
    .operations(op -> op.index(i -> i.index(index).id("SKU-102")
        .document(new ProductDocument(
            "SKU-102", "Trà xanh", "beverage", 80, true,
            "2025-01-11T00:00:00Z", "",
            List.of("tea", "green"),
            List.of(new Variant("green", "100g", 5))
        )))
    )
    .operations(op -> op.index(i -> i.index(index).id("SKU-103")
        .document(new ProductDocument(
            "SKU-103", "Máy xay cà phê", "appliance", 950, true,
            "2025-01-12T12:00:00Z", "Máy xay",
            List.of("appliance", "coffee"),
            List.of(new Variant("black", "1L", 2))
        )))
    )
    .operations(op -> op.index(i -> i.index(index).id("SKU-104")
        .document(new ProductDocument(
            "SKU-104", "Cà phê Robusta", "beverage", 90, false,
            "2025-01-10T23:59:59Z", null,
            List.of("coffee", "robusta"),
            List.of(new Variant("brown", "250g", 10))
        )))
    )
    .operations(op -> op.index(i -> i.index(index).id("SKU-105")
        .document(new ProductDocument(
            "SKU-105", "Cà phê Decaf", "beverage", 120, true,
            "2025-01-10T10:00:00Z", "Không caffeine",
            List.of("coffee", "decaf"),
            List.of(new Variant("black", "250g", 4))
        )))
    )
);

assertThat(response.errors()).isFalse();
~~~

The snippet assumes the test class has the corresponding Java API Client and AssertJ imports. In real projects, you can place the fixture in a factory method so individual tests only declare the fields they vary.

Never use `Thread.sleep()` to wait for a refresh. Use `refresh=wait_for` or an explicit refresh API call so tests are deterministic.

## 8. Writing assertions against expected ID sets

For queries where ordering is not required, compare ID sets in an order-independent manner. For sorted queries, assert the list in exact order.

Example helper:

~~~java
import java.util.List;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import co.elastic.clients.elasticsearch.core.search.Hit;

private List<String> ids(SearchResponse<ProductDocument> response) {
    return response.hits().hits().stream()
        .map(Hit::id)
        .toList();
}
~~~

A filter query with expected results:

~~~java
import co.elastic.clients.elasticsearch._types.FieldValue;
import co.elastic.clients.elasticsearch._types.SortOrder;
import static org.assertj.core.api.Assertions.assertThat;

SearchResponse<ProductDocument> response = client.search(search -> search
    .index(index)
    .query(q -> q.bool(b -> b
        .filter(f -> f.term(t -> t.field("active")
            .value(FieldValue.of(true))))
        .filter(f -> f.term(t -> t.field("category")
            .value(FieldValue.of("beverage"))))
        .filter(f -> f.range(r -> r.number(n -> n
            .field("price")
            .gte(100.0)
            .lte(150.0)
        )))
    ))
    .sort(s -> s.field(f -> f.field("sku").order(SortOrder.Asc))),
    ProductDocument.class
);

assertThat(ids(response))
    .containsExactly("SKU-101", "SKU-105");
assertThat(response.hits().total().value()).isEqualTo(2L);
~~~

The correct results are SKU-101 and SKU-105 because both are active, in `beverage`, and priced between 100 and 150. SKU-104 is excluded for being inactive; SKU-102 for low price; SKU-103 for different category and high price.

## 9. Expected result table as an oracle

With the fixture above, the following results can be computed in advance:

| Condition | Expected IDs |
|---|---|
| `category = beverage` | SKU-101, SKU-102, SKU-104, SKU-105 |
| `active = true` | SKU-101, SKU-102, SKU-103, SKU-105 |
| `active = true AND price` from 100 to 150 | SKU-101, SKU-105 |
| `match name` with phrase `ca phe` | SKU-101, SKU-103, SKU-104, SKU-105 |
| `tags` contains `arabica` or `decaf` | SKU-101, SKU-105 |
| `createdAt` from 2025-01-10 inclusive to 2025-01-11 exclusive | SKU-101, SKU-104, SKU-105 |
| `description` exists under `keyword` mapping | SKU-101, SKU-102, SKU-103, SKU-105 |
| `nested color=brown AND size=500g` | SKU-101 |
| `nested color=black AND size=500g` | No documents |

This table serves as the oracle for the test suite. If a query changes its expected IDs, treat that as a contract change and investigate the cause rather than updating expected values just to turn the test green.

## 10. Testing exact match and full-text match

### 10.1. Keyword queries

`keyword` fields suit exact matching and filtering by category, ID, tag, or status. Use a `term` query:

~~~http
POST products-query-test/_search
Content-Type: application/json

{
  "query": {
    "term": {
      "category": "beverage"
    }
  },
  "sort": [
    { "sku": "asc" }
  ]
}
~~~

Expected IDs: SKU-101, SKU-102, SKU-104, SKU-105.

Do not use a `term` query to search words in an analyzed `text` field. A `term` query does not automatically apply the analyzer like a `match` query does.

### 10.2. Full-text queries

With the `vi_folded` analyzer, the accented string `Cà phê` is normalized into tokens `ca` and `phe`. You can inspect the analyzer directly:

~~~http
POST products-query-test/_analyze
Content-Type: application/json

{
  "analyzer": "vi_folded",
  "text": "Cà phê"
}
~~~

Expected tokens: `ca`, `phe`. If the analyzer changes, Vietnamese queries can return different results even without changing the Query DSL code.

Test the `match` query:

~~~http
POST products-query-test/_search
Content-Type: application/json

{
  "query": {
    "match": {
      "name": "ca phe"
    }
  },
  "sort": [
    { "sku": "asc" }
  ]
}
~~~

Expected IDs: SKU-101, SKU-103, SKU-104, SKU-105. SKU-103 is named `Máy xay cà phê`, so it also contains both tokens after analysis.

### 10.3. Text edge cases

- Whitespace-only strings.
- Empty strings.
- Uppercase/lowercase variations.
- With and without diacritics.
- Unicode combining diacritical marks.
- Punctuation, hyphens, and special characters.
- Reversed phrase word order.
- A very common token or zero tokens.

Test `match`, `match_phrase`, and `simple_query_string` separately if the application supports multiple search modes. Do not assume they share identical semantics.

## 11. Testing `bool` queries and `minimum_should_match`

A common mistake is assuming `should` is always mandatory. In a `bool` query, when `must` or `filter` is present, `should` clauses by default act only as score boosters; the minimum number of required `should` matches defaults to 0.

For example, filtering by `active` and adding `should` for `category: beverage`:

~~~json
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "active": true } }
      ],
      "should": [
        { "term": { "category": "beverage" } }
      ]
    }
  }
}
~~~

With the current fixture, results still include SKU-101, SKU-102, SKU-103, and SKU-105. SKU-103 still matches because `should` is optional.

If `category` must be `beverage`, add `minimum_should_match`:

~~~json
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "active": true } }
      ],
      "should": [
        { "term": { "category": "beverage" } }
      ],
      "minimum_should_match": 1
    }
  }
}
~~~

Expected IDs: SKU-101, SKU-102, SKU-105. Write dedicated tests for `bool` queries combining `filter`/`must` with `should` to catch this logic error.

## 12. Testing nested queries and cross-object matching bugs

When `variants` is `nested`, each element is indexed as an independent nested document. Color and size conditions must match within the same variant.

SKU-101 has:

- Variant A: black, 250g.
- Variant B: brown, 500g.

Correct query:

~~~json
{
  "query": {
    "nested": {
      "path": "variants",
      "query": {
        "bool": {
          "filter": [
            { "term": { "variants.color": "black" } },
            { "term": { "variants.size": "500g" } }
          ]
        }
      }
    }
  }
}
~~~

Expected result: no documents. No single variant is both `black` and `500g`.

Changing `color` to `brown` yields expected ID SKU-101. This is an essential test pair to distinguish `nested` mappings from ordinary `object` mappings, where conditions can match across two different array elements.

## 13. Testing `null`, missing, and empty strings

Elasticsearch does not treat `null`, missing fields, and empty strings as the same state:

| Document value | Behavior on `keyword` field |
|---|---|
| Field omitted | No indexed value |
| Field set to `null` | No indexed value, unless mapping defines `null_value` |
| Field is empty string | Can be indexed as a `keyword` value |
| Field is normal string | Indexed as a `keyword` value |
| Field is empty array | No indexed value |

In the fixture:

- SKU-102 has an empty string `description`.
- SKU-104 has a `null` `description`.
- The remaining products have normal descriptions.

With an `exists` query on the `keyword`-mapped `description`, expected IDs are SKU-101, SKU-102, SKU-103, and SKU-105. SKU-102 still has an indexed empty string; SKU-104 is excluded because it is `null`.

~~~http
POST products-query-test/_search
Content-Type: application/json

{
  "query": {
    "exists": {
      "field": "description"
    }
  },
  "sort": [
    { "sku": "asc" }
  ]
}
~~~

If the mapping uses `null_value`, the results will change. Thus, `exists` tests must match the actual mapping. On `text` fields, an analyzer may strip empty-string content from the inverted index; do not generalize `keyword` behavior to `text`.

## 14. Testing numeric ranges and boundaries

Range queries must explicitly test inclusive and exclusive bounds:

- `gte`: greater than or equal to.
- `gt`: greater than.
- `lte`: less than or equal to.
- `lt`: less than.

For example, `price` `gte` 100 and `lte` 150 must include exact values 100 and 150. Include fixtures sitting right on both boundaries.

Test these cases:

- Value immediately below the lower bound.
- Value equal to the lower bound.
- Value inside the interval.
- Value equal to the upper bound.
- Value immediately above the upper bound.
- Negative values if prohibited by business rules.
- Very large values or values exceeding type limits.
- Missing or `null` fields.

With `double`/`float`, avoid exact equality comparisons on computed values. Use an appropriate tolerance or a fixed-point type like `scaled_float` if business logic demands monetary precision.

## 15. Testing date ranges and timezones

Dates commonly fail at day boundaries, timezones, and daylight saving time transitions. Use fixed timestamps with explicit timezones in fixtures. Avoid using the current time in tests so results do not depend on when the test executes.

Query from the start of 2025-01-10 UTC to before the start of 2025-01-11 UTC:

~~~json
{
  "query": {
    "range": {
      "createdAt": {
        "gte": "2025-01-10T00:00:00Z",
        "lt": "2025-01-11T00:00:00Z"
      }
    }
  },
  "sort": [
    { "sku": "asc" }
  ]
}
~~~

Expected IDs: SKU-101, SKU-104, SKU-105. SKU-102 has timestamp `00:00` on 2025-01-11, so it is excluded because the upper bound is exclusive.

If an API accepts local dates, convert them to `Instant`/UTC according to the defined timezone before constructing the query. Separately test `23:59:59`, `00:00:00`, non-UTC offsets, and date ranges crossing DST changes if the business uses such timezones.

## 16. Testing arrays and `terms` queries

`keyword` fields can hold multiple values. A `term` query matches documents with one specific value; a `terms` query generally uses OR semantics across the provided values.

Example where `tags` contains `arabica` or `decaf`:

~~~json
{
  "query": {
    "terms": {
      "tags": ["arabica", "decaf"]
    }
  },
  "sort": [
    { "sku": "asc" }
  ]
}
~~~

Expected IDs: SKU-101 and SKU-105.

Test:

- Single-element array.
- Multi-element array.
- Duplicate elements.
- Empty array.
- `null` values in arrays if permitted by the application.
- Strings with varying letter case.
- Nonexistent values.

Explicitly define whether an empty input list means bypassing the filter or returning no results. That is an API/application-layer decision; do not let behavior accidentally depend on how the Query DSL builder generates clauses.

## 17. Testing stable sorting

If two documents share the same price, sorting by `price` alone does not determine their relative order. Results can shift depending on shards, segments, or refreshes.

In the fixture, SKU-101 and SKU-105 both have price 120. Use a unique tie-breaker:

~~~json
{
  "sort": [
    { "price": "asc" },
    { "sku": "asc" }
  ]
}
~~~

Expected order:

1. SKU-102 (80)
2. SKU-104 (90)
3. SKU-101 (120)
4. SKU-105 (120)
5. SKU-103 (950)

In tests, use `containsExactly` to verify order when sorting is part of the contract. When order is not part of the contract, use `containsExactlyInAnyOrder` or compare Sets so tests do not rely on unguaranteed ordering.

Do not sort on `_id` as an ordinary field for aggregations or sorting. Map a unique `keyword` field such as `sku` and use it as the tie-breaker.

## 18. Testing pagination

With `price asc, sku asc` and page size 2:

| Page | Expected IDs |
|---|---|
| Page 0 | SKU-102, SKU-104 |
| Page 1 | SKU-101, SKU-105 |
| Page 2 | SKU-103 |
| Page 3 | No results |

Tests must verify:

- Page size is accurate.
- No duplicate documents across pages.
- No skipped documents across pages.
- Total page count matches total hits.
- Pages past the end return an empty list.
- Negative page index and zero/negative page size are rejected by application-layer validation.

For deep pagination, use `search_after` with a stable sort and PIT when a consistent snapshot is needed. Do not use `from`/`size` to traverse large document counts exceeding `max_result_window`. When testing `search_after`, take the sort values of the last hit on the previous page as the cursor for the next page and verify no IDs repeat.

## 19. Testing total hits and partial results

Search responses include hits and total hits. If a request uses `track_total_hits=false` or caps the counted hits, the total may be only a lower bound rather than an exact count.

When the API contract requires an exact total on small fixtures, configure `track_total_hits` appropriately and assert both `value` and `relation`. On large datasets, if you only need to know whether more results exist, exact counting of all hits is not strictly necessary.

Also test:

- Zero hits.
- One hit.
- Multiple hits.
- Total hits exceeding the `track_total_hits` threshold.
- Shard timeouts or failed shards.
- `allow_partial_search_results` enabled/disabled per policy.

Never turn a partial response into a complete result without informing the caller. If the application requires complete data to make decisions, fail closed when shards are missing or timed out.

## 20. Testing aggregations

Aggregations are part of the query output and require clear expected buckets. With the fixture:

~~~http
POST products-query-test/_search
Content-Type: application/json

{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10,
        "order": {
          "_key": "asc"
        }
      }
    },
    "price_stats": {
      "stats": {
        "field": "price"
      }
    }
  }
}
~~~

Expected buckets:

| Key | `doc_count` |
|---|---:|
| appliance | 1 |
| beverage | 4 |

Expected price stats:

- `count` = 5
- `min` = 80
- `max` = 950
- `sum` = 1,360
- `avg` = 272

Verify keys, `doc_count`, bucket order when ordered, and metric values. For floating-point averages, compare within a tolerance.

Do not merely assert that there are 2 buckets. A broken filter could still return two buckets with the wrong `doc_count` distribution.

## 21. Testing relevance scores and highlighting

BM25 scores depend on term frequency, field length, document frequency, and the dataset. Score values can shift when fixtures, analyzers, shards, or Elasticsearch versions change.

For functional tests, prioritize verifying:

- The set of matched IDs.
- Key documents appear in the top N if that is a product requirement.
- The score field is present and a finite number.
- Highlights contain the matching text fragment, without relying on exact markup unless markup is part of the API contract.

Do not hardcode scores such as `1.7324` without a specific reason. If ranking is critical to the business, create a larger relevance fixture, define query-document pairs, and test ordering or ranking metrics in a controlled environment.

Example highlight:

~~~json
{
  "query": {
    "match": {
      "name": "ca phe"
    }
  },
  "highlight": {
    "fields": {
      "name": {}
    }
  }
}
~~~

The test verifies that hits contain the `name` highlight field and snippets include the matched segment. Do not assume snippets always retain the exact same length or offsets if analyzers/highlighters change.

## 22. Testing queries with the Java API Client

An integration test can execute queries directly using the Spring Boot-configured client:

~~~java
import java.io.IOException;
import co.elastic.clients.elasticsearch._types.FieldValue;
import co.elastic.clients.elasticsearch._types.SortOrder;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import static org.assertj.core.api.Assertions.assertThat;

@Test
void filtersReturnOnlyExpectedProducts() throws IOException {
    SearchResponse<ProductDocument> response = client.search(search -> search
        .index(index)
        .query(q -> q.bool(b -> b
            .filter(f -> f.term(t -> t.field("active")
                .value(FieldValue.of(true))))
            .filter(f -> f.term(t -> t.field("category")
                .value(FieldValue.of("beverage"))))
            .filter(f -> f.range(r -> r.number(n -> n
                .field("price")
                .gte(100.0)
                .lte(150.0)
            )))
        ))
        .sort(s -> s.field(f -> f.field("sku").order(SortOrder.Asc))),
        ProductDocument.class
    );

    assertThat(ids(response))
        .containsExactly("SKU-101", "SKU-105");
    assertThat(response.hits().total().value()).isEqualTo(2L);
}
~~~

Place assertions inside tests whose names reflect business requirements. When a test fails, the test name and expected IDs help readers identify which condition was violated.

## 23. Testing queries with Spring Data Elasticsearch

When the application uses `ElasticsearchOperations`, you can construct a `NativeQuery` and inspect `SearchHits`:

~~~java
import java.util.List;
import co.elastic.clients.elasticsearch._types.FieldValue;
import static org.assertj.core.api.Assertions.assertThat;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;
import org.springframework.data.elasticsearch.client.elc.NativeQuery;
import org.springframework.data.elasticsearch.core.ElasticsearchOperations;
import org.springframework.data.elasticsearch.core.SearchHit;
import org.springframework.data.elasticsearch.core.SearchHits;
import org.springframework.data.elasticsearch.core.mapping.IndexCoordinates;

NativeQuery query = NativeQuery.builder()
    .withQuery(q -> q.bool(b -> b
        .filter(f -> f.term(t -> t.field("active")
            .value(FieldValue.of(true))))
        .filter(f -> f.term(t -> t.field("category")
            .value(FieldValue.of("beverage"))))
    ))
    .withSort(Sort.by(Sort.Order.asc("sku")))
    .withPageable(PageRequest.of(0, 10))
    .build();

SearchHits<ProductDocument> hits = operations.search(
    query,
    ProductDocument.class,
    IndexCoordinates.of(index)
);

List<String> ids = hits.getSearchHits().stream()
    .map(SearchHit::getId)
    .toList();

assertThat(ids).containsExactly(
    "SKU-101", "SKU-102", "SKU-105"
);
~~~

The example assumes entity mappings are compatible with `ProductDocument` and the current index. Spring Data `SearchHits` provides total hits, scores, sort values, and related metadata; inspect whichever metadata your service relies on.

## 24. Testing input edge cases at the application layer

Not every edge case should be sent to Elasticsearch. Validate inputs before building queries:

| Input | Behavior to define |
|---|---|
| `null` query text | Omit text condition or return validation error per API |
| Empty/whitespace-only query text | Avoid building a meaningless `match` query |
| Empty category list | Omit filter or return no results per contract |
| Negative page index | Return validation error |
| Zero/negative page size | Return validation error |
| Excessively large page size | Cap or reject |
| Non-allowlisted sort field | Return validation error |
| Invalid sort direction | Return validation error |
| Min price greater than max price | Reject or normalize per contract |
| Start date after end date | Reject |
| Special characters in query string | Escape/validate per chosen parser |
| Array containing `null` | Strip or explicitly reject |

Write unit tests for the layer mapping `SearchRequest` DTOs to Query DSL. These tests are fast and easily cover batches of invalid inputs without starting Elasticsearch.

## 25. Checking query errors and mapping errors

Distinguish three outcomes:

1. Valid query, no matching documents: successful response with empty hits.
2. Valid query, matching documents: response with hits.
3. Invalid query or incompatible field/value: Elasticsearch may return a parsing/validation error.

Do not catch all errors and return an empty list. Doing so turns mapping errors, DSL bugs, and server failures into an apparently valid business result.

Scenarios to test:

- Wrong data type in a `range` query.
- Query builder emitting an incorrect field name.
- Using a `term` query on a `text` field when expecting exact keyword semantics.
- Running a `nested` query on a non-nested field.
- Sorting/aggregating on a field without `doc_values` support.
- Nonexistent analyzer or normalizer.
- Uncreated index or mispointed alias.

Assert errors at the service/controller layer per the API contract while preserving the underlying cause for logging and troubleshooting.

## 26. Determinism and avoiding flaky tests

A query test can pass or fail intermittently if it relies on unguaranteed ordering or shared data:

- Never use current timestamps in fixtures; use fixed timestamps.
- Never rely on ordering when a query has no sort.
- When ordering is required, add a unique tie-breaker.
- Use a separate index per test or isolate tests sequentially.
- Wait for refresh via the API rather than arbitrary sleeps.
- Never call external APIs or depend on production data.
- Pin the Elasticsearch image version in CI.
- Set timeouts long enough for container startup without masking hung tests.
- Delete test indices and resources upon completion.
- Print expected IDs in assertions so failures are easy to read.

If a test fails only when run in parallel, check shared indices, aliases, fixture cleanup, and shared state variables before increasing timeouts.

## 27. Organizing the test suite

Tests can be organized by query behavior:

~~~text
ProductSearchQueryIT
  exactFiltersReturnExpectedIds
  fullTextQueryHandlesVietnameseDiacritics
  boolShouldRequiresMinimumMatchWhenNeeded
  nestedFiltersMustMatchSameVariant
  existsDistinguishesNullFromEmptyKeyword
  dateRangeUsesInclusiveStartExclusiveEnd
  termsQueryMatchesAnyConfiguredTag
  sortUsesUniqueTieBreaker
  paginationHasNoDuplicatesOrGaps
  aggregationReturnsExpectedBucketsAndMetrics
  emptySearchReturnsZeroHits
  invalidInputIsRejectedBeforeSearch
~~~

Each test should verify one primary behavior. Avoid one giant test checking filters, sorting, highlighting, aggregations, and pagination all at once; when it fails, pinpointing the cause is difficult.

## 28. Hands-on lab

**Step 1 — Initialize the test environment**

Create a Spring Boot integration test with Testcontainers. Start Elasticsearch and confirm the client connects.

**Step 2 — Create the index and fixtures**

Create the mapping with the `vi_folded` analyzer, `keyword`, numeric, `date`, and `nested` `variants` fields. Load the five documents from the fixture table.

**Step 3 — Write filter tests**

Verify `category`, `active`, and `price` range. Assertions must compare exact IDs, not just hit counts.

**Step 4 — Write full-text and nested tests**

Verify that querying `ca phe` finds four products. Verify that `color=black AND size=500g` does not match SKU-101.

**Step 5 — Write boundary tests**

Verify `null`/empty `description`, dates from Jan 10 to before Jan 11, exact boundary prices, and `tags` arrays.

**Step 6 — Write sort/pagination tests**

Verify ascending price order with the `sku` tie-breaker. Iterate across three pages and assert no duplicates or missing IDs.

**Step 7 — Write aggregation tests**

Verify category buckets have counts 1 and 4; price stats have count 5, min 80, max 950, sum 1,360, average 272.

**Step 8 — Run the tests repeatedly**

Run the suite individually, run the full suite, and enable parallel execution if supported by the project. Confirm results remain identical across runs.

## 29. Query test review checklist

**Fixtures and mapping**

- [ ] Fixtures have stable IDs and precomputed expected values.
- [ ] Test mappings match the mappings used by the application.
- [ ] Analyzers/normalizers are tested independently.
- [ ] Missing, `null`, empty, and multi-valued fields are included.
- [ ] Exact numeric and time boundary data are included.

**Query semantics**

- [ ] `term` and `match` queries are distinguished.
- [ ] `bool` `must`/`filter`/`should` and `minimum_should_match` are tested.
- [ ] Nested conditions must match the same nested object.
- [ ] Inclusive/exclusive ranges are tested.
- [ ] Sorting includes a unique tie-breaker when stable ordering is required.
- [ ] Pagination has no duplicates or gaps.
- [ ] Aggregations verify keys, `doc_count`, and metrics.
- [ ] Relevance tests do not hardcode unstable scores.

**Test isolation**

- [ ] Elasticsearch version is pinned.
- [ ] Each test uses a dedicated index or explicit cleanup.
- [ ] Refresh is handled explicitly.
- [ ] No reliance on sleep or external data.
- [ ] Tests are repeatable and safe to run in parallel.

**Assertions and errors**

- [ ] Compare ID sets/order according to the contract.
- [ ] Verify total hits and relation when needed.
- [ ] Distinguish zero hits from query errors.
- [ ] Invalid inputs are caught by application-layer validation.
- [ ] Partial results/timeouts have tests if supported by the application.

## 30. Conclusion

Testing Elasticsearch queries must verify results against expected data and actual mapping semantics. A small, fixed fixture set lets you precompute expected IDs and build meaningful boundary cases: Vietnamese diacritics, `null`/empty strings, range boundaries, nested objects, multi-valued fields, tied sorts, pagination, and aggregations.

Unit tests suit verifying how the application builds queries and validates inputs. Integration tests against real Elasticsearch confirm analyzers, mappings, and Query DSL operate properly. Combining both layers keeps the test suite fast for application rules while reliable for real search behavior.

## Official references

- [Elasticsearch — Search your data](https://www.elastic.co/docs/solutions/search)
- [Elasticsearch — Query DSL](https://www.elastic.co/docs/reference/query-languages/query-dsl)
- [Elasticsearch — Match query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-match-query)
- [Elasticsearch — Term query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-term-query)
- [Elasticsearch — Bool query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-bool-query)
- [Elasticsearch — Nested query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-nested-query)
- [Elasticsearch — Exists query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-exists-query)
- [Elasticsearch — Range query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-range-query)
- [Elasticsearch — Sort search results](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/sort-search-results)
- [Elasticsearch — Paginate search results](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/paginate-search-results)
- [Elasticsearch — Aggregations](https://www.elastic.co/docs/explore-analyze/query-filter/aggregations)
- [Elasticsearch — Test framework and integration testing guidance](https://www.elastic.co/guide/en/elasticsearch/reference/current/testing-framework.html)
- [Testcontainers — Elasticsearch module](https://java.testcontainers.org/modules/elasticsearch/)
- [Spring Data Elasticsearch — Search operations](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/template.html)
