# Building Typed Query DSL and Conditional Queries

When an application searches across multiple criteria, the query often changes based on user input. Users might enter keywords, select a category, pick multiple brands, set a price range, filter by stock availability, or restrict a date range. Assembling JSON via string concatenation quickly makes code hard to read, prone to bracket errors, and difficult to validate input values.

The Elasticsearch Java API Client provides typed models and builders for Query DSL. Instead of building JSON manually, the application constructs a `Query` object, combines conditions using `bool`, and passes that object to the Search API. This allows the IDE to suggest structure, the compiler to check request data types, and code to be factored into small, reusable condition blocks.

Key point to remember: the client validates the Java structure of the request, but cannot verify whether every field name exists in the mapping or whether that field has the right type on the cluster. Field names are still strings. Therefore, mapping design, input validation, and query testing remain mandatory parts of the application.

## 1. Query DSL and the Java API Client Type Model

Query DSL is a JSON structure describing search criteria. The following example requires documents to have `status` equal to `published` and `published_at` on or after January 1, 2026:

```json
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "published" } },
        { "range": { "published_at": { "gte": "2026-01-01" } } }
      ]
    }
  }
}
```

In the Java API Client, Query DSL variants are represented by the `Query` type. This is a tagged union: at any given time, a `Query` object holds one concrete query kind such as `term`, `match`, `range`, `bool`, `nested`, or `exists`.

For example, `TermQuery` is a standalone type, and to pass it into the Search API we convert it to a `Query` variant:

```java
import co.elastic.clients.elasticsearch._types.query_dsl.Query;
import co.elastic.clients.elasticsearch._types.query_dsl.TermQuery;

Query statusQuery = TermQuery.of(t -> t
    .field("status")
    .value("published")
)._toQuery();
```

You can write it directly using the `Query` builder:

```java
Query statusQuery = Query.of(q -> q
    .term(t -> t
        .field("status")
        .value(v -> v.stringValue("published"))
    )
);
```

Both approaches produce the same query. The first is useful when storing a child query in a separate variable; the second is concise when the structure does not need to be reused.

### 1.1. What does strongly typed mean?

The Java API Client provides dedicated types for requests, responses, and each Query DSL branch. For example:

| Component | Common Java type | Purpose |
|---|---|---|
| General query | `Query` | Represents one Query DSL variant |
| Full-text search | `MatchQuery`, `MultiMatchQuery` | Analyzes text and searches by terms |
| Exact comparison | `TermQuery`, `TermsQuery` | Matches indexed terms |
| Value range | `RangeQuery` | Filters numbers, dates, or terms by range |
| Logical combination | `BoolQuery` | Combines `must`, `filter`, `should`, and `must_not` |
| Nested query | `NestedQuery` | Searches inside object arrays mapped as `nested` |
| Field value | `FieldValue` | Represents string, number, boolean, or JSON values |

Once built, request and query objects are immutable. Builders used to construct them are mutable and not thread-safe. Do not reuse a builder after `build()` has been called; create a new builder for the next object. Lambda builders let you write nested structures without calling `new Builder()` at every level.

### 1.2. Inspecting Query variants

Because `Query` is a tagged union, the client provides methods to inspect the active query type:

```java
if (statusQuery.isTerm()) {
    String field = statusQuery.term().field();
    System.out.println("Term field: " + field);
}

System.out.println("Query kind: " + statusQuery._kind());
```

Only call accessors such as `term()`, `bool()`, or `range()` after confirming the matching variant via `isTerm()`, `isBool()`, or `_kind()`. Calling an accessor for a different variant throws `IllegalStateException`.

## 2. Preparing Sample Mapping and Data

Examples in this lesson use a `products` index with product data. The mapping separates fields used for full-text search from fields used for exact filtering, and declares `offers` as `nested` to illustrate conditions evaluated on the same array element.

```http
PUT /products
{
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "tenant_id": { "type": "keyword" },
      "name": {
        "type": "text",
        "fields": {
          "keyword": { "type": "keyword" }
        }
      },
      "description": { "type": "text" },
      "category": { "type": "keyword" },
      "brand": { "type": "keyword" },
      "price": { "type": "double" },
      "stock": { "type": "long" },
      "active": { "type": "boolean" },
      "created_at": { "type": "date" },
      "tags": { "type": "keyword" },
      "offers": {
        "type": "nested",
        "properties": {
          "seller_id": { "type": "keyword" },
          "price": { "type": "double" },
          "available": { "type": "boolean" }
        }
      }
    }
  }
}
```

