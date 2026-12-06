# Distinguishing Immediate Consistency Needs from Eventual Consistency

## 1. Why Classify Consistency Levels Before Choosing Technology?

In a Java application, a single user action can mutate several kinds of data. When a customer reserves a seat for a workshop, the system must verify availability, create the registration, update seat counts, send an email, and include the workshop in reporting. Not all of those steps need to finish at the exact same instant.

If the system **confirms a booking even though capacity is already full**, a business rule is broken. Conversely, if the registration count on a statistics page lags by a few seconds, business operations may still remain valid. The difference lies in **consistency requirements**: which data must satisfy invariants immediately when an operation is confirmed, and which data may update later while eventually catching up to the source state.

This lesson belongs to the **Storage Requirements** chapter of the `DATA_PERSISTENCE_FUNDAMENTALS` module. The objective is to turn a business requirement into a **verifiable consistency contract**, then select the matching data model, schema, queries, transactions, concurrency control, Java persistence boundaries, error-handling strategy, security, backups, and performance optimizations. Before picking a database, cache, queue, or multi-service architecture, answer: **what goes wrong if a value is stale?**

### Running Scenario: Limited-Capacity Workshop Registration

An application has workshop `W42` with two seats. Three users may click "Register" concurrently. Following the action, the system persists or updates:

- Remaining seat count and accepted registration record.
- "You are registered" status in the user's profile.
- Registration counter on the workshop listing page.
- Search index and daily registration summary table.
- Confirmation email and in-app notification.

These pieces of data are related, yet their sensitivity to lag differs. Proper design starts from business rules before deciding how to write and read each one.

## 2. Distinguishing Types of Guarantees

### 2.1. Immediate Consistency at the Business Level

An **invariant** is a condition that must always hold across committed transaction states. In our example:

- Confirmed registrations must never exceed workshop capacity.
- If the rule is one seat per person, one user must never hold two confirmed registrations for the same workshop.
- A confirmed request must be retrievable from the authoritative data source under the read contract.
- If a booking state transition requires multiple changes in the same database, related changes must `commit` together or `rollback` together.

**Immediate consistency** here describes application behavior: once the system **confirms success** for an operation, the relevant invariants hold in the authoritative source. Do not assume that every cache, read replica, or client device sees the change instantaneously.

### 2.2. Eventual Consistency

A copy or derived dataset may temporarily lag behind the source, provided propagation/update processes continue running and mechanisms exist to detect and resolve failures so it **converges to the correct state**. Examples:

- A workshop already has two registrations, yet the browse-page counter briefly shows "1 registered".
- Search results or dashboards do not yet reflect the latest registration.
- Confirmation email has not arrived even though the registration is saved.

**Eventual consistency does not automatically promise a maximum propagation time.** If the business requires "95% of copies update within 5 seconds; any failed copy triggers alerts and reconciliation", that is an additional operational requirement that must be designed and measured. Explicitly state acceptable lag instead of simply writing "sync asynchronously".

### 2.3. Consistency, Isolation, Durability, and Availability Are Separate Axes

| Concept | Core question | Example |
| --- | --- | --- |
| Business invariant | Once confirmed, what must never be false? | Never book beyond capacity |
| Atomicity | Which changes must succeed or abort together? | Decrement seats and insert registration |
| Isolation | How do concurrent transactions observe and affect each other? | Two users racing for the last seat |
| Distributed consistency | Over what scope are read/write orders guaranteed? | Reading from leader after write confirmation |
| Durability | After `commit`, how resilient is data to failures? | WAL, replication, DB fsync settings |
| Availability | When a node or link fails, which operations still succeed? | Listing page serves cached data |
| Freshness | How far behind the source can a copy lag? | Search index lags by 3 seconds |
| RPO/RTO | In a major incident, what is max data loss and recovery time? | Disaster recovery targets for data store |

In distributed systems theory, `linearizability` governs real-time ordering of individual operations, whereas `serializability` means the outcome of concurrent transactions matches some serial execution. They are **not synonymous**. A database running at `SERIALIZABLE` isolation does not automatically guarantee remote read replicas are immediately up to date. Upholding business invariants requires evaluating DB mechanisms, read routing, concurrency, and acknowledgment timing together.

