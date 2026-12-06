# Trade-offs of Sequential Numbers, UUIDs, and Distributed Identifiers

## Learning Objectives

After this lesson, you can:

1. Distinguish **entity identity**, **physical primary key**, and **business code**; explain why they should not be collapsed into a single concept.
2. Compare sequential integers, random UUIDs, time-ordered UUIDs, and multi-node generated IDs across uniqueness, index performance, scalability, security, and operations.
3. Choose an ID generation strategy for a Java service based on transaction boundaries, relational model, write throughput, and number of data-creation sites.
4. Spot common misconceptions: assuming sequential IDs reflect commit order, UUIDs act as authorization, or a unique ID implies an operation is idempotent.
5. Plan testing, monitoring, and schema migration of IDs without breaking record relationships.

This lesson belongs to the **Identity and Relationships** chapter of **DATA_PERSISTENCE_FUNDAMENTALS**. Choosing an ID is a persistence design decision: it affects schemas, foreign keys, queries, indexes, transactions, connection error handling, schema evolution, security, and performance of a Java application.

## 1. What Needs to Be Identified?

Suppose an order management service has a record:

```text
internal id:      182745
public_order_id:  019ab0e7-6a75-7d0c-9d3e-0f0a8b6d7011
order_number:     HN-2026-000145
tenant_id:        58e3ad91-2ab7-418b-aa24-c374be35ec79
```

The four values serve different responsibilities:

- **Internal ID**: stable identifying key of the record within the data store, commonly referenced by foreign keys.
- **Public ID**: value returned by the API to clients, which can be decoupled from how the database numbers records.
- **Business code**: order number, invoice number, or document code per business regulations, which may need dedicated formatting and numbering rules.
- **Tenant ID**: identifies data scope; can be part of a logical key or authorization predicate.

A primary key should be **stable and independent of mutable attributes** such as email, phone number, or username. Business codes may need to change or follow separate sequential rules; using a business code directly as the primary key often makes schema changes and relationship updates difficult.

**Uniqueness always has a scope.** `order_number` may be unique only *within a tenant*, while `id` is required to be unique system-wide. Rules must be expressed as data constraints, such as `UNIQUE (tenant_id, order_number)`; never rely solely on "does it already exist?" checks in Java.

## 2. Evaluation Axes When Choosing an ID

| Criterion | Question to Answer | Impact on Persistence |
| --- | --- | --- |
| Uniqueness scope | Within table, tenant, cluster, or across regions? | Primary key, unique constraints, and issuance strategy |
| Generation site | Database, central service, or each node/client? | Network round trips, availability, transactions |
| Size | 64-bit `BIGINT` or 128-bit UUID? | Size of PK, indexes, and referencing FKs |
| Ordering | Are roughly time-ascending keys needed? | B-tree locality, pagination, data generation approach |
| Write load | Single database or multiple distributed writers? | Contention, hotspots, coordination overhead |
| Information leakage | Does it reveal business scale or creation time? | API design and information security requirements |
| Languages and protocols | Do Java, SQL, JSON, and JavaScript represent it consistently? | Type mapping and data compatibility |
| Lifecycle | Are there offline imports, merges, or storage migrations? | Migration, reconciliation, and reference durability |

**No single ID type is optimal across all criteria.** While the advantages of small integers are clear in a centralized relational system, that does not automatically make them the best choice for offline devices or services creating records across multiple independent clusters.

## 3. Sequential Integers: Easy and Efficient, Yet Tied to the Issuer

An illustrative PostgreSQL schema:

```sql
CREATE TABLE orders (
    id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id    uuid NOT NULL,
    order_number text NOT NULL,
    created_at   timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, order_number)
);
```

With `IDENTITY` or a sequence, the database allocates a new number when creating a record. The application reads back the returned ID and uses it as a foreign key. Java can retrieve generated keys via JDBC `getGeneratedKeys()` or a `RETURNING id` clause depending on database and driver.

### Benefits

- A 64-bit integer has a compact footprint: `BIGINT` typically takes 8 bytes, whereas a binary UUID takes 16 bytes; this difference also propagates into indexes and tables holding FKs.
- Monotonically issued IDs tend to append new entries near the right edge of a B-tree index, which can reduce page splits and random I/O compared to fully random IDs.
- Easy to debug and query in the database; relational DBMSs typically provide direct support for `IDENTITY`/sequences.
- Fits well when a single database or an explicit numbering service is already a central component of the system.

