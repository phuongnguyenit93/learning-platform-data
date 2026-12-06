# Distinguishing Unavailability, Data Loss, Data Corruption, and Stale Data

In a data incident, the statement "the data is wrong" can describe **four very different situations**: the system cannot read existing data; the data has been lost; the data is present but its values are incorrect; or the data is historically accurate yet **arrives too late and is no longer fresh enough** for the current decision. If misclassified, the response team might attempt a restore when only access needs to be restored, overwrite intact data, declare recovery while reports are still wrong, or accept a stale cache in a transaction requiring real-time data.

This lesson belongs to the **Data Incidents** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. Its content supports capabilities in detection and impact assessment, severity classification, Incident Command organization, investigation and mitigation, recovery verification, emergency communication, blameless postmortems, runbook refinement, and drills. The focus is on **identifying the exact type of harm before choosing a remediation**, rather than merely finding which technical component fired an alert.

> **Principle:** "Unreadable" **does not prove** "lost"; "a record exists" **does not prove** "correct"; "a value was right at one point in time" **does not prove** "fresh enough"; and "the API is working" **does not prove** any of the other three. **Availability, completeness, correctness, and freshness** must be checked as distinct dimensions that can be violated simultaneously.

The severity levels and thresholds in this lesson are examples for practicing the methodology. Actual RPO/RTO targets, data SLOs, security procedures, production change permissions, and incident closure criteria must follow the approved policy for each system and user journey.

## 1. Four Incident Types: Definitions and Distinguishing Signs

### 1.1. Basic Diagnostic Matrix

| Type | Core Question | Typical Symptoms | What Is **Not Yet Proven** | Response Focus |
|---|---|---|---|---|
| **Unavailability** | Can the data be accessed and used within the required timeframe? | Query timeouts, database unreachable, API 5xx, valid access requests denied | Data on disk has been deleted | Restore the read/write path and verify the data remains intact |
| **Data loss** | Does data that should have been durably stored still exist or remain recoverable? | Committed/acknowledged records disappeared, objects deleted, source logs missing and cannot be replayed | Not finding it in a cache/index means the source original is lost | Stop further loss, locate the source of truth, test recovery and actual RPO |
| **Data corruption / incorrectness** | Does existing data satisfy business invariants and semantics? | Wrong monetary amounts, wrong tenant, inconsistent state, duplicates, invalid format/relationships | HTTP 200 and full row counts mean the data is correct | Isolate the source of bad writes, measure scope, reconcile, and repair in a controlled manner |
| **Stale or delayed data** | Is the data updated promptly enough for the task? | Dashboard delayed by 25 minutes, CDC lag, stalled watermark, cache not refreshing | Late data is necessarily permanently lost or has wrong values | Measure data age, locate the bottleneck, and catch up safely |

**The unit of classification should be a specific user journey or dataset**, not a single label for the entire system. For example, the primary database still has all orders, but the search index is missing some orders and the dashboard updates late. Users experience two consequences: **orders cannot be found in search** and **reports look stale**; there is not yet evidence that the source orders were lost.

### 1.2. The Types Are Not Mutually Exclusive

An incident can unfold as a chain:

1. The database stops responding → **unavailability**.
2. Failover to a lagging replica occurs, and some acknowledged writes are absent on the new primary → **potential data loss**.
3. A replay lacking idempotency creates duplicate orders → **data corruption**.
4. The analytics pipeline stops consuming events during failover → **stale data**.

Do not force a choice of **only one type**. Tag **the confirmed harm dimensions** and track unconfirmed risks separately under ongoing investigation. Even after fixing availability, an incident may still require investigating loss, corruption, or staleness.

### 1.3. "Missing" Does Not Equal "Lost"

Data that is "not on the screen" can be:

- **Inaccessible:** the request never reached the source due to network, permissions, or timeouts.
- **Never created:** the operation never committed or was legitimately rejected.
- **Created but not yet propagated to the view:** CDC, index, cache, or materialized view is lagging.
- **Filtered out incorrectly:** wrong query, tenant permission, timezone, or filter predicate.
- **Deleted from the source of truth:** genuine data loss if no recovery copy meets requirements.
- **Record present but value wrong:** corrupted/incorrect data, not a missing row.

Before claiming "data loss," verify the **obligation for the data to exist** (how far the write succeeded), the **location of the system of record**, the **identifier**, the **time window**, and **recoverability**.

## 2. Defining the Data Contract and the Path of a Record

### 2.1. A Record Passes Through Multiple States

An order placement operation illustrates this:

```mermaid
flowchart LR
    U["User places order"] --> A["API / Command"]
    A --> T["Transaction DB: system of record"]
    T --> O["Outbox / CDC"]
    O --> Q["Queue / Stream"]
    Q --> P["Processor / ETL"]
    P --> V["Analytics / Search Index"]
    V --> R["Dashboard / User read"]
    T --> C["Cache / Read Replica"]
    C --> B["Transactional read app"]
```

Points to separate:

- **Command accepted:** the request reached the API; the transaction is not guaranteed to have committed yet.
- **Committed/acknowledged:** the write operation was confirmed per the service's semantics; it is critical to know whether the ACK is emitted before or after durability.
- **Durable in source:** the record exists in the source system under the promised durability guarantees.
- **Replicated/projected:** the event has reached the replica, index, analytics store, or cache.
- **Visible to consumer:** the result is displayed to the user and meets business needs.

An event that has not yet reached the dashboard can make the dashboard stale while **the source has no loss**. Conversely, a bad record at the source can propagate rapidly to every view: **fresh but incorrect**.

### 2.2. Minimum Data Contract

Each critical dataset should answer:

| Attribute | Operational Meaning |
|---|---|
| **System of record** | Which system has authority over the correct value? Which copies are merely caches/indexes? |
| **Existence condition** | Which event guarantees that a record must be created and stored? |
| **Identifier key** | Should `order_id`, `event_id`, `transaction_id`, or a key pair be used to check missing/duplicate records? |
| **Data invariants** | Which totals, foreign keys, business states, tenant ownership, and uniqueness constraints must hold? |
| **Freshness threshold** | How soon after a source change must the consumer see it, measured per which group or journey? |
| **Consistency model** | Strong, eventual, snapshot, or batch; is there an expected delay by design? |
| **Durability and backup** | What ACK level, retention, RPO/RTO, and actual restore verification apply? |
| **Ownership** | Who are the service owner, data owner, downstream consumers, and recovery approver? |

**Staleness cannot be defined without a freshness expectation.** An end-of-day batch report is valid even if slower than real time; a pricing engine during live checkout may not tolerate that same delay.

### 2.3. Distinguishing Business Truth from Representations

An order can have multiple representations:

- The authoritative record in the transaction database.
- The `OrderCreated` event in the outbox/stream.
- The document in the search index.
- A snapshot in a cache.
- Aggregated rows in a data warehouse.
- An export file sent to a partner.

When a discrepancy is detected, specify **which representation** is wrong, stale, or unavailable, and **which representation serves as the reference source**. Do not treat analytical data as the system of record for financial decisions unless the data contract explicitly defines it that way.

## 3. Unavailability: Data Exists but Cannot Be Accessed or Used

### 3.1. Forms of Unavailability

- **Read path unavailable:** API timeouts, exhausted connection pools, DNS/network partitions, read replicas not serving.
- **Write path unavailable:** write requests rejected, transactions failing to commit, system placed in read-only mode to preserve data.
- **Partial availability:** only one region, tenant, permission class, query type, or user journey fails.
- **Logical unavailability:** data exists, but broken indexes, queries, or filters prevent users from finding it, even though direct lookup by ID succeeds.
- **Operational unavailability:** a copy may be intact, but is not permitted to serve because correctness has not been proven or valid decryption keys are missing.

Unavailability **does not necessarily relate to storage capacity or record counts**. A credential issue can block all valid access while the data remains completely durable.

### 3.2. How to Verify

1. Confirm the **failing journey**: which data is the user reading/submitting, and what deadline applies?
2. Separate **read and write paths**. Sometimes stale data can still be read while writes cannot commit.
3. Check **endpoints, regions, tenants, client versions**, connectivity, and latency.
4. Confirm evidence of durability in the source system; **do not infer it from health checks**.
5. Identify a verified safe access path: an appropriate replica, controlled failover, or cache with explicit freshness bounds.
6. After mitigation, verify **end-to-end reads and writes**, business outcomes, and the data received after retries.

### 3.3. Common False Signals

HTTP 200 is not enough to conclude business availability: an API might return "processing" indefinitely or serve stale cached data past the acceptable threshold. Conversely, rising HTTP 5xx rates do not prove data loss.

For example, a user submits a payment and hits a timeout. You must determine whether the timeout occurred **before or after commit**. Do not advise users to retry unconditionally if the operation may already have executed; use a transaction ID / idempotency key and reconciliation mechanisms.

## 4. Data Loss: Committed to Exist but Gone or Insufficiently Recoverable

### 4.1. Distinguishing Temporary Absence from Durable Loss

Not finding a record on a replica does not prove permanent loss. For each ID, ask:

- Is there evidence that the write **was accepted and committed**? What are the ACK semantics?
- Does the record still exist in the **primary, replicas, WAL/binlog, outbox, backups, object versions, or event stream**?
- Was it affected by **soft delete, retention, TTL, partition drop**, or an incorrect permission filter?
- Can the data be reconstructed from an **authorized and sufficiently reliable source**?
- When did the loss window start and end, and is it still spreading?

**Genuine data loss** must be tied to the retention contract: data that was supposed to exist or be recoverable can no longer meet that commitment. If the system of record still exists and can fully rebuild the view, the issue may be **replica/index loss** (causing unavailability), not loss of the original records.

### 4.2. Common Causes

- `DELETE` / `TRUNCATE` / migration statements with a wrong predicate or wrong tenant.
- Shortened retention/TTL settings or misconfigured object lifecycle deletion.
- Asynchronous failover before a replica received all acknowledged commits.
- Backups exist but lack the most recent records or are unusable.
- Events skipped by a consumer, sent to a dead-letter queue, or mis-checkpointed; from the consumer's perspective data looks "lost," though it remains in the source.
- Faulty idempotency handling causing new events to be treated as already processed.
- Operational or encryption errors rendering data undecryptable, leaving recoverability undetermined.

### 4.3. RPO and RTO: Two Different Questions

- **RPO — Recovery Point Objective:** the maximum *acceptable* data loss measured in time according to commitments. For example, an RPO target of 5 minutes means recovery aims to lose no more than roughly the last 5 minutes of changes; this is not an automatic guarantee or proof that data can be recovered.
- **RTO — Recovery Time Objective:** the target time to restore an acceptable level of service or functionality after an incident, per the organization's measurement definition.

After an incident, you must measure the **actual achieved values**: the last recovered data point compared to the committed point, **which transactions are missing**, how long recovery took, and whether the system is genuinely serving the business. Meeting RPO does not guarantee the data is correct; meeting RTO does not guarantee zero loss.

For example, the latest backup is at 09:00 and the primary is lost at 09:07, with acknowledged changes during that interval. Restoring the 09:00 backup could lose up to 7 minutes of data if logs cannot be replayed. **Do not conclude "only 7 minutes lost"** before inspecting logs, replication state, and actual transaction IDs.

### 4.4. Safety Rules When Data Loss Is Suspected

1. **Prevent further destruction:** halt faulty write/delete paths within your authority and assess the impact of stopping them.
2. **Preserve evidence:** snapshots, logs, object IDs, and timelines per procedure; never overwrite good sources.
3. **Locate the system of record and trustworthy copies;** check coverage across time, tenants, and partitions.
4. **Test restore in an isolated environment**, verifying checksums, counts, identifier keys, and invariants.
5. **Plan merge/replay** with idempotency, event ordering, conflict resolution, and data owner approval.
6. **Verify the final outcome** in the business system and downstream consumers before declaring recovery.