## 3. Start from the Consequences of Stale Data

A practical way to classify data is to describe **the worst outcome if a read or write lags**, rather than vaguely labeling items "critical" or "non-critical".

| Data / action | If delayed or stale | Suggested guarantee | Decision authority |
| --- | --- | --- | --- |
| Remaining seats when accepting registration | Overbooking capacity | Decide via conditional DB write inside a transaction | Capacity & registrations in transactional DB |
| Confirmed registration | User falsely confirmed or loses attendance right | Durable write and consistent lookup after `commit` | Registration record with unique key |
| One-seat-per-person rule | Duplicate registrations created | Unique constraint enforced in the same transaction | Authoritative DB |
| Permission or account lock status for sensitive actions | Revoked user still performs action | Check permissions from a sufficiently fresh source per policy | Authoritative auth service/DB |
| Browse-page counter | Shows slightly outdated count | Bounded lag acceptable | Reconciled projection/cache |
| Search index | New item briefly missing from search | Bounded lag acceptable if UX permits | Search index |
| Analytical dashboard | Recent transactions missing for minutes | Declared staleness acceptable | Analytical store |
| Confirmation email | User waits for email | Async delivery with retries and monitoring | Outbox/worker/email provider |
| "My Registrations" screen right after confirmation | User thinks booking failed and retries | Needs **read-your-writes** or displaying confirmed state | Read from authoritative source |
| Public recommended events list | Recommendations reorder slowly | Usually tolerates lag | Derived data |

These classifications are **examples**: an informational counter may lag; if that same counter gates registration acceptance, it enters the decision path and needs stronger guarantees. Even the same data field can need different guarantees depending on the operation.

### Latency Example: Turning Prose into a Measurable Contract

Instead of "reports may be slightly delayed", specify:

| Illustrative contract | Verification method |
| --- | --- |
| After the API returns `CONFIRMED`, reading the registration from the transactional source shows the record | Write, receive confirmation, query consistent lookup endpoint |
| Remaining seats are non-negative and never exceed capacity across all committed transactions | Execute concurrent requests and verify DB state |
| 99% of registration events are reflected in the counter within 10 seconds | Measure time from commit to projection reaching matching version |
| If counter lag exceeds 60 seconds, trigger an alert and display last-updated timestamp | Monitor end-to-end lag; simulate worker pause |
| Emails enter a durable job queue on registration commit and send under retry policy | Verify transactional outbox and replay after failure |

Numbers like 10 seconds, 60 seconds, and 99% are **illustrative placeholders showing how to write requirements**. Real thresholds must come from product, users, and operational constraints. A replica/projection SLO can still be breached during incidents; designs must specify behavior when thresholds are exceeded.

## 4. Deriving Transaction Boundaries from Invariants

### 4.1. What Must Happen Inside One Transaction?

In a two-seat workshop, confirming a registration simultaneously requires:

1. Verifying availability via a **conditional update in the DB**, not from a stale cached counter.
2. Creating the registration record and blocking duplicates.
3. Recording an event to update derived data later.

If all three live in the same relational DB, they can share **one DB transaction**. Do not run "decrement seats and `commit`" followed by "insert registration and `commit`", as that breaks atomicity.

Diagram:

```mermaid
flowchart LR
    A[User requests registration] --> B[Application Service]
    B --> C[(Transactional DB)]
    C --> D[Check and decrement seats]
    D --> E[Create registration]
    E --> F[Write outbox]
    F --> G[COMMIT]
    G --> H[Return confirmation]
    G --> I[Worker reads outbox]
    I --> J[Counter projection]
    I --> K[Search index]
    I --> L[Notifications]
```

The DB flow guarantees "claim seat + create registration + record outbox intent" forms one atomic unit. Counters, search, and emails execute afterward. Never hold a DB transaction and connection open while waiting for an email service or search cluster; that prolongs locks without making external systems part of the JDBC transaction.

### 4.2. Sample Data Schema

The following example uses PostgreSQL; type names and syntax may vary on other DBMSs.