### Misconceptions to Avoid

**Sequences do not guarantee gapless numbers.** Rolled-back transactions, sequence caching, restarts, or numbers allocated before failed writes create gaps. Never use an auto-incrementing ID to count orders or to number invoices requiring strict regulatory rules.

**Allocation order is not necessarily commit order.** Transaction A may receive ID 100 and wait; B receives 101 and commits before A. `ORDER BY id` is not an exact definition of "latest order" if business rules care about creation or completion time. Choose a timestamp field and a tie-breaking rule for identical timestamps.

**You cannot merge two independent databases just because both use local sequences.** If both sites generate 1, 2, 3…, data will collide on merge. You can partition ranges, attach namespaces, use a central allocator, or switch to distributed IDs; each option carries operational costs.

**Sequential IDs are predictable.** A client can try `/orders/182746` after `/orders/182745`. This facilitates enumeration, yet actual protection must always be **authentication and per-record authorization checks**.

### When to Use Sequential Integers

Choose `BIGINT IDENTITY` when writes primarily flow through one relational database, FK relationships are dense, compact indexes matter, and there is no requirement to generate IDs independently before reaching the database. Large systems can still use integers successfully if partitioning and ID allocation are designed properly.

## 4. UUIDs: No Need to Ask a Central Allocator

A **UUID** is a 128-bit identifier with a standard representation convention, commonly seen as a 36-character string (with hyphens), for example:

```text
d2950ad1-143f-4c6e-a0fe-cc745ce6a875
```

Use the database's **native UUID column type** when available; storing a 36-character string in `varchar` merely because the API uses JSON wastes space and makes sorting/comparison depend on string encoding.

### UUIDv4: Random

UUID version 4 uses random values for 122 bits after reserving bits for version and variant. In Java:

```java
import java.util.UUID;

UUID orderId = UUID.randomUUID(); // Java generates UUID version 4
```

Its standout advantage is that each service can **generate IDs before issuing a write**, without asking the database for a number. This is convenient when preparing events, linking newly created objects, supporting offline devices, or ingesting from multiple systems.

The collision probability of UUIDv4 generated from a proper random source is minuscule, yet **not zero**. Therefore, the database still needs a primary key or unique constraint and the system needs conflict/error handling. If the random source malfunctions or is misconfigured, the probability assumption collapses.

The downside of UUIDv4 is random key ordering. In a large B-tree index, writes can touch dispersed pages and increase cache pressure, page splits, or I/O. Actual impact varies by database, fill factor, index count, and hardware; measure against a representative workload rather than assuming UUIDv4 is always slow.

### UUIDv7: Time-Carrying and Tending to Increase

UUID version 7 uses its leading bits to encode a **Unix timestamp in milliseconds**, with the remaining bits holding version, variant, and random/counter data according to the specification. When generated properly, UUIDv7 trends upward over time, helping new inserts behave better with index structures that benefit from locality.

In return:

- The ID value can reveal approximate creation time.
- Clock drift, clock rollbacks, multiple IDs within the same millisecond, and varying monotonicity algorithms mean ID order **is not definitive proof of event or commit order**.
- It remains 128 bits wide and may require a generator library suited to your runtime version; **Java's `UUID.randomUUID()` does not generate UUIDv7**.
- Uniqueness guarantees depend on a spec-compliant generator, entropy, and multi-node coordination (if stateful counters are used).

UUIDv7 is worth considering when distributed ID generation is needed while reducing B-tree write randomness. Still rely on business timestamps and secondary keys for sorting when strict accuracy is required.

### Formats Similar to UUID

**ULID** is also 128 bits, combining a millisecond timestamp with randomness, typically encoded as a 26-character string using Crockford Base32. Canonical strings can sort lexicographically if comparison conventions stay consistent; do not assume every collation or type conversion preserves that property.

UUID, ULID, and UUIDv7 are not interchangeable merely because all are 128 bits. Standardize on a single format, column type, conversion convention, and validation across Java, database, APIs, and consumers.

## 5. Snowflake-Style Distributed IDs: Compact Yet More Complex to Operate

A family of solutions generating **64-bit IDs** across multiple nodes often packs bits as follows:

```text
| 1 sign bit | 41 time bits     | 10 worker bits | 12 sequence bits |
|     0      | millis from epoch|   worker ID    | counter/ms       |
```

