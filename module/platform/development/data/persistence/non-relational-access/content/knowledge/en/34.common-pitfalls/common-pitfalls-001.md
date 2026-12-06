# Assuming Every Non-Relational Store Is Schemaless or Lacks Transaction Support

## 1. A Misconception That Easily Causes NoSQL Designs to Fail

When migrating from relational databases to MongoDB, Redis, Cassandra, or Neo4j, some development teams draw two overly broad conclusions:

- **“NoSQL is schemaless”:** any data type or structure can be written without schema design, data validation, migrations, or constraints.
- **“NoSQL has no transactions”:** any changes to related data must be handled entirely by yourself, and every operation can be interleaved or lose atomicity.

Both conclusions are **false if applied across all NoSQL systems**. The truth depends on **the product, data model, specific operation, topology, version, and transaction scope**. MongoDB can validate document schemas and support multi-document transactions under suitable conditions; Redis provides atomic commands and `MULTI/EXEC`; Cassandra enforces strict CQL schemas and conditional operations like lightweight transactions; Neo4j provides ACID transactions for graph operations and schema constraints.

In the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module, the goal is to learn how Java accesses document, key-value, wide-column, and graph stores, and to evaluate indexes, consistency, transactions, scaling, and error handling. This lesson emphasizes **avoiding design decisions based on the “NoSQL” label**, and instead reading the data contract and actual capabilities of each system.

### 1.1. A Real-World Scenario

An ordering application uses:

- MongoDB to store orders and payment history.
- Redis to store caches, temporary inventory counts, and idempotency keys.
- Cassandra to store status events by tenant and day.
- Neo4j to store relationships among users, buying groups, and promotional programs.

Developer A assumes “NoSQL has no schema”, so they insert a MongoDB document missing `tenantId`; a later batch job reads the document as if that field always existed, causing failures and risking tenant data leakage. Developer B believes “NoSQL has no transactions”, so they write two related MongoDB documents with two independent statements even though the use case requires them to commit together. Developer C assumes that because Redis has `MULTI/EXEC`, a transaction spanning Redis and MongoDB can be rolled back. All three choices stem from faulty generalizations.

**Core takeaway:** two separate questions must be answered independently: **what data is allowed to exist?** and **which changes are guaranteed to succeed together or fail together?**

## 2. “Schema” Is More Than Just Tables and Columns

A schema is **a contract covering structure, types, semantics, constraints, and data access patterns**. A schema may be stored and enforced by the database, defined by the application, or exist in both places.

| Schema Type | Where Is It Expressed? | Examples |
| --- | --- | --- |
| **Storage schema** | Structure organized and decoded by the storage engine. | BSON document, Redis data type, CQL row/partition, Neo4j node and relationship. |
| **Database-enforced schema** | DDL, validator, constraint, index. | MongoDB `$jsonSchema`, Cassandra `CREATE TABLE`, Neo4j uniqueness constraint. |
| **Application schema** | Java DTO/record, codec, serializer, domain model. | `OrderRequest` must have a valid `tenantId` and a status in the allowed set. |
| **Message / API schema** | OpenAPI, JSON Schema, Avro/Protobuf, event contract. | `OrderPlacedV2` contains `eventId` and `schemaVersion`. |
| **Query / access schema** | Partition key rules, key prefixes, labels, and indexes. | Cassandra requires a partition key; Redis key `stock:{sku}:available`. |
| **Business invariants** | Rules that cannot be expressed by data types alone. | A `PAID` order cannot return to `NEW` without an appropriate refund operation. |

A “flexible schema” means certain constraints can be **defined or controlled outside the database**, not that the data has no contract. Conversely, a “fixed schema” does not mean every invariant has been checked: a Cassandra table declaring `price decimal` does not automatically prevent negative prices without business validation.

### 2.1. Schema-on-Write and Schema-on-Read

- **Schema-on-write:** checks types/constraints at write or update time. For example, a MongoDB collection validator rejects malformed documents; a CQL table does not accept values of a different type than declared.
- **Schema-on-read:** data is interpreted and validated when read. For example, Java reads an older MongoDB document and converts it from `schemaVersion=1` to the current DTO.

Both approaches **can coexist**. MongoDB can store multiple document versions while still having a validator for core fields. Cassandra has a strict table schema, whereas a `text` column containing JSON requires its own application-enforced schema. Neo4j has dynamic node properties, yet the service can still enforce properties and relationships according to a contract.

A well-designed system does not choose “strict” or “flexible” by intuition; it explicitly documents **where each constraint is validated**, how legacy data is handled, and how drift is detected.

## 3. “Transactions” Also Have Multiple Levels of Guarantees

An operation can be atomic over **a single key**, **a single document**, **a single partition**, **multiple documents in the same database**, or **a graph transaction**. Sharing the word “transaction” does not guarantee they share the same scope and properties.

Concepts to distinguish:

1. **Atomicity:** changes within the defined scope occur completely or not at all according to the system's contract.
2. **Isolation:** how far concurrent operations can observe or interfere with each other; never infer serializable isolation from the name “transaction”.
3. **Durability:** which types of failures acknowledged data survives; depends on persistence, replication, write concern, and topology.
4. **ACID Consistency:** a transaction preserves invariants managed by the model/DB, which differs from “consistency level” in distributed systems.
5. **Conditional write / CAS:** updates only when a condition on the current state holds, helping control contention; does not necessarily mean a multi-entity transaction.
6. **Multi-store distributed transaction:** updating MongoDB, Redis, Cassandra, and Neo4j as a single atomic unit; **does not appear automatically** just because they are called inside one Java method.

### 3.1. Concept Comparison Table

| System | Typical Schema / Constraints | Typical Transaction / Atomicity Guarantees | What Must **Not** Be Assumed |
| --- | --- | --- | --- |
| **MongoDB** | Flexible BSON documents; collection validation, unique indexes, codecs, and DTOs. | Single-document writes are atomic; multi-document transactions are supported on suitable topologies. | That every collection automatically has a strict schema; that a MongoDB transaction includes Redis/Cassandra. |
| **Redis** | Explicit keys and data types (string, hash, list, set, zset, stream); key/payload contract managed by the app. | Single commands are atomic under Redis's execution model; `MULTI/EXEC`, `WATCH`, and Lua support conditional command groups within their respective scopes. | That `MULTI/EXEC` rolls back like SQL; that an acknowledged Redis command is automatically durable across all failures. |
| **Cassandra** | CQL `CREATE TABLE`, column types, partition/clustering keys, and query-model constraints. | Writes have per-partition/replica semantics; conditional updates via LWT; batches have specific semantics and do not provide general SQL-style transaction isolation. | That `BATCH` is a cross-partition OLTP transaction with rollback and strong isolation. |
| **Neo4j** | Labels, relationship types, properties; indexes/constraints depending on version/edition. | ACID database transactions for graph operations within supported scope. | That no schema or transactions are needed; that a Neo4j transaction encompasses MongoDB/Redis. |

This table is a **decision guide**, not a specification of every option and version. To rely on a specific invariant, you must verify the exact API and deployment conditions of your driver/database.

## 4. MongoDB: Flexible Documents Do Not Mean Schemaless

MongoDB allows documents in the same collection to have different sets of fields; this is useful as data evolves. However, documents missing required fields, having wrong types, or holding statuses outside the allowed set can still break business logic.

### 4.1. Place Constraints Directly on the Collection When Appropriate

Example of a new collection with a JSON Schema validator for core fields:

```javascript
db.createCollection("orders", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["tenantId", "orderId", "status"],
      properties: {
        tenantId: { bsonType: "string", minLength: 1 },
        orderId:  { bsonType: "string", minLength: 1 },
        status:   { enum: ["NEW", "PAID", "CANCELLED"] },
        amount:   { bsonType: ["decimal", "null"] }
      }
    }
  },
  validationLevel: "strict",
  validationAction: "error"
});
db.orders.createIndex(
  { tenantId: 1, orderId: 1 },
  { unique: true }
);
```

This is an **example** schema for a newly created collection; in real deployments, choose an appropriate amount representation and currency rules, and do not treat `null` as valid if business rules forbid it. A compound unique index on `tenantId + orderId` prevents duplicates within that scope, but **does not itself authenticate which tenant the caller belongs to**.

Questions to answer before enabling validation:

- Does existing data already conform to the validator? If not, backfill, migration, or a transition policy is required.
- Which write paths can use the `bypassDocumentValidation` privilege? Restrict bypass privileges unless truly necessary.
- The validator checks *which fields exist and their types*; the domain service must still enforce state transitions, tenant authorization, and multi-entity invariants.
- `validationLevel` and `validationAction` have different modes; do not assume all historical writes are rejected if a non-strict mode is configured.
- Indexes carry storage/write overhead; verify query shapes and uniqueness against real data.

### 4.2. Java DTOs and Codecs Are Still Schema

Spring/Java example:

```java
record CreateOrderRequest(
    String orderId,
    String status,
    BigDecimal amount
) {}

record OrderDocument(
    String orderId,
    String tenantId,
    String status,
    BigDecimal amount,
    long schemaVersion
) {}
```

The request does not allow the caller to supply `tenantId` to self-assert permissions. The service obtains the tenant from the authenticated context, validates `orderId`, `status`, and `amount`, and maps allowed fields to the document. When reading older documents, the application must have a policy for `schemaVersion`, missing fields, changed types, and invalid data.

Even though a document may contain new fields, `ObjectMapper`/MongoDB codecs can have different rules for unknown fields or type mismatches. Successful deserialization does not prove the data satisfies business rules.

### 4.3. MongoDB Supports Multi-Document Transactions