```sql
CREATE TABLE workshops (
    id              BIGINT PRIMARY KEY,
    title           VARCHAR(200) NOT NULL,
    capacity        INTEGER NOT NULL CHECK (capacity >= 0),
    seats_remaining INTEGER NOT NULL,
    CONSTRAINT ck_workshop_seats
        CHECK (seats_remaining >= 0 AND seats_remaining <= capacity)
);

CREATE TABLE registrations (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    workshop_id BIGINT NOT NULL REFERENCES workshops(id),
    user_id     BIGINT NOT NULL,
    request_id  UUID NOT NULL UNIQUE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_registration_one_seat UNIQUE (workshop_id, user_id)
);

CREATE TABLE outbox_events (
    id            BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_type    VARCHAR(100) NOT NULL,
    aggregate_id  BIGINT NOT NULL,
    payload       JSONB NOT NULL,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    processed_at  TIMESTAMPTZ
);

INSERT INTO workshops (id, title, capacity, seats_remaining)
VALUES (42, 'Workshop Java', 2, 2);
```

There are three layers of protection:

- `CHECK` keeps each row's seat counts within valid bounds.
- `UNIQUE(workshop_id, user_id)` enforces one seat per person. If business rules allow buying multiple seats, replace this with an appropriate model and check.
- `UNIQUE(request_id)` identifies the same logical request when a client retries after a timeout. To return a correct idempotent response, the service must store or retrieve the outcome tied to `request_id`, and validate that the repeated request carries matching parameters and authorized principal.

A `CHECK` constraint alone **does not guarantee** `seats_remaining` matches the count of registration rows. Cross-table consistency comes from performing mutations in the same transaction, including future cancellations or edits.

### 4.3. Consistent Writes via Conditional Updates

```sql
BEGIN;

UPDATE workshops
SET seats_remaining = seats_remaining - 1
WHERE id = :workshop_id
  AND seats_remaining > 0
RETURNING id, seats_remaining;

-- If no single row is returned: ROLLBACK and return sold-out / not-found error.

INSERT INTO registrations (workshop_id, user_id, request_id)
VALUES (:workshop_id, :user_id, :request_id)
RETURNING id;

-- Use the id returned from INSERT to write the outbox row:
INSERT INTO outbox_events (event_type, aggregate_id, payload)
VALUES (
    'RegistrationConfirmed',
    :registration_id,
    jsonb_build_object(
        'registrationId', :registration_id,
        'workshopId', :workshop_id,
        'userId', :user_id
    )
);

COMMIT;
```

Named parameters like `:workshop_id` illustrate flow; plain JDBC uses `?` placeholders in `PreparedStatement`. The service must execute the row-count checks in comments on the **same connection and transaction**. If `INSERT` violates `UNIQUE`, roll back the entire transaction so a seat is not deducted without a registration. Never catch a duplicate violation and still `commit` the seat decrement.

Conditional updates on one row protect single-seat races in RDBMSs with proper row update locking. If invariants span multiple rows or resources, evaluate isolation levels, locks, constraints, and `write skew` risks. Do not assume `READ COMMITTED` handles every multi-row rule.

## 5. Reading the Latest Data: Choose the Right Read Source

A common bug is writing to the primary DB and immediately reading from a lagging `read replica` or stale cache. The user receives "Registration confirmed", yet "My Registrations" displays "Not registered".

### 5.1. Read-Your-Writes

**Read-your-writes** guarantees that a session or user reading back can see the effects of their own confirmed writes. Options include:

- Route lookups of recently written registration state to the **authoritative DB** instead of a lagging replica.
- After a write, temporarily route critical reads for that session to the source that confirmed the write; requires session tracking and an appropriate window.
- If the distributed DB provides a token/LSN/version, read from a replica only after it has caught up to that write position.
- Display the API-confirmed state immediately in the UI, while still validating subsequent actions against the authoritative source.

`Read-your-writes` does not mean all users and all copies see every update at the exact same instant. If a screen displays cached status, label it as approximate and never let stale values drive critical decisions.

### 5.2. Where Are Caches and Replicas Appropriate?

