# Custom Wrapper Types and Supported Collection Libraries

## Lesson Objectives

A query method does not have to return `List<T>`. Spring Data has mechanisms to work with `Streamable<T>`, certain custom wrappers around result sets, and collection types from integrated libraries. These options help repository contracts express domain language more clearly, while still obeying discovery rules and store capabilities.

After this lesson, you can:

- Explain the role of `Streamable<T>` in the query result contract.
- Write a custom wrapper that meets the conditions for Spring Data to construct directly from results.
- Distinguish a result-set wrapper from entities, projections, and pagination metadata.
- Identify commonly supported Vavr collection types and how they convert from appropriate Java sources.
- Avoid wrong inferences about streaming, immutability, result counts, and processing costs.

## 1. Why Is a Result-Set Wrapper Type Needed?

Suppose a module has a product domain:

```text
Product
├── id: Long
├── tenantId: String
├── name: String
├── price: BigDecimal
└── active: boolean
```

In the examples, all prices are expressed in VND, have non-null values, and follow the same application currency rules. The domain must be mapped according to the actual store; the model above does not automatically create a table or collection.

A repository returning a list is a standard option:

```java
List<Product> findByTenantIdAndActiveTrue(String tenantId);
```

If many places need to sum listed prices, select products above a price threshold, or combine result sets, that logic easily gets duplicated at call sites. A `Products` type can centralize behaviors related to a product collection:

```text
Product result set
        │
        ▼
Products
├── iterate over each product
├── use Streamable operations
└── compute total price per defined rules
```

`Products` here is a read-result wrapper type. It does not automatically become a persisted aggregate and does not create additional relationships in the persistence domain.

Choose a wrapper when it adds meaningful semantics or useful behavior. Merely renaming `List<Product>` to a class holding one field without a clear contract does not necessarily make the API easier to use.

## 2. What Abstraction Is `Streamable<T>`?

`org.springframework.data.util.Streamable<T>` is a Spring Data Commons abstraction built on `Iterable<T>`. It lets you traverse elements, create a non-parallel Java Stream, and use convenience operations like `map`, `filter`, or combining sources with `and`.

Example with an existing set of products:

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.stream.Collectors;

import org.springframework.data.util.Streamable;

Streamable<Product> products = Streamable.of(existingProducts);

List<String> expensiveNames = products
        .filter(product -> product.getPrice()
                .compareTo(new BigDecimal("100000")) >= 0)
        .map(Product::getName)
        .stream()
        .collect(Collectors.toList());
```

`existingProducts` is an `Iterable<Product>`; `Product` has the corresponding getters. The filtering operations in this snippet are applied while traversing the Java source. They are not automatically translated into database query predicates.

### 2.1. Can Be Used Directly as a Return Type

With stores supporting this contract, a query method can return:

```java
Streamable<Product> findByTenantIdAndActiveTrue(String tenantId);
```

No results are represented by a source with zero elements per the multi-result contract. There is no need to add `Optional<Streamable<Product>>` just to express an empty set.

### 2.2. `Streamable` Does Not Automatically Guarantee Datastore Streaming

`Streamable` helps represent and process an iterable set. It does not automatically promise that the driver will read incrementally with a cursor, that data has not been materialized, or that memory usage is constant.

A store may have already fetched results into a collection before returning the wrapper. Operations deferred at the Java layer only defer source processing; they do not automatically make the database query lazy.

`Streamable` also does not provide the same lifecycle contract as a repository method returning `Stream<T>` that may be holding datastore resources. Do not use this wrapper to replace obligations around managing transactions, connections, or closing streams as required by the store.

## 3. Conditions for Spring Data to Recognize a Custom Wrapper

For the `Streamable`-based wrapper mechanism, a custom return type must satisfy two main conditions:

1. Implement `Streamable<T>` with the appropriate element type.
2. Provide a way to construct the wrapper from a `Streamable`, via an appropriate constructor or a static factory method named `of(…)` or `valueOf(…)` taking a `Streamable`.

Example of the expected shape:

```text
Products implements Streamable<Product>
        │
        └── static Products of(Streamable<Product> source)
```

These conditions describe the wrapper recognition mechanism; they do not guarantee that every query type of every module supports that return type. Check the capabilities and versions of Commons and the storage module in use.

### 3.1. Why Having Only a `List` Field Is Not Enough

The following class can be a valid application DTO:

```java
final class ProductsResponse {
    private final List<Product> items;

