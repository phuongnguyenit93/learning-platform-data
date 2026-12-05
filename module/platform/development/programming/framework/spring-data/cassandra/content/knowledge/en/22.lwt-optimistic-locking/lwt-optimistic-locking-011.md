# Designing Reservations or Unique Registrations by Key

In **Spring Data Cassandra**, saving an entity via `repository.save(...)` or `CassandraTemplate.insert(...)` is not equivalent to a relational database `UNIQUE` constraint. Apache Cassandra normally uses **upsert** semantics: when multiple writers write to the same primary key, mutations are reconciled by timestamps and Cassandra's rules. Thus, if two customers reserve the same seat or two people register the same username, a regular write is **not enough to decide who owns the key**.

**Lightweight transactions (LWT)** with `IF NOT EXISTS` and `IF ...` clauses enable a **conditional write** on explicitly identified data. This is the tool for building *claims* — reservations, unique registrations, and business identifier allocation — with contention control across writers. However, LWT has specific costs and guarantee boundaries: it does not turn Cassandra into a relational database with arbitrary multi-partition ACID transactions.

This lesson belongs to the **LWT and Optimistic Locking** chapter of the `SPRING_DATA_CASSANDRA` module. It covers **canonical key design**, `INSERT ... IF NOT EXISTS`, handling `[applied]` outcomes, confirming/releasing holds, expiration (*leases*), idempotency, multi-datacenter consistency, and integrating these operations into a Spring application.

## 1. Core of the Problem: Unique by Which Key?

Before picking an API, define the exact **key on which two requests are considered competing**. Examples:

| Business Need | Canonical Key to Protect | What Must Not Be Missed |
| --- | --- | --- |
| Two customers cannot hold the same seat in an event | `(tenant_id, event_id, seat_id)` | Same seat in a **different event** is not a duplicate |
| Unique username within a tenant | `(tenant_id, normalized_username)` | Consistent casing and Unicode normalization |
| A voucher code claimed by only one owner | `(campaign_id, voucher_code)` | Do not put `owner_id` in the uniqueness key |
| A resource booked for a fixed time slot | `(resource_id, slot_start_utc)` | Every writer must use the same slot-bucketing rule |
| An idempotency key for an order-creation API | `(tenant_id, request_key)` | The same key must map to **the same request payload** |

**Rule:** every competing writer must resolve to **the exact same full primary key** in a single designated decision table. If Writer A writes `seat=07` while Writer B writes `seat=7` when the business considers them the same seat, LWTs on two distinct keys **will not detect the conflict**.

Similarly, if you need system-wide uniqueness yet include `tenant_id` in the key, you have defined **per-tenant uniqueness**, not global uniqueness. Uniqueness scope must be stated as a business contract and reflected accurately in the schema.

## 2. Why Is `SELECT` Followed by `INSERT` Wrong?

An intuitive snippet:

```java
if (repository.findById(key).isEmpty()) {
    repository.save(new SeatClaim(...));
}
```

does not produce an atomic operation. Two requests can interleave like this:

```mermaid
sequenceDiagram
    participant A as User A
    participant DB as Cassandra
    participant B as User B
    A->>DB: SELECT seat-12
    B->>DB: SELECT seat-12
    DB-->>A: No row
    DB-->>B: No row
    A->>DB: INSERT owner=A
    B->>DB: INSERT owner=B
    DB-->>A: ACK
    DB-->>B: ACK
    Note over DB: One value wins by write timestamp
    Note over A,B: Both may believe they held the seat successfully
```

This is a **race condition between two independent operations**. Raising consistency of both `SELECT` and `INSERT` to `LOCAL_QUORUM` does not fuse them into a transaction. Nor does a regular `INSERT` mean "create only if absent."

The fix is to place the condition directly on **the mutation being applied**:

```sql
INSERT INTO seat_claim_by_key (...)
VALUES (...)
IF NOT EXISTS;
```

With the same protected key and LWT used consistently, only one claim can win the non-existent state at serialization time; competing claims receive **`[applied] = false`** or errors to handle.

## 3. Designing a Canonical Claim Table for a Seat

Suppose an event has fixed seats. Each seat may be held or confirmed by at most one customer at a time.

