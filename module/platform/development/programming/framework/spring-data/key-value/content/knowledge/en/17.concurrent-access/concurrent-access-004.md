# Race Conditions When Checking Existence Before Inserting Data

In `SPRING_DATA_KEY_VALUE`, we work with entities, keyspaces, `KeyValueTemplate`, and repositories; while also practicing in-memory Map storage, querying, adapter extensions, and managing in-memory data lifecycle with durability limitations. A common concurrency bug is checking that an ID does not exist yet before saving an entity. Two requests can both check the same ID before either writes the data. Both see "does not exist", and then both execute `save`. This is a **check-then-act** race condition.

With `SPRING_DATA_KEY_VALUE`, an entity is identified within a keyspace by its ID and manipulated through a repository or `KeyValueTemplate`. Calling `existsById` before `save` does not automatically create an atomic operation. To ensure an ID is created only once, the application needs a conditional write mechanism at the store layer or an appropriately scoped synchronization mechanism.

## 1. The Check-Then-Act Pattern with a Race Condition

A service is often written as follows:

```java
@Service
public class ProductService {

    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    public Product create(Product product) {
        if (repository.existsById(product.getId())) {
            throw new DuplicateProductIdException(product.getId());
        }

        return repository.save(product);
    }
}
```

The code is readable, but the two calls `existsById` and `save` are two separate operations. There is no guarantee that the store state remains unchanged between the time of checking and the time of writing.

Suppose two requests A and B simultaneously create a product with ID `p-100`:

| Time | Request A | Request B |
|---|---|---|
| T1 | `existsById("p-100")` → `false` | |
| T2 | | `existsById("p-100")` → `false` |
| T3 | `save(productA)` | |
| T4 | | `save(productB)` |
| T5 | Both passed the check | Both passed the check |

The outcome depends on the adapter's semantics. With a key-based store that overwrites, the later write may replace the earlier write's value. With an adapter that performs conflict checks, one operation may fail. Crucially, the code does not guarantee that only one request succeeds in creating the record.

## 2. Why Is existsById Followed by save Not Atomic?

An atomic operation is an operation executed by the store as a single unit without another request interleaving between its relevant steps. In the example above:

1. `existsById` reads the current state of the keyspace.
2. The service receives a boolean result.
3. Another request may modify the keyspace.
4. `save` is called based on the result read earlier.

Returning `false` only indicates the ID did not exist at the moment of checking. It does not reserve the ID and does not lock that key. Another request can insert the same ID right after the check.

`findById` followed by `save` has the same problem. Changing the read API does not turn a read-and-write sequence into an atomic operation.

Furthermore, `CrudRepository.save(entity)` is used for both new and existing entities according to Spring Data's state-detection mechanism. Therefore, `save` is not a create-only contract and should not be relied upon as a guarantee that duplicate IDs will always be rejected.

## 3. Preferred Approach: Conditional Write at the Store Layer

If the business requirement is "create only when the ID does not yet exist", the most robust solution is to use an atomic operation provided by the store, for example:

- An insert with a unique constraint on the ID.
- Conditional put / insert-if-absent.
- Compare-and-set or an equivalent storage-system primitive.
- A dedicated adapter operation performing check and write within the same synchronization region.

When two requests attempt to create the same ID concurrently, the store allows only one operation to succeed. The other request receives a conflict result, and the service can translate it into `409 Conflict` or a corresponding business error.

Spring Data KeyValue provides a common abstraction for repositories and `KeyValueTemplate`, but you should not assume every `KeyValueAdapter` has the same insert-if-absent API or the same duplicate-key semantics. Check the contract of the specific adapter. If the abstraction in use does not expose a conditional operation, it may be necessary to extend the adapter or call a store-specific API.

### Example ConcurrentMap Atomic Primitive

For a keyspace directly managed by the application using a `ConcurrentMap`, Java provides `putIfAbsent`:

```java
ConcurrentMap<String, Product> products = new ConcurrentHashMap<>();

public Product createIfAbsent(Product product) {
    Product existing = products.putIfAbsent(product.getId(), product);

    if (existing != null) {
        throw new DuplicateProductIdException(product.getId());
    }

    return product;
}
```

`putIfAbsent` performs check-and-insert by key as an atomic operation on `ConcurrentMap`. If the key already has a value, the method returns the existing value and does not replace it. The ID must be non-`null`, matching `ConcurrentHashMap`'s requirement.

This is an example at the Map-structure level for a single keyspace. If the application uses `MapKeyValueAdapter`, ensure this primitive operates on the exact underlying Map and keyspace used by the adapter. Writing to a separate `ConcurrentMap` while the repository uses a different Map does not protect the repository's data. Also do not assume `repository.save` automatically calls `putIfAbsent`.

## 4. In-Process Synchronization

If the adapter lacks a conditional write operation, you can protect the entire check-and-write section with the same lock within a single JVM:

```java
@Service
public class ProductService {

    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    public synchronized Product create(Product product) {
        if (repository.existsById(product.getId())) {
            throw new DuplicateProductIdException(product.getId());
        }

        return repository.save(product);
    }
}
```

With a singleton service in a single `ApplicationContext`, `synchronized` on an instance method makes `create` calls going through the same instance execute sequentially. The second request only checks after the first request finishes the write section.

This solution has limitations:

- Only synchronizes calls using the same service/lock object.
- Does not protect if another piece of code writes directly via the repository or template without using the lock.
- Does not coordinate across two JVMs, two pods, or two application instances.
- Locking the entire method forces creation of different IDs to wait on one another.
- If the application has multiple `ApplicationContext` instances, each context may have its own lock.