    ProductsResponse(List<Product> items) {
        this.items = items;
    }
}
```

However, simply declaring it as a return type does not instruct Spring Data to infer that every `List<Product>` should be wrapped into this class. It does not satisfy the `Streamable` wrapper mechanism just described.

Similarly, a factory named `fromList(List<Product>)` does not automatically become an `of(Streamable)` or `valueOf(Streamable)` factory recognized by that mechanism. Factory names and signatures are part of the technical contract to follow.

### 3.2. Constructor and Factory Are Alternative Options

You can use a constructor taking `Streamable<Product>` instead of a factory, or a `valueOf` factory instead of `of`. There is no need to add every initialization form just to give Spring Data multiple choices.

For a given wrapper, keep one clear creation path. Keeping the `Product` generic consistent across the implemented `Streamable` type, input source, and iterator helps the infrastructure identify elements accurately and keeps Java code more type-safe.

## 4. Writing a Complete Wrapper

Example without needing Lombok or collection libraries outside the JDK:

```java
import java.math.BigDecimal;
import java.util.Iterator;
import java.util.Objects;

import org.springframework.data.util.Streamable;

public final class Products implements Streamable<Product> {

    private final Streamable<Product> source;

    private Products(Streamable<Product> source) {
        this.source = Objects.requireNonNull(source, "source");
    }

    public static Products of(Streamable<Product> source) {
        return new Products(source);
    }

    @Override
    public Iterator<Product> iterator() {
        return source.iterator();
    }

    public BigDecimal totalPriceVnd() {
        return stream()
                .map(Product::getPrice)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
    }
}
```

Key parts:

- The class implements `Streamable<Product>` to indicate it is a set of `Product` elements.
- The public `of` factory accepts the exact `Streamable<Product>` abstraction.
- `iterator()` delegates to the source.
- `totalPriceVnd()` is a calculation behavior over the contained elements.
- The non-null check on the source protects the wrapper's state; it does not forbid an empty source.

The example assumes `getPrice()` does not return null and all elements use the same currency unit. If the domain has multiple currencies, group or convert according to an explicit contract before summing. The wrapper does not automatically know exchange rates or rounding rules.

### 4.1. An Empty Set Is a Valid Value

With an empty source, `totalPriceVnd()` returns `BigDecimal.ZERO` because the `reduce` operation has zero as its identity value.

That is a business decision of the sum method. A method computing an average or picking the most expensive product will need its own decision for an empty set; do not assume every aggregation can return zero.

### 4.2. A Wrapper Is Not Automatically an Immutable Snapshot

The `source` field is `final`, yet that only prevents reassigning the reference inside the wrapper. It does not freeze the underlying collection or the state of each `Product`.

If an independent snapshot is needed at the application layer, design data copying or mapping into appropriate immutable values. The example above merely wraps the provided source and does not deep-copy entities.

## 5. Returning a Wrapper Directly from a Repository

With a supporting store, you can declare:

```java
import org.springframework.data.domain.Sort;
import org.springframework.data.repository.Repository;

interface ProductRepository extends Repository<Product, Long> {

    Products findByTenantIdAndActiveTrue(
            String tenantId, Sort sort);
}
```

Conceptual flow:

```mermaid
flowchart TD
    A[Query method returns Products] --> B[Identify Product as element type]
    B --> C[Store executes tenantId and active criteria]
    C --> D[Prepare suitable result source]
    D --> E[Create wrapper via of taking Streamable]
    E --> F[Caller receives Products]
```

This is a model explaining result adaptation, not the detailed sequence of every component in every module.

Callers can use it as follows:

```java
Products products = repository.findByTenantIdAndActiveTrue(
        tenantId,
        Sort.by(Sort.Order.asc("name"), Sort.Order.asc("id"))
);

BigDecimal total = products.totalPriceVnd();
```

Tenant and status filters belong to the query method. `Sort` controls ordering according to the store's capabilities. `Products` adds behavior on top of the result; it does not inject those two filter conditions on its own.

### 5.1. Operations on the Wrapper Are Not Automatically Pushed to the Database

```java
Products products = repository.findByTenantIdAndActiveTrue(
        tenantId, Sort.unsorted());

