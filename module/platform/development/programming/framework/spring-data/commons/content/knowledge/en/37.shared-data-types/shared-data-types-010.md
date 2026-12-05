# Boundaries between shared value types and store search engines

An application being able to construct `Range`, `Point`, or `Vector` does not prove the data store can search by those types. Java types describe values and intent; the store's query translator, mapping, driver, indexes, and engine determine how execution actually happens.

This lesson belongs to the **Shared Data Types** chapter of the **SPRING_DATA_COMMONS** module. The goal is to use Spring Data's shared abstractions while recognizing which decisions must live in the storage module or application: bound semantics, coordinate systems, embeddings, scores, filter predicates, pagination, and real query capabilities.

## 1. Four layers of responsibility in a query

A search request can be viewed across four layers:

```text
Application intent
    |
    v
Value types and Java contracts
    |
    v
Store module mapping + query translation
    |
    v
Driver + database/search engine + indexes
```

For example, "find 10 products near a query embedding, within a chosen price range" requires multiple decisions:

| Layer | Decisions |
| --- | --- |
| Application | Tenant scope, price range, compatible model, meaning of "near" |
| Commons | Using types like `Range`, `Vector`, and suitable result types |
| Store module | Translating conditions into query language, converting data types |
| Engine/index | Selecting candidates, applying search algorithms, returning data and scores |

Commons helps layers communicate with familiar types. It does not provide a universal search engine replacing every database.

Also avoid reverse reasoning: two stores using the same Vector class do not necessarily share the same indexes, algorithms, score scales, or query costs.

## 2. What do shared types guarantee?

| Type or abstraction | Expressed in Java | Not provided automatically |
| --- | --- | --- |
| `Range<T>` | Two bounds and inclusive/exclusive boundary semantics | Range queries for every property on every store |
| `Point` | Coordinate values x, y | Full coordinate system conventions and spatial indexes |
| `Distance` | Magnitude paired with a metric | Engine computing distance from arbitrary coordinate types |
| `Vector` | Fixed-dimension sequence of numbers | Embedding generation models and vector indexes |
| `Score` | Score value paired with scoring semantics | A uniform score scale across all engines |
| `GeoResults<T>`, `SearchResults<T>` | Content and corresponding result metadata | Ability to produce those results from every repository |
| `Pageable`, `Sort` | Pagination and sorting intent | That every pagination mode or sort key is valid |

Some types offer useful Java operations, such as `Range.contains`. Even so, that operation is not a query running inside a database and reveals nothing about which index will be used.