Thus, `synchronized` is suitable for single-process examples or small applications with a single controlled write point. It does not replace unique constraints or atomic store operations when a system has multiple writers.

If using per-ID locking to increase parallelism, all writers must still share the same locking rule and carefully manage lock lifecycles. An uncleaned lock map can grow memory proportionally to the number of IDs; local locks also do not solve writes from other instances.

## 5. Do Transactions Automatically Solve Race Conditions?

You cannot assume adding `@Transactional` makes `existsById` followed by `save` safe. The outcome depends on:

- Whether the adapter supports transactions.
- Which transaction manager is configured.
- The actual isolation level.
- Whether the store has unique constraints or conditional writes.
- How the adapter executes read and write operations.

Even when two statements run inside the same transaction, standard isolation levels can still allow two transactions to both read "does not exist" before both write. A unique constraint in the store or an atomic conditional operation remains an essential barrier to protect uniqueness.

An in-memory Map adapter should not be treated as a transactional database just because code is placed in a method annotated with `@Transactional`. Verify the specific adapter's transaction support before relying on rollback, isolation, or atomicity.

## 6. Which Contention Does @Version Solve?

`@Version` is commonly used for optimistic locking when multiple requests concurrently update an already-existing entity. For example, two requests read version `3`; request A updates successfully and the version increments to `4`; request B attempting to write with the old version can be rejected if the adapter supports version checks.

This helps detect lost updates when modifying an existing entity. However, `@Version` does not automatically guarantee that when two requests create the same new ID, only one succeeds. These are two different problems:

| Scenario | Mechanism to consider |
|---|---|
| Two requests creating the same ID | Unique constraint or atomic insert-if-absent |
| Two requests updating the same entity | Optimistic locking with `@Version` if adapter supports it, or lock/atomic update |
| Two requests incrementing a counter | Atomic increment/update in store or appropriate synchronization mechanism |

Do not add `@Version` and assume the check-then-insert race condition is solved. Check the adapter's versioning capabilities and use the right protection mechanism for creation operations.

## 7. Designing the Response When the ID Already Exists

When a conditional write operation detects that the ID already exists, the service needs to define its business contract:

- **Create-only:** reject duplicate creation and return a conflict error.
- **Idempotent create:** if the request repeats the same request key, return the previous creation result if the content is equivalent.
- **Upsert:** update if the ID exists, create if it does not; this behavior must be clearly documented and have appropriate atomic semantics under contention.

Do not mix these three behaviors inside a single `create` method. In particular, using `save` to perform an upsert may fit certain use cases, but does not satisfy create-only requirements without conflict checks in the store.

Example business exception:

```java
public class DuplicateProductIdException extends RuntimeException {

    public DuplicateProductIdException(String id) {
        super("Product ID already exists: " + id);
    }
}
```

At the HTTP layer, duplicate ID errors can usually be mapped to `409 Conflict`. Do not return `409` solely because an earlier `existsById` check returned `true` if the API has different semantics; map according to the final outcome of the conditional create operation.

## 8. Idempotency When Clients Retry Requests

A request may be processed successfully by the server, yet the response is lost in transit. The client retries the request and the service attempts to create the same entity again. If each retry generates a new ID, the system can create multiple records for the same business intent.

To handle this, use a stable idempotency key sent by the client or issued by the system before the first attempt. The store must persist the relationship between the idempotency key and processing result atomically. When receiving the same key again:

1. If the request has completed, return the recorded result.
2. If the request is in progress, apply a waiting policy or in-progress response.
3. If the key was already used with a different payload, reject per the API contract.

An idempotency key solves repeating the same request; an entity's unique ID solves two different requests trying to create the same entity. Both mechanisms can be used together.

## 9. Testing Race Conditions

A sequential test usually fails to uncover check-then-act bugs. You need at least two threads concurrently running the creation operation for the same ID and inspecting the final outcome.

Conditions to verify:

- Both threads pass the existence check in the buggy implementation.
- The fix allows only one create operation to succeed.
- The final data is not silently overwritten by the losing request.
- The losing request receives a predictable conflict result.
- If running multiple instances, tests must use a shared store rather than just spawning two threads in the same JVM.

With `ConcurrentMap.putIfAbsent`, you can verify that only one of the two threads receives `null` from the insert call and that the Map holds only one value for that key. With an external store, tests must run against the actual adapter and concurrency configuration used in deployment.

## 10. Process for Choosing a Protection Mechanism

When designing an entity creation operation by ID, follow this sequence:

1. Determine whether the business requirement is create-only, upsert, or idempotent create.
2. Determine whether all writers use the same repository/template and the same keyspace.
3. Check whether the adapter supports unique constraints or atomic insert-if-absent operations.
4. If available, use that operation and translate conflicts into appropriate business errors.
5. If there is only one JVM and one controlled write point, a lock wrapping both check and write can be used as a scope-limited solution.
6. If there are multiple instances, do not rely on `synchronized`; use synchronization in the shared store.
7. Use `@Version` for update contention if the adapter supports it; do not use it in place of unique creation.
8. Define an idempotency key if clients or intermediaries may resend the same request.
9. Test concurrently against the actual adapter and verify the final data, not just a single request's response.

`existsById` is useful when checking current state, but it does not reserve an ID. When the business requirement is "only one request may create it", that condition must be protected by an atomic store operation or a synchronization mechanism covering all writers across the actual deployment scope.
