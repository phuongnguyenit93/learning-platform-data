# CrudRepository and ListCrudRepository

`CrudRepository<T, ID>` provides the contract for common data operations: creating or saving changes, finding by identifier, checking existence, counting, and deleting. `ListCrudRepository<T, ID>` extends that contract so certain methods return `List` instead of `Iterable`.

This difference makes caller code more convenient, but it does not change the nature of the data store. Choosing `ListCrudRepository` does not automatically make queries ordered, enable pagination, or turn multi-element operations into a single batch statement.

This lesson belongs to the **Repository Interfaces** chapter of the **SPRING_DATA_COMMONS** module. We explore how to read both interfaces, choose the right contract, and properly use the results of CRUD methods.

## 1. Relationship Between the Three Interfaces

`Repository<T, ID>` is the root marker interface and declares no CRUD methods. `CrudRepository` adds data operations. `ListCrudRepository` extends them and narrows the return type of three methods.

```mermaid
flowchart TD
    A["Repository<T, ID>: marker"]
    B["CrudRepository<T, ID>: CRUD contract"]
    C["ListCrudRepository<T, ID>: three collection results return List"]

    A --> B
    B --> C
```

In these declarations:

- `T` is the managed domain object type.
- `ID` is the identifier type of that object.
- For save methods, `S extends T` preserves the input object's type information in the return type.

`ListCrudRepository` has been available since Spring Data Commons 3.0. Examples use the contract of this API line and above; projects need a compatible Spring Data release train containing that interface.

Commons defines the contract. To execute CRUD, a storage module such as Spring Data JPA or Spring Data MongoDB and proper configuration are still required.

## 2. Methods of CrudRepository

The contract can be read by group:

| Group | Representative signature | Meaning |
| --- | --- | --- |
| Save one object | `<S extends T> S save(S entity)` | Saves the object and returns the post-save result |
| Save multiple objects | `<S extends T> Iterable<S> saveAll(Iterable<S> entities)` | Saves the input objects |
| Read by ID | `Optional<T> findById(ID id)` | Finds an object by identifier |
| Check existence | `boolean existsById(ID id)` | Checks whether a matching object exists |
| Read all | `Iterable<T> findAll()` | Reads objects within the repository's scope |
| Read by multiple IDs | `Iterable<T> findAllById(Iterable<ID> ids)` | Reads objects matching the requested identifiers |
| Count | `long count()` | Counts objects within the execution scope |
| Delete by ID | `void deleteById(ID id)` | Deletes the object matching the identifier |
| Delete one object | `void delete(T entity)` | Deletes the given object |
| Delete by multiple IDs | `void deleteAllById(Iterable<? extends ID> ids)` | Deletes by a collection of identifiers |
| Delete multiple objects | `void deleteAll(Iterable<? extends T> entities)` | Deletes the given objects |
| Delete all | `void deleteAll()` | Deletes all objects within the repository's operation scope |

This is a shared contract, not a specification of SQL statement counts, flush timing, or driver API details.

Parameters required by the contract to be non-null must be supplied validly. For instance, do not use `findById(null)` to represent "no object selected"; handle that case in the caller.

For multi-element inputs, do not pass a collection containing null elements and expect the repository to silently skip them.

## 3. What Exactly Does ListCrudRepository Change?

The condensed form of the interface is:

```java
import java.util.List;

import org.springframework.data.repository.CrudRepository;

public interface ListCrudRepository<T, ID>
        extends CrudRepository<T, ID> {

    @Override
    <S extends T> List<S> saveAll(Iterable<S> entities);

    @Override
    List<T> findAll();

    @Override
    List<T> findAllById(Iterable<ID> ids);
}
```

This illustrates the contract, not an interface you need to create yourself in a project. When using it, import `org.springframework.data.repository.ListCrudRepository`.

Only the three methods above change their return type:

| Method | CrudRepository | ListCrudRepository |
| --- | --- | --- |
| `saveAll(...)` | `Iterable<S>` | `List<S>` |
| `findAll()` | `Iterable<T>` | `List<T>` |
| `findAllById(...)` | `Iterable<T>` | `List<T>` |

