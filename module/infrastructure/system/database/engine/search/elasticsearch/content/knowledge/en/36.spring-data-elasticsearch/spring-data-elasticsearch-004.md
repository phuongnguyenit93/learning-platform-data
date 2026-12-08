# Repositories, Derived Queries, and Query Derivation Limits

In the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, you learn how to use Elasticsearch for indexing, full-text search, and document data analysis, from mappings, analyzers, Query DSL, and relevance scoring to aggregations and vector search. This lesson belongs to the **Spring Data Elasticsearch** chapter, focusing on the repository abstraction, how Spring parses method names to build queries, and the cases where explicit queries are required.

Spring Data Elasticsearch lets you declare a repository interface bound to an entity. From a method name such as `findByCategoryAndPriceBetween`, Spring Data creates the corresponding Elasticsearch query when initializing the repository. This keeps common operations concise and readable. However, method names can only express a predefined set of predicates. Mappings, analyzers, field types, nested structures, pagination, and Elasticsearch execution still determine actual results.

## 1. What problem do Repositories solve?

A repository is an abstraction layer between business logic and storage. Services invoke methods like `findById`, `save`, `deleteById`, or application-defined query methods. Spring Data creates a proxy for the interface and delegates work to the Elasticsearch implementation.

Repositories are generally a good fit when an application needs to:

- Save, find, update, and delete entities by ID.
- Find documents by a few common properties.
- Combine simple conditions using `And` and `Or`.
- Paginate, sort, and limit results.
- Separate data-access logic from services.

Repositories do not replace the full Elasticsearch Query DSL. When nested queries, complex aggregations, vector search, scripts, runtime fields, or exact request control are needed, use `@Query`, `CriteriaQuery`, `NativeQuery`, or a custom repository built on `ElasticsearchOperations`.

### 1.1. Foundational interfaces

`Repository<T, ID>` is the root marker interface indicating a repository manages domain type `T` with ID type `ID`. Extending interfaces provide different sets of operations:

| Interface | Role |
|---|---|
| `Repository<T, ID>` | Marker interface, declares no CRUD methods itself |
| `CrudRepository<T, ID>` | Save, find by ID, count, and delete |
| `PagingAndSortingRepository<T, ID>` | Adds pagination and sorting capabilities |
| `ElasticsearchRepository<T, ID>` | Specialized repository for Elasticsearch |

In typical applications, extend `ElasticsearchRepository` to get standard storage and search operations out of the box, then declare custom query methods.

~~~java
public interface ProductRepository
        extends ElasticsearchRepository<Product, String> {
}
~~~

`Product` is the domain type and `String` is the ID type. Spring Data creates the repository bean when the package is scanned and Elasticsearch repository configuration is active.

## 2. Declaring entities and mappings for repositories

Repositories need to know which entity is stored in which index. Spring Data Elasticsearch uses annotations to describe the index, ID, and field mappings.

~~~java
@Document(indexName = "products")
public class Product {

    @Id
    private String id;

    @Field(type = FieldType.Keyword)
    private String sku;

    @Field(type = FieldType.Text)
    private String name;

    @Field(type = FieldType.Keyword)
    private String category;

    @Field(type = FieldType.Double)
    private Double price;

    @Field(type = FieldType.Boolean)
    private Boolean active;

    protected Product() {
    }

    // Constructors, getters, and setters omitted.
}
~~~

Core annotations:

- `@Document(indexName = "products")`: specifies the index the entity uses.
- `@Id`: marks the property serving as the document ID.
- `@Field(type = ...)`: declares the Elasticsearch type for the property.
- `@Setting`: declares index settings if analyzers, shard counts, or other configurations are needed.

### 2.1. Mappings directly affect derived queries

Spring Data parses method names based on entity properties, but the generated query must match the Elasticsearch mapping.

| Property | Mapping | Query implication |
|---|---|---|
| `sku` | `keyword` | Exact value, `terms` query is appropriate |
| `name` | `text` | Content tokenized by analyzer |
| `category` | `keyword` | Exact filtering and aggregations |
| `price` | `double` | Comparisons and ranges |
| `active` | `boolean` | True/false conditions |

For example, finding category `bikes` is an exact match on a `keyword` field. Searching content in `name` queries a `text` field, which is affected by its analyzer. Both properties have Java type `String`, yet their search behavior differs.

### 2.2. Automatic index creation

`@Document` has a `createIndex` attribute, defaulting to `true`. When the repository initializes, Spring Data checks whether the index exists. If not, the framework can create the index and write the mapping inferred from entity annotations.

This is helpful during development and integration testing. For production, understand the mapping lifecycle:

- Automatic index creation does not mean annotation changes automatically migrate existing mappings.
- `alwaysWriteMapping` can request writing the mapping during repository initialization even if the index already exists; incompatible changes to existing fields can still be rejected by Elasticsearch.
- Changing an analyzer or field type generally requires creating a new index and reindexing data.
- If infrastructure manages indices via separate templates/migrations, consider `createIndex = false` and deploy mappings through that process.

Do not treat entity annotations as a complete schema migration tool.

## 3. Enabling repositories and injecting into services

With Spring Boot, auto-configuration usually creates the client and `ElasticsearchOperations` from application configuration. Repositories are discovered via component scanning. If using manual Java configuration or needing to specify packages, enable repository scanning:

~~~java
@Configuration
@EnableElasticsearchRepositories(
    basePackages = "com.example.catalog.repository"
)
public class ElasticsearchRepositoryConfig {
}
~~~

Repositories are injected via constructor:

~~~java
@Service
public class ProductService {

    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    public Optional<Product> findBySku(String sku) {
        return repository.findFirstBySku(sku);
    }
}
~~~

In manual repository configuration, a corresponding `ElasticsearchOperations` bean is required. Do not write manual repository implementations for each interface; Spring Data creates proxies on application startup.

## 4. How Spring parses query method names

A method name is split into two parts:

~~~text
findByCategoryAndPriceBetween
|------| |-------------------|
subject        predicate
~~~

- **Subject** describes the operation type, such as `find`, `exists`, `count`, or `delete`.
- The `By` keyword marks where the predicate begins.
- **Predicate** consists of property paths, operators, and connectors like `And` and `Or`.
- `OrderBy` can append a static sort order.

Example:

~~~java
List<Product> findByCategoryAndPriceBetween(
    String category,
    Double minPrice,
    Double maxPrice
);
~~~

Spring parses the method into a condition matching `category` to the first argument, combined with a `price` range using the next two arguments. Method names are not SQL; they are a declarative syntax that Spring translates into an Elasticsearch-compatible query.

### 4.1. Query lookup strategy

Spring Data supports several query lookup strategies:

| Strategy | Behavior |
|---|---|
| `CREATE` | Always derive a query from the method name |
| `USE_DECLARED_QUERY` | Look up a declared query; fail at initialization if none exists |
| `CREATE_IF_NOT_FOUND` | Look up a declared query first; if missing, derive from the method name |

`CREATE_IF_NOT_FOUND` is the default. Thus, a method annotated with `@Query` uses the declared query; a method without a declared query has its name parsed.

Spring validates property paths when creating the repository. If a method references a nonexistent property or cannot be parsed, the application can fail immediately at startup rather than waiting until the method is invoked.

## 5. Common method prefixes

Common subject keywords:

| Prefix | Purpose | Example |
|---|---|---|
| `find…By` | Find one or more documents | `findByCategory` |
| `read…By` | Read documents | `readBySku` |
| `get…By` | Retrieve documents | `getBySku` |
| `query…By` | Query documents | `queryByActiveTrue` |
| `search…By` | Search documents | `searchByName` |
| `stream…By` | Return results as a stream | `streamByCategory` |
| `exists…By` | Check existence | `existsBySku` |
| `count…By` | Count matching documents | `countByCategory` |
| `delete…By` / `remove…By` | Delete matching documents | `deleteByCategory` |

`deleteBy…` methods can delete multiple documents. Design sufficiently narrow conditions, test on sample data, and only invoke them from authorized deletion workflows.

### 5.1. Limiting with First and Top

`First` and `Top` limit the number of results:

~~~java
Optional<Product> findFirstByCategoryOrderByPriceAsc(String category);

List<Product> findTop10ByCategoryOrderByPriceDesc(String category);
~~~

If no number follows `First` or `Top`, the default limit is one result. Limits can be combined with `Pageable`; the limit in the method name sets an overall cap, while `Pageable` can further narrow the page size.

`Distinct` is a general Spring Data subject modifier, but distinct capability depends on the store and query type. Do not assume every `Distinct` usage from relational repositories carries identical semantics in Elasticsearch.

## 6. Predicate keywords supported by Spring Data Elasticsearch

The Elasticsearch module maintains its own predicate list. The following table summarizes common operators in query methods:

| Keyword in method | Meaning | Example |
|---|---|---|
| `And` | Combine conditions with AND | `findByCategoryAndActiveTrue` |
| `Or` | Combine conditions with OR | `findByCategoryOrSku` |
| `Is`, `Equals`, or omitted | Equality comparison | `findBySku` |
| `Not`, `IsNot` | Negation | `findByCategoryNot` |
| `Between` | Within range, inclusive of both bounds | `findByPriceBetween` |
| `LessThan` | Less than | `findByPriceLessThan` |
| `LessThanEqual` | Less than or equal to | `findByPriceLessThanEqual` |
| `GreaterThan` | Greater than | `findByPriceGreaterThan` |
| `GreaterThanEqual` | Greater than or equal to | `findByPriceGreaterThanEqual` |
| `Before`, `After` | Range before/after, commonly used with dates | `findByCreatedAtAfter` |
| `Like` | Match using wildcard query | `findByNameLike` |
| `StartingWith` | Starts with | `findByNameStartingWith` |
| `EndingWith` | Ends with | `findByNameEndingWith` |
| `Containing`, `Contains` | Contains substring | `findByNameContaining` |
| `In` | Contained in collection | `findBySkuIn` |
| `NotIn` | Not contained in collection | `findBySkuNotIn` |
| `True`, `False` | Boolean condition | `findByActiveTrue` |
| `Exists` | Field exists | `findByNameExists` |
| `IsNull` | Field does not exist per `exists` query | `findByNameIsNull` |
| `IsNotNull` | Field exists | `findByNameIsNotNull` |
| `IsEmpty` | Field exists but matches no wildcard | `findByNameIsEmpty` |
| `IsNotEmpty` | Field matches any wildcard | `findByNameIsNotEmpty` |

The keyword list and DSL generation are specific to the Spring Data Elasticsearch version. When upgrading a release train, verify the keyword table for the active version.

### 6.1. And and Or translate to bool queries

Spring Data translates logical combinators into a `bool` query:

- `And` generally becomes clauses inside `bool.must`.
- `Or` becomes clauses inside `bool.should`.
- `Not` creates negated clauses inside `bool.must_not`.

Example:

~~~java
List<Product> findByCategoryAndActiveTrue(String category);

List<Product> findByCategoryOrSku(
    String category,
    String sku
);
~~~

The first method finds documents satisfying both `category` and `active`. The second finds documents satisfying `category` or `sku`. If nested condition groups such as (A AND B) OR (C AND D) are needed, method names quickly become unreadable and cannot express arbitrary grouping. Use `@Query` or `NativeQuery` to control the `bool` structure explicitly.

### 6.2. Range predicates and data types

Range operators suit numeric or date fields:

~~~java
List<Product> findByPriceBetween(Double min, Double max);

List<Product> findByPriceGreaterThanEqual(Double min);

List<Product> findByPriceLessThan(Double max);
~~~

`Between` creates a range with both bounds. `GreaterThan` and `LessThan` are strict conditions; the `GreaterThanEqual` and `LessThanEqual` variants include the bounds.

Do not use range predicates on a `text` field just because the Java property is typed as `String`. If date comparisons are needed, map the field as `date` and use an appropriate Java temporal type.

### 6.3. In and NotIn depend on mapping

This is an important distinction in Spring Data Elasticsearch:

- When a property is annotated with `@Field(type = FieldType.Keyword)`, `In` can be translated into a `terms` query.
- For properties that are not `Keyword`, the documentation describes generating a `query_string` containing the values.

Example:

~~~java
List<Product> findBySkuIn(Collection<String> skus);
List<Product> findByNameIn(Collection<String> names);
~~~

If `sku` is `keyword`, the first method suits exact `terms` matching. `name` is `text`, so the second method may carry `query_string` semantics rather than an exact value list. Do not use these two methods interchangeably without checking the mapping and generated DSL.

### 6.4. Like, StartingWith, EndingWith, and Containing

In Elasticsearch, these methods are translated into `query_string` with wildcards:

| Method keyword | Generated wildcard pattern |
|---|---|
| `Like` | Appends a wildcard at the end of the value |
| `StartingWith` | Value followed by a wildcard |
| `EndingWith` | Wildcard before the value |
| `Containing` | Wildcards on both sides of the value |

`Containing` typically produces a pattern equivalent to `*value*`. This is not simply `contains()` on a Java `String`:

- `text` is tokenized by an analyzer, so wildcard queries operate on indexed terms.
- Leading wildcards can be expensive on large indices.
- Special `query_string` characters can affect how the value is parsed.
- Results depend on the field's mapping and analyzer.

If business requirements need exact substring search on codes or normalized strings, consider `keyword`/normalizers, n-gram analyzers, or a dedicated search field. Do not default to `Containing` for every large text field.

### 6.5. IsNull, IsNotNull, and Exists

Elasticsearch does not store `null` the way SQL columns do. A field with a null value usually produces no indexed value; the `exists` query checks whether a field has an indexed value.

Therefore:

