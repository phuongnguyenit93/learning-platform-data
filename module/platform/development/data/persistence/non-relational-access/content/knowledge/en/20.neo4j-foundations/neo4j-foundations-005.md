# Distinguishing Creation with CREATE from Find-or-Create with MERGE

## 1. When the Same Event Is Processed Twice

Suppose a Java service receives an `OrderPaid` event and wants to link the customer to the product in Neo4j for shopping recommendations. A consumer re-reads the event after losing its broker connection. If the write command uses `CREATE`, the application can insert a duplicate node or relationship alongside the existing one. Yet if `MERGE` is used carelessly, the application **can still create unintended records or encounter uniqueness constraint violations**.

~~~cypher
// Both the first and second executions create a new node.
CREATE (:Customer {customerId: 'C-71', name: 'An'});
CREATE (:Customer {customerId: 'C-71', name: 'An'});
~~~

On fresh data **without constraints**, those two statements create **two distinct nodes** even though their properties match. Conversely:

~~~cypher
// When one node matches the pattern, MERGE reuses that node.
MERGE (c:Customer {customerId: 'C-71'})
RETURN c;
~~~

If no matching node exists, `MERGE` creates one; if one exists, `MERGE` binds to the existing node. However, if **duplicate matching nodes already exist from earlier inserts**, `MERGE` matches multiple rows—**it does not clean up existing duplicates**.

This lesson belongs to the **Neo4j Foundations** chapter in the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module. The module explores Java access to NoSQL stores including MongoDB (document), Redis (key–value), Cassandra (wide-column), and Neo4j (graph), covering driver usage, query design, indexes, consistency, transactions, scaling, and error handling. This lesson focuses on **choosing accurately between `CREATE` and `MERGE` in Cypher**, especially for graph projections fed by events from other stores.

After this lesson, you will be able to:

- Explain the exact semantics of `CREATE`, `MATCH`, and `MERGE` for **nodes, relationships, and multi-part patterns**.
- Use `ON CREATE SET` and `ON MATCH SET` to apply properties at the right moment.
- Design immutable identity keys and **uniqueness constraints** to prevent duplicates across concurrent writers.
- Distinguish pattern-level idempotency of `MERGE` from **idempotency of the entire command**.
- Write parameterized Cypher and Neo4j Java Driver code with appropriate managed transactions and retries.
- Evaluate indexes, query plans, concurrency, event replay, and common failure modes.

## 2. Quick Review: Nodes, Relationships, Labels, and Properties

Neo4j uses the **property graph** model. A node can carry labels and properties; a relationship connects two nodes with a **direction**, a relationship type, and properties.

~~~cypher
CREATE (c:Customer {
  tenantId: 'T-01',
  customerId: 'C-71',
  displayName: 'An'
});

CREATE (p:Product {
  sku: 'BOOK-01',
  title: 'Java Fundamentals'
});
~~~

A relationship:

~~~cypher
MATCH (c:Customer {customerId: 'C-71'})
MATCH (p:Product {sku: 'BOOK-01'})
CREATE (c)-[:VIEWED {at: datetime('2026-11-29T09:00:00Z')}]->(p);
~~~

In the graph:

- `:Customer` and `:Product` are node **labels**.
- `:VIEWED` is a relationship **type**.
- `tenantId`, `customerId`, `sku`, and `at` are **properties**, which do not automatically become unique keys.
- One pair of nodes can have **multiple relationships of the same type** if the application creates them; Neo4j does not forbid this by default.
- Direction `(c)-[:VIEWED]->(p)` differs from `(p)-[:VIEWED]->(c)` when matching or merging directed patterns.

To guarantee data integrity, define business **identities** for each node/relationship, then apply `MERGE` and constraints on those identities. Having "identical-looking properties" does not enforce uniqueness in a graph.

## 3. Comparing CREATE, MATCH, and MERGE

| Clause | Intent | When Pattern Is Absent | When Pattern Already Exists |
|---|---|---|---|
| `CREATE` | Create new entities/relationships | Creates new elements | **Still creates new elements** (or fails if violating a constraint) |
| `MATCH` | Find an existing pattern | Creates nothing; zero matched rows | Returns matching rows |
| `MERGE` | Ensure pattern exists by finding or creating | Creates the pattern | Reuses the matched pattern |

### 3.1. CREATE Is an Unconditional Creation Command

~~~cypher
CREATE (x:Customer {customerId: 'C-71'})
RETURN x;
~~~

Running this twice produces two `Customer` nodes with the same `customerId` **if no uniqueness constraint exists**. Cypher does not infer that `customerId` is a business key. Once a uniqueness constraint is active, the second `CREATE` **is rejected** instead of becoming an update.

### 3.2. MATCH Only Searches; It Never Creates

~~~cypher
MATCH (x:Customer {customerId: 'C-71'})
RETURN x;
~~~

If no node matches, the query returns **0 rows**. If two duplicate nodes share the key, it returns two rows. Never assume `MATCH` yields at most one record unless schemas and predicates enforce that uniqueness.

### 3.3. MERGE Finds or Creates the Exact Pattern

~~~cypher
MERGE (x:Customer {customerId: 'C-71'})
RETURN x;
~~~

If absent, Neo4j creates the node; if present, it reuses the matched node. **`MERGE` does not mean "update every field in a Map"**: it matches or creates solely on **properties inside the pattern itself**. Updating other data requires `SET`, `ON MATCH SET`, or `ON CREATE SET`.

### 3.4. Do Not Confuse MERGE with an Arbitrary "SQL UPSERT"

`MERGE` operates on a **graph pattern**, not as "look up by ID and update all attributes". It can match **multiple results** on dirty data, create **an entire pattern** when part is missing, and fail when uniqueness constraints conflict with existing parts of the pattern.

**Short summary:** use `CREATE` when the intent is genuinely **creating something new**, `MATCH` when entities **must already exist**, and `MERGE` when **ensuring a pattern exists** backed by clear business identities and constraints.

## 4. Visual Example: One Node and Two Executions

In an **empty** test database, run:

~~~cypher
CREATE (a:DemoUser {id: 'U-1', displayName: 'Lan'})
RETURN a.id AS id, a.displayName AS name;
~~~

Run it again and a second node is created. Next:

~~~cypher
MATCH (u:DemoUser {id: 'U-1'})
RETURN count(u) AS howMany;
~~~

`howMany` will be **2**. In a real database with existing data, the count depends on prior state.

Compare with:

~~~cypher
MERGE (u:DemoUser {id: 'U-2'})
RETURN u.id AS id;
~~~

Running this sequentially multiple times creates one `U-2` node and matches it thereafter. Still, protecting **concurrent creation** requires a unique constraint on `DemoUser(id)`; observing sequential runs does not prove safety when 100 threads write simultaneously.

### 4.1. Caution During Hands-On Practice

Never run `MATCH (n) DETACH DELETE n` on a database holding important data just to "wipe it clean conveniently". Use dedicated exercise labels, tenants, or keys, or use a sandbox database and clean up only the nodes you created after verifying. Do not execute real `CREATE`/`MERGE`/`DELETE` commands when merely authoring instructional content.

## 5. MERGE Evaluates the Whole Pattern: It Does Not "Attach New Parts to Old Nodes"

This is the single most important subtlety when working with graphs. Consider:

~~~cypher
MERGE (c:Customer {customerId: 'C-71'})
      -[:PURCHASED]->
      (p:Product {sku: 'BOOK-01'});
~~~

Neo4j searches for **the complete Customer → PURCHASED → Product pattern**. If both nodes already exist yet the relationship does not, **the full pattern does not match**. Neo4j attempts to create **the entire new pattern**—including unbound nodes in the pattern—rather than automatically reusing the two separate existing nodes.

Without constraints, this creates **duplicate Customer and Product nodes**; with constraints on `Customer(customerId)` and `Product(sku)`, it throws a **constraint conflict** because it cannot insert duplicate keys. Do not blame `MERGE`—**the query pattern expressed the wrong intent**.

### 5.1. Right Way When Reusing Existing Nodes and Adding Missing Links

~~~cypher
MATCH (c:Customer {customerId: $customerId})
MATCH (p:Product {sku: $sku})
MERGE (c)-[r:PURCHASED]->(p)
RETURN c.customerId AS customerId,
       p.sku AS sku,
       elementId(r) AS relationshipElementId;
~~~

Because `c` and `p` are already **bound by MATCH**, `MERGE` only searches for or creates the relationship between those two specific nodes. If either endpoint is missing, **MATCH yields zero rows**, and the query does not implicitly create stub customers or products.

