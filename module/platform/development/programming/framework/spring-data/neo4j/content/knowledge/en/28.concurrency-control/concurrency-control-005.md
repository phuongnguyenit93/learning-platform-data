# Write Locks, Deadlocks, and Node Update Ordering

When multiple requests concurrently update a Neo4j graph, the database must coordinate write access to keep data consistent. Neo4j automatically acquires write locks for operations modifying nodes, relationships, and certain internal structures; locks are held until the transaction commits or rolls back. If transactions modify the same resource, they may have to wait for each other. If each transaction holds one lock and waits for a lock held by the other transaction, a deadlock occurs.

In a Spring Data Neo4j (SDN) application, you should design short transactions, update nodes in a consistent order, handle conflicts with optimistic locking when appropriate, and perform bounded retries for transient errors. These measures address different aspects of concurrency; no single annotation eliminates all deadlocks.

## 1. Default Isolation and Write Locks in Neo4j

Neo4j uses the `read-committed` isolation level by default. A transaction that reads a node or relationship does not hold a read lock to prevent another transaction from modifying that resource before the reading transaction ends. Thus, the same transaction can re-read a property and see a new value committed in between by another transaction; this is a non-repeatable read.

When writing data, Neo4j automatically acquires a write lock to protect the modified resource. The lock is held until the transaction finishes. If the transaction rolls back, the locks are released as well.

| Operation | High-Level Lock Behavior |
|---|---|
| Adding, modifying, or deleting a node property | Acquires a write lock on the node |
| Adding, modifying, or deleting a relationship property | Acquires a write lock on the relationship |
| Deleting a node | Acquires a `NODE` lock on the deleted node |
| Creating or deleting a relationship | May require locks on the relationship and both endpoint nodes to protect graph structure |

Creating a new node is not the same as updating properties on an existing node; Neo4j does not acquire an exclusive `NODE` lock for a new node according to the operation lock table. Internal locking details also depend on the operation type, relationship density, and Neo4j version. Applications should rely on transaction-level contracts rather than depending on internal lock names or ordering.

### Lock Contention Is Not the Same as Deadlock

Lock contention happens when a transaction has to wait for a lock currently held by another transaction. For example, two requests simultaneously update an account balance: the second request waits for the first request to commit or roll back before continuing.

This is a waiting state that can resolve normally. A deadlock occurs only when there is a wait cycle: transaction A holds a resource needed by B, while B holds a resource needed by A. Neo4j detects the cycle and aborts one transaction to unblock the system.

## 2. Why Do Deadlocks Occur?

Suppose two accounts `A-01` and `B-02` need to be updated in the same money transfer operation. Two concurrent requests might execute in opposite orders:

| Time | Transaction T1 | Transaction T2 |
|---|---|---|
| 1 | Acquire lock on A | Acquire lock on B |
| 2 | Wait for lock on B | Wait for lock on A |
| 3 | Cannot proceed | Cannot proceed |

```mermaid
flowchart TD
    T1[Transaction T1 holds lock A] -->|waits for lock B| T2[Transaction T2 holds lock B]
    T2 -->|waits for lock A| T1
```

The two transactions form a wait cycle. Neo4j detects the deadlock, aborts one transaction, and rolls back its changes. The remaining transaction can proceed once the lock is released.

Deadlocks commonly appear when:

- Multiple transactions modify the same set of nodes or relationships but in different orders.
- One transaction modifies node A then B, while another modifies B then A.
- Creating or deleting a relationship touches endpoint nodes that are being updated by another transaction.
- `MERGE` statements contend on data with unique constraints and need to acquire locks to enforce uniqueness.
- A transaction holds locks for too long due to performing many operations or doing work outside the database inside the same transaction.

Neo4j returns a transient error with code `Neo.TransientError.Transaction.DeadlockDetected` when a deadlock is detected. Since Neo4j 5.25, the error also includes GQLSTATUS `50N05`. The transaction chosen as the victim is rolled back; the application can retry the entire unit of work if business rules allow.

## 3. Updating Multiple Nodes in the Same Order

The most important way to prevent deadlocks is to ensure every transaction acquires locks on the same set of resources in the same order. If a business operation must modify multiple accounts, sort by a stable key before updating.

For example, a statement updating a group of accounts by `accountId`:

```cypher
UNWIND $accountIds AS accountId
MATCH (a:Account {accountId: accountId})
WITH DISTINCT a
ORDER BY a.accountId
SET a.lastReconciledAt = datetime()
RETURN collect(a.accountId) AS updatedAccounts;
```