- `IsNull` is implemented as a negated `exists` query.
- `IsNotNull` is implemented as an `exists` query.
- An empty string is not necessarily identical to an absent field.
- `null_value` in the mapping can alter how null values are indexed.
- Empty arrays and fields containing only null values must also be verified against Elasticsearch's `exists` rules.

This is not an exact SQL null check. Inspect actual data and mappings if business logic distinguishes between `null`, missing fields, and empty strings.

## 7. Analyzing real-world methods

Suppose `Product` has properties `sku`, `name`, `category`, `price`, and `active` as in the mapping section:

~~~java
public interface ProductRepository
        extends ElasticsearchRepository<Product, String> {

    Optional<Product> findFirstBySku(String sku);

    List<Product> findByCategoryAndActiveTrue(String category);

    List<Product> findByPriceBetween(Double min, Double max);

    List<Product> findBySkuIn(Collection<String> skus);

    List<Product> findByNameStartingWith(String prefix);

    List<Product> findByNameContaining(String fragment);

    List<Product> findByCategoryOrderByPriceAsc(String category);

    Page<Product> findByCategory(String category, Pageable pageable);

    long countByCategory(String category);

    boolean existsBySku(String sku);
}
~~~

Each method can be read as a sentence describing conditions. However, the method name is only input for the parser; to understand the exact query, cross-reference the mapping and the DSL generated by your Spring Data version.

### 7.1. Reading results through a repository

~~~java
List<Product> activeBikes =
    repository.findByCategoryAndActiveTrue("bikes");

List<Product> priceRange =
    repository.findByPriceBetween(100.0, 500.0);

Optional<Product> product =
    repository.findFirstBySku("BIKE-001");
~~~

`Optional` fits when at most one document is expected. If a method can return multiple documents, use a collection, `Page`, `Slice`, or corresponding search-hit wrapper.

## 8. Property paths and nested properties

The parser does not only recognize direct properties. It can traverse nested properties in domain objects.

~~~java
class Address {
    private String city;
    private String zipCode;
}

class Customer {
    private String name;
    private Address address;
}
~~~

A repository can declare:

~~~java
List<Customer> findByAddressZipCode(String zipCode);
~~~

Spring attempts to parse `AddressZipCode` into path `address.zipCode`. The algorithm tries the full property name first; if not found, it splits on camel case to find head and tail segments.

### 8.1. Resolving ambiguous property names with underscores

Suppose an entity has both `addressZip` and `address.zipCode`. The parser might pick the direct property `addressZip` first, resulting in the wrong path. Use `_` to explicitly mark the split point:

~~~java
List<Customer> findByAddress_ZipCode(String zipCode);
~~~

The underscore is a special character in property expressions. Follow Java camelCase naming conventions and avoid naming properties with underscores unless there is a clear reason.

### 8.2. Distinguishing property paths from Elasticsearch nested queries

The parser understanding `address.zipCode` only confirms traversal along entity properties. It does not automatically wrap the query in an Elasticsearch `nested` query matching the mapping.

If an array of objects is mapped as `nested`, querying requires a `nested` query to preserve relationships between properties of the same element. A standard derived query cannot express all nested bool/sub-queries. Use `NativeQuery` or a custom repository and inspect the actual DSL.

## 9. Reserved method name: findById

A common source of confusion occurs when an entity has a property named `id` while the property annotated with `@Id` has a different name.

~~~java
class User {
    @Id
    private Long pk;

    private Long id;
}
~~~

In this case:

~~~java
Optional<User> findById(Long value);
~~~

is interpreted as the inherited CRUD method searching by identifier property `pk`, not a derived query on property `id`.

To query property `id` separately, add descriptive text before `By`:

~~~java
Optional<User> findUserById(Long value);
Optional<User> findByPk(Long value);
~~~

This rule also affects reserved methods such as `existsById` and `deleteById`. Distinguish the Elasticsearch document ID from a property named `id` inside `_source`.

## 10. Static sorting with OrderBy

Sort order can be declared directly in the method name:

~~~java
List<Product> findByCategoryOrderByPriceAscNameAsc(String category);

List<Product> findByCategoryOrderByPriceDesc(String category);
~~~

`Asc` is ascending and `Desc` is descending. Multiple properties can be chained within the same `OrderBy`.

Sort fields must match the mapping:

- Numeric/date/keyword fields can usually be sorted via doc values.
- `text` is usually unsuitable for direct sorting; use a `keyword` multi-field if sorting strings is required.
- Analyzers and normalizers affect indexed values, but do not change the sorting rules of a `text` field.

Do not assume `OrderByName` always sorts alphabetically as expected if `name` is `text`. Check the mapping and the actual field used.

## 11. Dynamic pagination and sorting

Repository query methods accept special parameters:

- `Pageable`: pagination and optional sorting.
- `Sort`: sorting only.
- `Limit`: limits result count in supported versions.

Example:

~~~java
Page<Product> findByCategory(
    String category,
    Pageable pageable
);

Slice<Product> findByActiveTrue(Pageable pageable);

List<Product> findByCategory(
    String category,
    Sort sort
);
~~~

Calling the method:

~~~java
Pageable pageable = PageRequest.of(
    0,
    20,
    Sort.by(
        Sort.Order.asc("price"),
        Sort.Order.asc("sku")
    )
);

Page<Product> page = repository.findByCategory("bikes", pageable);
~~~

`PageRequest` starts at page 0. `Pageable` and `Sort` already cover combinable aspects; do not pass `Pageable` alongside a separate `Sort` or separate `Limit` in the same query method if your Spring Data version defines them as mutually exclusive parameters.

APIs accepting `Pageable`, `Sort`, or `Limit` typically require non-null values. When pagination/sorting is not desired, use `Pageable.unpaged()`, `Sort.unsorted()`, or `Limit.unlimited()` respectively.

### 11.1. How do Page, Slice, and List differ?

| Return type | Information | Cost to note |
|---|---|---|
| `List<T>` | Entities within the query scope | May load all results into memory |
| `Page<T>` | Page content, total elements, and total pages | Often requires an additional count query |
| `Slice<T>` | Page content and whether a next page exists | Does not need the total result count |
| `Stream<T>` | Stream results lazily | Stream must be closed to release resources |
| `SearchHits<T>` | Hits along with score, ID, sort values, and metadata | Useful when search metadata is needed |
| `SearchPage<T>` | Page wrapping SearchHits | Combines search metadata and paging |

If the UI only needs a "Next page" button, `Slice` is usually a better fit than `Page`. `Page` can trigger a count query to calculate the total number of results, which incurs extra cost on large indices.

### 11.2. Streams must be closed

For repository methods returning `Stream`, use try-with-resources:

~~~java
try (Stream<Product> products =
        repository.streamByCategory("bikes")) {

    products.forEach(product ->
        process(product)
    );
}
~~~

Do not hold a stream open longer than the transaction/request requires and do not forget to close it when exceptions occur. Streaming does not mean data can be read infinitely without consuming resources on the Elasticsearch side.

## 12. Limits of offset pagination in Elasticsearch

`Pageable` typically represents pages using offset and page size. Elasticsearch uses `from` and `size` for this style of pagination. The default value of `index.max_result_window` is 10,000, bounding total `from + size`.

Example:

- Page 0, size 20: offset 0.
- Page 10, size 20: offset 200.
- Page 500, size 20: offset 10,000.

With large offsets, Elasticsearch must collect skipped hits across every shard before returning the requested page. Memory and CPU costs grow with `from + size`. Increasing `max_result_window` is not a free way to scale pagination.

When reading large result sets is required:

- Use `Stream`/scroll for sequential scanning tasks when appropriate.
- Use `search_after` with a stable sort for deep pagination.
- Use Point in Time (PIT) with `search_after` when a consistent snapshot is needed while the index continues changing.
- Build a custom repository on top of `ElasticsearchOperations` to control advanced search parameters.

The repository abstraction does not eliminate the limits of the Elasticsearch Search API.

## 13. Declaring queries with @Query

When method names get too long or cannot express the right query, use the `@Query` annotation. The annotation value is a JSON string describing the Elasticsearch query; this string is placed as the content of the `query` section in the search request.

~~~java
public interface ProductRepository
        extends ElasticsearchRepository<Product, String> {

    @Query("""
        {
          "match": {
            "name": {
              "query": "?0"
            }
          }
        }
        """)
    Page<Product> searchByName(
        String text,
        Pageable pageable
    );
}
~~~

Placeholders `?0`, `?1`, `?2` reference method parameters by zero-based position. For example, `?0` is `text`.

### 13.1. Using @Query for terms queries

When exact matching on a keyword is needed, a `terms` query can be declared explicitly:

~~~java
@Query("""
    {
      "terms": {
        "sku": ?0
      }
    }
    """)
List<Product> findProductsBySkus(Collection<String> skus);
~~~

The collection is inserted as a JSON array. Do not wrap the placeholder in quotes when it represents a JSON array.

### 13.2. Using SpEL in @Query

`@Query` supports SpEL to access parameters, parameter properties, or beans. Example:

~~~java
@Query("""
    {
      "terms": {
        "sku": #{#skus}
      }
    }
    """)
List<Product> findBySkuValues(Collection<String> skus);
~~~

SpEL helps construct certain dynamic structures, but input data must be controlled. Do not concatenate arbitrary JSON strings from user requests into queries. Prefer placeholders or passing strongly typed values; field names and query structure should be controlled by the application.

