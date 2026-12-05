# Consistency During Map Iteration, Query Execution, and Pagination

When multiple threads concurrently read and write to a key-value store, an important question arises: do read results reflect the same data state throughout an operation? A Map structure may allow safe concurrent access at the collection level, but that does not automatically guarantee that an iteration, query, or pagination sees a consistent snapshot.

In `SPRING_DATA_KEY_VALUE`, repositories and `KeyValueTemplate` coordinate queries through `KeyValueAdapter`. With `MapKeyValueAdapter`, data is held in process memory. When the application iterates over a keyspace, filters values, or creates a `Page`, data may change between steps if another thread is writing. Thread safety, visibility of changes, atomicity, and snapshot consistency must be distinguished; these are different guarantees.

## 1. Four Concepts to Distinguish

| Concept | Question | What it does NOT automatically guarantee |
|---|---|---|
| Thread safety | Does multi-thread access to the data structure corrupt internal state? | Does not guarantee a query sees a fixed snapshot |
| Visibility | Are writes from a writing thread visible to reading threads per memory rules? | Does not guarantee multiple reads belong to the same data version |
| Atomicity | Is an operation observed as a complete single unit? | Does not automatically extend from one key to multiple keys or an entire query |
| Snapshot consistency | Does the entire read operation see data state at one logical point in time? | Not provided unless the adapter/backend supplies it or the application coordinates reads/writes |

For example, a Map supporting concurrent access may allow two threads to call `get` and `put` without corrupting the collection structure. However, if one thread iterates over 100 values while another thread adds or deletes values, the set of iterated elements may not correspond to a fixed snapshot of exactly 100 elements at a single point in time.

## 2. Iterating Over a Map During Concurrent Writes

Iterator behavior depends on the Map implementation:

- Iterators of collections like `HashMap` are typically *fail-fast* via structural modification detection. If a modification outside the iterator is detected, it may throw `ConcurrentModificationException`. This mechanism is only meant to detect programming bugs; it is not a synchronization guarantee and not proof that all concurrent modifications are detected.
- Iterators of some concurrent collections, such as `ConcurrentHashMap`, are *weakly consistent*: they may reflect some changes occurring during iteration, do not throw `ConcurrentModificationException` merely due to concurrent updates, yet do not represent an immutable snapshot at a single point in time.
- Collections with snapshot mechanisms can preserve a stable state during iteration, but creating the snapshot must also be synchronized or backend-supported so the copy is not created from a mutating state.

Do not infer iterator behavior solely from the fact that the application uses Spring Data KeyValue. Inspect the actual adapter implementation and underlying collection of the version in use. `KeyValueAdapter` is an abstraction; its general contract does not force every adapter to use the same Map type or the same iterator semantics.

### Example of Non-Snapshot Iteration Results

Suppose keyspace `customers` initially contains `C-1`, `C-2`, `C-3`. Thread A starts iterating to count customers. Meanwhile, Thread B inserts `C-4` and deletes `C-1`.

Depending on the underlying collection and when the iterator passes each bucket/entry, Thread A may:

- Throw `ConcurrentModificationException` if the collection is fail-fast and detects a modification.
- See partial updates if the iterator is weakly consistent.
- See an old snapshot if the adapter makes a copy before iterating.

Therefore, do not use an iteration lacking snapshot guarantees to make business decisions requiring an exact total at a point in time, such as quota allocation decisions or confirming all records have been processed.

## 3. A Thread-Safe Collection Does Not Make Values Immutable

Even when the underlying Map supports concurrent access, stored values can still be mutable objects. If the application saves an entity and then continues mutating that object directly from another thread, reading threads can observe property states at different points in time.

Conceptual example:

```java
Customer customer = new Customer("C-100", "Linh");
customerRepository.save(customer);

// Another thread continues modifying the referenced object.
customer.setName("Linh Nguyen");
```

If the adapter holds direct object references, mutating an object after saving can change data visible through the Map without going through a new Repository operation. If the adapter copies or converts values, behavior will differ. Do not assume the Map adapter always clones, serializes, or keeps direct references without checking the implementation.