`WITH ... ORDER BY` orders the rows before passing them to the write clause. Transactions running the same type of operation will access the nodes in `accountId` order rather than the arbitrary order of input requests.

For an operation involving exactly two nodes, determine the order from a stable key:

```cypher
MATCH (a:Account {accountId: $fromId})
MATCH (b:Account {accountId: $toId})
WITH CASE WHEN a.accountId < b.accountId THEN a ELSE b END AS first,
     CASE WHEN a.accountId < b.accountId THEN b ELSE a END AS second
SET first.lastTouchedAt = datetime()
SET second.lastTouchedAt = datetime();
```

Regardless of the transfer direction, both nodes are updated in the same identifier order. In real code, verify both IDs exist, are distinct, and ensure the transfer statement includes full business rules.

### Ordering Must Be Based on a Stable Key

Do not sort by a value that can change within the transaction itself, a random timestamp, or the element order received from the client. Choose a unique business key or stable ID, and apply the same rule across all write paths that might contend.

Consistent ordering reduces deadlocks but does not guarantee eliminating all deadlocks. A transaction may still modify relationships, indexes, or other resources in a different order. Review the entire set of nodes and relationships modified by each use case.

## 4. Notes on Using MERGE

`MERGE` ensures a pattern is found or created, but to guarantee uniqueness, Neo4j may have to acquire locks out of the update order expected by the application. Neo4j documentation notes that `MERGE` can acquire locks out of order and increase the likelihood of deadlocks under concurrent write flows.

When data definitely does not exist yet and business semantics allow direct creation, `CREATE` can avoid part of the checking and locking overhead associated with `MERGE`:

```cypher
CREATE (:AuditEvent {
    eventId: $eventId,
    createdAt: datetime(),
    action: $action
});
```

Do not mechanically replace `MERGE` with `CREATE`. If you need find-or-create semantics or duplicate prevention, keep `MERGE`, configure appropriate uniqueness constraints, and redesign the update ordering or partition writes to reduce contention.

## 5. Neo4j Automatically Locks When Updating Directly Dependent Properties

An important case is updating based on the current value of that same property. With an expression that has a direct dependency, Cypher automatically acquires a write lock before reading the property to avoid lost updates:

```cypher
MATCH (c:Counter {counterId: $counterId})
SET c.value = c.value + $delta
RETURN c.value AS value;
```

If multiple transactions concurrently increment `value`, the right-hand side expression depends directly on `c.value`. Neo4j acquires a write lock before reading that value, then computes and writes the result. This is a good way to perform atomic increments/decrements in a single Cypher query.

Similarly, updating via a map literal with a direct dependency can also automatically acquire a lock:

```cypher
MATCH (c:Counter {counterId: $counterId})
SET c += {value: c.value + $delta};
```

Not every read-then-write pattern is automatically protected. If the application reads a property in an earlier statement, computes in Java or across intermediate Cypher steps, and writes the result later, the lock may not have been held at the initial read time.

## 6. Lost Updates When Reading and Writing in Separate Steps

Unsafe example:

1. Transaction T1 reads `balance = 100`.
2. Transaction T2 also reads `balance = 100`.
3. T1 computes `100 + 20` and writes `120`.
4. T2 computes `100 - 10` and writes `90`.

The final result is `90`, losing the `+20` update. This is a lost update: writes may be serialized by write locks, but the new value was computed from a stale read outside the locked region.

Prefer expressing the update as a Cypher expression with a direct dependency:

```cypher
MATCH (a:Account {accountId: $accountId})
SET a.balanceMinor = a.balanceMinor + $deltaMinor
RETURN a.balanceMinor AS balanceMinor;
```

If business logic must read data first before deciding the write value, use optimistic locking with `@Version` or explicitly acquire a write lock before reading within the same transaction.

## 7. Explicitly Acquiring a Write Lock When Needed

Cypher has no general `LOCK NODE` syntax. Neo4j documents a way to acquire an explicit write lock by writing and removing a temporary property on the node. The write lock is held until the transaction commits or rolls back, even after the temporary property has been removed.

```cypher
MATCH (c:Counter {counterId: $counterId})
SET c.__lock__ = true
REMOVE c.__lock__
WITH c, c.value AS currentValue
// Subsequent computation steps using currentValue.
SET c.value = currentValue + $delta
RETURN c.value AS value;
```

The `__lock__` property is used solely to force Neo4j to acquire a write lock before reading `c.value`. After `REMOVE`, the lock remains held until the end of the transaction. Choose a temporary property name that does not collide with business data and ensure the operation runs inside a single transaction.