### 13.3. Using stored search templates

If queries are managed centrally on Elasticsearch, repository methods can use `@SearchTemplateQuery` to invoke a stored search template:

~~~java
@SearchTemplateQuery(id = "product-by-category")
SearchHits<Product> searchWithCategoryTemplate(String category);
~~~

Method arguments are passed to the template as key/value pairs. This fits when multiple applications share a common query template; the template must be created and managed separately on the cluster.

## 14. When to use CriteriaQuery?

`CriteriaQuery` lets you build queries using a Java API instead of assembling JSON. This fits simple to moderate conditions that can chain `Criteria` calls.

~~~java
Criteria criteria = new Criteria("category").is("bikes")
    .and("active").is(true);

Query query = new CriteriaQuery(criteria);

// operations is an injected ElasticsearchOperations bean.
SearchHits<Product> hits =
    operations.search(query, Product.class);
~~~

In the Criteria API:

- AND conditions are combined using `must`.
- OR conditions are combined using `should`.
- Sub-criteria can be created to group conditions.

The Criteria API has its own expressive scope. If a query requires DSL structures that Criteria does not support or expresses awkwardly, use `NativeQuery`.

## 15. NativeQuery and ElasticsearchOperations

`ElasticsearchOperations` provides document storage, search, and index management operations. It is suitable for building custom repositories when query control is needed while retaining Spring Data mapping conversion.

`NativeQuery` lets you use Elasticsearch Java API Client query types, making it suitable for complex queries, aggregations, or features that cannot be expressed via method names.

Custom repository example:

~~~java
public interface ProductSearchRepository {
    SearchHits<Product> searchByNameAndPrice(
        String text,
        double minPrice,
        double maxPrice,
        Pageable pageable
    );
}
~~~

Implementation:

~~~java
public class ProductSearchRepositoryImpl
        implements ProductSearchRepository {

    private final ElasticsearchOperations operations;

    public ProductSearchRepositoryImpl(
            ElasticsearchOperations operations) {
        this.operations = operations;
    }

    @Override
    public SearchHits<Product> searchByNameAndPrice(
            String text,
            double minPrice,
            double maxPrice,
            Pageable pageable) {

        Query query = NativeQuery.builder()
            .withQuery(q -> q.bool(b -> b
                .must(m -> m.match(mm -> mm
                    .field("name")
                    .query(text)
                ))
                .filter(f -> f.range(r -> r.number(n -> n
                    .field("price")
                    .gte(minPrice)
                    .lte(maxPrice)
                )))
            ))
            .withPageable(pageable)
            .build();

        return operations.search(query, Product.class);
    }
}
~~~

The main repository extends the custom interface:

~~~java
public interface ProductRepository
        extends ElasticsearchRepository<Product, String>,
                ProductSearchRepository {
}
~~~

Spring Data wires the custom implementation into the repository proxy by implementation naming convention. The class name and package must follow the repository fragment configuration of the Spring Data version in use.

### 15.1. Combining aggregations

`NativeQuery` can declare aggregations in the same request:

~~~java
Query query = NativeQuery.builder()
    .withQuery(q -> q.term(t -> t
        .field("active")
        .value(v -> v.booleanValue(true))
    ))
    .withAggregation("by_category", a -> a
        .terms(t -> t
            .field("category")
            .size(20)
        )
    )
    .withMaxResults(0)
    .build();

SearchHits<Product> hits =
    operations.search(query, Product.class);
~~~

When only aggregations are needed, limit the number of returned document hits. How aggregations are read from results depends on the aggregation type and client version; consult the corresponding `SearchHits` and `AggregationsContainer` APIs.

## 16. Key limitations of derived queries

Derived queries reduce boilerplate, but they have concrete limitations:

| Situation | Why problems occur easily | Resolution |
|---|---|---|
| Queries with nested bools | Method names cannot express arbitrary condition grouping | `@Query` or `NativeQuery` |
| Exact matching on text | `text` is processed by analyzers and `query_string` has distinct semantics | Use a `keyword` multi-field and `term`/`terms` |
| `In` on non-keyword field | May generate `query_string` instead of `terms` | Check mapping; use `@Query` or `NativeQuery` if exact match is required |
| Large substring/wildcard | `Containing` may create leading and trailing wildcards | N-gram, keyword strategy, or specialized query |
| Nested documents | Property traversal does not automatically enforce `nested` query semantics | Use a `nested` query inside `NativeQuery` |
| Geo-shape with GeoJson | Derived methods for GeoJson geo-shape are not supported | Custom repository with `CriteriaQuery` or `NativeQuery` |
| Aggregations, scripts, runtime fields | Insufficient expressiveness in method names | `NativeQuery` and `ElasticsearchOperations` |
| Vector/kNN or hybrid search | Requires specialized request structures | `NativeQuery`/corresponding API |
| Sorting on text | `text` fields are unsuitable for regular sorting | Sort on a `keyword` multi-field |
| Deep pagination | Offsets raise cost and hit `max_result_window` | Scroll/stream or `search_after` + PIT |