MongoDB writes to a single document atomically in a single operation. When a use case must update **two documents/collections at once**, MongoDB also supports multi-document transactions under suitable topology/version conditions (for example, a supported replica set or sharded cluster).

Illustrative Java Driver code:

```java
TransactionOptions options = TransactionOptions.builder()
    .readConcern(ReadConcern.SNAPSHOT)
    .writeConcern(WriteConcern.MAJORITY)
    .build();

try (ClientSession session = mongoClient.startSession()) {
    session.withTransaction(() -> {
        orders.insertOne(session,
            new Document("_id", orderId)
                .append("tenantId", trustedTenantId)
                .append("status", "NEW"));

        auditEntries.insertOne(session,
            new Document("orderId", orderId)
                .append("event", "CREATED"));

        return null;
    }, options);
}
```

Variables and imports depend on the driver/application; `mongoClient` is assumed to be configured with a topology that supports transactions. The MongoDB Driver has a retry mechanism depending on the transaction error category, so **the `withTransaction` callback can be executed multiple times**. Do not send emails, call payment gateways, or publish non-idempotent events inside the callback assuming it runs only once.

Transactions do not exempt you from designing indexes, access control, timeouts, and resource limits; multi-document transactions carry overhead and are not automatically better than a well-modeled single-document aggregate. Nor do they guarantee atomicity with Redis, Cassandra, or Neo4j.

## 5. Redis: No SQL Tables, Yet Still Has Types, Contracts, and Atomicity

Redis has no table schema in the traditional sense, yet every key has a **data type** and each command has clear applicability rules. Calling `HGET` on a key that is not a hash fails with a type error; reading JSON values in Java still requires a schema and validation.

### 5.1. Key Naming Is Also Part of the Schema

A key contract:

```text
order-cache:v2:tenant:{tenantId}:order:{orderId}
inventory:v1:sku:{sku}:available
idempotency:v1:tenant:{tenantId}:request:{requestId}
```

You must define:

- The Redis type of each key (`string`, `hash`, `stream`...), value units, serializer, and version.
- TTL, eviction policy, and the authoritative data source if a key is lost.
- Rules for verifying tenant/owner; never read another tenant's key just because a client knows the key format.
- Valid value states, parse error handling, and how to migrate older cache versions.
- Which keys require atomic updates and whether they must reside in the same hash slot in Redis Cluster.

Example using Lettuce to manipulate a hash:

```java
RedisCommands<String, String> cmd = connection.sync();

String key = "order-cache:v2:tenant:" + canonicalId(trustedTenantId)
           + ":order:" + canonicalId(orderId);

cmd.hset(key, Map.of(
    "status", "NEW",
    "schemaVersion", "2"
));

Map<String, String> fields = cmd.hgetall(key);
if (!"2".equals(fields.get("schemaVersion"))) {
    throw new IllegalStateException("Unsupported cache format");
}
```

`canonicalId(...)` is an application-defined helper; `trustedTenantId` comes from the authenticated source. The type/version contract at the Java layer exists even though Redis does not enforce a rigid column table.

### 5.2. Single Commands and Redis Transactions

- `INCR` and many single commands execute atomically under Redis semantics: multiple clients cannot interleave **within a single command**.
- `MULTI`/`EXEC` queues a group of commands to execute sequentially without commands from other clients interleaving within the executing node's scope.
- `WATCH` supports **optimistic concurrency**: checking whether watched keys changed before `EXEC` to abort a competing transaction.
- Lua scripts enable multi-step server-side check-and-update execution atomically within valid key and node scopes.

**Do not confuse with SQL rollback:** Redis `MULTI/EXEC` does not provide general rollback when an already-executed command encounters a runtime error. A Lua script can also leave behind changes performed before a runtime error, even though other clients do not interleave with the script. Validate types, preconditions, and parameters before performing multi-step operations; do not design around an implicit rollback capability.

In Redis Cluster, multi-key operation groups must satisfy the corresponding **same hash slot** requirement, otherwise you may encounter `CROSSSLOT` or other limitations. Placing all keys into the same slot purely for transaction convenience risks creating a hot slot.

### 5.3. Atomic Does Not Mean Durable

Suppose `INCR stock:reserved` returns success. That alone does not guarantee the increment survives every node/power failure, because Redis persistence and replication have their own configurations and trade-offs (`RDB`, `AOF`, asynchronous replication...). A write can be atomic during execution yet still fail to meet business durability requirements.

For balances, payments, or strict inventory, identify the authoritative system of record and a reconciliation strategy in case Redis loses keys or fails over. Do not turn Redis into a ledger simply because Redis has `MULTI/EXEC`.

## 6. Cassandra: Strict CQL Schemas and Specifically Scoped Transactions

Cassandra is called wide-column NoSQL, yet it is **not a “schema-free” database**. CQL defines tables, column types, partition keys, and clustering columns. This structure governs efficient queryability, data distribution, and read/write scope.

