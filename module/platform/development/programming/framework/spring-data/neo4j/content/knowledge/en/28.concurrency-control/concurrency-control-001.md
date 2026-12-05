# Lost Updates When Multiple Transactions Modify a Node or Relationship Concurrently

## Lesson Objectives

After this lesson, you can:

- Explain the lost update phenomenon when multiple transactions concurrently read and then write a node or relationship.
- Distinguish Neo4j's automatic write lock from optimistic locking at the Spring Data Neo4j (SDN) layer.
- Use `@Version` to detect an entity that has been updated by another transaction.
- Write atomic Cypher updates for counters or properties that need concurrent incrementing/decrementing.
- Recognize when explicit write locks are needed, handle deadlocks, and retry transactions.
- Choose an appropriate modeling approach when a relationship has business state that needs independent control.

## 1. What Is a Lost Update?

A lost update occurs when two transactions both read an old value, independently compute a new value, and overwrite each other. Both write operations may complete, yet the final result reflects only one change.

For example, the stock of a product is currently 10. Two concurrent orders each order one item:

| Time | Transaction A | Transaction B |
| --- | --- | --- |
| 1 | Read stock = 10 | |
| 2 | | Read stock = 10 |
| 3 | Compute 10 - 1 = 9 | |
| 4 | | Compute 10 - 1 = 9 |
| 5 | Write stock = 9 | |
| 6 | | Write stock = 9 |
| Result | **Stock = 9** | Should have been 8 |

Both orders may be processed successfully, yet one stock decrement was overwritten. This is a business data bug, even though each individual statement did not report an error.

A similar phenomenon occurs when multiple transactions update:

- View counts or counters on a node.
- Scores, statuses, or participation counts on a relationship.
- Balances, limits, inventory quantities, or reserved quantities.
- Aggregated properties computed from a previously read value.

The common factor is that the written value is computed from a stale read.

## 2. Why Don't Transactions Automatically Prevent Lost Updates?

Neo4j provides ACID transactions. However, the default isolation level is **read committed**. A transaction that reads a node or relationship does not automatically hold a lock preventing another transaction from writing to that object before the first transaction finishes.

Neo4j automatically uses a write lock when modifying data. This lock prevents concurrent write operations from modifying the same record at the exact same time. Even so, a write lock does not automatically fix a value that the application already read and computed beforehand.

For example, a flow where reading and writing are split into two queries:

```cypher
// Read at one point in time
MATCH (p:Product {id: $id})
RETURN p.stock AS stock
```

The application computes `newStock = stock - quantity`, then sends another statement:

```cypher
MATCH (p:Product {id: $id})
SET p.stock = $newStock
```

When the second statement runs, Neo4j acquires a write lock to write the property. However, `$newStock` was computed from the stale read. If another transaction already updated it beforehand, the statement can still overwrite the newer value with the old-based value.

Therefore, you need to distinguish:

- **Neo4j write lock:** serializes modifications to the same node or relationship during the write.
- **SDN optimistic locking:** detects that the saved object is based on a stale version.
- **Atomic update in Cypher:** reads the current value and computes the new value right inside a write expression with a direct dependency.

`@Transactional` defines commit and rollback boundaries. It does not automatically turn every read into a locking operation and does not automatically enable optimistic locking.

## 3. Lost Updates Can Happen on Both Nodes and Relationships

Both nodes and relationships have properties. Neo4j can acquire a write lock at the node or relationship level when a property is added, modified, or deleted.

Example of updating a score on a node:

```cypher
MATCH (p:Person {id: $personId})
SET p.score = $newScore
RETURN p.score AS score
```

Example of updating a score on a relationship:

```cypher
MATCH (p:Person {id: $personId})
      -[r:MEMBER_OF]->
      (d:Department {id: $departmentId})
SET r.score = $newScore
RETURN r.score AS score
```

If `$newScore` is computed from data read in a previous request, two transactions can still overwrite each other's values. A relationship-level write lock only protects the ongoing write operation; it does not verify that the application's input data is still the latest.

In SDN, a relationship with properties is typically mapped using `@RelationshipProperties`. `@RelationshipId` helps SDN identify the relationship when saving the object graph. This is a technical identifier of the relationship, not a version counter to detect all concurrent updates.

## 4. Using @Version to Detect Updates on an Entity

SDN supports optimistic locking via the `@Version` annotation on a `Long` field. SDN automatically increments the version on update and checks the current version during the save operation. Do not manually assign or increment this field in business code.

Example inventory entity:

