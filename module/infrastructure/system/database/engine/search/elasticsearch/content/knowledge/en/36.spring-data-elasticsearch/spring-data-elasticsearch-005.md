# ElasticsearchOperations and NativeQuery for Specialized Queries

This lesson belongs to the **Spring Data Elasticsearch** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module guides using Elasticsearch for indexing, full-text search, and document data analysis, from mappings, analyzers, Query DSL, and relevance scoring to aggregations and vector search. It also covers practicing shard administration, query optimization, security, backups, and connecting via Java or Spring Data Elasticsearch.

Spring Data Elasticsearch provides a domain-model operations layer so applications can work with documents, indices, and queries without manually managing every HTTP request. When queries involve only simple conditions, repositories or `CriteriaQuery` may suffice. When specialized Query DSL features such as nested queries, function scores, aggregations, geo queries, field collapse, or kNN are needed, **ElasticsearchOperations combined with NativeQuery** lets you leverage the full typed builders of the Elasticsearch Java API Client.

This lesson focuses on choosing the right abstraction, building `NativeQuery`, executing via `ElasticsearchOperations`, reading `SearchHits` and aggregation results, handling pagination/streaming, and safely operating complex queries.

## Objectives

After this lesson, you will be able to:

- Distinguish `ElasticsearchOperations`, `DocumentOperations`, `SearchOperations`, and `IndexOperations`.
- Use `ElasticsearchOperations` to save, retrieve, count, and search documents.
- Choose between `CriteriaQuery`, `StringQuery`, and `NativeQuery`.
- Build `bool` queries with `must`, `should`, `must_not`, and `filter`.
- Write nested queries, range queries, aggregations, and vector queries using `NativeQuery`.
- Read `SearchHits`, `SearchHit`, scores, sort values, highlights, and aggregations.
- Paginate data and process large result sets via streaming.
- Control field mappings, aliases, access permissions, and performance.
- Test specialized queries with representative data and cross-check REST DSL.

## 1. ElasticsearchOperations in Spring Data Elasticsearch

### 1.1. Core abstractions

Spring Data Elasticsearch divides operations by Elasticsearch API scope:

| Abstraction | Responsibility | Example |
|---|---|---|
| `ElasticsearchOperations` | Unified entry point for document and search operations | Inject into services for business logic |
| `DocumentOperations` | Save, update, retrieve, and delete documents | `save`, `get`, `delete` |
| `SearchOperations` | Execute queries and return search results | `search`, `count`, `searchForStream`, `multiSearch` |
| `IndexOperations` | Manage index-level metadata | create index, mapping, settings, alias |

`ElasticsearchOperations` is the abstraction typically injected into services. When index-specific management is needed, obtain `IndexOperations` from `operations` using an entity class or `IndexCoordinates`.

### 1.2. Why use Operations instead of calling the client directly?

`ElasticsearchOperations` lets the application work with domain objects and Spring Data result types. This layer coordinates mapping converters, entity metadata, callbacks, and Spring exception translation.

A service can call:

- `save(entity)` to write a document.
- `get(id, Entity.class)` to retrieve a document by ID.
- `delete(id, Entity.class)` to delete a document.
- `search(query, Entity.class, index)` to run a query.
- `count(query, Entity.class, index)` to count matching documents.
- `indexOps(Entity.class)` to obtain index management operations.

When a query requires advanced Elasticsearch APIs, `NativeQuery` brings the Java API Client's Query DSL into this same abstraction.

### 1.3. Operations does not automatically create every index

Having an `ElasticsearchOperations` bean does not mean indices and mappings have already been created. When using Operations directly, the application must proactively create indices/mappings if the deployment workflow requires it.

`IndexOperations` can be used to check and manage indices. Spring Data Elasticsearch also has a mechanism to create indices/mappings on repository initialization if configured. Choose a single place responsible for schema migration to avoid multiple instances altering mappings concurrently at startup.

## 2. Preparing entities and mappings

The running example throughout this lesson is a product catalog. The application needs to search by name, filter by category/status, filter by price and time, and query product variants.