### 6.1. A Query-Driven Table Design

```sql
CREATE TABLE orders_by_tenant_day (
    tenant_id text,
    day_bucket date,
    created_at timestamp,
    order_id uuid,
    status text,
    amount decimal,
    PRIMARY KEY ((tenant_id, day_bucket), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

Meaning:

- `(tenant_id, day_bucket)` is the **partition key**; rows for a tenant on a given day are placed in the same logical partition.
- `created_at, order_id` are **clustering columns**, defining ordering and query shape within the partition.
- `status` and `amount` have CQL types; data cannot freely change structure like arbitrary JSON.
- The schema must match the queries to be served; queries missing the partition key can cause costly scans/filtering or fail to run as intended.
- Cassandra does not automatically enforce every domain invariant: `status text` can still hold an invalid string if code does not validate it.

If the application needs to query orders by `order_id` across all tenants/days, you may need an additional query-specific table or suitable index; do not assume a single RDBMS-like table will be optimal for every access pattern.

### 6.2. Lightweight Transactions (LWT): CAS for Conditional Operations

Cassandra supports **conditional writes** via syntax such as `IF NOT EXISTS` or `IF column = value`, commonly called **lightweight transactions**. This is useful for creating a unique value or performing a conditional state transition within supported scope.

```sql
CREATE TABLE reservations_by_id (
    tenant_id text,
    reservation_id uuid,
    status text,
    PRIMARY KEY ((tenant_id), reservation_id)
);

INSERT INTO reservations_by_id (
    tenant_id, reservation_id, status
) VALUES (?, ?, ?)
IF NOT EXISTS;
```

With Java Driver 4.x, an example checking a conditional insert:

```java
PreparedStatement statement = session.prepare(
    "INSERT INTO reservations_by_id " +
    "(tenant_id, reservation_id, status) VALUES (?, ?, ?) " +
    "IF NOT EXISTS"
);

ResultSet result = session.execute(
    statement.bind(trustedTenantId, reservationId, "NEW")
);