Do not run a restore that overwrites production or replay an entire stream without a scope analysis and rollback plan. **Having an existing backup does not prove recoverability.**

## 5. Data Corruption: Records Exist but Violate Business Truth or Invariants

### 5.1. Types of Corruption to Recognize

| Corruption Type | Example | Why Existence Checks Alone Are Insufficient |
|---|---|---|
| **Wrong value** | A 100,000 VND order recorded as 1,000,000 VND | The record exists and queries succeed |
| **Wrong relationship** | An invoice linked to the wrong `order_id` or `tenant_id` | Individual tables are complete, but relationships are broken |
| **Wrong state** | Paid but status remains `pending`; canceled but still shipped | Business semantics are inconsistent |
| **Duplicate records** | A replay creates two charges for one payment intent | Row count increases without matching real transactions |
| **Missing record components** | Order header exists, but a mandatory line item is missing | Order count is unchanged, content is wrong |
| **Wrong ordering/version** | An old event overwrites a newer version | Values revert to the past despite recent updates |
| **Wrong schema/unit** | Cents converted to currency units without scaling | Data matches the column type but has the wrong meaning |
| **Wrong permissions or cross-tenant** | User of tenant A sees tenant B's data | Both an incorrect result and an exposure risk |

When unauthorized data access is involved, activate the appropriate **security procedure**. Do not treat it merely as a display bug or routine data quality defect.

### 5.2. Business Invariants

An invariant is a condition that must hold for valid data. Examples:

- `order_total_cents = SUM(line_total_cents)` for confirmed lines after applying taxes, fees, and discounts properly.
- Each `payment_intent_id` has only one valid final payment outcome according to idempotency rules.
- A record's `tenant_id` matches the authenticated owner and permitted access scope.
- Status follows valid transitions, e.g., `CREATED → PAID → FULFILLED`, never reverting backward without a compensating event.
- Inventory must not go negative **when the business does not allow it**.
- Aggregated data must reconcile against the source within a defined lag and filter set.

Do not treat every "unusual" value as a bug: the business may allow negative balances, refund/adjustment transactions, or temporarily incomplete data. **Invariants must be confirmed by the data/business owner**, not guessed from column names.

### 5.3. Propagation Risk of Corrupted Data

An incorrect value in the system of record can flow through CDC, streams, warehouses, search indexes, and customer notifications. During investigation, identify:

1. **Source of corruption:** code, migration, batch job, configuration, manual operation, or data contract.
2. **Window and target set:** versions, timestamps, partitions, tenants, transaction IDs.
3. **Where it landed:** consumer groups, caches, indexes, reports, third-party APIs.
4. **Compensating mechanism:** correction events, backfills, replays, reindexing; requires idempotency and ordering.
5. **Preservation action:** prevent further emission of bad data if authorized; preserve evidence and good sources.

An `UPDATE` that "fixes a few rows" in production does not prove all downstream systems are fixed. Likewise, do not re-emit events repeatedly without ensuring deduplication logic.

### 5.4. Corruption and Stale Data Can Produce Similar Consequences

If the system displays a valid price from **30 minutes ago**, the price may be historically accurate yet **invalid for the current transaction**. In that case:

- Regarding the source/cache: **stale**, because it violated the freshness SLO.
- Regarding the transaction outcome: **incorrect**, if the user was charged a price no longer permitted.

It may be necessary to apply **both classifications** and assess by consequence rather than arguing over a single label.

## 6. Stale Data: Correct at Source but Late to Consumers

### 6.1. Freshness Is Not Query Latency

**Query latency** is the time from when a user sends a request until a response is received. **Data freshness** is how recent the returned information is relative to the source changes that should be reflected.

For example, a dashboard responds in 80 ms, but the sales data is from 25 minutes ago: low latency, poor freshness. Conversely, a query takes 3 seconds but returns all data up to the present moment: good freshness, missed latency. Both SLIs must be tracked separately.

### 6.2. Types of Time in a Pipeline

| Time Field | Meaning | Caution |
|---|---|---|
| **Event time** | When the event actually occurred at the business source | Source clocks can skew, clients go offline, or events arrive late |
| **Ingestion time** | When the pipeline received the event | Does not prove when the event occurred |
| **Processing time** | When a processing step ran | Can occur multiple times due to retries/reprocessing |
| **Commit/visibility time** | When the state became durable or visible in the consuming system | System-dependent; can differ between source and read model |
| **Watermark/progress marker** | Logical progress marker indicating a stream/batch has completed a given range | Not always equal to the maximum observed event time |

**Do not use `MAX(event_time)` as the sole proof of freshness.** A single unusually recent event can pull the max close to present while thousands of older events remain stuck; conversely, a low-volume source naturally has an older max. You must know **whether new events are expected**, as well as checkpoints, coverage, and backlog.

### 6.3. Conditional Freshness Formulas

For a dataset with a defined update schedule, consider:

```text
observed_age = observation_time - latest_valid_source_event_time
delivery_lag = destination_visible_time - source_commit_time
end_to_end_lateness = consumer_visible_time - event_time

freshness_violation = observed_age > freshness_objective
                      AND expected_updates_exist
```

These formulas are a **conceptual framework**. In practice, clarify: whether event-time is trustworthy; which data qualifies; whether the system supports late arrivals; per-partition/tenant measurement; and whether the freshness SLA is measured from event, commit, or batch period. Never treat the difference between two unsynchronized clocks as absolute truth.

### 6.4. Causes of Stale Data

