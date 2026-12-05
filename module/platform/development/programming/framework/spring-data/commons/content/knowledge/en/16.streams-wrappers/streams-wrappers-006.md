# Vavr or Other Collections According to Module Support

## 1. Collection Types Are Part of the Repository Contract

A query method returning multiple elements is usually declared with `List<T>`, `Collection<T>`, or `Iterable<T>`. Spring Data Commons also has infrastructure supporting several other result types, including Vavr collections when the library and corresponding integration are present.

What matters is not only "what type can replace List". The return type also expresses properties the caller relies on: whether duplicates are preserved, whether order is meaningful, whether there is key–value mapping, and whether modifying the collection produces a new result or mutates the existing object.

Within the scope of **SPRING_DATA_COMMONS**, distinguish three steps:

```text
Data store executes query
    → maps each result to an entity or projection
    → adapts the result set to a supported collection type
```

Collection adaptation in Commons does not automatically expand the querying capabilities of JPA, MongoDB, JDBC, or other Spring Data modules. A syntactically valid Java signature may still be unsupported by the module or version in use.

This lesson focuses on multi-element collections, how to use Vavr, and how to choose an alternative when direct support is unavailable. Examples assume the project has already configured repositories and mappings appropriate for its data store.

## 2. What Does Vavr Provide?

Vavr is a Java library providing collection types geared toward functional programming. Collections such as Vavr `List`, `LinkedHashSet`, and `LinkedHashMap` are immutable data structures under the library's contract: update operations return a new collection instead of mutating the existing one.

Example:

```java
import io.vavr.collection.List;
import io.vavr.collection.Seq;

Seq<String> original = List.of("An", "Bình");
Seq<String> expanded = original.append("Chi");

System.out.println(original.size()); // 2
System.out.println(expanded.size()); // 3
```

Calling `append` while discarding the return value does not add an element to `original`:

```java
original.append("Dũng"); // The new result is discarded.
```

Vavr's persistent data structures can share internal structure across collection versions instead of always copying everything on every operation. "Persistent" here refers to a data structure that preserves previous versions; it does not mean collection operations automatically write data to a database.

Also do not equate collection immutability with element immutability:

```java
Seq<Product> products = repository.findByCategoryOrderByNameAscIdAsc("BOOK");
Product first = products.head();
first.setName("New name");
```

No element is added to or removed from the collection, yet the `Product` object inside can still be mutated if the model permits. For managed entities, how this mutation affects the data store belongs to the module, session, and transaction contracts—not Vavr.

## 3. Collection Mappings to Distinguish

When Vavr integration is supported, Spring Data Commons provides notable mappings:

| Declared Vavr type | Vavr implementation used for mapping | Suitable Java source |
| --- | --- | --- |
| `io.vavr.collection.Seq<T>` | `io.vavr.collection.List<T>` | `java.lang.Iterable<T>` |
| `io.vavr.collection.Set<T>` | `io.vavr.collection.LinkedHashSet<T>` | `java.lang.Iterable<T>` |
| `io.vavr.collection.Map<K, V>` | `io.vavr.collection.LinkedHashMap<K, V>` | `java.util.Map<K, V>` |

This table describes result adaptation, not a promise that every query method on every data store can produce every source in the last column.

Three important consequences:

1. **`Seq` does not mean ArrayList-style random access.** The corresponding implementation in this mapping is Vavr `List`, not an automatic choice of `Vector` based on how the caller uses it.
2. **`Set` can reduce element count.** Two elements equal according to `equals` and `hashCode` are not kept as two distinct elements in the set.
3. **`Map` requires key–value data.** A list of entities does not automatically become a map keyed by `id` simply because the author changed the return type.

Declare the abstraction that expresses the actual need, such as `Seq<Product>` when needing a sequence of elements, rather than unnecessarily coupling application logic to a specific concrete implementation class.

### 3.1. The Traversable Case

Vavr `Traversable<T>` is a broader abstraction. When this type is supported as a query result, implementation selection may depend on the actual Java result shape: a List-like source maps to Vavr `List`, a Set source maps to `LinkedHashSet`, and a Map source maps to `LinkedHashMap`.