```java
import org.springframework.data.annotation.Version;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Product")
public class Product {

    @Id
    private String id;

    @Version
    private Long version;

    private long stock;

    protected Product() {
    }

    public Product(String id, long stock) {
        this.id = id;
        this.stock = stock;
    }

    public long getStock() {
        return stock;
    }

    public void decreaseStock(long quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        if (stock < quantity) {
            throw new IllegalStateException("Insufficient stock");
        }
        stock -= quantity;
    }
}
```

Repository:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface ProductRepository
        extends Neo4jRepository<Product, String> {
}
```

Service:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class InventoryService {

    private final ProductRepository productRepository;

    public InventoryService(ProductRepository productRepository) {
        this.productRepository = productRepository;
    }

    @Transactional
    public Product reserve(String productId, long quantity) {
        Product product = productRepository.findById(productId)
            .orElseThrow();

        product.decreaseStock(quantity);

        return productRepository.save(product);
    }
}
```

Suppose two transactions both load a product at version 4:

1. Transaction A reads `stock = 10, version = 4`.
2. Transaction B also reads `stock = 10, version = 4`.
3. A decreases stock to 9 and saves successfully. SDN increments version to 5.
4. B attempts to save the object still carrying version 4.
5. SDN detects that the version in the object no longer matches the current data and throws `OptimisticLockingFailureException`.

Transaction B must re-read the latest data and re-run the business rules. For inventory, the fresh read will see 9 before deciding whether more items can be ordered.

### 4.1. How Is Version Managed?

- Use a `Long` field annotated with `@Version`.
- The initial version value is managed by SDN.
- SDN increments the version when the entity is updated successfully.
- Do not manually modify the version in setters or services.
- If the old version no longer matches, the save operation fails with `OptimisticLockingFailureException`.
- When handling a conflict, load the fresh entity and reapply the business intent to the new state.

`@Version` is also required when an entity uses an application-assigned business ID so that SDN can distinguish between a new entity and an existing entity.

### 4.2. What Scope Does Version Control?

`@Version` protects the save operation of the entity that owns the version field. Do not treat one node's version as an automatic version lock for every node and relationship reachable from that node.

If a relationship has business state updated independently by multiple flows, clearly define the scope that needs control. You can use Cypher for atomic updates directly on the relationship, or model that relationship as a separate node if it needs an independent lifecycle, repository, and version.

## 5. Retrying Properly After OptimisticLockingFailureException

Optimistic locking does not resolve conflicts automatically. It detects stale objects and asks the application to decide how to handle them.

A proper retry workflow:

1. Catch `OptimisticLockingFailureException`.
2. Terminate the failed transaction.
3. Start a new transaction.
4. Re-read the entity to get the current value and version.
5. Re-check business conditions.
6. Apply the change on the new state.
7. Save again; if another conflict occurs, retry within a configured limit.

Do not retry by repeatedly calling `save()` on the same old object, because the object still holds the invalid version. Also do not catch the exception and continue working inside a transaction already marked rollback-only.

Retries should have a finite attempt limit and a short backoff with jitter under high concurrency. Only retry recoverable errors such as optimistic locking or deadlocks; do not retry invalid data errors, constraint violations, or business errors.

If the transaction sends emails, invokes payment services, or publishes messages, avoid repeating side effects on every retry. You can use an outbox or idempotency key to decouple committing data from emitting events to external systems.

## 6. Using Atomic Updates in Cypher

For simple counters or addition/subtraction, you can let Neo4j read the current value and compute the new value within the same `SET` expression.

Example of incrementing a counter:

```cypher
MATCH (c:Counter {id: $id})
SET c.value = coalesce(c.value, 0) + $delta
RETURN c.value AS value
```

Example of incrementing a relationship score:

```cypher
MATCH (p:Person {id: $personId})
      -[r:MEMBER_OF]->
      (d:Department {id: $departmentId})
SET r.score = coalesce(r.score, 0) + $delta
RETURN r.score AS score
```

In these expressions, the right-hand side of `SET` directly reads the property being updated. Neo4j automatically acquires a write lock before reading that value, so concurrent increments are serialized and are not lost like reading in a previous request and writing a new constant.

This is a suitable choice for additive updates, such as incrementing view counts, adding points, or adjusting counters. `coalesce()` handles the case where the property has no value yet.

Do not split the expression into a `WITH c.value AS current` step before computing and writing back if you need to guarantee an atomic update. When the value is read in an earlier statement or no longer has a direct dependency inside the `SET` expression, Neo4j may not acquire a write lock before reading the old value.

### 6.1. Updates with Business Conditions

Complex updates such as reservations, conditional stock deductions, or state transitions need to check both the condition and modify the data within the same protected workflow.

Do not check the condition in one query, then let the application compute the new value and send another write query. Another transaction can change the data between the two steps.

