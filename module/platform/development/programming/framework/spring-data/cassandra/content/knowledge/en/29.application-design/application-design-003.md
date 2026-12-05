# Aggregate Boundaries and Constraints Within a Partition

When designing applications with **Spring Data Cassandra**, the crucial decision is not merely which table a Java entity maps to. We must also answer: **which states must change consistently together, who holds the authority to decide a valid transition, and which partition key distributes the data?** This is where the Domain-Driven Design (DDD) concept of an **aggregate** meets Apache Cassandra's distributed model.

An **aggregate** is a cluster of domain objects sharing an **invariant boundary**: external callers may only mutate state through operations permitted by the aggregate. A **Cassandra partition**, by contrast, is a storage/routing scope determined by the partition key. The two concepts are related, yet **not synonymous**. Placing multiple rows in the same partition does not automatically turn them into a transaction enforcing every business constraint; splitting an aggregate across multiple partitions does not mean Cassandra will automatically coordinate atomic updates for you.

This lesson belongs to the **Application Design** chapter of the `SPRING_DATA_CASSANDRA` module: connecting aggregate thinking, entity mapping, repositories, `CassandraTemplate`, `CqlTemplate`, and CQL with **partition keys, consistency, lightweight transactions (LWT), read models, and performance**. The focus is on choosing a sound **decision boundary** for business rules and recognizing where multi-step workflows are needed instead of a single simple write.

## 1. How Does an Aggregate Differ from a Partition?

| Perspective | DDD Aggregate | Cassandra Partition |
| --- | --- | --- |
| Defined by | Business invariants and behavior | **Partition key** in CQL |
| Goal | Keep business state valid across commands | Routing, colocation, and efficient query support |
| "Root" concept | Aggregate root controls mutations | No built-in DDD root concept in Cassandra |
| Concurrency rules | Determined by application/update protocol design | Cassandra provides read/write semantics and LWT with specific scopes and limits |
| Multi-object relationships | May contain related entities/value objects | A partition can hold multiple clustering rows |
| Size limits | Bounded by business complexity and contention | Also bounded physically by partition size, hot spots, paging, and compaction |

An aggregate **does not have to** be crammed into a single row. However, if an invariant requires **atomically** comparing and updating state, the Cassandra architecture must establish a **single decision point** capable of enforcing that condition, rather than hoping independent writes across multiple tables always finish together.

For example: "A seat for a showtime can be held by at most one person" is an invariant. "Fetch the 30 most recent tickets of a user" is an access pattern. Those two requirements may need **two different tables**: one table deciding seat reservation ownership, and another serving the user's listing.

## 2. Partition Key Is a Routing Boundary, Not an Automatic Transaction Lock

Cassandra distributes partitions based on the token of the **partition key**. Given the full key, the coordinator locates the responsible replicas; given only regular columns, Cassandra cannot naturally use an efficient read path.

An order-reading table:

```sql
CREATE TABLE orders_by_tenant_day (
    tenant_id     text,
    order_day     date,
    created_at    timestamp,
    order_id      uuid,
    status_code   text,
    total_minor   bigint,
    PRIMARY KEY ((tenant_id, order_day), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id DESC);
```

In this table:

- `(tenant_id, order_day)` is the **composite partition key**.
- `(created_at, order_id)` are the **clustering columns**; orders within the same day/tenant can be read in order.
- Two distinct `order_id` rows inside the same partition **do not become a single aggregate** merely by sitting next to each other in storage.

```sql
SELECT created_at, order_id, status_code, total_minor
FROM orders_by_tenant_day
WHERE tenant_id = ?
  AND order_day = ?
LIMIT 30;
```

This query is valid and has a clear read path. Yet if a business rule states **"do not sell more than 10 tickets in the same day,"** placing all tickets in the same partition **does not automatically enforce the limit of 10**. Two writers can both read a total of 9 and both insert another ticket. You need a **conditional decision protocol** or another coordination architecture.

### A Distinction Worth Remembering

**Data locality** helps query related rows via the same partition key. **Business atomicity** requires a change to succeed only if the business condition holds at the decision point. Cassandra offers tools such as conditional writes/LWT, but you must actively design **the keys and state being checked**.