Methods such as `save`, `findById`, `count`, and `deleteById` are inherited without this return-type change.

Inputs to `saveAll` and `findAllById` remain `Iterable`. You do not need to convert every input into a `List` just because you chose `ListCrudRepository`.

Java permits covariant return-type narrowing when overriding. Because `List<T>` is also an `Iterable<T>`, the new contract remains compatible with the iteration capability provided by the parent contract.

## 4. Domain Model and Repositories Used in Examples

The illustrations use Spring Data JPA with Jakarta Persistence mapping. Minimal entity example:

```java
package example.crud.domain;

import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue
    private Long id;

    private String name;

    protected Product() {
    }

    public Product(String name) {
        rename(name);
    }

    public void rename(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException(
                "Product name must not be blank"
            );
        }

        this.name = name.trim();
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
```

Two repositories for comparison:

```java
package example.crud.data;

import example.crud.domain.Product;

import org.springframework.data.repository.CrudRepository;

public interface ProductCrudRepository
        extends CrudRepository<Product, Long> {
}
```

```java
package example.crud.data;

import example.crud.domain.Product;

import org.springframework.data.repository.ListCrudRepository;

public interface ProductListRepository
        extends ListCrudRepository<Product, Long> {
}
```

An application usually only needs to pick one suitable contract for the same need. There is no need to create both repositories just to call CRUD methods.

To execute the examples, the application needs JPA mapping, connectivity, and repository registration mechanisms. The entity annotations above are choices for the JPA environment, not a universal Commons requirement for every kind of data store.

The call snippets that follow sit inside methods of a component provided with the corresponding repository.

## 5. Reading Data: Iterable and List Differ in the Caller's Contract

### 5.1. With CrudRepository, Rely on the Guarantees of Iterable

```java
Iterable<Product> products = productCrudRepository.findAll();

for (Product product : products) {
    System.out.println(product.getName());
}
```

`Iterable` allows iteration. It does not provide `get(index)`, `size()`, or `stream()` in its own interface.

You should not cast the result to `List` just because a current implementation happens to return a list. If the caller needs a list, convert it explicitly:

```java
import java.util.ArrayList;
import java.util.List;

List<Product> result = new ArrayList<>();

productCrudRepository.findAll().forEach(result::add);
```

Conversion incurs allocation cost and does not introduce any data limit.

### 5.2. With ListCrudRepository, List Is Part of the Contract

```java
import java.util.List;

List<Product> products = productListRepository.findAll();

int numberOfProducts = products.size();

if (!products.isEmpty()) {
    Product first = products.get(0);
    System.out.println(first.getName());
}
```

`List` makes working with results more convenient, but distinguish carefully:

- Having an element at index 0 does not mean it is the newest product.
- Having `size()` does not mean fetching all data is cheap.
- A `List` return type does not guarantee it is an `ArrayList`, a mutable list, or a thread-safe list.

If you need to mutate the list structure on the application side, create an appropriate copy rather than assuming the implementation supports adding/removing elements.

### 5.3. The Variable Type Determines What the Compiler Sees

```java
import org.springframework.data.repository.CrudRepository;

CrudRepository<Product, Long> repository = productListRepository;

Iterable<Product> products = repository.findAll();
```

The repository object supports the `ListCrudRepository` contract, yet the variable is declared as `CrudRepository`. Callers receive the return type per the signature of the contract they are using.

This is useful when a component only needs the general abstraction. If you need a guaranteed `List` result, expose the right contract instead of relying on casting.

## 6. save: Using the Result and Understanding What "Save" Means

Example creating a product:

```java
Product saved = productListRepository.save(
    new Product("Mechanical keyboard")
);

Long productId = saved.getId();
```

The caller uses the returned object to obtain the post-save identifier. You should not assume every module always mutates the passed-in object in the exact same way.

