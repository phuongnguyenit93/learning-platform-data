# Atomic Updates with Cypher Instead of Uncontrolled Read–Modify–Write

When multiple requests update the same node concurrently, reading the entity into Java, modifying the value in memory, and saving it back can lose another request's change. This is a *lost update* bug. For simple updates such as incrementing a counter or adding to a balance, let Cypher read and modify the property in the same `SET` expression. Neo4j can automatically acquire a write lock before reading the property being updated, serializing concurrent increments so they do not overwrite each other's results.

In the `SPRING_DATA_NEO4J` module, this lesson connects the node entity and relationship model with repositories, Cypher queries, and transactions to control concurrent graph updates. Atomic updates in Cypher suit operations that compute directly from the current value in the graph. When business logic needs to read multiple properties, check complex conditions, or modify entities via repositories, you can use explicit locking or optimistic locking with `@Version`. The key is recognizing which cases are automatically protected by Cypher and which cases can still operate on stale data.

## 1. The Read–Modify–Write Problem Under Multiple Requests

Suppose an account has `balanceMinor = 10000`. Two requests both want to add `500`:

1. Transaction A reads balance `10000`.
2. Transaction B also reads balance `10000`.
3. A adds `500` in Java and saves `10500`.
4. B adds `500` to the value read earlier and also saves `10500`.

The final result is `10500`, whereas the correct result should be `11000`. B's addition overwrote A's change.

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant DB as Neo4j
    A->>DB: Read balance = 10000
    B->>DB: Read balance = 10000
    A->>A: Compute 10000 + 500
    B->>B: Compute 10000 + 500
    A->>DB: Write balance = 10500
    B->>DB: Write balance = 10500
    Note over DB: Lost update: 500 is lost
```

Error-prone code:

```java
@Transactional
public void deposit(String accountId, long amountMinor) {
    Account account = accountRepository.findById(accountId)
        .orElseThrow(() -> new AccountNotFoundException(accountId));

    account.setBalanceMinor(account.getBalanceMinor() + amountMinor);
    accountRepository.save(account);
}
```

`@Transactional` ensures operations in the same transaction commit or roll back together. However, Neo4j's default transaction uses `READ_COMMITTED` isolation; reading a node does not prevent another transaction from updating that node before the current transaction writes. Therefore, simply adding `@Transactional` does not automatically fix the lost update bug in the read–modify–write flow above.

## 2. Direct Updates with a Single SET Expression

For balance increments, write the read of the current value and the delta addition in the same Cypher statement:

```cypher
MATCH (a:Account {id: $accountId})
SET a.balanceMinor = a.balanceMinor + $delta
RETURN a.balanceMinor AS balanceMinor;
```

The key lies on the right-hand side of `SET`: the expression `a.balanceMinor + $delta` directly depends on the property being updated. In this case, Cypher automatically acquires a write lock on node `a` before reading `a.balanceMinor`. The lock is held until the transaction ends. Another transaction wanting to update the same node must wait, then read the latest value and perform the next addition.

The `balanceMinor` property must be initialized to a numeric value before using addition. If the property does not exist yet, arithmetic expressions can evaluate to `null`; setting `null` in Cypher removes the property instead of producing the desired balance. Initialize the value when creating the account and validate the delta according to domain rules.

With two requests adding `500`, the updates execute sequentially:

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant DB as Neo4j
    A->>DB: MATCH Account
    A->>DB: Lock node, read 10000, SET 10500
    B->>DB: MATCH Account, wait for write lock
    A->>DB: Commit, release lock
    B->>DB: Acquire lock, read 10500, SET 11000
    B->>DB: Commit, release lock
    Note over DB: Final result = 11000
```

There is no need to load `Account` into Java just to add a value. Neo4j performs the calculation on the current value inside the write transaction.

### Calling Cypher via Neo4jClient

`Neo4jClient` lets you bind parameters and retrieve the post-update value:

```java
import java.util.Optional;

import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Service;

@Service
public class AccountBalanceService {

    private final Neo4jClient neo4jClient;

    public AccountBalanceService(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    public Optional<Long> addFunds(String accountId, long delta) {
        return neo4jClient.query("""
                MATCH (a:Account {id: $accountId})
                SET a.balanceMinor = a.balanceMinor + $delta
                RETURN a.balanceMinor AS balanceMinor
                """)
            .bind(accountId).to("accountId")
            .bind(delta).to("delta")
            .fetchAs(Long.class)
            .mappedBy((typeSystem, record) ->
                record.get("balanceMinor").asLong()
            )
            .one();
    }
}
```