- Consumer group stalled or partition backlog growing.
- CDC connector disconnected; checkpoint not advancing.
- Batch job running late; upstream failed to deliver files on time.
- Queue throttled; workers resource-starved.
- Data-providing dependency is slow even while the final read API looks healthy.
- Cache TTL too long or cache invalidation missed.
- Schema change causing messages to be rejected and dead-letter queues to grow.
- Cross-region network latency or out-of-order arrivals.
- A single partition/tenant is "stuck" while the system-wide average still looks good.

During recovery, inspect **per-critical-partition watermarks**, backlog age, and actual displayed data—not merely whether consumer processes are in `running` state.

### 6.5. How Old Is an Incident?

It depends on the data contract:

- Prices/inventory for checkout may need to be very fresh; delays beyond threshold cause business errors.
- Revenue reports may accept periodic updates if users know and it matches the SLA.
- A metric with no events for 2 hours can be normal for a sparse dataset.
- A closed-period report may be **intentionally immutable** and should not be considered stale just because its timestamp is old.

Do not assign a single 5-minute or 30-minute threshold to every dataset. If no freshness objective exists, the incident requires the business owner to confirm **which outcomes must arrive on time to remain useful**.

## 7. Diagnostic Decision Tree: Identifying Dimensions of Harm

```mermaid
flowchart TD
    A["User reports missing/wrong/stale data"] --> B["Identify journey, record key, window, system of record"]
    B --> C{"Is the read or write path functioning on time?"}
    C -->|"No"| D["Record unavailability; check network/permissions/services"]
    C -->|"Yes or partial"| E["Compare against system of record and commit evidence"]
    D --> E
    E --> F{"Do committed objects still exist or remain recoverable?"}
    F -->|"No, verified"| G["Data loss; stop destruction and plan recovery"]
    F -->|"Unknown"| H["Keep under suspicion; preserve evidence, do not declare permanent loss"]
    F -->|"Yes"| I{"Are values, relationships, permissions, and states correct?"}
    I -->|"No"| J["Data corruption; isolate source of bad writes and reconcile"]
    I -->|"Yes"| K{"Fresh enough for business objective?"}
    K -->|"No"| L["Stale/delayed data; check pipeline, watermark, cache"]
    K -->|"Yes"| M["Check other cohorts and remaining symptoms"]
    G --> N["IC assesses consequences and prioritizes actions"]
    H --> N
    J --> N
    L --> N
    M --> N
    N --> O["Mitigate; verify independently, continue assessing"]
```

**The tree does not force a single branch.** If the read path is broken, the source data cannot yet be inspected; the status of loss, corruption, and freshness remains **unknown**. If two symptoms appear concurrently, spin up two workstreams and combine the severity decision based on substantiated impact.

### 7.1. Four Mandatory Questions Before Labeling

1. **Does the data exist in the right source?** If the source is unreachable, the answer may be "unknown," not "no."
2. **Is that data correct?** Check values, relationships, permissions, idempotency, invariants, and the affected set.
3. **Is the data fresh enough?** Base this on specific business requirements and reliable timestamps.
4. **Can users access and use it?** Include deadlines, end-to-end journeys, and output quality.

Record the **verification source and confidence level**. Single-dimension labels must be revisited when new evidence arrives.

## 8. Designing SLIs and Alert Signals for Each Type

### 8.1. Metrics Table

| Dimension | Proposed SLI | Method | Blind Spots to Check |
|---|---|---|---|
| **Availability** | Ratio of read/write journeys completing on time | Synthetic probes + end-to-end transaction outcomes on eligible operations | Requests that never reach the backend are excluded from the sample |
| **Durability / Loss** | Count of ACKed operations missing or unrecoverable; actual RPO scope | Reconcile commit/outbox/backup and IDs at a trustworthy source | Events that never committed are mistaken for loss |
| **Correctness** | Rate of records/transactions violating invariants, drifted values, or invalid relationships | Reconciliation, validation, business invariants, controlled sampling | SLI metrics fail to cover business logic |
| **Freshness** | Consumer data age, % of partitions/tenants violating SLO, lag/watermark, backlog age | Event/commit/visible timestamps, checkpoints, heartbeats, period schedules | A recent max timestamp masks backlogs in other groups |
| **Observability** | Log freshness, sample count, coverage, ingestion lag | Compare measurement sources, collector freshness, independent synthetics | "0 errors" when there is "0 telemetry" |

For a checkout journey, a **business success** outcome must verify that the order was confirmed properly and payment status is consistent. An HTTP 200 from the gateway is insufficient.

### 8.2. Counting the Right Denominator

A failure rate is meaningful only when the denominator is **eligible journey attempts** in the same window, not all site requests. Similarly:

- Incorrect order counts must use **orders within the at-risk window/version** as the denominator, not all historical orders.
- Missing record rates must compare against the **committed source set expected at the destination**, after subtracting valid filters or retention.
- Per-tenant/partition freshness must be compared against **their respective update expectations**, avoiding global averages.
- Unique affected users cannot be derived from retry counts or record counts.

Do not sum `COUNT(DISTINCT user_id)` across regions if the same user can hit multiple regions. Compute set unions or state the estimation method and margin of error.

### 8.3. Classify Severity by Consequence, Not by Symptom

A report delayed by a few minutes may be low severity if it fits the publishing schedule; however, a few seconds of corrupted payment data can have major consequences. A single sensitive record exposed to the wrong tenant may require security escalation despite the small count. The Incident Commander should evaluate:

- Affected journeys and entities; confirmed and potential scope.
- Consequences across availability, completeness, correctness, freshness, and security.
- Duration, business deadlines, reversibility, and recoverability.
- Confidence level and missing data; risk of spread if the system keeps running.
- Official SEV rules and exception paths requiring data or security specialists.

Do not automatically classify every "data incident" as SEV1; nor should you downgrade severity merely because there are no 5xx errors or few users appear affected.

## 9. Safe Verification Queries: Three Practical Questions

