# Business Identity and Uniqueness Constraints

A Java application stores two customers with codes `C-102` and `C-103` in Neo4j. After a synchronization timeout, the consumer receives the customer-creation event for `C-102` again. If it runs `CREATE (c:Customer {...})` a second time without checking identity, the graph ends up with **two nodes representing the same customer**. When an order links to the first node while a support screen reads the second node, the system can report wrong order counts, double-count records, or create inconsistent paths.

The solution is neither using Neo4j's internal ID as the customer code nor merely running `MATCH` followed by `CREATE` in Java. You need a **stable business identity**, a **database-level uniqueness constraint**, a **`MERGE`/transaction protocol**, and policies for **retries, soft deletes, identifier changes, and multi-tenant data**.

This lesson belongs to the **Neo4j Foundations** chapter of the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module. In this module, Java applications explore accessing document, key–value, wide-column, and graph stores using MongoDB, Redis, Cassandra, and Neo4j while evaluating queries, indexes, consistency, transactions, scaling, and error handling. The content focuses on **node and relationship identity in Neo4j**, while also placing it within cross-store synchronization flows: business IDs must retain the same meaning when events are replayed and when read models recover.

After this lesson, learners will be able to:

- Distinguish **business keys**, **surrogate/application IDs**, **Neo4j internal IDs**, and **idempotency keys**.
- Design stable identities for `Customer`, `Order`, and `Product` nodes and relationships with multi-tenant data.
- Declare, inspect, and verify single-property or composite **unique constraints** in Cypher; understand limitations regarding missing/null properties.
- Use `MERGE` with the proper scope, avoiding duplicate nodes/relationships on retries or concurrent writers.
- Write Neo4j Java Driver code using parameterized queries, transaction functions, outcome verification, and session/driver lifecycle management.
- Establish procedures for duplicate detection, backfilling, applying constraints, soft deletion, key changes, and concurrency/failover testing.

## 1. A Single Node Can Have Multiple Kinds of Identifiers

Neo4j is a property graph: nodes have labels and properties, and relationships have a type, properties, and two endpoints. A node accessed by APIs, events, caches, or external systems should carry an identifier **tied to business meaning**, not just storage location.

| Identifier Kind | Example | What It Is Used For | How Not to Use It |
| --- | --- | --- | --- |
| **Business ID** | `customerId="C-102"` | Same customer across every sync/lookup | Do not choose a mutable attribute like display name |
| **Application-generated ID** | Immutable UUID or ULID | Stable key when no reliable external ID exists | Do not generate a new UUID on every retry of the same event |
| **Composite/scoped business key** | `(tenantId="T-1", customerId="C-102")` | Unique identity within a tenant scope | Do not omit tenant when matching relationships |
| **Neo4j internal identifier** | `id(n)` / `elementId(n)` | Element identifier per Neo4j semantics, useful within appropriate scope | Do not treat as a durable business ID across migrations, delete/recreate, or export/import |
| **Operation/event ID** | `eventId="evt-9001"` | Deduplicating **one update intent** | Do not treat event ID as customer ID or order ID |
| **Mutable natural key** | Email, phone number, slug | Lookup and sometimes separate policy-driven uniqueness | Do not assume as the permanent node key |

### Internal IDs Are Not Business Keys

Example:

```cypher
MATCH (c:Customer {tenantId: 'T-1', customerId: 'C-102'})
RETURN
  c.customerId AS businessId,
  id(c) AS legacyInternalId,
  elementId(c) AS neo4jElementId;
```

`id()` is the legacy internal ID function and has been recommended to be replaced by `elementId()` in modern Neo4j versions. `elementId()` returns Neo4j's element identifier string, yet **carries no contract as a permanent business key**, especially when data is deleted, recreated, imported/exported, or migrated. Neo4j does not guarantee internal-ID-to-element stability beyond the scopes documented for a given version.

**Do not** send `id(c)`/`elementId(c)` to payment systems, MongoDB, Kafka, or mobile apps as the official customer ID. Return a business-managed `customerId`, paired with tenant scope where required.

### Identity Differs from Descriptive Properties

Customer `C-102` may change `displayName`, update an email, or switch membership tier. If changing a name created a new node, purchase history would split across identities. Therefore:

- `customerId` should remain stable once issued.
- `displayName` is a mutable attribute.
- Email is an attribute that may require uniqueness **by policy**, though not by default as the primary ID.
- `eventId` prevents replay duplication; it does not replace `customerId`.

## 2. Choose Business Keys Before Writing Cypher

A good business key should satisfy:

1. **Stability:** unchanged when updating names, addresses, or catalog sorting.
2. **Authoritative issuer:** created or validated by an authoritative service, never trusting arbitrary client-supplied strings.
3. **Explicit scope:** unique globally, per tenant, per store, or within an aggregate?
4. **Reusability:** the same entity and retries of the same event always carry the same key.
5. **Migration compatibility:** supports mapping legacy IDs to new IDs without breaking existing relationships.
6. **No sensitive data exposure:** avoid defaulting to emails, national IDs, or access tokens as node keys.
7. **Distinguishes key collision from duplicate request:** same key with a different payload must have a conflict path.

### Example Retail Model

| Entity | Recommended Key | Why |
| --- | --- | --- |
| `Customer` | `(tenantId, customerId)` | Customer IDs may collide across tenants |
| `Order` | `(tenantId, orderId)` | Order records must be separated by tenant |
| `Product` | `(tenantId, sku)` or `(catalogId, productId)` | SKUs can be reused across different catalogs |
| `AppliedEvent` | `(tenantId, eventId)` | Re-delivered events apply at most once within the defined scope |
| `Category` | `(tenantId, categoryId)` | Category names can change or collide |
| `HAS_ITEM` relationship | `(tenantId, orderItemId)` when an item/event carries distinct details | Separate ID needed when multiple valid edges connect the same two nodes |