## 3. Start from Invariants, Not Entity Lists

Let's use a booking application as our running example:

> For a given tenant, resource, and UTC time slot, at any point in time at most **one valid claim** may hold or confirm that slot.

Before writing tables, clarify:

1. **How is a slot defined?** For example, `2026-11-25T10:00:00Z` denotes a 15-minute window; every writer must normalize timestamps identically.
2. **Where does the "at most one" constraint apply?** Per tenant/resource/slot, or per resource across all tenants?
3. **Who is the owner?** An authenticated `owner_id` and a token identifying the hold attempt.
4. **What are valid states?** `HELD`, `CONFIRMED`; when is release permitted?
5. **How is expiration handled?** Lease duration, expiry worker, retries, clock skew.
6. **Can hold ownership change hands?** If so, stale requests must not cancel/confirm a newer generation's claim.

Each answer shapes **the canonical key, conditional predicate, and data model**, not just annotations on a Java class.

## 4. Choose a Canonical Row as the Decision Point

For the invariant "one claim per slot," you can use a table where **each slot corresponds to exactly one row**:

```sql
CREATE TABLE slot_claim_by_key (
    tenant_id       text,
    resource_id     uuid,
    slot_start_utc  timestamp,
    reservation_id  uuid,
    owner_id        uuid,
    claim_token     uuid,
    status_code     text,
    held_until      timestamp,
    version         bigint,
    PRIMARY KEY ((tenant_id, resource_id, slot_start_utc))
);
```

The entire `(tenant_id, resource_id, slot_start_utc)` acts as both the **composite partition key** and the **full primary key** (no clustering columns). Two calls competing for the same slot must target **the exact same key**. If two producers normalize timestamps differently—for instance, one uses 10:00 and another uses 10:01 for the same 15-minute block—they hit **two different partitions**, and no LWT can deduce they refer to the same slot.

`reservation_id` and `claim_token` are **not in the primary key** of the decision table: if each owner had a separate key, both could successfully create claims for the same resource.

| Attribute | Role |
| --- | --- |
| `tenant_id, resource_id, slot_start_utc` | Identifies **the unit of contention** |
| `reservation_id` | Links to the broader reservation workflow |
| `owner_id` | Holder; must be authenticated at the application layer |
| `claim_token` | Distinguishes **claim generations** on the same key |
| `status_code` | State of the claim |
| `held_until` | Business deadline; not automatically an atomic wall-clock condition |
| `version` | Version for CAS when the business needs conditional renewals or updates |

**Design mindset:** keep **proof of slot ownership** in one canonical row rather than using a listing table or secondary index as the uniqueness authority.

## 5. Claim a Slot Using `INSERT IF NOT EXISTS`

An unsafe approach is `SELECT` to check if the slot is empty and then `repository.save(...)`: two requests can both read "empty" and both issue writes. A better approach is a **conditional insert**:

```sql
INSERT INTO slot_claim_by_key
    (tenant_id, resource_id, slot_start_utc,
     reservation_id, owner_id, claim_token,
     status_code, held_until, version)
VALUES (?, ?, ?, ?, ?, ?, 'HELD', ?, 1)
IF NOT EXISTS;
```

For a canonical key, LWT uses consensus to evaluate the `IF NOT EXISTS` condition. The application must inspect the result:

| Observation | Meaning | Action |
| --- | --- | --- |
| `[applied] = true` | New claim was applied | Proceed with the hold workflow |
| `[applied] = false` | Row no longer satisfies "does not exist" | Return conflict or reconcile idempotency |
| Timeout/unavailable | **Final outcome unknown** | Do not assume failure; read/reconcile by token |

```mermaid
sequenceDiagram
    participant A as Client A
    participant C as Cassandra LWT
    participant B as Client B
    A->>C: INSERT slot S IF NOT EXISTS, token A
    B->>C: INSERT slot S IF NOT EXISTS, token B
    C-->>A: [applied] = true
    C-->>B: [applied] = false
    Note over A,B: Outcome illustrates one valid ordering
    Note over C: Never use SELECT then save to enforce equivalent constraints
```

In practice, which client wins is not determined by line order in the diagram. What matters is that **all writers use the exact same key and the same conditional write protocol**.