```sql
CREATE TABLE seat_claim_by_key (
    tenant_id     text,
    event_id      uuid,
    seat_id       text,
    owner_id      uuid,
    claim_token   uuid,
    status_code   text,
    held_until    timestamp,
    claimed_at    timestamp,
    PRIMARY KEY ((tenant_id, event_id, seat_id))
);
```

Here, **the entire triple** `(tenant_id, event_id, seat_id)` is the **composite partition key** and also the **full primary key** (no clustering columns). Requests to hold the same seat in the same event reliably target **one logical partition/row**, matching `IF NOT EXISTS`.

Other fields do not govern uniqueness:

- `owner_id`: who currently holds the seat.
- `claim_token`: unique identifier of **this reservation attempt**, supporting idempotency and preventing accidental cancellation of a newer claim.
- `status_code`: `HELD` or `CONFIRMED`; a business state value, not part of the primary key.
- `held_until`: server-assigned hold expiration, never taken arbitrarily from client clocks.
- `claimed_at`: timestamp for observability/auditing, **not Cassandra's write timestamp**.

Never put `owner_id` into the primary key of the seat-decision table. If the key were `(event_id, seat_id, owner_id)`, two different customers have **two different keys**, allowing both `INSERT IF NOT EXISTS` calls to succeed and breaking uniqueness.

### Why Not Just Create a Secondary Index?

An index on `seat_id` supports certain **read** paths, but **does not enforce a UNIQUE constraint**. Uniqueness must be guarded by an agreed mutation on **the canonical key**, not by "found/not found" via an index lookup.

## 4. Claiming a Seat with `INSERT IF NOT EXISTS`

Illustrative CQL:

```sql
INSERT INTO seat_claim_by_key
    (tenant_id, event_id, seat_id, owner_id,
     claim_token, status_code, held_until, claimed_at)
VALUES (?, ?, ?, ?, ?, 'HELD', ?, ?)
IF NOT EXISTS;
```

On execution:

| Outcome | Interpretation | Appropriate Action |
| --- | --- | --- |
| `[applied] = true` | Claim was accepted on an available key | Return reservation success details |
| `[applied] = false` | Condition no longer held; row already exists per LWT's observed state | Do not take ownership; consider `409 Conflict` or idempotency check |
| Timeout / unavailable / error | Cannot safely conclude whether claim succeeded or failed | Classify error, lookup/reconcile by token, controlled retry |

**Do not treat all errors as `[applied]=false`.** When a request times out, Cassandra may still have completed Paxos/commit. If the service immediately creates another claim or charges again, uncertain outcomes can trigger duplicate business side effects.

Concrete-values CQL example:

```sql
INSERT INTO seat_claim_by_key
    (tenant_id, event_id, seat_id, owner_id, claim_token,
     status_code, held_until, claimed_at)
VALUES (
    'tenant-a',
    550e8400-e29b-41d4-a716-446655440000,
    'A-12',
    7f8d5b42-a9de-4bf6-a2a1-72b391e9a4d0,
    0b4ceaf2-30a8-40c2-8be9-4cbd6c7a8b14,
    'HELD', '2026-11-25T11:15:00Z', '2026-11-25T11:05:00Z'
)
IF NOT EXISTS;
```

Two requests sharing `tenant-a`, `event_id`, and `seat_id='A-12'` contend on the same canonical key. Requests for different seats or different events do not block each other unnecessarily.

## 5. How Does LWT Handle Contention?

LWT uses a **Paxos**-based consensus protocol to coordinate a conditional mutation. It ensures the condition decision and mutation application are coordinated across the appropriate participating replicas, rather than performing a plain `SELECT` followed by a regular `INSERT`.

```mermaid
flowchart TD
    A["Request: claim A-12"] --> B["Coordinator / LWT Paxos"]
    B --> C{"Row exists at canonical key?"}
    C -->|No| D["IF NOT EXISTS condition holds"]
    D --> E["Apply claim A"]
    E --> F["[applied] = true"]
    C -->|Yes| G["Condition fails"]
    G --> H["[applied] = false"]
    I["Competing request for A-12"] --> B
```

LWT is usually more expensive than regular upserts because it involves **multiple consensus phases/round trips**, extra replica work, and potential contention when the same key is claimed heavily. Exact phase counts and optimizations vary by Cassandra version; do not assume a fixed latency number across every cluster.