| Read need | Recommended source | If derived source is stale |
| --- | --- | --- |
| Decide whether to allow booking | Authoritative DB + conditional update | Never use cache for the final decision |
| Confirm user has a seat | Registration record at guaranteed-fresh source | Route to primary or wait until replica reaches write marker |
| Discovery page total registrations | Cache/projection | Show count with "updated at..." hint if helpful |
| Search workshops by name/keyword | Search index | Tolerate delayed indexing per contract |
| Trend reporting | Warehouse/read replica | State data cutoff and measured lag |

**Distinguish replica lag from cache TTL:** TTL controls when a cache entry expires, without guaranteeing fresh data has reached the reload source. A projection can lag indefinitely if a worker stops or messages fail. Monitor lag, implement retries, and reconcile.

### 5.3. Consistent Snapshot Reads Across Multiple Values

Sometimes an API returns workshop details, remaining seats, and registration lists together. Separate `SELECT` statements under `READ COMMITTED` can observe data from different points in time, even though each statement is individually valid. If the contract demands a consistent snapshot, use a single query or a read transaction at an isolation/snapshot level supported by the DB. Never claim a multi-query report reflects "one exact point in time" without a mechanism ensuring it.

## 6. Data Allowed to Lag: Projections, Caches, and Events

### 6.1. Source Data and Derived Data

The **source of truth** is the authoritative store deciding business state. A **projection** is a representation computed from the source to serve a specific read need. For example:

- `registrations` is the source deciding whether a user holds a seat.
- `workshop_registration_counts` is a projection for fast discovery-page reads.
- A search index stores workshop details and registration counts for search.
- A dashboard aggregates daily counts from transactional events.

Projections may update asynchronously, but must never assume authority over business rules they were not built to protect.

### 6.2. Event-Driven Updates and the Outbox

Writing to two places sequentially is error-prone:

```text
1. COMMIT registration in DB
2. Publish message to broker
   ↳ App can crash between 1 and 2: DB updated, no event emitted.
```

The transactional outbox closes this gap by **writing the event record in the same transaction as the source mutation**. A worker reads the outbox and publishes to the broker or updates projections. However, the worker may deliver the message and crash before marking it sent, causing **duplicate** deliveries. An outbox ensures reliable replay when operated and recovered properly; **it does not automatically deliver end-to-end exactly-once processing**.

```mermaid
sequenceDiagram
    participant API as Java Service
    participant DB as Source DB
    participant W as Outbox Worker
    participant P as Projection
    API->>DB: BEGIN + registration + outbox + COMMIT
    DB-->>API: COMMIT succeeded
    API-->>API: Return CONFIRMED
    W->>DB: Read unprocessed outbox rows
    DB-->>W: Event E123
    W->>P: Apply E123
    P-->>W: ACK
    W->>DB: Mark/checkpoint processed
    Note over W,P: May redeliver E123 after timeout
```

### 6.3. Idempotent Consumers and Out-of-Order Events

Suppose a projection maintains total registrations per workshop. If a consumer merely runs:

```sql
UPDATE workshop_registration_counts
SET total = total + 1
WHERE workshop_id = :workshop_id;
```

each time an event arrives, a redelivered message increments the count twice. One safeguard records processed event IDs and updates the projection **inside the same consumer DB transaction**:

```sql
BEGIN;

INSERT INTO processed_events (consumer_name, event_id)
VALUES ('registration-counts', :event_id)
ON CONFLICT DO NOTHING;

-- Update the counter only if the INSERT above actually added one row.
-- If event ID already existed, do not increment again.

UPDATE workshop_registration_counts
SET total = total + 1
WHERE workshop_id = :workshop_id;

COMMIT;
```

The SQL above illustrates the **pattern**; application code must check the `INSERT` affected-row count and **skip** the `UPDATE` if the event ID was already recorded. Define `processed_events` with a unique constraint on `(consumer_name, event_id)` and run updates in the same transaction. Concurrent consumers targeting the same workshop also need atomic updates or appropriate locking.

If events can arrive **out of order**, deduplicating event IDs alone is not enough. For "overwrite current state" projections, include `aggregate_version` or a meaningful per-aggregate sequence number. Consumers can skip older versions, though **missing intermediate events** must still be considered. For additive/subtractive counters, skipping out-of-order events can corrupt totals; order per aggregate key, track checkpoints, and/or **recompute from the source DB**. With multiple concurrent writers lacking a global order, define a conflict-resolution strategy rather than treating timestamps as an absolute ordering.