### 2.1. Product entity

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.elasticsearch.annotations.Document;
import org.springframework.data.elasticsearch.annotations.Field;
import org.springframework.data.elasticsearch.annotations.FieldType;
import org.springframework.data.elasticsearch.annotations.InnerField;
import org.springframework.data.elasticsearch.annotations.MultiField;

import java.time.Instant;
import java.util.List;

@Document(indexName = "products")
public class Product {

    @Id
    private String id;

    @MultiField(
        mainField = @Field(type = FieldType.Text, analyzer = "standard"),
        otherFields = {
            @InnerField(suffix = "keyword", type = FieldType.Keyword)
        }
    )
    private String name;

    @Field(type = FieldType.Keyword)
    private String category;

    @Field(type = FieldType.Keyword)
    private String status;

    @Field(type = FieldType.Double)
    private Double price;

    @Field(type = FieldType.Date)
    private Instant createdAt;

    @Field(type = FieldType.Nested)
    private List<ProductVariant> variants;

    // Constructors, getters and setters
}
```

Variants can be mapped as nested documents:

```java
import org.springframework.data.elasticsearch.annotations.Field;
import org.springframework.data.elasticsearch.annotations.FieldType;

public class ProductVariant {

    @Field(type = FieldType.Keyword)
    private String color;

    @Field(type = FieldType.Keyword)
    private String size;

    @Field(type = FieldType.Boolean)
    private Boolean available;

    // Constructors, getters and setters
}
```

`@Document` declares the entity's default index. `@Id` identifies the document ID. `@Field` describes the field type in Elasticsearch. `@MultiField` creates a `text` field and a `keyword` subfield so a single value can serve both full-text search and sorting/aggregations.

If the application uses a field name different from the Java property name, verify the generated mapping and the field name Query DSL must reference. With `NativeQuery`, explicitly write field names according to the actual Elasticsearch mapping.

### 2.2. IndexCoordinates

You can use the default index from `@Document`, or pass `IndexCoordinates` to specify the target index/alias to query:

```java
import org.springframework.data.elasticsearch.core.mapping.IndexCoordinates;

IndexCoordinates products = IndexCoordinates.of("products");
```

Using an alias decouples the service from physical index names. Ensure the mappings of the indices the alias points to are compatible with the entity used to deserialize results.

## 3. Injecting ElasticsearchOperations into a service

Typically Spring Boot or Spring Data Elasticsearch configuration already creates the `ElasticsearchOperations` bean. The service only needs constructor injection:

```java
import org.springframework.data.elasticsearch.core.ElasticsearchOperations;
import org.springframework.data.elasticsearch.core.mapping.IndexCoordinates;
import org.springframework.stereotype.Service;

@Service
public class ProductSearchService {

    private final ElasticsearchOperations operations;
    private final IndexCoordinates productsIndex =
        IndexCoordinates.of("products");

    public ProductSearchService(ElasticsearchOperations operations) {
        this.operations = operations;
    }
}
```

Use the same bean throughout the application lifecycle. Do not create a new template or client per service invocation. If the application needs multiple clusters or multiple client configurations, declare beans with explicit qualifiers and inject the right instance.

## 4. Choosing the right Query type

Spring Data Elasticsearch has three commonly used Query types:

| Query Type | How it is built | When suitable |
|---|---|---|
| `CriteriaQuery` | Chain `Criteria` using Spring Data's Java API | Simple conditions with minimal coupling to Elasticsearch syntax |
| `StringQuery` | Pass a JSON Query DSL string | Fixed JSON queries already exist or externally managed queries need forwarding |
| `NativeQuery` | Use builders from the Elasticsearch Java API Client | Specialized queries, aggregations, nested, vector, collapse, suggest, and Query DSL features |

`CriteriaQuery` is convenient for simple conditions. `StringQuery` preserves raw JSON but is prone to syntax errors, hard to refactor, and lacks type checking when queries evolve. `NativeQuery` fits when fine-grained Query DSL control is needed while still using strongly typed builders.

### 4.1. CriteriaQuery for simple queries

Example finding products by category and price:

```java
import org.springframework.data.elasticsearch.core.query.Criteria;
import org.springframework.data.elasticsearch.core.query.CriteriaQuery;