A sample document might look like:

```json
{
  "product_id": "P-1001",
  "tenant_id": "tenant-01",
  "name": "Tai nghe Bluetooth chống ồn X200",
  "description": "Tai nghe không dây có chống ồn chủ động",
  "category": "audio",
  "brand": "Acme",
  "price": 1290000,
  "stock": 12,
  "active": true,
  "created_at": "2026-10-15T08:30:00Z",
  "tags": ["bluetooth", "wireless", "noise-cancelling"],
  "offers": [
    { "seller_id": "S-01", "price": 1250000, "available": true },
    { "seller_id": "S-02", "price": 1190000, "available": false }
  ]
}
```

Fields such as `category`, `brand`, `active`, `stock`, and `price` are typically suited for filter context. Fields `name` and `description` are suited for full-text queries. Do not use `term` to search phrases on a `text` field; the analyzer may have tokenized and normalized the content. For exact name comparisons, use `name.keyword`.

## 3. Setting Up the Client and Application Data Types

Official documentation currently uses Java 17 or higher for Java API Client 9.x. The client version should match the Elasticsearch server branch; a client does not automatically understand new server features unless that client version was released with support for them.

Maven dependency example:

```xml
<dependency>
    <groupId>co.elastic.clients</groupId>
    <artifactId>elasticsearch-java</artifactId>
    <version>${elasticsearch.version}</version>
</dependency>
```

Set the version matching your server in your project's dependency management. Client connection setup and transport lifecycles were covered in the connection configuration lesson; the sections below assume the application already has a shared `ElasticsearchClient`.

Declare the data type for deserializing `_source`:

```java
import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.List;

public record ProductDocument(
    @JsonProperty("product_id")
    String productId,
    String name,
    String description,
    String category,
    String brand,
    Double price,
    Long stock,
    Boolean active,
    @JsonProperty("created_at")
    String createdAt,
    List<String> tags
) {}
```

If Java property names differ from JSON field names, configure Jackson mappings accordingly, e.g., `@JsonProperty("product_id")`. You can use a dedicated DTO class for documents instead of coupling business entities directly to the index structure.

## 4. Basic Queries and Choosing the Right Query Type

The Java API Client provides builders for each query type. Choosing a query should be based on the mapping and business intent.

| Query | When to use | Commonly suitable fields |
|---|---|---|
| `term` | Exact value, unanalyzed string | `keyword`, boolean, numeric |
| `terms` | One of multiple exact values | `keyword`, enum |
| `match` | Searching content processed by an analyzer | `text` |
| `multi_match` | Searching the same content across multiple fields | Multiple `text` fields |
| `range` | Filtering numeric, date, or ordered term ranges | Numeric, `date`, appropriately ordered `keyword` |
| `exists` | Field has an indexed value | Any field supporting `exists` |
| `prefix` / `wildcard` | Prefix or term pattern matching | Usually `keyword` |
| `nested` | Conditions on objects inside a nested array | Fields mapped as `nested` |

### 4.1. Term query for exact match

```java
Query byBrand = Query.of(q -> q
    .term(t -> t
        .field("brand")
        .value(FieldValue.of("Acme"))
    )
);
```

`FieldValue` is a tagged union representing scalar values such as string, number, or boolean. Use the appropriate overload so the compiler selects the right type:

```java
FieldValue stringValue = FieldValue.of("Acme");
FieldValue numericValue = FieldValue.of(1290000.0);
FieldValue booleanValue = FieldValue.of(true);
```

A `term` query does not run the analyzer on the input string. If `brand` is indexed as `keyword` with value `Acme`, querying `Acme` will match; querying `acme` may not match because exact terms are normally case-sensitive.

### 4.2. Terms query for a list of values

```java
import co.elastic.clients.elasticsearch._types.FieldValue;
import java.util.List;

List<FieldValue> brands = List.of(
    FieldValue.of("Acme"),
    FieldValue.of("Northwind"),
    FieldValue.of("Contoso")
);

Query byBrands = Query.of(q -> q
    .terms(t -> t
        .field("brand")
        .terms(v -> v.value(brands))
    )
);
```

A `terms` query matches documents if the field contains at least one value in the list. If the input list is empty, usually omit this condition from a dynamic query rather than sending an empty `terms` query.

### 4.3. Match query for full-text