If `MATCH` does not find the account, the query returns no records and the method returns `Optional.empty()`. If found, the returned value is the updated balance. The `$delta` parameter is bound separately rather than concatenating input strings into Cypher.

This snippet only illustrates a single write operation. If it is part of a use case with multiple changes that must commit together, place the transaction on the service:

```java
@Transactional
public void placeOrder(PlaceOrderCommand command) {
    // Update balance/inventory and write related nodes and relationships.
    // Data operations participate in the same Spring-managed transaction.
}
```

## 3. Why Should You Not Separate the Old Value Using WITH?

An automatic write lock is only acquired before reading the property when the right-hand side of `SET` has a direct dependency on the property being updated. If you read the property in an earlier clause, store it in a variable, and then use that variable to write, Cypher no longer sees a direct dependency in the `SET` expression.

Example with lost update risk:

```cypher
MATCH (a:Account {id: $accountId})
WITH a, a.balanceMinor AS oldBalance
SET a.balanceMinor = oldBalance + $delta
RETURN a.balanceMinor AS balanceMinor;
```

`oldBalance` is read before the write lock is acquired. Two transactions can both read the same value, then sequentially write results computed from that stale value. The fact that the final `SET` acquires a lock to write the node does not make the earlier read any fresher.

Comparing the two approaches:

| Style | Value Used for Calculation | Write Lock Before Reading Property? | Lost Update Risk |
|---|---|---|---|
| `SET a.balanceMinor = a.balanceMinor + $delta` | Current property inside the `SET` expression | Yes, due to direct dependency | Avoids lost updates for this increment |
| `WITH a.balanceMinor AS oldBalance ... SET a.balanceMinor = oldBalance + $delta` | Previously materialized value | Not automatically via this dependency | Yes |
| Read entity into Java then `save()` | Previously read entity snapshot | No lock guaranteed before read | Yes, without another concurrency mechanism |

Practical rule: keep the read of the property being updated right inside the write expression if you want to leverage Cypher's automatic locking mechanism.

## 4. Updating Multiple Properties Dependent on Current Values

Cypher can also use a map literal when the property on the right-hand side directly depends on the property being updated:

```cypher
MATCH (a:Account {id: $accountId})
SET a += {
    balanceMinor: a.balanceMinor + $delta,
    updatedAt: datetime()
}
RETURN a.balanceMinor AS balanceMinor, a.updatedAt AS updatedAt;
```

For `balanceMinor`, the property-reading expression sits directly inside the `SET` map literal, so Neo4j acquires a write lock before reading that property. `updatedAt` is set in the same statement. Remember that `SET a += {...}` only updates the keys in the map; other properties on the node are not deleted.

If an expression depends on a result computed in an earlier `WITH`, do not assume it is protected like a direct expression. For multi-step logic, use an explicit locking strategy or appropriate optimistic locking.

## 5. Conditional Updates: Checking Stock Before Deducting

A common scenario is deducting item quantities when placing a reservation. The business rule is never to let stock drop below zero.

An obvious-looking way that is not safe enough under contention is:

```cypher
MATCH (p:Product {id: $productId})
WHERE p.stock >= $quantity
SET p.stock = p.stock - $quantity
RETURN p.stock AS remainingStock;
```

The `WHERE` condition can be evaluated before the `SET` operation acquires a write lock. Two transactions can both pass the condition based on a stale stock value. Therefore, do not rely on this `WHERE`-then-`SET` pair alone as an atomic guarantee for the non-negative rule.

### Acquiring a Lock Before Checking Complex Conditions

Neo4j does not provide a general `SELECT ... FOR UPDATE` Cypher syntax. Neo4j documentation describes a way to acquire an explicit write lock: write and immediately remove a temporary property on the node. The lock is held until the transaction ends, even though the temporary property has been removed.

```cypher
MATCH (p:Product {id: $productId})
SET p._lock = true
REMOVE p._lock
WITH p, p.stock AS currentStock
WHERE currentStock >= $quantity
SET p.stock = currentStock - $quantity
RETURN currentStock AS previousStock,
       p.stock AS remainingStock;
```

The sequence here is intentional:

1. `MATCH` finds the target product.
2. `SET p._lock` acquires a write lock on the node; `REMOVE` cleans up the temporary property right afterward.
3. The lock remains held until the end of the transaction.
4. `WITH` reads `p.stock` after the lock is already held.
5. `WHERE` checks the quantity against the value read while no other transaction can update that node.
6. If stock is sufficient, `SET` deducts the stock and returns the before/after quantities. If insufficient, the query returns no records and deducts nothing.

Example calling from `Neo4jClient`:

```java
public record StockChange(long previousStock, long remainingStock) {
}
```

```java
import java.util.Optional;

import org.springframework.data.neo4j.core.Neo4jClient;

// Method inside a service with Neo4jClient injected.
Optional<StockChange> reserveStock(String productId, long quantity) {
    if (quantity <= 0) {
        throw new IllegalArgumentException("Quantity must be positive");
    }

    return neo4jClient.query("""
            MATCH (p:Product {id: $productId})
            SET p._lock = true
            REMOVE p._lock
            WITH p, p.stock AS currentStock
            WHERE currentStock >= $quantity
            SET p.stock = currentStock - $quantity
            RETURN currentStock AS previousStock,
                   p.stock AS remainingStock
            """)
        .bind(productId).to("productId")
        .bind(quantity).to("quantity")
        .fetchAs(StockChange.class)
        .mappedBy((typeSystem, record) -> new StockChange(
            record.get("previousStock").asLong(),
            record.get("remainingStock").asLong()
        ))
        .one();
}
```

An `Optional.empty()` result can mean either the product was not found or stock was insufficient; if business logic needs to distinguish the two cases, query/represent the state explicitly within the same locking strategy. Do not re-read stock outside the transaction and use that result to decide whether to write.

The `_lock` property is only an example of a temporary property. Choose a standardized name that is guaranteed not to collide with business properties. This technique incurs extra write operations and increases lock contention; use it only when the logic cannot be expressed as an update with a direct dependency.

## 6. When to Use @Version Instead of Direct Cypher Updates

Not every change is a simple addition. If business logic must load an entity, check multiple rules in Java, update several fields, and save through a repository, Spring Data Neo4j supports optimistic locking via `@Version` on a `Long` field.

```java
import org.springframework.data.annotation.Version;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Account")
public class Account {

    @Id
    private String id;

    private long balanceMinor;

    @Version
    private Long version;

    protected Account() {
    }

    public void deposit(long amountMinor) {
        this.balanceMinor += amountMinor;
    }
}
```

Spring Data Neo4j automatically manages and increments `version` upon updates. If two transactions load the entity at version `x`, the first transaction saves successfully and increments the version to `x + 1`. The remaining transaction holding the stale version fails with `OptimisticLockingFailureException` instead of silently overwriting the newer data.

```java
import org.springframework.transaction.annotation.Transactional;

// Method inside a service with AccountRepository injected.
@Transactional
public void depositWithVersion(String accountId, long amountMinor) {
    Account account = accountRepository.findById(accountId)
        .orElseThrow(() -> new AccountNotFoundException(accountId));

    account.deposit(amountMinor);
    accountRepository.save(account);
}
```

When encountering an optimistic locking failure, reload the entity with the new version and re-evaluate business rules before retrying. Do not repeat the save operation with the same stale snapshot because that version is still outdated.

`@Version` is suitable when you want conflict detection on entities managed through Spring Data Neo4j. It does not automatically protect arbitrary hand-written Cypher statements. If mixing custom Cypher and repositories on the same entity, ensure the Cypher statements also maintain the version under a consistent convention, or choose a single write path.

## 7. A Single Atomic Statement vs. a Multi-Step Transaction

Each Cypher statement executes inside a Neo4j transaction; without an explicit outer transaction, the driver may execute the query in an auto-commit transaction. Using a single statement to update a property depending on its current value keeps that calculation within the same write operation.

If a use case consists of multiple statements, such as:

- Deducting product inventory.
- Creating an `Order` node.
- Creating a `CONTAINS` relationship.
- Recording a payment event.

then an outer transaction is required so all steps commit or roll back together. In Spring, you can place `@Transactional` on the service and execute `Neo4jClient` or repository calls under the same transaction manager.

```java
import org.springframework.transaction.annotation.Transactional;

// Method inside an order-orchestrating service.
@Transactional
public void placeOrder(PlaceOrderCommand command) {
    // 1. Update inventory using a locking query with condition checks.
    // 2. Create Order and relationship to Product.
    // 3. Return result after operations in the transaction complete.
}
```

Do not confuse the two concepts:

| Concept | Guarantee |
|---|---|
| Atomic property update | A property update based on its current value is not lost due to two transactions reading and overwriting each other |
| Transaction | Groups multiple data operations into one commit/rollback unit |
| `@Version` | Detects that an entity changed since it was read |
| Explicit write lock | Prevents other transactions from writing to a node/relationship while executing multi-step logic |

A `SET n.counter = n.counter + 1` statement does not automatically turn other service operations into a larger business transaction. Conversely, a multi-statement transaction does not automatically eliminate lost updates if read–modify–write logic lacks an appropriate concurrency mechanism.

## 8. Lock Contention and Deadlocks

Write locks protect consistency but can make transactions wait when many requests update the same node. This is lock contention. For high-frequency counters or accounts, that node can become a hotspot and limit write throughput.

A deadlock can happen when two transactions hold different locks and wait for locks held by the other transaction. For example, transaction A updates node X then Y, while transaction B updates Y then X.

Some ways to reduce risk:

1. Update multiple nodes in a stable order, such as sorting by ID before writing.
2. Keep transactions short and avoid network waits or external service calls while holding locks.
3. Update only the necessary nodes and relationships.
4. Limit having many requests write to the same node if the domain allows partitioning or sharding counters.
5. For deadlock or transient errors, perform only bounded retries and re-execute the entire transaction safely.

If retrying a credit operation after a client disconnects and does not know whether the transaction committed, there is a risk of crediting twice. For non-idempotent operations, attach an idempotency key or unique transaction identifier so a request is recognized and processed exactly once according to application rules.

## 9. Common Mistakes

| Symptom | Cause | How to Fix |
|---|---|---|
| Counter increments fall short after multiple requests | Reading property into Java and writing a value computed from a stale snapshot | Use `SET n.counter = n.counter + $delta` |
| Already using `@Transactional` but lost updates still occur | READ_COMMITTED does not prevent other transactions from writing after a read | Use atomic Cypher, explicit locks, or `@Version` |
| Cypher with `WITH n.value AS oldValue` then `SET` still loses updates | Property was read before the write lock was acquired | Keep a direct dependency inside `SET` or acquire an explicit lock before reading |
| Negative stock despite `WHERE stock >= quantity` | Condition was evaluated before the write operation acquired a lock | Acquire a lock before reading and checking, or design a protected update with a direct dependency |
| `Optional.empty()` after update | `MATCH` did not find the node or the condition was not satisfied | Distinguish both cases if business logic requires separate messages |
| `OptimisticLockingFailureException` | Entity was saved with a stale version | Reload the entity, re-evaluate business logic, and perform bounded retries |
| Custom Cypher bypasses version control | Write query does not maintain `@Version` | Synchronize versioning or avoid mixing two write paths on the same entity |
| Deadlock when updating multiple nodes | Transactions acquire locks in different orders | Sort operations in a stable order and retry transient failures |
| Request retry credits balance twice | Client does not know whether the previous write committed | Use an idempotency key or unique transaction identifier |

## 10. Self-Check

1. How does a lost update happen when two requests both read a value and write back computed results?
2. Why doesn't `@Transactional` automatically prevent lost updates under `READ_COMMITTED` isolation?
3. Why can `SET a.balanceMinor = a.balanceMinor + $delta` acquire a write lock before reading the property?
4. What changes when moving `a.balanceMinor` into an `oldBalance` variable via `WITH` before `SET`?
5. Why might checking stock in `WHERE` and then `SET` not be safe enough under concurrent requests?
6. How does the temporary property technique help acquire a write lock before reading?
7. How does `@Version` detect conflicts and what must the application do after `OptimisticLockingFailureException`?
8. Why does retrying an addition after losing a connection require an idempotency key?

For simple updates based on the current value, let Cypher perform the read and write in the same `SET` expression with a direct dependency. When logic requires multiple steps, acquire a lock before reading or use `@Version` optimistic locking for entity workflows. Place transactions along business boundaries, keep transactions short, and design retries and idempotency so graph updates remain accurate under concurrent requests.

## References

- [Neo4j Operations Manual — Concurrent data access, lost updates and locks](https://neo4j.com/docs/operations-manual/current/database-internals/concurrent-data-access/)
- [Spring Data Neo4j — Optimistic locking with `@Version`](https://docs.spring.io/spring-data/neo4j/reference/object-mapping/metadata-based-mapping.html)
- [Spring Data Neo4j — Transaction management](https://docs.spring.io/spring-data/neo4j/reference/transactions.html)
