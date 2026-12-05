# Atomicity Scope of Single Operations vs. Read-Modify-Write Sequences

When multiple requests concurrently access an entity in Spring Data KeyValue, the fact that the adapter uses a thread-safe Map structure does not mean every business operation is atomic. It is necessary to distinguish a single operation on a Map from a sequence of reading an entity, modifying its state, and writing the entity back. This multi-step sequence can interleave with another request and cause a *lost update*.

With a Map adapter using `ConcurrentHashMap`, individual Map operations have concurrency guarantees according to `ConcurrentHashMap`'s contract. However, `KeyValueTemplate` or a repository may need to coordinate multiple steps to map the entity, resolve the keyspace, and read or write the value. In particular, the `findById → modify object → update/save` workflow consists of multiple separate calls. The entire workflow should not be treated as an atomic operation unless the adapter provides an explicit coordination mechanism.

## 1. Four Concepts to Distinguish

The following properties are often lumped together as "thread-safe", but they describe different problems:

| Concept | Question | Example |
|---|---|---|
| Thread safety | Does concurrent multi-thread access to the structure or object corrupt internal state? | `ConcurrentHashMap` supports concurrent access per its contract |
| Atomicity | Can an operation be observed in a half-completed state? | `put(key, value)` is a single operation on a concurrent Map |
| Isolation | Do concurrent operations see intermediate states or overwrite each other? | Two requests read the same entity version and then write back |
| Durability | Does data remain after the process or server stops? | An in-JVM Map is usually lost when the process terminates |

A thread-safe data structure does not automatically provide transactions, isolation, or durability. Similarly, an atomic operation on a Map does not make an entire use case consisting of multiple operations atomic.

## 2. Data Addressing in Spring Data KeyValue

An entity is addressed by a keyspace and ID pair. For example:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("accounts")
public class Account {

    @Id
    private String id;

    private long balance;

    protected Account() {
    }

    public Account(String id, long balance) {
        this.id = id;
        this.balance = balance;
    }

    public String getId() { return id; }
    public long getBalance() { return balance; }

    public void debit(long amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException("amount must be greater than 0");
        }
        if (balance < amount) {
            throw new IllegalStateException("Insufficient balance");
        }
        balance -= amount;
    }
}
```

With the Map adapter, the store can be visualized in two levels:

```text
Outer Map
  "accounts" -> Inner Map
                  "acc-101" -> Account(balance=100)
                  "acc-102" -> Account(balance=250)
```

The outer Map locates the keyspace; the inner Map locates the entity by ID. The specific Map type and how the adapter manages values depend on configuration. `@KeySpace` and `@Id` define logical addressing; they do not inherently provide concurrency guarantees for operations on the entity.

## 3. Atomicity Scope of a Single Map Operation

With a regular Map like `HashMap`, concurrent write access from multiple threads without proper synchronization can cause race conditions or corrupt internal state. The Map adapter typically uses `ConcurrentHashMap` as the default structure to support concurrent access at the Map level.

Example of a single operation:

```java
ConcurrentHashMap<String, Integer> counters = new ConcurrentHashMap<>();