### 6.4. Reconciliation to Achieve Eventual Consistency

A reliable derived system follows this loop:

1. Record events/versions at the source.
2. Publish and consume with retries, rate limits, and error classification.
3. Monitor backlog size, oldest unprocessed event age, and source-to-projection lag.
4. Route poison/broken events to a separate dead-letter flow with repair and replay tools.
5. Periodically reconcile projections against the source, fixing drift or rebuilding completely when needed.

Eventual consistency is operationally meaningful only when you can **detect and repair non-convergent data**.

## 7. Concurrency Control: Immediate Consistency Does Not Come from "Reading Very Fast"

Suppose exactly one seat remains:

```text
A: SELECT seats_remaining = 1
B: SELECT seats_remaining = 1
A: allow booking
B: allow booking
A: UPDATE seats_remaining = 0 + INSERT registration
B: UPDATE seats_remaining = 0 + INSERT registration
=> Without concurrency control, two registrations can claim one seat.
```

Speeding up the `SELECT` query does not fix the race condition. The rule must be enforced **at write time**:

```sql
UPDATE workshops
SET seats_remaining = seats_remaining - 1
WHERE id = :workshop_id AND seats_remaining > 0;
```

The conditional update is coordinated by the DB's locking/concurrency rules. The service proceeds only if exactly one row was modified and inserts the registration inside the same transaction.

Strategies for more complex invariants:

| Strategy | Suitable for | Trade-offs to accept |
| --- | --- | --- |
| PK/UNIQUE/CHECK/FK constraints | Invariants expressible in schema | Must be designed accurately upfront |
| Atomic conditional update | Quantities/states on a single row | Does not cover arbitrary multi-row rules |
| Pessimistic locking (`SELECT ... FOR UPDATE`) | Decisions depending on locked row state | Increases lock waits and deadlock risk |
| Optimistic locking (`version`) | Rare conflicts needing overwrite detection | Callers must handle conflicts/retries |
| `SERIALIZABLE` | Complex multi-row invariants when DB supports it | Higher overhead; requires full-transaction retries |

Never equate "each SQL statement is atomic" with "multiple SQL statements in a service are atomic together". Commit order, transaction boundaries, isolation levels, and locking must be designed together.

## 8. When Data Spans Multiple Services or Data Stores

Suppose "registration" lives in one service and "payment" in another, each with its own DB. A local JDBC transaction cannot commit across both. Without suitable distributed transactions, model a **stateful multi-step business workflow**:

```text
PENDING_PAYMENT
    |
    +-- payment succeeds --> CONFIRMED
    |
    +-- payment fails / expires --> CANCELLED and release held seat
```

One pattern uses a **temporary hold** with an expiration deadline, protecting capacity immediately on hold creation and converting the hold to confirmed when payment succeeds. Handle payment retries/idempotency, hold expiration, late callbacks, and compensating actions. A saga coordinates steps and compensations; **a saga does not turn separate DBs into one atomic transaction**, so intermediate states must be acceptable by design.

The decisive question is: **what was promised to the user at each state?** Never return `CONFIRMED` before payment/seat-hold preconditions are satisfied under the contract. If business rules strictly require immediate cross-resource atomicity, revisit data ownership boundaries and transaction technology before adopting an asynchronous model.

## 9. Handling Connection Errors, Timeouts, and Duplicate Requests

A client-side error does not always mean the transaction failed to commit. Specifically, if the connection drops while awaiting the `COMMIT` response, DB state is **unknown**.

| Error encountered | Detection / recovery |
| --- | --- |
| Request failed before sending | Client may retry per policy with the same request ID |
| Constraint violation before commit | Roll back everything; return business error or look up existing request |
| Deadlock or serialization failure | Roll back; if safe, retry the **entire transaction** with limits |
| Timeout during commit | Query `request_id` or business key in authoritative DB before starting a new transaction |
| Outbox duplicate delivery | Consumer deduplicates using event ID/version |
| Projection worker stopped | Source remains valid; measure lag, restart, replay, and reconcile |
| Lagging replica | Route read to fresh source or wait for target version |
| Cache expired while DB unavailable | Per policy, return error or serve stale data only for non-sensitive reads |

