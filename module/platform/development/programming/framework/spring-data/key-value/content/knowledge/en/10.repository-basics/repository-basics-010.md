# Distinguishing Collection Operations from All-or-Nothing Atomicity Guarantees

A repository can accept a collection of entities or IDs in a single call, such as `saveAll`, `deleteAll(entities)`, or `deleteAllById(ids)`. These are **collection operations** at the API level: the caller sends multiple elements to be processed in one request. That does not by itself prove that all elements are written or deleted with **all-or-nothing** semantics.

In Spring Data KeyValue, repositories delegate requests down to `KeyValueOperations`, `KeyValueTemplate`, and `KeyValueAdapter`. Batching capability, per-key atomicity, multi-key transactions, and failure recovery depend on the implementation and backend. With `MapKeyValueAdapter`, data lives in memory; you should not infer that a `saveAll` call creates a durable or atomic transaction across the entire dataset.

## 1. Collection Operations Express Element Count

Common repository methods include:

```java
repository.saveAll(customers);
repository.deleteAll(customers);
repository.deleteAllById(customerIds);
repository.deleteAll();
```

These methods let the caller express intent to process multiple entities or IDs. They can make calling code cleaner and allow implementations to optimize how they interact with the adapter/backend. However, the word "all" in the method name describes the element scope of the request, not a transaction guarantee for the entire collection.

Example:

```java
import java.util.List;

List<Customer> customers = List.of(
        new Customer("C-100", "Linh"),
        new Customer("C-101", "Minh"),
        new Customer("C-102", "An")
);

Iterable<Customer> saved = customerRepository.saveAll(customers);
```

This snippet passes three entities into a single `saveAll` call. From this call alone, the caller cannot conclude whether the backend will issue a single command, run a loop, split into groups, or use a transaction. You must inspect the actual implementation and adapter to know how it executes.

## 2. Atomicity Is a Guarantee About Outcomes Under Failure

An operation that is atomic in the all-or-nothing sense has two observable outcomes:

- Either all changes within the transaction scope are applied.
- Or no changes within that scope are retained if the transaction fails.

This is a guarantee about integrity under failure, distinct from an API accepting multiple elements. Three levels can be distinguished:

| Level | Scope | Question to Answer |
|---|---|---|
| Single-key atomicity | One read/write/delete operation on a single key | Can a value be partially written or observed in an intermediate state? |
| Key-group atomicity | Multiple keys updated as a single unit | If one key fails, are the remaining keys rolled back? |
| Full-business atomicity | Multiple storage operations and possibly other business steps | Can the entire business operation be treated as succeeding or failing together? |

A backend may guarantee single-key operations without supporting multi-key transactions. Another backend may support batch requests while still allowing a subset of elements to succeed. Therefore, clearly identify the level of atomicity required by business logic.

## 3. Why Does `saveAll` Not Equal a Transaction?

Suppose an application saves three customers using `saveAll`. During processing, the backend encounters an error on the third element. If the implementation executes independent operations without a wrapping transaction, the first two elements may already have been written before the error occurs.

```mermaid
flowchart TD
    A[saveAll: C-100, C-101, C-102] --> B[Execute write operations]
    B --> C[C-100 is written]
    C --> D[C-101 is written]
    D --> E[Error when writing C-102]
    E --> F{All-or-nothing transaction present?}
    F -->|Yes and rollback succeeds| G[No batch changes retained]
    F -->|No| H[C-100 and C-101 may still exist]
```

This scenario can occur when a batch is carried out via multiple independent operations. Another implementation might use a backend batch API or a transaction. The exact behavior must be verified; the name `saveAll` does not provide enough information.

Factors to check:

1. Does the repository implementation iterate over each entity or forward a collection operation down to the Template/adapter?
2. Does the adapter have a dedicated batch API?
3. Does the backend support transactions or atomic batches?
4. Which transaction manager governs the operation, and does the adapter participate in that transaction?
5. When one element fails, can the implementation roll back earlier changes?

