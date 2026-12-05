# MERGE, Uniqueness Constraints, and Concurrent Write Requirements

## Lesson Objectives

In an application using Spring Data Neo4j (SDN), multiple requests can concurrently create or update a node. For example, two requests register the same account, two workers import the same customer from an external data source, or multiple transactions update inventory counts concurrently. If you only check data before writing, concurrent transactions can both observe the non-existent state and create duplicate data.

Cypher provides `MERGE` to match a pattern or create it if it does not exist. However, `MERGE` does not replace data constraints and concurrency control mechanisms. To guarantee an identifier appears only once, combine the right `MERGE` pattern with a uniqueness constraint. For operations updating the same node, you also need to understand locks, lost updates, optimistic locking, and deadlocks.

This lesson covers how to design identity keys, create constraints, write safe `MERGE` queries, handle concurrent transactions, and test contention scenarios in an SDN application.

## 1. Why Does MERGE Need a Uniqueness Constraint?

`MERGE` combines the behavior of `MATCH` and `CREATE`:

- If the exact pattern already exists, `MERGE` matches that pattern and binds it to the variable.
- If the pattern does not exist, `MERGE` creates the pattern and binds it to the variable.
- `ON CREATE` and `ON MATCH` allow different updates depending on whether the pattern matched or was newly created.

For example, finding or creating a customer by email:

```cypher
MERGE (c:Customer {email: $email})
RETURN c
```

When run sequentially, the first call may create the node; the next call with the same email finds the existing node. However, under concurrent load, two transactions can check while the node does not exist yet. Without a uniqueness constraint, both can create two nodes with the same email.

Therefore, distinguish the two requirements:

- `MERGE` describes how to match or create a pattern.
- A uniqueness constraint forces the database to reject data violating uniqueness rules, even when multiple transactions write at the same time.

Neo4j recommends creating constraints on identifying properties before using `MERGE` for data that must be unique. Constraints both protect integrity and are backed by indexes to speed up lookups during merges.

## 2. Identifying Stable Identity Properties

Do not place every property of an entity into the `MERGE` pattern. The pattern should contain the properties that define the node's business identity and do not change during its lifecycle.

For example, a customer is identified by email within a tenant scope:

```cypher
MERGE (c:Customer {
    tenantId: $tenantId,
    email: $email
})
ON CREATE SET c.createdAt = datetime()
SET c.name = $name,
    c.updatedAt = datetime()
RETURN c
```

In this example:

- `tenantId` and `email` define the customer's identity.
- `name` is mutable data, so it is updated via `SET`.
- `createdAt` is set only when the node is created.
- `updatedAt` is updated whenever the query runs.

If `name` is placed in the pattern:

```cypher
MERGE (c:Customer {
    tenantId: $tenantId,
    email: $email,
    name: $name
})
RETURN c
```

when the name changes, the pattern no longer matches the old node. Neo4j can create another node instead of updating the existing customer. This is a common identity modeling mistake.

Practical rules:

1. Choose the property or combination of properties representing business identity.
2. Ensure identifying values are provided and non-null.
3. Create the corresponding uniqueness constraint.
4. Put only the identifying properties in the `MERGE` pattern.
5. Put mutable properties in `ON CREATE`, `ON MATCH`, or `SET`.

In an SDN entity, `@Id` defines the identity used by mapping, but you should not assume this annotation automatically creates a uniqueness constraint in Neo4j. Constraints are database schema rules; deploy them via migrations or schema management Cypher commands. If using an application-assigned ID as the merge key, create a constraint for that ID property.

`MERGE` does not allow `null` property values in a pattern. If `email` or `tenantId` may be missing, validate inputs before running the query and define a clear identity policy for that case.

## 3. Creating Uniqueness Constraints for Nodes

For an email unique across the entire `Customer` label, create a constraint:

```cypher
CREATE CONSTRAINT customer_email_unique IF NOT EXISTS
FOR (c:Customer)
REQUIRE c.email IS UNIQUE;
```