This makes the signature flexible but less specific for callers. If business logic requires preserving duplicates and positional operations, express that with `Seq` instead of relying only on `Traversable`. If business logic requires key lookup, define an explicit Map contract.

Do not use a broad type as a workaround for module support limitations. The underlying result source must still be properly produced and converted.

## 4. Prerequisites Before Declaring Repositories Returning Vavr

Before using Vavr directly, confirm the following in your project:

| Prerequisite | Why it is needed |
| --- | --- |
| Appropriate Vavr dependency on classpath | Java and the framework must recognize Vavr types |
| Spring Data Commons version includes the needed integration | Do not infer one version's capabilities from another |
| Data store module supports the relevant query form and result type | Commons does not replace the module's query executor |
| Source result can be adapted to the requested collection | `Iterable` and `Map` do not express the same data shape |
| Valid entity or projection mapping | Changing collections does not fix per-element mapping errors |

The library's main dependency is `io.vavr:vavr`. Choose the version according to the project's dependency configuration and verified compatibility; do not hardcode an arbitrary version number into this lesson and treat it as a universal Commons requirement.

If the project manages dependencies via a BOM or dependency management, check the version actually resolved. Successful compilation only proves the compiler sees Vavr types, not that the query method is executed and converted successfully by the framework.

## 5. Example Using Seq for Multi-Product Results

Suppose entity `Product` is mapped with these properties:

| Property | Illustrative type | Role |
| --- | --- | --- |
| `id` | `Long` | Product identifier |
| `category` | `String` | Product category |
| `name` | `String` | Display name |
| `price` | `BigDecimal` | Product price |

In a supporting module and version, the repository can declare:

```java
import io.vavr.collection.Seq;

import org.springframework.data.repository.Repository;

public interface ProductRepository extends Repository<Product, Long> {

    Seq<Product> findByCategoryOrderByNameAscIdAsc(String category);
}
```

`OrderByNameAscIdAsc` expresses the query ordering in the example. `id` serves as a tie-breaker so products with identical names still have deterministic ordering. Query name parsing and execution must be supported by the module.

The service can process results using the Vavr API:

```java
import java.math.BigDecimal;
import java.util.Objects;

import io.vavr.collection.Seq;

public class ProductCatalog {

    private final ProductRepository repository;

    public ProductCatalog(ProductRepository repository) {
        this.repository = Objects.requireNonNull(repository);
    }

    public Seq<String> namesAtOrAbove(
            String category,
            BigDecimal minimumPrice) {

        Objects.requireNonNull(category, "category");
        Objects.requireNonNull(minimumPrice, "minimumPrice");

        Seq<Product> products =
                repository.findByCategoryOrderByNameAscIdAsc(category);

        return products
                .filter(product ->
                        product.getPrice().compareTo(minimumPrice) >= 0)
                .map(Product::getName);
    }
}
```

The example assumes `price` is non-null and accessed properties remain valid within the application's data access scope. If the entity uses lazy loading, manage transactions or switch to an appropriate projection.

The price condition is placed in the service solely to illustrate `filter` and `map`. If only products at or above a price threshold are needed, consider pushing that condition down into a module-supported query to reduce the number of rows fetched and converted.

`filter` on the received collection is not automatically translated back into a database predicate.

### 5.1. Empty Results

A multi-element query should follow an empty-collection contract when there are no matches, rather than treating missing data as a `null` collection.

```java
Seq<Product> products =
        repository.findByCategoryOrderByNameAscIdAsc("UNKNOWN");

if (products.isEmpty()) {
    // No matching products.
}
```

With a custom implementation or handwritten adapter, keep this contract consistent. Do not call `head()` unless you know the sequence has elements; when optional handling is needed, use Vavr's `headOption()`.

An empty collection only means zero elements, not that the query failed. Data access exceptions must be handled according to their own contract, not silently turned into empty collections.

## 6. When Is Set Appropriate?