## 4. Distinguishing Batch Requests, Transactions, and Atomic Operations

These three concepts can appear together, yet they are not synonymous:

| Concept | Meaning | What Cannot Be Inferred Automatically |
|---|---|---|
| Batch request | Grouping multiple operations into one request to reduce overhead or increase throughput | Does not automatically guarantee all elements succeed or roll back together |
| Transaction | Grouping operations into a commit/rollback scope managed by a transaction manager/backend | Has no effect if the backend or adapter does not participate in that transaction |
| Atomic operation | An operation executed by the backend as a unit with no observable intermediate state within its committed scope | Does not automatically extend from one key to an entire multi-key batch |

For example, a backend API might accept a list of 500 commands and process them in a single network round trip. If the backend allows some commands to succeed while others fail, that is a batch, not an all-or-nothing transaction.

Conversely, a transaction can consist of multiple separate statements or operations yet commit only when all succeed. Verify whether the transaction scope covers the right keys and business operations.

## 5. `@Transactional` Requires Backend and Transaction Manager Support

Placing `@Transactional` on a service does not magically create rollback capability for every key-value store. Spring transactions only coordinate resources that participate in the configured transaction manager. The adapter and backend must provide the corresponding mechanism, and operations must actually execute within that transaction's scope.

```java
import java.util.List;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CustomerImportService {

    private final CustomerRepository repository;

    public CustomerImportService(CustomerRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void importCustomers(List<Customer> customers) {
        repository.saveAll(customers);
    }
}
```

This snippet expresses intent to run the import inside a Spring transaction. For this call to be all-or-nothing, the application must have a suitable transaction manager, the backend must support transactions for the involved operations, and the adapter must participate in that mechanism. Adding the annotation alone does not prove those conditions are met.

With `MapKeyValueAdapter`, do not assume there is a transaction manager capable of rolling back a set of Map changes like a durable transaction. If using Map for learning or testing, verify the adapter's limits rather than using those test results to draw conclusions about transactions on another backend.

## 6. Failure Scenarios to Anticipate

When processing multiple elements, errors can occur at several points:

| Scenario | Risk | Design Question |
|---|---|---|
| Failure before writing the first element | No data is modified if the error occurs prior to any write | Does the caller receive a clear error? |
| Failure mid-batch | Earlier elements were written, remaining ones were not processed | Is there rollback? How do you identify which elements succeeded? |
| Timeout after backend processing | Caller does not know for sure whether the operation committed | Can you re-read state or use a request ID to reconcile? |
| Duplicate key on one element | Batch may stop or continue depending on implementation | Is the policy to reject all, skip duplicates, or update? |
| Process crashes between writes | Partial state may remain | Is there a checkpoint or safe resume procedure? |
| Multiple processes editing the same entity | Overwriting each other or lost updates | Is there optimistic locking, compare-and-set, or data versioning? |

Do not assume an exception always means zero elements were written. With timeouts or connection errors, the backend may have processed the request while the response failed to reach the caller. Design reconciliation mechanisms to determine actual state.

## 7. Designing Large Imports in Chunks

When importing large volumes, splitting data into chunks helps control memory, processing time, and failure blast radius. However, each succeeded chunk may be persisted even if a later chunk fails, unless a transaction spans the entire process.

```java
import java.util.List;

public void importInChunks(List<Customer> customers, int chunkSize) {
    for (int start = 0; start < customers.size(); start += chunkSize) {
        int end = Math.min(start + chunkSize, customers.size());
        List<Customer> chunk = customers.subList(start, end);

        customerRepository.saveAll(chunk);
    }
}
```

The code above splits the list into smaller parts and calls `saveAll` for each part. It does not provide a transaction across the entire list. If the third chunk fails, the first two chunks may already have been saved. Explicitly determine whether this is acceptable behavior for the import workflow.

An import workflow can track progress per chunk:

- Each chunk has a code or ID range identifying its scope.
- Only mark a chunk complete after verifying the save operation succeeded.
- A failed chunk can be rerun without creating duplicate records or duplicating side effects.
- Record per-element errors if valid elements need to continue.
- Have a reconciliation process to detect elements written but not yet marked complete.

## 8. Idempotency and Retries After Partial Failures

When a batch fails, retrying the entire batch may be safe or cause side effects depending on the operation type.

| Operation | Retryability | Notes |
|---|---|---|
| Overwriting the same value at the same key with the same content | Usually idempotent if the backend preserves put/replace semantics | Must consider accompanying triggers or side effects |
| Deleting the same key | Can be idempotent if deleting a non-existent key is acceptable | Verify deletion contract and not-found handling |
| Incrementing a counter | Not idempotent if resending increments again | Requires an operation ID, deduplication, or compare-and-set |
| Appending an element to a list | May create duplicate elements on retry | Requires a unique key or deduplication mechanism |
| Sending a notification after saving | May send duplicates without deduplication | Separate side effects and record delivery state properly |

Retry design needs to account for whether the operation was already executed by the backend. If it cannot be determined with certainty after a timeout, a stable request ID or idempotency key can help the backend/application recognize duplicate executions.

## 9. When All-or-Nothing Is Required, Choose the Right Strategy

If business logic requires an entire set of changes to succeed together, choose a mechanism with clear guarantees:

1. **Backend transactions:** use a backend and adapter that support transactions spanning all relevant keys; verify rollback with integration tests against the actual backend.
2. **Atomic batch:** use an atomic batch if the backend provides that contract and the batch scope covers the business operation.
3. **Staging then state transition:** write data to a staging area, verify completeness, and then flip a state or publish a marker so readers only see the completed set. This requires backend support for an appropriate state-transition operation.
4. **Saga/compensation:** if distributed transactions are unavailable, define compensating actions to restore business state when a subsequent step fails.
5. **Eventual consistency:** accept intermediate states, persist progress, and use reconciliation jobs to complete or repair inconsistencies.

Not every approach suits every backend. Choose based on consistency requirements, batch size, processing time, and recoverability.

## 10. Properly Testing Adapter Guarantees

Testing a successful `saveAll` only verifies that expected elements are saved in the happy path. To test atomicity, introduce a controlled failure mid-operation and observe the post-failure state.

Important tests:

1. Write a valid batch and verify all elements can be read back.
2. Induce an error on a mid-batch element and determine which elements were saved.
3. If the backend claims transaction support, verify rollback removes all changes within the transaction scope.
4. Test behavior on duplicate keys and when an ID does not exist.
5. Test timeouts after sending requests and verify how state is reconciled.
6. Rerun a batch or chunk to confirm idempotency as designed.
7. Test concurrent updates if multiple instances can process the same dataset.

Unit tests with a mocked repository can verify that the service calls `saveAll` or chunks data correctly, but cannot verify adapter transactions. Integration tests against a real backend are needed to verify transaction, batch, and concurrency guarantees.

## 11. Takeaways

- `saveAll`, `deleteAll(Iterable)`, and `deleteAllById` are multi-element APIs; the word "all" does not automatically promise all-or-nothing.
- Batch requests can reduce overhead while still allowing partial success.
- Atomicity is scoped: single key, key group, or entire business operation. Do not generalize a single-key guarantee to an entire multi-key batch.
- `@Transactional` only takes effect when the transaction manager, adapter, and backend work together to support the corresponding transaction.
- Without transactions, mid-batch failures can leave partial changes. Design checkpoints, reconciliation, idempotent retries, or compensation.
- Chunking helps control processing scale, but usually makes each chunk its own unit of progress; a failure in a later chunk does not automatically undo earlier chunks.
- Testing atomicity requires injecting mid-operation failures and inspecting post-failure data on the actual deployment adapter/backend.