if (!result.wasApplied()) {
    throw new IllegalStateException("Reservation already exists");
}
```

`wasApplied()` indicates whether the conditional write was applied according to Cassandra's response. This is **not** an arbitrary multi-table transaction: you must account for partition scope, conditions, consistency, and Paxos/LWT overhead for the version in use.

LWT incurs consensus overhead and higher latency than regular writes in many workloads. Do not apply it to every insert just to feel “ACID”.

### 6.3. BATCH Is Not Equivalent to SQL-Style Transactions

Cassandra `BATCH` is useful in certain cases to group mutations and provide batch-type write semantics, but it lacks general multi-row/multi-table isolation and rollback like RDBMS transactions. With a **logged batch**, the batchlog mechanism helps ensure mutations are eventually applied according to system capabilities/conditions; it does not guarantee other readers will never observe intermediate states across partitions. An **unlogged batch** across multiple partitions lacks the atomicity guarantee of a logged batch.

A very large batch spanning many partitions can also increase coordinator load, latency, and network traffic; it is not a trick to arbitrarily boost throughput. Writing multiple rows within a single partition or combining with CAS conditions has specific rules and requires checking the documentation for your exact version.

In addition:

- **Consistency levels** like `ONE`, `LOCAL_QUORUM`, and `QUORUM` specify replica response requirements for reads/writes; they are not equivalent to SQL transaction isolation levels.
- **TTL** and tombstones affect how data expires and read overhead; they are not an automatic rollback mechanism.
- Even with high write consistency, you must still handle timeouts and **ambiguous outcomes**: a client cannot conclude a write did not happen merely because no ack arrived.

## 7. Neo4j: Flexible Graph With Schema/Constraints and ACID Transactions

Neo4j represents data using **nodes, labels, relationships, and properties**. It offers flexibility in properties and relationship structure, while still supporting **indexes and constraints** to control identity and queries.

Cypher example:

```cypher
CREATE CONSTRAINT order_id_unique IF NOT EXISTS
FOR (o:Order) REQUIRE o.id IS UNIQUE;
```

Constraint capabilities and syntax must be verified against your actual **Neo4j version/edition**; some constraint types require an appropriate edition. If per-tenant uniqueness is needed, you can use a composite business key (`tenantId + orderId`) and a version-appropriate constraint/index rather than adding only `id` and assuming the entire context is protected.

### 7.1. Graph Transactions Truly Exist

A use case that must create an order and an ownership relationship within **the same Neo4j database** can place them in a single transaction:

```java
try (Session session = driver.session()) {
    session.executeWrite(tx -> {
        tx.run("""
            MATCH (u:User {id: $userId, tenantId: $tenantId})
            CREATE (o:Order {
                id: $orderId,
                tenantId: $tenantId,
                status: 'NEW'
            })
            CREATE (u)-[:PLACED]->(o)
            """,
            Map.of(
                "userId", trustedUserId,
                "tenantId", trustedTenantId,
                "orderId", orderId
            )
        ).consume();

        return null;
    });
}
```

`executeWrite` manages the transaction per the driver API; the callback can be retried in certain retry scenarios. Therefore, never send emails, invoke payment services, or write non-idempotent side effects to Redis inside the callback assuming they commit/roll back together with Neo4j.

If no `User` matches in `MATCH`, this illustrative Cypher query can create **0 orders** without throwing an exception. The service must verify result counters and handle missing users per the business contract while preserving tenant authorization checks. An atomic transaction does not turn a query missing logical checks into a correct one.

### 7.2. A Graph Transaction Does Not Cover External Data Sources

A Neo4j transaction guarantees node/relationship changes within the scope of that Neo4j transaction. It cannot automatically roll back an `INSERT` in Cassandra or a `SET` in Redis that has already executed. External coordination mechanisms such as outbox, sagas, idempotent event handlers, and reconciliation are needed.

**Mistake to avoid:** believing a graph has no schema and therefore letting arbitrary labels/relationship types come directly from user payloads and concatenating them into query strings. A flexible schema still requires data-model allowlists, parameterized values, authorization checks, and traversal bounds.

## 8. Placing Guarantees Side by Side to Choose the Right Tool

| Business Need | MongoDB | Redis | Cassandra | Neo4j |
| --- | --- | --- | --- | --- |
| Field/type validation on write | Validator, typed mapping, unique index. | Key/data type + DTO/schema validator in app. | CQL types/table/primary key. | Labels/properties + constraints and app validation. |
| Single-entity atomicity | Single-document write. | Single command, conditional script. | Mutation per key/partition semantics; check conditions and consistency. | Operations inside a graph transaction. |
| Multiple entities in one store | Multi-document transaction if topology supports it. | `MULTI/EXEC`/Lua within node/slot scope; **no general rollback**. | `BATCH`/LWT with specific semantics, **not general transactions**. | ACID transaction within a Neo4j database. |
| Preventing concurrent update races | Version/conditional filter, unique index, transaction. | `WATCH`/CAS script, atomic commands. | LWT/`IF` condition. | Transactions + constraints + concurrency control. |
| Atomic commit across MongoDB + Redis + Cassandra + Neo4j | Not built-in. | Not built-in. | Not built-in. | Not built-in. |
| Crash durability | Depends on write concern, replication, backups, and topology. | Depends on persistence/replication/failover. | Depends on consistency, replication, commitlog, and topology. | Depends on transactions/cluster/backups and topology. |

This table helps you ask the right questions before writing code. If an invariant lives within **one MongoDB aggregate**, a single-document model can be simpler than a multi-document transaction. If you need to record a unique event by reservation ID in Cassandra, LWT may fit; if you must roll back multiple business actions across stores, LWT does not solve that.

## 9. Schema Flexibility Requires a Data Evolution Strategy

When people say “MongoDB/Neo4j are flexible”, it is tempting to edit today's code and leave old data to stay compatible on its own. Yet in a long-lived system, at any moment there can exist:

- MongoDB documents from version 1 missing a new field.
- Redis cache JSON version 1 while the new Java service expects version 2.
- A Cassandra table with a newly added column that older writers do not yet populate.
- A Neo4j graph with new nodes missing a relationship required by a new query.
- Event producers and consumers deployed at skewed versions.

An **expand → migrate → contract** cycle reduces incidents:

1. **Expand:** add new fields/columns/indexes/decoders backward-compatibly; keep supporting old data.
2. **Deploy compatible readers:** read both old and new versions with **business-defined** defaults, never filling security fields with overly permissive values.
3. **Deploy new writers:** write the new schema/`schemaVersion`, while respecting the transition period.
4. **Controlled backfill:** convert old data in batches with load throttling, error tracking, and completion metrics.
5. **Validate invariants:** verify existing data and write paths no longer violate the new contract.
6. **Contract:** remove old decoders/schemas and tighten validators/constraints only when safe for all active consumers.

Example versioned cache keys:

```text
order-cache:v1:tenant-a:order-1
order-cache:v2:tenant-a:order-1
```

Creating v2 cache entries does not migrate v1 data automatically; you need a valid fallback or policy-driven v1 invalidation. With Redis Cluster, also account for key/slot distribution and hotspot risk. With Cassandra, changing a primary key usually means creating a new table and migrating data, not just running `ALTER TABLE`.

**Do not equate schema evolution with dropping validation.** If a field is absent in an old document, the service must decide how to transform or reject it in a controlled way—never default `isAdmin=true` or assign a default tenant dangerously.

## 10. Example: Misunderstanding Transactions Causes Cross-Store Drift

Suppose an “order placement” use case consists of four steps:

1. Save the order to MongoDB.
2. Decrement projected inventory in Redis.
3. Emit an order event so Cassandra stores history.
4. Update the order–customer relationship in Neo4j.

If the code runs:

```java
mongoOrders.insert(order);
redisInventory.decrement(sku);
cassandraEvents.append(orderEvent);
neo4jGraph.linkOrderToCustomer(order);
```

then no single transaction covers all operations. If step 3 times out, you cannot simply call `rollback()` and expect steps 1 and 2 to undo automatically. Even a timeout may be an **unknown outcome**: the command committed on the database side, but the client never received the response.

### 10.1. Outbox Pattern With a Clear Source of Truth

```mermaid
sequenceDiagram
    participant API as Java Order Service
    participant M as MongoDB
    participant R as Outbox Relay
    participant C as Cassandra Consumer
    participant N as Neo4j Consumer
    participant K as Redis Cache
    API->>M: Transaction: order + outbox event
    M-->>API: Commit result
    R->>M: Poll/change stream outbox
    M-->>R: Event with stable ID
    R->>C: Publish/consume event
    R->>N: Publish/consume event
    R->>K: Invalidate cache
    Note over C,N: Consumers must be idempotent and maintain checkpoints