counters.put("requests", 1);
Integer current = counters.get("requests");
counters.remove("requests");
```

Individual methods such as `get`, `put`, and `remove` have concurrency guarantees according to `ConcurrentHashMap` documentation. For operations that read and update a value based on its current value, the Map also provides primitives such as `compute` or `merge`:

```java
counters.merge("requests", 1, Integer::sum);
```

`merge` performs an update for a key under `ConcurrentHashMap`'s atomic contract. However, that applies only to the operation on that specific Map and key. It does not automatically turn loading an `Account`, checking its balance, modifying the object, and saving it back through a repository into an atomic transaction.

Additionally, do not assume every `KeyValueAdapter` uses `ConcurrentHashMap` or provides the exact same guarantees. You should verify the specific adapter type and contract of the version in use.

## 4. A Single Template Call Does Not Mean a Single Transaction

Applications typically operate through `KeyValueTemplate` or a repository:

```java
Account account = template.findById("acc-101", Account.class);
account.debit(10);
template.update(account);
```

From a business logic standpoint, this is a sequence:

1. Read the current value from keyspace `accounts` by ID `acc-101`.
2. Check conditions and mutate the object in the current thread's memory.
3. Write the modified object back to the same address.

Between step 1 and step 3, another request may read and write the same entity. If the adapter does not provide locking, compare-and-set, version checking, or a transaction covering the entire sequence, two requests can both operate on the same stale snapshot.

A single Java method or a single repository call is also not enough to infer atomicity. What matters is the adapter/backend contract and the scope of operations it protects.

## 5. Lost Updates When Two Requests Perform Read-Modify-Write

Suppose the initial balance of `acc-101` is 100. Two concurrent requests want to debit 10:

```text
Time        Request A                 Request B                 Store
---------   -----------------------   -----------------------   --------
T1          read balance = 100                                  100
T2                                    read balance = 100        100
T3          compute balance = 90                                100
T4                                    compute balance = 90      100
T5          write balance = 90                                  90
T6                                    write balance = 90        90
```

The final result is 90, whereas two debits of 10 should have produced a balance of 80. Both requests succeeded in writing, but the second request's update overwrote the first request's result. This is a lost update.

The problem can still occur even when two requests modify two different properties. If both load the same entity, request A changes email and writes the entire object; request B changes phone on the stale copy and writes the entire object back, B's operation can revert email to the old value.

## 6. Diagram of an Interleaved Read-Modify-Write Sequence

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant S as KeyValue store
    A->>S: read(id) -> version 1, value 100
    B->>S: read(id) -> version 1, value 100
    A->>A: subtract 10 -> 90
    B->>B: subtract 10 -> 90
    A->>S: write(value 90)
    B->>S: write(value 90)
    Note over S: Final value 90, one update is lost
```

The Map itself may still behave correctly at the structural level: both `put` calls are valid and do not corrupt the Map. The bug lies in the atomicity of the business workflow, because both writes were computed from the same stale state.

## 7. Application-Layer Locking

For an application running in a single JVM, updates to the same ID can be serialized using locks at the service layer:

```java
public class AccountService {

    private final KeyValueTemplate template;
    private final ConcurrentHashMap<String, Object> locks = new ConcurrentHashMap<>();

    public AccountService(KeyValueTemplate template) {
        this.template = template;
    }

    public void debit(String accountId, long amount) {
        Object lock = locks.computeIfAbsent(accountId, ignored -> new Object());

        synchronized (lock) {
            Account account = template.findById(accountId, Account.class);
            if (account == null) {
                throw new IllegalArgumentException("Account not found");
            }

            account.debit(amount);
            template.update(account);
        }
    }
}
```

Per-ID locking allows `debit` calls within the same service instance to serialize operations on the same account, provided all related write paths use the same locking mechanism.

This is a process-scoped measure. It does not protect against:

- Another service instance having its own lock objects.
- Another JVM or another application writing directly to the same backend.
- A code path updating the same ID without acquiring the lock.
- Process termination mid-way through a read-write sequence.

The `locks` Map also needs a lifecycle management policy to avoid unbounded growth when there are very many IDs. In multi-instance systems, local locks cannot replace distributed synchronization mechanisms or atomic backend primitives.

## 8. Optimistic Locking and Compare-and-Set

Optimistic locking allows multiple requests to read the same data, but only accepts a write if the current version still matches the version the request read.

Logical example:

```text
Entity read: version = 7, balance = 100

Request A requests write if version is still 7:
  CAS(id, expectedVersion=7, newValue=balance 90, newVersion=8)
  -> succeeds

Request B also requests write if version is still 7:
  CAS(id, expectedVersion=7, newValue=balance 90, newVersion=8)
  -> fails because current version is already 8
```