Parentheses in the "Recommended Key" column denote a tuple, not a string you must manually concatenate. In Neo4j you can declare a **composite uniqueness constraint** directly over both properties. When transferring keys across systems (MongoDB/Redis/Cassandra), use a canonical representation rather than collision-prone concatenation like `tenantId + ":" + entityId` if segments can contain the delimiter unescaped.

### Natural Keys: Convenient-Looking but Mutable

Suppose a customer initially registers with `minh@example.com` and later changes to `minh.new@example.com`. If email is the node's primary key, every event from external systems referencing the old email needs updating or risks creating two customer nodes. A better design issues a stable `customerId` and uses `normalizedEmail` for lookups or uniqueness **if business rules truly require it**.

For emails/usernames/slugs, define normalization rules in **one place**: trimming, Unicode normalization, case rules, allowed characters, and identifier changes. Do not blindly apply `toLower()` to every business key if the source system is case-sensitive. Normalization must be part of the API contract and migrations, not ad-hoc per consumer.

## 3. Unique Constraints: Protect Keys at the Database, Not Just in Java

Neo4j provides **property uniqueness constraints** to ensure no two nodes with the same label share the same key values within the constraint's scope. For example, Neo4j 5.x uses the syntax:

```cypher
CREATE CONSTRAINT customer_key IF NOT EXISTS
FOR (c:Customer)
REQUIRE (c.tenantId, c.customerId) IS UNIQUE;
```

Similarly:

```cypher
CREATE CONSTRAINT order_key IF NOT EXISTS
FOR (o:Order)
REQUIRE (o.tenantId, o.orderId) IS UNIQUE;

CREATE CONSTRAINT product_key IF NOT EXISTS
FOR (p:Product)
REQUIRE (p.tenantId, p.sku) IS UNIQUE;

CREATE CONSTRAINT applied_event_key IF NOT EXISTS
FOR (e:AppliedEvent)
REQUIRE (e.tenantId, e.eventId) IS UNIQUE;
```

**Meaning:** within the same Neo4j database, if two nodes carrying the `Customer` label have `(tenantId, customerId) = ("T-1", "C-102")`, creating/writing the duplicate pair is rejected per constraint semantics. A customer `("T-2", "C-102")` remains valid because the composite pair differs.

### What Constraints Do Not Do for You

- Do not verify whether `tenantId` is authorized for the caller.
- Do not automatically create a customer when an order references a non-existent customer.
- Do not create a **foreign-key constraint** between `Order` and `Customer`.
- Do not forbid an `Order` from having two `PLACED_BY` relationships to two different customers unless corresponding modeling/checks exist.
- Do not enforce uniqueness **across different labels**, e.g., `Customer` and `ArchivedCustomer` sharing the same ID, unless shared labeling/constraints are designed.
- Do not protect data in **other databases or clusters** if the constraint is created on only one database.
- Do not automatically clean up invalid data that existed before applying the constraint.

### Single-Property Constraints

If `eventId` is issued uniquely **system-wide**, you can use:

```cypher
CREATE CONSTRAINT global_event_id IF NOT EXISTS
FOR (e:ExternalEvent)
REQUIRE e.eventId IS UNIQUE;
```

However, in multi-tenant data, `eventId="42"` may be valid across multiple source systems. Avoid choosing global uniqueness merely because it is "easier to declare" when the real contract is tenant/source-scoped uniqueness.

### Constraints Usually Have Backing Indexes for Lookups

Neo4j's unique constraints are backed by corresponding index structures to enforce uniqueness and look up nodes by property. For exact business-key queries, this is typically a strong starting point:

```cypher
MATCH (c:Customer {tenantId: $tenantId, customerId: $customerId})
RETURN c.displayName AS displayName;
```

Do not manually create an identical duplicate index simply because a unique constraint exists. Even with constraints/indexes present, queries can still be slow due to other filters, wide traversals, hot records, or server load; always inspect with `EXPLAIN` and `PROFILE`.

## 4. Nulls, Missing Properties, and Node Key Constraints

A dangerous misconception is: "setting `IS UNIQUE` forces every node with that label to have the key." **Incorrect.** Property-value uniqueness constraints do not automatically require existence on all nodes. With composite uniqueness, nodes missing one or more key properties may not be rejected by the constraint under Neo4j semantics.

For example, nodes like these can still exist:

```cypher
CREATE (:Customer {displayName: 'Guest A'});
CREATE (:Customer {tenantId: 'T-1', displayName: 'Guest B'});
```

If the application assumes every `Customer` has a `customerId`, these key-less nodes produce unidentifiable data even though the `(tenantId, customerId)` unique constraint is declared.

### Handling Property Existence

Depending on your Neo4j edition and version, you can use **property existence constraints** or **node key constraints** (combining mandatory existence and uniqueness). For example, on editions/versions supporting node keys:

```cypher
CREATE CONSTRAINT customer_node_key IF NOT EXISTS
FOR (c:Customer)
REQUIRE (c.tenantId, c.customerId) IS NODE KEY;
```

**Do not declare both `customer_key` and `customer_node_key` as two default requirements in the same migration**; choose the constraint matching your version, edition, and data state. Node key and property existence constraints have licensing/support limits depending on edition or cloud provider; confirm before using them. If your deployment lacks the needed feature, the application must enforce mandatory validation at the write boundary and run periodic integrity audits, recognizing that app validation is not fully equivalent to server-enforced constraints.

### Null in MERGE

Neo4j does not store properties with a `null` value as ordinary properties; setting a property to null removes it. `MERGE` with a null key property normally cannot match/create a valid node pattern:

```cypher
// Wrong: null customerId causes an error for MERGE property matching.
MERGE (c:Customer {tenantId: 'T-1', customerId: null})
RETURN c;
```

Therefore:

- Validate that `tenantId`/`customerId` are non-empty and non-null before invoking the driver.
- Define a separate model for guest/anonymous users if no customer ID exists rather than creating orphan `Customer` nodes.
- Disallow updates that clear business keys via `SET c.customerId = null` while still used for linking.
- Test differences among missing IDs, empty strings, whitespace, case variants, and Unicode values.

### Query to Audit Missing-Key Data