This is **one typical Snowflake layout**, not a mandatory template for every library. With this layout:

- 41 millisecond bits cover roughly 69.7 years from a **chosen epoch**.
- 10 worker bits distinguish up to 1,024 active worker IDs within the same ID-issuance domain.
- 12 sequence bits support up to 4,096 IDs per millisecond per worker, provided the algorithm handles counter overflow properly.
- The ID fits in a signed `BIGINT` as long as the highest bit stays 0; Java can use `long`.

If two nodes receive the **same worker ID** during the same period, duplicate IDs can be issued. If a clock moves backward, the generator can also emit duplicates or invert order. If a worker exhausts its per-millisecond capacity, it must wait for the next millisecond or apply an explicit policy; it must never silently wrap the counter back to 0. Worker ID assignment, time synchronization, clock-skew monitoring, and restart handling are **non-negotiable**.

### Practical Trade-offs

Snowflake yields a compact `long` generated locally on multiple nodes and usually ascending in time, yet shifts cost to **generator operational infrastructure**. Simply "adding a Java library" is insufficient without defining worker ID allocation and clock-failure recovery.

For JSON and JavaScript, a 64-bit `long` can exceed JavaScript's maximum safe integer: `2^53 − 1`. If a public API exposes Snowflake IDs, represent them as **strings** so clients do not round them during parsing.

Other variants include range-allocating services, a database dispensing global sequence batches, region-prefixed identifiers, or multi-field IDs. They differ in availability during disconnects, latency, and data-merge constraints; do not lump them all under a single algorithm.

## 6. Summary Comparison

| Criterion | `BIGINT IDENTITY` | UUIDv4 | UUIDv7 | 64-bit Snowflake-Style |
| --- | --- | --- | --- | --- |
| Value size | 8 bytes | 16 bytes | 16 bytes | 8 bytes |
| Issuance site | Database / sequence | Each node | Each node with compliant generator | Each node with worker ID & clock |
| Avoiding collisions across writers | Needs coordination / range split | Very low collision odds with good entropy | Depends on compliant generator & entropy | Depends on worker ID, clock, counter |
| Roughly ascending over time | By **allocation time** | No | Trending ascending | Trending ascending |
| B-tree insert friendliness | Usually favorable | Usually poorer locality | Usually better than v4 | Usually favorable |
| Can self-generate offline | No, if DB must assign ID | Yes | Yes | Yes, with safe worker/clock setup |
| Information leakage | Can reveal order & approximate record count | Minimal leaked from ID structure | Exposes timestamp | Exposes timestamp / worker |
| Specific operational cost | Sequence / allocation point | Good random source | Generator and clocks | Worker ID distribution, clock, sequence |

This table compares only identification mechanisms. **Query throughput and index size must be benchmarked on your actual database.** Java ID-generation speed is not the whole write cost: transactions, foreign keys, secondary indexes, WAL/logs, replicas, and network overhead also apply.

## 7. How Do IDs Affect Relationships and Queries?

In relational databases, a parent table's primary key is normally duplicated into child tables:

```sql
-- PostgreSQL example; both tables consistently use UUID.
CREATE TABLE customers (
    id        uuid PRIMARY KEY,
    tenant_id uuid NOT NULL,
    email     text NOT NULL
);

CREATE TABLE orders_uuid (
    id          uuid PRIMARY KEY,
    tenant_id   uuid NOT NULL,
    customer_id uuid NOT NULL REFERENCES customers(id),
    created_at  timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_orders_customer_created
    ON orders_uuid (customer_id, created_at DESC);
```

A wider ID affects many structures: primary records, PK indexes, foreign keys, indexes on FKs, and replicated copies. Changing a primary key type mid-flight can require modifying numerous constraints and access paths.

Furthermore, **IDs do not replace relational modeling**:

- With system-wide unique `customers.id`, `orders_uuid.customer_id` references a valid customer, yet the **same-tenant** requirement still must be enforced via schema modeling or reliable business checks. If database-level enforcement is mandatory, consider a composite foreign key `(tenant_id, customer_id)` pointing to a matching unique key.
- With tenant-composite primary keys, many APIs must pass both `tenant_id` and `entity_id` to identify and route within the right scope.
- In Cassandra or wide-column stores, a UUID partition key distributes data well, yet querying by tenant/time still requires designing dedicated partition keys and clustering keys. Picking a random ID **does not automatically solve** all query patterns.