```java
String text = "tai nghe chống ồn";

Query byName = Query.of(q -> q
    .match(m -> m
        .field("name")
        .query(text)
    )
);
```

A `match` query analyzes the query text using the field's analyzer. This is the common choice for searchable text content. You can configure `operator`, `minimumShouldMatch`, `fuzziness`, and other options based on search quality requirements.

### 4.4. Multi-match query across multiple fields

```java
Query byText = Query.of(q -> q
    .multiMatch(m -> m
        .query("tai nghe Bluetooth")
        .fields("name^3", "description")
    )
);
```

`name^3` boosts the weight of `name` relative to `description`. Boosting affects the relevance score; it does not alter mandatory filter conditions.

### 4.5. Typed Range queries

In Java API Client 9.x, `RangeQuery` has variants for numbers, long integers, dates, and terms. Choose the variant matching the mapping:

```java
Query priceRange = Query.of(q -> q
    .range(r -> r
        .number(n -> n
            .field("price")
            .gte(500000.0)
            .lte(2000000.0)
        )
    )
);

Query stockRange = Query.of(q -> q
    .range(r -> r
        .longNumber(n -> n
            .field("stock")
            .gt(0L)
        )
    )
);

Query createdAfter = Query.of(q -> q
    .range(r -> r
        .date(d -> d
            .field("created_at")
            .gte("2026-01-01T00:00:00Z")
        )
    )
);
```

The operators `gt`, `gte`, `lt`, and `lte` mean greater than, greater than or equal to, less than, and less than or equal to, respectively. Choose open or closed bounds according to business rules; date intervals are often easier to manage using an inclusive start bound and an exclusive end bound.

### 4.6. Exists query

```java
Query hasDescription = Query.of(q -> q
    .exists(e -> e.field("description"))
);
```

`exists` checks whether a field has an indexed value. A `null` value, empty array, or missing field normally produces no indexed value; exact behavior also depends on the mapping and `null_value`.

## 5. Combining Conditions with Bool Query

A `bool` query is the foundation for conditional queries. It has four clause groups:

| Clause | Logic | Affects score | Example |
|---|---|---|---|
| `must` | AND | Yes | Product name must match search keywords |
| `filter` | AND | No | Category, status, price range |
| `should` | OR or score boost | Yes | Preferred brands or secondary keywords |
| `must_not` | NOT | No | Exclude hidden or discontinued products |

Example: find products whose name matches, belonging to category `audio`, active, and in stock:

```java
Query query = Query.of(q -> q
    .bool(b -> b
        .must(m -> m
            .match(mm -> mm
                .field("name")
                .query("tai nghe Bluetooth")
            )
        )
        .filter(f -> f
            .term(t -> t
                .field("category")
                .value("audio")
            )
        )
        .filter(f -> f
            .term(t -> t
                .field("active")
                .value(true)
            )
        )
        .filter(f -> f
            .range(r -> r
                .longNumber(n -> n
                    .field("stock")
                    .gt(0L)
                )
            )
        )
    )
);
```

`filter` clauses are mandatory but do not participate in relevance score calculation. `must` clauses are both mandatory and contribute to the score. For catalog search, most structural conditions such as category, brand, active, stock, and price belong in filter context; search text belongs in query context.

### 5.1. Excluding with must_not

```java
Query excludeInactive = Query.of(q -> q
    .bool(b -> b
        .filter(f -> f.term(t -> t.field("category").value("audio")))
        .mustNot(m -> m.term(t -> t.field("active").value(false)))
    )
);
```

`must_not` excludes documents matching the condition. For fields that might be missing, define the business rule clearly: should a document missing `active` be treated as inactive or not? If you need to require the field to be present, combine `exists` with the appropriate condition.

### 5.2. Should and minimum_should_match

`should` can boost scores for results matching one of the options. If a `bool` query has `should` clauses and no `must` or `filter` clauses, at least one `should` must match by default. When a `bool` query already has `must` or `filter`, `minimum_should_match` defaults to `0`, meaning `should` clauses are purely optional. If you want to require at least one `should` clause to match, explicitly set `minimumShouldMatch("1")`.

```java
Query brandPreference = Query.of(q -> q
    .bool(b -> b
        .filter(f -> f.term(t -> t.field("category").value("audio")))
        .should(s -> s.term(t -> t.field("brand").value("Acme")))
        .should(s -> s.term(t -> t.field("brand").value("Northwind")))
        .minimumShouldMatch("1")
    )
);
```

