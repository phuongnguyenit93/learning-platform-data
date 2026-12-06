# Expand-and-Contract Data Migrations

## 1. Context and Objectives

In the **INTEGRATION_API_REST** module, a REST API must maintain the correctness of resources, URIs, methods, HTTP statuses, data contracts, caching, idempotency, and authorization **even while a new version is rolling out**. A DB schema migration completing cleanly does not automatically mean older apps, workers, and clients continue working.

Consider an Order API built with **Java 17+, Spring Boot 3, and PostgreSQL**, exposing **POST /api/v1/orders**, **GET /api/v1/orders/{id}**, **PATCH /api/v1/orders/{id}**, along with jobs/exports and event consumers. The `orders` table currently has **total_vnd INTEGER NOT NULL** representing amounts in VND. The new design wants **amount_minor BIGINT** and **currency VARCHAR(3)** to standardize the money model.

For existing VND orders, data maps cleanly as **amount_minor = total_vnd, currency = 'VND'** because VND has zero decimal places per ISO 4217. Yet while older code still exists, **do not enable writing currencies other than VND**: old code does not understand the new money representation and a rollback could corrupt business state.

Renaming the column immediately is unsafe in a rolling deployment:

~~~sql
-- UNSAFE while old instances remain.
ALTER TABLE orders RENAME COLUMN total_vnd TO amount_minor;
~~~

Older A0 instances querying **total_vnd** fail immediately; rolling back only the Docker image cannot restore the lost schema.

**After this lesson, you will be able to:**

1. Explain **Expand → Migrate → Contract** and the progression of code/schema versions.
2. Design DB and REST API changes compatible with **old/new readers, writers, and consumers**.
3. Write dual-writes, batched backfills, reconciliation, and read cutovers without losing data.
4. Use Spring/Java, PostgreSQL, migration tools, and deployment flags within their proper responsibilities.
5. Verify money invariants, tenant/ACL rules, optimistic locking, ETags, idempotency, and HTTP contracts during migrations.
6. Establish rollback windows, go/no-go gates, test matrices, observability, and operational runbooks.

**Principle:** drop legacy structures only when zero actors depend on them and data evidence proves full synchronization; never confuse **schema compatibility** with **public API compatibility**.

## 2. The Three Phases: Expand, Migrate, Contract

~~~mermaid
flowchart LR
 A[S0: total_vnd] --> B[EXPAND: add amount_minor and currency]
 B --> C[Code A1: read old, dual-write]
 C --> D[MIGRATE: backfill and reconcile]
 D --> E[Code A2: switch read source via flag]
 E --> F[Retire old apps, workers, clients]
 F --> G[CONTRACT: enforce constraints and drop total_vnd]
~~~

| Phase | Permitted actions | Deferred actions |
| --- | --- | --- |
| **Expand** | Add nullable columns, needed indexes, compatible code | Do not drop/rename old columns; do not add constraints breaking old writers |
| **Migrate** | Dual-write, backfill historical rows, verify parity, switch readers | Do not let readers rely on new fields before completeness/sync |
| **Contract** | Remove legacy code, tighten constraints, drop old column after grace window | Do not contract while old workers, rollback images, or event consumers remain |

**Expand is not automatically zero-lock.** PostgreSQL can acquire table/metadata locks during DDL. Impact depends on DB version, defaults, table size, active locks, and workload. Test on production-like staging, set appropriate lock timeouts, and monitor replication lag before rollout.

**Contract carries the greatest rollback risk.** Once the old column is dropped, rolling back to binary A0 is usually impossible. Favor forward-fixes or restores under an approved runbook; **restoring a backup is not an instant zero-data-loss rollback**.

### 2.1. Binary × Schema Compatibility Matrix

| Binary | S0: old column only | S1: both old+new | S2: new columns only |
| --- | --- | --- | --- |
| **A0**: uses total_vnd only | Works | Works if new columns nullable | Breaks |
| **A1**: reads old, writes old+new | Breaks when SQL references new columns | Works | Breaks because it reads/writes old |
| **A2**: reads new, still dual-writes for rollback | Breaks | Works once new data is complete | Can break if still writing old |
| **A3**: uses new structure only | Breaks | Writes on S1 only after dropping NOT NULL on total_vnd; zero old readers left | Works |

Therefore, **expand to S1 before deploying A1**. Never let A2 read new fields before retiring all old writers. During rolling deployments, databases, pods, queue workers, cron jobs, Kafka consumers, and rollback images may all touch the schema simultaneously.

### 2.2. DB, REST API, and Event Schemas Are Three Distinct Contracts

- The DB can add new columns while **GET /orders/{id}** continues returning **totalVnd** to old clients.
- The REST response may add an **amount: {minor, currency}** object while **keeping totalVnd** until client support is verified.
- Events/outboxes may add **amount**; old consumers still expect **totalVnd** or a legacy event version.
- Search indexes, CSV exports, BI reports, caches, and webhooks are also consumers that must be inventoried.

A client with a strict JSON schema can break on a new field **even though it is an additive change**. Run consumer contract tests and OpenAPI compatibility checks rather than assuming every client ignores unknown fields.

## 3. Lock Money and Authorization Invariants Before Moving Data

Invariants for the VND-only phase:

- **total_vnd >= 0** and within legacy INTEGER bounds; **amount_minor** must equal total_vnd and **currency='VND'**.
- Prices/amounts come from the trusted pricing domain; clients cannot supply arbitrary amounts to create orders.
- **tenant_id, owner_id, and resource ACLs** never change; migrations must never read/write another tenant's orders.
- **An Idempotency-Key** scoped to tenant + actor + operation + fingerprint never creates two orders or double-charges on retries.
- **Version/ETag** reflects business resource state; backfilling internal columns must not invalidate all client If-Match tokens when the public representation has not changed.
- While old code runs, never write multi-currency rows or values exceeding INTEGER bounds; that is a **separate feature rollout** after contract.
- Null/negative/outlier legacy data must be investigated; never silently turn nulls into 0 or guess currencies.

Initial schema example:

~~~sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    owner_id UUID NOT NULL,
    total_vnd INTEGER NOT NULL,
    status VARCHAR(24) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL
);
~~~

Legacy response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-v7"
Cache-Control: private, no-store

{"id":"11111111-1111-4111-8111-111111111111",
 "totalVnd":2590000,"status":"CREATED"}
~~~

A sound migration protects **both DB values and the REST representation clients rely on**.

## 4. Expand Schema: Add Without Premature Constraints

~~~sql
-- Flyway V100__expand_order_money.sql
ALTER TABLE orders
    ADD COLUMN amount_minor BIGINT,
    ADD COLUMN currency VARCHAR(3);
~~~

**Do not add NOT NULL yet** because A0 still INSERTs only the old column. Do not drop/rename total_vnd. Avoid fake 0 defaults; even if setting a default `currency='VND'`, still validate all business data rather than treating defaults as migration logic.

Operational preconditions:

1. Run schema/data profiling, row counts, and anomaly checks before touching production.
2. Dry-run on staging matching production data volume, indexes, and write rates; measure DDL locks.
3. Configure lock timeouts and **monitored** retries so deploy processes never wait indefinitely on locks.
4. Apply the migration **before** binary A1 and confirm all DB read replicas/CDC handle it cleanly.
5. Never edit an already-applied versioned Flyway file (causes checksum mismatch); add a new migration version for fixes.
6. Create indexes only if real queries use them; PostgreSQL `CREATE INDEX CONCURRENTLY` **cannot run inside a transaction block**.

~~~sql
-- Only when queries by currency/tenant genuinely benefit from an index.
-- In Flyway, set executeInTransaction=false for this migration.
CREATE INDEX CONCURRENTLY idx_orders_tenant_currency
    ON orders (tenant_id, currency);
~~~

A failed concurrent index build can leave an invalid index; keep a runbook to inspect index catalogs and clean up/retry. Do not use this statement blindly across other DB vendors.

## 5. Deploy A1: Read Old, Atomic Dual-Write

After expand, **A1** still reads total_vnd like A0 while writing all three columns atomically. This allows old and new pods to coexist during rollout.

~~~sql
INSERT INTO orders (
    id, tenant_id, owner_id,
    total_vnd, amount_minor, currency,
    status, version, created_at
) VALUES (
    :id, :trustedTenant, :trustedOwner,
    :amountVnd, CAST(:amountVnd AS BIGINT), 'VND',
    'CREATED', 0, now()
);
~~~

When updating a valid amount, use a transactional UPDATE with optimistic locking:

~~~sql
UPDATE orders
   SET total_vnd = :amountVnd,
       amount_minor = CAST(:amountVnd AS BIGINT),
       currency = 'VND',
       version = version + 1
 WHERE id = :id
   AND tenant_id = :trustedTenant
   AND version = :expectedVersion
   -- Add owner/ACL/action/state checks from real policy.
RETURNING id, version;
~~~

**A tenant predicate does not replace object ACLs.** The service must enforce per-order authorization and policy, while the conditional UPDATE prevents race/version conflicts. If row count = 0, return 404/403/412 within the caller's authorized scope without querying globally to leak cross-tenant orders.

### 5.1. Spring Transaction Example for Dual-Write

~~~java
public record MoneyVnd(long amountMinor) {
    public MoneyVnd {
        if (amountMinor < 0 || amountMinor > Integer.MAX_VALUE) {
            throw new IllegalArgumentException(
                "Outside legacy VND range");
        }
    }
}

@Service
public class OrderWriteService {
    private final NamedParameterJdbcTemplate jdbc;
    private final OrderPolicy policy;

    public OrderWriteService(
            NamedParameterJdbcTemplate jdbc, OrderPolicy policy) {
        this.jdbc = jdbc;
        this.policy = policy;
    }

    @Transactional
    public UUID create(Caller caller, CreateOrder command) {
        policy.requireCreate(caller, command);
        MoneyVnd price = policy.requireCurrentPrice(command);
        UUID id = UUID.randomUUID();
        var params = new MapSqlParameterSource()
            .addValue("id", id)
            .addValue("tenant", caller.tenantId())
            .addValue("owner", caller.userId())
            .addValue("legacy", Math.toIntExact(price.amountMinor()))
            .addValue("minor", price.amountMinor());
        jdbc.update("""
            INSERT INTO orders
              (id, tenant_id, owner_id, total_vnd,
               amount_minor, currency, status, version, created_at)
            VALUES
              (:id, :tenant, :owner, :legacy,
               :minor, 'VND', 'CREATED', 0, now())
            """, params);
        return id;
    }
}
~~~