### Do Not Confuse LWT with Other Cassandra Operations

A default `repository.save(...)` usually carries **upsert semantics**, not `IF NOT EXISTS`. A cleverly named `@Query`, an index on `resource_id`, or `LOCAL_QUORUM` on a `SELECT`/`INSERT` pair **does not automatically create** an atomic compare-and-set operation.

## 6. Confirm, Release, and Protect Claim Generations

After holding, the service may need to confirm or release the slot. Both must prevent stale requests from altering a newer claim.

### 6.1. Confirm When Owner and Token Match

```sql
UPDATE slot_claim_by_key
SET status_code = 'CONFIRMED',
    version = 2
WHERE tenant_id = ?
  AND resource_id = ?
  AND slot_start_utc = ?
IF claim_token = ?
   AND owner_id = ?
   AND status_code = 'HELD'
   AND version = 1;
```

The example illustrates transitioning `version 1 → 2` when a claim is at version 1. In a real application, the current version is read/re-verified and the next value is computed deliberately. It **does not auto-increment** simply because the column is named `version`.

If LWT is not applied, the service must distinguish an already-confirmed claim with the same token, another user's claim, a changed lease, or an invalid-state request. **Never blindly retry an update with a stale version** forever.

### 6.2. Conditional Release

```sql
DELETE FROM slot_claim_by_key
WHERE tenant_id = ?
  AND resource_id = ?
  AND slot_start_utc = ?
IF claim_token = ?
   AND owner_id = ?
   AND status_code = 'HELD'
   AND version = ?;
```

If the token/version no longer matches, a stale release request cannot delete a renewed or newly created hold. Regular DELETEs create tombstones; consider TTL, repair, and compaction when the same key is repeatedly claimed and released.

**Note on time:** checking `held_until` in code and then issuing an LWT is not an atomic "confirm only before deadline" condition if time advances between the two steps. To enforce strict expiry rules, define an expiry/confirm protocol, lease versions, and decision authority, and test races right around the deadline.

## 7. Java Driver 4 in Spring Apps: LWT at the Service Boundary

For operations requiring `[applied]` inspection, Java Driver 4 expresses this clearly. Assume `CqlSession` is configured and shared by Spring Boot:

```java
import java.time.Instant;
import java.util.UUID;
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;

public final class SlotClaimGateway {
    private final CqlSession session;
    private final PreparedStatement claimStatement;

    public record SlotKey(String tenantId, UUID resourceId, Instant startUtc) {}

    public SlotClaimGateway(CqlSession session) {
        this.session = session;
        this.claimStatement = session.prepare(
                "INSERT INTO slot_claim_by_key " +
                "(tenant_id, resource_id, slot_start_utc, " +
                " reservation_id, owner_id, claim_token, " +
                " status_code, held_until, version) " +
                "VALUES (?, ?, ?, ?, ?, ?, 'HELD', ?, 1) IF NOT EXISTS");
    }

    public boolean tryClaim(
            SlotKey key, UUID reservationId, UUID ownerId,
            UUID token, Instant heldUntil) {

        if (key == null || key.tenantId() == null
                || key.tenantId().isBlank()
                || key.resourceId() == null || key.startUtc() == null
                || reservationId == null || ownerId == null
                || token == null || heldUntil == null
                || !heldUntil.isAfter(key.startUtc())) {
            throw new IllegalArgumentException("Invalid claim details");
        }

        BoundStatement statement = claimStatement.bind(
                key.tenantId(), key.resourceId(), key.startUtc(),
                reservationId, ownerId, token, heldUntil)
                .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
                .setSerialConsistencyLevel(DefaultConsistencyLevel.SERIAL);

        ResultSet result = session.execute(statement);
        return result.wasApplied();
    }
}
```

**Scope of this snippet:** this gateway wraps **one LWT operation**. Validating `ownerId`, UTC slot rules, timestamp precision, tenant permissions, and reservation state must happen in the application/domain layer. `startUtc` should be normalized to slot boundaries and CQL `timestamp` precision (milliseconds).