### 16.1. Derived queries use query_string for many predicates

In the Elasticsearch implementation, for example, `findByNameAndPrice` is translated into a `bool` query with `query_string` clauses. This is an important detail: a method name does not mean each property is translated into a `term` query.

`query_string` has its own syntax supporting operators and special characters. If user data contains characters like `+`, `-`, `:`, `(`, or `)`, results may differ from the simple string comparison callers expect.

When precise and predictable semantics are needed, choose the Query DSL matching the mapping:

- `term` or `terms` for exact values on `keyword`.
- `match` for full-text on `text`.
- `range` for numbers and dates.
- `nested` for `nested` mappings.
- `prefix`, `wildcard`, or `regexp` only after evaluating cost and mapping.

### 16.2. Method names do not verify cluster mappings

Spring checks that the property exists on the domain class. It does not guarantee the active Elasticsearch index has a field with the same name and matching mapping type.

Example:

~~~java
List<Product> findByPriceBetween(Double min, Double max);
~~~

The method can be created successfully if `Product` has a `price` property, yet the query can still fail or behave incorrectly if an older index maps `price` as `text` instead of numeric.

Keep these synchronized:

1. Domain class.
2. Mapping annotations.
3. Actual mapping in Elasticsearch.
4. Query methods and parameter types.

## 17. Inspecting generated queries

When a derived query returns unexpected results, check in order:

1. Property name and property path.
2. Actual field mapping.
3. Analyzer/normalizer.
4. Generated predicate type.
5. Sort field and pagination.
6. Results on predictable sample data.

Appropriate logging can be enabled for Spring Data Elasticsearch and client packages to observe requests in development environments. Avoid logging full queries containing sensitive data in production logs.

For critical queries, write integration tests using a real Elasticsearch instance or Testcontainers. Testing only at the repository interface level does not verify analyzers, nested mappings, sorting, and Query DSL on the server.

### 17.1. Testing edge cases

A test suite for `ProductRepository` should cover:

- A category with multiple products and a nonexistent category.
- Prices exactly on the `min` and `max` bounds of `Between`.
- Exact `sku` and full-text `name`.
- `In` with an empty collection, a single element, and multiple elements.
- Strings containing special characters when using `Like` or `Containing`.
- Missing fields, nulls, empty strings, and `null_value` if used by the mapping.
- First page, last page, multi-field sorting, and large total result counts.
- Index mapping with a mismatched type compared to the entity.

## 18. Common errors and resolutions

| Symptom | Possible cause | Resolution |
|---|---|---|
| Application fails during repository startup | Method name cannot be parsed or property does not exist | Check subject, predicate, and property path |
| `findById` returns an unexpected document | Method collides with reserved CRUD method | Check `@Id` property; rename method e.g. `findUserById` when needed |
| `findByNameContaining` is slow | Wildcard queries can be expensive, especially leading wildcards | Use n-grams or design a dedicated search field |
| `In` is not exact as expected | Field not mapped as `keyword`, query may become `query_string` | Map as `keyword` or use an explicit `terms` query |
| Cannot sort on field | Sorting on `text` or field without doc values | Use a `keyword` multi-field or numeric/date |
| `Page` count is very slow | `Page` needs to compute total result count | Use `Slice` if only knowing whether a next page exists is needed |
| Deep page fails | `from + size` exceeds `index.max_result_window` | Use `search_after`/PIT or streaming |
| Nested results inaccurate | Query does not run inside a `nested` context | Use a `nested` query in `NativeQuery` |
| Mapping does not match entity | Index already exists with older mapping | Inspect mapping, create a new index, and reindex if needed |
| Invalid `@Query` JSON | Malformed query string or misplaced placeholder | Validate JSON and check DSL |
| Delete method removes too much | Predicate too broad or missing conditions | Verify query before enabling delete flow; add business confirmation |

## 19. Hands-on exercise: repository for a product catalog

### Objective

Create a repository for the `products` index, use derived queries for simple conditions, pagination/sorting, and move a complex query to a custom repository.

### Prerequisites

- Compatible Spring Boot and Spring Data Elasticsearch.
- Elasticsearch reachable from the application.
- Index `products` with `sku`/`category` as `keyword`, `name` as `text`, `price` as `double`, and `active` as `boolean`.
- Domain class `Product` with `@Document`, `@Id`, and `@Field`.