**Caller/CreateOrder/OrderPolicy are domain abstractions to implement.** This transaction synchronizes only **columns within one DB**, not a distributed transaction across Inventory/Payment/DB. POST retries still need an idempotency store, a business operation ID, and downstream deduplication.

### 5.2. What Happens If A0 Still Writes?

A0 inserts/updates rows setting only **total_vnd**; new fields remain null or drift stale. **Never switch new readers to `amount_minor` while A0 still writes unless a guaranteed synchronization mechanism exists.**

Options:

| Strategy | Benefit | Risk |
| --- | --- | --- |
| Wait for A0 and all old workers to drain, then backfill/reconcile | Simple, easy to verify | Must audit deployments, queues, crons, retries |
| DB trigger syncing old writes | Covers A0 during transition | Hidden logic, locking, overhead, recursion |
| CDC/outbox dual pipeline | Fits table splits or cross-service moves | Lag, ordering, duplicate events |
| Temporary dual-read fallback | Reduces errors while new fields lag | Can mask data drift and prolong migration |

For a single-table change, **waiting for A0 drain + A1 dual-write + reconciliation** is easiest to control. If A0 must stay live longer, invest in well-tested triggers/CDC for consistency instead of expecting one backfill pass to catch every write.

## 6. Backfill: Batched, Idempotent, Without Long Locks

A single UPDATE over millions of rows spikes WAL, row locks, replication lag, bloat, vacuum pressure, and recovery time. Backfills need bounded batch sizes, rate caps, short transactions, checkpoints, pause/resume, retries, and migration-ID audits.

~~~sql
-- PostgreSQL: each batch runs in its own transaction.
WITH target AS (
    SELECT id
      FROM orders
     WHERE amount_minor IS NULL OR currency IS NULL
     ORDER BY id
     LIMIT :batchSize
     FOR UPDATE SKIP LOCKED
)
UPDATE orders AS o
   SET amount_minor = CAST(o.total_vnd AS BIGINT),
       currency = 'VND'
  FROM target t
 WHERE o.id = t.id
RETURNING o.id;
~~~

**FOR UPDATE SKIP LOCKED** avoids blocking on currently locked rows; one batch does not guarantee seeing every row. Workers loop until rows needing backfill hit 0, scaling workers cautiously per policy. Commit each batch; never hold transactions open across network calls.

Never use **increasing OFFSET** on a shrinking set of unmigrated rows: it skips rows as earlier rows drop out of the WHERE clause. Use a **needs_backfill** predicate + batch locking or keyset checkpoints plus follow-up reconciliation.

The SQL above fixes only nulls; it **does not fix non-null `amount_minor` values left stale** when A0 updated `total_vnd` after an earlier batch. Therefore, **NULL count = 0 is not enough to switch readers**. Once old writers genuinely stop, run reconciliation comparing values, repair under controlled transactions, and confirm zero divergence.

### 6.1. Backfills Must Not Arbitrarily Bump Business Versions

If backfilling only populates technical columns without changing the REST representation, incrementing `version` across millions of rows can cause all clients sending **If-Match** with older ETags to receive 412. Separate business versions from migration metadata; if triggers/`@Version` bump versions anyway, design and test the impact on optimistic locking and caches beforehand.

### 6.2. Retries, Audits, and Mapping Errors

If a worker crashes post-commit before saving its checkpoint, re-running **new=old** assignment must be safe—never double amounts or create new orders. Flag anomalous data for review rather than silently skipping it. Emit metrics for rows/sec, lag, mismatches, retries, lock waits, WAL/replication pressure, and elapsed time; keep PII/card numbers/tokens out of logs. Attribute schema/internal updates to **system migration**, never impersonating end users.

## 7. Reconciliation: Prove Parity Before Switching Reads

Zero NULL rows does not prove parity if an old writer updated **total_vnd** after a row was backfilled. Before read cutover, verify every old-only writer has drained—including **web pods, scheduled workers, delayed jobs, and CDC consumers**.

Illustrative PostgreSQL queries:

~~~sql
-- Rows still missing new fields.
SELECT count(*) AS incomplete_count
FROM orders
WHERE amount_minor IS NULL OR currency IS NULL;

-- Rows differing from authoritative legacy VND value.
SELECT count(*) AS mismatch_count
FROM orders
WHERE amount_minor IS DISTINCT FROM CAST(total_vnd AS BIGINT)
   OR currency IS DISTINCT FROM 'VND';

SELECT count(*) AS invalid_amount_count
FROM orders
WHERE total_vnd < 0 OR amount_minor < 0;
~~~

**IS DISTINCT FROM** differs from standard `<>` by handling NULLs properly. On large tables, full scans are I/O-heavy: run keyset-based incremental reconciliation, canary sampling for early detection, and full verification within a controlled window. **Never claim 100% parity from sampling alone.**

When mismatches occur and **total_vnd remains the source of truth**, repair in batches with short row locks:

~~~sql
WITH target AS (
    SELECT id
    FROM orders
    WHERE amount_minor IS DISTINCT FROM CAST(total_vnd AS BIGINT)
       OR currency IS DISTINCT FROM 'VND'
    ORDER BY id
    LIMIT :batchSize
    FOR UPDATE SKIP LOCKED
)
UPDATE orders AS o
SET amount_minor = CAST(o.total_vnd AS BIGINT),
    currency = 'VND'