**Use `elementId(r)` only for short-lived internal inspection**, never as a durable business ID across imports, deletes, and recreations. Event-level idempotency requires a business `eventId`.

### 5.2. Right Way When Nodes May Not Exist Yet

~~~cypher
MERGE (c:Customer {tenantId: $tenantId, customerId: $customerId})
  ON CREATE SET c.displayName = $customerName
MERGE (p:Product {sku: $sku})
  ON CREATE SET p.title = $productTitle
MERGE (c)-[r:VIEWED]->(p)
  ON CREATE SET r.firstSeenAt = datetime($observedAt)
RETURN c.customerId AS customerId, p.sku AS sku;
~~~

Three separate `MERGE` clauses sequentially:

1. Find/create **Customer** by identity.
2. Find/create **Product** by identity.
3. Find/create the **VIEWED relationship** between those two bound nodes.

**Condition:** the application has confirmed that "at most one VIEWED relationship per Customer–Product pair" matches business rules. If you need to record **every view** as a distinct event, never use `MERGE (c)-[:VIEWED]->(p)` without an event identity, as it collapses every view into one edge.

~~~mermaid
flowchart TD
    A["Receive VIEWED event"] --> B["MERGE Customer by business key"]
    B --> C["MERGE Product by SKU"]
    C --> D["MERGE (customer)-[:VIEWED]->(product)"]
    D --> E["ON CREATE SET firstSeenAt"]
    E --> F["Graph contains required nodes and relationship"]
~~~

## 6. Relationship CREATE and MERGE: Event vs. State-of-Existence

One customer–product pair can accumulate many view or purchase events. There are at least two modeling approaches reflecting **two distinct semantics**.

### 6.1. Relationship Representing "Has Interacted" State

~~~cypher
MATCH (c:Customer {tenantId: $tenantId, customerId: $customerId})
MATCH (p:Product {sku: $sku})
MERGE (c)-[r:INTERESTED_IN]->(p)
  ON CREATE SET r.firstSeenAt = datetime($at)
RETURN r;
~~~

Meaning: between these two nodes **one `INTERESTED_IN` edge should exist**, regardless of how many view events occurred. Suitable for reading related-product recommendations.

### 6.2. Relationship Representing an Event with a Unique ID

~~~cypher
MATCH (c:Customer {tenantId: $tenantId, customerId: $customerId})
MATCH (p:Product {sku: $sku})
MERGE (c)-[r:PURCHASED {eventId: $eventId}]->(p)
  ON CREATE SET r.orderId = $orderId,
                r.occurredAt = datetime($occurredAt)
RETURN r.eventId AS eventId;
~~~

Meaning: **each event carries its own relationship identity**. Two distinct `PURCHASED` edges between the same Customer and Product can coexist with distinct `eventId`s. Retrying the same `eventId` on the same two endpoints will not create a second relationship once the pattern exists.

However, if the **same `eventId` appears with different endpoints**, the query attempts to create a second relationship. If `eventId` must be unique **across all `PURCHASED` relationships**, add a **relationship property uniqueness constraint**; on conflict, the application must report and reconcile rather than writing duplicates. Never choose an unkeyed relationship `MERGE` expecting it to preserve a complete timeline.

### 6.3. Relationship Direction Is Part of the Pattern

~~~cypher
MERGE (c)-[:FOLLOWS]->(p)
~~~

differs semantically from:

~~~cypher
MERGE (p)-[:FOLLOWS]->(c)
~~~

Even when business semantics describe an **undirected relation**, pick and maintain one canonical representation convention. Never store edges in both directions solely because you assume graphs "need two edges"; queries can traverse in either direction, and redundant edges add storage cost and double-counting risk.

## 7. ON CREATE SET and ON MATCH SET: Two Distinct Branches

`MERGE` supports conditional property actions:

~~~cypher
MERGE (c:Customer {tenantId: $tenantId, customerId: $customerId})
ON CREATE SET
  c.createdAt = datetime($observedAt),
  c.displayName = $displayName,
  c.status = 'ACTIVE'
ON MATCH SET
  c.displayName = $displayName
RETURN c;
~~~

**Explanation:**

- `ON CREATE SET` runs only when `MERGE` actually **creates** the pattern.
- `ON MATCH SET` runs only when `MERGE` **matches** an existing pattern.
- Properties inside the `MERGE` pattern are used for **matching**. Properties inside `SET` clauses are updated as intended.
- `ON MATCH SET` is optional; if ensuring existence is all you need, `MERGE` without `SET` suffices.

### 7.1. Avoid Placing Mutable Fields Inside MERGE Identity

**Wrong if `displayName` can change:**

~~~cypher
MERGE (c:Customer {
  tenantId: $tenantId,
  customerId: $customerId,
  displayName: $displayName
});
~~~

If Customer `C-71` already exists named `An`, and later renames to `An Nguyen`, **the new pattern fails to match**. Neo4j attempts to create a second Customer (if unconstrained) or throws a business-key uniqueness conflict (if constrained).

**Better:**

~~~cypher
MERGE (c:Customer {
  tenantId: $tenantId,
  customerId: $customerId
})
ON CREATE SET c.createdAt = datetime($observedAt)
SET c.displayName = $displayName,
    c.updatedAt = datetime($observedAt);
~~~

Identity fields must be **immutable**; presentation or mutable state fields stay outside the `MERGE` pattern. Still, an unconditional `SET` like the one above allows **late-arriving older events to overwrite newer state**. When processing events carrying `sourceVersion`, guard versions during projection.

### 7.2. Should ON MATCH Update createdAt?

Usually not. `createdAt` should reflect **when the entity was created** and be set only in `ON CREATE`. Resetting `createdAt` to the current time on every replay corrupts historical metadata. `lastSeenAt` may need updates, yet you must pick **a reliable timestamp source and ordering rule** so late events never move timestamps backward.

## 8. Uniqueness Constraints: MERGE Alone Does Not Guarantee Business Key Uniqueness

Running two `MERGE` statements sequentially reuses the same node without duplication. Yet in **two concurrent transactions**, both can check simultaneously and observe that no node exists. `MERGE` alone **does not guarantee node uniqueness on a property under concurrency**. Add unique constraints on business keys to stay safe concurrently.

Example Customer unique per tenant:

~~~cypher
CREATE CONSTRAINT customer_key IF NOT EXISTS
FOR (c:Customer)
REQUIRE (c.tenantId, c.customerId) IS UNIQUE;
~~~

Example Product with a system-wide unique SKU:

~~~cypher
CREATE CONSTRAINT product_sku IF NOT EXISTS
FOR (p:Product)
REQUIRE p.sku IS UNIQUE;
~~~

If `sku` is unique **only per tenant**, the right constraint is `(tenantId,sku)` rather than global `sku`. **Constraints must reflect real business identity**, never copied blindly from examples.

In modern Neo4j, property uniqueness constraints are supported for both **nodes** and **relationships**:

~~~cypher
CREATE CONSTRAINT purchase_event_id IF NOT EXISTS
FOR ()-[r:PURCHASED]-()
REQUIRE r.eventId IS UNIQUE;
~~~

This prevents two `PURCHASED` relationships from sharing the same `eventId` when present, even when writes arrive from separate services. In multi-tenant setups where event IDs are unique only per tenant, use **composite relationship uniqueness** on `(r.tenantId,r.eventId)` and store `tenantId` on the relationship per schema.

### 8.1. Uniqueness Does Not Mean Mandatory Property Presence

Property uniqueness constraints **do not automatically require every node/relationship to possess the constrained property**. Entities missing the property may fall outside constraint enforcement relative to business expectations. When **both presence and uniqueness** are required, inspect **node key / relationship key constraints** or property existence constraints for your Neo4j edition and version; some key/existence constraints have different edition/licensing requirements than standard uniqueness.

Never treat `CREATE CONSTRAINT ... IS UNIQUE` as complete schema validation for `tenantId`, types, empty strings, or caller permissions. Enforce validation in the application alongside legacy/migration checks.

### 8.2. When Should Constraints Be Created?

Create schema constraints during **database migrations/rollouts** before writers start running `MERGE`. Creating a constraint on a graph that already has duplicates scans/checks existing data and **fails if duplicates violate uniqueness**. Detect, reconcile, and clean data safely beforehand—never run bulk deletes just to "make the constraint pass".

Constraints also provide an **index-backed access path** for business-key lookups. Still, never assume every query chooses the ideal index automatically; verify `EXPLAIN`/`PROFILE` on real workloads.