The example above requires products to belong to category `audio` and have brand equal to `Acme` or `Northwind`. If `minimumShouldMatch("1")` were omitted, the two brand conditions would only boost scores; `audio` products from other brands could still appear.

## 6. Building Reusable Query Objects

A large query should be broken down into smaller business-focused queries. Each child query can be unit-tested independently and combined via a `bool` query.

```java
Query textQuery = Query.of(q -> q
    .multiMatch(m -> m
        .query("wireless headphones")
        .fields("name^3", "description")
    )
);

Query activeFilter = Query.of(q -> q
    .term(t -> t.field("active").value(true))
);

Query priceFilter = Query.of(q -> q
    .range(r -> r
        .number(n -> n.field("price").gte(500000.0).lte(3000000.0))
    )
);

Query catalogQuery = Query.of(q -> q
    .bool(b -> b
        .must(textQuery)
        .filter(activeFilter)
        .filter(priceFilter)
    )
);
```

Once built, `Query` is immutable and can be reused across multiple requests. Do not share mutable builders across threads. For tenant or access-control conditions, add mandatory filters in the repository/service layer so callers cannot accidentally omit them.

## 7. Building Dynamic Queries from Search Criteria

In real applications, every filter is optional. A user may enter only keywords, pick only a category, or combine multiple criteria. Do not enumerate every query combination with nested `if/else` branches. Create `must` and `filter` lists, append queries when criteria have values, and assemble the lists into a `bool` query.

### 7.1. Declaring Search Criteria

```java
import java.time.Instant;
import java.util.List;

public record ProductSearchCriteria(
    String text,
    String category,
    List<String> brands,
    Double minPrice,
    Double maxPrice,
    Boolean inStock,
    Instant createdAfter
) {}
```

`Boolean inStock` has three states: `true` means only in-stock products; `false` means only out-of-stock products; `null` means do not filter by stock. This is a common representation for optional conditions.

### 7.2. Writing a Query Builder from Criteria

```java
import co.elastic.clients.elasticsearch._types.FieldValue;
import co.elastic.clients.elasticsearch._types.query_dsl.Query;

import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class ProductQueryFactory {

    public Query build(ProductSearchCriteria criteria, String tenantId) {
        validate(criteria);
        if (!hasText(tenantId)) {
            throw new IllegalArgumentException("tenantId is required");
        }

        List<Query> must = new ArrayList<>();
        List<Query> filters = new ArrayList<>();

        // Tenant scope is obtained from the authenticated security context.
        filters.add(Query.of(q -> q
            .term(t -> t.field("tenant_id").value(tenantId))
        ));

        if (hasText(criteria.text())) {
            must.add(Query.of(q -> q
                .multiMatch(m -> m
                    .query(criteria.text().trim())
                    .fields("name^3", "description")
                )
            ));
        }

        if (hasText(criteria.category())) {
            filters.add(Query.of(q -> q
                .term(t -> t
                    .field("category")
                    .value(criteria.category().trim())
                )
            ));
        }

        if (criteria.brands() != null && !criteria.brands().isEmpty()) {
            List<FieldValue> brandValues = criteria.brands().stream()
                .filter(ProductQueryFactory::hasText)
                .map(String::trim)
                .map(FieldValue::of)
                .toList();

            if (!brandValues.isEmpty()) {
                filters.add(Query.of(q -> q
                    .terms(t -> t
                        .field("brand")
                        .terms(v -> v.value(brandValues))
                    )
                ));
            }
        }

        if (criteria.minPrice() != null || criteria.maxPrice() != null) {
            filters.add(Query.of(q -> q
                .range(r -> r
                    .number(n -> {
                        n.field("price");
                        if (criteria.minPrice() != null) {
                            n.gte(criteria.minPrice());
                        }
                        if (criteria.maxPrice() != null) {
                            n.lte(criteria.maxPrice());
                        }
                        return n;
                    })
                )
            ));
        }

        if (Boolean.TRUE.equals(criteria.inStock())) {
            filters.add(Query.of(q -> q
                .range(r -> r.longNumber(n -> n
                    .field("stock")
                    .gt(0L)
                ))
            ));
        } else if (Boolean.FALSE.equals(criteria.inStock())) {
            filters.add(Query.of(q -> q
                .range(r -> r.longNumber(n -> n
                    .field("stock")
                    .lte(0L)
                ))
            ));
        }

        if (criteria.createdAfter() != null) {
            filters.add(Query.of(q -> q
                .range(r -> r.date(d -> d
                    .field("created_at")
                    .gte(criteria.createdAfter().toString())
                ))
            ));
        }

        return Query.of(q -> q.bool(b -> {
            if (!must.isEmpty()) {
                b.must(must);
            }
            if (!filters.isEmpty()) {
                b.filter(filters);
            }
            return b;
        }));
    }

    private void validate(ProductSearchCriteria criteria) {
        Objects.requireNonNull(criteria, "criteria is required");

        if (hasText(criteria.text()) && criteria.text().length() > 200) {
            throw new IllegalArgumentException("text must be <= 200 characters");
        }
        if (criteria.brands() != null && criteria.brands().size() > 50) {
            throw new IllegalArgumentException("at most 50 brands are allowed");
        }
        if (criteria.minPrice() != null
                && (!Double.isFinite(criteria.minPrice()) || criteria.minPrice() < 0)) {
            throw new IllegalArgumentException("minPrice must be finite and >= 0");
        }
        if (criteria.maxPrice() != null
                && (!Double.isFinite(criteria.maxPrice()) || criteria.maxPrice() < 0)) {
            throw new IllegalArgumentException("maxPrice must be finite and >= 0");
        }
        if (criteria.minPrice() != null && criteria.maxPrice() != null
                && criteria.minPrice() > criteria.maxPrice()) {
            throw new IllegalArgumentException("minPrice must be <= maxPrice");
        }
    }

    private static boolean hasText(String value) {
        return value != null && !value.isBlank();
    }
}
```