FROM target t
WHERE o.id = t.id
RETURNING o.id;
~~~

**Never run this old → new overwrite once `amount_minor` has become authoritative**, or you risk overwriting new amounts with stale legacy values. Define the authoritative source of truth **per phase** and confirm zero rogue writers outside the model.

Gates to switch read source: zero active old-only writers/consumers; zero backfill NULLs; zero mismatches across the required population; new writes in sync; replication lag/locks/errors/latencies within bounds; working rollback path.

### 7.1. Shadow Reads Before Switching Reads

In A2, read both formats in the background and compare, while **returning the authoritative old value** to clients until the gate PASSes. Record mismatch metrics by route/tenant cohort without logging customer names, prices, or PII. On any mismatch, keep `readNew` OFF, debug race conditions, and reconcile; never flip sources per request to hide bugs.

Never perform lazy backfills inside GET handlers: GETs are meant to be safe, and a read storm must not unleash thousands of uncontrolled UPDATEs. Data migration belongs in a **rate-limited, checkpointed, auditable job**.

## 8. Switching Reads Behind a Feature Flag

~~~mermaid
sequenceDiagram
  participant C as REST client
  participant A as Service A2
  participant D as Database
  participant M as Migration metrics
  C->>A: GET /orders/{id}
  A->>D: Read authorized row, old + new fields
  D-->>A: Data
  A->>M: Compare total_vnd and amount_minor
  A-->>C: Compatible response from old source
  Note over A: After reconciliation and rollout gates
  C->>A: GET /orders/{id}
  A->>D: Read authorized new money fields
  D-->>A: amount_minor + currency
  A-->>C: Contract-preserving response
~~~

Proposed rollout:

1. Deploy A2 with **readNew flag OFF**; dual-writes remain active.
2. Run **shadow comparisons** on canary traffic and track mismatches/latency.
3. With sign-off, enable `readNew` progressively per tenant/canary.
4. Verify HTTP statuses, money/currency accuracy, authorization, caches, p95, ETags, and Idempotency-Keys.
5. Expand from canary to 100% once data and SLOs hold steady.
6. Maintain dual-writes throughout the **rollback window** before retiring legacy readers/writers.

Feature flags cannot restore dropped schemas, sync stale data automatically, or turn old clients into new ones. Record owner, activation time, scope, kill switch, and rollback criteria.

## 9. REST Contract: Switching DB Does Not Mean Changing JSON Immediately

During transition, API v1 can keep returning **totalVnd** while reading the new DB fields. Add **amount** only when contract/consumer tests allow it:

~~~http
GET /api/v1/orders/11111111-1111-4111-8111-111111111111 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-repr-v8"
Cache-Control: private, no-store

{
  "id":"11111111-1111-4111-8111-111111111111",
  "totalVnd":2590000,
  "amount":{"minor":2590000,"currency":"VND"},
  "status":"CREATED"
}
~~~

**Additive responses are not guaranteed backward-compatible** if old SDKs/schema validators reject unknown properties. If client tolerance is unproven, leave v1 JSON untouched and release **/api/v2/orders/{id}** or an explicit media-type version. V1 can derive `totalVnd` from `amount_minor` **only when currency is VND and the value fits legacy range**.

| HTTP operation | Migration invariant |
| --- | --- |
| **POST /orders** | 201 + Location on commit; retries with same key create zero duplicates |
| **GET /orders/{id}** | 200 with accurate selected representation; no cross-tenant leak |
| **PATCH /orders/{id}** | If-Match/CAS and 412 when stale; validate money/currency |
| **GET collection** | limit/cursor/filter/sort remain tenant/ACL scoped |
| **AuthN/AuthZ** | 401/403/404 follow policy; never fall back to unauthorized data |
| **ETag / If-None-Match** | 304 only after authorization and matching representation validator |
| **Errors** | RFC 9457 Problem Details, leaking no DB schema/host/stack |
| **Caching** | Never serve v1/v2 or one tenant's cached JSON to another tenant |

**ETag** validates the selected representation: adding an `amount` field changes response bytes and strong ETags. Conversely, backfilling two internal columns without changing JSON need not bump business versions or invalidate all `If-Match` tokens. Distinguish **migration metadata, business versions, and representation validators**.

**Idempotency:** if old clients send `totalVnd` and new clients send `amount`, define a clear fingerprint policy: same key + same business intent replays the same outcome; same key + different business meaning triggers conflict. Scope fingerprints by tenant, actor, method/resource, and TTL; never create a second order solely due to field renaming. Never let clients submit unverified amounts bypassing pricing authorization.

### 9.1. Event Contracts and Old Workers

An outbox event may reach an old consumer after the DB migrated. During that window, events can carry both **totalVnd** and `amount`, or emit explicitly versioned events backed by consumer compatibility tests. Never remove old topics/fields while DLQs/retries/in-flight messages depend on them. Under at-least-once delivery, consumers must deduplicate and preserve ordering per aggregate/business key.

## 10. Contract: Enforcing Constraints and Dropping Only After Gates Pass

Once **backfill is 100%, old writers are gone, and zero invalid rows exist**, tighten constraints. In PostgreSQL:

~~~sql
-- From here on, all new inserts/updates must supply valid fields.
ALTER TABLE orders
ADD CONSTRAINT orders_new_money_valid
CHECK (
    amount_minor IS NOT NULL
    AND currency IS NOT NULL
    AND amount_minor >= 0
) NOT VALID;
~~~

**NOT VALID** skips scanning historical rows when adding the constraint, **yet enforces it on subsequent INSERTs/UPDATEs**. If any old writer remains or an UPDATE touches an unmigrated historical row, operations fail. Never add this constraint prematurely.

~~~sql
ALTER TABLE orders
    VALIDATE CONSTRAINT orders_new_money_valid;
~~~

Afterward, if needed, apply **ALTER COLUMN SET NOT NULL** to `amount_minor` and `currency`, accounting for PostgreSQL version, table locks, duration, and replication. Test on staging; never assume it is metadata-only.

**Before deploying A3 writing only new columns on schema S1**, address the legacy constraint: the original **total_vnd INTEGER NOT NULL** column rejects A3 INSERTs that omit the old value. Once **the rollback window needing A0/A1/A2 closes**, zero old readers exist, and all new writers are verified, apply an intermediate migration:

~~~sql
-- Only after zero old readers remain and dropping legacy rollback is approved.
ALTER TABLE orders ALTER COLUMN total_vnd DROP NOT NULL;
~~~

From the moment A3 writes rows with **total_vnd = NULL**, rolling back to A2 reading the old column via an image swap is no longer safe, even before DROP COLUMN. Returning requires a forward-fix or a verified reverse-backfill/compatibility plan. Alternatively, keep A3 dual-writing right up until DROP, then release a new-only binary; never bypass `NOT NULL` constraints casually.

Only when **A3 code, workers, consumers, and rollback plans** stop referencing `total_vnd`, contract:

~~~sql
ALTER TABLE orders DROP COLUMN total_vnd;
~~~

Check **views, materialized views, triggers, stored procedures, BI exports, CDC connectors, cached DTOs, and jobs**. From this point forward, A0 can no longer run. Multi-currency activation belongs in a separate release after legacy code is gone; never bundle new business behavior into the schema cutover.

## 11. Flyway and Spring Boot: Who Runs Migrations?

| Stage | Purpose |
| --- | --- |
| **V100 expand** | Add two nullable columns, preserve legacy schema |
| **Deploy A1** | Read-old/dual-write |
| **Backfill job** | Batched+checkpointed+reconciled, old writers drained |
| **Deploy A2** | Shadow compare/readNew flag |
| **V101 validate constraints** | After data is clean and writers populate new fields |
| **V101b legacy compatibility boundary** | Rollback window/old readers gone; drop NOT NULL on total_vnd before new-only writes |
| **Deploy A3** | New-only readers/writers, v1 adapter if needed; A2 rollback no longer trivial |
| **V102 contract** | Drop old column after sign-off |

**Flyway versioned migrations** fit commit/version-controlled DDL. Never edit an applied migration; create a new version to fix issues. Large backfills belong in a **dedicated rate-limited/pausable/resumable job**, avoiding blocking pod startup for hours in a migration transaction.

If Flyway runs at app startup, ensure DB migrations have **proper single ownership/locking** and expand runs before A1 pods go ready. Never let every starting pod run massive backfills. PostgreSQL **CREATE INDEX CONCURRENTLY** must run outside transaction blocks with migration tools configured appropriately.

**Readiness:** A1 can go ready with nullable new columns; A2 routes `readNew` only after data gates pass; A3 must fail startup if the schema is missing. Workers/crons require the same compatibility governance, not just web pods.

## 12. Phased Rollbacks and Points of No Code-Only Return

| Failure point | Possible recovery | Limitation |
| --- | --- | --- |
| Expand DDL fails | Keep A0, fix DDL/retry safely | Never drop tables/columns holding live writes |
| A1 dual-write fails | Roll back to A0 while S1 stays intact | Do not enable new currencies |
| Backfill overloads/corrupts | Pause, confirm authoritative old source, reconcile | Never transform amounts arbitrarily |
| A2 read-new mismatches | Flip readNew OFF, return to read-old | Fix drift source before retrying switch |
| Post-NOT NULL constraint | Roll back only to binaries writing all new fields | A0 is usually incompatible |
| Post-dropping legacy NOT NULL with A3 new-only writes | Forward-fix or verified reverse-backfill | New rows have total_vnd=NULL; cannot simply swap image back to A2 |
| Post-DROP total_vnd | Forward-fix or runbook restore | Swapping Docker image is insufficient |

**Rollback window** means preserving **legacy schema, VND-only semantics, event/consumer compatibility, idempotency, and legacy data** for the approved duration. An old Docker image cannot roll back once the column is gone.

**Backup/PITR** is not an instant undo button: restoring to pre-migration loses orders committed afterward. Define RPO/RTO, CDC/outbox replay plans, and payment/charge reconciliation. After contraction, a **roll-forward fix** is often safer than recreating old columns.

## 13. Deployment Runbook: Explicit Owners, Gates, and Stop Signals

Schema changes with hard rollbacks need **checkpointed runbooks**, never operator memory. Example sequence for Order API:

| Milestone | Action | Gate to proceed |
| --- | --- | --- |
| **T0 – Baseline** | Snapshot schema/metrics/backup readiness, audit money and row counts | Zero policy-violating source data, operational permissions verified |
| **T1 – Expand** | Apply V100 nullable columns; A0 keeps running | DDL finishes, zero old-app 5xx, normal DB locks/replication |
| **T2 – Compatible writers** | Deploy A1 canary then full traffic | All new writes synced, no conflict/latency spikes |
| **T3 – Drain A0** | Retire old pods, crons, workers, in-flight jobs | Zero live old-only writers remaining |
| **T4 – Backfill** | Batched copy, pause if lag/locks exceed caps | Backlog hits 0, reconciliation mismatch = 0 |
| **T5 – Read switch** | A2 shadow compare, canary readNew then 100% | Accurate money, REST responses/ETags/ACLs and SLOs healthy |
| **T6 – Compatibility window** | Keep dual-writing, monitor rollback readiness | Zero downstream legacy consumers; rollback window elapsed |
| **T7 – Contract** | Constraints/validate; A3 new-only; drop old column after sign-off | A3 and all downstreams tested; forward-fix rollback ready |

Milestones describe **logical order**, not guaranteed durations. Many systems keep dual-writes for days before T7; under high DB traffic, throttle backfills. **Never drop old schemas simply because dashboards looked clean for one minute.**

### 13.1. Abort Conditions and Canaries

An operational policy can set **illustrative** thresholds:

- Any real monetary discrepancy or cross-tenant exposure → **halt rollout immediately**, preserve data, investigate.
- Mismatch > 0 across full legacy VND population reconciliation → do not enable `readNew`.
- Replication lag, DB lock waits, p95/p99, or 5xx breaching error budget → pause backfill/canary.
- Any lingering old-only writer/consumer or incompatible DLQ items → block contract.
- Missing or inconsistent Flyway schema versions across target DBs → block A2/A3 push.
- No viable rollback/forward-fix plan → deny sign-off for column drop.

Canaries must exercise multiple tenants/roles plus both legacy and new orders. Verify **not only 200 GETs**, but also 201 POSTs, 412 PATCHes, idempotency, caches, metrics, and downstream consumers.

## 14. Migration Observability and Auditing

| Area | Required metrics / logs | Purpose |
| --- | --- | --- |
| **Schema state** | Flyway version, column/constraint/index readiness | Knows which binaries can safely run |
| **Writers** | A0/A1/A2/A3 pod/worker versions, old-write counts | Proves old-only writers drained |
| **Backfill** | Remaining rows, rows/sec, batch duration, errors/retries | Estimates progress, pauses on overload |
| **Consistency** | Missing/mismatch counts, sampled shadow diffs | Gates read switch |
| **Database** | Lock waits, deadlocks, WAL/replication lag, active pools | Prevents migration from taking down DB |
| **HTTP API** | RPS, p95/p99, 4xx/5xx, ETag/412/429 | Ensures REST contract stays intact |
| **Domain money** | Invalid currency, negative/overflow, per-segment mismatch | Protects financial integrity |
| **Idempotency** | Duplicates prevented, key conflicts, pending ops | Prevents duplicate orders |
| **Security** | Auth denials, tenant mismatches, field exposure incidents | Ensures migration opens no access gaps |
| **Downstream** | Event schema errors, DLQ, worker backlogs, export mismatches | Ensures no consumer is forgotten |

Keep labels low-cardinality—**release, route template, phase, job ID, tenant cohort**—never raw orderIds or unbounded tenant/user IDs. Audit logs capture operation ID, migration version, actor service, outcome, and correlation ID without dumping names, addresses, card numbers, or secrets.

**Observe and decide rollbacks based on data**, not solely CPU usage or containers reporting READY. A DB migration might emit zero 500s while corrupting amounts in exports or events; reconcile those outputs too.

## 15. Compatibility and Integrity Testing Before Contracting

Use **PostgreSQL Testcontainers** with representative datasets, real Spring Security filters, multi-version test jobs/binaries, and API contract tests. Test environments must simulate **mixed-version deployments**, not merely booting new code against an empty DB.

### 15.1. Test Matrix

| ID | Scenario | Expectation |
| --- | --- | --- |
| M01 | A0 runs on S1 right after expand | Reads/writes `total_vnd` normally |
| M02 | A1 on S0 | Blocked by deployment gate; prevented from unhealthy production startup |
| M03 | Concurrent A0/A1 creating VND orders | Zero 5xx, new fields nullable during transition |
| M04 | A1 creates order | All three columns match in one DB commit |
| M05 | A1 updates amount with If-Match | Proper CAS, 412 when stale |
| M06 | Old writer updates order post-backfill | Reconciliation detects divergence |
| M07 | Backfill reruns same batch | Never doubles money or creates new orders |
| M08 | Worker crashes post-commit pre-checkpoint | Idempotent rerun |
| M09 | Multi-worker SKIP LOCKED | Zero deadlocks/lost rows; backlog hits 0 |
| M10 | Legacy negative/null/overflow data | Quarantined/reported, never coerced to 0 |
| M11 | Concurrent backfill and read traffic | p95/locks/replica lag within budget |
| M12 | A2 shadow compare | Detects every seeded mismatch |
| M13 | Toggle readNew on then roll back flag | REST outputs match true business values |
| M14 | POST retry with Idempotency-Key | Exactly one order/charge per operation |
| M15 | Tenant A reads Tenant B's order | 403/404, zero leak |
| M16 | GET v1 with strict client schema | Legacy JSON valid or cleanly versioned |
| M17 | GET v2 money object | Accurate currency/range/shape/ETag |
| M18 | List/filter/sort and CSV export | No missing data, no tenant leaks |
| M19 | Legacy job/event post-deploy | Consumer still processes or drains/translates cleanly |
| M20 | CHECK NOT VALID while old writer active | Test demonstrates failure; gate blocks early enforcement |
| M21 | Constraint validation on historical data | Passes only when entire population is clean |
| M22 | Rollback A2 to A1 while S1 intact | Runs safely with zero monetary loss |
| M23 | Rollback A0 after DROP | Test proves incompatibility, requiring forward-fix |
| M24 | Enable multi-currency inside rollback window | Blocked by feature gate |
| M25 | CDC/index/cache lag | Never serves inconsistent money representations |