**Important guarantee scope:** in this design, LWT protects **a single canonical key/partition**. It does not create an ACID transaction across all tables, all partitions, or an arbitrary set of seats. If seat holds are mirrored to an event-scoped read table, secondary-table writes need a separate reconciliation design.

## 6. `SERIAL`, `LOCAL_SERIAL`, and Regular Consistency

A conditional statement has two option groups to distinguish:

1. **Serial consistency** (`SERIAL`, `LOCAL_SERIAL`): governs the consensus/in-progress-state read scope of the LWT.
2. **Regular consistency** (`LOCAL_QUORUM`, `QUORUM`...): governs response requirements for normal read/write phases per topology.

| Option | High-Level Meaning | Things to Watch |
| --- | --- | --- |
| `SERIAL` | LWT serial consistency across the applicable replica scope | May incur cross-DC dependencies in multi-DC keyspaces |
| `LOCAL_SERIAL` | Serial consistency limited to the local DC where supported | Should not be assumed sufficient for global cross-DC uniqueness with distributed writers |
| `LOCAL_QUORUM` | Majority of replicas in the coordinator's DC for regular consistency | Does not replace serial consistency |
| `LOCAL_ONE` | One local replica for regular consistency | Does not resolve `IF NOT EXISTS` races without LWT |

If a username must be unique **across a multi-DC system**, you cannot arbitrarily let each DC use independent `LOCAL_SERIAL` and claim a global total order. The design must clarify **true consistency scope, writer-routing DC, and appropriate `SERIAL` policy**, and test fault scenarios on a multi-DC topology.

For the Java examples below, assume the application selected `SERIAL` for LWT and `LOCAL_QUORUM` for regular consistency on a verified topology. Actual configuration must reflect replication factor, version, DC routing, latency, and availability requirements.

## 7. Java Driver 4: Checking `[applied]` Instead of Guessing from ACKs

In Spring Boot, `CqlSession` is typically managed and shared; Java Driver 4 provides `PreparedStatement` and `BoundStatement` to execute LWT cleanly.

```java
import java.time.Instant;
import java.util.UUID;
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

public final class SeatClaimWriter {

    private final CqlSession session;
    private final PreparedStatement insertIfAbsent;

    public SeatClaimWriter(CqlSession session) {
        this.session = session;
        this.insertIfAbsent = session.prepare(
                "INSERT INTO seat_claim_by_key " +
                "(tenant_id, event_id, seat_id, owner_id, claim_token, " +
                " status_code, held_until, claimed_at) " +
                "VALUES (?, ?, ?, ?, ?, 'HELD', ?, ?) " +
                "IF NOT EXISTS");
    }

    public boolean tryHold(
            String tenantId, UUID eventId, String seatId,
            UUID ownerId, UUID claimToken, Instant heldUntil,
            Instant claimedAt) {

        if (tenantId == null || tenantId.isBlank()
                || eventId == null || seatId == null || seatId.isBlank()
                || ownerId == null || claimToken == null
                || heldUntil == null || claimedAt == null
                || !heldUntil.isAfter(claimedAt)) {
            throw new IllegalArgumentException("Invalid claim input");
        }

        BoundStatement statement = insertIfAbsent.bind(
                tenantId, eventId, seatId, ownerId, claimToken,
                heldUntil, claimedAt)
                .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
                .setSerialConsistencyLevel(DefaultConsistencyLevel.SERIAL);

        ResultSet result = session.execute(statement);
        Row outcome = result.one();
        if (outcome == null) {
            throw new IllegalStateException("LWT returned no applied outcome");
        }
        return outcome.getBoolean("[applied]");
    }
}
```

**Notes:**

- `true` only means Cassandra **applied the conditional claim**, not that the seat was paid for or a ticket issued.
- `false` is a conditional outcome; when retrying with the same `claimToken`, the row may have been created by the prior attempt itself. The service must distinguish **lost to a competitor** from **retry of the same claim**.
- When an exception occurs, neither infer `false` nor assert `true`. Follow an *unknown outcome* handling workflow.
- `PreparedStatement` is prepared once and reused. Never re-`prepare` on every HTTP request.
- Setting `LOCAL_QUORUM`/`SERIAL` is an architectural decision, **not a mandatory default** for every environment.

`[applied]` is a special result column of **conditional statements**. The bracketed name must be accessed accurately; never rely on a regular entity mapper to infer claim status.