In JPA, saving may involve `persist` or `merge`, depending on how the entity's new state is detected. The result of `merge` may be a different instance from the object passed in.

### 6.1. Do Not Infer Insert or Update Solely from the Name save

`save` is a persistence contract, not a SQL command with fixed semantics across every data store.

Detecting whether an object is new may involve the ID, a version property, or another module-specific detection strategy. "Non-null ID definitely means update" is not a universal rule.

Nor should you assign an arbitrary ID to an object and expect every module to perform the same kind of upsert.

### 6.2. Example Modifying Read Data

```java
Product product = productListRepository.findById(productId)
    .orElseThrow(() ->
        new IllegalArgumentException("Product not found")
    );

product.rename("New mechanical keyboard");

Product saved = productListRepository.save(product);
```

The `rename` behavior preserves the non-blank name rule. The repository handles persistence.

In JPA, modifying a managed entity within a transaction can be detected via dirty checking without calling `save` to trigger each change. The example still calls `save` to demonstrate the repository contract; do not infer that every data store has JPA-like entity tracking.

When business logic needs read-check-write within one transaction, place an appropriate transaction boundary. Two separate repository calls do not by themselves make the entire use case atomic.

## 7. saveAll: Multiple Inputs, Not a Batch Guarantee

With `ListCrudRepository`:

```java
import java.util.List;

List<Product> savedProducts = productListRepository.saveAll(
    List.of(
        new Product("Wireless mouse"),
        new Product("Laptop stand")
    )
);

for (Product saved : savedProducts) {
    System.out.println(saved.getId());
}
```

The return type is `List<Product>`, so the caller does not need to convert from `Iterable`.

The contract of `saveAll` requires the result to have the same number of elements as the input. However, do not rely on positions to attach extra execution assumptions that the contract does not promise.

Specifically:

- `saveAll` does not equate to a single SQL statement.
- `ListCrudRepository` does not automatically enable JDBC batching.
- The number of round-trips to the data store still depends on the module, ID strategy, and configuration.
- The returned result should be used when post-save IDs or state are needed.
- Whether the whole group rolls back together depends on transaction boundaries and the storage technology's capabilities.

The name "save all" describes the set of inputs the operation processes. It does not itself define a batching mechanism or transactional guarantee across all kinds of data stores.

## 8. findAllById: Missing IDs and Result Ordering

Suppose `firstId` and `secondId` are two IDs obtained from actual save results:

```java
List<Product> found = productListRepository.findAllById(
    List.of(secondId, firstId)
);
```

Do not assume:

```text
found.get(0) always has ID equal to secondId
```

The contract does not guarantee results are returned in the exact order of the input IDs.

If an ID does not exist, the method does not insert a null element or an `Optional.empty()` placeholder for that ID. The result contains only the found objects; the element count can be smaller than the number of requested IDs.

If results are needed in the requested order, the application must perform an explicit reordering step. Example:

```java
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.function.Function;
import java.util.stream.Collectors;

List<Long> requestedIds = List.of(secondId, firstId);

Map<Long, Product> byId = productListRepository
    .findAllById(requestedIds)
    .stream()
    .collect(Collectors.toMap(
        Product::getId,
        Function.identity(),
        (left, right) -> left
    ));

List<Product> ordered = requestedIds.stream()
    .map(byId::get)
    .filter(Objects::nonNull)
    .toList();
```

The snippet uses `Stream.toList()`, available on Java 16 and higher. It intentionally preserves ID order and omits unfound IDs.

If business rules require throwing an error when any ID is missing, check and report the error instead of adopting the example's skip policy. If the input contains duplicate IDs, also decide whether the application wants to keep or deduplicate them; do not infer that policy solely from the `List` type.

## 9. findById, existsById, and count

### 9.1. Optional Expresses the Possibility of No Result

```java
import java.util.Optional;

Optional<Product> product = productListRepository.findById(
    productId
);
```

Absence of a matching product is represented by `Optional.empty()`. The caller must decide how to handle it:

- Return a not-found result for a read use case.
- Convert into an appropriate exception.
- Take an alternate branch if business rules allow.

Do not call `get()` blindly just because you just ran a query. The `Optional` type already signals the possibility of missing data.

The base `findById` method looks up by the object's mapped identifier, rather than assuming there must be a Java field literally named `id`.

### 9.2. Existence Checks Do Not Lock Future State

```java
boolean exists = productListRepository.existsById(productId);
```

A true result at the time of observation does not guarantee the object still exists when the next operation runs. Another process may delete or update the data in between.

Therefore, the pattern "`existsById` returns true then perform an arbitrary action" does not replace conflict handling or transaction design.

### 9.3. count Is Not a Count for Every Business Condition

`count()` is a base method that takes no filter criteria. If you need the count of active products in a category, use an appropriate count query, such as a module-supported derived query.

The cost of counting depends on the implementation and data store. Do not assume it is merely reading an in-memory counter variable.

## 10. Reading Delete Methods Correctly

### 10.1. Delete by ID and Delete by Entity Are Two Input Contracts

```java
productListRepository.deleteById(productId);
```

or:

```java
Product product = productListRepository.findById(productId)
    .orElseThrow(() ->
        new IllegalArgumentException("Product not found")
    );

productListRepository.delete(product);
```

In modern API contracts, `deleteById` specifies that when an object is not found, it is ignored. That does not mean all delete errors are ignored: data constraints, version conflicts, or connection errors can still cause the operation to fail.

Do not turn a "not found" outcome into a guarantee that "the user is authorized to delete." Permission checks and business rules are separate responsibilities.

### 10.2. Multi-Element Delete Methods Must Be Distinguished

| Call | Scope of objects requested for deletion |
| --- | --- |
| `deleteAllById(ids)` | Objects matching the supplied IDs |
| `deleteAll(entities)` | The supplied objects |
| `deleteAll()` | All objects within the repository's operation scope |

`deleteAll()` does not mean "drop or wipe every table in the database." However, relationship mappings, cascades, and constraints can affect actual behavior when deleting managed objects.

These method names also do not guarantee a single bulk query. Module-specific methods, such as a JPA batch API, must be read according to their own contracts; they do not appear merely by choosing `ListCrudRepository`.

### 10.3. Lifecycle and Optimistic Locking Can Still Participate

Modules may need to read data or process lifecycle events during updates/deletes. An operation can fail due to version checks if the technology and mapping support optimistic locking.

Do not infer "having the ID means delete takes one command and ignores versions." Verify this detail for the module in use.

## 11. List Does Not Mean Sorting or Paging

Neither `CrudRepository` nor `ListCrudRepository` provides the sorting/paging API merely from their CRUD names.

If you want both `List`-typed CRUD results and sorting/paging contracts, you can combine them:

```java
package example.crud.data;

import example.crud.domain.Product;

import org.springframework.data.repository.ListCrudRepository;
import org.springframework.data.repository.ListPagingAndSortingRepository;

public interface ProductRepository
        extends ListCrudRepository<Product, Long>,
                ListPagingAndSortingRepository<Product, Long> {
}
```

In a supporting module:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

List<Product> ordered = productRepository.findAll(
    Sort.by("name").ascending()
        .and(Sort.by("id").ascending())
);