long expensiveCount = products
        .filter(product -> product.getPrice()
                .compareTo(new BigDecimal("100000")) > 0)
        .stream()
        .count();
```

The price filter in this snippet is Java-side processing over the source returned by the repository. It does not automatically append `price > ...` to the invoked query method.

If data is large and only a count or sum is needed, consider a count query, aggregation, or declared query supported by the store. A wrapper helps organize the API; it does not automatically optimize the execution plan.

### 5.2. Combining Sources Does Not Mean Merging Queries

`Streamable.and(...)` can combine iterating over two sources. If the two sources come from two repository calls, they can still be two separate queries.

This combination also does not deduplicate, create a unified sort order, or guarantee both reads belong to the same data snapshot. Those requirements must be designed separately according to business logic and the store.

## 6. Wrappers, Projections, and Pagination Solve Different Problems

| Mechanism | Primary responsibility |
| --- | --- |
| Wrapper such as `Products` | Wraps an element set and adds behavior over the set |
| Projection | Describes the shape of each result element |
| `Optional<Product>` | Expresses at most one element that may be absent |
| `Page<Product>` | Wraps page data together with total-count metadata |
| `Slice<Product>` | Wraps a slice of data together with next-slice availability |

### 6.1. A Wrapper Does Not Automatically Create a Projection

`Products implements Streamable<Product>` still declares the element type as `Product`. Adding a `names()` method to the wrapper to extract names does not instruct the backend to read only the `name` field.

If a different element shape is needed, choose a projection or DTO supported by the store. Whether read data volume can be optimized also depends on the projection type and the actual query.

### 6.2. A Wrapper Does Not Automatically Know the Total Record Count

A wrapper taking only `Streamable<Product>` is not automatically supplied with information such as:

- Total number of elements matching the entire condition in the database.
- Page index and page size.
- Total number of pages.
- Whether a next page exists.

Iterating over the source and counting only tells you the number of elements in that source. If the source only holds ten products because the query was limited, that count does not become the total number of products in the data store.

A class requiring a constructor `(Streamable<Product> items, long totalElements)` also does not match the single-source wrapper creation path described earlier. The infrastructure does not invent a count query to supply the second parameter.

If page metadata is needed, you can keep `Page<Product>` at the repository contract and construct the response type in the service. A `Products` instance built from `page.getContent()` only wraps that page's content; `Page` metadata must be kept separately if callers need it.

## 7. External Library Collections: Only Integrated Forms

Having a collection library on the classpath does not mean every type from that library can be used directly as a repository return type.

One integration example in Spring Data Commons is Vavr. When using a Commons version with matching support, the appropriate dependency is present, and the store supports that result contract, a repository can use recognized Vavr types.

Common conversion forms are described as follows:

| Vavr collection type | Vavr implementation used when adapting Java source | Appropriate Java source |
| --- | --- | --- |
| `io.vavr.collection.Seq` | `io.vavr.collection.List` | `java.lang.Iterable` |
| `io.vavr.collection.Set` | `io.vavr.collection.LinkedHashSet` | `java.lang.Iterable` |
| `io.vavr.collection.Map` | `io.vavr.collection.LinkedHashMap` | `java.util.Map` |

The table illustrates collection adaptation mechanics; it does not guarantee every backend can produce every source form. Specific types such as Vavr `List` must also be checked against the set of return types supported by the Commons/module version in use.

There is no need to pin a specific dependency version in the lesson examples. When implementing, use your project's compatible version set and verify support in the exact storage module.

### 7.1. Example of a Repository Returning Vavr

```java
import org.springframework.data.domain.Sort;
import org.springframework.data.repository.Repository;

interface ProductVavrRepository extends Repository<Product, Long> {

    io.vavr.collection.Seq<Product> findByTenantIdAndActiveTrue(
            String tenantId, Sort sort);

    io.vavr.collection.Set<Product> findByTenantIdAndNameStartingWith(
            String tenantId, String prefix);
}
```

Using fully qualified names in the example avoids confusion with JDK `List`, `Set`, or `Map` interfaces. In real source code, you can import the chosen type if it does not introduce ambiguity.

Conditions such as `ActiveTrue` and `StartingWith` must still be supported by the store. Switching collections from JDK to Vavr does not make an unsupported store keyword valid.

### 7.2. Collection Immutability Is Shallow Immutability

A Vavr collection does not mutate its structure in place like a typical mutable collection. Operations such as appending an element return a new collection:

```java
io.vavr.collection.Seq<Product> original =
        repository.findByTenantIdAndActiveTrue(tenantId, Sort.unsorted());