## 8. Confirm and Release: Verifying Ownership Conditionally

After holding a seat successfully, the system may need to:

- **Confirm:** transition `HELD → CONFIRMED` after payment/booking completes.
- **Release:** free the seat when the customer cancels the hold or the lease expires.

If you merely run `UPDATE ... SET status_code='CONFIRMED'` without `IF`, a stale request can accidentally confirm **someone else's new claim** if the seat was released and re-claimed.

### 8.1. Confirming via CAS on the Same Key

```sql
UPDATE seat_claim_by_key
SET status_code = 'CONFIRMED'
WHERE tenant_id = ?
  AND event_id = ?
  AND seat_id = ?
IF owner_id = ?
   AND claim_token = ?
   AND status_code = 'HELD';
```

The condition verifies **owner**, **reservation-generation token**, and **current state**. If the seat was released and claimed by someone else, the new token differs, so the stale confirm cannot win.

Execution example:

```java
PreparedStatement confirm = session.prepare(
        "UPDATE seat_claim_by_key SET status_code = 'CONFIRMED' " +
        "WHERE tenant_id = ? AND event_id = ? AND seat_id = ? " +
        "IF owner_id = ? AND claim_token = ? " +
        "AND status_code = 'HELD'");

BoundStatement bound = confirm.bind(
        tenantId, eventId, seatId, ownerId, claimToken)
        .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
        .setSerialConsistencyLevel(DefaultConsistencyLevel.SERIAL);

Row outcome = session.execute(bound).one();
boolean applied = outcome != null && outcome.getBoolean("[applied]");
```

This snippet assumes `session` and input variables are already validated. In a real application, keep `PreparedStatement confirm` as a reusable field rather than re-preparing on every confirm.

**CAS conditions do not automatically check lease expiration time.** If business rules forbid confirming past `held_until`, the service must enforce reliable time rules and coordinate with expiry; Section 9 explores this further.

### 8.2. Releasing the Exact Reservation Generation

```sql
DELETE FROM seat_claim_by_key
WHERE tenant_id = ?
  AND event_id = ?
  AND seat_id = ?
IF owner_id = ?
   AND claim_token = ?
   AND status_code = 'HELD';
```

This condition prevents an old timed-out process from accidentally deleting a newer claim. This is critical when `seat_id` is **reused** repeatedly across customers.

**DELETE creates tombstones** rather than immediately freeing physical disk space. Systems with high hold/cancel churn must monitor write contention, tombstones, compaction, and repair; if constant create/delete churn is excessive, the canonical key itself becomes a hot spot.

## 9. Leases, `held_until`, and TTL: Do Not Equate Them

A reservation system typically has an expiration window, such as **10 minutes**. Two design directions are commonly weighed:

### A. Application-Managed Expiration

`held_until` is a timestamp column. An **expiry worker** reads overdue `HELD` claims and releases them with a **conditional delete** matching full token/status and, where supported by the query contract, the observed `held_until` value.

Pros: easy to control lease extensions, auditing, and release policies. Trade-off: requires a worker and **a way to find due claims**. A table keyed by `(tenant_id, event_id, seat_id)` **does not support efficiently scanning all expired leases** via `WHERE held_until < ?` without a suitable read model/index.

For example, a `expiring_claims_by_bucket` read model can store `(expiration_bucket, held_until, claim_token, canonical_key)` so the expiry worker finds due claims by bucket. That table is a **work index** and must never replace `seat_claim_by_key` for ownership decisions. Read-model entries can arrive late or duplicate; the expiry worker must still verify the canonical claim via LWT.

### B. Using TTL for Hold Data

Cassandra can expire data after a TTL, but TTL is **cell-level expiration semantics**, not an automatic distributed lock with millisecond-accurate timers.

Risks to consider:

1. **Per-cell TTL:** if only some columns carry TTL, other surviving cells keep the row alive and `IF NOT EXISTS` continues to reject new inserts. Never assume "TTL on status" means "the entire claim vanished."
2. **Confirm:** a `HELD` claim with TTL that later transitions to `CONFIRMED` needs explicit rules for **all data that must persist long-term**. Updating one column while forgetting remaining TTLs on other columns can unexpectedly drop ownership.
3. **Expiration races:** TTL expiration and a confirm arriving near the deadline can race; reading a TTL value before confirming does not form an atomic clock protocol.
4. **Clock skew:** writer/coordinator clock skew affects timestamps/expirations depending on mechanism and version; never trust end-user device clocks.
5. **Tombstones/compaction:** TTL expiration does not mean bytes are purged immediately; very short TTLs at high volume create tombstone pressure.