In a multi-tenant system, an email may appear in two different tenants but must not duplicate within the same tenant. In that case, use a composite uniqueness constraint:

```cypher
CREATE CONSTRAINT customer_tenant_email_unique IF NOT EXISTS
FOR (c:Customer)
REQUIRE (c.tenantId, c.email) IS UNIQUE;
```

A composite constraint ensures the combination `tenantId + email` is unique among nodes with label `Customer`. The same email in two different tenants can still exist.

You can inspect created constraints:

```cypher
SHOW CONSTRAINTS;
```

Constraint creation statements are typically managed through migrations or schema deployment pipelines. Do not let each business request create constraints at runtime.

### Uniqueness Constraints Do Not Automatically Enforce Property Existence

A property uniqueness constraint guarantees no duplicate values when the property is present, but it does not require every node with that label to have the property. A node missing a property in the constraint set may fall outside the uniqueness guarantee.

If you need both property existence and uniqueness, consider a key constraint when your Neo4j edition and version support it. Key constraints are an Enterprise feature; property existence constraints also depend on edition. If the appropriate constraint type is unavailable, enforce required fields via application validation and check data in import pipelines.

Example node key constraint:

```cypher
CREATE CONSTRAINT customer_external_id_key IF NOT EXISTS
FOR (c:Customer)
REQUIRE c.externalId IS NODE KEY;
```

Before using this syntax, verify that your Neo4j edition supports node key constraints. For many systems, a property uniqueness constraint combined with input validation already meets requirements.

### Handling Duplicate Data Before Creating Constraints

If the graph already contains duplicate data, creating a uniqueness constraint will fail. Detect duplicate groups first:

```cypher
MATCH (c:Customer)
WHERE c.tenantId IS NOT NULL
  AND c.email IS NOT NULL
WITH c.tenantId AS tenantId,
     c.email AS email,
     count(*) AS occurrences
WHERE occurrences > 1
RETURN tenantId, email, occurrences
ORDER BY occurrences DESC;
```

After detection, decide which node to keep, which relationships to merge, and which data to migrate. Do not mechanically delete duplicate nodes because those nodes may hold different relationships.

Creating a constraint is a schema operation that may scan existing data and take time. Run migrations during an appropriate deployment window and verify the result afterward.

## 4. MERGE with Uniqueness Constraints Under Concurrent Requests

Suppose two requests concurrently register a customer with `tenantId = T-01` and `email = an@example.com`.

```mermaid
sequenceDiagram
    participant A as Transaction A
    participant B as Transaction B
    participant DB as Neo4j
    A->>DB: MERGE Customer(T-01, an@example.com)
    B->>DB: MERGE Customer(T-01, an@example.com)
    DB->>DB: Enforce composite uniqueness
    DB-->>A: Bind/create one Customer
    DB-->>B: Match same Customer or report conflict
```

When a composite uniqueness constraint exists, Neo4j protects the identity combination against creating two duplicate nodes. The database coordinates competing operations using the constraint/index; a transaction may have to wait or receive a conflict error depending on the situation and commit state.

The key point is that the application must not assume both requests always receive the exact same result immediately. Handle the outcome or error per your business contract: re-read the node by its unique key if needed, or retry the transaction when the error is confirmed transient and safe to retry.

Without a constraint, `MERGE` alone is not enough to guarantee node uniqueness under concurrent writes. That is why identity must be protected directly at the database level rather than only checking in the service.

## 5. Writing MERGE with ON CREATE and ON MATCH

A common upsert pattern:

```cypher
MERGE (c:Customer {
    tenantId: $tenantId,
    email: $email
})
ON CREATE SET
    c.createdAt = datetime(),
    c.registrationSource = $source
ON MATCH SET
    c.lastSeenAt = datetime()
SET
    c.name = $name,
    c.updatedAt = datetime()
RETURN c
```

Meaning:

- `ON CREATE SET` runs only when a new node is created.
- `ON MATCH SET` runs only when the pattern already matched.
- `SET` after both branches runs for both new and existing nodes.

Do not place mutable properties in the identity pattern. If they need updating, use `SET` after `MERGE` or the `ON MATCH` branch.

