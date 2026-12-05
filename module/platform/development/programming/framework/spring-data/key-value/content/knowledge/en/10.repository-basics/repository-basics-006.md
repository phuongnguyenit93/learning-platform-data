# Checking Existence with existsById and Counting with count

When working with repositories in Spring Data KeyValue, two commonly used operations for inspecting data state are `existsById(id)` and `count()`. `existsById` answers whether an entity exists for a given ID within the repository's scope; `count` returns the number of entities managed by the repository. Both are methods inherited from `CrudRepository`, so you can use them without redeclaring them in your repository interface.

These two methods provide summary information about the data. They do not replace reading the entity, do not enforce uniqueness constraints on their own, and do not guarantee that a result remains valid after concurrent write operations. This lesson explains how to use them, their scope by entity/keyspace, how to test them, and the limitations to consider when using the Map adapter or other backends.

## 1. Where Does the Repository Inherit existsById and count From?

A basic repository can be declared as follows:

```java
import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, String> {
}
```

`CrudRepository` provides common CRUD operations, including:

```java
boolean existsById(String id);
long count();
```

The ID type in `CrudRepository<Product, String>` must match the type of the property annotated with `@Id` in `Product`. If the entity uses `UUID` as its ID, the repository must declare `CrudRepository<Product, UUID>`.

Example entity:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private int quantity;

    // Constructors, getters, and setters omitted.
}
```

`@KeySpace("products")` specifies the entity's namespace; `@Id` specifies each entry's ID. The repository is bound to `Product`, so ID-based checks and counts are performed within the data scope managed by this repository.

## 2. Checking Existence with existsById

`existsById(id)` returns `true` if the repository finds an entity with the given ID, and `false` otherwise.

```java
boolean exists = productRepository.existsById("p-42");

if (exists) {
    System.out.println("Product already exists");
} else {
    System.out.println("Product does not exist yet");
}
```

The result is a boolean value, not the entity. This is the right choice when the application only needs to know whether an ID is present and does not need the object's contents.

### 2.1. How Does existsById Differ from findById?

| Method | Result | Use When |
|---|---|---|
| `existsById(id)` | `boolean` | You only need to know whether the entity exists. |
| `findById(id)` | `Optional<Entity>` | You need the entity to read its properties or apply business logic. |

Example:

```java
if (productRepository.existsById("p-42")) {
    // Only need to check existence status.
}

Product product = productRepository.findById("p-42")
        .orElseThrow(() -> new IllegalArgumentException("Product not found"));
```

If you need the entity's data, calling `findById` directly is usually better than calling `existsById` followed by `findById`, because the second approach can incur two lookups and the state might change between the two calls.

### 2.2. Checking Existence Within Repository and Keyspace Scope

IDs are not necessarily unique across the entire application. Suppose there are two entities:

```java
@KeySpace("products")
class Product {
    @Id
    private String id;
}

@KeySpace("customers")
class Customer {
    @Id
    private String id;
}
```

If both `Product` and `Customer` have ID `42`, they belong to two different logical addresses:

```text
(products, 42)
(customers, 42)
```

`productRepository.existsById("42")` checks within the `Product` repository scope; `customerRepository.existsById("42")` checks within the `Customer` repository scope. The result from one repository does not represent every keyspace in the application.

This also means the same ID value can return `true` across multiple different repositories. Be clear about the entity type and keyspace when interpreting results.

### 2.3. Null ID Handling

The passed ID must be valid and non-`null`. Spring Data's repository contract requires that IDs not be null; passing a `null` ID can result in an `IllegalArgumentException`. Validate input at the service or controller boundary to return an error appropriate for your application's API.

Do not convert a `null` ID into the string `"null"` to bypass validation. That value is a distinct ID and could accidentally point to an entry that actually exists.

## 3. Counting Data with count

`count()` returns the total number of entities within the repository's scope:

```java
long totalProducts = productRepository.count();
System.out.println("Product count: " + totalProducts);
```

The return type is `long`, not `int`. Keep `long` to conform to the API contract and avoid unnecessary limits when record counts are large.

With a Map adapter and a dedicated keyspace for `Product`, you can think of `count()` as the number of entries in the `Product` data region managed by the repository. If the application has multiple keyspaces, `productRepository.count()` does not count all entries across every entity type in the entire application.

Example:

```java
productRepository.save(new Product("p-1", "Coffee", 10));
productRepository.save(new Product("p-2", "Tea", 20));