**General note:** The following SQL examples are **PostgreSQL illustrations based on an assumed schema**, not scripts to run directly in production. Execute with **read-only** permissions, scoped by tenant/window and resource limits, and do not paste sensitive IDs into broad channels. On large databases, the system owner must select a safe snapshot/replica and inspect query plans; measurements may be skewed by replica lag. Never use a single SELECT query as justification to run data fixes.

### 9.1. Checking Records Present in Source but Missing in Read Model

Assumptions:

- `orders_source(order_id, committed_at, tenant_id)` is the committed order set.
- `orders_search(order_id, indexed_at)` is the indexed copy.
- Search is obligated to update orders within a known maximum lag.

```sql
WITH committed AS (
    SELECT s.order_id, s.committed_at, s.tenant_id
    FROM orders_source AS s
    WHERE s.committed_at >= :start_time
      AND s.committed_at <  :end_time
      AND s.tenant_id = :tenant_id
),
missing_index AS (
    SELECT c.order_id, c.committed_at
    FROM committed AS c
    WHERE NOT EXISTS (
        SELECT 1
        FROM orders_search AS i
        WHERE i.order_id = c.order_id
    )
)
SELECT COUNT(*) AS missing_in_search
FROM missing_index;
```

A positive result **does not automatically prove source loss**. It only proves a discrepancy between two sets in the defined window, which could be **index lag**, a filter predicate bug, valid eventual consistency, or a lost copy. Exclude orders still within the acceptable lag window and ensure `orders_search` does not apply different business predicates.

### 9.2. Checking Value Corruption via an Approved Invariant

Assuming `orders(order_id, total_cents, status)` and `order_lines(order_id, line_total_cents)`, where `total_cents` is defined as the exact sum of lines for completed orders, **with no separate taxes, fees, or discounts**:

```sql
WITH line_totals AS (
    SELECT order_id, SUM(line_total_cents) AS computed_total_cents
    FROM order_lines
    WHERE order_id IN (
        SELECT order_id
        FROM orders
        WHERE completed_at >= :start_time
          AND completed_at < :end_time
          AND status = 'COMPLETED'
    )
    GROUP BY order_id
)
SELECT o.order_id,
       o.total_cents AS stored_total_cents,
       l.computed_total_cents
FROM orders AS o
LEFT JOIN line_totals AS l
       ON l.order_id = o.order_id
WHERE o.completed_at >= :start_time
  AND o.completed_at < :end_time
  AND o.status = 'COMPLETED'
  AND (l.order_id IS NULL
       OR o.total_cents IS DISTINCT FROM l.computed_total_cents)
ORDER BY o.order_id
LIMIT 100;
```

If the system has fees, taxes, coupons, partial refunds, or another formula, this example **is no longer a valid invariant**. Adjust the logic with the business owner before using results to classify corruption. `LIMIT 100` only limits returned rows, **not the total count of bad orders**.

### 9.3. Checking Freshness per Partition/Tenant

Assuming `pipeline_progress(consumer_name, partition_id, last_committed_event_at, last_visible_at, sampled_at)`. Each partition is expected to make regular progress, with timestamps in UTC and reliably updated.

```sql
SELECT consumer_name,
       partition_id,
       last_committed_event_at,
       last_visible_at,
       sampled_at,
       EXTRACT(EPOCH FROM (sampled_at - last_visible_at))
           AS observed_visibility_age_seconds
FROM pipeline_progress
WHERE consumer_name = :consumer_name
  AND sampled_at >= :freshness_check_start
ORDER BY observed_visibility_age_seconds DESC
LIMIT 100;
```

This metric measures the **age of the visibility progress marker at sample time**; it does not directly prove how long user data has been missing. To measure end-to-end lag, compare `source_commit_time` with `consumer_visible_time` on the **same event ID**, while checking backlog, update expectations, and missing samples. If the progress table itself is stale, the measurement may also be wrong.

### 9.4. Completeness Checks Must Compare Keys, Not Just Row Counts

Two tables both having 10,000 rows **does not prove they contain the same 10,000 records**. One table could be missing 20 IDs while having 20 duplicate or extra IDs. It is best to compare **ID sets** (along with version, tenant, and partition where appropriate), then compute duplicates, missing records, value discrepancies, and time ranges. Expensive checks require load planning, access permissions, and proper timing before execution.

## 10. Triage Workflow for Incident Commanders and Data Responders

### 10.1. Coordinating Across Workstreams

| Role | Responsibilities |
|---|---|
| **Incident Commander (IC)** | Maintain the impact picture, provisional severity, resource decisions, owners, cadence, escalation triggers, and recovery criteria |
| **Technical Lead / On-call** | Isolate connectivity, services, and deployments; select mitigation and verify end-to-end |
| **Data Owner / DBA / Data Engineer** | Confirm system of record, commit semantics, backups, RPO, checkpoints, invariants, and restore/replay plans |
| **Impact Lead** | Quantify users/tenants/partitions/transactions; distinguish confirmed/potential/unknown; measure freshness and coverage |
| **Business Owner** | Confirm deadlines, correct values, and acceptable freshness/data thresholds; approve business handling |
| **Security / Privacy** | Handle suspected unauthorized access, sensitive evidence, and specialized notification requirements |
| **Comms / Scribe** | Record timeline, decisions, evidence, audience-appropriate updates, and review checkpoints |

One person may wear multiple hats in small incidents; for restores, data repairs, or critical financial transactions, separate the **proposer** from the **approver** according to authority. Never let a single engineer run an overwriting restore alone under pressure to recover quickly.

### 10.2. Seven Steps from Detection to Decision

**Step 1 — Define the symptom in user terms:** "Since 14:10, tenant A's inventory dashboard does not reflect new transactions" is better than "Kafka consumer lag increased." Record the reporter, time, and sufficient context.

**Step 2 — Locate the system of record and data contract:** which dataset is the system of record, which tables are views, and what freshness thresholds and invariants apply.