```cypher
MATCH (c:Customer)
WHERE c.tenantId IS NULL OR c.customerId IS NULL
RETURN count(c) AS missingKeyNodes;
```

In Cypher, `IS NULL` detects missing properties. Never auto-delete these nodes in a migration without knowing which relationships they carry and whether legacy data must be preserved.

## 5. Proper MERGE: Identify Nodes Using Immutable Keys

`MERGE` matches a pattern if present and creates it if absent per Cypher transaction semantics. It is useful for implementing idempotency **at the graph-pattern level**, yet should not be treated as an "upsert arbitrary data without constraints" command.

A query to create or load a customer:

```cypher
MERGE (c:Customer {
  tenantId: $tenantId,
  customerId: $customerId
})
ON CREATE SET
  c.displayName = $displayName,
  c.createdAt = datetime(),
  c.version = 1
RETURN
  c.tenantId AS tenantId,
  c.customerId AS customerId,
  c.displayName AS displayName,
  c.version AS version;
```

With the `customer_key` unique constraint:

- If the customer does not exist, the statement creates the node with that key pair.
- If it already exists, the statement matches and returns it.
- If two concurrent writers attempt to create the same key, **the constraint is the safeguard ensuring no two duplicate nodes are committed**; one writer may encounter a contention/constraint error or the driver may need to retry per appropriate semantics.
- `ON CREATE SET` sets properties only when the node is newly created. This prevents an old replayed event from overwriting the current `displayName`.
- If `ON MATCH SET` is used, it must follow versioning/source-authority policies rather than blindly overwriting every incoming field.

### Mistake: Putting Mutable Properties in the MERGE Pattern

**Wrong:**

```cypher
MERGE (c:Customer {
  tenantId: $tenantId,
  customerId: $customerId,
  displayName: $displayName
})
RETURN c;
```

If customer `("T-1","C-102")` currently has `displayName` `"Minh"` and a new request sends `"Minh Anh"`, the entire map in `MERGE` fails to match; the statement tries to create a new node with the same business key and is rejected by the unique constraint. Without the constraint, it creates a **duplicate node**. Always place only **stable identifying properties** inside the `MERGE` pattern.

### Mistake: Check-Then-CREATE Across Two Requests

```text
Thread A: MATCH key -> no node
Thread B: MATCH key -> no node
Thread A: CREATE Customer(key)
Thread B: CREATE Customer(key)
```

Without a unique constraint, both A and B can create duplicate nodes. A check in Java before writing **is not a distributed lock**. With a constraint, at least one duplicate write is blocked; the application must handle contention outcomes and inspect payloads rather than reporting success for both without verification.

### Handling Property Changes

Updating `displayName` requires its own use case:

```cypher
MATCH (c:Customer {tenantId: $tenantId, customerId: $customerId})
WHERE c.version = $expectedVersion
SET
  c.displayName = $newDisplayName,
  c.version = c.version + 1,
  c.updatedAt = datetime()
RETURN c.version AS newVersion;
```

If no record returns, either the customer was not found or the version did not match; the repository should classify the outcome per contract (re-reading if needed) rather than treating it as a database outage. Conditional updates prevent lost updates at the version level, while unique constraints protect identity uniqueness.

## 6. MERGE Relationships: Bind Both Endpoints First

Suppose an order belongs to exactly one customer, with this graph structure:

```text
(:Customer {tenantId, customerId})
             ^
             | :PLACED_BY
             |
(:Order {tenantId, orderId})
             |
             +--[:CONTAINS {quantity, orderItemId}]--> (:Product {tenantId, sku})
```

A proper pattern for `PLACED_BY` **matches nodes by constrained keys first**, then `MERGE`s the relationship:

```cypher
MATCH (o:Order {tenantId: $tenantId, orderId: $orderId})
MATCH (c:Customer {tenantId: $tenantId, customerId: $customerId})
MERGE (o)-[:PLACED_BY]->(c)
RETURN o.orderId AS orderId, c.customerId AS customerId;
```

If both nodes exist once each per unique constraints, this avoids creating an identical duplicate relationship on re-execution under appropriate conditions. However, understand the limits:

- If either node is missing, `MATCH` yields zero rows; no relationship is created. This may indicate a **missing reference**, not "succeeded".
- If the order already points to a different customer, `MERGE (o)-[:PLACED_BY]->(c)` with a new customer **creates a second relationship**. Nothing here automatically enforces "each Order has at most one PLACED_BY".
- Under concurrent events, design appropriate state-update protocols, locking or canonical owners, and transactions.
- Filter **the same tenant on both endpoints**, not just validating the Order's tenant and linking a customer from another tenant.

### Do Not Arbitrarily MERGE a Large Graph Pattern

Example:

```cypher
MERGE (o:Order {tenantId: $tenantId, orderId: $orderId})
      -[:PLACED_BY]->
      (c:Customer {tenantId: $tenantId, customerId: $customerId});
```

Here `MERGE` applies to **the entire pattern**. If the full pattern does not exist even though the individual nodes already do, match/create semantics may not behave like "MERGE each node first, then MERGE the relationship". Combined with constraints, unexpected re-creation attempts or uniqueness errors can occur. Split them instead:

```cypher
MERGE (o:Order {tenantId: $tenantId, orderId: $orderId})
MERGE (c:Customer {tenantId: $tenantId, customerId: $customerId})
MERGE (o)-[:PLACED_BY]->(c)
RETURN o, c;
```

Even with the second pattern, define **when creating a customer/order is permitted**. In a flow linking an existing order to an existing customer, use `MATCH` for both rather than silently creating incomplete stub nodes. Choose node `MERGE` only when business rules explicitly allow "create if absent".

### Multiple Labels and Entity-Type Control

A node can carry multiple labels. A constraint on `:Customer` protects only nodes bearing that label; moving a node to `:ArchivedCustomer` and removing `:Customer` alters constraint coverage. If stable business identity is needed across status transitions, **retain the identifying label** and use a `status`/`deletedAt` property rather than stripping the primary label solely for archiving without a migration plan.