Criteria criteria = new Criteria("category").is("keyboard")
    .and("price").greaterThanEqual(500000.0)
    .and("price").lessThanEqual(3000000.0);

CriteriaQuery query = new CriteriaQuery(criteria);

var results = operations.search(
    query,
    Product.class,
    productsIndex
);
```

`CriteriaQuery` expresses conditions by property without manually building the entire Query DSL structure. For nested queries or specialized Elasticsearch features, switching to `NativeQuery` is clearer.

### 4.2. NativeQuery uses Elasticsearch Java API Client Query DSL

`NativeQuery` resides in the `org.springframework.data.elasticsearch.client.elc` package. It uses builders from the Elasticsearch Java API Client, allowing it to express query variants that the Criteria API does not fully support.

`NativeQuery` integrates with the new Elasticsearch Java API Client and has been available since Spring Data Elasticsearch 4.4. The examples follow the modern ELC builder style; when applying them, let the Spring Boot/Spring Data BOM manage compatible versions and check the API for your exact project release. Do not mix query types or imports from legacy examples using the High Level REST Client.

Example imports:

```java
import org.springframework.data.elasticsearch.client.elc.NativeQuery;
import org.springframework.data.elasticsearch.core.SearchHits;
```

In the examples below, the `withQuery` lambda receives an Elasticsearch Java API Client builder. You do not need to import Query DSL types separately if you only use builder lambdas.

## 5. Bool queries: combining search and filter conditions

A product query typically has two groups of conditions:

- Conditions that affect relevance score, such as matching the product name.
- Mandatory filter conditions, such as status, category, price, and time.

Use a `bool` query to combine clauses:

- `must`: conditions that must match and can contribute to score.
- `should`: score-boosting conditions or optional conditions depending on `minimum_should_match`.
- `must_not`: excludes documents matching the condition.
- `filter`: mandatory conditions that do not compute relevance score.

### 5.1. Example searching active products

```java
import co.elastic.clients.elasticsearch._types.FieldValue;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.elasticsearch.client.elc.NativeQuery;

NativeQuery query = NativeQuery.builder()
    .withQuery(q -> q.bool(b -> b
        .must(m -> m.match(mm -> mm
            .field("name")
            .query("wireless mechanical keyboard")
        ))
        .filter(f -> f.term(t -> t
            .field("status")
            .value(FieldValue.of("active"))
        ))
        .filter(f -> f.term(t -> t
            .field("category")
            .value(FieldValue.of("keyboard"))
        ))
        .mustNot(mn -> mn.term(t -> t
            .field("brand")
            .value(FieldValue.of("blocked-brand"))
        ))
    ))
    .withPageable(PageRequest.of(0, 20))
    .build();

SearchHits<Product> hits = operations.search(
    query,
    Product.class,
    productsIndex
);
```

The query finds products matching the phrase in their content while keeping only active products in category `keyboard` and excluding brands on the blocked list.

### 5.2. Separating filters from the query

`NativeQuery` also offers `withFilter`. You can use it when the entire main query serves relevance while a group of conditions strictly restricts the document set:

```java
NativeQuery query = NativeQuery.builder()
    .withQuery(q -> q.match(m -> m
        .field("name")
        .query("wireless keyboard")
    ))
    .withFilter(f -> f.bool(b -> b
        .filter(ff -> ff.term(t -> t
            .field("status")
            .value(FieldValue.of("active"))
        ))
        .filter(ff -> ff.term(t -> t
            .field("category")
            .value(FieldValue.of("keyboard"))
        ))
    ))
    .withPageable(PageRequest.of(0, 20))
    .build();
```

Filters do not contribute to score. `term`/`range` filters can generally be processed efficiently by Elasticsearch and have opportunities to leverage the filter cache when appropriate. Do not place exact classification conditions inside a `match` query when business logic requires keyword matching.

### 5.3. When to use should?

Use `should` to boost scores for results satisfying additional criteria:

```java
NativeQuery query = NativeQuery.builder()
    .withQuery(q -> q.bool(b -> b
        .must(m -> m.match(mm -> mm
            .field("name")
            .query("keyboard")
        ))
        .should(s -> s.term(t -> t
            .field("brand")
            .value(FieldValue.of("keychron"))
            .boost(2.0f)
        ))
        .should(s -> s.term(t -> t
            .field("featured")
            .value(FieldValue.of(true))
            .boost(1.5f)
        ))
        .minimumShouldMatch("0")
    ))
    .build();