A declaration variant, if supported by the module:

```java
import io.vavr.collection.Set;

import org.springframework.data.repository.Repository;

public interface ProductSetRepository extends Repository<Product, Long> {

    Set<Product> findByCategoryOrderByNameAscIdAsc(String category);
}
```

Use `Set` when uniqueness based on element equality is part of the application contract.

Three concepts must be distinguished:

| Concept | Where it is decided |
| --- | --- |
| Removing duplicate rows via `DISTINCT` | Query engine and module mapping |
| Removing duplicate elements when inserting into Set | `equals` and `hashCode` of the Java object |
| Result traversal order | Source order combined with the specific collection contract |

Switching to `Set` does not automatically instruct the database to run `DISTINCT`. A query may have already transferred many rows before elements are collapsed at the collection layer, so rows read and final element count are not necessarily equal.

`LinkedHashSet` preserves source insertion order, but it does not invent sort criteria for an unordered query. If ordering has business meaning, specify query ordering and choose a result type that preserves that requirement.

Also exercise caution with entities whose `equals` or `hashCode` depends on mutable state. An immutable collection does not make fields inside entities immutable; mutating fields involved in hashing can break set lookup assumptions.

Do not choose `Set` merely to hide duplicate results without understanding the root cause. Duplicates may come from a join, projection, or query bug that belongs at the proper layer.

## 7. Map Is Not Shorthand for "Index by ID"

The following signature is not enough to define map keys:

```java
// Do not infer that the framework automatically uses Product.id as the key.
io.vavr.collection.Map<Long, Product> findByCategory(String category);
```

Even when the query returns multiple `Product`s, the declaration above does not specify:

- Whether the source data is actually a `java.util.Map` or just result rows.
- Which property acts as the key.
- How to resolve two rows sharing the same key.
- How to handle invalid keys or values per the application contract.

Being able to convert a Java `Map` into a Vavr `Map` does not mean the query engine automatically groups every result set into a `Map`. If a particular query API supports `Map` results, verify the exact meaning of that `Map`; for instance, a single row mapped by column name differs from multiple entities mapped by ID.

### 7.1. Building a Map Explicitly at the Application Layer

When you want to index products by ID, you can start with a query returning a module-supported Java `List`:

```java
import java.util.List;

import org.springframework.data.repository.Repository;

public interface ProductRows extends Repository<Product, Long> {

    List<Product> findByCategoryOrderByNameAscIdAsc(String category);
}
```

Then construct a Vavr `Map` with an explicit key policy:

```java
import java.util.Objects;

import io.vavr.collection.LinkedHashMap;
import io.vavr.collection.Map;

public class ProductIndex {

    private final ProductRows repository;

    public ProductIndex(ProductRows repository) {
        this.repository = Objects.requireNonNull(repository);
    }

    public Map<Long, Product> byId(String category) {
        Objects.requireNonNull(category, "category");

        java.util.List<Product> rows =
                repository.findByCategoryOrderByNameAscIdAsc(category);

        Map<Long, Product> indexed = LinkedHashMap.empty();

        for (Product product : rows) {
            Long id = Objects.requireNonNull(product.getId(), "product.id");

            if (indexed.containsKey(id)) {
                throw new IllegalStateException("Duplicate product id: " + id);
            }

            indexed = indexed.put(id, product);
        }

        return indexed;
    }
}
```

This example actively rejects duplicate keys. Another business rule might choose to keep the first value, keep the last value, or group into multiple values, but the policy must be stated explicitly rather than overwriting accidentally.

`indexed = indexed.put(...)` must capture the returned new value. Without reassignment, the variable still references the Map version before the update.

This is an application-layer transformation, not a requirement that the framework automatically support Map-by-ID query methods.

## 8. Explicit Conversion When Direct Support Is Missing

If the project has not confirmed direct Vavr return support from repositories, keep a module-supported Java return type and convert at the service boundary:

```java
import io.vavr.collection.List;
import io.vavr.collection.Seq;

java.util.List<Product> rows =
        repository.findByCategoryOrderByNameAscIdAsc("BOOK");

Seq<Product> products = List.ofAll(rows);
```