io.vavr.collection.Seq<Product> extended = original.append(extraProduct);
```

`original` retains its old structure. However, the `Product` objects inside may still be mutable. An immutable collection does not automatically turn entities into immutable value objects or detach entities from the persistence context.

If the goal is sharing read-only data that cannot be modified, examine both the collection structure and the element type.

## 8. `Seq`, `Set`, and `Map` Have Distinct Contracts

### 8.1. `Seq` Holds a Sequence of Elements

`Seq` fits when the caller needs a sequence and wants to use Vavr's collection API. It does not automatically remove equal elements.

Meaningful order must be established through the query, `Sort`, or an appropriate rule. A sequence preserving the source's order does not turn an unordered source into a list that stays stable across queries.

### 8.2. `Set` Deduplicates by Element Equality

A `Set` removes equal elements according to the equality/hash code rules of the element type and the corresponding implementation. For entities, this makes the design of `equals` and `hashCode` important.

Do not swap `List` for `Set` to fix a broken join query or replace a unique constraint. Two records violating a business key are not necessarily considered equal objects; conversely, an inappropriate equality rule can drop elements you needed to keep.

The adapter choosing an iteration-order-preserving implementation like `LinkedHashSet` only preserves source order within that mechanism. It does not automatically add `ORDER BY` or an index to the database.

### 8.3. `Map` Requires a Source with Key and Value Semantics

Support for adapting a Java `Map` to a Vavr `Map` does not mean you can write a query method reading multiple `Product` instances and automatically receive a map keyed by `id` without defining how keys are built.

You must know:

- What data shape does the backend/query return?
- What is the key and what is the value?
- If two elements produce the same key, how is that handled?
- Does the `Map` type supported by the store in that context describe a data row, a projection, or another structure?

If the need is indexing products by `id`, convert explicitly in the service or an appropriate wrapper. That is an application operation, not an automatic consequence of declaring `Map<Long, Product>`.

## 9. Wrapper Types That Are Not Inferred Automatically

The following shapes need to be analyzed by specific mechanism rather than relying on class names:

| Desired type | Why support cannot be inferred automatically |
| --- | --- |
| `ApiResponse<List<Product>>` | An API envelope does not automatically belong to the `Streamable` wrapper mechanism |
| `ProductsResponse` with a constructor taking `List<Product>` | Does not match the wrapper recognition shape described |
| `SearchResult<Product>` needing total count and runtime duration | A query method does not supply that metadata automatically |
| An arbitrary immutable collection | Needs an adapter/integration for that exact type, not just a dependency |
| Generic wrapper using raw types | Can lose element metadata and make the contract hard to recognize |

Registering a converter in an application's `ConversionService` also does not guarantee the repository result-handling pipeline will apply that converter to every return type. Distinguish data conversion mechanisms, store mapping, and repository wrapper adaptation.

If a type is not supported directly, the clear implementation path is to return a type already supported by the store and wrap it in the service, or use a custom fragment when control over querying and conversion is needed.

## 10. Result Cost and Lifecycle Still Must Be Managed

A wrapper does not alter the following characteristics on its own:

- How many elements the query actually reads.
- Mapping cost per element.
- Number of source traversals when calling multiple aggregations.
- Additional queries triggered by accessing lazy entity properties, if any.
- Transaction and datastore resource lifecycles.

`totalPriceVnd()` in the example traverses the entire source each time it is called. Calling multiple aggregations sequentially can cause multiple traversals. This may be reasonable for a small set, yet it should not be mistaken for an aggregation executed on the database.

A wrapper also does not cache results or establish a point-in-time validity window. If snapshots, caching, or consistent reporting are needed, design them as separate requirements.

For tasks needing only one large aggregate value, backend aggregation can be more appropriate than loading every entity and summing in Java. The choice also depends on the store, calculation precision, and business requirements.

## 11. Choosing a Return Type by Requirement

| Requirement | Possible choices |
| --- | --- |
| Caller only needs a simple list | `List<T>` or a commonly supported collection |
| Need Commons' convenient traversal and combination API | `Streamable<T>` |
| Need domain behavior over a result set | Wrapper implementing `Streamable<T>` with an appropriate creation path |
| Project uses Vavr consistently | Vavr collections supported by Commons and the store |
| Need total pages or next-page info | `Page<T>` or `Slice<T>` per store capabilities |
| Need incremental reading with resource management | Streaming/cursor contract of the exact module |
| Need an HTTP envelope with rich metadata | Build the response in service/controller from repository results |

A repository can return `Products` without requiring the HTTP API to serialize that wrapper directly. The external response shape is a separate contract; you can map the wrapper to a DTO when needed.

## 12. Identifying Errors at the Right Layer

| Symptom | What to check |
| --- | --- |
| Wrapper type is treated as an element needing mapping | Are generics and `Streamable` recognition conditions correct? |
| Wrapper cannot be instantiated | Do constructor/factory have the right name, input type, and visibility? |
| Vavr collection is rejected | Are dependency, version, and module support level compatible? |
| Returns `Map` without the expected key mapping | Does the query source actually produce a map with that key/value contract? |
| Result set loses elements when switched to `Set` | Do element equality and hash code match intent? |
| Page total count lost when wrapping data | Are you wrapping only the content of a `Page`? |
| Too much data is still being loaded | Is filtering/aggregation running post-query instead of on the backend? |
| Immutable collection yet entities still change | Are you confusing structural immutability with element immutability? |
| Result fails when used outside a transaction | Do elements or the source still depend on resources/lazy loading? |

When verifying a wrapper, useful cases include an empty source, single element, multiple elements, equal elements, and multiple traversals. For library collections, test the exact runtime type the API promises to support, the expected order, and how data is converted.

This verifies the result contract. It does not replace verifying tenant filter conditions, mappings, indexes, or backend query capabilities.

## 13. Self-Check Exercises

### Exercise 1: Wrapper Recognition

A `Products` class has a `List<Product>` field and a constructor taking `List<Product>`, but does not implement `Streamable`. Is that enough for Spring Data to automatically wrap results using the mechanism in this lesson?

**Answer Hint:** Not enough. It must implement `Streamable<Product>` and have an appropriate constructor or `of`/`valueOf` factory taking `Streamable`. Without that mechanism, wrap explicitly at the application layer or use a custom implementation.

### Exercise 2: Where Does Total Price Run?

The repository returns `Products`, and then the service calls `totalPriceVnd()`. Can you conclude the backend ran a `SUM` aggregation query?

**Answer Hint:** No. The method in the example sums elements using a Java Stream. To have the backend compute the sum, use the corresponding query/aggregation capability.

### Exercise 3: Is There an Overall Total Count?

A wrapper is created from ten elements of a single page. Iterating the source and counting ten elements—does that mean the entire filter matches only ten products?

**Answer Hint:** No. That is only the size of the current source. The overall total needs appropriate metadata or a count query; `Streamable` does not supply that information automatically.

### Exercise 4: Immutability

A Vavr `Seq<Product>` cannot have its structure mutated in place. Can you conclude the `Product` objects inside also cannot be modified?

**Answer Hint:** No. An immutable collection structure does not automatically make entities immutable. Check the contract of the element type itself.

### Exercise 5: Map by Identifier

You want `Map<Long, Product>` keyed by `id`. Does merely changing the return type of a derived query reading multiple products to Vavr `Map` establish this key rule?

**Answer Hint:** No. You need a store-supported map source or an explicit transformation specifying the key-generation rule and duplicate-key handling.

### Exercise 6: Wrappers and Streaming

A query method returns `Products implements Streamable<Product>`. Is that enough to guarantee the query does not materialize the entire result and always uses constant memory?

**Answer Hint:** No. Check how the store, provider, and driver execute it. `Streamable` describes traversal capability, not a backend cursor or resource guarantee.

## Key Takeaways

- `Streamable`-based wrappers need the exact interface plus a constructor or `of`/`valueOf` factory taking an appropriate source.
- Wrappers add behavior over a result set; projections, pagination, and streaming have separate contracts.
- Vavr is an integrated collection example; verify the exact type, dependency, version, and store support.
- `Seq`, `Set`, and `Map` differ in ordering, equality, and key contracts; do not swap them interchangeably just to make a query compile or run.
- Convenient collection APIs do not automatically change how much data is read, where calculations run, or datastore resource lifecycles.