## 7. Relationship Identity: Not Every Edge Is Defined Only by Two Endpoints

In a graph, some relationships represent **a single link** between two nodes, while others represent **multiple independent events** between the same two nodes.

| Relationship Type | Example | How to View Identity |
| --- | --- | --- |
| `PLACED_BY` | Order placed by a customer | Usually at most one valid link per Order; needs business enforcement |
| `BELONGS_TO` | Product belongs to category | Multiple valid categories possible; use proper composite scope |
| `CONTAINS` | Order has line items | Multiple lines for the same Product with different options/prices possible; needs `orderItemId` |
| `PURCHASED` | Customer bought Product at a specific time | Multiple purchases valid; must not `MERGE` solely by endpoints |
| `TRANSFERRED_TO` | A transfer between two accounts | Each transfer needs its own `transferId`/`operationId` |

If you write:

```cypher
MERGE (c)-[:PURCHASED]->(p)
```

every subsequent purchase between those two nodes gets collapsed into **one relationship**, losing history. If business rules require multiple purchases, use a `Purchase` node with a unique `purchaseId` connected to customer and product, or a relationship with its own business key:

```cypher
MATCH (c:Customer {tenantId: $tenantId, customerId: $customerId})
MATCH (p:Product {tenantId: $tenantId, sku: $sku})
MERGE (c)-[r:PURCHASED {tenantId: $tenantId, purchaseId: $purchaseId}]->(p)
ON CREATE SET r.purchasedAt = datetime(), r.quantity = $quantity
RETURN r.purchaseId AS purchaseId;
```

**Limitation:** this pattern still requires protecting uniqueness **across all `PURCHASED` relationships** sharing the business key; `MERGE` between two endpoints alone does not check whether the same `purchaseId` was already attached to a different pair of nodes. Modern Neo4j versions support **relationship property uniqueness constraints** where available:

```cypher
// Use only if the deployed version/edition supports
// relationship property uniqueness with this syntax.
CREATE CONSTRAINT purchased_event_key IF NOT EXISTS
FOR ()-[r:PURCHASED]-()
REQUIRE (r.tenantId, r.purchaseId) IS UNIQUE;
```

Verify your Neo4j version and constraint limitations. Relationship property uniqueness **does not automatically imply** a cardinality limit per node or per endpoint pair. When a relationship represents a transaction with lifecycle, amount, audits, and multiple links, modeling an explicitly identified `:Purchase` node is often easier to govern than packing everything onto an edge.

## 8. Neo4j Java Driver: Create Driver Once, Session per Unit of Work

The Neo4j Java Driver connects via `GraphDatabase.driver(...)`, opens database-scoped sessions, and runs transaction functions. As with other distributed database drivers, manage a **long-lived Driver** rather than instantiating a driver per HTTP request. A `Session` is a lightweight unit-of-work object and must not be shared concurrently across threads.

Bootstrap example:

```java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;

public final class Neo4jBootstrap {
    public static Driver open(String uri, String user, String password) {
        if (uri == null || uri.isBlank()) {
            throw new IllegalArgumentException("NEO4J_URI is required");
        }
        if (user == null || user.isBlank() || password == null) {
            throw new IllegalArgumentException("Neo4j credentials are required");
        }

        Driver driver = GraphDatabase.driver(
            uri, AuthTokens.basic(user, password));
        try {
            driver.verifyConnectivity();
            return driver;
        } catch (RuntimeException ex) {
            driver.close();
            throw ex;
        }
    }
}
```

In Spring, register `Driver` as a bean with a destroy lifecycle, use dependency injection, and configure TLS/URI scheme per deployment. Never hardcode passwords; never log URIs containing credentials or sensitive query outputs. URIs can use `bolt://` or `neo4j://` and their TLS variants; **choose based on actual topology/routing and TLS policy**, without assuming a scheme alters consistency semantics by itself.

### Repository Using Parameters and Unique Business Keys

```java
import java.util.Map;
import java.util.Objects;

import org.neo4j.driver.Driver;
import org.neo4j.driver.Record;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

public final class Neo4jCustomerRepository {
    private final Driver driver;
    private final String database;

    public Neo4jCustomerRepository(Driver driver, String database) {
        this.driver = Objects.requireNonNull(driver);
        this.database = Objects.requireNonNull(database);
    }

    public CustomerView createOrLoad(
            String tenantId, String customerId, String displayName) {
        requireKey(tenantId, "tenantId");
        requireKey(customerId, "customerId");
        requireKey(displayName, "displayName");

        try (Session session = driver.session(
                SessionConfig.forDatabase(database))) {
            return session.executeWrite(tx -> {
                Record row = tx.run(
                    "MERGE (c:Customer {" +
                    " tenantId: $tenantId, customerId: $customerId }) " +
                    "ON CREATE SET c.displayName = $displayName, " +
                    " c.createdAt = datetime(), c.version = 1 " +
                    "RETURN c.tenantId AS tenantId, " +
                    " c.customerId AS customerId, " +
                    " c.displayName AS displayName, c.version AS version",
                    Map.of(
                        "tenantId", tenantId,
                        "customerId", customerId,
                        "displayName", displayName
                    )
                ).single();

                return new CustomerView(
                    row.get("tenantId").asString(),
                    row.get("customerId").asString(),
                    row.get("displayName").asString(),
                    row.get("version").asLong()
                );
            });
        }
    }

    private static void requireKey(String key, String field) {
        if (key == null || key.isBlank()) {
            throw new IllegalArgumentException(field + " is required");
        }
    }

    public record CustomerView(
        String tenantId, String customerId,
        String displayName, long version
    ) {}
}
```

**Prerequisites for this code to preserve identity:** the database already has the `customer_key` uniqueness constraint; the service has authenticated/authorized the tenant and normalized keys; transactions are supported by the Neo4j server; and the caller handles driver/timeout errors per contract. `Map.of` rejects null values, so validation must occur beforehand.