**Step 3 — Classify across the four dimensions:** availability, loss, correctness, freshness—marking each **confirmed / suspected / unknown**. If the source cannot be read yet, **loss=unknown** is a valid state.

**Step 4 — Quantify scope:** committed ID sets, users/tenants/regions/partitions, time windows, rates, and sensitivity. Avoid equating total requests with unique users.

**Step 5 — Contain safely:** isolate bad write/delete paths, halt rollouts if needed, preserve logs/snapshots, and reduce impact with verified fallbacks. Do not edit data directly without a plan.

**Step 6 — Choose recovery by type:** restore access paths; verified restore/replay; reconciled correctness fixes; pipeline catch-up/reindexing with ordering and idempotency.

**Step 7 — Verify and update:** re-measure all four dimensions, business recovery milestones, backlog state, and residual risks; update SEV/priority, notifications, and policy review gates.

### 10.3. Confidence Framing

| Information Level | Phrasing |
|---|---|
| **Confirmed** | "1,200 order IDs committed at source do not appear in the search index as of 14:20" |
| **At risk / suspected** | "Events from partition 5 may not have been applied properly after the new checkpoint" |
| **Unknown** | "Cannot determine whether source data was lost because the primary is currently unreachable" |
| **Excluded within checked scope** | "Matched 200 transaction IDs for tenant B and observed no value discrepancy" |

Do not write "1,200 orders lost" when you have only proven they are **absent from the search index**. Similarly, do not say "data is safe" while audit windows or backups remain unchecked.

## 11. Mitigation and Recovery Strategies Differ by Type

### 11.1. Action Matrix

| Confirmed Type | Priority Mitigation | Appropriate Recovery | Completion Evidence |
|---|---|---|---|
| **Unavailability** | Restore connectivity, shed/limit load, route safely, read-only/fallback per policy | Restore read/write paths with verified consistency | Journeys succeed for affected cohorts, data is accurate and fresh |
| **Data loss** | Block further deletes/overwrites, protect good copies, snapshot/audit | Test restore in isolation, idempotent replay/merge with approval | List of lost/recovered IDs, actual RPO, invariants and downstream reconciled |
| **Data corruption** | Stop source of bad writes or isolate bad copies; prevent spread if safe | Planned fix/compensation, reconcile against good source, rebuild projections | Affected set satisfies invariants, no new corruption, consumers consistent |
| **Stale data** | Maintain stale-data warnings, state freshness clearly; open temporary channel if valid | Fix connector/worker, drain backlog, replay/reindex in proper order | Lag/watermark and visible data meet freshness objectives per cohort |

**Every recovery option must account for side effects.** Failover can cause loss if replicas lag; replay can create duplicates; caches can serve stale/wrong data; backfills can spike load and cause renewed unavailability.

### 11.2. Safe Order When Loss and Corruption Co-occur

An illustrative workflow:

1. Ensure no **ongoing bad deletes/writes** continue (if safely controllable).
2. Preserve existing data copies and logs usable for reconciliation; avoid overwriting intact sources.
3. Identify the faulty source window, transaction ID set, and receiving systems.
4. Build a **recovery candidate** in an isolated environment; measure counts, checksums, invariants, and freshness.
5. Design a **merge/compensation/replay** plan with approvers; anticipate effects on consumers and queues.
6. Test on a small scope, record before/after evidence, then roll out under monitoring.
7. Verify with users and downstream systems, handle pending/duplicate transactions, and communicate unresolved items.

Do not perform bulk fixes in production with an unverified `UPDATE` or `DELETE`. When modifying sensitive or financial data, follow required authorization and audit channels.

### 11.3. Restoring Freshness Does Not Mean "Replay Everything"

Backfilling/replaying from an old checkpoint can slow the pipeline further, create duplicate records, or apply events out of order. Before proceeding:

- Check **consumer semantics** (at-least-once, effectively-once, or scoped exactly-once).
- Identify **idempotency keys**, per-entity ordering, and event version guards.
- Define the **window to replay** and which consumers might receive duplicate events.
- Control load on source/destination, rate limits, and user latency.
- Measure **backlog decreasing**, freshness seen by users, and correctness after catch-up.
- Document data that may still arrive behind the watermark and how out-of-order events are handled.

A pipeline reporting lag=0 after **skipping** failed events is not a valid recovery if the contract requires processing them.

## 12. Seven Comparative Scenarios to Avoid Misclassification

### Scenario A — Primary Database Unreachable, Records Intact

**Observation:** The order-read API times out for 9 minutes; replication/backups exist, but failover has not been attempted. Users cannot view orders.

**Classification:** **Confirmed unavailability.** **Data loss unknown**; there is no basis to conclude all orders vanished.

**Response:** Restore the read path in a controlled manner, evaluate failover and RPO/RTO before switching, and verify end-to-end reads/writes with affected cohorts.

**Avoid:** Restoring over the primary merely because the application cannot connect.

### Scenario B — Cleanup Job Accidentally Deletes Committed Orders

**Observation:** A job with delete privileges deleted outside its intended scope; source records previously existed per transaction logs. A backup may hold good copies, but restore capability is untested.

**Classification:** Serious **indicators of data loss** with ongoing risk; actual loss scope and recoverability require verification.

**Response:** Safely stop the job, preserve evidence, test backups/logs in an isolated environment, compile the ID list, and prepare an approved merge/replay plan.

**Avoid:** Declaring "100% recovered" just because a backup file exists.

### Scenario C — Balances and Receipts Display Properly, but Amounts Are Wrong

**Observation:** All records are readable and the API returns 200, yet reconciliation confirms several transactions have wrong amounts due to a currency unit conversion bug.

**Classification:** **Data corruption**; availability and freshness may both appear normal.

**Response:** Scope the faulty version and transaction IDs, prevent emitting further bad results, reconcile against the right source, apply an approved fix, and check downstream/partners.

**Avoid:** Simply restarting services or reindexing and concluding the data is right.