`LOCAL_QUORUM` and `SERIAL` are **illustrative consistency choices**, not mandatory defaults. Topology/RF and multi-DC policies must be analyzed separately. `wasApplied() == false` is a conditional outcome; a timeout exception still carries an **unknown outcome**.

**Do not prepare statements on every request:** reuse `PreparedStatement` instances. Never blindly mark an entire conditional workflow safe for arbitrary external retries, since downstream side effects such as charging payments or updating projections might not be idempotent.

## 8. Entity Mapping and Repositories Do Not Enforce Aggregates for You

A Spring Data entity can map the canonical key as a `@PrimaryKeyClass`:

```java
import java.io.Serializable;
import java.time.Instant;
import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class SlotClaimKey implements Serializable {
    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private String tenantId;

    @PrimaryKeyColumn(name = "resource_id", ordinal = 1,
            type = PrimaryKeyType.PARTITIONED)
    private UUID resourceId;

    @PrimaryKeyColumn(name = "slot_start_utc", ordinal = 2,
            type = PrimaryKeyType.PARTITIONED)
    private Instant startUtc;

    public SlotClaimKey() {}
    // Add constructors, getters/setters, equals(), and hashCode().
}
```

```java
import java.time.Instant;
import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("slot_claim_by_key")
public class SlotClaimRecord {
    @PrimaryKey
    private SlotClaimKey key;

    @Column("reservation_id")
    private UUID reservationId;

    @Column("owner_id")
    private UUID ownerId;

    @Column("claim_token")
    private UUID claimToken;

    @Column("status_code")
    private String statusCode;

    @Column("held_until")
    private Instant heldUntil;

    @Column("version")
    private Long version;

    public SlotClaimRecord() {}
    // Add constructors and getters/setters as required by mapping.
}
```

These two classes are **mapping skeletons** that must be completed before compiling/using. You may use `CassandraRepository<SlotClaimRecord, SlotClaimKey>` for state lookups, but **do not use `save(...)` in place of a conditional claim**.

With `CassandraTemplate` or `CqlTemplate`, the same rule applies: templates simplify the data-access API; to protect invariants you must issue the right conditional CQL or framework-supported conditional API and **check the result**. Mapping annotations do not turn a sequence of writes into a DDD transaction.

## 9. Same Partition, Multiple Rows: Benefits and Limits

Suppose an order aggregate consists of multiple line items. A table for reading items:

```sql
CREATE TABLE order_items_by_order (
    tenant_id     text,
    order_id      uuid,
    item_id       uuid,
    sku           text,
    quantity      int,
    price_minor   bigint,
    PRIMARY KEY ((tenant_id, order_id), item_id)
);
```

All items of an order share the partition key `(tenant_id, order_id)`. Appropriate read path:

```sql
SELECT item_id, sku, quantity, price_minor
FROM order_items_by_order
WHERE tenant_id = ? AND order_id = ?;
```

Benefit: data is colocated for the query "items of an order," readable from one partition (with paging/limits as needed). However, constraints like **"order total must not exceed the cap"** or **"only add items while the order is still DRAFT"** do not appear automatically just because items share a partition.

### Do Not Confuse Atomic Batches with Invariant Checks

A Cassandra `BATCH` is a **mutation-grouping mechanism** with Cassandra-specific atomicity semantics; it is **not equivalent to a relational transaction with arbitrary isolation**. Specifically:

- Putting two `UPDATE`s in a batch **does not evaluate** `total + newPrice <= maxTotal`.
- Reading the aggregate, computing the total in Java, and writing a batch can still **race** with another writer.
- Conditional batches have syntax and scope limits by version/partition; do not assume a batch can enforce **arbitrary** conditions across multiple tables/partitions with serializable isolation.
- Cross-partition batches incur coordinator/latency overhead and are **not a general performance optimization**; use them only when semantics and supported bounds match.

If an invariant binds to **one canonical state row**, consider a summary/guard row managed by version/LWT or a **single command processor** per aggregate ID. Other items/read models can be updated after the decision, with retries and reconciliation.

## 10. Guarding the Aggregate and Separating Read Models

A canonical table for overall order state:

```sql
CREATE TABLE order_guard_by_id (
    tenant_id      text,
    order_id       uuid,
    status_code    text,
    total_minor    bigint,
    version        bigint,
    PRIMARY KEY ((tenant_id, order_id))
);
```