**Design advice:** for high-value seats or durable `CONFIRMED` states, define an explicit state machine and conditional release rather than relying solely on TTL as a "transaction timer." TTL fits better when expiry semantics are acceptable, read/write behavior is compatible, and deadline races have been tested.

### 9.1. Prevent the Expiry Worker from Deleting an Extended Claim

Suppose a worker reads `HELD` with `held_until = 11:10`, yet the customer extends until `11:20` before the worker deletes it. If the worker checks only `status_code='HELD'`, it can mistakenly delete the extended claim.

One strategy is to increment a **version/lease generation** on renewal and check it via CAS on release:

```sql
-- Example when schema adds lease_version bigint.
DELETE FROM seat_claim_by_key
WHERE tenant_id = ?
  AND event_id = ?
  AND seat_id = ?
IF status_code = 'HELD'
   AND claim_token = ?
   AND lease_version = ?;
```

The worker must pass the `lease_version` **observed when evaluating the deadline**. If the customer renewed and the version changed, the stale condition fails. Adding a version column requires a schema migration, and every renewal path must update it with a matching conditional write; this is a **design extension**, not a column included in Section 3's DDL.

## 10. Idempotency: A Timeout Does Not Tell You Who Holds the Key

In a distributed network, an LWT may have applied while **the response was lost**. The client sees only a timeout and retries the same request. The retry sees the row already exists, so `IF NOT EXISTS` typically returns `[applied]=false`. If the service always interprets `false` as "someone else already claimed it," it misreports failure to the very request that succeeded.

Therefore, attach a **stable `claim_token` to each reservation intent**:

1. The API accepts or derives an idempotency key; the service maps it to a verifiable token.
2. Retries of **the same intent** must reuse the same `claim_token`, `owner_id`, canonical key, and business semantics.
3. If `INSERT IF NOT EXISTS` returns `false`, query the canonical row using an approved consistency/read path.
4. If the row has the matching owner/token and valid state, you can return **already held**; if token/owner differ, it is a conflict.
5. If the outcome remains unclear due to read errors/timeouts, return a retry/reconcile-needed status; never charge, issue tickets, or release seats based on guesses.

```mermaid
flowchart TD
    A["Claim request + stable token"] --> B["INSERT IF NOT EXISTS"]
    B --> C{"Outcome?"}
    C -->|applied=true| D["Claim succeeded"]
    C -->|applied=false| E["Check owner/token of canonical row"]
    E --> F{"Same token and owner?"}
    F -->|Yes| G["Retry of same claim; return appropriate result"]
    F -->|No| H["Conflict: key belongs to another claim"]
    C -->|Timeout / unknown| I["Reconcile, bounded retry; do not guess"]
    I --> E
```

**Never generate a new token on every HTTP retry** for the same business request. A new token turns a duplicate retry into a different claim intent and makes recovery much harder.

At the same time, never trust arbitrary client-supplied owner/token values without verifying against the authenticated principal. When `[applied]=false`, Cassandra's response may include existing row info; **never expose a competitor's ownership data in the API** simply because the driver received it.

## 11. Username Uniqueness: A Variant of the Same Principle

For unique username registration within each tenant, design a **claim table keyed by the normalized name**:

```sql
CREATE TABLE username_claim_by_key (
    tenant_id    text,
    username_key text,
    user_id      uuid,
    request_key  uuid,
    created_at   timestamp,
    PRIMARY KEY ((tenant_id, username_key))
);
```

Decision statement:

```sql
INSERT INTO username_claim_by_key
    (tenant_id, username_key, user_id, request_key, created_at)
VALUES (?, ?, ?, ?, ?)
IF NOT EXISTS;
```

`username_key` must be derived via **a consistent normalization policy** before reaching Cassandra: trimming/allowed characters, case-folding, Unicode canonicalization, reserved names, and tenant scope. For instance, `"Alice"`, `"alice"`, and Unicode variants must normalize under **deterministic product rules**, not locale-dependent `toLowerCase()` calls hoping collisions won't happen.