### Step 1: declare the repository

~~~java
public interface ProductRepository
        extends ElasticsearchRepository<Product, String> {

    Optional<Product> findFirstBySku(String sku);

    List<Product> findByCategoryAndActiveTrue(String category);

    List<Product> findByPriceBetween(Double min, Double max);

    List<Product> findBySkuIn(Collection<String> skus);

    Slice<Product> findByCategory(
        String category,
        Pageable pageable
    );
}
~~~

### Step 2: invoke the repository from a service

~~~java
Pageable firstPage = PageRequest.of(
    0,
    20,
    Sort.by(Sort.Order.asc("price"))
);

Slice<Product> products =
    repository.findByCategory("bikes", firstPage);

products.getContent().forEach(System.out::println);

if (products.hasNext()) {
    System.out.println("Next page available");
}
~~~

### Step 3: declare an explicit query

~~~java
@Query("""
    {
      "bool": {
        "must": [
          {
            "match": {
              "name": {
                "query": "?0"
              }
            }
          }
        ],
        "filter": [
          {
            "range": {
              "price": {
                "gte": ?1,
                "lte": ?2
              }
            }
          }
        ]
      }
    }
    """)
List<Product> searchByNameAndPrice(
    String text,
    Double minPrice,
    Double maxPrice
);
~~~

### Step 4: compare results

1. Call `findBySkuIn` and confirm `sku` is `keyword`.
2. Call `findByNameContaining` and observe the difference compared to `match`.
3. Compare `Page` and `Slice`, checking total result counts and request counts.
4. Use `PageRequest` with a large offset to observe pagination limits.
5. Move multi-condition queries to `@Query` or `NativeQuery`.
6. Try a method referencing a wrong property to observe repository initialization failure.

### Expected outcomes

- The repository is discovered by Spring and injected successfully.
- CRUD and query methods work with the declared mapping.
- `In` on `sku` has exact semantics matching `keyword`.
- `Slice` indicates whether a next page exists without requiring the total result count.
- Complex queries are moved to explicit query APIs.
- Tests verify behavior against the actual mapping rather than relying solely on method names.

## 20. Repository design checklist

- [ ] Entity has `@Document`, `@Id`, and `@Field` matching the mapping.
- [ ] Index and mappings are managed via a clear workflow.
- [ ] Repository extends the right interface and ID type.
- [ ] Query methods only use predicates supported by the Elasticsearch module.
- [ ] `In`/`NotIn` are verified against mapping types.
- [ ] `Containing`/wildcards are used only after evaluating performance.
- [ ] Reserved method `findById` does not conflict with properties.
- [ ] Nested property paths are checked and not confused with `nested` queries.
- [ ] `Page` is used only when total count is needed; consider `Slice`.
- [ ] Streams are closed properly.
- [ ] Sort fields match mappings and doc values.
- [ ] Deep pagination uses scroll/`search_after`/PIT where appropriate.
- [ ] Complex queries use `@Query`, `CriteriaQuery`, or `NativeQuery`.
- [ ] Delete queries have narrow predicates and are tightly controlled.
- [ ] Integration tests exist against Elasticsearch with representative mappings.

## 21. References

- [Elasticsearch Repositories](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/repositories/elasticsearch-repositories.html) — declaring repositories, entity mapping, and index creation.
- [Query methods](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/repositories/elasticsearch-repository-queries.html) — derived queries, module-specific keywords, `@Query`, and search templates.
- [Defining Query Methods](https://docs.spring.io/spring-data/elasticsearch/reference/repositories/query-methods-details.html) — parser, property expressions, reserved methods, and pagination.
- [Repository query keywords](https://docs.spring.io/spring-data/elasticsearch/reference/repositories/query-keywords-reference.html) — subject, predicate, and modifier keywords.
- [Elasticsearch Operations](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/template.html) — `CriteriaQuery`, `StringQuery`, `NativeQuery`, and `ElasticsearchOperations`.
- [Document annotation API](https://docs.spring.io/spring-data/elasticsearch/docs/current/api/org/springframework/data/elasticsearch/annotations/Document.html) — `createIndex`, `alwaysWriteMapping`, and document attributes.
- [Paginate search results](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/paginate-search-results) — `from`, `size`, `search_after`, and deep pagination.
- [General index settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/index-modules) — `index.max_result_window` and result limits.

Keyword names, APIs, and compatibility vary across versions of Spring Data Elasticsearch, Spring Data Commons, and Elasticsearch. Cross-reference the documentation for the exact release train in your project before adopting a new method or query API.