Suppose the current row is `status_code='DRAFT', total_minor=1500, version=7`. Adding an item worth 500 brings the new total to 2000 once the domain verifies the cap:

```sql
UPDATE order_guard_by_id
SET total_minor = 2000,
    version = 8
WHERE tenant_id = ?
  AND order_id = ?
IF status_code = 'DRAFT'
   AND total_minor = 1500
   AND version = 7;
```

The Service reads the snapshot, computes using **safe numeric types**, validates business rules, and issues the conditional update. If `[applied] = false`, it reloads state or returns conflict; it never assumes the second mutation succeeded. This is **optimistic concurrency control** on a canonical row. Once another writer bumps the version, a command carrying the stale version fails to apply.

**However:** this statement only mutates `order_guard_by_id`. It **does not automatically insert the item** into `order_items_by_order`. The two tables are separate storage structures even though they share `tenant_id/order_id` column names. If the system must guarantee "whenever total increases, the corresponding line item exists," you must design a **workflow** preserving command evidence, idempotency, and reconciliation—rather than treating two independent statements as one transaction.

### A Useful Application-Layer Mental Model

1. **Aggregate command**: `AddItem(orderId, itemId, expectedVersion)`.
2. **Decision**: validate aggregate against canonical state, conditions, and invariants.
3. **Decision record**: persist command/event ID, version, or sufficient state for retry/rebuild (per architecture).
4. **Projection**: update `order_items_by_order`/query feed tables.
5. **Recovery**: when a downstream step fails, workers resume from durable truth without blindly double-adding.

If the application demands **strict atomicity across multiple items and state** that this pattern cannot satisfy, you may need to reshape **the aggregate structure**, keep bounded items inside a small state, or choose a storage/transaction engine better suited to the requirement. Do not promise atomicity the underlying store cannot uphold.

## 11. Read-Serving Tables Are Not Necessarily Where Invariants Are Enforced

Applications often need an additional feed such as "a user's recent reservations":

```sql
CREATE TABLE reservations_by_owner_day (
    tenant_id       text,
    owner_id        uuid,
    reservation_day date,
    created_at      timestamp,
    reservation_id  uuid,
    resource_id     uuid,
    slot_start_utc  timestamp,
    status_code     text,
    PRIMARY KEY ((tenant_id, owner_id, reservation_day),
                 created_at, reservation_id)
) WITH CLUSTERING ORDER BY (created_at DESC, reservation_id DESC);
```

Query:

```sql
SELECT created_at, reservation_id, resource_id,
       slot_start_utc, status_code
FROM reservations_by_owner_day
WHERE tenant_id = ?
  AND owner_id = ?
  AND reservation_day = ?
LIMIT 20;
```

**Two tables, two contracts:**

| Table | Partition Key | What It Serves |
| --- | --- | --- |
| `slot_claim_by_key` | `(tenant_id,resource_id,slot_start_utc)` | Exclusive right to claim **one slot** |
| `reservations_by_owner_day` | `(tenant_id,owner_id,reservation_day)` | Reservation list by **owner/day** |

A sound workflow:

```mermaid
flowchart TB
    API["POST /reservations/hold"] --> VALID["Normalize slot, tenant, owner"]
    VALID --> DEC["LWT on slot_claim_by_key"]
    DEC --> AP{"[applied]?"}
    AP -->|Yes| EVENT["Record decision / projection job"]
    AP -->|No| CONFLICT["Conflict or retry with same claim_token"]
    AP -->|Timeout| UNKNOWN["Unknown outcome → reconcile"]
    EVENT --> PROJ["Sync reservations_by_owner_day"]
    PROJ --> FEED["GET /owners/.../reservations"]
    EVENT --> REPAIR["Idempotent retry, reconciliation"]
```

**Projection lag** may cause the feed not to display a newly held reservation immediately even though the canonical claim succeeded. The API must define clear semantics: return the claim token/ID right after the LWT succeeds; if callers require "also persisted to read model," wait/verify the projection per contract and budget for the latency cost.

Never `SELECT` from `reservations_by_owner_day` to decide "is the slot free?": the owner-keyed table **cannot see claims by other owners** and cannot enforce uniqueness.