## 9. MERGE and Concurrency: Where Nodes Differ from Relationships

### 9.1. Concurrent Node MERGE

Suppose two Java instances concurrently run:

~~~cypher
MERGE (c:Customer {tenantId: 'T-01', customerId: 'C-71'})
RETURN c;
~~~

Without a constraint, two transactions can race and create two nodes with identical properties under certain execution schedules. **Define a composite unique constraint** so the database prevents two nodes with the same business key from committing; one transaction may need to retry or handle an error rather than inserting a duplicate.

A uniqueness failure when another writer wins must not be blindly treated as "success" without **re-reading the current node and checking permissions/tenant**. Safe retries require the same identity and the same command intent.

### 9.2. Concurrent Relationship MERGE with Both Endpoints Bound

Neo4j employs a **locking `MERGE`** mechanism for relationships between two bound nodes. Example:

~~~cypher
MATCH (a:Customer {tenantId: $tenantId, customerId: $customerId})
MATCH (b:Product {sku: $sku})
MERGE (a)-[r:FAVORITES]->(b)
RETURN r;
~~~

Per Neo4j documentation, when the relationship is not found and both endpoints are bound, `MERGE` acquires **exclusive locks on the endpoint nodes** and re-checks, preventing two concurrent transactions from creating two identical relationships for that pattern. This behavior **does not require a uniqueness constraint on the endpoint/type pair**.

Keep the distinctions clear:

- It **does not fix duplicate nodes** if `MATCH` finds multiple Customers or Products sharing a key.
- It **does not make node business keys unique**; nodes still need constraints.
- It **does not enforce event-level uniqueness** when multiple distinct relationships with different properties/event IDs are intended.
- It does not deduplicate **`CREATE` relationship** statements.
- Under endpoint edits/deletes or competing transactions, transient failures and deadlocks can still occur; design retry and idempotency policies.

### 9.3. Transaction Scope

Every Cypher write executes inside a Neo4j transaction; applications can group related clauses/queries inside **the same Neo4j transaction**. Rollback and locking apply **inside Neo4j** and never span automatically to MongoDB, Redis, Cassandra, or message brokers.

**A Neo4j transaction does not replace business ownership and the outbox pattern** when data originates in another service.

## 10. MERGE with Nulls, Missing Data, and Invalid Identity Values

A common error when parameters are incomplete:

~~~cypher
MERGE (c:Customer {customerId: null});
~~~

**Invalid:** `MERGE` rejects `null` property values in its pattern. Passing `$customerId=null` from Java also fails. Validate identities **before sending the query**; never use `COALESCE($customerId,'unknown')` to paper over missing IDs, as unrelated records get collapsed into one fake identity.

### 10.1. Null Is Not a Merge Key

| Input | Recommended Action | Avoid |
|---|---|---|
| `tenantId=null` | Reject / send to dead-letter per contract | Falling back to a default tenant |
| `customerId=""` | Validate schema: normally reject empty strings | Treating empty strings as valid IDs |
| `sku=null` | Do not create edges to an unknown Product | `MERGE (p:Product {sku:null})` |
| `displayName=null` | Handle optional field per policy | Placing inside the identity pattern |
| Event missing `eventId` | Quarantine / reconcile | Generating a new `eventId` on every retry |

Setting a property to `null` removes/omits the property in Cypher update contexts, so distinguish clearly between **"do not change field"** and **"clear field"**. Especially with `ON MATCH SET c.email = $email`, passing `$email=null` deletes the property—wrong if the event simply omitted email without requesting deletion.

### 10.2. Changing Identity Types Creates Separate Records

`customerId: '42'` (String) and `customerId: 42` (Integer) are distinct typed values. If one writer sends Strings and another sends Longs, `MERGE` fails to match and causes data corruption or constraint conflicts. Normalize types and ID formats at the application boundary; never tie business identity to Neo4j-managed `elementId()`.

## 11. MERGE with Multiple Unique Constraints and Partial Matches

Suppose Customer has two separate unique constraints:

~~~cypher
CREATE CONSTRAINT customer_id_unique IF NOT EXISTS
FOR (c:Customer) REQUIRE c.customerId IS UNIQUE;

CREATE CONSTRAINT customer_email_unique IF NOT EXISTS
FOR (c:Customer) REQUIRE c.email IS UNIQUE;
~~~

And the application runs:

~~~cypher
MERGE (c:Customer {
  customerId: $customerId,
  email: $email
});
~~~

If `customerId` already belongs to node A while `email` belongs to node B, **no single node** satisfies both. Neo4j cannot arbitrarily merge A and B; `MERGE` **fails with a uniqueness constraint violation**. Similarly, if node A holds the `customerId` with a different email, the full pattern fails to match and attempting to create a new node violates the constraint.

**Better design:** pick one **canonical immutable key** (backed by a unique constraint) and use only that in `MERGE`; validate/set other attributes according to policy. If email must also be unique, treat violations as business conflicts rather than dropping constraints or accidentally merging two distinct customers.

~~~cypher
MERGE (c:Customer {customerId: $customerId})
ON CREATE SET c.createdAt = datetime($at)
SET c.email = $email;
~~~

Note this example assumes `customerId` is globally unique; in multi-tenant systems, include `tenantId` in identity and constraints. `SET c.email` will still be rejected by the constraint if the email already belongs to another customer—which is **correct** when the contract enforces unique emails.

## 12. When Is CREATE the Right Choice?

`CREATE` is not a "bad" clause; it is the right primitive when business logic demands a **brand-new entity every time** without lookup-or-reuse semantics:

### 12.1. Creating a New Event with a Generated Identity

~~~cypher
CREATE (e:DomainEvent {
  eventId: $eventId,
  eventType: 'ProductViewed',
  occurredAt: datetime($occurredAt)
})
RETURN e.eventId AS eventId;
~~~

When every invocation represents **a genuinely new event** and callers guarantee a fresh `eventId`, `CREATE` states intent clearly. If the same command can be retried, `CREATE` with a unique constraint raises an error on the second attempt; the application must perform an **idempotent outcome lookup** or switch to `MERGE` on `eventId` per contract.

### 12.2. Creating a Node or Relationship Whose Content May Repeat

For instance, every user session creates a distinct `Visit` even if URLs and titles repeat:

~~~cypher
CREATE (v:Visit {
  visitId: $visitId,
  pageUrl: $url,
  occurredAt: datetime($at)
});
~~~

Here `pageUrl` repeats legitimately while `visitId` identifies the visit. Running `MERGE (v:Visit {pageUrl:$url})` would **collapse multiple visits into one**, corrupting analytics.

### 12.3. One-Time Import into an Empty Graph

With clean data and an import pipeline free of replay risk, `CREATE` avoids per-row lookups. Even then, plan for **uniqueness checks, duplicates, restarts, and rollbacks**. If an import aborts halfway and restarts, `CREATE` can duplicate records; many production pipelines choose `MERGE` for restartable jobs.

**Never pick `MERGE` solely because it sounds "safer".** Ask first: should a repeated command **reuse the same entity** or represent **an independent event**?

## 13. Multi-Row MERGE: UNWIND, Duplicates, and Batch Limits

When a consumer receives a batch of customers:

~~~cypher
UNWIND $customers AS item
MERGE (c:Customer {
  tenantId: item.tenantId,
  customerId: item.customerId
})
ON CREATE SET c.createdAt = datetime(item.createdAt)
SET c.displayName = item.displayName
RETURN count(c) AS processedRows;
~~~

`$customers` is a **list of maps**. Items expand into rows, each executing `MERGE`. If the input contains two items sharing a key:

- The same node is matched multiple times within one statement.
- `count(c)` counts **processed rows**, not **newly created nodes**.
- `ON CREATE SET` triggers when the node is created; subsequent rows hit the match branch.
- `SET` runs multiple times on the same node in row order; if two conflicting records appear without guaranteed ordering, final state becomes hard to reason about.

Therefore, **deduplicate and resolve conflicts before `UNWIND`**, using source event versions or reliable timestamps to select the winning update. Never depend on arbitrary input order or parallelism to decide latest state.

### 13.1. Do Not Send Unbounded Batches

One transaction executing `UNWIND` over 1 million rows consumes massive memory, locks, and transaction duration. Use bounded batch sizes, measuring throughput and lock contention. Some Neo4j versions support `CALL { ... } IN TRANSACTIONS` with specific constraints; check your Cypher/driver version before combining it with outer managed transactions. **Never infer transaction boundaries merely from the word "batch".**