This is a low-level technique and should only be used with clear justification and concurrency testing. First, try expressing the update as a Cypher query with a direct dependency or using `@Version`. Do not use a dummy property as a global lock for every request because it can increase contention.

## 8. Optimistic Locking with @Version in Spring Data Neo4j

Neo4j write locks coordinate ongoing write operations. SDN optimistic locking solves a different problem: detecting that an entity was modified by another transaction since the application read it.

Add a `Long` field with `@Version` to the entity:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.neo4j.core.schema.Node;

@Node("InventoryItem")
public class InventoryItem {

    @Id
    private String sku;

    private long quantity;

    @Version
    private Long version;

    protected InventoryItem() {
    }

    public void reserve(long amount) {
        if (amount <= 0 || quantity < amount) {
            throw new IllegalArgumentException("Invalid reservation amount");
        }
        quantity -= amount;
    }
}
```

Corresponding repository:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface InventoryItemRepository
        extends Neo4jRepository<InventoryItem, String> {
}
```

SDN manages the version and automatically increments it upon a successful update. Do not manually assign or modify the `version` field in business code.

Suppose two requests load the entity at `version = 4`:

- Request A saves successfully, and SDN updates the version to `5`.
- Request B still holds the stale entity with version `4`; when saving, SDN detects the version mismatch and throws `OptimisticLockingFailureException`.
- Request B must reload the fresh entity, re-check business conditions, and decide whether the change can still be made.

Example service:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class InventoryService {

    private final InventoryItemRepository items;

    public InventoryService(InventoryItemRepository items) {
        this.items = items;
    }

    @Transactional
    public void reserve(String sku, long amount) {
        InventoryItem item = items.findById(sku)
                .orElseThrow(() -> new IllegalArgumentException("Item not found"));

        item.reserve(amount);
        items.save(item);
    }
}
```

`@Version` fits entities that may be read, edited, and saved by multiple requests. It does not replace database write locks, does not prevent all deadlocks, and does not automatically resolve business conflicts. When a conflict occurs, reload the fresh state and re-evaluate conditions rather than re-saving the stale object.

## 9. Short Transactions and Update Ordering in Services

Place transaction boundaries in the service so the read, validation, and write steps of a use case are managed together:

```java
@Transactional
public void transfer(String fromId, String toId, long amount) {
    if (amount <= 0 || fromId.equals(toId)) {
        throw new IllegalArgumentException("Invalid transfer");
    }

    // Load and validate accounts within the transaction.
    // Perform updates in a unified locking order.
    // Write audit in the same transaction if audit is in the same Neo4j database.
}
```

Design principles:

- Keep transactions wrapped strictly around the database operations requiring atomicity.
- Do not call HTTP services, send emails, wait for user input, or sleep while the transaction holds locks.
- Do not hold transactions open while processing large datasets in Java if processing can be pushed into Cypher or split into batches.
- Update nodes and relationships in a stable order across all related use cases.
- Place condition checks and writes inside the same transaction to reduce the window in which data can change between steps.
- Do not execute parallel write operations that may touch the same nodes if lock ordering across branches is uncontrolled.

`@Transactional` manages transaction boundaries; it does not automatically sort nodes into a safe order and does not automatically retry deadlock errors.

## 10. Retrying Deadlocks and Transient Errors

When Neo4j detects a deadlock, one transaction is rolled back and an error is returned to the application. You can retry the entire use case if the error is transient and the business operation can be safely repeated.

Retry rules:

1. Retry only recoverable transient errors; do not retry validation, constraint, or deterministic business errors.
2. Bound the number of attempts and total retry duration.
3. Add increasing pauses (backoff) between attempts so competing transactions have time to complete.
4. Each attempt must run in a new transaction and re-read necessary data.
5. Design idempotent operations or use an idempotency key so business effects are not recorded twice.
6. Log retry counts, error codes, and business identifiers to investigate frequent deadlocks.

With the Neo4j Java Driver, managed transactions such as `Session.executeWrite(...)` automatically retry certain transient errors according to Driver policy. The callback may be re-executed, so do not place external database side effects like sending emails or calling payment APIs directly inside the callback. If the application uses SDN with `@Transactional`, configure retries at a layer wrapping the transaction so each attempt creates a new transaction; do not assume `@Transactional` retries automatically.

Do not blindly retry a stale entity after `OptimisticLockingFailureException`. First reload the latest version, re-verify balances/quantities, and recompute the business decision.

## 11. Monitoring Locks and Investigating Deadlocks

When the system experiences prolonged lock contention or repeated deadlocks, identify which queries and transactions are holding resources.

List active transactions:

```cypher
SHOW TRANSACTIONS
YIELD transactionId, currentQueryId, currentQuery, elapsedTime, status
RETURN transactionId, currentQueryId, currentQuery, elapsedTime, status;
```

If `currentQueryId` is available, administrators can inspect locks held by the query using an admin procedure:

```cypher
CALL dbms.listActiveLocks($queryId)
YIELD mode, resourceType, resourceId
RETURN mode, resourceType, resourceId;
```

This procedure requires appropriate administrative privileges. Its output helps identify which resources are locked, though you still need to correlate transaction and query logs to understand access ordering.

You can configure `db.lock.acquisition.timeout` so a transaction fails if it cannot acquire a lock within a specified duration, such as `10s`. The default value `0s` disables lock acquisition timeout. A timeout prevents a transaction from waiting too long for a lock, but does not fix the root cause of deadlocks; the application still needs to handle the resulting error.

When investigating, record:

- The deadlock error code and timestamp.
- Competing queries and the set of updated nodes/relationships.
- The order in which nodes are accessed within each transaction.
- Transaction duration and retry count.
- Effects of batch size, concurrency, and `MERGE` statements.

## 12. Common Mistakes

| Mistake | Consequence | How to Fix |
|---|---|---|
| Transactions updating the same nodes in opposite orders | Creates wait cycles and deadlocks | Sort by a stable business key before writing |
| Assuming read-committed holds a snapshot for the whole transaction | Can observe changed values between two reads | Read each property once or use locks/versions when needed |
| Reading a value in Java and writing back later | Risks lost updates | Use direct-dependency Cypher expressions or optimistic locking |
| Using `MERGE` for everything even when data is definitely new | Increases checking work and may acquire locks out of order | Use `CREATE` when semantics allow; keep constraints for uniqueness |
| Unbounded retries | Increases load and prolongs incidents | Bound attempts, add backoff, and monitor errors |
| Retrying the stale entity after a version error | Writes stale data or repeats conflicts | Reload entity, re-check business rules, then retry |
| Holding a transaction while calling external services | Locks are held longer and contention rises | Move side effects outside the transaction or use an outbox |
| Using a dummy property on every write | Increases contention on nodes | Only acquire explicit locks when complex read-modify-write truly requires it |
| Treating lock timeout as a deadlock fix | Transactions simply fail earlier | Fix access ordering and transaction scope |

## 13. Practice Exercises

Create two account nodes:

```cypher
CREATE
  (:Account {accountId: 'A-01', balanceMinor: 100000}),
  (:Account {accountId: 'B-02', balanceMinor: 80000});