Here `repository` has the same contract as `ProductRows` in the previous section. This is an alternative to a repository returning `Seq` directly, not two methods with identical signatures differing only by return type in the same interface.

Common explicit conversions:

| Existing source | Desired target | Example |
| --- | --- | --- |
| Java Iterable | Vavr List or Seq | `io.vavr.collection.List.ofAll(rows)` |
| Java Iterable | Vavr LinkedHashSet | `io.vavr.collection.LinkedHashSet.ofAll(rows)` |
| Java Map | Vavr LinkedHashMap | `io.vavr.collection.LinkedHashMap.ofAll(javaMap)` |
| Vavr Traversable | Java List | `values.toJavaList()` |

Converting from `Iterable` to `Set` may drop duplicate elements. Converting from a collection to a `Map` requires an additional key-extraction rule if the source is not already a map. These conversions do not transform entities into DTOs and do not deep-copy individual objects.

The adapter approach clarifies responsibilities: the repository executes queries using a supported type; the application layer chooses the collection API suited to the domain.

Converting Java types to Vavr still incurs the cost of building a new collection structure. For large datasets, both the source and target collections may coexist in memory at once; do not treat conversion as memory-free.

## 9. Avoid Confusing Imports and Type Names

Identical short names often cause subtle bugs during code review:

| Short name | Types that can be confused |
| --- | --- |
| `List` | `java.util.List` and `io.vavr.collection.List` |
| `Set` | `java.util.Set` and `io.vavr.collection.Set` |
| `Map` | `java.util.Map` and `io.vavr.collection.Map` |
| `Stream` | `java.util.stream.Stream` and `io.vavr.collection.Stream` |

For example, a method declaring `List<Product>` means different things depending on imports. Do not read just the short name and assume it is a Java or Vavr collection.

When a class needs both collection families, import the frequently used type and write the fully qualified name for the other:

```java
import io.vavr.collection.Seq;

java.util.List<Product> rows = loadRows();
Seq<Product> products = io.vavr.collection.List.ofAll(rows);
```

`loadRows()` in this snippet represents an application-implemented method returning a Java `List`.

Vavr `Stream` is also not Java `Stream`. Do not apply `java.util.stream.Stream`'s `AutoCloseable` contract simply because the Vavr type shares the same short name. Nor does a repository adapting results into a Vavr collection prove that the application is streaming through a database cursor.

## 10. Collections Do Not Replace Projections, Pagination, or Sorting

### 10.1. Projections Determine Each Element's Shape

Suppose the module supports interface projections:

```java
import java.math.BigDecimal;

public interface ProductSummary {
    Long getId();
    String getName();
    BigDecimal getPrice();
}
```

A repository can combine collection types with projections when both capabilities are supported:

```java
Seq<ProductSummary> findByCategoryOrderByNameAscIdAsc(String category);
```

The projection defines each element as `ProductSummary`; `Seq` defines how the element collection is represented. Missing field mappings, aliases, or projection property errors are not fixed by changing `List` to `Seq`.

If you want to return immutable data independent of the persistence context, inspect both the DTO/projection and the values it holds. Changing only the outer collection is insufficient.

### 10.2. Page Has Its Own Metadata

`Page<Product>` contains content along with pagination metadata. A `Seq` only represents a sequence of elements; it does not carry total element counts, page numbers, or next-page availability.

If you want to use Vavr for a page's content:

```java
Page<Product> page = repository.findByCategory(category, pageable);

Seq<Product> content =
        io.vavr.collection.List.ofAll(page.getContent());

long totalElements = page.getTotalElements();
```

This snippet assumes the repository also declares the corresponding paginated query:

```java
Page<Product> findByCategory(String category, Pageable pageable);
```

`Page` and `Pageable` belong to `org.springframework.data.domain`. If returning a custom response, forward the metadata callers still need rather than keeping only `content` and calling it a complete page.