`executeWrite` may **retry the transaction function** on transient errors per driver configuration. The callback must have no external side effects outside Neo4j such as sending emails, calling payment gateways, or publishing non-idempotent Kafka messages. If a commit succeeds yet the client misses the response, you still need lookup logic by business key/operation ID to determine the outcome rather than blindly re-firing side effects.

### A Versioned Update API

```java
import java.util.Map;
import org.neo4j.driver.Driver;
import org.neo4j.driver.SessionConfig;

public final class Neo4jCustomerNameUpdater {
    private final Driver driver;
    private final String database;

    public Neo4jCustomerNameUpdater(Driver driver, String database) {
        this.driver = driver;
        this.database = database;
    }

    public boolean updateName(
            String tenantId, String customerId,
            long expectedVersion, String newName) {
        try (var session = driver.session(
                SessionConfig.forDatabase(database))) {
            return session.executeWrite(tx -> {
                var result = tx.run(
                    "MATCH (c:Customer {" +
                    " tenantId: $tenantId, customerId: $customerId }) " +
                    "WHERE c.version = $expectedVersion " +
                    "SET c.displayName = $newName, " +
                    " c.version = c.version + 1 " +
                    "RETURN c.version AS newVersion",
                    Map.of(
                        "tenantId", tenantId,
                        "customerId", customerId,
                        "expectedVersion", expectedVersion,
                        "newName", newName
                    )
                );
                return result.hasNext();
            });
        }
    }
}
```

This example illustrates returning `true` when a matched row is updated and `false` otherwise; it does **not yet** distinguish a missing customer from a version conflict. In production, validate tenant/key/name, verify authorization, return explicit outcomes, and define retry semantics. An update conflict is a valid business outcome, not a driver outage.

## 9. Race Conditions: MERGE, Constraints, and Transactions Do Not Replace Each Other

Two requests concurrently creating `Customer(T-1,C-102)`:

```text
Worker A                     Neo4j                     Worker B
   |                           |                           |
   |--- MERGE Customer key --->|<--- MERGE Customer key ----|
   |                           |                           |
   |          uniqueness constraint + transaction           |
   |                           |                           |
   |<-- commit/response -------|------ commit/error ------->|
```

With a unique constraint and proper transactions, the database enforces the invariant that **no two nodes with the same key are committed**. However, clients must not assume every concurrent schedule returns identical "OK" replies:

- One writer may create the node while the other matches it afterward.
- Under certain race, retry, or routing conditions, the second writer may hit a transient/constraint error and need to re-read/reconcile by business key.
- Do not retry every `ClientException`; syntax errors, bad credentials, validation failures, or payload conflicts cannot be cured by retrying.
- If a response is lost after commit, the outcome is unknown; re-read the key with appropriate consistency and compare payloads.

### Constraints Protect Uniqueness, Not Payload Equivalence

Suppose two events arrive:

```json
{"tenantId":"T-1","customerId":"C-102","displayName":"Minh","version":3}
{"tenantId":"T-1","customerId":"C-102","displayName":"Minh Anh","version":2}
```

Same customer ID, different versions and attributes. A unique constraint protects only **having one node represent the customer**—it does not decide which event version wins. If a consumer unconditionally runs `ON MATCH SET c.displayName = $displayName`, a late-arriving version 2 can overwrite version 3 data.

The application must:

1. Identify the authoritative source and semantic version.
2. Apply updates only when the incoming event is newer than the stored version under an appropriate protocol.
3. Perform check-and-set within the same transaction/statement and handle concurrent writers.
4. Carry an idempotency key/`eventId` for event replay.
5. Check source state when two events have the same version yet differing payloads.

### Read-After-Write Consistency

In Neo4j clustering, sessions/transactions and bookmarks support **causal consistency** under driver/server-defined conditions. When one service writes to the cluster and another API reads from a replica/read router, pass or maintain appropriate bookmarks/causal context when the contract requires read-your-writes. **Business IDs and uniqueness constraints do not automatically ensure** every replica immediately reflects recent writes.

## 10. Idempotency: Entity IDs and Event IDs Must Be Stored with Proper Scope

In the Java NoSQL module, Neo4j often receives derived data from a MongoDB source of truth or a message broker. Consumers can receive the same event twice. There are two independent problems:

1. **Node identity:** the same customer/order must not produce duplicate nodes.
2. **Event effect:** the same `OrderPaid(eventId)` must not double-count amounts, add duplicate purchase events, or fire side effects twice.

`MERGE (o:Order {tenantId, orderId})` addresses the first problem when backed by a constraint. It does not handle all side effects of **one event** spanning multiple nodes or relationships.

### Recording an AppliedEvent Marker Inside the Same Neo4j Transaction

A protocol for an `OrderPaid` consumer:

```text
Event: (tenantId, eventId, orderId, customerId, version, payloadHash)
              |
              v
Neo4j transaction
  1. CREATE AppliedEvent(tenantId, eventId, payloadHash)
     - unique constraint guards against duplicates
  2. MATCH/MERGE Order by (tenantId, orderId)
  3. MATCH Customer by (tenantId, customerId)
  4. Create/update relationships and version per business rules
  5. COMMIT

If eventId already exists:
  - read marker by (tenantId, eventId)
  - compare payloadHash/source/version
  - SAME -> ALREADY_APPLIED
  - DIFFERENT -> IDEMPOTENCY_CONFLICT
```

A marker creation query:

```cypher
CREATE (e:AppliedEvent {
  tenantId: $tenantId,
  eventId: $eventId,
  payloadHash: $payloadHash,
  aggregateId: $orderId,
  aggregateVersion: $version,
  appliedAt: datetime()
})
RETURN e.eventId AS eventId;
```

`CREATE` inside a transaction with a unique constraint **detects duplicate events** via constraint violation errors. Do not perform further mutations in the transaction if marker creation is rejected; the transaction must roll back. A retry of the same event may encounter a uniqueness error because **the first attempt already committed**: catch/reconciliation logic must distinguish that from other data errors.

You can also use `MERGE` for the marker and explicitly branch on "new vs. already applied", yet **never** treat `MERGE` returning a node as proof it was just created on this attempt. Distinguishing new from existing requires an explicit transaction/protocol, race protection, and payload comparison.