**Test both existing and newly created data.** Never seed a clean S2 schema and declare backward compatibility PASSED. Tests must insert **A0-generated rows with NULL new fields**, run the backfill job, then verify A1/A2 and REST clients.

### 15.2. JUnit with JDBC for Dual-Write and Reconciliation

~~~java
@Test
void compatibleWriteStoresSameVndInOldAndNewColumns() {
    UUID id = orderWriteService.create(
        tenantAReaderWithCreateScope, validOrderCommand());

    Map<String, Object> values = jdbc.queryForMap("""
        SELECT total_vnd, amount_minor, currency
          FROM orders
         WHERE id = ?
           AND tenant_id = ?
        """, id, tenantA);

    long legacy = ((Number) values.get("total_vnd")).longValue();
    long modern = ((Number) values.get("amount_minor")).longValue();
    assertEquals(legacy, modern);
    assertEquals("VND", values.get("currency"));
}
~~~

This is a test skeleton: **Caller, validOrderCommand, fixtures, JDBC, and token/tenant** must be supplied by the test project. Test HTTP auth/ACLs via **REST Assured or MockMvc** through the `SecurityFilterChain`, not only direct service calls like the JDBC test above.

~~~java
@Test
void migrationDoesNotExposeOtherTenantOrder() {
    given()
        .spec(api())
        .auth().oauth2(tokenTenantA)
    .when()
        .get("/orders/{id}", orderTenantB)
    .then()
        .statusCode(404); // Existence-hiding privacy policy.
}
~~~

**404** illustrates a privacy policy, not a universal rule; some systems return 403 when callers may know the resource exists. What matters is leaking zero order/money data or side effects. During rolling deployments, run smoke tests **through the gateway**, as old and new binaries may not balance evenly.

### 15.3. Testing Races and Real Rollbacks

- Have A0 update `total_vnd` while backfill runs: prove reconciliation catches and repairs the drift after A0 drains.
- Two PATCHes with the same ETag: only one mutation commits under optimistic locking.
- POST timeout after DB commit: replaying the same Idempotency-Key creates no duplicate order; never infer outcomes from HTTP exceptions.
- Flip `readNew` OFF/ON while A2 runs: never route tenants/rows back to an unsynced old source.
- Enforce constraints with remaining nulls on staging: gate must reject, preventing the failure from reaching production.
- Rehearse restore/rollback drills on datasets modified after the snapshot to measure real RPO/RTO rather than assuming zero data loss without reconciliation.

## 16. OpenAPI and Security When Removing Legacy Fields

**Never remove `totalVnd` from the v1 schema or delete old routes merely because the DB dropped the column.** Those are two separate decisions:

1. **DB contract:** storage uses `amount_minor`/`currency`.
2. **Public API contract:** do clients still rely on `totalVnd`? If so, the v1 adapter must continue returning accurate values when `currency='VND'`. When multi-currency makes reverse mapping impossible, require client versioning/cutover first.

OpenAPI 3.1 example for API v2:

~~~yaml
openapi: 3.1.0
info:
  title: Order API v2
  version: 2.0.0
paths:
  /api/v2/orders/{id}:
    get:
      operationId: getOrderV2
      security: [{ bearerAuth: [] }]
      parameters:
        - name: id
          in: path
          required: true
          schema: { type: string, format: uuid }
      responses:
        '200':
          description: Order with new money representation
          content:
            application/json:
              schema: { $ref: '#/components/schemas/OrderV2' }
        '401': { description: Unauthenticated }
        '403': { description: Forbidden }
        '404': { description: Order not disclosed }
components:
  securitySchemes:
    bearerAuth: { type: http, scheme: bearer }
  schemas:
    Money:
      type: object
      required: [minor, currency]
      properties:
        minor: { type: integer, format: int64, minimum: 0 }
        currency: { type: string, minLength: 3, maxLength: 3 }
    OrderV2:
      type: object
      required: [id, amount, status]
      properties:
        id: { type: string, format: uuid }
        amount: { $ref: '#/components/schemas/Money' }
        status: { type: string }
~~~

OpenAPI describes only the HTTP contract; it does not prove DB copies are right, resource ACLs hold, or old consumers retired. Pair with real-client compatibility tests and formal deprecation/sunset policies if retiring API v1. **Never abruptly return 410/404 for v1 before committed client migration windows close.**