## 12. When an Aggregate Spans Multiple Partitions: Sagas and Compensation

One reservation might cover **three consecutive slots**. Each slot has its own canonical partition. Issuing three sequential `INSERT IF NOT EXISTS` statements for S1, S2, S3:

```text
S1: claim succeeded
S2: claim succeeded
S3: already held by another customer → [applied] = false
```

This is a **partial claim** state. Cassandra does not provide arbitrary ACID transactions to auto-rollback S1/S2 after S3 fails. You can use a **saga**:

1. Generate a stable `reservation_id` and idempotency token for the workflow.
2. Canonicalize and sort slots in a deterministic order; execute LWT per canonical key.
3. If all succeed, transition the reservation to confirmation/payment per business protocol.
4. If any slot conflicts, send **conditional releases** for already-held slots matching the exact claim token and version.
5. Log compensation tasks, perform bounded retries, handle unknown-outcome timeouts, and **reconcile** on worker restarts.
6. Only report "rollback complete" once the affected claims are verified released.

**Sagas do not provide instantaneous atomicity**: briefly, some slots remain held while the rest are unresolved. If the product cannot tolerate that intermediate state, consider **widening the decision boundary** or using a different transactional coordinator.

### Overlapping Intervals Are Not the Same Key

Two bookings `[10:00,11:00)` and `[10:30,11:30)` have **different start times**, yet they overlap. If the key is only an arbitrary `slot_start_utc`, both LWTs can return `[applied]=true`. You must **quantize intervals into fixed canonical slots**, claim all covered slots, or design an aggregate that checks interval overlap. You cannot equate single-key uniqueness with a **non-overlapping interval** invariant without modeling it explicitly.

## 13. Keep Aggregates Small and Limit Hot Partitions

A tempting shortcut is storing all records of a tenant in **one partition** and assuming constraint management becomes easy. In Cassandra, this is usually risky:

- A large tenant can create an **unbounded partition**, driving up I/O, memory, compaction, and latency.
- Many writers hitting the same partition/key create a **hot spot**, especially under LWT contention.
- Fetching "the entire aggregate" may require reading huge numbers of rows, demanding paging and bounds.
- Frequent TTL expirations/deletes generate tombstones that degrade read performance.
- Arbitrary sharding can **break invariants** if competing writers route to different keys.

| Choice | Benefit | Risk / Limit |
| --- | --- | --- |
| One canonical row per slot | Clear LWT decision for one key | Hot key when many requests contend for the same slot |
| One partition per order's items | Easy item reads per order | Huge orders create wide partitions |
| Tenant/day buckets for feeds | Bounds read scope and retention | Multi-day queries require merging multiple partitions |
| Sharding for statistics | Spreads write load | Unsuitable if global uniqueness is needed without coordination |
| One guard row + read models | Separates invariants from queries | Projection lag and reconciliation overhead |

Measure partition sizes, row counts, tenant skew, write rates, p95/p99 latency, tombstones, and contention before choosing buckets or shards. **Do not let a desire for "in-partition transactions" ruin query paths and scalability.**

## 14. Consistency, Timestamps, and Multi-DC Do Not Replace Aggregate Rules

**Read/write consistency** (e.g., `LOCAL_ONE`, `LOCAL_QUORUM`) governs replica acknowledgment thresholds; it does not turn a two-step `SELECT then UPDATE` into an atomic operation.

**Write timestamps** and last-write-wins reconcile concurrent mutations but know nothing about **aggregate state transitions**. A write arriving later in wall-clock time can lose to one with a higher timestamp; raising consistency does not turn timestamp comparison into business version checks.

**Serial consistency** (`SERIAL`, `LOCAL_SERIAL`) is a distinct concept tied to LWT. If multiple DCs host writers making decisions on **a single global canonical key**, examine serial consistency scope, topology, failover behavior, and network partition tests. Never assume two DCs independently using `LOCAL_SERIAL` still guarantee a single global total order.