```

Complete the following tasks:

1. Write two transfer statements in both directions A → B and B → A; observe why updating two nodes in different orders can create a deadlock when run concurrently.
2. Update the query to determine `first` and `second` by `accountId`, ensuring all transactions update in the same order.
3. Write a query incrementing `Counter.value` using `SET c.value = c.value + $delta` and explain how the direct dependency helps Neo4j acquire a write lock before reading.
4. Split the read and write into two statements, then test the dummy property technique in a single transaction to compare.
5. Add `@Version` to the `InventoryItem` entity, run two concurrent update requests, and observe `OptimisticLockingFailureException`.
6. Design a bounded retry where each attempt reloads the entity and re-checks business conditions.
7. Use `SHOW TRANSACTIONS` and `dbms.listActiveLocks` in a test environment with appropriate privileges to observe locks.

After the exercises, be able to explain the differences between lock contention, deadlock, lost update, and optimistic locking, and explain why consistent update ordering reduces deadlocks.

## Conclusion

Neo4j automatically uses write locks to protect nodes and relationships during writes; locks are held until the transaction ends. Deadlocks arise when transactions hold locks in different orders and form a wait cycle. Update nodes in the same stable order, keep transactions short, prefer Cypher expressions with direct dependencies for atomic increments/decrements, and use `@Version` when stale entity detection is required. When transient errors occur, retry the full transaction within bounds and re-read data on each attempt. Monitor queries, locks, and logs to address root causes of contention instead of only increasing timeouts.

## References

- [Neo4j Operations Manual – Concurrent data access](https://neo4j.com/docs/operations-manual/current/database-internals/concurrent-data-access/)
- [Neo4j Operations Manual – Transaction management](https://neo4j.com/docs/operations-manual/current/database-internals/transaction-management/)
- [Neo4j Java Driver Manual – Transactions](https://neo4j.com/docs/java-manual/current/transactions/)
- [Spring Data Neo4j – Optimistic locking with @Version](https://docs.spring.io/spring-data/neo4j/reference/object-mapping/metadata-based-mapping.html)