If imports run across parallel workers, establish **unique constraints beforehand**, along with retry and reconciliation policies for hot locks and deadlocks. Inspect query plans to confirm index lookups instead of label scans per row.

## 14. Idempotency: Pattern MERGE Does Not Protect Every Side Effect

This statement:

~~~cypher
MERGE (c:Customer {customerId: $customerId})
ON CREATE SET c.createdAt = datetime($at)
RETURN c;
~~~

means "ensure the node exists by ID" and **is generally safe to repeat with the same identity** (backed by a uniqueness constraint). By contrast, this statement **is not idempotent**:

~~~cypher
MERGE (c:Customer {customerId: $customerId})
ON CREATE SET c.loyaltyPoints = 0
ON MATCH SET c.loyaltyPoints = c.loyaltyPoints + 10
RETURN c.loyaltyPoints;
~~~

The first run creates the node; the second run matches it and **adds 10 points**. Retries change the final result; putting `MERGE` in the query **does not turn addition into exactly-once execution**.

### 14.1. Same Problem with Relationships

~~~cypher
MATCH (c:Customer {customerId: $customerId})
MATCH (p:Product {sku: $sku})
MERGE (c)-[r:VIEWED]->(p)
ON CREATE SET r.views = 1
ON MATCH SET r.views = r.views + 1;
~~~

Only one relationship exists, yet `views` increments repeatedly whenever an event is redelivered or a managed transaction callback retries. To count **each event once**, track `eventId` with a deduplication receipt or aggregate from deduplicated source events.

### 14.2. Event ID, Receipt, and sourceVersion

A well-structured integration event carries:

~~~json
{
  "eventId": "evt-2026-00042",
  "tenantId": "T-01",
  "aggregateId": "O-1024",
  "aggregateVersion": 8,
  "eventType": "OrderPaid",
  "customerId": "C-71",
  "sku": "BOOK-01"
}
~~~

To guard against replay:

1. Assign a **stable `eventId` at the source**; never regenerate `eventId` for the same event on retry.
2. Place unique constraints on event receipts/nodes or relationship event IDs.
3. On redelivery, check the receipt/state by `eventId` and avoid re-applying effects.
4. For latest-state projections, apply updates only when `aggregateVersion` is newer than the stored version for that aggregate. Late events must not revert state.
5. If a consumer crashes after committing Neo4j yet before broker ACK, **redelivery is normal**. Persist the receipt and graph mutations inside **one Neo4j transaction**.

## 15. Choosing the Model per Use Case: Not Everything Is MERGE

| Use Case | Identity to Preserve | Typical Write Pattern | Edge Cases to Test |
|---|---|---|---|
| Customer profile | `(tenantId,customerId)` | `MERGE` node by business key + `SET` fields | Unique constraint, profile updates/versions |
| Product catalog | `sku` or `(tenantId,sku)` | `MERGE` node by key | Title change does not create new node |
| "Interested" state relationship | Customer–Product pair | `MATCH endpoints` then `MERGE` relation | Exactly one relation under concurrency |
| Individual purchase event | `eventId` | `MERGE` relationship with `eventId` or `CREATE` with receipt/constraint | Replay, multiple purchases for same pair |
| New visit session | `visitId` | `CREATE` per unique visit, or `MERGE` if replays happen | Unique key vs. repeated URL |
| View count accumulation | Unique events aggregated | Avoid blind `ON MATCH SET count=count+1` | Duplicate events and ordering |
| Clean one-time graph import | Source IDs | `CREATE` if truly no replay, or `MERGE` for restarts | Migration, partial restart |
| Sync latest status from MongoDB | `(tenantId,orderId)` + `sourceVersion` | `MERGE` identity + atomic version guard | Event v7 arriving after v8 |
| Unique snapshot relationship | Two bound endpoints + type | `MERGE` relationship | Locks, endpoint uniqueness |

Never run `MERGE` directly on an entire JSON map from MongoDB because mutable fields like `updatedAt`, `name`, and `status` become **part of the match criteria**, causing duplicates or constraint errors.

## 16. Neo4j Java Driver: Connections, Parameters, and Transactions

In Java, use the **Neo4j Java Driver** to execute Cypher over a Bolt/routing URI. A `Driver` instance is **reused across the application lifecycle**, while a `Session` is a unit of work closed on completion and never shared arbitrarily across threads.

### 16.1. Initializing the Driver

~~~java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;

public final class Neo4jConnectionDemo {
    public static void main(String[] args) {
        String uri = System.getenv("NEO4J_URI");
        String user = System.getenv("NEO4J_USER");
        String password = System.getenv("NEO4J_PASSWORD");

        if (uri == null || user == null || password == null) {
            throw new IllegalStateException(
                "Set NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD"
            );
        }

        try (Driver driver = GraphDatabase.driver(
            uri, AuthTokens.basic(user, password)
        )) {
            driver.verifyConnectivity();
            System.out.println("Neo4j connection ready");
        }
    }
}
~~~

In a real service:

- Create `Driver` once, reuse it, and close cleanly on shutdown.
- Configure database explicitly, TLS/certificates, routing URI, connection lifetime/pooling, and timeouts per topology.
- Load secrets from a secret manager or environment variables; never hardcode credentials in lessons or repositories.
- Separate **Neo4j authentication** from **business authorization** for callers/tenants.
- Never hold a session across multiple HTTP requests or share one mutable session across concurrent workers.

Choosing `neo4j://...` vs. `neo4j+s://...` depends on deployment; match server routing and TLS policies. Never disable certificate validation just to get production connections working.

### 16.2. Using executeWrite with Parameterized MERGE

~~~java
import java.util.Map;
import org.neo4j.driver.Driver;
import org.neo4j.driver.SessionConfig;

public final class CustomerGraphAdapter {
    private final Driver driver;
    private final String databaseName;

    public CustomerGraphAdapter(
        Driver driver, String databaseName
    ) {
        this.driver = driver;
        this.databaseName = databaseName;
    }

    public String ensureCustomer(
        String tenantId, String customerId,
        String displayName, String observedAt
    ) {
        if (tenantId == null || tenantId.isBlank() ||
            customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException(
                "Customer business key required"
            );
        }

        String cypher = """
            MERGE (c:Customer {
              tenantId: $tenantId,
              customerId: $customerId
            })
            ON CREATE SET c.createdAt = datetime($observedAt)
            SET c.displayName = $displayName
            RETURN c.customerId AS id
            """;

        try (var session = driver.session(
            SessionConfig.forDatabase(databaseName)
        )) {
            return session.executeWrite(tx ->
                tx.run(cypher, Map.of(
                    "tenantId", tenantId,
                    "customerId", customerId,
                    "displayName", displayName,
                    "observedAt", observedAt
                )).single().get("id").asString()
            );
        }
    }
}
~~~

This example uses Java text blocks (Java 17+), a parameter map, and **managed transaction `executeWrite`**. In production, validate `displayName` and `observedAt` (since `Map.of` forbids nulls), handle exceptions/timeouts, and test existing-Customer paths. `observedAt` must be a temporal string Neo4j parses cleanly, such as timezone-aware ISO 8601.

**Identity** is `(tenantId,customerId)`; `displayName` stays outside the `MERGE` pattern so renames do not create new Customers. A **composite uniqueness constraint** (Section 8) is still needed under concurrency. If an older event with an outdated name arrives late, `SET displayName` can revert the value; production projections must check `sourceVersion`.

### 16.3. Why Use Parameters?

**Do not do this:**

~~~java
String unsafe =
    "MERGE (c:Customer {customerId:'" + untrustedId + "'})";
~~~

Concatenating user data into Cypher risks **Cypher injection**, escaping bugs, and poor query-plan caching. Pass `$customerId` parameters so the server keeps **values** separate from query syntax.

**Caution:** parameterizing **property values** does not automatically mean every **label, relationship type, or property name** can be bound the same way across all versions. Newer Cypher versions support dynamic labels/types, yet policy should enforce an **allowlist** of schema names and version-verified syntax rather than arbitrary string concatenation.

## 17. Managed Transaction Retries and Side-Effect Boundaries

The Neo4j Java Driver provides transaction functions `session.executeWrite(...)` and `session.executeRead(...)`. Per driver documentation, managed transactions may **re-run the callback** on transient errors within configured retry limits.

**Consequence:** callbacks must tolerate re-execution. Never combine Neo4j writes with non-idempotent external side effects inside the callback:

~~~java
// ANTI-PATTERN: do not send emails inside a managed transaction callback.
session.executeWrite(tx -> {
    tx.run("MERGE (c:Customer {customerId: $id})",
           Map.of("id", customerId));
    sendEmailNow(customerId); // Can run multiple times if callback retries.
    return null;
});
~~~

`sendEmailNow` is a pseudo-method illustrating the design flaw. When a Neo4j transaction fails and retries, already-sent emails **do not roll back** with the transaction.

### 17.1. A Transaction Should Contain Only Neo4j Effects

~~~java
try (var session = driver.session(
    SessionConfig.forDatabase("neo4j")
)) {
    session.executeWriteWithoutResult(tx -> {
        tx.run("""
            MERGE (p:Product {sku: $sku})
            ON CREATE SET p.title = $title
            """, Map.of(
                "sku", sku,
                "title", title
            )).consume();
    });
}
~~~

`executeWriteWithoutResult` models callbacks with no return value; `consume()` ensures the query completes inside the transaction before returning. In real services, add input validation, versioning, migration, and error handling. Never place HTTP calls or MongoDB/Redis writes inside a Neo4j callback assuming shared rollback.

### 17.2. MERGE Does Not Always Absorb Every Retry

If a callback contains `MERGE` with `ON MATCH SET count = count+1`, retrying after a commit whose ACK was lost **increments again** when the application resends the command. Likewise, a `CREATE` callback can insert duplicates if unverified outcomes cause callers to replay blindly. Use **eventId/idempotency receipts** and reconciliation protocols.

### 17.3. One Session per Unit of Work

`Driver` is shared, whereas `Session` is not a shared transaction container for arbitrary concurrent calls. Create separate sessions per concurrent unit of work, cap concurrent sessions/queries, and monitor pool wait times. Never keep a session open waiting for user UI input; keep transactions short.

## 18. Java: MERGE Relationship Between Two Existing Endpoints

Clean boundary adapter pattern:

~~~java
import java.util.Map;
import org.neo4j.driver.Driver;
import org.neo4j.driver.SessionConfig;

final class InterestGraphAdapter {
    private final Driver driver;

    InterestGraphAdapter(Driver driver) {
        this.driver = driver;
    }

    boolean ensureInterest(
        String tenantId,
        String customerId,
        String sku,
        String occurredAt
    ) {
        String cypher = """
            MATCH (c:Customer {
              tenantId: $tenantId,
              customerId: $customerId
            })
            MATCH (p:Product {sku: $sku})
            MERGE (c)-[r:INTERESTED_IN]->(p)
            ON CREATE SET r.firstSeenAt = datetime($occurredAt)
            RETURN r.firstSeenAt AS firstSeenAt
            """;

        try (var session = driver.session(
            SessionConfig.forDatabase("neo4j")
        )) {
            return session.executeWrite(tx ->
                tx.run(cypher, Map.of(
                    "tenantId", tenantId,
                    "customerId", customerId,
                    "sku", sku,
                    "occurredAt", occurredAt
                )).hasNext()
            );
        }
    }
}
~~~

`true` here means **the query returned at least one relationship row**, without distinguishing *newly created* from *already existed*. If an endpoint is absent, `MATCH` yields 0 rows and returns `false`—which does not prove "absent in source MongoDB", because Neo4j may simply be a lagging projection.

If business logic requires **throwing an error when an endpoint is missing**, check `single()`/row count rather than returning a boolean and raise a domain exception after checking permissions and source lag. If duplicate Customer nodes exist, `MATCH` yields multiple rows; **endpoint uniqueness belongs to schema constraints**.

### 18.1. COUNT or Created Flag?

`hasNext()` signals "results returned", not "a new relationship was created". To inspect how many nodes or relationships a query created, the Neo4j Driver exposes result summary counters; inside managed transactions or multi-row matches, read **counters from the specific query** and understand replay semantics. Never rely on `createdAt` or a stored boolean as proof of "created on this exact call".

## 19. Syncing OrderPaid from MongoDB to Neo4j: Handling Replay and Versions

A common architecture in this module:

~~~mermaid
flowchart LR
    A["Java Order Service"] --> M[("MongoDB: authoritative Order")]
    M --> O[("MongoDB outbox")]
    O --> B["Relay / broker"]
    B --> C["Idempotent graph consumer"]
    C --> N[("Neo4j: Customer-Product graph")]
    B --> R[("Redis summary")]
    B --> D[("Cassandra timeline")]
~~~

In this setup:

- **MongoDB** owns order state and emits events after commit.
- **Neo4j** serves relationship queries and recommendations, potentially updating with lag.
- **Redis** caches fast-read summaries without serving as the payment source.
- **Cassandra** stores timelines optimized for partition/key lookups.

**There is no distributed ACID transaction across all four stores** simply because a Java service calls multiple drivers. Outbox and idempotent consumers bring projections into eventual consistency, while lag metrics and reconciliation remain essential.

### 19.1. A Separate Event per Purchase

Assuming the event carries `eventId` and customer/product already exist (or are merged by identity):

~~~cypher
MATCH (c:Customer {
  tenantId: $tenantId,
  customerId: $customerId
})
MATCH (p:Product {sku: $sku})
MERGE (e:AppliedOrderEvent {eventId: $eventId})
ON CREATE SET
  e.orderId = $orderId,
  e.tenantId = $tenantId,
  e.eventType = 'OrderPaid',
  e.aggregateVersion = $sourceVersion
WITH c, p, e
WHERE e.orderId = $orderId
  AND e.tenantId = $tenantId
  AND e.eventType = 'OrderPaid'
  AND e.aggregateVersion = $sourceVersion
MERGE (c)-[r:PURCHASED {eventId: $eventId}]->(p)
ON CREATE SET r.occurredAt = datetime($occurredAt)
RETURN e.eventId AS eventId, r.eventId AS relationEventId;
~~~

Purpose:

1. Use an `AppliedOrderEvent(eventId)` **receipt node** with a unique constraint recording source identity and version.
2. If `eventId` already exists with a conflicting payload/identity, `WHERE` fails and the query returns 0 rows. **The consumer must treat 0 rows as a conflict and roll back** (e.g., calling `single()` inside the managed callback so an exception triggers rollback), never ACKing silently.
3. `MERGE` the relationship by `eventId` between bound endpoints; redelivery with matching payload does not create a second edge when constraints are active.
4. If either endpoint is missing, the initial `MATCH`es yield 0 rows; **the consumer treats this as a dependency/projection-lag error**, not a successful ACK. Because `MERGE receipt` follows `MATCH`, no receipt is written when endpoints are missing.
5. The whole query executes in **one Neo4j transaction**; on rollback, both receipt and relationship roll back together.

This example illustrates one strategy; it does not cover every nuance such as **one event ID spanning multiple product lines, payload conflicts in other fields, SKU changes, schema versioning, or GDPR deletion**. In practice, define event identities per effect (e.g., `eventId + lineId`), matching unique constraints, and reconciliation.

### 19.2. Corresponding Constraint DDL

~~~cypher
CREATE CONSTRAINT applied_event_id IF NOT EXISTS
FOR (e:AppliedOrderEvent)
REQUIRE e.eventId IS UNIQUE;

CREATE CONSTRAINT purchase_event_id IF NOT EXISTS
FOR ()-[r:PURCHASED]-()
REQUIRE r.eventId IS UNIQUE;
~~~

When a single order's `PURCHASED` edges span **multiple order lines**, `eventId` alone cannot be unique across all relationships; use a line-level business identity like `purchaseLineId` or a composite key. **Never drop valid relationships** simply because you picked an overly narrow constraint.

### 19.3. Latest-State Projections Need Version Guards

If Neo4j holds an `OrderView` node storing only latest status, receiving v8 followed by v7 risks regressing state if written as:

~~~cypher
// ANTI-PATTERN: fails to block late older events.
MERGE (o:OrderView {tenantId: $tenantId, orderId: $orderId})
SET o.status = $status,
    o.sourceVersion = $sourceVersion;
~~~

A guarded pattern:

~~~cypher
MERGE (o:OrderView {tenantId: $tenantId, orderId: $orderId})
ON CREATE SET o.sourceVersion = -1
WITH o
WHERE o.sourceVersion < $sourceVersion
SET o.status = $status,
    o.sourceVersion = $sourceVersion
RETURN o.orderId AS orderId;
~~~

**Version guards hold only if checking and writing execute safely under concurrency.** With multiple writers on the same node, verify Neo4j locking/isolation semantics to avoid read-modify-write races—using locking updates or per-aggregate serialization. Test concurrent v7/v8 writes against a real Neo4j cluster; **never assume `WHERE` before `SET` acts as unconditional CAS**.