```

In this example with `must`, the `should` clauses only act as score boosters because `minimumShouldMatch` equals 0. If at least one `should` clause must match, set `minimumShouldMatch("1")` or configure it to fit the query logic.

## 6. Range queries and sorting

Range queries filter over numeric or time intervals. For date fields, use the date range builder:

```java
NativeQuery query = NativeQuery.builder()
    .withQuery(q -> q.bool(b -> b
        .filter(f -> f.range(r -> r.date(d -> d
            .field("createdAt")
            .gte("2026-11-01T00:00:00Z")
            .lt("2026-12-01T00:00:00Z")
        )))
        .filter(f -> f.range(r -> r.number(n -> n
            .field("price")
            .gte(co.elastic.clients.json.JsonData.of(500000))
            .lte(co.elastic.clients.json.JsonData.of(3000000))
        )))
    ))
    .withSort(s -> s.field(f -> f
        .field("createdAt")
        .order(co.elastic.clients.elasticsearch._types.SortOrder.Desc)
    ))
    .withPageable(PageRequest.of(0, 20))
    .build();
```

Using `gte` and `lt` bounds for time ranges usually helps express contiguous intervals without overlap. For example, November starts on day 1 and ends before December 1 in UTC.

Sorting must use a field with a mapping that supports sorting, typically `keyword`, numeric, or `date`. Do not sort directly on a `text` field without an appropriate field such as a `keyword` subfield.

## 7. Nested queries for correlated object arrays

If `variants` is mapped as `nested`, each element is queried within its own object scope. This matters when ensuring conditions match together on the same variant.

Example finding products having a single variant that is both black and in stock:

```java
NativeQuery query = NativeQuery.builder()
    .withQuery(q -> q.nested(n -> n
        .path("variants")
        .query(nq -> nq.bool(b -> b
            .filter(f -> f.term(t -> t
                .field("variants.color")
                .value(FieldValue.of("black"))
            ))
            .filter(f -> f.term(t -> t
                .field("variants.available")
                .value(FieldValue.of(true))
            ))
        ))
    ))
    .build();

SearchHits<Product> hits = operations.search(
    query,
    Product.class,
    productsIndex
);
```

If `variants` is mapped as a regular `object` instead of `nested`, Elasticsearch can match conditions across different elements of the same object array. Therefore, mappings and queries must be designed together.

## 8. Aggregations with NativeQuery

`NativeQuery` can add one or more aggregations via `withAggregation`. This is useful when returning a result list and statistics in a single request.

Example retrieving matching products alongside counts by category and average price:

```java
import co.elastic.clients.elasticsearch._types.aggregations.Aggregation;

NativeQuery query = NativeQuery.builder()
    .withQuery(q -> q.match(m -> m
        .field("name")
        .query("keyboard")
    ))
    .withAggregation("by_category", Aggregation.of(a -> a
        .terms(t -> t
            .field("category")
            .size(20)
        )
    ))
    .withAggregation("average_price", Aggregation.of(a -> a
        .avg(avg -> avg.field("price"))
    ))
    .withPageable(PageRequest.of(0, 10))
    .build();

SearchHits<Product> hits = operations.search(
    query,
    Product.class,
    productsIndex
);
```

The query applies to both hits and aggregations: aggregations only compute statistics over the document set satisfying the query. If an aggregation needs a separate filter, design a `filter` aggregation inside Query DSL instead of assuming `withFilter` scopes aggregations separately.

### 8.1. Reading aggregation metadata

`SearchHits.getAggregations()` returns `AggregationsContainer<?>`. With modern Elasticsearch clients, the implementation is typically `ElasticsearchAggregations`, providing a map of aggregations by name.

```java
import org.springframework.data.elasticsearch.client.elc.ElasticsearchAggregation;
import org.springframework.data.elasticsearch.client.elc.ElasticsearchAggregations;