With a unique `request_id`, the service can check for an existing outcome before creating a registration. Still keep the DB unique constraint because two identical requests can arrive concurrently. On `UNIQUE(request_id)` violation, roll back and read back the existing record by request ID rather than deducting a second seat. Verify the caller principal and payload so a reused key never leaks or misapplies another request's outcome.

Configure timeouts on connections, queries, and workers; limit retry counts and use exponential backoff with jitter where appropriate. Aggressive retry storms while the DB is overloaded prolong outages. Logs should include correlation IDs, timestamps, categorized error codes, and lag, while excluding secrets or unneeded sensitive data.

## 10. Designing Java Persistence Boundaries

In Java applications, separate decision coordination from DB interaction:

```text
Controller / API
    |
RegistrationService (business checks, transaction)
    |
    +--- RegistrationRepository --\
    +--- WorkshopRepository ------+--> JDBC / DataSource --> Source DB
    +--- OutboxRepository --------/
    |
OutboxWorker --> Broker/Consumer --> Projection/Cache/Email
```

The service coordinates mutations that must be atomic, while repositories define queries and result mapping. If multiple repositories participate in one JDBC transaction, they must **share the same `Connection`** or be coordinated by a transaction manager. Calling repositories that each open separate auto-commit connections **does not form a shared transaction**.

The Java 17/JDBC example below illustrates decrementing seats, creating the registration, and writing the outbox on one connection. For brevity, `SQLException` propagates to the caller/API for classification, and duplicate `request_id` lookup should be handled in the outer handler as discussed earlier.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.UUID;
import javax.sql.DataSource;

public final class RegistrationService {
    private final DataSource dataSource;

    public RegistrationService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public long reserve(long workshopId, long userId, UUID requestId)
            throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                int updated;
                try (PreparedStatement statement = connection.prepareStatement(
                        "UPDATE workshops "
                      + "SET seats_remaining = seats_remaining - 1 "
                      + "WHERE id = ? AND seats_remaining > 0")) {
                    statement.setLong(1, workshopId);
                    updated = statement.executeUpdate();
                }

                if (updated != 1) {
                    throw new IllegalStateException(
                        "Workshop does not exist or is sold out");
                }

                long registrationId;
                try (PreparedStatement statement = connection.prepareStatement(
                        "INSERT INTO registrations "
                      + "(workshop_id, user_id, request_id) "
                      + "VALUES (?, ?, ?) RETURNING id")) {
                    statement.setLong(1, workshopId);
                    statement.setLong(2, userId);
                    statement.setObject(3, requestId);
                    try (ResultSet rows = statement.executeQuery()) {
                        if (!rows.next()) {
                            throw new SQLException("No registration ID returned");
                        }
                        registrationId = rows.getLong(1);
                    }
                }

                try (PreparedStatement statement = connection.prepareStatement(
                        "INSERT INTO outbox_events "
                      + "(event_type, aggregate_id, payload) "
                      + "VALUES ('RegistrationConfirmed', ?, "
                      + "jsonb_build_object('registrationId', ?, "
                      + "'workshopId', ?, 'userId', ?))")) {
                    statement.setLong(1, registrationId);
                    statement.setLong(2, registrationId);
                    statement.setLong(3, workshopId);
                    statement.setLong(4, userId);
                    statement.executeUpdate();
                }