Also, initializing `o.sourceVersion = -1` assumes source versions are never negative or null. When `WHERE` filters out a row because the event is stale, the consumer must recognize **already superseded**, not "order missing in MongoDB".

## 20. EXPLAIN/PROFILE: MERGE Must Look Up Before Creating

`CREATE` generally skips checking for an existing node by identity; `MERGE` must **look up** the pattern first. In large graphs, `MERGE` lacking an index or constraint scans many nodes or labels, burning CPU and DB hits.

~~~cypher
EXPLAIN
MERGE (c:Customer {
  tenantId: $tenantId,
  customerId: $customerId
})
ON CREATE SET c.createdAt = datetime($at);
~~~

`EXPLAIN` displays the **planned execution** without writing. `PROFILE` runs the query and collects runtime stats—**with `CREATE`/`MERGE`, `PROFILE` actually writes data**. Never run `PROFILE CREATE...` or `PROFILE MERGE...` casually in production just to inspect DB hits.

### 20.1. Operators to Watch

| Signal in Plan | Question |
|---|---|
| `NodeByLabelScan` or label scan variants | Scanning many nodes of a label to locate business keys? |
| `NodeIndexSeek` / `NodeUniqueIndexSeek` or variants | Leveraging an index/unique constraint for identity lookup? |
| `Merge` / create operator | Handling creation when pattern is unmatched? |
| `Expand` / relationship matching | Looking up relationships from bound endpoints? |
| `CartesianProduct` | Joining unrelated sets or duplicate endpoints? |
| `Rows`, `DB Hits`, `Memory` | Does real work scale unfavorably with graph size? |

Operator names vary across versions and runtimes. Read **the full query plan**, input row counts, indexes/constraints, and DB hits rather than hunting for one fixed string.

### 20.2. Never Benchmark Once on an Empty Graph and Declare Victory

In a 10-Customer graph, a label scan seems fast. With tens of millions of nodes, `(tenantId,customerId)` queries need solid indexes and constraints. Test with realistic data distributions, create/match mixes, concurrency, warm/cold caches, and p95/p99 latency.

With `UNWIND` over thousands of items, an expensive per-row lookup **multiplies across every row**. Composite unique constraints accelerate identity lookups and uphold invariants while adding index-maintenance write cost. Balance via benchmarks rather than stopping once you see `NodeIndexSeek`.

## 21. Classifying Errors in CREATE and MERGE

A Java adapter must distinguish **business outcomes** from **technical failures**. `MERGE` does not always succeed: constraint conflicts, null identities, missing endpoints, deadlocks, and network drops can all fail a transaction.

| Scenario | Symptom | Interpretation and Handling |
|---|---|---|
| `CREATE` duplicate business key with unique constraint | Constraint validation error | Cannot create duplicate; likely duplicate/conflict |
| `MERGE` missing ID / null in pattern | Invalid property/argument error | Bad input data; do not retry blindly |
| `MERGE` on two unique properties belonging to two nodes | Constraint conflict | No single node satisfies pattern; reconcile |
| Endpoint `MATCH` yields 0 rows | Query returns empty | Graph lacks endpoint, unauthorized, wrong tenant, or projection lag |
| `MERGE` matches multiple nodes due to legacy duplicates | Multiple rows returned | Integrity issue; repair before assuming uniqueness |
| Relationship `eventId` uniqueness violated | Constraint validation error | Duplicate/conflicting event identity; inspect receipt |
| Deadlock or transient DB error | Transient driver exception | Managed transaction may retry per policy |
| Network timeout after sending write | Client unsure of outcome | **UNKNOWN_OUTCOME**; re-read by business key/event ID |
| Transaction rejected for permissions | Authorization error | Never retry as infrastructure failure |
| Cypher syntax / runtime data type error | Client/statement/data error | Fix query, schema, or payload |

### 21.1. Never Catch All Errors and Fall Back to CREATE

~~~java
// ANTI-PATTERN.
try {
    ensureCustomerByMerge(...);
} catch (Exception ex) {
    createCustomerUnconditionally(...); // Multiplies duplicate data.
}
~~~

If `MERGE` fails from a constraint violation, timeout, or permission error, that does not mean "it doesn't exist, so run `CREATE`". Classify the error, inspect existing identity state, and either retry conditionally or return a conflict.

### 21.2. When Is HTTP 404 Appropriate?

If `MATCH (c:Customer {id:$id})` yields zero rows, that proves only **no matching node exists in the graph for the current query/permissions**. When Neo4j is a read model behind MongoDB, it **does not prove the customer/order is absent at the source**. Return projection-pending, fall back to source, or return 404 per your read contract, keeping the distinction clear.

### 21.3. When to Return HTTP 409 or 503

- **409 Conflict** fits when the application identifies a duplicate business identity or conflicting state the caller can act upon.
- **503 Service Unavailable** fits when Neo4j is temporarily unreachable and retrying later is safe.
- If a write times out after submission with **unknown outcome**, return pending/reconciliation status per command contract rather than assuming failure and re-issuing `CREATE`.

Never leak Neo4j connection URIs, credentials, PII-bearing queries, or stack traces in public API responses.

## 22. Safely Migrating a Graph from CREATE to MERGE

A system that long relied on `CREATE` may hold:

~~~cypher
(:Customer {tenantId:'T-01', customerId:'C-71', displayName:'An'})
(:Customer {tenantId:'T-01', customerId:'C-71', displayName:'An'})
(:Customer {tenantId:'T-02', customerId:'C-71', displayName:'Binh'})
~~~

The first two nodes share the same business key within tenant T-01; the third is valid because its tenant differs. Switching query code to `MERGE` **does not remove the existing duplicate pair**.

### 22.1. Controlled Repair Process

1. Freeze or throttle legacy writers that could keep creating duplicates with `CREATE`.
2. Define **canonical identity**: e.g., `(tenantId,customerId)`, types, and normalization rules.
3. Run read-only queries to **find duplicate groups**, reviewing permissions and linked data.
4. Select the canonical node by business rules (authoritative source, version, status), never by arbitrary internal ID.
5. Migrate/re-link relationships that must be retained, preserving history, constraints, and access rights.
6. Reconcile node/relationship counts before and after, keeping audit trails and a rollback plan.
7. Create **uniqueness constraints** only after zero violations remain.
8. Deploy business-key `MERGE` queries, monitor conflicts, and re-verify.

A read-only query to **spot** duplicate groups:

~~~cypher
MATCH (c:Customer)
WHERE c.tenantId IS NOT NULL
  AND c.customerId IS NOT NULL
WITH c.tenantId AS tenantId,
     c.customerId AS customerId,
     count(c) AS howMany
WHERE howMany > 1
RETURN tenantId, customerId, howMany
ORDER BY howMany DESC
LIMIT 100;
~~~

**Warning:** this scans many nodes in a large graph. Run carefully off-peak if needed, and never auto-`DETACH DELETE` duplicates because deleting nodes wipes their attached relationships and can erase vital history.

### 22.2. Differing Properties Mean You Must Not Blindly Coalesce Records

If two Customer nodes share an ID yet have different emails, statuses, or permissions, never blindly pick `coalesce` or latest Neo4j write timestamp. Query **the authoritative data source** to determine canonical state and rebuild the graph projection if needed. Fixing duplicates is a **data migration**, not merely choosing `MERGE`.

## 23. Performance and Contention Risks of MERGE on Large Graphs

### 23.1. A Single Hot Node Can Become a Bottleneck

If millions of `VIEWED` events update one hot Product hub node via `ON MATCH SET p.viewCount = ...`, transaction contention and locking spike. Even when `MERGE` finds the node fast via an index, **mutating the same hot node** caps throughput.

Mitigations:

- Store **separate event relationships** keyed by event ID and aggregate view counts asynchronously by window.
- Shard counters or use Redis/Cassandra for suitable analytics while defining source and accuracy contracts.
- Separate "ensure edge exists" from non-idempotent counter increments.
- Enforce bounded consumer concurrency and batch sizes.

Never attempt to fix lock contention by dropping unique constraints: that only introduces duplicate data and higher query costs.

### 23.2. Graph Growth Depends on Chosen Identities