if (hits.hasAggregations()) {
    ElasticsearchAggregations aggregations =
        (ElasticsearchAggregations) hits.getAggregations();

    ElasticsearchAggregation byCategory =
        aggregations.get("by_category");

    var categoryAggregate =
        byCategory.aggregation().getAggregate();

    // categoryAggregate is a typed Aggregate from the Elasticsearch Java API Client.
    // For terms on keyword, read the sterms() variant;
    // for terms on numeric fields, read the lterms() or corresponding variant.
}
```

`Aggregate` is a union type; which variant to read depends on the aggregation type and field mapping. For `terms` aggregations on `keyword`, results are typically string terms. For numeric terms, the bucket type differs. Do not cast all aggregation results into the same bucket type.

If the application supports multiple index types or schema versions, check the aggregation name and variant before reading. Convert results into application report DTOs instead of letting the controller layer depend directly on Elasticsearch models.

### 8.2. Aggregation-only queries

If only metrics are needed without returning a document list, limit hit count using `withMaxResults(0)` and read only aggregations:

```java
NativeQuery query = NativeQuery.builder()
    .withQuery(q -> q.matchAll(m -> m))
    .withAggregation("by_category", Aggregation.of(a -> a
        .terms(t -> t.field("category").size(20))
    ))
    .withMaxResults(0)
    .build();
```

Aggregations can consume significant resources when cardinality is high or buckets are deeply nested. Set `size`, bucket limits, and filters appropriate to the business scope.

## 9. Other specialized queries

### 9.1. Geo queries

`NativeQuery` can use geographical query builders from the Elasticsearch Java API Client, such as geo distance, geo bounding box, or geo shape. The source field must have a suitable mapping such as `geo_point` or `geo_shape`.

A query finding stores within a radius around a user's location needs to specify:

- Geographic field and mapping type.
- Center coordinates.
- Radius and unit.
- Distance sorting if ranking nearest results is required.
- Additional business conditions such as open status or category.

Do not use input coordinates directly without validating latitude/longitude ranges and tenant data access permissions.

### 9.2. Highlighting

For full-text search, highlighting helps the UI display snippets containing matched terms. `NativeQuery` inherits highlight configuration capabilities from Spring Data's query builder.

Highlights are search result metadata, not part of the original entity data. Read highlights from `SearchHit` and render them safely in the UI; do not treat HTML fragments returned by search as trusted content to inject directly into the page.

### 9.3. Field collapse

Field collapse returns a representative result per value of a field, such as one product per brand or one article per group. The collapse field must meet sorting and mapping requirements. If multiple results per group or deep bucket pagination are required, consider `composite` aggregations or an alternative data design.

### 9.4. kNN vector search

Spring Data Elasticsearch versions support `NativeQuery.withKnnSearches` starting in 5.4. Exact configuration depends on the client version and vector mapping type.

Approximate vector search example:

```java
import java.util.List;

List<Float> queryVector = embeddingService.embed(
    "wireless keyboard for office"
);

NativeQuery query = NativeQuery.builder()
    .withKnnSearches(knn -> knn
        .field("embedding")
        .queryVector(queryVector)
        .k(10)
        .numCandidates(100)
    )
    .build();

SearchHits<Product> hits = operations.search(
    query,
    Product.class,
    productsIndex
);
```

The `embedding` field must be appropriately mapped and documents must hold vectors generated by the same embedding pipeline. A larger `numCandidates` can improve search quality at higher cost. Evaluate recall, latency, and resource usage with real data.

Vector search can be combined with filters on category, tenant, or status. Verify kNN filter support for your Elasticsearch version and query type.

## 10. Executing queries and reading SearchHits

### 10.1. SearchHits and SearchHit

`operations.search(...)` returns `SearchHits`, not just a list of entities. Each `SearchHit` contains metadata for a single result:

- Document ID.
- Score.
- Sort values.
- Highlight fields.
- Inner hits if used by the query.
- Entity mapped to the Java type.

`SearchHits` provides request-wide metadata:

- Total hits and total hits relation.
- Max score.
- List of `SearchHit` objects.
- Aggregations and suggest results.
- Execution duration.
- Search shard statistics if present.

Example iterating over results:

```java
SearchHits<Product> hits = operations.search(
    query,
    Product.class,
    productsIndex
);