Do not change it to `Page<Seq<Product>>` expecting the framework to swap `Page`'s content collection. `Page`'s generic parameter is the **per-element** type; that signature describes a page whose elements are `Seq`s. The same rule applies when combining with `Slice` or `Window`.

### 10.3. Ordering Must Be Defined Before Conversion

`Seq` preserves the order of the source passed in, but it does not turn a query without `ORDER BY` into a stably ordered one.

Re-sorting in the application can also differ from database sorting due to collation, case rules, or null handling. If pagination or scrolling relies on query order, do not re-sort after receiving data and assume metadata or continuation positions still describe the same traversal.

## 11. Do Not Generalize Support to Every Collection

A type may implement `Iterable` or `Collection` and still be unsuitable as a query method return type.

For instance, an application might want to return a collection from another library, a specialized queue, or a custom collection class. Merely having an `iterator()` method or a collection-accepting constructor does not prove Spring Data knows how to instantiate that type.

Distinguish three cases:

1. **Return types directly supported by the framework and module.** Recognition, query execution, and conversion mechanisms exist for them.
2. **Types constructible via library APIs at the application layer.** These may require an explicit adapter after the repository returns results.
3. **Wrappers with a dedicated integration contract.** For example, `Streamable`-based wrappers must satisfy the contract Spring Data supports, rather than assuming support because they "look like a collection".

Do not assume that registering a property converter in the entity mapping layer makes the outermost query method return collection supported. Persistent property conversion and query return-type adaptation are two different extension points.

Without confirmed direct support, the easiest-to-control approach is returning an appropriate Java type and converting to the library type at the application boundary.

## 12. Performance and Immutability Properly Understood

### 12.1. A Collection Is Not a Cursor

Changing the return type to `Seq` does not commit the driver to fetching row by row from the server. A query may build a full Java `List` first and then convert it to a Vavr `List`.

For millions of elements, evaluate result limits, pagination, scrolling, or module-supported streaming mechanisms. Choosing an immutable collection does not make memory usage constant.

### 12.2. Operation Cost Depends on Data Structure

The `Seq` abstraction does not guarantee every operation has the same cost profile as `ArrayList`. Vavr `List` suits linked-list operations; repeated indexed access or appending to the end may not fit performance requirements.

If the domain needs a different structure, intentionally convert to the appropriate Vavr or Java type after receiving the data. Do not assume the framework selects the optimal structure based on future usage.

### 12.3. Container Immutability Does Not Make Entities Thread-Safe

Two threads reading the same immutable collection can still access mutable entities inside it concurrently. Sessions, lazy proxies, and transactions may have their own thread constraints.

If sharing data across threads is needed, design independent data and immutable element state rather than relying solely on the outer collection type.

### 12.4. External APIs Have Their Own Serialization Contracts

Do not assume a serializer configured for Java `List` will serialize every Vavr type into JSON as the API expects. Serialization behavior must be verified against the actual serializer and configuration.

You can keep Vavr inside the business layer and convert to response DTOs and API-specified collections at the output boundary. This also prevents internal library choices from unintentionally becoming public API contracts.

## 13. Choosing Based on Requirements

| Need | Option to consider | What must be verified |
| --- | --- | --- |
| Sequence preserving duplicates and source order | Vavr `Seq` | Return type support, query ordering, operation cost |
| Set of unique elements by Java equality | Vavr `Set` | `equals`, `hashCode`, collapsed elements, and required order |
| Lookup by business key | Vavr `Map` via adapter or supported query mechanism | Map source, key, duplicate policy, and missing values |
| Unsure if module supports Vavr directly | Java `List` then convert | Conversion cost and where adapter responsibility lives |
| Need total count and page metadata | `Page` then adapt content when needed | Not losing metadata or misusing generics |
| Need to process very large datasets | Appropriate limit, paging, scrolling, or stream mechanism | Data store support and resource lifecycle |
| Using collections from another library | Check support or convert explicitly | Do not infer support from implementing `Iterable` |

There is no single best collection type for every repository. Choose types based on data semantics and verified capabilities of the running system.