Key aspects of this builder:

- Each criterion is translated into an independent `Query`.
- Full-text conditions go into `must`; structural conditions go into `filter`.
- No `terms` query is created when the brand list is empty.
- Range queries add only bounds that have values; `null` is not sent to the builder.
- The tenant filter is always added using `tenantId` obtained from the security context; callers cannot choose a tenant via the request body.
- If a single-tenant application wants to allow queries with no criteria, it can intentionally use `match_all`. For multi-tenant applications, keep mandatory tenant/visibility filters even when no search criteria are supplied.
- Validation checks price range validity before sending the request.

### 7.3. Calling the Search API with a dynamically built Query

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.query_dsl.Query;
import co.elastic.clients.elasticsearch.core.SearchResponse;

public class ProductSearchService {

    private final ElasticsearchClient client;
    private final ProductQueryFactory queryFactory;

    public ProductSearchService(
            ElasticsearchClient client,
            ProductQueryFactory queryFactory) {
        this.client = client;
        this.queryFactory = queryFactory;
    }

    public SearchResponse<ProductDocument> search(
            ProductSearchCriteria criteria,
            String tenantId) throws java.io.IOException {

        // tenantId must come from the authenticated security context.
        Query query = queryFactory.build(criteria, tenantId);

        return client.search(s -> s
            .index("products")
            .query(query)
            .size(20),
            ProductDocument.class
        );
    }
}
```

`SearchResponse<ProductDocument>` deserializes `_source` into the declared Java type:

```java
String tenantId = securityContext.currentTenantId();
SearchResponse<ProductDocument> response = service.search(criteria, tenantId);

response.hits().hits().forEach(hit -> {
    ProductDocument product = hit.source();
    if (product != null) {
        System.out.println(product.name() + " - " + product.price());
    }
});
```

Generic typing checks the application data type deserialized by the client. If the actual mapping or JSON is incompatible with the DTO, runtime errors can still occur.

## 8. Combining OR Conditions and Nested Logic Groups

Not every condition is an AND. A filter might require `category` to be `audio` or `computer`, while `status` must be active. Use a nested `bool` to represent the OR group:

```java
Query categoryGroup = Query.of(q -> q
    .bool(b -> b
        .should(s -> s.term(t -> t
            .field("category")
            .value("audio")
        ))
        .should(s -> s.term(t -> t
            .field("category")
            .value("computer")
        ))
        .minimumShouldMatch("1")
    )
);