| Requirement | Better-Suited Tool / Contract |
| --- | --- |
| Read latest feed for a tenant/day | Query-aligned partition + clustering order |
| Prevent two users claiming the same slot | Canonical key + LWT with unified protocol |
| Prevent overwriting stale order versions | Optimistic concurrency on a state/guard row |
| Hold or release multiple slots together | Saga/compensation or suitable aggregate/transaction store |
| Cross-DC read-after-write | Analyze cross-DC replication/routing/CL; never assume `LOCAL_QUORUM` suffices |
| Exact per-request quota/counting | Ledger/idempotency/conditional state, not plain `+1` counters |

## 15. Idempotency, Timeouts, and Intermediate States

An LWT may **have succeeded** in Cassandra while the HTTP response was lost. The client retries with the same `claim_token`; `INSERT IF NOT EXISTS` returns `[applied]=false` because the row already exists. If the service blindly returns `409 Conflict`, it may be rejecting **the caller's own valid claim**.

One way to handle this:

1. Every hold intent carries a **stable idempotency key/`claim_token`**.
2. After `false` or a timeout, read the **canonical row** with appropriate consistency.
3. If owner/token/status match the original intent, return an *accepted/already held* result per the business contract.
4. If the token belongs to someone else, return conflict **without leaking PII** of the current holder.
5. If still indeterminate, record and reconcile; never double-charge or release a newer claim blindly.

More importantly, a **LWT claim → write read model → create payment** workflow can fail **between steps**. No single read guarantees all side effects succeeded. Persist **intent/progress**, make steps **idempotent**, and maintain timeout policies and reconciliation.

## 16. Testing Aggregate Boundaries Under Contention

| Scenario | What to Verify |
| --- | --- |
| Two clients claim **the exact same full key** | At most one claim succeeds without a release |
| Same claim retried after lost ACK | Stable token identifies the caller's own claim |
| Two services normalize slots into **different keys** | Tests catch canonicalization drift before LWT runs |
| Stale confirm after slot released/reclaimed | Owner/token/version CAS must fail |
| Lease renewal and expiry worker race | Worker does not mistakenly delete a renewed claim |
| Book 3 slots, third slot conflicts | First two slots are released/reconciled per saga |
| Guard update succeeds, read model write fails | Projection retry/rebuild preserves invariants |
| Two writers update order total with same version | Only one CAS applies; other sees conflict/safe retry |
| Replica/node failure or lost ACK | Never equate timeout with "not written" |
| Two writers in different DCs | Serial consistency scope and routing uphold the invariant |
| Tenant with millions of rows | Partition size, paging, compaction, and p99 stay within budget |

Single-node integration tests cannot prove quorum or failover behavior for clusters with RF greater than 1. Nor can **mocked `CassandraRepository` tests** prove Paxos semantics, timestamps, replica behavior, or query validity. Test against real/distributed Cassandra fixtures and fault injection in isolated environments; never disrupt production for testing.

### Example LWT Response Check

```java
boolean applied = slotClaimGateway.tryClaim(
        key, reservationId, ownerId, claimToken, heldUntil);

if (applied) {
    // Claim decided: proceed to record/projection steps.
} else {
    // Inspect canonical row by owner/token to distinguish
    // an idempotent retry from a genuine conflict.
}
```

This code intentionally **does not** swallow exceptions: timeouts must enter unknown-outcome handling rather than being coerced to `applied=false`.

## 17. Cassandra Aggregate Design Checklist

1. **State the invariant in business terms.** Who can hold/modify/delete an object, and what must never be violated?
2. **Define the canonical key.** Do all competing writers converge on one exact full primary key?
3. **Separate decisions from display.** Which guard/claim table holds decision authority, and which feed/read-model tables only serve queries?
4. **Choose atomic update scope.** Does a single conditional row/LWT suffice, or do you need a larger aggregate/saga/different transaction store?
5. **Validate access patterns.** Are partition/clustering keys valid for every query with bounded fan-out?
6. **Avoid assuming batch = transaction.** Review semantics, restrictions, and isolation for your Cassandra version.
7. **Design optimistic concurrency.** Check version/token inside the mutation itself, not merely before it.
8. **Specify idempotency and unknown outcomes.** Retries, timeouts, cancellations, and confirmations must never corrupt claim generations.
9. **Design TTL/lease/retention.** Plan expiry workers, tombstone/repair impact, and consistent UTC time handling.
10. **Match serial/regular consistency to topology.** Test multi-DC setups specifically.
11. **Keep partitions moderate.** Measure row counts, hot keys, buckets/shards, and growth trajectories.
12. **Include reconciliation.** When projections or downstream steps fail, which source of truth repairs them?
13. **Test invariants under contention.** Do not rely on single-threaded local repository calls.

