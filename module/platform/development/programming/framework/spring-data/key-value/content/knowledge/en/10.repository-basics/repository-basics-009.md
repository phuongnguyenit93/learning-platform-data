# Handling Return Values, Missing Entities, and Result Ordering

Spring Data KeyValue repositories allow applications to interact with entities through a unified contract. However, each method has its own return type and meaning: `findById` returns `Optional`, `findAll` returns `Iterable`, and delete operations typically do not return entities. In addition, a query may find no results, find multiple results, or return data in an unspecified order.

When writing services or APIs, you must explicitly address three concerns: interpreting return values properly, defining behavior when an entity does not exist, and relying on result ordering only when that ordering has been explicitly requested. These rules are especially important with Map-backed repositories because Map iteration order is not business ordering.

## 1. Repository and Return Type Contract

A basic repository can extend `CrudRepository`:

```java
import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, String> {
}
```

The two generic parameters are the entity type and the ID type, respectively. `CrudRepository` defines basic operations whose return types convey the outcome to callers:

| Method | Return Type | Meaning |
|---|---|---|
| `save(entity)` | `S` | The saved entity |
| `saveAll(entities)` | `Iterable<S>` | The saved entities |
| `findById(id)` | `Optional<T>` | Presence or absence of an entity with that ID |
| `existsById(id)` | `boolean` | Whether the ID exists |
| `findAll()` | `Iterable<T>` | Currently available entities |
| `findAllById(ids)` | `Iterable<T>` | Entities found among the requested IDs |
| `count()` | `long` | Current number of entities |
| `deleteById(id)` | `void` | Request deletion by ID |
| `delete(entity)` | `void` | Request deletion of the entity |

Do not assume every read method returns an index-accessible collection. `Iterable` only guarantees traversal; if sorting, positional access, or Stream processing is needed, the service can convert the result into a `List`.

## 2. Handling Optional When Finding by ID

`findById` does not return `null` directly. It returns `Optional<Product>` to represent two outcomes: an entity exists or no entity was found.

```java
Optional<Product> result = repository.findById("p-100");

if (result.isPresent()) {
    Product product = result.get();
    System.out.println(product.getName());
} else {
    System.out.println("Product not found");
}
```

Never call `get()` before confirming the `Optional` holds a value. In business code, `Optional` methods usually express intent more concisely:

```java
public Product findOrNull(String id) {
    return repository.findById(id).orElse(null);
}

public Product requireProduct(String id) {
    return repository.findById(id)
            .orElseThrow(() -> new ProductNotFoundException(id));
}
```

`orElse(null)` is only appropriate when the caller's method contract allows a `null` result. For a service requiring that a product must exist, `orElseThrow` turns missing data into an explicit business exception.

Example custom exception:

```java
public class ProductNotFoundException extends RuntimeException {

    public ProductNotFoundException(String id) {
        super("Product not found with ID: " + id);
    }
}
```

At the web layer, this exception can be mapped to HTTP `404 Not Found` via `@ExceptionHandler` or the application's global error-handling mechanism. The repository layer merely reports that no entity exists; the service/controller layer decides its business meaning and appropriate response.

## 3. Choosing Behavior When an Entity Does Not Exist

Not every missing entity is an error. Behavior should depend on the operation's purpose:

| Operation | Typically Appropriate Behavior |
|---|---|
| View details by ID | Return `404` or an empty/no-data result |
| Update by ID | Report a not-found error before updating |
| Delete by ID | Define explicitly whether repeated deletion succeeds or reports not found |
| List search | Return an empty collection when there are no matches |
| Existence check | Use `existsById` if only a true/false answer is needed |

Example update requiring an existing entity:

```java
public Product changePrice(String id, long newPrice) {
    Product product = repository.findById(id)
            .orElseThrow(() -> new ProductNotFoundException(id));

    product.setPrice(newPrice);
    return repository.save(product);
}
```