System.out.println("Total hits: " + hits.getTotalHits());
System.out.println("Relation: " + hits.getTotalHitsRelation());
System.out.println("Max score: " + hits.getMaxScore());
System.out.println("Duration: " + hits.getExecutionDuration());

for (var hit : hits.getSearchHits()) {
    Product product = hit.getContent();

    System.out.println("ID: " + hit.getId());
    System.out.println("Score: " + hit.getScore());
    System.out.println("Name: " + product.getName());
    System.out.println("Highlights: " + hit.getHighlightFields());
}
```

The total hits relation may indicate an exact count or only a lower bound depending on how Elasticsearch was asked to count. If a business API requires exact counts, configure `track_total_hits` appropriately and weigh the cost.

### 10.2. When only entities are needed

If scores, highlights, or aggregations are not needed, `SearchHits` can be converted to a content list:

```java
List<Product> products = hits.getSearchHits()
    .stream()
    .map(hit -> hit.getContent())
    .toList();
```

Keep `SearchHits` in the service layer when controllers or business logic need scores, total hits, execution duration, or other metadata.

## 11. Pagination and large result sets

### 11.1. Standard pagination

`NativeQuery` supports `Pageable`:

```java
NativeQuery query = NativeQuery.builder()
    .withQuery(q -> q.matchAll(m -> m))
    .withPageable(PageRequest.of(0, 25))
    .build();

SearchHits<Product> firstPage = operations.search(
    query,
    Product.class,
    productsIndex
);
```

Offset pagination suits early pages with moderate page sizes. Elasticsearch caps total retrievable results via `from`/`size` with `index.max_result_window`, typically defaulting to 10,000. Raising the limit is not an optimal solution for deep pagination.

### 11.2. Search after and Point in Time

For large datasets requiring sequential traversal, `search_after` combined with Point in Time (PIT) is usually a better fit than offset pagination. `NativeQuery` inherits properties such as `sort`, `searchAfter`, and `pointInTime` from `BaseQuery`.

General workflow:

1. Open a PIT for the target index.
2. Build a query with a deterministic sort, including a unique tie-breaker.
3. Extract the sort values from the last hit of the page.
4. Pass those sort values as `search_after` for the next page.
5. Continue until no more results remain.
6. Close the PIT in a `finally` or `try/finally` block to release resources.

PIT preserves a consistent view of data during traversal. It consumes resources and must be closed upon completion. Do not keep PITs open too long or create too many PITs concurrently.

### 11.3. Streaming with SearchHitsIterator

`SearchOperations` provides `searchForStream` to read results in batches. This iterator uses a scroll context and must be closed.

```java
import org.springframework.data.elasticsearch.core.SearchHitsIterator;