For entities managed by SDN, `@Version` is a clear choice to detect that state has changed. With custom Cypher, you need to design conditions, write expressions, and locks so that the check does not rely on a stale value. Test scenarios where two transactions pass the condition at nearly the same time, not only single sequential requests.

## 7. When Explicit Write Locks Are Needed

There are cases where a calculation depends on multiple steps or multiple properties, preventing Cypher from using a direct dependency in the `SET` expression. In such cases, Neo4j may not automatically acquire a write lock before reading the required properties.

Neo4j documentation describes a workaround to acquire an explicit write lock: write and immediately remove a temporary property on a node or relationship. The write lock remains held until the transaction ends.

Example on a node:

```cypher
MATCH (n:Counter {id: $id})
SET n.__writeLock = true
REMOVE n.__writeLock
WITH n, n.value AS currentValue
// Compute values that depend on currentValue here.
SET n.value = currentValue + $delta
RETURN n.value AS value
```

The same idea can be applied to a relationship by setting and removing a temporary property on the relationship variable.

This approach should be used cautiously:

- Execute within the same transaction.
- Ensure the temporary property is not used by other applications.
- Keep transaction duration short to reduce lock contention.
- Only use it when the update cannot be written as a simple atomic expression.
- Carefully verify every query branch so the temporary property is removed before commit.

This is a locking workaround, not a dedicated Cypher locking syntax. If you can express the update using a direct dependency in `SET`, prefer that approach.

## 8. Controlling Relationship Updates

Neo4j acquires a write lock on a relationship when a relationship property is added, modified, or deleted. This protects the write operation at the relationship level, but the application still needs to avoid sending values computed from a stale read.

For example, `Membership` is a relationship with a `score` property:

```cypher
MATCH (p:Person {id: $personId})
      -[membership:MEMBER_OF]->
      (d:Department {id: $departmentId})
SET membership.score =
    coalesce(membership.score, 0) + $delta
RETURN membership.score AS score
```

Because the update expression depends directly on `membership.score`, Neo4j can acquire a write lock before reading the property to compute the new value.

In an SDN model, a relationship with properties can be mapped using:

```java
@RelationshipProperties
public class Membership {

    @RelationshipId
    private Long relationshipId;

    private long score;

    @TargetNode
    private Department department;
}
```

`@RelationshipId` helps SDN identify the relationship in the object graph. It is not an optimistic version. If multiple transactions independently modify the same relationship, you need to clearly choose a strategy:

- Use custom Cypher with an atomic update expression if the change is additive.
- Keep transactions short and limit the scope of updated relationships.
- If the relationship has complex state, multiple properties requiring concurrency control, and its own lifecycle, consider modeling it as a `Membership` node with `@Id` and `@Version`.
- If locking is needed for multi-step calculations, use an explicit locking mechanism tested in the target Neo4j environment.

When turning a relationship into a node, membership becomes an independent entity. The application can load, version-check, update, and save it as a separate aggregate.

## 9. Lock Contention and Deadlocks

Write locks keep data consistent but also cause transactions to wait if another transaction holds a lock on the same node or relationship. This is lock contention.

A deadlock occurs when two transactions hold different locks and wait for the lock held by the other transaction. For example:

- Transaction A locks node `A`, then waits for node `B`.
- Transaction B locks node `B`, then waits for node `A`.

Neo4j detects deadlocks and aborts one transaction with a transient error, typically with code `Neo.TransientError.Transaction.DeadlockDetected`. The application can retry the entire unit of work in a new transaction.

Several ways to reduce deadlock risk:

- Update multiple nodes or relationships in the same consistent order, such as sorting by ID.
- Keep transactions short and avoid calling external APIs while holding locks.
- Avoid having many threads concurrently write to a hot node if updates can be partitioned or batched.
- Reduce the number of nodes and relationships modified in a single transaction.
- Retry deadlocks with a limit, backoff, and a new transaction.

Do not increase the retry count indefinitely. Deadlocks are often a sign that transactions are updating overlapping resources in inconsistent orders; fix the data access design if the error occurs frequently.

## 10. Choosing a Strategy by Update Type

| Scenario | Suitable Strategy |
| --- | --- |
| Updating multiple fields of a node entity via repository | Use `@Version` to detect stale objects |
| Incrementing or decrementing a counter on a node | Use `SET n.value = n.value + $delta` |
| Incrementing or decrementing a property on a relationship | Use `SET r.value = r.value + $delta` |
| Conditional updates based on multiple read/compute steps | Design transactions and explicit write locks or appropriate optimistic versioning |
| Relationship with its own state and lifecycle | Consider converting to a node entity with `@Version` |
| Two transactions modifying multiple nodes in different orders | Standardize lock and update ordering |
| Encountering optimistic locking or deadlock | Re-read data and retry a brand new transaction within limits |