```

This pattern assumes MongoDB is the **source of truth**, and the order plus outbox event are committed in **the same MongoDB transaction** or an atomic single-document design where suitable. It does not provide end-to-end exactly-once across the entire system; the relay can redeliver, consumers can receive duplicates, and read models will lag.

Required conditions:

- Every event has a clearly defined `eventId`, `orderId`, and version or sequence.
- Cassandra/Neo4j/Redis consumers do not apply duplicate side effects for the same event when business rules forbid it.
- Persist durable checkpoints/offsets to replay after disconnects; checkpoints and effects need mechanisms to prevent “acked but not processed”.
- When projections lag, the API explicitly decides whether eventual consistency reads are allowed or whether to wait for a checkpoint.
- When confirming strict payments/inventory, do not treat the Redis cache as sole evidence; define the authoritative store and reservation rules.

### 10.2. Sagas and Compensation Are Not ACID Rollback

A **saga** orchestrates multiple operations that can have compensating actions, such as cancelling a reservation if order creation fails. However, compensation is not atomic rollback:

- Emails or shipments may already have been triggered and cannot be “undone” like a local write.
- Compensating steps can also fail and require retries/idempotency.
- Before compensation completes, stores may expose intermediate states.
- You need saga state visibility, processing deadlines, event versioning, and manual reconciliation procedures for edge cases.

Use a saga when the business **accepts controlled intermediate states** and explicitly designs recovery. Do not pick a saga solely because you believe all NoSQL databases lack internal transactions.

## 11. Avoiding “One Piece of Data, Two Definitions of Truth” in Java

When data can live in multiple places, the question is not just whether transactions exist, but also **where and when constraints are checked**.

Consider “only the owner may view an order”:

- A MongoDB validator checks that `tenantId` is a string, but **does not authenticate the caller**.
- Redis cache holds `orderId` and JSON, but does not know who is reading the cache key.
- A Cassandra CQL table has `tenant_id` in its partition key, yet the driver can query another tenant if the service binds the wrong parameter.
- A Neo4j uniqueness constraint enforces IDs, but does not know which relationships are authorized for viewing.

A safe read flow:

```java
Optional<OrderView> findOrder(
        String orderId, AuthenticatedPrincipal principal) {

    String tenantId = principal.tenantId(); // Trusted source

    return repository.findByIdAndTenantId(orderId, tenantId)
        .filter(order -> authorization.canRead(principal, order))
        .map(order -> new OrderView(
            order.id(), order.status(), order.total()));
}
```

These interfaces/records represent application contracts to be implemented. **Schemas and transactions do not replace authorization.** When adding indexes/partition keys or changing cache formats, ensure tenant/owner scoping remains intact.

Multiple layers of defense can be used: DTO validation, domain rules, DB validators/constraints, conditional updates/transactions, redacted logging, and integration tests. Each layer catches a different class of bugs; no single layer covers everything.

## 12. Asking the Right Questions When Choosing a Database for a Use Case

Before designing data or transactions, list out:

1. **What is the aggregate?** An order, a shopping cart, a graph relationship, or multiple data sources?
2. **What invariants must be protected?** E.g., no duplicate reservations, no negative inventory, only valid payment state transitions.
3. **What atomicity scope is required?** Single document, single key, single partition, multiple documents, or multiple stores?
4. **What are the concurrency conditions?** One writer or thousands of writers updating one key; do you need unique constraints or compare-and-set?
5. **What read consistency is sufficient?** Read-your-writes, causal, snapshot, quorum, or is eventual consistency acceptable?
6. **What durability failures must it survive?** Process crash, node loss, zone loss, full-cluster loss, accidental deletion?
7. **Where is the schema enforced?** Database DDL/validator, serializer, API, domain service; how is invalid legacy data handled?
8. **What are the query patterns and shard/partition keys?** Are there hot keys, oversized partitions, or scatter-gather at scale?
9. **Retry/idempotency?** What state can a timeout leave behind; can clients safely repeat commands?
10. **Migration/observability?** Need to measure validation errors, constraint violations, transaction retries, LWT contention, and cache format mismatches.

Answer using evidence from your **specific version and deployment**. A marketing “ACID/no schema” table or a Java framework name is not enough to decide.

## 13. A Test Suite to Disprove Both Misconceptions

Do not test only the happy path. Each store needs cases for **malformed data**, **contention**, **mid-flight failures**, and **recovery** to verify actual boundaries.

| System | Schema Tests | Atomicity / Concurrency Tests | Failure & Recovery Tests |
| --- | --- | --- | --- |
| **MongoDB** | Insert missing `tenantId`/wrong type rejected by validator. | Two inserts in the same transaction; rollback on intentional error. | Interrupt mid-transaction, retry/ambiguous commit, and verify no duplication. |
| **Redis** | `HGET` on a string key raises type error; wrong JSON version rejected by app. | Concurrent `INCR` clients; `WATCH` detects concurrent edit; guarded script. | Verify `MULTI/EXEC` does not roll back like SQL; test cache loss and replay. |
| **Cassandra** | CQL rejects wrong types/columns; queries specify valid partition key. | `IF NOT EXISTS`: two clients create same reservation, at most one applied. | Test ambiguous timeouts, batch semantics, and data across replicas/consistency levels. |
| **Neo4j** | Constraints/indexes block duplicate keys as configured. | Create node + relationship in transaction, intentionally throw to roll back. | Callback retry, verify partial relationships not created; failover and post-commit reads. |
| **Multi-store** | Incompatible event/DTO versions handled cleanly. | Never assume one DB's transaction rolls back another store. | Duplicate event relay, consumer mid-crash, reconciliation of projections and cache. |

### 13.1. MongoDB: A Negative Test for Document Validation

```java
Document invalid = new Document("orderId", "order-17")
    .append("status", "NEW"); // Missing tenantId