### Limits to Remember

- If the event marker and graph mutation sit in **the same Neo4j transaction**, they commit or roll back together within database support.
- If the marker lives in Redis while the graph mutation lives in Neo4j, there is no shared ACID transaction; a consumer crash between the two leaves partial state.
- If a publisher can emit an older operation after an entity was deleted and recreated, versioning and lifecycle policies are needed.
- A unique constraint in Neo4j **does not** cause MongoDB/Redis/Cassandra transactions to commit together.
- When projecting from MongoDB, the application may need to rebuild the entire graph; stable business IDs and event IDs make replay safe.

## 11. Soft Deletes, Key Changes, Node Merges, and Identity Lifecycle

### Should Soft Deletion Release Business Keys?

Suppose `Customer(T-1,C-102)` is soft-deleted via `deletedAt=datetime()`. The node remains and retains the `Customer` label; the unique constraint still **reserves** `(tenantId, customerId)`. This is usually desirable if customer IDs **are never reused** within the same tenant.

If the business permits reusing usernames or slugs, distinguish:

- **Immutable entity ID:** `customerId` remains unique at all times, even when deleted.
- **Mutable alias:** `username` may be released per policy after deletion, without allowing the existing node to be mistakenly merged with a new person.

Do not create a composite key `(tenantId, username, deletedAt)` assuming it enforces "unique only among active records"; because `deletedAt` is missing/null and given uniqueness semantics, that pattern may fail to protect the active set properly. If active-alias uniqueness is required, design a **separate alias node** or normalized property/constraint/protocol verifiable on your Neo4j version, and test it under concurrency.

### Changing a Business Identifier

If a customer ID from a source system must migrate from `legacy-22` to `C-102`:

1. Establish which ID is authoritative after migration and whether aliases must persist.
2. Do not create a new customer node and abandon the old one without migrating all relationships.
3. Run an appropriate migration transaction to update the property key or attach a `LegacyId` → `Customer` mapping.
4. Verify unique constraints and impacts on event consumers and foreign references.
5. Support reading both old and new IDs during a bounded transition window, then retire the legacy ID per plan.

**Warning:** mutating `customerId` directly can cause late-arriving events referencing the old ID to create another customer node. Maintain a canonical ID mapping layer and a versioned event protocol.

### Merging Two Duplicate Nodes

If legacy data already has two `Customer` nodes sharing a business key, deleting one node just to create a constraint risks losing order relationships, properties, or audit trails. A repair procedure must:

- Select the canonical node per authoritative source and verify tenant.
- Compare properties, versions, relationships, and constraints; detect conflicts.
- Re-link valid relationships with idempotency safeguards; never collapse distinct purchase events together.
- Record an old-node → canonical business ID mapping for reconciliation.
- Delete or hide the redundant node **only after** verifying all relationships and establishing a rollback/migration plan.

Never run a blind `DETACH DELETE` across duplicate nodes in production without clearly defined semantics.

## 12. Migration: From Duplicate Data to Active Constraints

Declaring a unique constraint on a label containing **duplicate key values** will fail. You must measure and clean data beforehand, especially when older code used unconditional `CREATE`.

### Step 1: Audit Missing-Key Nodes

```cypher
MATCH (c:Customer)
WHERE c.tenantId IS NULL OR c.customerId IS NULL
RETURN count(c) AS missingKeys;
```

### Step 2: Find Duplicate Business Keys

```cypher
MATCH (c:Customer)
WHERE c.tenantId IS NOT NULL AND c.customerId IS NOT NULL
WITH
  c.tenantId AS tenantId,
  c.customerId AS customerId,
  collect(c) AS candidates
WHERE size(candidates) > 1
RETURN
  tenantId,
  customerId,
  size(candidates) AS duplicateCount
ORDER BY duplicateCount DESC
LIMIT 50;
```

This is an illustrative audit query; `collect(c)` over a massive set can exhaust memory. On large databases, operate within bounded tenant/bucket scopes, migration tooling, or batch audits. Never run `PROFILE` on a migration write without understanding that it **executes** the query.

### Step 3: Backfill from the Authoritative Source

- Identify entity type, tenant, business key, version, and source mapping.
- Normalize IDs consistently without collapsing two distinct valid IDs into the same string.
- Map missing-key nodes and repair duplicates per protocol.
- Verify relationships and aggregates before and after migration.
- Manage concurrent writes during migration: a maintenance window or controlled dual-read/write mechanism may be needed.

### Step 4: Create the Constraint

```cypher
CREATE CONSTRAINT customer_key IF NOT EXISTS
FOR (c:Customer)
REQUIRE (c.tenantId, c.customerId) IS UNIQUE;
```

Creating a constraint scans/verifies existing data and builds an index; this can be resource-intensive and must be deployed via authorized migration/ops procedures with a rollback plan. `IF NOT EXISTS` prevents errors when a compatible name/constraint already exists per Neo4j rules, yet **does not replace verifying the actual schema**. If a different constraint already uses the same name or has an unintended configuration, the migration must report and resolve the conflict rather than blindly continuing.

### Step 5: Verify the Schema

```cypher
SHOW CONSTRAINTS
YIELD name, type, entityType, labelsOrTypes, properties
RETURN name, type, entityType, labelsOrTypes, properties
ORDER BY name;
```

Output columns and field names vary by Neo4j version; consult your deployed version's documentation. Confirm that the constraint has the **right label, right properties, and right type**, not just a row named `customer_key`.

### Step 6: Roll Out Application Changes

Switch writers from unrestricted `CREATE` or check-then-create to `MERGE`/transactions keyed by business identity, letting database constraints block duplicates. Every write endpoint, batch importer, consumer, repair script, and recovery job must honor the same contract; a single legacy endpoint still creating unkeyed nodes can re-corrupt integrity.

## 13. Performance: Uniqueness Does Not Eliminate Graph Traversal Cost

A `Customer` with a well-chosen business key/index helps queries locate the traversal **starting point**:

```cypher
MATCH (c:Customer {tenantId: $tenantId, customerId: $customerId})
MATCH (o:Order)-[:PLACED_BY]->(c)
RETURN o.orderId AS orderId, o.status AS status
ORDER BY o.createdAt DESC
LIMIT 20;
```

The unique constraint quickly locates a single customer, yet if that customer has millions of order relationships, traversing, sorting, and limiting can still be expensive. An index on `Order.createdAt` does not automatically eliminate all sorting work after traversal. Evaluate real cardinality and query access patterns.

### EXPLAIN and PROFILE

```cypher
EXPLAIN
MATCH (c:Customer {tenantId: 'T-1', customerId: 'C-102'})
RETURN c.displayName;
```

`EXPLAIN` analyzes the query plan without executing the query. `PROFILE` executes the query and collects runtime statistics; **never run `PROFILE` on write/update/delete queries in production** just to inspect a plan without understanding side effects.

Signals worth checking:

| Signal | Question to Ask |
| --- | --- |
| Index seek/unique lookup | Does the query leverage the constraint/index on the business key? |
| Label scan | Is it scanning too many nodes before filtering? |
| Estimated vs. actual rows | Are cardinality mismatches causing a poor plan? |
| Expand/traversal rows | Is fan-out exploding across 1:N/N:N relationships? |
| Sort and memory | Is it sorting massive sets just to return top-N? |
| DB hits/latency | Does it meet P95/P99 under real load rather than single-node tests? |

### When to Add Indexes

A query looking up customers by `normalizedEmail` may need a dedicated index if the workload uses it frequently:

```cypher
CREATE INDEX customer_email_lookup IF NOT EXISTS
FOR (c:Customer)
ON (c.tenantId, c.normalizedEmail);
```

This index alone **does not** prevent two customers from sharing an email. If business rules require tenant-scoped email uniqueness, choose a separate unique constraint while also addressing mutability, missing/null values, and soft deletes. Never add a lookup index identical to an existing unique constraint's backing index without verifying cost and purpose.

## 14. Multi-Tenancy, Authorization, and Cross-System Boundaries

A unique constraint on `(tenantId, customerId)` is not an authorization mechanism. Caller `T-1` must not be able to supply `tenantId="T-2"` and query another tenant's data simply because the key pair is valid.

### Safe Queries Start from the Authenticated Tenant

```cypher
MATCH (c:Customer {
  tenantId: $authorizedTenant,
  customerId: $customerId
})
RETURN c.customerId, c.displayName;
```

`authorizedTenant` must be resolved by the backend via authentication/authorization. Never concatenate untrusted strings into Cypher:

```java
// WRONG: concatenating input directly into query text.
String cypher = "MATCH (c:Customer {customerId:'" +
    userSuppliedId + "'}) RETURN c";
```

Use `$customerId` parameters with `Map.of(...)` in the Neo4j Java Driver, and allowlist labels/relationship types if the app supports dynamic query shapes. Tenant-scoped business keys must also be enforced across **event consumers, REST APIs, cache keys, migrations, and reconciliation**.

### Prevent Unintended Cross-Tenant Edges

For example, `(:Order {tenantId:'T-1'})-[:PLACED_BY]->(:Customer {tenantId:'T-2'})` is invalid in business terms even though both nodes satisfy their own unique constraints. When creating edges, match both endpoints under the same `authorizedTenant` and validate the rule. If certain cross-tenant links are legitimate (e.g., inter-organization collaboration), model permissions, relationship types, and data scopes explicitly rather than dropping tenant checks arbitrarily.

### When Neo4j Is Only a Read Model

If MongoDB serves as the authoritative store for Orders and Redis serves as a cache, Neo4j can store customer–order links for recommendations. Sync flow:

```text
MongoDB source transaction
  Order + Outbox(eventId, tenantId, orderId, customerId, version)
                |
                v
          Event publisher
                |
                v
Neo4j consumer transaction
  AppliedEvent unique marker
  MERGE Order/Customer by business keys
  MERGE relationships per business semantics
                |
                v
          Read model serving API
```

Events may arrive late, out of order, replayed, or lose ACKs. Unique business keys reduce duplicate nodes; `eventId` and version handle duplicates and ordering; Neo4j transactions protect markers and graph mutations within the same database. However, there is no **shared ACID transaction** spanning MongoDB, Redis, Cassandra, and Neo4j. Define freshness SLAs/lag watermarks and reconcile when the graph lags behind the source.

## 15. Testing Uniqueness, Concurrency, and Migrations

A reliable test suite does not merely verify that `CREATE CONSTRAINT` runs without error. It must simulate concurrent writers, missing keys, event replays, and post-failover state.

| Test | Setup | Oracle |
| --- | --- | --- |
| Create new customer | Constraint active; key `(T-1,C-102)` absent | Exactly one node created with expected key |
| Retry same customer | Run `MERGE` repeatedly with same key | Still one node; immutable properties intact |
| Two tenants with same customer ID | `(T-1,C-102)` and `(T-2,C-102)` | Two valid nodes; tenant queries do not mix |
| Concurrent writers | Barrier forcing two transactions to create same key | Cannot commit two duplicate nodes; contention error classified |
| Missing tenant or customer ID | `MERGE` with null/blank and legacy key-less node | Input rejected; audit catches missing-key nodes |
| Same key, different payload | Event retry with different hash | Reports idempotency/data conflict; does not silently overwrite |
| Change `displayName` | Keep `customerId`, update with `expectedVersion` | No second node created; lost updates prevented |
| Out-of-order event versions | Version 9 then version 8 | Does not regress graph projection |
| Relationship replay | Create `PLACED_BY` twice | No duplicate edge if logic expects one |
| Mismatched-tenant endpoints | Order T-1, Customer T-2 | Query/authorization rejects invalid link |
| Valid repeated purchases | Two purchases with distinct `purchaseId` for same Customer/Product | Both transactions remain distinct, not collapsed by `MERGE` |
| Same `purchaseId`, different endpoints | Two writers link `purchaseId` to different node pairs | Unique relationship/event marker catches duplicate or reports conflict |
| Soft delete | Customer has `deletedAt` while ID remains unreleased | Unique key still protected per policy |
| Pre-migration duplicates | Legacy has two Customers sharing key pair | Constraint creation fails cleanly; repair preserves relationships |
| Outbox replay | Same `eventId` delivered twice | Marker + mutation produce exactly one effect within commit scope |
| Lost commit response | Proxy drops ACK after write transaction | Outcome UNKNOWN; reconciled via event ID/key |
| Cluster read routing | Write then read across replicas/sessions | Causal/bookmark/read-your-writes meets contract or times out clearly |
| Neo4j process restart/failover | Test on eligible cluster | Verifies committed data and retry behavior per topology |