No single mechanism fits every type of update. `@Version` suits entities whose state is read, modified, and saved as a unit. Atomic Cypher expressions suit additive updates. Explicit write locks are for cases requiring multi-step reads under the protection of the same lock.

## 11. Troubleshooting Workflow When Suspecting Lost Updates

When metrics or relationship properties do not match the number of successful requests, inspect in the following order:

1. Identify which transactions concurrently modify the same node or relationship.
2. Check whether the application reads a value and computes the new value outside Cypher.
3. Check whether `SET` clauses have a direct dependency on the property being updated.
4. If using SDN `save()`, verify that the entity has `@Version` and that all write flows use the same version mechanism.
5. Check whether custom Cypher bypasses the version or overwrites properties managed by another flow.
6. Read logs to distinguish `OptimisticLockingFailureException`, lock wait, and deadlock.
7. Check whether transactions are retried using fresh data and a new transaction.
8. Create a concurrency test with two or more transactions updating the same value simultaneously, then verify the final result.

Concurrency tests must create situations where transactions read at nearly the same time. Running sequential requests one by one does not prove the system handles lost updates properly.

## 12. Common Mistakes

| Mistake | Consequence | How to Fix |
| --- | --- | --- |
| Reading a property, computing in Java, then writing a fixed value | Overwrites another transaction's update | Use `@Version` or an atomic Cypher expression |
| Assuming `@Transactional` automatically prevents lost updates | Transactions can still read stale data under read committed | Choose optimistic locking or atomic update |
| Manually incrementing the `@Version` field | Breaks SDN-managed versioning | Let SDN increment the version automatically |
| Retrying with the same old object after optimistic lock failure | Version remains stale, conflicts continue | Reload the entity in a new transaction and reapply business logic |
| Thinking `@RelationshipId` is a version | Cannot detect stale relationship updates | Distinguish relationship identity from version |
| Using a node's version as a lock for the entire graph | Does not protect every independent relationship | Define aggregate and version boundaries |
| Using multi-step computations after reading a property without locking | Updates may be lost | Use an atomic expression or explicit write lock |
| Holding transactions open for a long time with write locks | Increases lock contention and deadlock risk | Shorten transactions |
| Retrying every kind of error | Repeats unrecoverable data or business errors | Only retry appropriate transient errors with a limit |
| Updating multiple nodes in random order | Increases deadlock risk | Sort update order consistently |

## 13. Self-Check Questions

1. How does a lost update occur when two transactions concurrently decrement inventory?
2. Why doesn't Neo4j's write lock automatically fix a value already read and computed by the application beforehand?
3. What is Neo4j's default isolation level?
4. What scenario does `@Version` help SDN detect?
5. When encountering `OptimisticLockingFailureException`, why must you reload the entity?
6. Why shouldn't you manually increment the version field in a service?
7. What makes `SET n.counter = n.counter + 1` safer than reading and then writing a value computed in Java?
8. Where does Neo4j acquire a write lock when updating a relationship property?
9. How does `@RelationshipId` differ from `@Version`?
10. When should a relationship with complex state be converted into a node entity?
11. When does a deadlock happen and why must a retry start a new transaction?
12. Why do concurrency tests need to run transactions truly concurrently?

## References

- [Spring Data Neo4j 8.1 – Optimistic locking with @Version](https://docs.spring.io/spring-data/neo4j/reference/object-mapping/metadata-based-mapping.html#mapping-annotations.optimistic-locking)
- [Neo4j Operations Manual – Concurrent data access and lost updates](https://neo4j.com/docs/operations-manual/current/database-internals/concurrent-data-access/)
- [Neo4j Operations Manual – Transaction management](https://neo4j.com/docs/operations-manual/current/database-internals/transaction-management/)

## Conclusion

Lost updates typically occur when multiple transactions read an old state and write back values computed from that state. Neo4j has write locks to protect modifications to nodes and relationships, but the read committed isolation level does not automatically prevent all overwrites caused by previously read data.

In Spring Data Neo4j, use `@Version` to detect entities saved with a stale version and re-read before retrying. For simple additive operations, use Cypher expressions with a direct dependency such as `SET n.value = n.value + $delta` so Neo4j locks before reading the value to update. For relationships, apply the same principle to relationship properties; if independent and complex state control is needed, consider modeling the relationship as a node entity.

Keep transactions short, update multiple resources in a consistent order, and perform bounded retries in a new transaction. Properly combining optimistic locking, atomic updates, and write lock management helps your application avoid lost updates when multiple requests modify graph data concurrently.