                connection.commit();
                return registrationId;
            } catch (SQLException | RuntimeException error) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            }
        }
    }
}
```

Key practical caveats:

- `UPDATE` and `INSERT` execute in the same transaction; a constraint error rolls back the seat decrement too.
- `PreparedStatement` binds parameters safely instead of concatenating user input into SQL.
- `RETURNING id` and `jsonb_build_object` are PostgreSQL syntax, not portable verbatim to all DBs.
- If `commit` succeeded on the DB before the network response was lost, calling `rollback` in `catch` **does not undo** the committed transaction. Callers must reconcile via `requestId`.
- Writing to the outbox does not mean the email was sent or the dashboard updated; those remain asynchronous outcomes tracked separately.
- When using Spring, manage transactions with framework facilities while keeping transaction boundaries, idempotency, and error rules intact.

## 11. Security and Deletion Requirements Can Mandate Stronger Consistency

Not all lag-tolerant data is harmless. A search index may tolerate lag when adding a new document, yet when a user's **view access is revoked**, stale search entries must not expose content they can no longer view.

Guidelines:

- **Authorization checks must rely on sufficiently fresh state** per policy. Caches or search indexes can identify candidate items, but before returning sensitive content verify access against the authoritative store or an equivalent revocation guarantee.
- **Soft/hard deletes:** derived systems must process deletion events using tombstones, guard against stale events resurrecting deleted records, and run reconciliation.
- **Multi-tenancy:** both source and projections must carry `tenant_id` or ownership context and enforce authorization on every query path, not just UI filters.
- **Sensitive fields:** avoid copying sensitive credentials or PII into outboxes, logs, or search indexes unless strictly needed and protected.
- **Retention and backups:** projections can be rebuilt from sources, while backups, encryption keys, and derived stores still need independent retention/deletion policies. Moving to async propagation does not waive security obligations.

If policy demands hiding content **immediately upon permission revocation**, reading from a lagging projection without an authorization check violates the design, even if the projection meets its "10-second statistical lag" SLO.

## 12. Impact on Schema Migrations, Backups, and Performance

### 12.1. Schema Evolution

When the source DB and multiple consumers deploy on independent schedules, schema changes must stay backward-compatible over time:

1. Add new fields in the source DB so older application versions continue functioning.
2. Emit events with a `schema_version` or compatible contract so older consumers still handle existing fields.
3. Update consumers and projections in a controlled sequence; backfill historical data if needed.
4. Monitor lag/drift; drop legacy fields/contracts only after all consumers have migrated.

Because events can be replayed days later, consumers must handle older event versions or run conversion steps. Never assume every queued message shares one schema version.

### 12.2. Backups and Recovery

Recovery encompasses more than core business tables. Verify whether:

- The outbox can be backed up and replayed safely.
- Consumers maintain checkpoints or `processed_events` to prevent double counting after restore.
- Projections can be rebuilt from source tables or event logs.
- Replicas and caches know which point to refresh or resync from.
- Encryption keys, schema metadata, and backups are all present for recovery.

**RPO/RTO differ from normal projection lag.** RPO bounds data loss in a disaster; RTO bounds recovery time. Projection lag measures how fast derived views catch up during normal operation. Each requires distinct targets and drills.

### 12.3. Performance and Indexes

For immediate writes, excessive indexes or extra work inside the transaction increases lock hold times and API latency. Offloading derived updates to workers shortens response paths in exchange for lag tracking, reconciliation, and operational overhead. Tune based on measurements:

| Signal | What it reveals |
| --- | --- |
| `p95/p99` registration transaction latency | How slow the confirmation path is |
| Failed updates (sold out) / unique violations | Contention pressure and client retry behavior |
| Connection wait time | Pool or DB overload |
| Lock waits / deadlocks / serialization retries | Transaction contention impacting users |
| Age of unprocessed outbox events | Event pipeline lag or failure |
| Source → projection lag by timestamp/version | Whether freshness contracts are met |
| Projection drift vs. source | Whether data actually converges accurately |
| Duplicate, failed, and retried email counts | Idempotency behavior at external systems |

Never declare requirements met from a single average metric. Inspect tail latency distributions, peak load, and disconnect scenarios.

## 13. Decision Workflow for a New Data Type

When adding a new field, table, or projection, follow this process:

1. **Write the invariant:** what must hold after confirmation? State it testably, e.g., "confirmed registrations never exceed capacity".
2. **Identify the decision point:** which component accepts or rejects the action? It must hold sufficiently fresh data and concurrency control.
3. **Locate the source of truth:** who owns the record, where are primary/unique keys and versions, and which tables share a transaction?
4. **Classify derived data:** how much lag can search, caches, reports, and emails tolerate; what do users see while lagging?
5. **Define read contracts:** need latest state, read-your-writes, or stale reads? Is there a fallback when replicas lag?
6. **Specify errors and retries:** on disconnect during commit, how do you reconcile? How are duplicate, out-of-order, or missing events handled?
7. **Quantify and monitor:** choose metrics, lag thresholds, alerts, reconciliation, and drift repair.
8. **Verify operations:** do permissions, deletion, migrations, backups, recovery, and cost/performance targets hold?

### Concise Requirement Document Example

```text
Feature: Limited-seat workshop registration