## 14. Common Mistakes and Verification Cases

| Situation | Possible mistake | What to confirm |
| --- | --- | --- |
| Compiles but repository initialization fails | Dependency present but return type or query unsupported | Framework integration, module, and actual signature |
| Called `append` or `put` yet data didn't change | Ignored returned new collection | Assign or return the updated result |
| Element count dropped when switching to `Set` | Elements merged by equality | Content, cardinality, and uniqueness contract |
| Data order varies between calls | Query source lacks deterministic ordering | Query-layer sorting and tie-breaker keys |
| Wanted Map by id but conversion failed | Source is just rows, not a map | Build explicit key–value mapping |
| Entities inside collection still mutate | Only the container is immutable | Element design, DTOs, and persistence context |
| Pagination metadata disappeared | Converted only content to `Seq` and dropped `Page` | Metadata callers still require |
| Wrong API or type in signature | Confused Java and Vavr imports | Fully qualified type names and runtime types |
| High memory usage | Materialized large data or held both source and target | Data volume, pipeline, and retained collections |

When integrating into a real project, include representative data for these cases:

- No results: receive an empty collection per contract.
- Single and multiple results: elements and order match the query requirement.
- Equal elements: `Seq` preserves what should be kept; `Set` collapses per intended policy.
- Duplicate keys when building a `Map`: handled per policy without accidental overwrites.
- Duplicate product names: tie-breaker key maintains deterministic ordering.
- Projections: each element maps properly before using the collection.
- Large data: collection creation cost and result bounds remain acceptable.
- Conversion to Java or response DTOs: content and consumer contract stay intact.

An in-memory example using Vavr `List.of(...)` only proves the collection API works. It does not prove a real query method is supported by the module or that data maps accurately from storage.

## 15. Self-Assessment Scenarios

### A. Wanting an Automatic Map by ID

A developer changes `List<Product>` to `Map<Long, Product>` as the return type and expects the framework to automatically use `id` as the key.

Identify the missing information. Design an adapter stating explicitly how keys are extracted and how duplicate keys are handled.

### B. Switching to Set to Remove Duplicate Records

A join query returns multiple rows referencing the same product. The team uses Vavr `Set` so the displayed count shrinks.

Distinguish query-level deduplication from Java object equality. List the facts that must be checked before concluding `Set` solves the requirement properly.

### C. Immutable Collection Yet Entity Still Mutated

A service receives `Seq<Product>`, grabs the first element, and calls a setter. The author believes this cannot affect state because `Seq` is immutable.

Explain the difference between container immutability and element immutability, plus what must be checked if `Product` is managed by a persistence context.

### D. Another Collection Library on the Classpath

A collection type from another library implements `Iterable`. A developer declares that type directly on the repository assuming Spring Data knows how to create it.

State the support aspects that must be verified and propose an explicit conversion approach if direct integration does not exist.

### E. Using Page with Seq

The team wants to keep pagination metadata and changes the signature to `Page<Seq<Product>>` so content uses Vavr.

Explain what the generic type means in this signature. Propose how to convert page content while preserving required metadata.

### F. Using Seq for Ten Million Results

A job switches from Java `List` to Vavr `Seq` expecting memory no longer to grow because it uses functional programming.

Point out the steps that can still materialize data. Choosing a fetching strategy must be evaluated against store capabilities and processing requirements.

## 16. Practical Workflow

1. Define the result contract: sequence, set, or key–value mapping.
2. Check which return types are supported by Commons, the module, and the project version.
3. Verify the source result shape before converting collections.
4. Keep queries, projections, sorting, and metadata aligned with data requirements.
5. Use Vavr directly once support is confirmed, or build an explicit adapter from an appropriate Java type.
6. Verify cardinality, equality, duplicate keys, empty data, and memory cost.
7. Keep boundaries clear between internal collections, DTOs, transactions, and API contracts.

Vavr collections help express immutable data handling in Java. To use them properly in Spring Data, that choice must go hand in hand with understanding source result types and individual data store module capabilities.