Page<Product> page = productRepository.findAll(
    PageRequest.of(
        0,
        20,
        Sort.by("id").ascending()
    )
);
```

The call snippet assumes `java.util.List` and `Product` are imported.

Distinguish the three results:

| Call | Result type | What is expressed |
| --- | --- | --- |
| `findAll()` | `List<Product>` | List with no sort or page request parameter |
| `findAll(Sort)` | `List<Product>` | List following the sort request |
| `findAll(Pageable)` | `Page<Product>` | Result carrying the pagination contract |

`ListPagingAndSortingRepository` is not an automatic parent interface of `ListCrudRepository`; they are intentionally combined in the example.

An overly large list can still consume substantial memory. Changing the type from `Iterable` to `List` does not solve the problem of bounding result sets.

Conversely, `Iterable` also does not guarantee data is lazily loaded, streamed from the database, or kept out of memory.

## 12. Transactions and Mutating Returned Lists

### 12.1. Transactions Belong to Configuration and Implementation

Implementations such as JPA repositories may provide transaction configuration for base operations. However, Commons does not define a single shared transaction manager for all data stores.

If a use case needs to load a product, check conditions, rename it, and save the result within one transaction boundary, establish that boundary on the appropriate orchestrating component.

`@Transactional` belongs to Spring's transaction infrastructure. It requires corresponding configuration and application mechanisms; the presence of a CRUD interface does not guarantee all business steps already run inside a single transaction.

### 12.2. Modifying a List's Structure Is Not Calling the Repository

Suppose a mutable copy of the list was created:

```java
import java.util.ArrayList;

List<Product> local = new ArrayList<>(
    productListRepository.findAll()
);

if (!local.isEmpty()) {
    local.remove(0);
}
```

`remove(0)` here removes an element from the `local` list. It is not equivalent to calling `delete` or `deleteById` on the repository.

Also distinguish mutating a list from mutating an object inside the list. In JPA, changing fields of a managed entity can be tracked by dirty checking inside a transaction; that is a persistence context mechanism, not "the List auto-saving itself."

Understanding this difference helps prevent false inferences from collection APIs to data-store operations.

## 13. Choosing an Interface Based on Actual Needs

| Need | Potentially suitable choice |
| --- | --- |
| Need CRUD operations and only need to iterate results | `CrudRepository` |
| Need CRUD and want the three collection methods guaranteed to return `List` | `ListCrudRepository` |
| Want to expose only a few read or write operations | Selective interface extending `Repository` |
| Need CRUD along with paging/sorting | Combine the corresponding contracts or use a suitable module-specific interface |
| Need a feature specific to JPA or another store | Interface or extension mechanism of that module |

There is no need to move up to a module-specific interface just to get `List` if `ListCrudRepository` already meets the need.

Nor is there a need to expose every CRUD method if business rules do not permit them. For example, an order history viewer may only need reads, even if the storage technology can delete.

Other abstractions such as projections, QBE, or auditing are not automatically enabled simply by switching from `CrudRepository` to `ListCrudRepository`. They have their own contracts and integration requirements.

## 14. Self-Check Scenarios

### Scenario A: Wanting to Call size on the Result

A service has a variable of type `CrudRepository<Product, Long>` and calls `findAll().size()`.

**Observation:** the exposed return type is `Iterable`, so `size()` does not exist in that contract. The service must convert intentionally or be provided a contract returning `List` if that is the chosen need.

### Scenario B: Wanting to Preserve Input ID Order

A client requests three IDs in a specific order. The developer switches the repository to `ListCrudRepository` and relies on positional order from `findAllById`.

**Observation:** `List` has element ordering, but the query contract does not guarantee it matches the order of the input ID list. Reorder explicitly and decide how to handle missing/duplicate IDs.

### Scenario C: Wanting Faster Saves

A team expects `ListCrudRepository.saveAll` to use a single SQL statement because it accepts multiple elements.

**Observation:** changing the return type does not introduce batching guarantees. Check the module, configuration, ID strategy, and actual execution.

### Scenario D: Wanting the First Page of 20 Products

A team chooses `ListCrudRepository`, calls `findAll()`, and takes the first 20 elements in memory.

**Observation:** that approach may load the entire result set before slicing the list. When pagination at the data source is needed, use pagination contracts and queries supported by the module, along with an explicit sort order.

## 15. Key Takeaways

`CrudRepository` provides the shared CRUD contract. `ListCrudRepository` extends that contract and types the three collection results of `saveAll`, `findAll`, and `findAllById` as `List`.

Choose an interface based on the capabilities callers genuinely need. Always separate **return data types** from **query ordering, batching, transactions, and persistence semantics**; the latter must be evaluated per concrete contract, execution module, and business requirements.