Once the claim succeeds, you can write the profile into `users_by_id` for lookup by `user_id`. **LWT enforces uniqueness only on the username key**, not an atomic transaction between `username_claim_by_key` and `users_by_id`. If writing the profile fails after claiming, you need a `PENDING` state, idempotent retries, reconciliation, or safe token-checked claim release.

### Be Careful with Username Changes

Changing a username touches **two different keys**: claiming the new name and releasing the old name. You cannot assume an arbitrary `BATCH` performs atomic compare-and-swap across both partitions. A safer flow might be:

1. Claim the new name via `IF NOT EXISTS` with a token and transition state.
2. Update the profile under version/expected-state rules.
3. Release the old name only once the profile points to the new name and ownership of the old claim is verified.
4. If any step fails, apply controlled retry/compensation; never blindly delete a new claim already owned by someone else.

Exact ordering also depends on whether business rules require "never hold two usernames simultaneously" or allow "temporarily holding both during transition." Write down **the invariant** and permitted intermediate states clearly.

## 12. Holding Multiple Seats or Time Intervals: Critical Limitations

LWT on **one key** does not mean reserving a group of seats is **all-or-nothing**.

### 12.1. Booking Three Seats in One Order

Suppose you need A-12, A-13, and A-14, each with its own canonical key. If claiming A-12 and A-13 succeeds while A-14 belongs to another customer, the system is in a **partial hold** state.

A *saga* strategy can be used:

1. Generate a stable `reservation_id`/token and claim seats in a consistent order.
2. Execute each LWT with concurrency limits, timeouts, and retries.
3. If any seat fails to claim, **compensate** by conditionally releasing already-claimed seats with the matching token.
4. Log and reconcile failed releases; never report "rollback complete" automatically without verification.
5. Transition the reservation to ready-for-payment only once all claims are confirmed.

This is a **multi-step business workflow**, not an atomic Cassandra transaction across partitions. If the product requires ultra-strict atomic group reservations, evaluate designing a **single canonical aggregate** within partition/row limits or a different transaction coordinator, assessing contention and throughput.

### 12.2. Booking Continuous Time Intervals

If two intervals `[10:00, 11:00)` and `[10:30, 11:30)` are stored under **two different `slot_start` keys**, `INSERT IF NOT EXISTS` on each start time will not detect that they **overlap**.

To prevent overlapping bookings, you can:

- Quantize time into **fixed discrete slots** and claim every slot a booking occupies, handling partial claims/compensation; or
- Use **one aggregate/canonical key** to conditionally check the interval list if size and contention permit; or
- Use a dedicated scheduling/transaction coordinator.

**Uniqueness on a full key differs from checking "two time intervals do not overlap."** Choose the right model before writing CQL.

## 13. Integrating Spring Data Cassandra: Where Are the Framework Boundaries?

Spring Data Cassandra provides `@Table`, `@PrimaryKeyClass`, repositories, and `CassandraTemplate` to map entities and run standard queries. They reduce boilerplate, but do not create `UNIQUE` constraints on arbitrary columns.

Example entity for claims:

```java
import java.io.Serializable;
import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class SeatClaimKey implements Serializable {
    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private String tenantId;

    @PrimaryKeyColumn(name = "event_id", ordinal = 1,
            type = PrimaryKeyType.PARTITIONED)
    private UUID eventId;

    @PrimaryKeyColumn(name = "seat_id", ordinal = 2,
            type = PrimaryKeyType.PARTITIONED)
    private String seatId;

    public SeatClaimKey() {}
    // Add constructors, getters/setters, equals(), and hashCode().
}
```

```java
import java.time.Instant;
import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("seat_claim_by_key")
public class SeatClaim {
    @PrimaryKey
    private SeatClaimKey key;

    @Column("owner_id")
    private UUID ownerId;

    @Column("claim_token")
    private UUID claimToken;

    @Column("status_code")
    private String statusCode;

    @Column("held_until")
    private Instant heldUntil;

    public SeatClaim() {}
    // Add constructors, getters/setters, and owner verification policy.
}
```

These snippets are **mapping skeletons**, not complete standalone Java sources. Mapping helps read/return entities, while **ownership-decision operations** belong in a service using conditional CQL/LWT and checking `[applied]`. Never substitute `repository.save(claim)` for `INSERT IF NOT EXISTS` simply because the entity has the right composite key.