## 17. Schema Migration Anti-Patterns

| Mistake | Risk | Remediation |
| --- | --- | --- |
| Rename/drop before rolling deploy | A0 SQL breaks | Expand by adding columns first |
| Add NOT NULL before all writers dual-write | Legacy INSERT/UPDATE fails | Nullable → backfill → validate → tighten |
| Backfill millions of rows in 1 transaction | Locks/WAL/replication lag | Rate-limited batches with pause |
| Use OFFSET on shrinking migration rows | Skips rows | Batch predicate/keyset + reconcile |
| Check only NULL count | Misses drifted values | Reconcile by equality/invariants |
| Switch readers before old writers drain | Missing/inconsistent data | Shadow reads, cutover gates |
| Keep read fallback forever without mismatch metrics | Masks data bugs | Track metrics and set removal deadlines |
| Bundle business-semantic changes with schema move | Rollbacks cannot express amounts | Separate multi-currency rollout |
| Skip authorization during backfill | Cross-tenant data exposure | Trusted tenant, ACLs, data ownership |
| Roll back Docker image alone after drop | Old binary incompatible | Compatibility windows, forward-fix |
| Run backfill on every pod startup | Lock contention, overload, duplicate work | Single owner/lease or idempotent workers |
| Assume clients ignore new fields | Strict SDKs can fail | Contract tests/versioning |
| Ignore non-HTTP jobs/events | Old consumers still break | Inventory dependencies, DLQ drain |
| Test fresh S2 DB instead of S0→S1→S2 | Misses broken transition paths | Test mixed versions and historical data |

## 18. Hands-On Exercise: Zero-Downtime Money Migration

**Scenario:** Order API holds 2 million VND orders; PostgreSQL, Spring Boot, payment workers, and exports run across rolling-updated A0 pods. REST v1 must remain supported through a transition period, followed by launching the v2 money object. Order-read SLOs must stay within budget.

**Tasks (100 points):**

1. **Analysis – 20 points:** build the A0/A1/A2/A3 × S0/S1/S2 compatibility matrix, defining authoritative sources and rollback windows.
2. **SQL – 25 points:** write V100 nullable expand, SKIP LOCKED batch backfill, `IS DISTINCT FROM` reconciliation, `NOT VALID`/`VALIDATE` constraints, and contract drop.
3. **Java/Spring – 25 points:** write `@Transactional` dual-write, caller/tenant ACLs, idempotent POST, and `If-Match`/CAS PATCH; switch read source via feature flag.
4. **HTTP/OpenAPI – 15 points:** provide examples of GET v1 `totalVnd`, GET v2 `amount` object, statuses/errors/ETags, and explain client backward compatibility.
5. **Operations/Testing – 15 points:** design cutover gates, metrics, old-writer race tests, DB failures, rollbacks, and cross-tenant tests.

**Guidance:** expand schema first; A1 reads old/dual-writes; drain A0; batch-backfill and reconcile to mismatch=0; A2 shadow compares/gates `readNew`; retain old column until rollbacks/consumers retire; only then tighten constraints and drop. API v1 can adapt from new storage while VND-only; never enable multi-currency while legacy rollback remains required.

## 19. Operations Checklist and References

- [ ] Inventoried all app binaries, jobs, crons, event consumers, exports, BI, and client contracts.
- [ ] Expand DDL adds nullable fields **before** deploying binaries needing new fields.
- [ ] Atomic dual-write within one DB transaction; authoritative source explicit per phase.
- [ ] Never enable new readers while old-only writers lack reliable synchronization.
- [ ] Small, idempotent, checkpointed, rate-limited, pausable/resumable backfill batches.
- [ ] Reconcile both NULLs and value mismatches rather than trusting percentage progress.
- [ ] Tighten constraints only after data is clean and old writers are gone.
- [ ] Protect tenant/ACL boundaries, price invariants, If-Match, idempotency, JSON/ETag/caching.
- [ ] Compatibility tests covering A0/A1/A2/A3 and old/new REST clients.
- [ ] Cutover sign-off, rollback windows, and backup/PITR/forward-fix plans ready.
- [ ] Contract drop executes only once zero old dependencies remain, without conflating DB drops with API field removal.
- [ ] Monitor DB locks, replication, mismatches, HTTP SLOs, event backlogs, and domain audits.

**Remember:** migration safety is not a single `ALTER TABLE` succeeding; it is a **verifiable sequence of intermediate states** enabling old/new code to coexist, historical data to migrate accurately, and contracts to narrow **only after** zero callers still depend on them.

### Learning Resources

- **PostgreSQL Documentation**: ALTER TABLE, locking, CHECK NOT VALID/VALIDATE CONSTRAINT, CREATE INDEX CONCURRENTLY, transactions, and FOR UPDATE SKIP LOCKED.
- **Flyway Documentation**: versioned migrations, checksums, transaction handling, and deployment ordering.
- **Spring Boot/Spring Data/Spring Transactions**: JDBC, `@Transactional`, optimistic locking, and application lifecycle.
- **RFC 9110 – HTTP Semantics**, **RFC 9457 – Problem Details**, **OpenAPI Specification 3.1**.
- **OWASP API Security Top 10**: BOLA/BOPLA, resource consumption, and authentication; operational practices for zero-downtime deploys, backfills, and data integrity.