Separating **public ID** from **internal PK** is also useful when you need to change sharding, import data, or optimize internal foreign keys. However, maintaining two IDs adds a unique index and a mapping lookup step.

## 8. Java Examples: One API, Two ID Allocation Approaches

### Approach A — Database Allocates `BIGINT`

PostgreSQL:

```sql
CREATE TABLE demo_orders_identity (
    id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id  uuid NOT NULL,
    note       text NOT NULL
);
```

Java JDBC (assuming a valid `Connection` managed by a transaction layer):

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.UUID;

public final class IdentityOrderWriter {
    public long create(Connection connection, UUID tenantId, String note)
            throws SQLException {
        String sql = """
            INSERT INTO demo_orders_identity (tenant_id, note)
            VALUES (?, ?)
            RETURNING id
            """;

        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setObject(1, tenantId);
            statement.setString(2, note);

            try (ResultSet result = statement.executeQuery()) {
                if (!result.next()) {
                    throw new SQLException("INSERT did not return an id");
                }
                return result.getLong("id");
            }
        }
    }
}
```

`RETURNING` is PostgreSQL syntax, not SQL supported by every JDBC driver. On other databases, choose the appropriate syntax or `getGeneratedKeys()` per driver capabilities. The application receives the ID only after the database responds; **receiving an ID does not mean the transaction has committed**.

### Approach B — Java Generates UUIDv4 Before Writing

PostgreSQL:

```sql
CREATE TABLE demo_orders_uuid (
    id         uuid PRIMARY KEY,
    tenant_id  uuid NOT NULL,
    note       text NOT NULL
);
```

Java:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.UUID;

public final class UuidOrderWriter {
    public UUID create(Connection connection, UUID tenantId, String note)
            throws SQLException {
        UUID id = UUID.randomUUID();
        String sql = """
            INSERT INTO demo_orders_uuid (id, tenant_id, note)
            VALUES (?, ?, ?)
            """;

        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setObject(1, id);
            statement.setObject(2, tenantId);
            statement.setString(3, note);
            if (statement.executeUpdate() != 1) {
                throw new SQLException("Unexpected inserted row count");
            }
        }
        return id;
    }
}
```

In Approach B, the application knows the ID before writing, yet **must still treat the write as unconfirmed** until the transaction finishes. On timeout or connection loss after sending the statement, you cannot deduce from the exception alone whether the record exists. Explicitly define retry handling; for example, reuse the in-flight request's ID rather than generating a fresh UUID on every retry.

These JDBC examples use **text blocks**, available since Java 15 and usable directly on Java 17+. There is no requirement to adopt Snowflake for distributed ID generation; pick a proven implementation only if truly needed and backed by a worker ID allocation strategy.

## 9. Uniqueness, Idempotency, and Consistency Are Three Different Things

A new ID **does not mean a business command will happen only once**.

For instance, a client sends a "create order" request and hits a timeout. If the client retries and the server generates a different UUIDv4, the database may end up holding **two orders with different IDs for the same business intent**. Even though both keys are unique, the outcome is still wrong.

One way to handle the order creation flow:

1. The client supplies a stable `Idempotency-Key` for a business request; the server pairs that key with tenant/actor and operation scope.
2. The database enforces a unique constraint for the corresponding idempotency key alongside the request's status/outcome.
3. On retry, the server recognizes the already-processed or in-flight request and returns a consistent outcome per the API contract without creating a second entity.
4. The write path resolves race conditions via transactions, unique constraints, or appropriate coordination, never merely via "check first, then insert."

This mechanism is independent of whether the primary key is `BIGINT`, UUIDv4, or Snowflake. When writing across multiple services, consider an outbox/event deduplication or reconciliation strategy because two data stores do not naturally share one ACID transaction.

**Never use IDs as authorization.** UUIDs are harder to guess than sequential IDs, yet anyone who knows or guesses an ID can still request the resource. In the Java service layer, always verify the principal has permission for the record/tenant before returning or modifying it. For IDs containing timestamps or worker IDs, also check whether exposing ID structure violates privacy requirements.

## 10. Choosing by Scenario

### Scenario A: Internal Application with One PostgreSQL Database