### Scenario D — Sales Report at 10:00 Still Shows 09:20 Data

**Observation:** Source data updates continuously; the dashboard responds in 100 ms, yet the consumer watermark is stuck at 09:20. Illustrative freshness objective is 5 minutes.

**Classification:** **Confirmed stale/delayed data** if expected data reached the source and exceeded the objective; no evidence of source loss.

**Response:** Inspect connectors, partition lag, checkpoints, and dead-letter queues; catch up safely. Warn users clearly about data currency.

**Avoid:** Treating low API latency as recovery, or replaying the entire stream without idempotency.

### Scenario E — Search Index Missing 12,000 Products While Database Is Complete

**Observation:** Users cannot find products via search, but direct lookup by ID at the source reads correctly; a prior reindex job stopped.

**Classification:** **Logical unavailability of the search journey** and likely **incomplete/stale projection**. **Not source data loss** when the source remains intact.

**Response:** Verify the system of record, reindex from a controlled snapshot, reconcile IDs and visibility permissions, and test search end-to-end.

**Avoid:** Restoring the entire product database just to populate the search index.

### Scenario F — CDC Catches Up, but Replay Reverts States Backward

**Observation:** Consumer lag hits 0 after replay, but some orders revert from `PAID` back to `CREATED` because older events were applied after newer ones.

**Classification:** Initially **stale data**, followed post-recovery by **data corruption**. "Lag=0" does not prove data is correct.

**Response:** Halt bad state writes if safe, verify ordering/versioning and idempotency, reprocess the affected set per business rules, and reconcile.

**Avoid:** Marking the incident resolved as soon as the queue is empty.

### Scenario G — A Record Appears to Another Tenant

**Observation:** A user in tenant A opens a document belonging to tenant B. The document exists, returns HTTP 200, and appears fresh.

**Classification:** **Corrupted data or broken authorization in the access result** and **exposure risk**; do not treat this as successful availability. Investigate the unauthorized read path via the security process.

**Response:** Narrow/close the broken access path per runbook, preserve audits, verify scope and timeframe, coordinate with security/privacy, and issue approved communications.

**Avoid:** Claiming "external unauthorized access occurred" just because audit logs are incomplete, or downgrading severity because only one record was involved.

## 13. Communicating by Incident Type Without Overstating Certainty

### 13.1. Stating Status Accurately

| Unsubstantiated Claim | Verifiable Phrasing |
|---|---|
| "Data has been lost" when DB times out | "The data read service is unavailable; we are verifying data integrity and recoverability" |
| "All orders were deleted" when search lacks results | "A subset of data is not appearing in the search index; source records are being reconciled" |
| "Data is correct because the API succeeded" | "The API is serving normally; we are verifying the correctness of business outcomes" |
| "Real-time system recovered" while cache is stale | "The update stream has resumed; displayed data remains delayed relative to requirements and is catching up" |
| "We have backups so there is no loss" | "A candidate recovery source has been identified; we are testing restore and measuring any potential data gap" |
| "No one accessed the document" when audit has gaps | "The improper access path has been closed; access scope during the audit gap window is under investigation" |

### 13.2. Internal Update Template

> **14:28 ICT — Order data incident under investigation**
>
> **Confirmed:** Order read API resumed after failover. During 14:10–14:22, 680 order IDs committed at source have not yet appeared in the search projection; consumer progress lags behind the freshness commitment.
>
> **Current classification:** Unavailability of index-based search/lookup journeys and stale data. No evidence of lost records in the system of record; correctness of pending transactions is still under reconciliation.
>
> **Actions:** Data owner verifying source and reconciling IDs; Technical Lead fixing connector and performing controlled reindex; Impact Lead measuring affected tenants; IC maintaining severity classification per policy.
>
> **Unknowns:** Whether any events after the checkpoint are corrupted or skipped; reindex effectiveness across all partitions.
>
> **Next update:** After verifying completeness and freshness across affected cohorts.

When communicating externally to customers, prioritize **what issue they are experiencing, what timestamp the data reflects, whether they should delay actions if approved by business owners, and when the next update will arrive**. Do not expose sensitive data types, raw IDs, or unapproved security details.

### 13.3. When Must Severity Be Updated?

- Confirmed source data loss or inability to recover within a critical RPO target.
- Confirmed incorrect financial, identity, or authorization results, or widening impact.
- Stale data prevents a critical journey from completing by its deadline.
- Mitigation introduces side effects: faulty replay, failover dropping writes, fallback returning bad data.
- New evidence proves a smaller scope, recovery is verified, and residual impact is handled per policy.

The IC must record the **old/new level or decision to hold**, supporting evidence, approver, peak severity, and additional roles engaged. Never downgrade severity just because API/queue metrics turn green when the core impact is correctness or loss.

## 14. Incident Record and Recovery Verification Checklist

### 14.1. YAML Recording Four Impact Dimensions

The following example is a **learning artifact**, not a production schema or mandatory severity declaration:

```yaml
incident_id: INC-DATA-CLASSIFICATION-EXAMPLE
module: DEVOPS_INCIDENT_MANAGEMENT
state: investigating
severity:
  current: "Per organization policy"
  provisional: true
  confidence: medium

scope:
  source_dataset: orders
  system_of_record: transaction-db
  affected_read_model: orders-search
  affected_tenants: "Verifying"
  window: "14:10-14:28 ICT"

impact_dimensions:
  availability:
    status: confirmed
    evidence: "Search by order_id fails for committed set"
  data_loss:
    status: unknown
    evidence: "Source retains some IDs; full reconciliation incomplete"
  correctness:
    status: unknown
    evidence: "Pending transactions not yet reconciled"
  freshness:
    status: confirmed
    evidence: "Read model lags behind freshness objective"
  exposure:
    status: not_indicated
    evidence: "No signs of unauthorized access within checked scope"

response:
  immediate_action: "Preserve evidence, fix pipeline in a controlled manner"
  data_owner: "data-oncall"
  technical_lead: "service-oncall"
  decision_owner: "incident-commander"
  next_review: "After comparing source IDs and consumer progress"

recovery_evidence_required:
  - "User journey can read the correct order"
  - "Source and projection match on valid ID set"
  - "Business invariants are verified"
  - "Freshness meets objective per partition"
  - "Residual consequences handled or handed off with an owner"
```