| Design | Entity Count Grows With | Risk |
|---|---|---|
| One `INTERESTED_IN` per pair | Distinct Customer–Product pairs | High-degree Product hubs |
| One `PURCHASED` per event | Total purchase events | High relationship count / retention growth |
| One `OrderEvent` node per event | Total event count | Large graph requiring cleanup/rebuild policies |
| Customer by `(tenantId,customerId)` | Distinct customers per tenant | Duplicates if constraints missing |
| Product by global `sku` only | Global SKU count | Wrong if SKUs are unique only per tenant |

No single model fits every system. Choose based on **the traversals/queries you must serve** and update costs, not merely whether `CREATE` or `MERGE` looks simpler.

### 23.3. Measure by Query Shape

For `MERGE Customer`, track:

- **Create vs. match** ratio in the workload.
- Transaction latency p50, p95, p99.
- DB hits and lookup rows using indexes/constraints.
- Uniqueness conflicts, transient retries, and lock waits.
- Unexpectedly created node/relationship counts.
- Batch sizes, hot keys, pool wait times, and transaction memory.

Never treat "`MERGE` returned 1 row" as proof it touched only one node or ran fast.

## 24. Meaningful Testing of CREATE and MERGE

Unit tests mocking Java queries never prove Neo4j enforces constraints and locks. Write integration tests against a real Neo4j instance or container of the right version.

### 24.1. Test Matrix

| Test | Expectation |
|---|---|
| `CREATE Customer` twice without constraint | Two nodes share properties in sandbox |
| `CREATE Customer` second time with unique constraint | Constraint violation; no second node |
| `MERGE Customer` twice sequentially | One identity node reused |
| 100 concurrent writers `MERGE Customer` same key | Unique constraint blocks duplicate nodes |
| `MERGE` same ID, different `displayName` (in pattern) | Reproduces duplicate/constraint conflict bug |
| `MERGE` on immutable ID + `SET displayName` | Rename creates no new Customer |
| Whole-pattern `MERGE` when both endpoints exist | Exposes duplicate-node or constraint conflict risk |
| `MATCH endpoints` then `MERGE relationship` | Creates no new endpoints; proper edge when endpoints exist |
| Concurrent relationship `MERGE` with bound endpoints | No duplicate edge under protected pattern |
| Relationship `CREATE` twice | Parallel edges of same type/endpoints appear |
| Two distinct `PURCHASED` event IDs | Two valid edges coexist per domain |
| Event replay with same event ID | Effects and counts do not multiply |
| Duplicate event ID with differing payload | Raises conflict/reconciliation |
| `MERGE` with null identity | Error classified as invalid input |
| Two unsatisfiable unique constraints together | Does not merge two distinct nodes |
| Graph endpoint not yet synced from source | Does not falsely ACK event as processed |
| Event v8 arrives before v7 | Latest status does not regress to v7 |
| Neo4j callback retried | Email/payment never fired twice |
| Neo4j timeout after commit | `UNKNOWN_OUTCOME`; checks receipt before retry |
| Constraint migration on dirty graph | Fails/handled safely in controlled manner |
| `PROFILE` on sandbox | Inspects plan/DB hits; never writes test data in production |

### 24.2. Purposeful Java Integration Test Example

~~~java
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.neo4j.driver.Driver;
import org.neo4j.driver.SessionConfig;

import static org.junit.jupiter.api.Assertions.assertEquals;

class CustomerMergeIntegrationTest {
    private Driver driver; // Injected from test fixture/container.

    @Test
    void sameBusinessKeyShouldReuseNode() {
        String id = "test-C-71";
        String tenant = "test-T-01";
        try (var session = driver.session(
            SessionConfig.forDatabase("neo4j")
        )) {
            session.executeWriteWithoutResult(tx -> {
                tx.run("""
                    MERGE (c:TestCustomer {
                      tenantId: $tenant,
                      customerId: $id
                    })
                    """, Map.of("tenant", tenant, "id", id))
                    .consume();
            });
            session.executeWriteWithoutResult(tx -> {
                tx.run("""
                    MERGE (c:TestCustomer {
                      tenantId: $tenant,
                      customerId: $id
                    })
                    """, Map.of("tenant", tenant, "id", id))
                    .consume();
            });

            long count = session.executeRead(tx ->
                tx.run("""
                    MATCH (c:TestCustomer {
                      tenantId: $tenant,
                      customerId: $id
                    })
                    RETURN count(c) AS n
                    """, Map.of("tenant", tenant, "id", id))
                    .single().get("n").asLong()
            );
            assertEquals(1L, count);
        }
    }
}
~~~

This is an **unconfigured skeleton without a running Neo4j/Driver fixture**. It checks **sequential repeated `MERGE`**, not concurrency safety; a real concurrency test must add a unique constraint on `TestCustomer`, multiple sessions/threads, a barrier, and simultaneous execution on the same key.

For repeatable runs, use isolated test namespaces/random stable IDs per run and selective cleanup. Never wipe the entire database just to start a test clean.

### 24.3. Check More Than Node Counts

Even if only one Customer exists in the graph, an event replay that incremented `views` twice leaves node counts right while corrupting business behavior. Verify **node uniqueness, relationship uniqueness, properties, counters, versions, event receipts, and consumer ACK/replay paths**.

## 25. Hands-On Practice: Choosing CREATE, MATCH, or MERGE

**Context:** A Learning Commerce Platform uses MongoDB as the order source of truth, Redis for summary caches, Cassandra for timelines, and Neo4j for a customer–product graph. Events have **at-least-once** delivery and are reprocessed after consumer crashes or lost responses. Some tenants share customer IDs or SKUs under different rules.

### Exercise A — New and Existing Customers

Given input:

~~~json
[
  {"tenantId":"T-01","customerId":"C-1","displayName":"An"},
  {"tenantId":"T-01","customerId":"C-1","displayName":"An Nguyen"},
  {"tenantId":"T-02","customerId":"C-1","displayName":"Binh"}
]
~~~

**Tasks:**

1. Design the right identity if `customerId` is unique only per tenant.
2. Write the composite unique constraint.
3. Write a node `MERGE` that does not create a new Customer when `displayName` changes.
4. If two events arrive out of order, propose a version guard/ordering rule preventing stale name overwrites.

### Exercise B — Duplicates When Using CREATE

~~~cypher
CREATE (:Product {sku:'BOOK-01',title:'Java'});
CREATE (:Product {sku:'BOOK-01',title:'Java'});
~~~

**Tasks:** describe outcomes with and without a `Product(sku)` unique constraint. If two duplicate nodes already exist, does replacing those statements with `MERGE` automatically merge them? Write a read-only query to inspect duplicate groups.

### Exercise C — Whole-Pattern MERGE Causing Duplicates

Graph already contains:

~~~text
(Customer C-71)        (Product BOOK-01)
          (no PURCHASED relationship yet)
~~~

A developer writes:

~~~cypher
MERGE (:Customer {customerId:'C-71'})
      -[:PURCHASED]->
      (:Product {sku:'BOOK-01'});
~~~

**Tasks:** explain whole-pattern lookup semantics and the risk when unique constraints are absent. Rewrite using `MATCH` on both endpoints and `MERGE` on the relationship; if missing endpoints should be created, use **three separate `MERGE` clauses**.

### Exercise D — Every View Event or "Has Viewed" State?

Customer C-71 views BOOK-01 at 09:00, 09:05, and 09:30.

**Tasks:** describe two models:

- One `(Customer)-[:VIEWED]->(Product)` edge representing "has viewed".
- Three distinct event IDs, each with its own identity.

For each model, choose `CREATE` or `MERGE`, specify the identity key, and explain replay handling. If using `ON MATCH SET views=views+1`, what happens when the 09:05 event is redelivered?

### Exercise E — ON CREATE and ON MATCH

Write a statement that:

- Finds or creates a Product by SKU.
- Sets `createdAt` and `title` only upon creation.
- Updates only `title` when already present without overwriting `createdAt`.
- Always returns `sku`.

**Advanced:** if a title event version 8 arrives after version 9, is a plain `ON MATCH SET title` enough? Design a `sourceVersion`/owner check.

### Exercise F — Conflicting Unique Constraints

Graph contains:

~~~text
Customer A: customerId='C-1', email='a@example.test'
Customer B: customerId='C-2', email='b@example.test'
~~~

Both `customerId` and `email` have independent unique constraints. A request attempts:

~~~cypher
MERGE (c:Customer {
  customerId: 'C-1',
  email: 'b@example.test'
});
~~~

**Tasks:** explain why Neo4j cannot "MERGE" these into one Customer while satisfying both constraints. Choose the canonical key; describe returning a business conflict and reconciling instead of dropping constraints.