An inventory system has many FK-linked tables, moderate write volume, and all writes pass through one database. `BIGINT IDENTITY` is usually a simple, economical choice. If harder-to-guess public IDs are needed, add a separate unique UUID for API exposure.

### Scenario B: Devices That Can Stay Offline for Days

A mobile app creates notes or events offline and later syncs to the server. Client-generated UUIDv4 lets objects retain their IDs during sync; business conflicts and data origin authentication must still be handled. UUIDv7 can also work if you have a reliable generator and accept device-clock effects.

### Scenario C: Multiple Services Writing at Very High Throughput

Many nodes must create IDs without round-tripping to a central database. UUIDv7 can reduce coordination demands; Snowflake shrinks key width to `BIGINT` but demands strict management of worker IDs, clocks, and counters. Base the decision on benchmarks, availability, and operational maturity—not on ID generation speed in a microbenchmark.

### Scenario D: Invoice Numbers Subject to Legal Regulations

Use a **business invoice code** issued under applicable regulations, separate from the primary key. Never promise that a database sequence or Snowflake yields a gapless sequence or reflects the exact order of completed transactions.

## 11. Changing ID Types After Data Already Exists

Switching from sequential integers to UUIDs is a major change if keys already appear in many tables, APIs, and events. A low-disruption roadmap typically includes:

1. **Inventory**: identify parent tables, FKs, indexes, logs, caches, URLs, events, and external integrations storing the old ID.
2. **Add the new key**: add a nullable column and build a unique old-ID → new-ID mapping; do not switch primary keys immediately.
3. **Controlled backfill**: populate new IDs for existing records in batches, handle errors, and verify zero duplicates or omissions.
4. **Migrate write/read paths**: roll out in stages; during transition, maintain mappings, monitor drift, and handle retries.
5. **Switch relationships and integrations**: update FKs, APIs, and consumers with backward-compatible mechanisms; verify referential integrity and event consistency.
6. **Complete cutover**: retire old identifiers only after every read and write path has switched, rollback safeguards are in place, and data is verified.

On large tables, adding constraints or building indexes can take substantial time and acquire locks depending on the DBMS. Deployment planning must account for rolling releases, application versions, backup/restore plans, and the DDL behavior of your specific database.

## 12. Design Exercise and Self-Check

**Prompt.** A sales platform currently has one central PostgreSQL database with 30 tables using `bigint` FKs. Soon, the app will let sales reps create orders offline on mobile devices, alongside order-processing services running in two regions. The public API currently uses `/orders/{id}`.

Propose answers for:

1. Should `bigint` remain the internal PK or should everything switch to UUID? State decision criteria.
2. Which ID is generated offline on mobile, and how is it mapped to the official record?
3. If Snowflake is used across two regions, who allocates worker IDs, and how are clock rollbacks and sequence overflows handled?
4. When a client sends create-order twice due to a timeout, is a unique ID enough to prevent duplicate orders?
5. If a user alters the ID in the URL to access an order in another tenant, what must the Java application do?

**Suggested answer:** You can retain `bigint` for existing internal relationships and add a unique `client_request_id`/public ID for offline sync, avoiding a massive PK migration without strong justification. The server validates idempotency keys and uniqueness constraints within tenant scope, maintains mappings from offline IDs to concrete orders, and resolves business conflicts. If choosing Snowflake, allocate non-overlapping worker IDs, monitor clocks, and block/wait on sequence overflow. Every resource query must verify principal and tenant permissions rather than relying on hard-to-guess IDs.

**Pre-finalization checklist:**

- Uniqueness scope, issuance source, and offline/disconnect behavior are defined.
- ID types stay consistent across DB, Java, JSON, and consumers; large `long`s are not rounded in JavaScript.
- PK/unique constraints exist in the database alongside conflict-handling strategies.
- Write load, PK/FK width, index speed, and key distribution have been measured on realistic data.
- Dedicated mechanisms handle idempotency, authorization, business ordering, and document numbering.
- If IDs embed timestamps or worker IDs, clock risks, metadata exposure, and operations are addressed.
- A migration and recovery plan exists for relationships, APIs, and events should IDs ever need to change.

**Practical rule:** IDs should be stable and sufficiently unique within a defined scope; business ordering, access control, transactions, and operation deduplication must be designed **separately**. In a Java persistence system, the right ID choice is one that keeps write paths, queries, relationships, and operations explainable, verifiable, and scalable.