Invariants:
- Whenever CONFIRMED is returned, a valid registration exists in the source DB.
- Total confirmed registrations never exceed capacity.
- Each user holds at most one seat per workshop.

Source:
- workshops + registrations + outbox_events in the same transactional DB.

Writes:
- Conditional seat UPDATE, registration INSERT, outbox INSERT in one transaction.
- Unique request_id; if commit outcome is ambiguous, look up by request_id.

Reads:
- "My registrations" endpoint guarantees read-your-writes.
- Discovery page may use projection, never decides seat availability.

Lag-tolerant data:
- Counters and search: freshness SLO, lag monitoring, and reconciliation.
- Email: async delivery, retries, and duplicate suppression.

Failures:
- Never finalize confirmation if DB cannot commit.
- Worker disconnects do not lose committed outbox rows.
- Consumers handle duplicate and out-of-order events per contract.

Verification:
- Test seat contention, mid-transaction errors, commit timeout,
  worker stop, duplicate events, lagging replica reads, and restore.
```

## 14. Practice Exercises and Completion Criteria

### Exercise 1 — Classify Workshop Requirements

Create a table covering: register, cancel registration, check remaining seats, view public counter, search workshops, receive email, and view dashboard. For each operation, document:

- Invariant or consequence of stale data.
- Acceptable lag and who approves it.
- Data source and read/write routing.
- Failure modes, recovery, and metrics.

**Requirement:** explain why seat availability during booking must not come from a cached counter, while discovery-page counts may use a projection.

### Exercise 2 — Transactions and Concurrency

Set up a test PostgreSQL DB with two seats and send parallel registration requests:

1. Allow at most two successful registrations.
2. Never produce `seats_remaining < 0`.
3. Repeated requests with the same `request_id` do not consume extra seats.
4. Intentionally trigger an `INSERT` error after decrementing seats; verify the transaction rolls back.
5. Simulate a client losing response during commit; query by request ID before deciding whether to retry.

Use database state as proof, not just HTTP status codes.

### Exercise 3 — Slow Counter Updates and Crash Recovery

Build an outbox worker and `workshop_registration_counts` projection:

1. Complete a registration; verify the outbox contains the event.
2. Pause the worker: source stays accurate while projection begins lagging.
3. Restart the worker and measure catch-up time.
4. Replay the same event; verify the counter does not increment again.
5. Intentionally deliver events out of order; describe handling and reconciliation strategies.
6. Truncate and rebuild the projection from source; reconcile totals against registrations.
7. Simulate a lagging read replica and verify "My Registrations" still reads fresh state.

### Self-Assessment Questions

1. Is stating "data must be consistent" enough to design an architecture? What specifics must be added?
2. Why does a correct transaction on the primary DB not guarantee immediate reads on a read replica see the update?
3. Why must a lag-tolerant search index never decide whether to accept a registration?
4. When a connection drops right at `commit`, what causes retries to create duplicates?
5. Which failure in two-step DB-write + message-publish does an outbox solve? What does it not solve?
6. If a consumer deduplicates event IDs yet receives events out of order, is the projection guaranteed to be right?
7. When is read-your-writes required, and when is displaying delayed updates acceptable?
8. Why can authorization data require a fresher read path than statistics?
9. Why separate projection lag SLOs, RPO, and RTO?
10. What tests prove capacity limits still hold under concurrent registrations?

Reliable persistence design does not require every copy to update simultaneously. It requires **business decisions to rely on data and mechanisms strong enough to protect invariants**, while explicitly bounding acceptable lag for derived data. Only once write, read, retry, monitoring, and recovery contracts are defined can DB, transaction, cache, replica, event, and Java persistence boundary choices be soundly evaluated.