If using Spring Data's `@Version` optimistic locking, understand its behavior and supported versions: version checks protect **updating a single entity** from lost updates, but do not guarantee uniqueness across usernames/seats if writers hit **different primary keys**. Choosing canonical keys and conditional claims remains a schema/business decision.

## 14. Performance, Contention, and Operations

LWT is suited for protecting a **critical invariant**, provided you budget for latency and load.

### 14.1. Hot Keys and Contention

A popular seat going on sale to thousands of customers simultaneously produces **thousands of LWTs on the same canonical key**. Paxos must arbitrate contention, so p95/p99 latency and error rates can spike sharply. You cannot raise throughput on **one unique key** simply by adding a shard to the primary key while keeping the "one unique seat" invariant: sharding creates multiple independent keys and destroys uniqueness.

Application-layer mitigations include queues/waiting rooms, rate limiting, bounded jittered backoff, status caches solely for **load shedding** (never deciding ownership), and reporting the seat as claimed once a clear LWT result arrives.

### 14.2. Metrics to Observe

| Signal | What to Understand |
| --- | --- |
| LWT apply rate / conflict rate | Successful claims vs. legitimate competing requests |
| P50/P95/P99 latency of conditional statements | Paxos contention, replicas, and network baseline |
| Timeouts, unavailable errors, retry counts | Whether **unknown outcomes** are occurring |
| Hold/release frequency per canonical key | Hot keys and tombstone pressure |
| Overdue `HELD` claims | Stalled expiry workers or workflows |
| Claims with mismatched owner/token | Idempotency, normalization, or multi-writer coordination bugs |
| Payment/ticket state mismatch with claims | Reconciliation needed in multi-step workflows |
| Replicas/repair/compaction/clock offset | Protects deletes, TTLs, and timestamps; prevents zombie data |

For failed requests, separate **`[applied]=false` due to conflict** from **unavailable/timeout**. Do not infinitely retry `IF NOT EXISTS` when someone else holds the seat, and never expose a rival's claim metadata in public logs.

### 14.3. Multi-DC and Failover Procedures

An active-active multi-DC application must define **which DC is authorized to decide a given canonical key**. Inconsistently configured or uncoordinated serial consistency on the same key can violate uniqueness expectations during inter-region partitions. Test multi-DC concurrent writers claiming the same key, network faults, coordinator failover, retries, and recovery.

Higher consistency levels do not turn a **LWT claim → payment → profile/ticket write → release** workflow into a system-wide transaction. Primary workflow risks usually lie in **downstream steps** after the claim succeeds; those require idempotency, outboxes/event logs, or proper compensation.

## 15. Common Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| `SELECT` empty then `INSERT` | Race across writers | `INSERT IF NOT EXISTS` on the same canonical key |
| Using `save` as a UNIQUE constraint | Upsert can overwrite by timestamp | Conditional write and check `[applied]` |
| Including `owner_id` in the seat-reservation key | Two owners create two separate keys | Key must identify **the resource to protect** |
| Treating `[applied]=false` as always meaning someone else won | Client's own retry gets misreported | Stable `claim_token`, owner check, and idempotency |
| Treating timeout as definite failure | Risk of double charging or state drift | Unknown outcome → safe read/reconcile/retry |
| Releasing seat by `seat_id` alone | Accidentally deletes a newer generation's claim | CAS with owner, token, status, and version if needed |
| Setting TTL on only one column of the claim | Remaining columns keep row alive; `IF NOT EXISTS` fails | Apply TTL to all claim columns or use controlled expiry worker |
| Renewing lease without expiry worker checking version | Accidentally deletes a renewed claim | Lease generation/version and conditional release |
| Arbitrary `LOCAL_SERIAL` across multiple DCs | Uniqueness scope may fall short of expectations | Align serial policy / DC routing with invariant |
| Running LWT per seat and assuming three seats are atomic | Partial holds requiring compensation | Saga or suitable canonical aggregate |
| Using LWT on `slot_start` to forbid overlapping intervals | Intervals with different starts still overlap | Discrete fixed slots or interval-checking model |
| Trading correctness for caches / secondary indexes | Ownership is not decided atomically | Caches shed load; LWT on canonical key decides |