Query finalQuery = Query.of(q -> q
    .bool(b -> b
        .filter(categoryGroup)
        .filter(f -> f.term(t -> t
            .field("active")
            .value(true)
        ))
    )
);
```

This expression corresponds to `(category = audio OR category = computer) AND active = true`. When using a `should` group inside a `bool` query that already has `must` or `filter`, set `minimumShouldMatch` if the OR must be mandatory.

Avoid excessive `bool` nesting when clause lists can be flattened. Nesting should reflect only genuinely required logical groupings; overly complex queries make code harder to read and performance harder to reason about.

## 9. Querying Nested Objects with Proper Semantics

If a document contains an array of objects and multiple conditions must match on the same array element, the mapping must use `nested` and the query must also use `nested`.

Suppose a product has two offers:

```json
{
  "offers": [
    { "seller_id": "S-01", "price": 1250000, "available": true },
    { "seller_id": "S-02", "price": 900000, "available": false }
  ]
}
```

To find products that have an offer from seller `S-01`, priced under 1,300,000, and currently available:

```java
Query matchingOffer = Query.of(q -> q
    .nested(n -> n
        .path("offers")
        .query(nq -> nq
            .bool(b -> b
                .filter(f -> f.term(t -> t
                    .field("offers.seller_id")
                    .value("S-01")
                ))
                .filter(f -> f.range(r -> r
                    .number(nr -> nr
                        .field("offers.price")
                        .lt(1300000.0)
                    )
                ))
                .filter(f -> f.term(t -> t
                    .field("offers.available")
                    .value(true)
                ))
            )
        )
    )
);
```

The `nested` query ensures the seller, price, and availability conditions are evaluated together within a single nested object. If `offers` were a plain `object` mapping, Elasticsearch would flatten the array values and match fields across different elements, yielding incorrect business results. `nested` mappings increase storage and query overhead; use them only when element-level field correlation must be preserved.

## 10. Distinguishing Query Context and Filter Context

Query context answers how well a document matches. Filter context only answers whether a document satisfies the condition.

| Condition | Recommended | Reason |
|---|---|---|
| Product name contains keywords | `must` + `match`/`multi_match` | Needs relevance scoring |
| Category equals `audio` | `filter` + `term` | Exact condition, no score needed |
| Price within range | `filter` + `range` | Numeric condition, no score needed |
| Active products only | `filter` + `term` | Status condition |
| Exclude hidden products | `must_not` | Excludes matching documents |
| Preferred brands | `should` | Can boost score or become mandatory if `minimum_should_match` is set |

Filter context skips scoring and can leverage caching. Not every filter is guaranteed to be cached; Elasticsearch decides based on execution conditions and caching heuristics. Avoid putting everything in `must` simply for convenience, as that incurs scoring work on fields with no relevance meaning.

## 11. Building Queries from Existing JSON

During development, teams often test Query DSL in Kibana Dev Tools before translating it to Java. The Java API Client supports `withJson()` on builders to parse JSON into typed objects.

```java
import co.elastic.clients.elasticsearch.core.SearchRequest;
import java.io.StringReader;

String queryJson = """
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "audio" } },
        { "range": { "price": { "lte": 2000000 } } }
      ]
    }
  }
}
""";

SearchRequest request = SearchRequest.of(s -> s
    .index("products")
    .withJson(new StringReader(queryJson))
    .size(20)
);
```

`withJson()` is useful when bringing a verified JSON query into Java or when a portion of the structure is highly dynamic. The JSON must still conform to the `SearchRequest` schema; the deserializer validates structure and types. For frequently used queries, convert stable parts into typed builders for easier reuse and testing.

Do not concatenate JSON strings from user input. If dynamic conditions are needed, use builders and supply values via `FieldValue` or typed setters. `withJson()` does not replace field validation, authorization, or query limits.

## 12. Validating Queries Before Putting Them into Production

A query can be valid Java syntax yet fail against the mapping or business logic. Validate across multiple layers.

### 12.1. Checking the mapping

Confirm fields exist and have the expected types:

```http
GET /products/_mapping
```

Specifically verify:

- `term` and `terms` target `keyword`, boolean, or appropriate numeric fields.
- `match` and `multi_match` target `text` or full-text-capable fields.
- `range` uses the matching date, number, long number, or term variant.
- `nested` queries target a `path` declared with `type: nested`.
- Multi-index searches have no mapping conflicts across indices.

### 12.2. Validate Query API

Elasticsearch provides the Validate Query API to check whether a request is valid against the target index:

```http
POST /products/_validate/query?explain=true
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "audio" } },
        { "range": { "price": { "gte": 500000, "lte": 2000000 } } }
      ]
    }
  }
}
```

`valid: true` confirms the query can be parsed and rewritten validly for the specified index. It does not prove the query returns the expected documents or meets latency targets. Use `_search` with test data to verify results and the Profile API when analyzing execution cost.

### 12.3. Testing query objects in unit tests

You can isolate `ProductQueryFactory` from the client invocation layer to assert that the expected clauses are added:

```java
import static org.junit.jupiter.api.Assertions.*;