Commons documentation notes that query keywords and return types must be checked against each store. See [query keywords](https://docs.spring.io/spring-data/commons/reference/repositories/query-keywords-reference.html) and [query return types](https://docs.spring.io/spring-data/commons/reference/repositories/query-return-types-reference.html). Geospatial wrappers only carry execution meaning on stores with corresponding query support.

## 3. Object construction, data persistence, and search are three distinct levels

### 3.1. Level one: value representation

```java
Range<Integer> quantity = Range.rightOpen(10, 20);
Vector query = Vector.of(0.2f, -0.1f, 0.7f);
```

This snippet proves the application has the corresponding APIs on its classpath and can construct those Java objects.

It does not prove that:

- An entity with fields of those types will be mapped properly.
- The driver transmits the native representation required by the database.
- The repository factory understands a particular query signature.
- The database already has the configuration and indexes to search.
- Returned results satisfy the business contract.

### 3.2. Level two: mapping and persistence

A converter can turn a Java type into a numeric array, document, string, or native type. Reading back the same data is evidence of the mapping path.

However, persisting a Vector as a numeric array does not turn that array into a vector index. Persisting a Point as two numbers does not prove the engine uses the right geographic model to find nearest points.

### 3.3. Level three: semantically accurate query execution

A query may require:

```text
Correct native data type
    + right operator
    + supporting server version
    + appropriate index or search configuration
    + valid query parameters
```

When any of these pieces is missing, behavior can be an error, a slow query, or execution differing from expectations. Do not treat a successful save as proof that all search capabilities are ready.

## 4. Range example: shared Java semantics, store-dependent translation

### 4.1. Range meaning must be preserved

```java
import org.springframework.data.domain.Range;

Range<Integer> quantities = Range.rightOpen(10, 20);
```

The intent is:

```text
quantity >= 10 AND quantity < 20
```

A correct translator for this contract must distinguish an exclusive upper bound from an inclusive upper bound. It cannot be replaced with an expression inclusive on both ends and treated as equivalent.

You must also define how unbounded endpoints, null property values, and the actual field data type are handled.

### 4.2. An example supported by Spring Data MongoDB

In a Spring Data MongoDB version supporting this signature, you can declare:

```java
import java.util.List;

import org.springframework.data.annotation.Id;
import org.springframework.data.domain.Range;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.repository.MongoRepository;

@Document("stock_items")
record StockItem(
        @Id String id,
        Integer quantity) {
}

interface StockRepository
        extends MongoRepository<StockItem, String> {

    List<StockItem> findByQuantityBetween(
            Range<Integer> quantity);
}
```

This example assumes Java 17 or later, the store module and MongoDB connection are configured, the repository is detected, and quantity is stored with an appropriate numeric type.

With:

```java
repository.findByQuantityBetween(
        Range.rightOpen(10, 20));
```

a supporting module's translator selects the corresponding bound operators. MongoDB documentation specifically describes how `Between` accepts `Range` and decides `$gt`, `$gte`, `$lt`, and `$lte`; see [MongoDB-specific Query Methods](https://docs.spring.io/spring-data/mongodb/reference/mongodb/repositories/query-methods.html).

This is evidence of an integration path in one specific module. Do not copy that signature to a repository for another store and assume it has the same support.

Querying the right values also differs from having an efficient query plan. Field types, data distribution, and index configuration still belong to store-level evaluation.

## 5. Geographic example: Point and Distance do not define the entire proximity search

You can construct the values:

```java
import org.springframework.data.geo.Distance;
import org.springframework.data.geo.Metrics;
import org.springframework.data.geo.Point;

Point reference = new Point(106.7009, 10.7769);
Distance radius = new Distance(3, Metrics.KILOMETERS);
```

In this example, the application intentionally adopts the convention that the first coordinate is longitude and the second is latitude in the chosen geographic coordinate system.

However, the `Point(x, y)` constructor alone does not carry full decisions about the coordinate reference system, native format coordinate order, or how the engine calculates distance. `Distance` pairs a magnitude with a metric; it does not implement a query finding all places within a radius.

The contracts of both classes are documented in the [Point API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/geo/Point.html) and [Distance API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/geo/Distance.html).

Before executing, verify:

| Question | Why does it affect results? |
|---|---|
| Which coordinate format does the store expect? | The same two numbers can be interpreted differently |
| Are the coordinate system and units right? | Angular degrees cannot be compared with kilometers as the same quantity |
| Planar or geographic model? | Distance semantics differ |
| Which index does the operator require? | Execution support and cost can depend on indexes |
| Which unit are returned distances in? | Clients must read the metadata properly |

A `GeoResults<T>` can carry content and distance information. This wrapper does not create spatial indexes or fix mis-stored coordinate data.

## 6. Vector example: representing an embedding is not a similarity engine

A Vector conveys coordinates and dimension count:

```java
import org.springframework.data.domain.Vector;

Vector embedding = Vector.of(
        0.2f,
        -0.1f,
        0.7f);

int dimensions = embedding.size(); // 3
```

These numbers are illustrative only, not tied to a real model.

For semantic search, you also need:

- A model or compatible encoder pair producing query and document embeddings in a compatible space.
- Matching dimensions, numeric type, and normalization rules.
- Store-supported mappings or converters.
- Configured vector index and similarity measure.
- Valid query APIs, result limits, and filter conditions.
- A policy for when data or indexes are out of sync.

Matching dimension count does not prove two embeddings from two different models are comparable. Converting a double array to float does not turn data into a new index type either.

Vector search infrastructure can use diverse representations and store-specific execution capabilities. For example, Spring Data MongoDB documentation describes the indexes, query parameters, and limits specific to its search path; see [MongoDB Vector Search](https://docs.spring.io/spring-data/mongodb/reference/mongodb/repositories/vector-search.html).

Do not treat `Vector.of` or a mapping annotation as proof that the engine generated embeddings or built the full search configuration itself.

## 7. Scores and result types do not erase engine differences

### 7.1. The same number does not carry the same meaning

Suppose two systems both return 0.8. It could be:

```text
A normalized similarity
A transformed distance
An engine-configured relevance score
```

Do not assume it means an 80% probability of being correct, and do not assume a 0.8 threshold can be transferred verbatim from one engine to another.

`Score` carries a value and associated scoring semantics. A higher score may indicate higher similarity or greater distance depending on the function. See the [Score API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/Score.html).

What function metadata the application receives also depends on the store. A wrapper cannot infer information that the engine did not return or expose through the query/index.

### 7.2. Result wrappers organize data

`SearchResults<T>` organizes results with their content and corresponding scores; it is not an engine that compares the entire dataset itself.

A module may also have its own wrapper with specialized metadata. When mapping to a shared application DTO, decide which details to retain, which to expose, and which contract governs score interpretation.

Do not force a search result type into a `Page<T>` with an exact total record count if the search path only provides top-k. The count of received elements does not automatically become the total count of matching results for the whole query.

### 7.3. Sorting by property differs from relevance ranking

`Sort.by("title")` expresses ordering by the title attribute if the store/query supports it. It does not mean "sort by relevance and use title as tie-breaker".

Similarly, `Sort.by("score")` does not turn non-domain score metadata into a property understood by every translator. Check which orderings a specific query API supports and how they interact with ranking.

Commons describes vector search abstractions, while noting that execution is tied to store capabilities; see [Commons Vector Search](https://docs.spring.io/spring-data/commons/reference/repositories/vector-search.html).

## 8. Designing an application search contract

One way to keep boundaries crisp is to describe business requirements via a query port, then implement it per concrete store.

The following example uses Java 17 or later and Commons 4.0 or later because of `SearchResults`:

```java
import java.math.BigDecimal;

import org.springframework.data.domain.Range;
import org.springframework.data.domain.SearchResults;
import org.springframework.data.domain.Vector;

record CatalogSearchCriteria(
        String trustedTenantId,
        Range<BigDecimal> priceRange,
        Vector queryVector,
        String embeddingSpaceId,
        int topK) {
}

record CatalogItem(
        String id,
        String title) {
}

interface CatalogSearchPort {
    SearchResults<CatalogItem> search(
            CatalogSearchCriteria criteria);
}
```

This is an application-defined interface; it does not gain an automatic implementation just from naming the method `search`. The store adapter must execute the query or delegate to a supported repository, template, or client.

The contract must be made explicit:

| Value | Responsibility |
| --- | --- |
| trustedTenantId | Resolved by service from a valid context, never taken arbitrarily from client |
| priceRange | Application validates bounds; adapter preserves semantics when translating |
| queryVector | Has matching dimensions and data |
| embeddingSpaceId | Selects the right managed model/index or configuration |
| topK | Bounded by application limits and valid for the engine |

The example record does not validate these conditions itself. Validation must be enforced where requests are constructed and at necessary adapter boundaries.

The adapter flow can look like:

```text
Receive validated request
    -> Verify store capability and index configuration
    -> Translate Range into native conditions
    -> Attach tenant scope in the proper filter path
    -> Pass query vector in driver-supported format
    -> Execute search with appropriate limit
    -> Read content, score, and metadata
    -> Map to application result contract
```

If a mandatory requirement cannot be satisfied, the adapter must report the limitation or use an explicitly designed alternative strategy. Never silently drop a condition just to make the query run.

## 9. Order of filtering and top-k selection can change results

Suppose a higher score is better in a particular query:

| Record | Tenant | Score |
| --- | --- | --- |
| A | Different from current tenant | 0.99 |
| B | Different from current tenant | 0.98 |
| C | Current tenant | 0.95 |
| D | Current tenant | 0.90 |

These two approaches are not equivalent:

```text
Take global top 2
    -> A, B
    -> Filter for current tenant
    -> No results left

Filter current tenant within search scope
    -> C, D
    -> Take top 2
    -> C, D
```

Do not replace pre-search filtering with post-top-k filtering while still promising the same "two best results in the tenant" contract.

Whether filters can combine with vector or geospatial queries depends on the engine and specific query path. If a backend cannot enforce a mandatory filter, the application must address that limitation in its query architecture.

Likewise, an approximate search algorithm does not carry the same guarantee as an exact scan over the entire dataset. Document quality requirements and evaluate against a suitable dataset; the Vector type name does not determine the algorithm.

## 10. Alternatives that easily break the contract

### 10.1. Loading everything and searching in Java

You can write a small program that loads data and checks `Range.contains` or computes distances manually. That is useful for understanding semantics or building small reference fixtures.

However, it is not an equivalent substitute for an indexed query:

- Data must be read and transferred before filtering.
- Cost scales with the amount of data inspected.
- Pagination may be applied before filtering.
- Snapshot visibility and concurrent updates may differ.
- Total metadata may no longer match the filtered list.

If you load just one Page and filter in Java, matching items on other pages are never examined. The outcome cannot be called the full filter result merely because it uses the same Range.

### 10.2. Faking semantic search with data equality

Comparing two numeric arrays for equality is not a similarity query. Query by Example or equality derived queries do not turn into nearest-neighbor search.

Similarly, substring containment is not equivalent to full-text search with an engine's tokenizer, analyzer, language rules, and ranking. When changing mechanisms, re-verify the semantics promised by the API.

### 10.3. Treating a converter as proof of search capability

Converters handle representation and type translation. They do not add query operators, create indexes, or pick algorithms.

In Spring Data Elasticsearch, the documentation separates `IndexOperations`, `DocumentOperations`, and `SearchOperations`; see [Elasticsearch Operations](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/template.html). This separation shows that index management, document storage, and search are distinct responsibility groups even within the same module.

## 11. Versions and operational metadata are part of real capability

### 11.1. Check each API, not just the Spring Data project name

Milestones to know:

| Commons API | Documented milestone |
| --- | --- |
| Vector | 3.5 |
| SearchResults | 4.0 |
| Score | 4.0 |

These milestones are in [Vector API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/Vector.html), [SearchResults API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/SearchResults.html), and [Score API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/Score.html).

Having Vector in 3.5 does not prove an example using 4.x SearchResults will compile. Having a class on the classpath also does not prove the driver or server has the corresponding feature.

Spring Data modules can carry different version numbers. Use compatible dependency sets managed by your project's BOM/dependency management; do not bump a single artifact just to get a new import while ignoring the rest. Version management is described in [Commons Dependencies](https://docs.spring.io/spring-data/commons/reference/dependencies.html).

### 11.2. Track the right metadata for each data type

A query path may need to know:

```text
Time interval   -> temporal type, time zone, precision
Geographic data -> coordinate system, axis order, units
Embedding       -> model/revision, dimensions, normalization, content version
Search index    -> schema, metric/analyzer configuration, readiness state
```

Auditing metadata such as creation timestamp or modifier helps track domain records. It does not automatically tell you whether the search index is synchronized, whether the embedding came from the right model generation, or whether an analyzer was re-applied to older data.

A successful write and when the result becomes visible to a search path can also be governed by two different mechanisms. Follow the store's visibility contract rather than inferring it from a Commons wrapper.

## 12. Choose evidence matching what you want to verify

| Evidence | What it confirms | What it does not confirm yet |
| --- | --- | --- |
| Value object constructed in Java | API and input representation exist | Store mapping and query execution |
| Write followed by readback | Type conversion path works for that case | Correct indexing or ranking |
| Repository initialized | Factory accepts config/signature at startup | All runtime query cases are valid |
| Query returns a list | An execution path returns data | Correct bounds, scoping, metric, and performance |
| Boundary fixture checks | Condition semantics at critical values | Scalability on large datasets |
| Inspecting query and plan/index | How the engine executes in that environment | Ranking quality across all content |
| Evaluating search results on sample set | Ranking alignment with target goals | Automatic validity on another model/index |

For Range, prioritize values right on and just outside bounds. For geospatial, use points with known positions and distances under the chosen coordinate system. For vector search, use model-compatible data and queries, checking filter scoping and score interpretation.

Shared types express requirements in clear Java vocabulary. Satisfying those requirements must still be proven at the mapping, query, and engine layers of the store your application actually uses.