## 16. Pre-Deployment Design Checklist

1. **Define the invariant:** unique seat per event, username per tenant, or global?
2. **Canonicalize inputs:** every writer maps the same business object to **the exact same full primary key**.
3. **Use one source of decision:** a claim table clearly keyed for arbitration; read models are projections only.
4. **Choose conditional writes:** `IF NOT EXISTS` for claims, `IF ...` for confirm/release/version.
5. **Choose serial/regular consistency:** match RF, local DC, and global/local uniqueness requirements.
6. **Inspect `[applied]` and exceptions:** conflicts are business outcomes; timeouts require reconciliation.
7. **Keep stable idempotency tokens:** retries never invent new intents; ownership is always verified.
8. **Define expiration:** leases/TTLs, clocks, workers, and deadline races without deleting fresh claims.
9. **Never assume multi-key atomicity:** for multi-seat or multi-slot bookings, design sagas/compensation or alternatives.
10. **Test on a real cluster:** concurrency, lost responses, node failures, multi-DC, retries, TTLs, and tombstones.
11. **Monitor hot keys and latency:** LWT costs more than upserts and faces contention.
12. **Protect authorization and privacy:** owners come from authenticated principals; never leak competitor claim metadata.

## 17. Scenario Exercises

**Scenario A — Two Customers, One Seat.** Two concurrent requests run `SELECT` then `repository.save` for seat A-12. Both see the seat empty. Can you guarantee at most one customer holds it?

**Hint:** No. That is a read-then-write race. Create canonical key `(tenant, event, seat)`, use `INSERT IF NOT EXISTS`, and check `[applied]`.

**Scenario B — Timeout After Claim.** `INSERT IF NOT EXISTS` times out; the client retries with the same `claim_token` and receives `[applied]=false`. Should you immediately return `409`?

**Hint:** Not yet. The first request may have created the row. Check the claim by token/owner via an approved consistent read path; classify unknown outcomes instead of treating retries as competitors.

**Scenario C — Accidental Cancellation.** Claim token T1 expired and was released; the same seat was re-claimed with token T2. A stale worker sends `DELETE` by full key without checking token. What is the risk?

**Hint:** It can delete T2. Use `DELETE ... IF claim_token = T1 AND status_code='HELD'` and check the result.

**Scenario D — Username Registration.** `Alice` and `alice` count as the same name under product rules, yet two services normalize differently and write to two partitions. Can LWT save you?

**Hint:** No. Two different canonical keys let both claims succeed. Normalize consistently **before** running LWT.

**Scenario E — Three Seats on One Order.** A-12 and A-13 succeed, A-14 fails. Can you assume the three-seat group rolled back automatically?

**Hint:** No. Independent partitions. Conditionally release the already-held claims, track outcomes, and reconcile—or design a suitable aggregate/external coordinator.

**Scenario F — Renewed Lease.** A worker reads an expired lease at 11:10. The customer extends until 11:20, yet the worker still deletes it merely because status is `HELD`. How do you prevent this?

**Hint:** Lease renewal bumps version/lease generation via CAS; the expiry worker releases only if token, status, **and observed version** still match, rather than acting on stale reads.

**Scenario G — Two Datacenters.** Writers in east and west can both claim the same username. Each picks `LOCAL_SERIAL` and considers it a global uniqueness guarantee. Is this design safe by default?

**Hint:** No. Clarify serial consistency scope and routing, apply a consensus policy matching the global invariant, and test cross-DC network partitions.

## Conclusion

To **design reservations or unique registrations by key** in Cassandra, the most important step is identifying the **canonical key shared by all competing requests**. On that key, `INSERT IF NOT EXISTS` and **LWT** `UPDATE`/`DELETE ... IF` statements arbitrate conditional claims, confirmations, and releases. `[applied]` reports the condition outcome; **a timeout proves neither success nor failure**.

In Spring Data Cassandra, repositories, entity mapping, and templates help structure the application, but **do not automatically enforce uniqueness on arbitrary columns or atomic multi-partition transactions**. A resilient design follows the sequence: **define invariant → normalize key → LWT on canonical partition → appropriate serial consistency → token/idempotency → safe leases and releases → compensating workflows → testing contention/timeouts/multi-DC**. Done right, the system prevents two customers from owning the same key while accounting for the cost and boundaries of reservations in a distributed database.