Measures to reduce risk:

- Use immutable entities/value objects once stored.
- Create copies when updating instead of sharing a mutable object across multiple threads.
- Do not mutate objects currently used by multiple threads.
- Perform updates through a service/Repository facade with clear synchronization rules.
- Use versioning or compare-and-set if the backend provides conditional update mechanisms.

`final` on a reference variable only prevents reassigning the variable to another object; it does not make the referenced object immutable.

## 4. Querying a Changing Keyspace

A query method such as:

```java
List<Customer> findByStatus(CustomerStatus status);
```

can be parsed into criteria and executed over the values in the keyspace. If the query engine has to scan data while another thread is writing, results depend on how the adapter reads the collection and when predicates are evaluated.

Possible situations:

- A record added after the iterator has passed its position may not appear in the current results.
- A record deleted before being read may not appear.
- Properties of a mutable entity changing while the predicate is evaluated can cause results to reflect an inconsistent state.
- If a query requires multiple passes or multiple processing steps, those passes may observe different states.

A query returning a list does not prove the list was computed over a snapshot. Likewise, the parser understanding `findByStatus` says nothing about the adapter's concurrency semantics.

### Query and Count May Not Come from the Same Point in Time

Some ways of building `Page<T>` require fetching page content and total result count. If the adapter executes the content query and the count as two separate operations, another thread may write data in between.

For example:

1. The page content query finds 20 customers.
2. Another thread inserts 3 matching customers.
3. The count operation returns a total of 103.
4. `Page` may contain content fetched before the additions while total metadata reflects state after the additions.

That result is not necessarily a bug in `Page`; it reflects that content and count were not read within the same snapshot. Actual behavior depends on query execution and how the adapter implements paging.

## 5. Offset Pagination Can Shift When Data Changes

`PageRequest` typically expresses pagination using page number and page size. With a page size of 3, page 0 corresponds to offset 0, and page 1 corresponds to offset 3.

Suppose the initial sorted list is:

```text
Page 0: A, B, C
Page 1: D, E, F
Page 2: G, H, I
```

The client reads page 0. Before the client requests page 1, a record `X` is inserted at the start of the list:

```text
After inserting X:
Page 0: X, A, B
Page 1: C, D, E
Page 2: F, G, H
```

When the client requests page 1 using offset 3, record `C` may appear again even though it was at the end of page 0 in the previous read. This is duplicate items caused by offset shifting.

If a record before the offset is deleted, the element at the start of the next page may shift upward and be skipped when the client continues using the old offset. Stable sorting makes ordering deterministic when sort values tie, but it does not prevent position shifts caused by inserts or deletes.

## 6. Why Is a Tie-Breaker Sort Needed?

When sorting by a non-unique property, multiple records may share the same value. For instance, many customers share the same `createdAt`. Without a secondary criterion, the backend may return tied records in different orders across queries.

Append a unique ID as the final tie-breaker:

```java
Sort sort = Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.asc("id")
);

Pageable pageable = PageRequest.of(0, 20, sort);
```

With unchanging data, sorting by `createdAt DESC, id ASC` creates a total ordering if IDs are unique within the query scope. That reduces the risk of records jumping between pages merely due to non-deterministic ordering of tied values.

However, a tie-breaker does not create a snapshot. If a new record is inserted with a `createdAt` ahead of already-read records, offsets can still shift. If a record is deleted or the sort property is updated, subsequent pages can still change.

## 7. Consistency Levels for Concurrent Reads

Common guarantee levels can be described as follows:

| Guarantee level | Behavior | Suitable for |
|---|---|---|
| Uncoordinated read/write | Results may reflect changes from different points in time | Approximate metrics or screens accepting live-changing data |
| Thread-safe collection | Collection structure is protected per implementation semantics | Avoiding structural corruption under multi-thread access |
| Region synchronization | Reading/writing threads follow the same lock to create a stable read window | Tasks needing consistent iteration or pagination within one process |
| Snapshot/versioned read | Readers work on a fixed data version | Reports or exports requiring a consistent dataset |
| Backend transactional snapshot | Backend provides isolation/snapshot inside a transaction | Business logic needing backend-promised consistency |