import co.elastic.clients.elasticsearch._types.query_dsl.Query;
import org.junit.jupiter.api.Test;

import java.util.List;

class ProductQueryFactoryTest {

    private final ProductQueryFactory factory = new ProductQueryFactory();

    @Test
    void addsOnlyProvidedFilters() {
        ProductSearchCriteria criteria = new ProductSearchCriteria(
            "headphones",
            "audio",
            List.of("Acme", "Northwind"),
            500000.0,
            2000000.0,
            true,
            null
        );

        Query query = factory.build(criteria, "tenant-01");

        assertTrue(query.isBool());
        assertEquals(1, query.bool().must().size());
        assertEquals(5, query.bool().filter().size());
    }

    @Test
    void emptyCriteriaStillRestrictsTenant() {
        ProductSearchCriteria criteria = new ProductSearchCriteria(
            null, null, List.of(), null, null, null, null
        );

        Query query = factory.build(criteria, "tenant-01");

        assertTrue(query.isBool());
        assertTrue(query.bool().must().isEmpty());
        assertEquals(1, query.bool().filter().size());
    }
}
```

The unit tests above verify the constructed query structure. Integration tests against a real Elasticsearch instance or Testcontainers remain necessary to confirm mappings, analyzers, nested semantics, and actual search results.

## 13. Protecting Dynamic Queries and Input Data

Typed builders reduce structural errors, but they do not automatically protect applications from all invalid inputs. Follow these principles:

- **Allowlist fields:** never take arbitrary field names from HTTP requests and pass them straight to `.field(...)`. Map user selections to a fixed set of fields in code.
- **Validate values:** cap keyword length, brand counts, price ranges, start/end dates, and page sizes.
- **Skip empty criteria properly:** never construct a `terms` query from an empty list or a `range` query with both bounds `null`.
- **Enforce authorization filters:** tenant ID, visibility, and read permissions must be added server-side; never let the client decide to omit these filters.
- **Bound query cost:** do not allow users to freely submit leading wildcards, complex regexes, huge fuzzy expansions, or queries spanning all indices.
- **Do not log sensitive data:** query text can contain PII or confidential info; log operation names and sanitized metadata whenever possible.
- **Separate queries from filters:** use query context only for conditions needing relevance; put business constraints in `filter`.

If letting users choose sort order, use an enum and map it to fixed fields:

```java
public enum ProductSort {
    NEWEST,
    PRICE_LOW_TO_HIGH,
    PRICE_HIGH_TO_LOW
}
```

Do not pass arbitrary user-supplied sort strings as field paths or scripts. The application should decide the mapping from `ProductSort` to `SortOptions`.

## 14. Common Errors When Building Query DSL in Java

| Symptom | Cause | Resolution |
|---|---|---|
| Compiler cannot find setter or variant | Using an API from a different client version | Check Javadoc for the exact client and server branch |
| Valid query returns zero hits | Using `term` on `text`, wrong casing, or analyzer mismatch | Check mapping and use `match` or `.keyword` appropriately |
| `should` filter is not mandatory | `bool` already has `must`/`filter`, so `minimum_should_match` defaults to 0 | Set `minimumShouldMatch("1")` if the OR must match |
| Nested query returns no results | Field mapped as `object` instead of `nested`, or wrong path | Check mapping and nested path |
| Builder throws after `build` | Reusing an already built builder | Create a new builder; reuse only immutable query objects |
| Dynamic query has wrong conditions | Adding clauses with `null` or empty lists | Validate criteria before adding clauses |
| Results missing tenant filter | Security filter placed on client or omitted | Enforce tenant scope server-side regardless of caller input |
| Query returns overly broad results | `bool` `should` lacks minimum match, or missing mandatory filters | Rewrite `bool` logic and add required filters |
| Query is slow under load | Too many clauses, wildcards/fuzzy, high-cardinality, or unneeded scoring | Measure with Profile API, narrow scope, and reduce query cost |

## 15. Hands-On Lab

An online store needs a product search API. The endpoint accepts keywords, category, list of brands, price range, stock status, and product creation date. The goal is to build a typed query that adds/omits each condition per request.

Complete the following tasks:

1. Create a `products` mapping with `tenant_id`, `category`, and `brand` as `keyword`; `name` as `text` with `name.keyword`; `price` as `double`; `stock` as `long`; `created_at` as `date`.
2. Build `TermQuery`, `TermsQuery`, `MatchQuery`, `MultiMatchQuery`, `RangeQuery`, and `ExistsQuery` for the corresponding fields.
3. Combine full-text queries in `must` and category, brand, price, and stock conditions in `filter`.
4. Add `must_not` to exclude inactive products.
5. Add a `should` group for two preferred brands; test both with and without `minimumShouldMatch` to observe the difference.
6. Create `ProductSearchCriteria` with optional fields and write a factory that builds `Query` from criteria.
7. Test criteria with only keywords, only category, an empty brand list, a single-bounded price range, and no conditions at all.
8. Add validation to reject `minPrice` greater than `maxPrice`, brand count exceeding the limit, or invalid dates.
9. Create a `nested` mapping for `offers`; find products with an offer matching both a specific seller and a price limit.
10. Write unit tests verifying `must` and `filter` clause counts, and run Validate Query API and integration tests against sample data.
11. Ensure every query includes a mandatory server-side tenant filter; test sending requests without a tenant to confirm the application rejects them or derives the tenant from the security context.
12. Compare the generated Query DSL request against expected JSON and measure query latency across different filter combinations.

**Self-check questions**

1. How is `Query` a tagged union and why does it have multiple variants?
2. What is the difference between lambda builders and instantiating a builder then calling `build()`?
3. Does strong typing in the Java API Client guarantee a field name exists in the mapping?
4. When should you use `term`, and when should you use `match`?
5. Why is `filter` suited for category, brand, and price ranges?
6. What are the four clauses of a `bool` query and what does each do?
7. Why can `should` become optional when a `bool` query already contains `filter`?
8. When must `minimumShouldMatch` be set?
9. How do you construct a `terms` query from a `List<String>`?
10. Why should empty lists be skipped when building dynamic conditions?
11. What problem does a `nested` query solve for object arrays?
12. When can `withJson()` be useful and what safeguards are needed?
13. What does the Validate Query API verify, and what does it not prove?
14. Why must tenant filters be added server-side?

## 16. References

- [Elasticsearch Java API Client](https://www.elastic.co/docs/reference/elasticsearch/clients/java) — client overview, strongly typed requests/responses, and version compatibility.
- [Getting started with the Java API Client](https://www.elastic.co/docs/reference/elasticsearch/clients/java/getting-started) — installation, Java version, and first queries.
- [Searching for documents](https://www.elastic.co/docs/reference/elasticsearch/clients/java/usage/searching) — building queries, combining child queries, and searching documents.
- [Building API objects](https://www.elastic.co/docs/reference/elasticsearch/clients/java/api-conventions/building-objects) — builders, lambdas, and builder lifecycles.
- [Variant types](https://www.elastic.co/docs/reference/elasticsearch/clients/java/api-conventions/variant-types) — tagged unions such as `Query` and selecting variants.
- [Creating API objects from JSON data](https://www.elastic.co/docs/reference/elasticsearch/clients/java/api-conventions/loading-json) — using `withJson()` to load JSON into typed builders.
- [Boolean query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-bool-query) — semantics of `must`, `filter`, `should`, `must_not`, and `minimum_should_match`.
- [Term-level queries](https://www.elastic.co/docs/reference/query-languages/query-dsl/term-level-queries) — `term`, `terms`, `range`, `exists`, `prefix`, and `wildcard`.
- [Full-text queries](https://www.elastic.co/docs/reference/query-languages/query-dsl/full-text-queries) — `match`, `multi_match`, and text queries.
- [Nested query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-nested-query) — querying objects indexed with nested mappings.
- [Validate Query API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-validate-query) — checking syntax and query rewriting on an index.
- [FieldValue Javadoc, Java client 9.5.0](https://artifacts.elastic.co/javadoc/co/elastic/clients/elasticsearch-java/9.5.0/co/elastic/clients/elasticsearch/_types/FieldValue.html) — scalar value variants and constructing `FieldValue`.
- [RangeQuery Javadoc, Java client 9.5.0](https://artifacts.elastic.co/javadoc/co/elastic/clients/elasticsearch-java/9.5.0/co/elastic/clients/elasticsearch/_types/query_dsl/RangeQuery.html) — range variants by data type.