## 18. Scenario Exercises

**Scenario A — Same Partition, Lost Constraint.** A `tickets_by_event` table holds all tickets inside one event's partition. Two requests both run `SELECT COUNT(*)`, see 99 tickets, and each inserts one ticket; the cap is 100. Does sharing a partition prevent overselling?

**Hint:** No. The read-then-write race still exists. You need a canonical guard/state with conditional mutations or a coordinator enforcing the invariant; grouping rows in one partition does not enforce limits automatically.

**Scenario B — Wrong Primary Key.** A claim table uses `PRIMARY KEY ((event_id, seat_id, owner_id))`. Two different owners run `INSERT IF NOT EXISTS`. Can both succeed?

**Hint:** Yes, because those are **two distinct full primary keys**. Owner must be a checked attribute, while the key must uniquely identify the seat/slot all claimants compete for.

**Scenario C — Multi-Table Batch.** A service updates `order_guard_by_id` and `order_items_by_order` in a batch and claims `total < limit` is always guaranteed. Is that claim accurate?

**Hint:** No. Normal batches do not evaluate business invariants or provide arbitrary relational transactions. You need CAS/conditional decisions and reliable/reconciled item-write steps.

**Scenario D — Own Retry.** `INSERT IF NOT EXISTS` succeeds but the ACK is lost; retrying with the same token returns `false`. Should the API immediately return `409`?

**Hint:** Not automatically. Read canonical state and inspect token/owner to recognize a retry of the same claim; if still unknown, return a reconciliation-pending status per contract.

**Scenario E — Three Slots, One Conflict.** A reservation claims S1 and S2, then S3 fails. Is simply calling unconditional `DELETE S1` and `DELETE S2` sufficient?

**Hint:** No. If a claim expired and someone else reclaimed the slot, a delayed DELETE could wipe out the new holder's claim. Use conditional releases matching token/version and log compensation outcomes.

**Scenario F — Feed Missing the Claim.** An LWT on `slot_claim_by_key` returns `true`, yet `reservations_by_owner_day` is not updated yet. Does that mean the claim failed?

**Hint:** No. Read-model tables may update asynchronously. Separate the decision authority from projections; define API SLAs and read-your-write expectations explicitly.

**Scenario G — Hot Partition.** One tenant has 10 million orders in a single partition. A developer wants to keep it because "orders belong to the tenant aggregate." What is the problem?

**Hint:** A tenant is not automatically a consistency aggregate boundary. Unbounded partitions make reads/writes, compaction, and latency expensive; partition by query (e.g., tenant/day) and use canonical guards for real invariants.

**Scenario H — Overlapping Time Intervals.** Two requests hold `[10:00,11:00)` and `[10:30,11:30)`, each using its start time as the key, and both LWTs succeed. Why was the non-overlap rule still violated?

**Hint:** Different start times are different keys. You must quantize into canonical slots, guard the full set of keys, or coordinate overlap checks in an aggregate—never mistake single-key uniqueness for interval non-overlap.

## Conclusion

An **aggregate boundary** defines where **business invariants** must be protected, whereas a **Cassandra partition** defines where data is colocated and routed by key. The two boundaries must work together but **cannot be equated**: sharing a partition does not provide DDD transactional isolation, and spanning partitions does not provide ACID transactions. For single-key invariants, a **canonical row** with `IF NOT EXISTS`/LWT or optimistic versioning gives a clear decision point; across multiple keys, design **sagas, compensation, idempotency, and reconciliation**.

In Spring Data Cassandra, design in sequence: **state the invariant → choose canonical keys/partitions → guard decisions with appropriate conditional writes → model read tables by query → handle downstream steps and timeouts → bound partitions/hot keys → test under contention and replica failures**. This produces applications that uphold business rules while respecting distributed storage performance and consistency boundaries.