Not every adapter supports all levels above. Choose the required level based on business needs, then verify whether the adapter/backend provides it or the application must coordinate it itself.

## 8. Synchronizing Reads/Writes with Locks in a Single Process

If all reads and writes go through the same service facade within a single JVM, the application can use a read/write lock to protect an operation sequence. Multiple readers can run concurrently; writers need exclusive access.

Illustrative example:

```java
import java.util.List;
import java.util.concurrent.locks.ReadWriteLock;
import java.util.concurrent.locks.ReentrantReadWriteLock;
import java.util.stream.Collectors;
import java.util.stream.StreamSupport;

public class CustomerStoreFacade {

    private final ReadWriteLock lock = new ReentrantReadWriteLock();
    private final CustomerRepository repository;

    public CustomerStoreFacade(CustomerRepository repository) {
        this.repository = repository;
    }

    public List<Customer> findAllConsistently() {
        lock.readLock().lock();
        try {
            return StreamSupport.stream(repository.findAll().spliterator(), false)
                    .collect(Collectors.toList());
        } finally {
            lock.readLock().unlock();
        }
    }

    public Customer save(Customer customer) {
        lock.writeLock().lock();
        try {
            return repository.save(customer);
        } finally {
            lock.writeLock().unlock();
        }
    }
}
```

This example only works if every write path and every operation needing coordination uses the same `CustomerStoreFacade` instance and the same lock. If another service calls the Repository directly, if another template accesses the same data without acquiring the lock, or if another process accesses the backend, this lock does not protect those operations.

Additionally, the `findAllConsistently` example only holds the lock while fetching the list. If objects inside the list remain mutable and share references, modifying properties after returning can still alter observable state. For a true snapshot, copy values or use immutable objects inside the locked region.

An in-JVM lock is not a distributed lock, does not survive restarts, and does not synchronize across different application instances.

## 9. Creating Snapshots for Iteration or Pagination

For export or reporting tasks, one approach is creating a data snapshot and performing multiple reads over that snapshot. A snapshot can be an immutable copy of the value set or a data version managed by the backend.

Conceptual single-process example:

```java
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.StreamSupport;

List<CustomerSnapshot> snapshot;

lock.readLock().lock();
try {
    snapshot = StreamSupport.stream(repository.findAll().spliterator(), false)
            .map(CustomerSnapshot::from)
            .collect(Collectors.toList());
} finally {
    lock.readLock().unlock();
}

// Export pages are generated from the same snapshot.
```

`CustomerSnapshot` is an immutable DTO defined by the application. Copying the necessary fields keeps the snapshot independent of mutable objects in the Map. For the snapshot to reflect a consistent state, all writers must use the same lock while the copy is being created.

With large datasets, copying the entire keyspace can consume significant memory. You may consider backend snapshots/versions, batched exports from a stable cursor, or writing data to a staging area and reading by version. Implementation depends on adapter/backend capabilities.

## 10. Keyset/Cursor Pagination and Changing Data

Offset pagination must skip a number of elements equal to `pageNumber × pageSize`. When a page is far from the start of the list, the backend may have to scan or skip many elements. Insertions/deletions before the offset also cause positions to shift.

Keyset pagination uses the values of the last record from the previous page as the continuation marker. For example, with `createdAt DESC, id ASC` ordering, the next page only fetches records coming after the `(lastCreatedAt, lastId)` pair according to that exact ordering rule.

Advantages:

- No need to increase offsets as page numbers grow.
- Less affected by inserting records at the beginning of the list.
- Can be more efficient on backends with appropriate indexes on cursor fields.

Limitations:

- Requires a stable ordering and corresponding continuation condition.
- If cursor fields are updated during traversal, records can still be duplicated or skipped.
- Does not create a snapshot on its own; new records added after the cursor position can still appear on later pages.
- Requires adapter/query engine support for keyset conditions; `PageRequest` does not automatically convert into cursor pagination.