This snippet does not create a new product when the ID does not exist. That is the right choice when business logic requires updating an existing product. If the requirement is an *upsert* (update if present, create if absent), express that behavior explicitly in the service rather than accidentally relying on how an adapter processes a save call.

For deletion, `deleteById` returns `void`, so the caller cannot tell from the return value whether an entity was actually deleted. If business logic needs to distinguish the two cases, check beforehand:

```java
public boolean deleteIfPresent(String id) {
    Optional<Product> product = repository.findById(id);
    if (product.isEmpty()) {
        return false;
    }

    repository.delete(product.get());
    return true;
}
```

Checking then deleting are two separate operations. If multiple threads can modify the same data, the entity could be deleted after the check or modified before the delete call. Thus, returning `true` in this example indicates that the service found the entity and issued a delete request; it is not an atomic transaction guarantee across all adapters.

## 4. Empty Results When Querying Multiple Entities

For queries that can return multiple entities, use `Iterable<T>`, `Collection<T>`, or a collection type matching the repository contract. When there are no results, the standard handling is returning an empty collection rather than throwing a "not found" error as in detail lookups.

Example repository declaring a query by status:

```java
public interface ProductRepository
        extends CrudRepository<Product, String> {

    Iterable<Product> findByStatus(String status);
}
```

A service can return the result collection as-is:

```java
public Iterable<Product> findActiveProducts() {
    return repository.findByStatus("ACTIVE");
}
```

If there are no `ACTIVE` products, the result is an empty collection. In list APIs, returning HTTP `200 OK` with an empty array is generally more appropriate than `404`, because the list resource itself exists even when no items currently match.

If a query method is declared to return `Optional<Product>`, that expresses a business expectation of at most one result. If there are no matches, the `Optional` is empty; if the query actually matches multiple entities, Spring Data may throw `IncorrectResultSizeDataAccessException`. Only use a single-valued return type when uniqueness is guaranteed by data or business rules.

## 5. Understanding findAllById Properly

`findAllById(ids)` takes a collection of IDs and returns the entities found. The `CrudRepository` contract allows the result to contain fewer elements than the input IDs because missing IDs are omitted. The order of returned entities is also not guaranteed to match the order of input IDs.

Example input:

```java
List<String> ids = List.of("p-200", "p-100", "p-404");
Iterable<Product> found = repository.findAllById(ids);
```

Suppose `p-404` does not exist. The result contains only the two products found; there is no placeholder element for `p-404`. You also must not assume `p-200` will always appear before `p-100` just because that ID came first in the input list.

If the service needs to preserve the caller's requested ID order, index the results by ID and reconstruct the list in input order:

```java
public List<Product> findInRequestedOrder(List<String> ids) {
    Map<String, Product> byId = new HashMap<>();
    repository.findAllById(ids).forEach(product ->
            byId.put(product.getId(), product)
    );

    List<Product> ordered = new ArrayList<>();
    for (String id : ids) {
        Product product = byId.get(id);
        if (product != null) {
            ordered.add(product);
        }
    }
    return ordered;
}
```

The reconstructed list preserves the input ID order and skips missing IDs. If you need to report all missing IDs, you can collect IDs absent from `byId` in the same loop. If the input contains duplicate IDs, the example above also duplicates the corresponding entity; deduplicate beforehand if the business contract requires each entity to appear at most once.

## 6. Do Not Assume Ordering for findAll

`findAll()` returns the currently available entities, but the `CrudRepository` contract makes no guarantee about result order. With Map-backed storage, iteration order further depends on the Map type and how the adapter stores data. `HashMap` and `ConcurrentHashMap` do not promise business ordering; even if one run produces a seemingly stable order, do not rely on it.

If the list is small and the application only needs sorting for display purposes, you can copy to a `List` and sort in the service:

```java
public List<Product> findAllSortedByName() {
    List<Product> products = new ArrayList<>();
    repository.findAll().forEach(products::add);

    products.sort(
            Comparator.comparing(
                    Product::getName,
                    Comparator.nullsLast(String.CASE_INSENSITIVE_ORDER)
            ).thenComparing(Product::getId)
    );

    return products;
}
```

The comparator sorts names case-insensitively, places `null` names last, and uses the ID as a tie-breaker so the result is deterministic when two products share the same name. Choose a tie-breaker suited to your application's data and display rules.

Sorting in the service requires loading all results into memory. For large datasets, prefer sorting or paging capabilities supported by the adapter/query API, if available, to avoid reading the entire dataset on every request. Do not claim results are sorted unless the code explicitly applies an ordering criterion.

## 7. Sorting, Pagination, and API Contracts

A list API should explicitly define its default order. For instance, a product list might sort by name ascending, then by ID to break ties. If callers are allowed to choose sort criteria, the service must restrict allowed properties and validate ascending/descending direction before applying them.

When a repository only exposes `CrudRepository`, there are no pagination methods in the basic CRUD contract. You can copy results into a list and slice pages for small sets, though this still loads all data. If the adapter or an extended repository provides sorting/paging, use the adapter's proper API and verify its limitations. Do not assume all KeyValue adapters support identical capabilities or have the same performance.

Example slicing a page after already having a sorted list:

```java
public List<Product> page(List<Product> sorted, int page, int size) {
    if (page < 0 || size <= 0) {
        throw new IllegalArgumentException("Invalid page/size");
    }

    long startLong = (long) page * size;
    if (startLong >= sorted.size()) {
        return List.of();
    }

    int start = (int) startLong;
    int end = Math.min(start + size, sorted.size());
    return sorted.subList(start, end);
}
```

This is in-memory pagination over an already loaded list, suitable for small datasets or learning examples. It does not replace store-level pagination when data grows large.

## 8. Common Mistakes

**Calling `Optional.get()` without checking.** When the ID does not exist, `get()` throws `NoSuchElementException`. Use `orElse`, `orElseGet`, `orElseThrow`, or check `isPresent()` as needed.

**Throwing an error on an empty list.** A list query with no matches should normally return an empty collection. Only treat it as an error when business logic requires at least one element.

**Assuming `findAllById` preserves input order.** The contract does not guarantee ordering and may omit missing IDs. If input order matters, reconstruct the result from the original ID list.

**Relying on Map iteration order.** Map iteration order is not a repository sorting contract. Apply a `Comparator` or a sort API supported by the adapter.

**Using Optional for multi-result queries.** `Optional` expresses at most one result. If multiple entities can match, use `Iterable` or a collection.

**Assuming `deleteById` reports whether anything was deleted.** The method returns `void`; if you need to distinguish whether the entity existed, the service must determine that via separate logic and account for concurrent modifications.

**Loading all data to paginate at large scale.** Converting `findAll()` to a `List` and slicing pages consumes memory proportional to the entire dataset. Choose an adapter with suitable querying/pagination as scale grows.

## 9. Checklist for Handling Repository Results

Before finalizing a service or API, check:

1. Can the method return one entity or multiple entities?
2. If using `Optional`, is missing data handled with `orElseThrow` or an appropriate empty outcome?
3. If an entity must exist for an update, does the service raise a clear business error?
4. For list queries, is an empty collection handled as a valid result?
5. For `findAllById`, does the code handle missing IDs and unguaranteed ordering?
6. For `findAll`, does the code apply explicit sorting when the interface requires a stable order?
7. If pagination is needed, does the adapter support querying/pagination suited to the data scale?
8. For delete operations, does the business contract clearly specify how non-existent IDs are handled?

When return types and ordering guarantees are clearly understood, the repository becomes a predictable data boundary. The service can decide when a missing entity is an error, when an empty list is normal, and when sorting must be applied so results satisfy business requirements.