### Exercise G — Java Transaction Callback and Repeated Events

A consumer runs:

~~~java
session.executeWrite(tx -> {
    tx.run(cypherWithMerge, parameters).consume();
    externalPaymentClient.charge(orderId);
    return null;
});
~~~

**Tasks:** identify the transaction-retry and side-effect bug. Redesign the architecture so the owning service charges payment using an idempotency key while Neo4j updates its projection from an outbox event.

### Exercise H — Concurrent MERGE

100 workers simultaneously create `Customer(tenantId='T-01',customerId='C-71')` and add an `INTERESTED_IN` edge to Product `BOOK-01`.

**Tasks:**

1. Declare proper node uniqueness constraints.
2. `MERGE` the Customer/Product nodes and `MERGE` the relationship using **two bound variables**.
3. Write a barrier test for 100 transactions and assert node/edge counts.
4. Distinguish transient lock conflicts from uniqueness conflicts and timeouts.
5. Explain why endpoint relationship locking cannot replace Customer unique-key constraints.

### Exercise I — Event v8 Arriving Before v7

`OrderPaid` v8 updates graph status, then `OrderPending` v7 arrives late.

**Tasks:** design a latest-state projection that applies only newer versions, test races between two consumers, and clarify whether the Cassandra timeline may still retain both valid events. Do not solve this by marking v7 "non-existent" or erasing history.

### Reference Solutions

- **A:** identity `(tenantId,customerId)`, composite unique constraint. `MERGE` on identity only; `SET displayName` guarded by version if events can arrive late.
- **B:** `CREATE` always tries to insert a new node; constraints reject duplicates. `MERGE` does not clean pre-existing duplicates; audit and migrate first.
- **C:** whole-pattern `MERGE` does not automatically reuse separate existing endpoints. Bind endpoints via `MATCH` or separate node `MERGE`s first.
- **D:** "has viewed" state uses one relationship per pair; event logs require `eventId`. Incrementing on `ON MATCH` double-counts on replay.
- **E:** `ON CREATE SET` runs only on node creation; `ON MATCH SET` runs only on matches. Out-of-order events require version guards.
- **F:** `MERGE` never auto-merges Customers A and B; conflicting constraints must surface conflicts and reconcile.
- **G:** managed transaction callbacks can retry; never charge payments inside them. Let the owning service execute idempotent payments, emit via outbox, and project idempotently to Neo4j.
- **H:** unique constraints guard node identity; bound-endpoint relationship `MERGE` applies locking. Verify concurrency against real Neo4j.
- **I:** latest-state graphs need concurrency-safe version gating; timelines keep distinct events per retention policy rather than deleting history when newer events arrive.

## 26. Decision Flow: CREATE or MERGE

~~~mermaid
flowchart TD
    A["Need to write data to Neo4j"] --> B{"Stable business identity?"}
    B -- "No" --> C["Redefine identity or meaning of each event"]
    B -- "Yes" --> D{"Every call creates a brand-new entity?"}
    D -- "Yes" --> E["CREATE with new identity; check replay/constraints"]
    D -- "No" --> F["MERGE on stable identity"]
    F --> G{"Pattern spans multiple nodes/relationships?"}
    G -- "Yes" --> H["MATCH/MERGE endpoints first"]
    H --> I["MERGE relationship on bound nodes"]
    G -- "No" --> J["MERGE node"]
    I --> K["Unique constraints, version, eventId"]
    J --> K
    E --> K
    K --> L["Test concurrent writes + retries"]
~~~

**Code review guide:**

1. Write a one-sentence **business statement**: "one unique Customer per tenant+customerId" or "one distinct PurchaseEvent per eventId".
2. Identify the **canonical identity** and declare matching constraints.
3. Separate **immutable identifying properties** from mutable fields.
4. Pick `CREATE` for genuinely new entities; `MERGE` for patterns ensured to exist.
5. When linking relationships, **bind both endpoints** before merging the edge; avoid whole-pattern `MERGE` when intending to reuse existing nodes.
6. Put creation-only metadata in `ON CREATE SET`; put validated/ordered updates in `ON MATCH SET`/`SET`.
7. In event-driven systems, add `eventId`, `sourceVersion`, transaction receipts, and idempotent replay.
8. Verify Cypher plans, concurrent transactions, data migrations, and production rollout.

## 27. Checklist Before Deploying CREATE/MERGE to Production

1. **Business meaning:** do you intend "always create new" or "ensure exists"?
2. **Identity:** do nodes/relationships have stable business keys and clear tenant scope?
3. **Constraints:** are unique/index/existence/key constraints created per your edition and version?
4. **Legacy duplicates:** does the graph contain pre-migration duplicate nodes/relationships?
5. **MERGE pattern:** does it include only immutable identity, keeping `status`, `title`, and `updatedAt` out of match keys?
6. **Null validation:** are all properties in `MERGE` identity non-null and properly typed?
7. **Whole-pattern:** are you accidentally merging a full path when intending to reuse existing endpoints?
8. **Bound endpoints:** are relationship `MERGE`s placed after `MATCH`/`MERGE` for both nodes?
9. **Relationship identity:** one edge per pair or one edge per event; are `eventId`/`lineId` defined where needed?
10. **Direction:** do relationship directions and types align with domain queries?
11. **ON CREATE/ON MATCH:** are `createdAt`, `lastSeenAt`, and mutable fields placed in the right branch?
12. **Idempotency:** does the overall command contain unsafe `SET count=count+1` or external calls?
13. **Transactions:** Java driver callbacks can retry; are non-Neo4j side effects isolated?
14. **Source of truth:** are roles of MongoDB/Neo4j/Redis/Cassandra clear, acknowledging Neo4j lag?
15. **Event replay:** are event-ID receipts stored and payload-checked, avoiding ACKs when endpoints are missing?
16. **Versioning:** are late events blocked from regressing latest state; are concurrency guards tested?
17. **Query performance:** were `EXPLAIN`/`PROFILE` used safely, confirming index seeks and reasonable DB hits?
18. **Imports:** are `UNWIND` batches bounded, deduplicated, and kept inside reasonable transaction sizes?
19. **Error handling:** do you distinguish constraint conflicts, invalid inputs, not-found, transient errors, and timeout unknown outcomes?
20. **Multi-tenancy:** are queries and constraints tenant-scoped without relying solely on labels for authorization?
21. **Security:** are values parameterized, dynamic schema names allowlisted, and PII/credentials kept out of logs?
22. **Observability:** do you monitor create/match ratios, duplicate/conflict counts, transaction retries, lag, and p99?
23. **Tests:** do tests cover concurrent node `MERGE`, bound relationships, replays, conflicting event payloads, and migrations?
24. **Rollback:** is there a plan to pause/fix producers if new constraints or queries elevate error rates?

## 28. Takeaways

**`CREATE` always instructs Neo4j to create new** nodes/relationships without checking whether a similar pattern exists; with a unique constraint, duplicate business keys fail with an error. **`MERGE` looks up the entire pattern first and creates it only if absent**; `MERGE` does not collapse existing duplicate nodes and does not automatically act as a general-purpose "update all properties" command.

For application graphs, **MERGE nodes by immutable business keys backed by unique constraints, then MATCH/MERGE relationships between bound endpoints**. Use `ON CREATE SET` for creation-only metadata, `ON MATCH SET`/`SET` for rule-governed updates, and keep mutable properties out of identity patterns.

Finally, **command-level idempotency does not appear automatically from using `MERGE`**. Counter increments, external side effects, event replays, and post-commit timeouts still require `eventId`/receipts, version gating, transaction boundaries, and reconciliation. Solid design preserves **accurate identity, exact node/edge cardinality, intact history, and safe recovery when concurrent Java writers race or brokers redeliver events**.

### Version Verification References

- [Neo4j Cypher Manual — CREATE](https://neo4j.com/docs/cypher-manual/current/clauses/create/)
- [Neo4j Cypher Manual — MERGE](https://neo4j.com/docs/cypher-manual/current/clauses/merge/)
- [Neo4j Cypher Manual — Create constraints](https://neo4j.com/docs/cypher-manual/current/schema/constraints/create-constraints/)
- [Neo4j Java Driver Manual — Run your own transactions](https://neo4j.com/docs/java-manual/current/transactions/)
- [Neo4j Java Driver Manual — Coordinate parallel transactions and bookmarks](https://neo4j.com/docs/java-manual/current/bookmarks/)
- [Neo4j Java Driver Manual — Run queries](https://neo4j.com/docs/java-manual/current/query-simple/)