If a point-in-time consistent export is needed, keyset pagination should be combined with snapshots/versions or conditions bounding data to a fixed cutoff, if the backend supports it.

## 11. Specific Limitations of MapKeyValueAdapter

`MapKeyValueAdapter` is useful for learning, experimenting, and temporary in-memory storage. When evaluating concurrent access, keep in mind:

- Data resides in the adapter's memory within a single process; multiple application instances do not automatically share the same Map.
- Do not assume the underlying collection is `HashMap`, `ConcurrentHashMap`, or any specific type without checking the implementation version.
- Do not infer snapshot isolation from the fact that the adapter can process multiple concurrent calls.
- Do not assume a query, count, and page content execute within the same snapshot.
- Do not treat `saveAll` or a single `execute` call as a multi-key transaction.
- Stopping the process loses Map state unless a separate persistence mechanism exists.

If application requirements demand multi-instance read/write, transactional snapshots, distributed locks, or durable data, choose a backend providing those guarantees and use the corresponding adapter. An in-JVM Map cannot serve as a complete replacement for multi-process synchronization mechanisms.

## 12. Designing for Consistency Requirements

| Need | Strategy to consider | Conditions to verify |
|---|---|---|
| List screen tolerating changing data | Standard query and pagination, stable sort | Adapter supports sort/page; client accepts shifting data |
| Approximate counts for metrics display | Periodic counting or cached counts | Data staleness is acceptable |
| Scanning a keyspace without missing items in a short task | Shared lock or snapshot before scanning | All writers follow the lock; snapshot does not share mutable values |
| Multi-page export from the same state | Snapshot/version or transactional snapshot | Backend supports snapshots or app can hold a copy |
| Multi-instance concurrent updates | Backend supporting atomic updates, versioning, or distributed coordination | Adapter exposes the mechanism properly and is tested across multiple instances |
| Large dataset, continuous queries | Indexes, cursor/keyset, or dedicated backend | Query plan, indexes, and adapter semantics align |

Not every screen needs a snapshot. An admin list may tolerate changes between pages; a financial reconciliation report may require a fixed data version. Determine business requirements before choosing a synchronization mechanism.

## 13. Testing Concurrent Access and Consistency

Sequential tests are insufficient to detect every bug caused by race conditions. Repeatable multi-threaded scenarios should be created:

1. A group of writers inserting/deleting values while readers scan the keyspace.
2. A group of writers updating entity status while queries filter by status.
3. Readers fetching `Page` contents while writers insert or delete matching records.
4. Count and page content computed with interleaved writes; determine how much metadata can diverge.
5. Multi-field sort with ID as tie-breaker; verify ordering when data is unchanged.
6. Two writers updating the same key simultaneously; verify whether updates are lost.
7. If using a lock facade, test direct Repository access paths to verify whether all writers actually go through the lock.
8. If using multiple instances, run tests with multiple processes against the same backend instead of just multiple threads in one JVM.

When testing, do not check only for exceptions. Verify business invariants—for example, quantities do not exceed quotas, each ID has only one value in the keyspace, and an export snapshot contains no duplicate records and misses no records belonging to the locked version.

## 14. Key Takeaways

- A thread-safe collection does not equate to snapshot-consistent iteration, querying, or pagination.
- Fail-fast iterators only detect some modifications on a best-effort basis; weakly consistent iterators may reflect changes during iteration without representing a snapshot.
- Maps can hold mutable objects; property updates outside Repository flows can still affect shared data.
- Query content and count may be executed at different times, causing `Page` metadata not to share the same snapshot as content.
- Offset pagination can duplicate or skip elements when inserts/deletes occur before the offset between requests.
- Sorting with ID as a tie-breaker produces deterministic order for a stable dataset, but does not prevent shifts when data changes.
- In-JVM locks only take effect when all readers/writers adhere to the same lock; they do not coordinate multiple instances.
- Snapshots/versions, transaction isolation, or keyset pagination must be chosen based on semantics actually supported by the backend/adapter.
- `MapKeyValueAdapter` is in-process memory storage; do not extrapolate collection concurrency capabilities into durability, transactions, or distributed consistency.