The key point is that checking the version and writing the value must be executed as a single atomic operation in the adapter/backend. If the application merely reads the version, compares it in Java, and then calls a regular `update`, another request can still slip in between the check and the write.

Spring Data has the `@Version` annotation in its mapping model, but you should not assume every KeyValue adapter or every configuration enforces optimistic locking the same way. Verify that the specific adapter supports version checking on write and test the scenario where two requests share the same version. If no conditional write primitive exists, it must be implemented in the adapter/backend or a different synchronization strategy must be chosen.

## 9. Backend-Provided Atomic Updates

Some backends provide per-key atomic update primitives, such as incrementing a counter, replacing a field, or executing a compare-and-set command. If the use case fits, using such a primitive can avoid loading the entire entity into the application.

Conceptual example for a counter:

```text
atomicIncrement("metrics", "requests", 1)
```

This command only illustrates the desired contract; it is not a guaranteed generic API of `KeyValueTemplate`. To use it, the adapter must expose the corresponding operation or the application must call the backend's native API through a controlled abstraction.

When extending an adapter, clarify:

- Atomicity scope: single key, single entity, or multiple keys?
- Return value: new value, old value, or success status?
- Failure conditions: version mismatch, key does not exist, or backend error?
- Retry: is the command idempotent, and can it be safely re-executed?
- Consistency: is the result immediately visible to other instances?

## 10. Transactions and Multi-Key Scope

Transactions can protect a group of operations if the backend, adapter, and transaction manager all support them. Not every KeyValue adapter supports transactions, and you should not assume `@Transactional` automatically turns an in-JVM Map into a transactional store.

When a use case updates multiple entities or multiple keyspaces, verify:

1. Does the adapter participate in the configured transaction manager?
2. Does the transaction cover all relevant keyspaces?
3. Does rollback undo the changes already made?
4. Are external side effects such as sending emails or making HTTP calls part of the transaction? Normally they do not automatically roll back with the store.
5. Does the isolation level prevent lost updates or only guarantee atomic commit?

Atomic commit and isolation are two different properties. A transaction can commit all operations atomically while still needing isolation/version checks to resolve concurrent update conflicts.

## 11. Mutable Objects and Shared References

A thread-safe Map does not automatically make the objects stored inside it thread-safe. The Map may protect entry replacement operations, but if the value is a mutable object and multiple threads hold references to that object, field mutations can occur outside Map operations.

For example:

```java
Account account = template.findById("acc-101", Account.class);

// Two threads hold references to account and mutate balance.
account.debit(10);
```

If an adapter stores object references directly in the Map, object mutations can become visible through the shared reference even before calling `update`. Other adapters may convert/serialize objects and behave differently. Therefore, do not rely on in-memory object mutations being automatically synchronized or persisted.

A more controllable design is:

- Keep entities immutable if the model fits.
- Make a copy on read/edit if the adapter returns shared references.
- Write new state only through a controlled update path.
- Do not share mutable entities across multiple threads or requests.
- Use versions/locks/atomic commands to handle conflicts at the storage layer.

## 12. In-JVM Maps and Multiple Instances

Map adapters typically hold data in process memory. This has two important consequences for concurrent access:

- `ConcurrentHashMap` only coordinates threads accessing the same Map instance; it does not synchronize data across JVMs.
- Two application instances have two separate Maps, so each instance can observe different state.

Even if each JVM locks updates internally, two JVMs can still read and write different copies of the data unless a shared backend with a synchronization mechanism is used. Therefore, the Map adapter is suitable for demos, tests, or temporary single-process data; it does not replace a shared store for multi-instance systems.

Thread safety is also unrelated to durability: data in a Map can be accessed safely across threads yet still be lost when the process stops.

## 13. Testing Lost Updates and Protection Mechanisms

Concurrency tests should pin interleaving points to reliably reproduce bugs, rather than simply running many threads and hoping a race condition occurs.

One approach is using two latches to force both threads to read before allowing writes:

```java
import java.util.concurrent.CountDownLatch;

CountDownLatch bothRead = new CountDownLatch(2);
CountDownLatch allowWrite = new CountDownLatch(1);

// Inside each worker:
Account account = template.findById("acc-101", Account.class);
bothRead.countDown();
bothRead.await();
allowWrite.await();
account.debit(10);
template.update(account);
```

The test coordinates two workers so both load the initial snapshot first, and only then allows writing. With unprotected updates, the test can prove that one debit is lost. When applying locks or conditional writes, the test should verify the final result and the number of rejected/retried operations.

This snippet only illustrates the synchronization part in a test; complete code needs exception handling, executor shutdown, and latch timeouts to prevent the test from hanging on errors.

Cases that should be tested:

1. Multiple threads updating the same ID.
2. Multiple threads updating different IDs.
3. Two updates with the same version: only one conditional write is accepted.
4. Retrying after a conflict does not repeat unintended side effects.
5. Different write paths consistently follow the same synchronization policy.
6. Running against the actual adapter, not just a mocked Map.

## 14. Choosing a Strategy by Protection Scope

| Strategy | Typical protected scope | Suitable when | Main limitation |
|---|---|---|---|
| Single Map operation (`put`, `merge`, `compute`) | One key in one Map instance | Counters or simple entry replacement | Does not cover multi-step or multi-entity logic |
| `synchronized`/local lock | Threads sharing the lock in one JVM | Single-instance app, all writers comply | Does not protect across multiple JVMs or external writers |
| Optimistic locking/CAS | One entity/key if backend supports conditional write | Low contention, want to detect stale updates | Requires an atomic check-and-write primitive |
| Backend atomic command | Scope defined by the backend | Transformation with a dedicated primitive | Backend and adapter dependent |
| Transaction | Group of operations within transaction manager scope | Multiple changes must commit/rollback together | Not supported by all adapters; isolation must be verified |
| Single-writer/queue | Commands processed sequentially in one thread/partition | Want to serialize updates per key | Requires managing queues, errors, and throughput |

There is no single right choice for every case. Start from the business invariant to protect, deployment instance count, conflict frequency, and the actual capabilities of the adapter/backend.

## 15. Common Misconceptions

**`ConcurrentHashMap` means all entity operations are atomic.** It only protects Map operations per the class's contract; read-modify-write still consists of multiple steps.

**A service method is a transaction.** Java method boundaries do not automatically create atomicity or rollback.

**Two requests modifying different fields cannot conflict.** If each request writes back the entire entity from a stale snapshot, they can still overwrite each other's fields.

**Using `synchronized` is enough for multi-instance systems.** Monitors only apply to threads sharing the same lock object within one JVM.

**Checking the version and then calling `update` is optimistic locking.** If the check and write are not atomic, another request can still interleave between the two steps.

**`@Transactional` always protects the Map adapter.** Transactions only work when the store/adapter participates in an appropriate transaction manager.

**If the Map is thread-safe, the values are also thread-safe.** Mutable objects stored in the Map can still be modified concurrently by multiple threads.

## 16. Concurrent Access Design Checklist

- Identified which business invariants must be protected.
- Distinguished single Map operations from read-modify-write sequences.
- Checked the actual Map type and adapter.
- Avoided sharing mutable entities across multiple threads without synchronization.
- If using local locks, ensured all writers for the same ID share the same lock.
- If running multiple instances, avoided relying on single-JVM locks.
- If using version/CAS, ensured check and write are a single atomic operation.
- If using transactions, verified that the adapter and transaction manager actually participate.
- Defined a strategy for conflict handling, retries, and idempotency.
- Added concurrency tests reproducing lost updates on the target adapter.
- Evaluated thread safety, atomicity, isolation, and durability separately.

Atomicity scope must be defined at the right execution layer. A single Map operation may be protected by `ConcurrentHashMap`, but an entity read-modify-write sequence through `KeyValueTemplate` or a repository can still interleave. To protect business invariants, you must use synchronization or conditional update mechanisms whose scope matches the adapter and deployment model.