The `unknown` values are intentional: do not force every field to PASS/FAIL when measurement sources are missing. In real records, include absolute timestamps with timezones, query/trace references, sampling methods, and evidence access controls.

### 14.2. Verification Gates Across the Four Dimensions

| Gate | Success Criteria to Prove | Must Not Substitute |
|---|---|---|
| **Availability** | Read/write journeys for affected cohorts succeed on time | Pod `Ready`, isolated HTTP 200 |
| **Completeness/durability** | Data committed to exist is reconciled/recovered; missing gap and actual RPO measured | "Backup exists", matching row COUNTs |
| **Correctness** | Invariants, states, relationships, and access permissions are right across defined scope | Zero failing requests |
| **Freshness** | Data visible to users meets freshness objective; backlog/partitions caught up | Consumer running, a single fresh event |
| **Stability and residual impact** | No new errors arise, remediation approved, owners assigned for unfinished items | Green dashboard for a few minutes |
| **Approval and communication** | IC/data owners confirm per roles; updates clearly note unknowns and next steps | Automated ticket status transition |

An incident may be contained when a rogue delete job is stopped, yet **not recovered** if missing data has not been restored. A pipeline may have caught up, yet **not resolved** if state is wrong after replay. Closing the incident and handing off long-term remediation must follow the runbook, with owners and acceptance criteria; residual data harm must never be hidden.

## 15. Blameless Postmortem, Drills, and Improvements

### 15.1. Questions for the Postmortem

- Why did dashboards track only `5xx` without monitoring **completeness, correctness, and freshness** at the business level?
- Did the system clearly document the **system of record** and what durability level ACK implies?
- Why were **transaction ID, event ID, tenant ID, or correlation ID** missing for reconciliation?
- Did on-call misinterpret "not found in search" as "database lost" and trigger a premature restore?
- Are backups **tested via periodic restores** measuring actual RPO/RTO rather than merely checking file existence?
- Which **invariants** were missing, allowing bad data to propagate through CDC/replay undetected?
- Are freshness SLOs defined by consumer needs rather than global average lag?
- Does the system monitor **telemetry freshness and coverage** to avoid confusing missing data with safety?
- Did the repair process preserve evidence, enforce permissions, and check idempotency, ordering, and downstream impact?
- Did `resolved` criteria require verifying each dimension and the most severely affected customers?

The postmortem aims to identify **technical and organizational conditions** that allowed the incident to happen or delayed early detection. Turn findings into action items with **owners, due dates, and acceptance criteria**, without blaming individuals using hindsight.

### 15.2. Four Short Drills

**Exercise A — Unreadable Yet Intact.** Primary DB times out, replica has a snapshot, but replication lag is unknown. The team must restore the read path without concluding data loss or failing over without checking RPO.

**Exercise B — Source and Projection Diverge.** An order exists in the source but not in the search index. The team distinguishes missing/stale projection from source loss and proposes an evidentiary check.

**Exercise C — Lag Is 0, Yet Totals Are Wrong.** After replay, the consumer reports caught up, but reconciliation detects doubled amounts. The team keeps the correctness incident open and plans safe compensation.

**Exercise D — Report Is Accurate but Too Late.** The dashboard receives complete data after the accounting cutoff; values match, yet business decisions were already impacted. The team assesses freshness against the deadline, communicates the impact, and plans monitoring to prevent recurrence.

Each group must present **the four harm labels, sufficient/missing evidence, containment decisions, authority, user messaging, and recovery verification criteria**. Grade on reasoning quality and procedural safety, not guessing a single SEV code.

## 16. Quick Classification Checklist for On-Call and ICs

- [ ] Identified **user journey, dataset, system of record, and incident window**.
- [ ] Checked **read/write availability** for affected cohorts; did not infer data loss from timeouts.
- [ ] Verified **obligation for records to exist** via ACK/commit semantics before declaring loss.
- [ ] Distinguished **source, replica, cache, search index, analytics projection, and exports**.
- [ ] Have **ID key sets, tenant/partition breakdowns, and proper denominators** for missing/duplicate/skewed counts rather than row COUNTs alone.
- [ ] Checked **business invariants**, states, access permissions, idempotency, and value units.
- [ ] Defined **freshness objectives**, event/commit/visible timestamps, and valid update intervals.
- [ ] Inspected pipeline **watermarks, backlogs, DLQs, checkpoints, and telemetry freshness**.
- [ ] Marked each dimension **confirmed, suspected, or unknown**, never turning unknown into 0.
- [ ] Assessed **unavailability, loss, corruption, and staleness** consequences, plus security tracks if needed.
- [ ] Assigned **IC, Technical Lead, data owner, impact lead, and comms** per actual scope.
- [ ] Containment **stops ongoing harm**, preserves evidence, and avoids unapproved restores, replays, or data edits.
- [ ] Recovery plan includes **candidates, ID reconciliation, correctness, ordering, and idempotency**.
- [ ] Recovery verification measures **user experience, data completeness/correctness/freshness, and residual impact**.
- [ ] Communications distinguish **confirmed facts, risks, and unknowns**, with next update times.
- [ ] Conducted a **blameless postmortem**, improving data contracts, SLIs, runbooks, and drills.

**Remember:** Ask four independent questions: **"Is it accessible? Is it complete? Is it correct? Is it fresh enough?"** Only when each question is answered with evidence can responders select the right recovery action, avoid causing a second data error, and declare recovery when users can truly rely on the system's output.