try (SearchHitsIterator<Product> iterator =
         operations.searchForStream(
             query,
             Product.class,
             productsIndex
         )) {

    while (iterator.hasNext()) {
        Product product = iterator.next().getContent();
        process(product);
    }
}
```

Do not collect an entire large dataset into an `ArrayList` if the goal is reducing memory usage. Process each hit and ensure the iterator is closed even if processing throws an exception.

Scroll fits certain batch/export tasks. For interactive deep pagination or workloads needing a consistent snapshot, consider `search_after` + PIT.

## 12. Multi-search and splitting queries

When a dashboard needs multiple independent widgets, multiple queries can be sent in a single `multi-search` instead of sequentially issuing separate search requests.

Example queries might include:

- List of matching products.
- Counts by category.
- Average price by brand.
- Count of active products.

`SearchOperations` provides `multiSearch` taking a list of queries and entity classes. Use the same `IndexCoordinates` when queries target the same index, or the overload taking a list of indices if each query needs a separate source.

Multi-search reduces round-trips at the application layer but does not make each query free. Every sub-search still consumes shard resources. Limit the number of queries per batch and measure total duration.

## 13. Optimizing NativeQuery

### 13.1. Fetch only required fields

If an entity is large while the screen only needs a few fields, use source filtering or appropriate fields/doc values. This reduces network transfer and deserialization overhead.

Do not disable `_source` arbitrarily if the application needs to map documents back to domain entities or use update/reindex later.

### 13.2. Put filter conditions in filter context

Conditions like tenant, status, category, and time ranges usually do not need scoring. Using `filter` separates relevance from filtering logic and can improve execution efficiency.

Always enforce tenant filters in the server-side service layer or via Elasticsearch security mechanisms. Do not trust a `tenantId` sent by the client without verifying it against the authenticated principal.

### 13.3. Controlling aggregations

- Group only on suitable `keyword`/numeric/date fields.
- Set `size` on `terms` aggregations.
- Use `composite` aggregations when paginating large bucket sets.
- Avoid multiple high-cardinality nested levels unless necessary.
- Separate aggregation-only queries from queries returning many documents.
- Verify cardinality results if business logic requires exact counts.

### 13.4. Bounding pagination and timeouts

Set page sizes according to payload size and UX. Do not let clients arbitrarily request tens of thousands of results. Set timeouts at both the query level and HTTP/service layers to prevent requests from hanging indefinitely.

A search timeout does not mean every shard stopped immediately. Monitor partial results and shard failures if the application requires strict completeness.

### 13.5. Monitoring actual queries

Use slow logs, search stats, application tracing, and metrics to identify slow queries. Log query names, index aliases, execution durations, page sizes, and error statuses; avoid logging sensitive data or full queries containing personal information.

The profile API can be used in test environments to analyze query plans, but do not enable profiling for every production request due to its overhead.

## 14. Security and query control

`NativeQuery` has high expressive power, so the service layer must restrict what end users are permitted to request.

- Never accept an arbitrary Query DSL object from an HTTP request and forward it straight to Elasticsearch.
- Allowlist fields permitted for sorting, filtering, aggregating, and highlighting.
- Validate data types, time ranges, page sizes, and ID lists.
- Inject tenant filters from server-side authenticated context.
- Use index privileges and DLS/FLS when cluster-level security boundaries are required.
- Do not let specialized query APIs become a bypass around repository or service authorization.
- Restrict service account permissions to actual required indices and operations.

Alias filters do not replace security policies. Application-built query filters also do not replace DLS when data must be protected across multiple direct client types.

## 15. Error handling when running Operations

| Symptom | Possible cause | Resolution |
|---|---|---|
| Field not found or query error | Mapping lacks field or wrong name | Read mapping and verify actual field names |
| Query returns empty | Overly strict filter, keyword/text mismatch, or wrong timezone | Cross-check request DSL and sample documents |
| Nested query returns no results | Field mapped as `object` instead of `nested` | Check mapping and redesign index if needed |
| Aggregation has no buckets | Field lacks doc values or query filters out all data | Check mapping, filters, and sample documents |
| Sort error | Sorting on `text` field without `keyword` subfield | Use a `keyword` field or suitable mapping |
| Too many buckets | High-cardinality aggregation or excessive `size` | Reduce buckets, filter, or use `composite` |
| Circuit breaker | Query/aggregation exceeds resource limits | Reduce cardinality, concurrency, and page size |
| Connection/timeout | Slow cluster or network | Check health, timeouts, connection pool, and retries |
| Mapping exception | Entity mapping does not match existing index | Check `@Field`, converters, and schema migration |

Spring Data translates many client errors into corresponding `DataAccessException` types. Categorize errors by root cause: validation/mapping, authorization, conflict, timeout, or cluster overload. Only retry transient errors; do not endlessly retry queries with invalid fields or missing permissions.

## 16. Testing specialized queries

### 16.1. Testing logic

For each `NativeQuery`, prepare representative documents covering:

- A document matching all conditions.
- A document matching the `match` clause but failing a `filter`.
- A document with missing or null fields.
- A document with multiple nested elements.
- Documents sitting right on range boundaries.
- Documents with varying keyword casing if a normalizer is used.

Verify `SearchHits`, scores, sort values, and aggregations separately. Do not assert only ID lists when queries involve relevance or aggregations.

### 16.2. Mapping and integration testing

Tests should run against an Elasticsearch version matching the deployment environment. Use dedicated indices for tests, create mappings before loading fixtures, and clean up test indices afterward.

Verify:

- Query builders produce expected results.
- Mapping converters map entities and fields accurately.
- Aliases or `IndexCoordinates` target the intended index.
- Nested queries preserve object relationships.
- Aggregations return expected buckets/metrics.
- PIT/streaming resources are closed when tests finish.
- Mapping and permission errors are handled appropriately.

Mocking `ElasticsearchOperations` fits testing service logic and how services construct/dispatch queries. Mocking does not prove Elasticsearch executes the Query DSL properly; integration tests are required for specialized queries.

## 17. Hands-on exercise

Build a catalog search service with the following features:

1. Create a `Product` entity with `name`, `category`, `status`, `price`, `createdAt`, and nested `variants`.
2. Inject `ElasticsearchOperations` into `ProductSearchService`.
3. Write a `CriteriaQuery` for category and price range filtering.
4. Write a `NativeQuery` `bool` query to search products by name and filter status/category.
5. Write a `nested` query to find an in-stock black variant.
6. Add a date range query and sort by `createdAt`.
7. Add a `terms` aggregation by `category` and an average `price` aggregation.
8. Read `SearchHits` and map scores, total hits, and duration into a DTO.
9. Use `SearchHitsIterator` to export a large dataset in batches.
10. Add a kNN query if your Spring Data Elasticsearch version and vector mapping support it.
11. Write integration tests for each positive and negative case.
12. Measure query duration and tune filters, page sizes, and aggregation sizes.

### Discussion questions

- When is `ElasticsearchOperations` a better fit than a repository?
- How do `CriteriaQuery` and `NativeQuery` differ in expressive power?
- Why does `NativeQuery` use builders from the Elasticsearch Java API Client?
- When should `withFilter` be used instead of `must`?
- Why does a nested query require a `nested` mapping?
- What information does `SearchHits` hold beyond a list of entities?
- When is total hits only a lower bound?
- Why can aggregations return results even when the hit list is empty?
- When should `search_after` + PIT be used instead of `PageRequest`?
- Why must `SearchHitsIterator` be closed?
- How does multi-search reduce round-trips while still incurring shard costs?
- How do you ensure `NativeQuery` never bypasses tenant authorization?

## 18. Production checklist

- [ ] `ElasticsearchOperations` is injected as a shared bean.
- [ ] Entity mapping and target index/alias are clearly defined.
- [ ] `CriteriaQuery` or `NativeQuery` is chosen according to complexity.
- [ ] Correct `NativeQuery` package for the Elasticsearch Java Client integration is used.
- [ ] `must`/`should`/`must_not`/`filter` are properly distinguished.
- [ ] Nested queries are verified to match `nested` mappings.
- [ ] Page size, sort fields, and aggregation size are bounded.
- [ ] Total hits tracking and timeouts are controlled per API requirements.
- [ ] `SearchHits` metadata and aggregation results are handled with proper types.
- [ ] `SearchHitsIterator` and PITs are closed after use.
- [ ] Late/partial results and shard failures are checked when needed.
- [ ] Tenant filters and authorization are enforced server-side.
- [ ] Service account permissions are restricted and raw Query DSL is never accepted from clients.
- [ ] Integration tests exist on a compatible Elasticsearch version.
- [ ] Query latency, slow logs, failures, and circuit breakers are monitored.

## 19. References

- [Spring Data Elasticsearch — Elasticsearch Operations](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/template.html)
- [Spring Data Elasticsearch — Object Mapping](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/object-mapping.html)
- [Spring Data Elasticsearch — Miscellaneous Operation Support](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/misc.html)
- [NativeQuery API](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/client/elc/NativeQuery.html)
- [NativeQueryBuilder API](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/client/elc/NativeQueryBuilder.html)
- [ElasticsearchOperations API](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/core/ElasticsearchOperations.html)
- [SearchOperations API](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/core/SearchOperations.html)
- [SearchHits API](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/core/SearchHits.html)

`ElasticsearchOperations` provides a unified domain operations layer for Spring applications. `NativeQuery` extends that capability with the full typed Query DSL of the Elasticsearch Java API Client. By choosing the right query abstraction, reading `SearchHits` completely, controlling filters/aggregations, and properly managing pagination/streaming, applications can implement specialized queries while preserving Spring Data Elasticsearch's service structure, mappings, and security controls.