long total = productRepository.count();
// total is 2 in this example's Product store.
```

If you also save a `Customer` in the `customers` keyspace, `productRepository`'s count will not increase because of it.

### 3.1. Counting All vs. Conditional Counting

`count()` takes no filtering criteria. If you need to count products by status or category, consider a query method such as:

```java
long countByStatus(ProductStatus status);
```

This is a query method that must be supported by the query engine and adapter. The ability to parse and execute conditions depends on the active backend's query infrastructure; do not assume every adapter supports all derived query forms equally.

If you need conditional counts with complex criteria, verify the adapter's query capabilities or implement a query tailored to the backend. Avoid loading all entities into the application just to count them if the backend can count more efficiently.

## 4. Combining existsById and count in a Service

A service can use `existsById` to check before performing an action:

```java
import org.springframework.stereotype.Service;

@Service
class ProductQueryService {

    private final ProductRepository products;

    ProductQueryService(ProductRepository products) {
        this.products = products;
    }

    boolean productExists(String id) {
        return products.existsById(id);
    }

    long totalProducts() {
        return products.count();
    }
}
```

The service keeps application rules in one place and does not need to scan the Map itself. The repository determines how to execute the operation via the configured adapter.

### 4.1. When Only an Existence Check Is Needed

For example, an API that only returns a present/absent status for an ID. `existsById` expresses the exact intent and avoids returning the entire entity when the client does not need its contents.

### 4.2. When You Need to Read the Entity After Checking

If the ultimate goal is to use the product's name or quantity, calling `findById` once is generally better:

```java
Product product = products.findById(id)
        .orElseThrow(() -> new ProductNotFoundException(id));
```

Do not write `if (existsById(id)) { findById(id) ... }` as a mandatory pattern. Beyond the extra lookup cost, the entity could be deleted or modified between the two operations.

## 5. existsById Does Not Replace a Uniqueness Constraint

A common mistake is using an existence check to guarantee that two requests do not create the same ID concurrently:

```java
if (!productRepository.existsById(id)) {
    productRepository.save(product);
}
```

There is a time gap between the check and the write. Two requests can both observe `false`, and then both execute `save`. This is a *check-then-act* race condition.

`existsById` only reports the state at the moment of the check operation. It does not lock the ID, hold a reservation, or make the subsequent write atomic.

If uniqueness must be guaranteed, use a backend mechanism such as a unique constraint, atomic put-if-absent, compare-and-set, or an appropriate transaction if supported by the backend. With the Map adapter used for learning, recognize this limitation and do not treat `if (!existsById) save` as a production concurrency guarantee.

## 6. count Is Not a Safe Mechanism for Enforcing Concurrent Quotas

Similarly, do not rely on `count()` alone to enforce a hard limit when multiple requests can write simultaneously:

```java
if (productRepository.count() < 100) {
    productRepository.save(product);
}
```

Two requests can both read `count() == 99` and both add a product, pushing the total past 100. `count()` is an observation of quantity, not an atomic slot-allocation operation.

If the limit is a strict rule, you need write coordination suited to the backend: transactions/locking, an atomic counter, constraints, or a coordinator service. The choice depends on the actual capabilities of the adapter and storage system.

## 7. Cost and Performance Depend on the Adapter

The method names `existsById` and `count` describe the desired outcome, not a guarantee of identical algorithmic complexity across every backend.

- A Map adapter may check a key directly in the Map structure, though details depend on the implementation and keyspace.
- A backend indexed by ID can check existence efficiently.
- Another adapter may need to query or scan data to compute the count.
- `count()` on a large dataset can incur substantial cost if the backend does not maintain a precomputed count.

Therefore, do not assume `existsById` is always O(1) or that `count()` is always free. Measure on the actual backend, with data sizes and load close to your deployment environment. If counts must be displayed frequently, consider caching or a controlled counter; at the same time, define how to synchronize and recover when errors occur.

## 8. Testing existsById and count

With a repository configured using the Map adapter, you can test basic scenarios:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class ProductRepositoryTest {

    private ProductRepository products;

    @Test
    void checksExistenceAndCountsEntries() {
        assertFalse(products.existsById("p-42"));
        assertEquals(0L, products.count());

        products.save(new Product("p-42", "Coffee", 5));

        assertTrue(products.existsById("p-42"));
        assertEquals(1L, products.count());

        products.deleteById("p-42");

        assertFalse(products.existsById("p-42"));
        assertEquals(0L, products.count());
    }
}
```