assertThrows(MongoWriteException.class,
    () -> orders.insertOne(invalid));
```

This test assumes `orders` is a collection **with strict/error validation enabled** as shown earlier and without bypass privileges. Project-appropriate JUnit/driver imports must be added. If the assertion fails because the insert succeeds, check whether the validator was not created, validation mode is permissive, or the insert hit a different collection—rather than concluding MongoDB “has no schema”.

### 13.2. Cassandra: Testing CAS With Two Concurrent Clients

Spin up two sessions/workers concurrently attempting to insert `(tenantId, reservationId)` with `IF NOT EXISTS`. Expectation: **at most one** operation is applied; ultimately one record holds a valid value. Measure latency under contention to evaluate LWT cost. Use the same keyspace, partition key, and a suitable test topology; do not attempt to prove this with a fake repository.

### 13.3. Neo4j: Rollback When Throwing Inside a Transaction

Inside an `executeWrite` callback, create a test node and relationship, then intentionally throw an exception before the callback completes. Afterwards, query in a new session: the node/relationship from the failed transaction must **not exist**. The fact that callbacks can be retried for transient errors must be factored into error type selection and test conditions.

### 13.4. Redis: Distinguishing Atomicity From Rollback

Create a fixed string value. Run `MULTI` containing one command incrementing a valid key and one command performing an invalid-type operation on the string key, followed by `EXEC`. Observe the command error and actual data; do not assert that every change prior to the error was rolled back. Run on an isolated test Redis instance using unique key prefixes and clean up afterward.

### 13.5. Testing Multi-Store Transactions via Failure Injection

Execute the workflow writing to MongoDB, then **intentionally** fail Redis/Cassandra/Neo4j. The expected behavior is not “MongoDB rolls back automatically”, but that the business state transitions to retry/compensation/reconciliation per the design. Record the event ID, retry count, final state, and deduplication behavior.

## 14. Notable Anti-Patterns

| Anti-Pattern | Consequence | Alternative |
| --- | --- | --- |
| “MongoDB is schemaless so no validator is needed.” | Wrong-type or missing-field documents spread to multiple consumers. | Suitable validator, DTO/domain validation, and legacy data migration. |
| “Cassandra is NoSQL so any column can be added freely at write time.” | Query/schema mismatch, poor scalability, and potential CQL errors. | Design tables/partition/clustering keys around access patterns. |
| “Neo4j graphs are flexible so no uniqueness constraints are needed.” | Duplicate nodes/relationships and skewed query semantics. | Version/edition-appropriate constraints/indexes and business checks. |
| “Redis is a byte map; any serializer works.” | Type mismatches, broken cache versions, or unsafe deserialization. | Clear key/DTO/schema versions, safe serializers, TTLs, and validation. |
| “All NoSQL is eventually consistent.” | Wrong read/write choices; failure to leverage available guarantees. | Choose read/write concern, consistency, and isolation per system. |
| “NoSQL has no transactions so write two MongoDB collections independently.” | Half-written data when one command fails. | Appropriate transaction or single-document aggregate design. |
| “Redis `MULTI/EXEC` rolls back errors like SQL.” | Partial changes persist after runtime errors. | Validate upfront, use properly scoped CAS/scripts, and compensate when needed. |
| “Cassandra `BATCH` = multi-table SQL transaction.” | Wrong isolation assumptions, extra load, and dirty intermediate reads. | Understand batch semantics; use LWT for CAS or redesign. |
| “If Neo4j transaction commits, Redis commits too.” | Drift between graph and cache/source of truth. | Outbox, projections, invalidation, and idempotency. |
| “Using transactions eliminates the need for idempotency.” | Retries/ambiguous outcomes cause duplicate external side effects. | Stable IDs, unique constraints, and explicit retry semantics. |
| “Fixed schemas cannot be changed.” | Rushed migrations or unmanaged parallel models. | Expand/migrate/contract, versioned DTOs, and controlled backfills. |

## 15. Review Process for Schema and Transaction Design and Changes

When reviewing a feature that uses NoSQL, require a concise yet verifiable design sheet:

**Data:** list of entities/aggregates, required fields, types, versions, authoritative source, retention, and owner/tenant scope. Specify which constraints live in the database and which live in Java.

**Access:** query shapes, partition/shard keys or index/label paths; expected cardinality, hotspots, time ranges, and query limits.

**Transactions:** which writes must commit together, database-supported scope, isolation/concurrency, timeouts, retries, ambiguous outcomes, and idempotency mechanisms. If spanning multiple stores, define the eventual consistency window, outbox/saga, and reconciliation.

**Deployment:** migration/backfill for old data, schema rollback strategy, feature flags, and producer/consumer compatibility checks. Never roll out strict validators before verifying whether existing data conforms.

**Testing:** schema violations, CAS/uniqueness, concurrency, rollbacks, failure injection, failover, and tenant-isolation checks. Test against real databases when proving driver behavior.

**Observability:** track validation failures, duplicate keys, transaction retries, conditional-write contention, locks/timeouts, schema version mismatches, cache misses, and query latency. Never log raw payloads or sensitive data just to diagnose schema errors.

A good review asks: **“If step two fails, does step one stay or disappear? What mechanism proves it?”** and **“At which layer is malformed data blocked, and by which test case?”**

## 16. Capstone Exercise

**Context:** A Java project is building a reservation feature. MongoDB stores `Reservation` and audit entries, Redis caches seat availability, Cassandra stores event history, and Neo4j stores co-booking group relationships. The team plans to omit all validators, cache objects using Java native serialization, and wrap everything in a `@Transactional` method treating all four stores as one shared transaction.

Fix that design:

1. **Create a schema table:** describe required fields, data types, versions, and validation layers for each store; propose MongoDB constraints, Redis key structures, Cassandra tables with partition/clustering keys, and graph constraints.
2. **Define aggregates:** distinguish `Reservation`, audit, cache, events, and relationships; choose which operations must truly be atomic.
3. **Choose MongoDB transactions:** if `Reservation` and audit must commit together, use a valid transaction or an appropriate embedded-event document model; state topology requirements and costs.
4. **Evaluate Redis:** implement a seat-count update using an appropriately scoped atomic command or CAS; explain why `MULTI/EXEC` does not automatically roll back and why Redis cache entries can be lost on failover.
5. **Evaluate Cassandra:** write a CQL schema and an `INSERT ... IF NOT EXISTS` for a suitable reservation/event; explain LWT/`BATCH` and consistency-level limitations.
6. **Evaluate Neo4j:** define ID/relationship constraints, write a transaction creating nodes and relationships; specify what happens if `MATCH` finds no node.
7. **Design outbox/replay:** identify the authoritative data source, event IDs, checkpoints, idempotency, and how to handle Cassandra/Neo4j consumer failures.
8. **Schema migration:** plan version 1/2 readers, adding new fields, backfilling, and tightening validation once data is ready.
9. **Negative testing:** construct missing-field payloads, type errors, two competing writers, mid-transaction failures, ambiguous timeouts, stale cache formats, and duplicate events; specify PASS/FAIL criteria.
10. **Trade-off report:** when strong transactions are genuinely required, when eventual consistency is acceptable, and the latency/scalability cost of each choice.

**Passing criteria:** the learner distinguishes flexible schemas from having no data contract; accurately states the guarantees of MongoDB, Redis, Cassandra, and Neo4j by scope/version; uses appropriate validators, constraints, conditional writes, or transactions; never infers cross-store atomicity; and includes migrations, concurrency tests, and business-consistent recovery mechanisms.