Also distinguish the idempotency of node creation from the idempotency of the overall business operation. `MERGE` with a constraint avoids creating duplicate nodes, yet `ON MATCH SET c.lastSeenAt = datetime()` still mutates data on every retry. If business logic requires an operation that can rerun without repeated side effects, design updates and accompanying events with a dedicated idempotency key.

## 6. MERGE on a Full Pattern and the Risk of Unintended Nodes

When using `MERGE` on a pattern containing multiple nodes and relationships, Neo4j matches or creates the entire pattern. It does not automatically combine an existing partial pattern with the missing parts in the way a writer might expect.

Example:

```cypher
MERGE (c:Customer {email: $email})
      -[:PLACED]->
      (o:Order {externalId: $orderId})
RETURN c, o
```

If the Customer node already exists but Order does not exist yet, the entire pattern fails to match, so `MERGE` may attempt to create a whole new pattern. When a uniqueness constraint already exists on email, the new Customer part conflicts with the existing node and the query can fail instead of attaching the existing node to the pattern. To control each entity explicitly, split into separate steps:

```cypher
MERGE (c:Customer {email: $email})
MERGE (o:Order {externalId: $orderId})
MERGE (c)-[:PLACED]->(o)
RETURN c, o
```

Each node has its own identity key and requires a corresponding uniqueness constraint. The relationship is merged after both endpoints have been bound.

Splitting this way makes the query clearer and avoids using another node's properties as part of pattern identity. If multiple transactions touch multiple nodes concurrently, standardize processing order to reduce deadlock likelihood.

## 7. MERGE a Relationship Between Two Already MATCHed Nodes

There is an important distinction between merging nodes and merging relationships.

For nodes, use a uniqueness constraint on identifying properties to protect against concurrent creation.

For a relationship between two previously matched and bound endpoints, Neo4j has a dedicated locking mechanism for `MERGE`. Example:

```cypher
MATCH (c:Customer {externalId: $customerId})
MATCH (g:Group {externalId: $groupId})
MERGE (c)-[r:MEMBER_OF]->(g)
ON CREATE SET r.createdAt = datetime()
RETURN r
```

In this case, both endpoints `c` and `g` are MATCHed before merging the relationship. When the relationship does not exist yet, Neo4j acquires exclusive locks on both endpoint nodes and re-checks the pattern to handle race conditions. That mechanism serializes concurrent relationship merges between the same two endpoints.

This is specific behavior for the relationship `MERGE` pattern with two bound endpoints. Do not generalize that every complex `MERGE` pattern automatically guarantees uniqueness of all inner nodes.

Cypher does not have a general constraint limiting a single relationship per endpoint pair and type. If the domain needs an individual identifier per relationship, you can assign an ID property to the relationship and create a uniqueness constraint on that property if your Neo4j version supports relationship uniqueness constraints:

```cypher
CREATE CONSTRAINT membership_link_id_unique IF NOT EXISTS
FOR ()-[r:MEMBER_OF]-()
REQUIRE r.linkId IS UNIQUE;
```

This constraint guarantees `linkId` is unique among `MEMBER_OF` relationships; it does not by itself express uniqueness per source/target node pair unless an ID represents that pair. If the same two nodes are allowed to have multiple `MEMBER_OF` relationships with distinct meanings, explicitly model each relationship type and its identity.

If the graph already has duplicate relationships, `MERGE` does not automatically delete or consolidate those duplicates. Existing data must be inspected and cleaned separately.

## 8. Uniqueness Constraints Do Not Replace Lost Update Control

Constraints prevent data from violating uniqueness rules. They do not resolve all conflicts when multiple transactions concurrently update properties on an existing node.

For example, current stock is 10. Two requests both read 10, each subtracts 3, and both write back 7. If both write based on the previously read value, the final result can be 7 instead of 4. This is a lost update.

For a direct arithmetic update on the same property, Cypher can acquire a write lock before reading the right-hand side value of the assignment:

```cypher
MATCH (i:Inventory {sku: $sku})
SET i.reserved = i.reserved + $quantity
RETURN i.reserved AS reserved
```

The expression `i.reserved + $quantity` directly depends on the property being updated, allowing Neo4j to apply locking to avoid lost updates for this kind of update.

Conversely, if the query reads the property in an earlier clause into a variable and writes later, automatic locking may not be acquired before the read. In that case, redesign the operation or use an appropriate locking/optimistic locking mechanism.

Do not replace an atomic update with a "read entity into Java, compute new value, then save" flow when multiple requests can update the same record. Clearly define the invariant to preserve and choose an appropriate update method.

## 9. Optimistic Locking with @Version in SDN

Spring Data Neo4j supports optimistic locking via `@Version`. This is useful when the application reads an entity, processes in Java, and saves back, while wanting to detect if another transaction updated the entity in the meantime.

```java
import org.springframework.data.annotation.Version;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Inventory")
public class Inventory {

    @Id
    private String sku;

    @Version
    private Long version;

    private long available;

    // Constructor, getters, and setters omitted.
}
```

SDN manages the version when saving the entity. If two transactions read the same version, the transaction that saves first updates the version. When the other transaction tries to save a stale entity copy, SDN detects that the version no longer matches and reports an optimistic locking error, typically represented by `OptimisticLockingFailureException`.

The application can handle this by re-reading the latest entity, recomputing the change, and retrying if business rules permit. Do not automatically overwrite the newer version with stale data, as that defeats the purpose of optimistic locking.

Distinguish:

| Mechanism | What Does It Protect? |
|---|---|
| Uniqueness constraint | Disallows two nodes/relationships with the same identifying property within constraint scope |
| `MERGE` | Matches or creates a pattern; combined with constraints to protect node identity under concurrent writes |
| `@Version` | Detects that an entity changed since it was read before SDN saves |
| Transaction | Groups operations into a commit/rollback unit |
| Lock | Coordinates competing write operations on the same data |

`@Version` applies to the SDN-managed entity persistence flow. Custom Cypher writing directly to entities is not automatically protected the same way; if a custom query needs optimistic locking, include the expected version in the condition and increment the version in the same statement.

Illustrative example for custom Cypher:

```cypher
MATCH (i:Inventory {sku: $sku})
WHERE i.version = $expectedVersion
SET i.available = $available,
    i.version = i.version + 1
RETURN i
```

If no record is returned, the service needs to distinguish between a missing entity and a changed version, typically via a verification read or a consistent error rule.

## 10. Transactions in an SDN Application

`@Transactional` on a service lets repository or `Neo4jClient` operations participate in the same Neo4j transaction when using the right transaction manager.

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CustomerRegistrationService {

    private final CustomerRepository customerRepository;

    public CustomerRegistrationService(
            CustomerRepository customerRepository) {
        this.customerRepository = customerRepository;
    }

    @Transactional
    public Customer register(
            String tenantId,
            String email,
            String name) {
        return customerRepository.upsert(
                tenantId, email, name);
    }
}
```

Repository with custom query:

```java
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.repository.query.Param;