This is a test skeleton: `ProductRepository` must be initialized or injected from an application context configured with the Map adapter. Each test should have an isolated store or clean up data so results do not depend on prior runs.

The following cases should also be added:

1. Existing and non-existing IDs.
2. Null ID to verify input contract behavior.
3. Two entities in different keyspaces sharing the same ID.
4. Counting when the repository is empty, has one entry, and has multiple entries.
5. Deleting an entry and verifying both `existsById` and `count` update properly.
6. Saving again with the same ID and verifying the count per adapter semantics.
7. Running two concurrent creation operations to examine the limits of check-then-act.

## 9. Common Misconceptions

| Misconception | Reality | How to Handle |
|---|---|---|
| `existsById` returns the entity | The method returns a boolean | Use `findById` when you need the contents. |
| IDs are globally unique across the application | Check scope is bound to the repository/entity/keyspace | Use the right repository when checking. |
| `count()` counts all keyspaces | The repository counts within the data scope it manages | Use the respective repository or a separate query if system-wide totals are needed. |
| `existsById` guarantees duplicates cannot be created | Check and write are two operations that can interleave | Use backend constraints or atomic operations. |
| `count()` enforces quotas | Multiple requests can observe the same count simultaneously | Use a slot-reservation mechanism or atomic counter. |
| `count()` is always very fast | Cost depends on the adapter and backend | Measure performance with realistic data. |
| `existsById` then `findById` is always better | Can cause two lookups and a race condition | Call `findById` directly if you need the entity. |

## 10. Exercises and Checklist

**Exercise 1 — Checking existence:** create `ProductRepository`, save a product, and check `existsById` before and after saving.

**Exercise 2 — Counting data:** save three products, check `count()`, delete one product, and check the remaining count.

**Exercise 3 — Two keyspaces:** create a `Product` and a `Customer` with the same ID `42`; check existence through each repository and explain why results are scoped by entity/keyspace.

**Exercise 4 — Race condition:** simulate two requests simultaneously checking `existsById` before saving. Explain why pre-checking does not replace a unique constraint or atomic write operation.

**Exercise 5 — Quota:** simulate two requests simultaneously reading `count()` when the count is near the limit. Propose a backend-appropriate way to enforce the quota.

- [ ] I know `existsById` returns `boolean` and `count` returns `long`.
- [ ] I declare repositories with an ID type matching the `@Id` property.
- [ ] I understand that existence checks and counts are scoped to the entity/repository/keyspace.
- [ ] I can distinguish `existsById` from `findById`.
- [ ] I do not use check-then-act as an atomic uniqueness guarantee.
- [ ] I do not use `count()` alone to enforce concurrent quotas.
- [ ] I understand the cost of both methods depends on the adapter/backend.
- [ ] I have tested empty, existing, deleted, and cross-keyspace duplicate-ID cases.

When using `existsById` and `count`, treat them as two observations of repository state at the time of invocation. `existsById` fits when you only need to know whether an ID exists; `count` fits when you need the total number of entities within repository scope. Uniqueness rules, quantity limits, and correctness under concurrent load still need to be protected by write mechanisms appropriate for the backend.