### Example Barrier-Based Race Test

```text
Seed: no Customer(T-1, C-102)
Constraint: customer_key already exists

Worker A                  Worker B
  prepare key                prepare key
  wait barrier               wait barrier
  MERGE Customer             MERGE Customer
  commit                    commit / transient-conflict

After both finish:
  MATCH (c:Customer {tenantId:'T-1',customerId:'C-102'})
  RETURN count(c) AS found

Assert: found = 1
Assert: no missing-key nodes, no cross-tenant edges
Assert: second writer error (if any) handled per retry/reconciliation rules
```

Run tests against a real Neo4j instance or Testcontainers matching your edition and version. Mocking the repository tests Java control flow, not uniqueness under concurrent transactions. For clustering/failover, a single-node container does not verify routing or causal consistency.

### Classifying Test Outcomes

- **PASS:** after both writers/consumers finish and reconcile, data preserves invariants with clear evidence.
- **FAIL:** two nodes share a business key, cross-tenant links appear, event replay produces duplicate effects, or migration drops links.
- **INCONCLUSIVE:** commit timeout leaves outcome unknown or fault injection fails to trigger the intended scenario; add operation IDs, tracing, and reliable readback.

Logs should capture `operationId`, entity type, constraint name/code, event version, query duration, and sanitized error codes. Never log secrets, full sensitive payloads, or high-cardinality business IDs as metric labels. Monitor duplicate-key conflicts, orphan relationships, missing-key nodes, projection lag, transient retry attempts, and P95/P99 latency.

## 16. Capstone Exercise: Customer, Order, and Product Identity in Java

A Java system uses MongoDB for orders and an outbox, Redis for caching, Cassandra for event history, and Neo4j for customer–order–product relationships. Events sent to Neo4j may be retried or arrive out of order.

Sample payload:

```json
{
  "eventId": "evt-9001",
  "tenantId": "T-1",
  "eventType": "OrderPaid",
  "orderId": "O-17",
  "customerId": "C-102",
  "items": [
    {"orderItemId": "I-1", "sku": "SKU-A", "quantity": 2},
    {"orderItemId": "I-2", "sku": "SKU-A", "quantity": 1}
  ],
  "aggregateVersion": 5
}
```

**Hands-on requirements:**

1. Choose business keys for `Customer`, `Order`, `Product`, `AppliedEvent`, and the `OrderItem` unit. Explain why two lines with the same SKU must still be valid as two order items.
2. Write Cypher to create composite unique constraints for tenant-scoped nodes; decide when a relationship key or an `OrderItem` node is needed.
3. Write `MERGE Customer` using only the immutable key, `ON CREATE SET` metadata, and a separate versioned name-update use case. Explain the bug when placing `displayName` inside the `MERGE` pattern.
4. Create `PLACED_BY` by matching both existing endpoints; handle cases where the customer is absent or belongs to another tenant.
5. Explain why `id(n)`/`elementId(n)` must not be used as long-term interchange keys with MongoDB or mobile apps.
6. Design the event consumer: a Neo4j transaction records `AppliedEvent(eventId)` alongside mutations, verifies payloads on retry, and handles late-arriving versions.
7. Write Neo4j Java Driver code using `GraphDatabase.driver`, `SessionConfig.forDatabase`, `executeWrite`, and query parameters; never create a driver per request.
8. Build tests for two concurrent writers on the same customer ID; event replay; same purchase ID with different endpoints; soft delete and email changes.
9. Describe a migration when a legacy graph has duplicate-ID Customer nodes and dozens of relationships; how do you backfill, merge, and apply constraints without erasing history?
10. Explain why a Neo4j transaction does not span MongoDB/Redis/Cassandra, and how to monitor lag and run reconciliation to avoid stale/incorrect graph projections.

**Reference guidance:**

- Use `(tenantId, customerId)`, `(tenantId, orderId)`, `(tenantId, sku)`, and `(tenantId, eventId)` as composite keys for nodes. For two items with the same SKU yet distinct `orderItemId`, do not `MERGE` both into a single edge if per-line quantity/price must be preserved.
- Unique constraints prevent duplicate nodes with the same key, yet do not create foreign keys, enforce `PLACED_BY` cardinality per order, or verify tenant permissions.
- `MERGE` uses stable identity keys; mutable field updates require separate versioning protocols. Multi-tenant access filters both endpoints and uses the authenticated tenant.
- Event replay: a unique marker on event ID lives inside the same Neo4j transaction as the graph mutation; re-read the marker and compare hashes on duplicates. Other read models update through their own paths rather than a single cross-store commit.
- For duplicate legacy data, audit, select a canonical node, transfer valid relationships, verify, and only then create constraints. Never run an unverified short `DETACH DELETE`.
- The Java driver uses one long-lived `Driver` and per-operation sessions, handling commit/transaction retries with idempotency; business IDs remain the durable reference across systems.

**Key takeaway:** **Business identity** answers "which entity is this", **unique constraints** enforce "no two elements share a key within the defined scope", and **MERGE with transactions** coordinates creation, linking, and updates under concurrent writers. Never substitute Neo4j internal IDs for business keys, never use mutable emails as immutable identifiers, and never treat uniqueness as a substitute for authorization, idempotency, version control, or cross-store consistency.