public interface CustomerRepository
        extends Neo4jRepository<Customer, String> {

    @Query("MERGE (c:Customer {tenantId: $tenantId, email: $email}) " +
           "ON CREATE SET c.createdAt = datetime() " +
           "SET c.name = $name, c.updatedAt = datetime() " +
           "RETURN c")
    Customer upsert(
            @Param("tenantId") String tenantId,
            @Param("email") String email,
            @Param("name") String name);
}
```

Ensure the composite uniqueness constraint on `Customer(tenantId, email)` is deployed. Otherwise, the transaction annotation alone does not prevent two requests from creating duplicate nodes.

Neo4j uses read-committed isolation by default. A transaction reading a node does not automatically prevent another transaction from writing to that node before the first transaction completes. Therefore:

- Transactions guarantee a group of operations commits/rolls back along chosen boundaries.
- Constraints enforce data rules such as uniqueness.
- Locks and optimistic locking resolve specific forms of update contention.
- Do not assume merely adding `@Transactional` serializes all concurrent operations.

When an application has multiple transaction managers, ensure the service uses the manager governing Neo4j. Also remember that internal self-calls within the same bean can bypass the transaction proxy in proxy mode; place transaction boundaries on methods called through the Spring proxy or use explicit transaction APIs.

## 11. Deadlocks, Lock Contention, and Retries

When multiple transactions update the same node or relationship, one transaction may have to wait for a lock held by another. If transactions hold locks in different orders and wait for each other, a deadlock can occur.

Example:

- Transaction A locks the Customer node and then waits for the Account node.
- Transaction B locks the Account node and then waits for the Customer node.
- Neither transaction can proceed until Neo4j detects the deadlock and aborts one transaction.

To reduce deadlocks:

1. Keep transactions short; avoid network calls or long processing while holding locks.
2. Update multiple nodes in the same stable order.
3. Avoid having many requests write to a hot node if partitioning or business serialization is possible.
4. Use `MERGE` only where find-or-create semantics are needed; avoid overusing it for operations that always create new records with another identity rule.
5. Monitor lock waits, deadlocks, and aborted transactions.

Neo4j detects deadlocks and aborts one transaction with a transient error. The application can retry the aborted work, but should:

- Limit the number of retries.
- Wait a short period with backoff between attempts.
- Retry the entire transaction from the start; do not keep using a rolled-back transaction.
- Retry only when the operation can safely run again.
- Never infinitely retry deterministic data errors such as uniqueness violations caused by invalid input.

For uniqueness errors when two requests race to create the same identifier, re-read the node by its unique key or return a result matching business rules. Do not treat every constraint violation as a transient deadlock.

## 12. Common Design Mistakes

| Mistake | Consequence | How to Fix |
|---|---|---|
| Thinking `MERGE` alone guarantees unique nodes across all concurrent writes | Can create duplicate nodes when constraints are missing | Create a uniqueness constraint on identifying properties |
| Checking with `MATCH` first and then calling `CREATE` | Two transactions can both see no node exists | Use `MERGE` together with a constraint |
| Putting name or status in the identity pattern | Changing attributes can create a new node | Use only immutable identity keys in the pattern |
| Not handling nulls in `MERGE` keys | Queries can fail | Validate keys before invoking Cypher |
| Adding uniqueness constraints without checking legacy data | Constraint migration fails due to duplicates | Detect and merge duplicates beforehand |
| Assuming constraints require every node to have the property | Nodes missing the property may fall outside the uniqueness constraint | Use key/existence constraints if supported, or validation |
| Merging a full pattern when nodes need independent identities | Can create unintended new patterns | Split nodes into separate `MERGE` clauses then merge relationships |
| Merging relationships with unbound endpoints | Hard to predict match scope and locking | MATCH endpoints first, then MERGE the relationship |
| Using `@Transactional` to prevent all lost updates | Transactions do not automatically provide serializable isolation | Use atomic Cypher updates, `@Version`, or locking |
| Retrying the entire request without idempotency | Causes repeated side effects | Use an idempotency key and repeatable operations |
| Retrying constraint errors as transient errors | Repeats deterministic data errors | Classify exceptions before retrying |
| Updating multiple nodes in random order | Increases deadlock risk | Standardize lock/update ordering |

## 13. Testing Concurrent Writes

A regular repository test running one transaction at a time will not catch all race conditions. You need integration tests running two or more independent transactions nearly simultaneously against the same identity key.

### Testing Node Identity

Create the uniqueness constraint first, then:

1. Prepare an email and tenant that do not exist yet.
2. Launch two workers with two independent transactions.
3. Both call upsert with the same `tenantId` and `email`.
4. Wait for both transactions to complete.
5. Count Customer nodes matching the identity combination.
6. Verify there is only one node.
7. Verify each request's result or error is handled per the service contract.

Verification query:

```cypher
MATCH (c:Customer {
    tenantId: $tenantId,
    email: $email
})
RETURN count(c) AS customerCount
```

Expect `customerCount = 1`.

### Testing Relationship Merges

Create two endpoint nodes beforehand, then run two transactions concurrently:

```cypher
MATCH (c:Customer {externalId: $customerId})
MATCH (g:Group {externalId: $groupId})
MERGE (c)-[:MEMBER_OF]->(g)
```

After completion, check the number of `MEMBER_OF` relationships between the two endpoints. The test must use pre-existing, pre-bound endpoints to properly exercise Neo4j's merge locking mechanism.

### Testing Optimistic Locking and Lost Updates

1. Read the same Inventory entity in two transactions.
2. Modify both entity copies independently.
3. Save the first copy.
4. Attempt to save the second copy with the stale version.
5. Verify SDN detects the optimistic locking conflict.
6. Re-read the latest entity and check both its version and value.

If testing counter updates with custom Cypher, run multiple transactions incrementing the value and verify the final total matches the number of increments. Compare direct updates `SET n.value = n.value + $delta` against reading the value into the application and writing it back.

Do not wrap the entire test method in a single test transaction if the goal is to test two independent transactions. Ensure workers genuinely use separate connections/transactions and clean up test data afterward.

## 14. Safe Deployment Workflow

When adding a concurrent write flow to the system:

1. Define the identity of the node or relationship.
2. Check whether the identity can be null or mutable.
3. Clean up existing duplicate data.
4. Create a uniqueness constraint or key constraint suited to your edition.
5. Write `MERGE` using only identity keys.
6. Place mutable attributes in update branches.
7. Choose transaction boundaries for the full business operation.
8. Choose a lost-update strategy: atomic Cypher updates, `@Version`, or locking.
9. Design bounded retries for transient errors and deadlocks.
10. Test multiple independent transactions writing the same identifier concurrently.
11. Monitor constraint violations, deadlocks, and lock waits in production.

Document data ownership rules explicitly. For example, a customer registration service may own Customer nodes and email identity, while a group service owns `MEMBER_OF` relationships. Defining the authoritative writer prevents multiple flows from updating the same property under conflicting rules.

## 15. Self-Check

1. Why doesn't `MERGE` automatically guarantee node uniqueness across all concurrent writes?
2. What does a uniqueness constraint protect when two transactions concurrently create a node?
3. Why should mutable properties such as `name` not appear in a `MERGE` identity pattern?
4. How does a composite uniqueness constraint fit a multi-tenant model?
5. Does a property uniqueness constraint require every node to have the property?
6. Why should you split each node into separate `MERGE` clauses when a full pattern might partially match?
7. What locking mechanism applies when merging a relationship between two already MATCHed endpoints?
8. How does `@Version` differ from a uniqueness constraint in its protection goal?
9. Why doesn't `@Transactional` automatically solve all lost updates?
10. How can you retry deadlocks without duplicating side effects?
11. Why do concurrency tests require multiple independent transactions?
12. When should you use an atomic Cypher update instead of reading an entity and saving it?

Build a `Customer` with composite identity `tenantId + email`. Create a uniqueness constraint, write a repository upsert with `MERGE`, and update `name` outside the identity pattern. Run two independent transactions concurrently registering the same customer and verify the graph contains only one node. Next, create two endpoint nodes and merge the same `MEMBER_OF` relationship concurrently. Finally, add `@Version` to the Inventory entity and test two transactions updating the same entity concurrently to observe optimistic locking.

## References

- [Neo4j Cypher Manual — MERGE](https://neo4j.com/docs/cypher-manual/current/clauses/merge/)
- [Neo4j Cypher Manual — Constraints](https://neo4j.com/docs/cypher-manual/current/schema/constraints/)
- [Neo4j Cypher Manual — Create constraints](https://neo4j.com/docs/cypher-manual/current/schema/syntax/)
- [Neo4j Operations Manual — Concurrent data access](https://neo4j.com/docs/operations-manual/current/database-internals/concurrent-data-access/)
- [Spring Data Neo4j — Object mapping and version properties](https://docs.spring.io/spring-data/neo4j/reference/object-mapping.html)
