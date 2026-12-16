# Deduplication When Events Are Redelivered or Replayed

## Learning Objectives

In the **Stream Controls** chapter of the **DATA_QUALITY** module, a business event can appear multiple times at a consumer even when the source system emitted it only once. A broker redelivering after a missing ACK, a consumer restarting from an older checkpoint, a backfill job replaying history, or operators manually replaying a DLQ can all produce **multiple deliveries of the same logical event**.

If each receipt is processed as a new transaction, the pipeline can **double-count orders, double-add revenue, duplicate ledger entries, or resend notifications**. Conversely, choosing the wrong deduplication key can cause the system to mistakenly drop **two distinct business events** or discard a **valid correction**.

This lesson operates within the scope of **DATA_QUALITY**: evaluating **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, rather than merely checking syntax. Learners will practice data profiling, rule and metric design, anomaly detection, defective-record classification, pipeline monitoring, and hands-on verification in **PostgreSQL and Java 17**.

After this lesson, learners can:

1. Distinguish **logical event**, **delivery attempt**, **redelivery**, **replay**, **correction**, and **business state update**.
2. Explain why **at-least-once** delivery routinely creates redeliveries; distinguish **deduplication**, **idempotency**, and the limits of **exactly-once** claims.
3. Design a deduplication key using **source namespace + tenant + stable `event_id`**, rather than mechanically relying on `order_id`, `received_at`, offsets, or monetary amounts.
4. Classify **FIRST_ACCEPTED**, **DUPLICATE_REDELIVERY**, **CONFLICT_SAME_EVENT_ID**, and **UNKNOWN_DEPENDENCY**, distinguishing identical payloads from conflicting payloads.
5. Compute accurate **numerators and denominators**, monitor lost or multiplied events, and enforce publication release gates.
6. Use **PostgreSQL** to analyze a 12-delivery dataset; verify 8 logical events, 3 exact redeliveries, 1 conflict, and total monetary amounts.
7. Use **Java 17** to reproduce the same results and recognize the limitations of an in-memory `Map` across restarts and replays.
8. Design an **idempotency inbox ledger, transaction/ACK ordering, outbox, concurrency safety, TTL, watermarks, backfills, and DLQ replays**.
9. Handle out-of-order events, CDC/tombstones, multiple partitions, schema upgrades, and versioned corrections without dropping valid information.

> **Principle:** Use a **stable business event identity** to control the **number of side effects processed**, rather than equating it with broker delivery attempts. A redelivery with an identical payload must be skipped for business side effects; a differing payload reusing the same `event_id` requires **conflict investigation**, never silent overwrite.

## 1. From Source Event to Business Effect

### 1.1. Logical Events Differ From Broker Deliveries

| Concept | Meaning | Can It Change Across Receipts? |
|---|---|---|
| **Logical event** | A business fact or state transition emitted by the source with a stable identity | Identity and content are immutable per contract |
| **Event ID** | Identifier for a logical event within the source namespace | **No** for redeliveries of the same logical event |
| **Delivery attempt** | One broker transmission of a message to a consumer | **Yes**, attempt ID or receipt time may differ |
| **Transport offset** | Position within a specific topic/partition/queue | Can change if republished to another stream |
| **Redelivery** | Resend because consumer missed ACK or triggered retry | Business payload is typically identical |
| **Replay/backfill** | Intentional re-reading and re-emitting of historical data | May use a different topic, offset, or envelope |
| **Correction event** | A new event amending a previously accepted state or value | **New event ID** or valid revision ID per contract |
| **Business entity ID** | E.g., `order_id`, representing an entity spanning multiple events | **Can legitimately repeat across distinct logical events** |

A single order O104 can sequentially emit **ORDER_CREATED**, **ORDER_PAID**, and **ORDER_REFUNDED**. All three share the same `order_id` yet carry **distinct `event_id`s and semantics**; using `order_id` as the dedup key would discard two valid events.

Conversely, a single `event_id` may be delivered four times due to retries: **one logical event, four deliveries**. The goal is one business effect per logical event, not four.

### 1.2. The Lost ACK Scenario

~~~text
Source emits E101
    |
    v
Broker persists E101
    |
    v
Consumer receives E101 (attempt #1)
    |
    v
Database commits revenue update successfully
    |
    x  Consumer crashes before ACKing offset/message
    |
    v
Broker redelivers E101 (attempt #2)
    |
    v
Consumer must detect E101 was already committed so it is not added twice
~~~

This is normal expected behavior under **at-least-once delivery**. You cannot simply ACK before processing to avoid redelivery: if a crash happens **after ACK but before DB commit**, the system will **lose data**.

A reliable consumer typically:

1. Receives the envelope and validates the event identity.
2. Within one consistent transaction boundary, **records `event_id` as processed alongside the business effect**.
3. Durably commits the transaction.
4. Only then ACKs/commits the offset.
5. On redelivery, checks the ledger, sees it is already processed → **skips repeating the side effect** while still ACKing successfully.

This is **at-least-once + idempotent processing**, not an absolute promise that every external system will only ever observe one attempt.

### 1.3. At-Most-Once, At-Least-Once, and Exactly-Once

| Semantics | Benefit | Risk / Conditions |
|---|---|---|
| **At-most-once** | Avoids some retries/duplicates | Can lose messages if ACK happens before processing |
| **At-least-once** | Recovers safely after crashes | Must guard against duplicates/redeliveries at consumer |
| **Engine-scoped exactly-once** | State and writes to engine-supported sinks remain transactionally consistent | Strictly scoped; external HTTP API side effects are not automatically covered |
| **Effectively-once on business state** | Each logical event produces at most one durable business effect | Requires stable key, ledger, atomic commit, idempotent downstream, and replay policy |

**Do not confuse single message delivery with single business effect.** A product can enforce broker-level transactions yet still charge a payment HTTP API twice if the API lacks an idempotency key.

### 1.4. Deduplication Does Not Replace Other Quality Dimensions

- **Uniqueness:** one logical event is not applied multiple times.
- **Completeness:** did every expected event arrive and get processed? Dropping duplicates never finds events that never arrived.
- **Validity:** is `event_id` schema-valid, amount in domain, and state transition legal?
- **Accuracy:** does event content match real business truth? Even exact duplicates can carry wrong amounts.
- **Consistency:** are ordering, versions, currencies, and states aligned across systems?
- **Timeliness:** do `event_at → received_at → processed_at` and backfill/replay lag meet SLAs?

Counting raw messages and seeing totals jump after a replay does not mean **real orders increased**. Deduplicating raw messages and looking only at ACCEPTED counts still requires an **expected-event manifest/ledger** to detect missing events.

## 2. Choosing a Semantically Sound Deduplication Key

### 2.1. Recommended Key

For multi-source/multi-tenant systems, an example contract:

~~~text
logical_event_key =
    (source_system, tenant_id, event_id)

Example:
    (PAYMENT, T1, EVT-101)
~~~

Key fields must carry stable semantics:

- **`source_system`** separates the identifier namespace of each issuer.
- **`tenant_id`** prevents `event_id` collisions across tenants.
- **`event_id`** is guaranteed by the source to be **stable across redeliveries and replays**.
- If `event_id` is only unique per aggregate or per stream partition, include the **actual scope guaranteed by the source**, rather than arbitrarily truncating or fabricating keys.
- If `event_type` is part of the official namespace, include it per contract; never add volatile fields that turn redeliveries into new keys.

**`event_version` is not part of the key by default**: in some systems `event_id` identifies an immutable record and version tracks the business entity; in others `revision_id` defines a new event identity. State the source contract explicitly. This lesson uses immutable `event_id`s; valid corrections emit a **new `event_id`**.

### 2.2. Keys That Commonly Cause Bugs

| Naive Choice | Why It Is Dangerous |
|---|---|
| **`order_id`** | One order can legitimately have multiple distinct events |
| **`amount/currency`** | Two separate transactions can share the exact same amount |
| **`received_at/ingested_at`** | Every redelivery gets a new receipt timestamp |
| **`delivery_attempt_id`** | Changes on each redelivery attempt |
| **Standalone Kafka offset** | Meaningful only within topic+partition; changes on republish |
| **Payload hash alone** | Two distinct logical events can have identical business payloads |
| **Standalone `event_at`** | Multiple events can occur at the exact same timestamp |
| **Consumer-generated UUID** | Generates a new key on every receipt, breaking dedup |
| **`(event_id, received_at)`** | Accidentally turns every redelivery into a brand new event |

Offsets, partitions, and delivery IDs remain valuable for **transport tracing, checkpoints, and diagnostics**; they are not default cross-replay logical event keys.

### 2.3. Checking Payload Equality When Keys Collide

When an existing key is encountered:

- **Canonical business payload matches the first accepted record:** **DUPLICATE_REDELIVERY**, skip reapplying business side effects.
- **Business payload differs under the same key:** **CONFLICT_SAME_EVENT_ID**, preserve raw/evidence, block automated side effects, open an incident.
- **Idempotency ledger unreachable:** **UNKNOWN_DEPENDENCY**, retry/hold; never assume "not seen yet, proceed."
- **Same `order_id` with a different `event_id`:** do not treat as duplicate; apply state-machine/version rules for proper update semantics.

A payload conflict can result from source **ID reuse**, serialization bugs, or a correction sent **outside protocol**. Never apply "last write wins" by receipt time to overwrite an amount if the contract mandates immutable `event_id`s.

### 2.4. Byte Equality, Canonical Equality, and Schema Evolution

Two envelopes can differ in **`trace_id`, broker offset, `delivery_attempt`, `received_at`, or retry count** even when the logical event is unchanged. Thus duplicate comparison should not hash the raw envelope when transport metadata varies.

Conversely, overly aggressive canonicalization can hide conflicts: stripping an important business field such as currency, `event_type`, or version makes two differing payloads appear equal.

A proper policy explicitly enumerates **immutable business fields**:

~~~text
Canonical logical payload (example):
    order_id
    event_type
    order_version
    amount + currency
    event_at/source_occurred_at

Excluded from canonical payload:
    received_at
    transport_offset
    delivery_attempt_id
    trace_id (if transport metadata)

Still retain all excluded metadata in raw/audit logs.
~~~

You may compute a **cryptographic digest** over the serialized canonical payload, provided:
- Deterministic serialization, stable field order, and uniform encoding.
- Explicit decimal/currency/timezone/null/Unicode rules.
- Recorded **`hash_algorithm + canonical_schema_version`**.
- On hash mismatch, **compare or preserve originals for investigation** rather than blindly trusting digests.
- Never alter canonicalization between runs without recording policy/version and a migration plan.

## 3. Where Should Deduplication Happen?

### 3.1. Three Layers With Distinct Responsibilities

| Layer | Role | What Not to Assume |
|---|---|---|
| **Broker / transport** | Can provide per-partition ordering, offset checkpoints/ACKs, or scoped producer idempotency | Does not automatically deduplicate downstream DB/API side effects |
| **Stream processor** | Dedup state, windowing, watermarks, out-of-order handling, checkpoints | Cannot guarantee uniqueness forever if state TTL expires |
| **Durable business store / inbox** | Unique logical event keys and transactional business effects | Still must handle source conflicts, replays, and external side effects |

Critical systems pair **in-stream state/caches for load reduction** with a **durable uniqueness ledger at the side-effect boundary**. Caches improve speed, but an expiring cache TTL is no proof an event from two months ago was never processed.

### 3.2. Deduplicate at Raw Ingestion or at Business Projection?

The **raw delivery log** may store multiple deliveries of the same `event_id` for provenance, auditing, retry tracking, and forensics. Physically deleting raw duplicates is unnecessary.

**Logical accepted events** require unique keys and exactly one durable processing outcome.

**Business projections** (e.g., revenue, order status, daily order totals) must reflect **each valid logical event once** according to state-transition semantics.

~~~text
Raw deliveries:       12 rows
Logical event inbox:   8 accepted keys
Duplicate evidence:    3 payload-identical redeliveries
Conflict evidence:     1 duplicate ID, differing payload
Published projection:  blocked if conflict unresolved per policy
~~~

**Do not strip duplicate raw rows from audit logs just to claim 100% uniqueness.** Raw rows count deliveries; accepted events count logical events.

### 3.3. When to Block a Partition or the Entire Stream?

- **Exact duplicate with stable key and durable ledger:** skip side effect and continue; raise metrics/alerts if rate spikes.
- **Conflict on same `event_id`, differing payload:** quarantine key and block affected partition/batch/projection per policy.
- **Ledger/transaction unavailable:** impossible to confirm prior processing; fail closed / retry.
- **Mass ID namespace corruption post-deploy:** trip circuit breaker; inspect schemas and source ID generation.
- **Out-of-order business state update:** retain pending/version reconciliation; do not classify as duplicate.
- **Manifest missing source events:** raise a separate completeness failure; do not let dedup mask gaps.

Single-key faults may be quarantined to keep analytics moving, yet **data products requiring full reconciliation** must still **block publication** while material conflicts remain unresolved.

## 4. Sample Dataset: 12 Deliveries for 8 Logical Events

### 4.1. Source Contract and Measurement Scope

Assume source **PAYMENT** serves tenant **T1**, emitting **ORDER_PAID** events. Each event carries:
- **`source_system, tenant_id, event_id`**: logical event key.
- **`order_id`**: business entity identifier, never a substitute for `event_id`.
- **`order_version`**: order state version in payload, never used to turn redeliveries into new keys.
- **`event_type, amount_usd, currency_code, event_at`**: immutable business contents of an `event_id`.
- **`received_at, arrival_no`**: transport metadata, excluded from canonical payload.
- **Source manifest** expects eight logical events whose PAID total is **555 USD**.
- **Source is FINAL** at fixture reconciliation time. One unresolved conflict triggers **HOLD publication**.

The dataset grain is **ORDER_PAID events**, one per order. Real systems may emit multiple lifecycle events per order, requiring a state machine and revenue rules so event counts are never mistaken for paid order counts.

### 4.2. Eight Source Logical Events

| `event_id` | `order_id` | `version` | `amount_usd` | `event_at` (UTC) |
|---|---|---:|---:|---|
| EVT-101 | O101 | 1 | 100.00 | 2026-11-15 02:00 |
| EVT-102 | O102 | 1 | 50.00 | 2026-11-15 02:01 |
| EVT-103 | O103 | 1 | 75.00 | 2026-11-15 02:02 |
| EVT-104 | O104 | 1 | 120.00 | 2026-11-15 02:03 |
| EVT-105 | O105 | 1 | 40.00 | 2026-11-15 02:04 |
| EVT-106 | O106 | 1 | 80.00 | 2026-11-15 02:05 |
| EVT-107 | O107 | 1 | 60.00 | 2026-11-15 02:06 |
| EVT-108 | O108 | 1 | 30.00 | 2026-11-15 02:07 |
| **Total** | 8 orders | | **555.00** | |

\[
100+50+75+120+40+80+60+30=\mathbf{555\ USD}
\]

All records use USD and `event_type=ORDER_PAID`. 02:00 UTC equals 09:00 `Asia/Ho_Chi_Minh`; always store timezone-aware timestamps so event IDs or daily boundaries are not shifted by wrong local dates.

### 4.3. Twelve Consumer Deliveries

| `arrival_no` | `event_id` | `amount` | `received_at` (UTC) | Meaning |
|---:|---|---:|---|---|
| **1** | EVT-101 | 100 | 11-15 02:00:05 | First seen |
| **2** | EVT-102 | 50 | 11-15 02:01:05 | First seen |
| **3** | EVT-103 | 75 | 11-15 02:02:05 | First seen |
| **4** | EVT-104 | 120 | 11-15 02:03:05 | First seen |
| **5** | EVT-105 | 40 | 11-15 02:04:05 | First seen |
| **6** | EVT-106 | 80 | 11-15 02:05:05 | First seen |
| **7** | EVT-107 | 60 | 11-15 02:06:05 | First seen |
| **8** | EVT-108 | 30 | 11-15 02:07:05 | First seen |
| **9** | EVT-103 | 75 | 11-15 03:00:00 | **Exact redelivery** |
| **10** | EVT-101 | 100 | 11-15 04:00:00 | **Exact redelivery** |
| **11** | EVT-106 | 80 | 11-17 03:00:00 | **Replay after >48 hours** |
| **12** | EVT-104 | **999** | 11-17 04:00:00 | **Same-ID conflict** |

In arrivals 9–11, every **canonical business payload** field matches the first delivery; only receipt metadata differs. Arrival 12 **keeps the same `event_id` EVT-104, `order_id`, `event_type`, `version`, and `event_at`**, yet changes the amount from 120 to 999 USD. This is **CONFLICT_SAME_EVENT_ID**, not a valid correction under the example's source contract.

Intentional edge cases:
- **Arrival 11** arrives more than two days after the original. If a cache retains dedup keys for only **24 hours**, this replay would mistakenly be accepted as a brand new event.
- **Arrival 12** must neither be treated as an exact duplicate nor overwrite 120 with 999 under a last-write-wins strategy.
- Receipt time can lag far behind event time; **never replace `event_at` with `received_at`** to alter reporting periods.
- Never use amount, `order_id`, or receipt time as the dedup key.

### 4.4. Classification Rules

~~~text
For each valid delivery with key=(source, tenant, event_id):

If key is not yet in durable idempotency ledger:
    ACCEPT_FIRST
    Persist canonical payload and business effect within transaction.

If key exists and canonical payload matches:
    DUPLICATE_REDELIVERY
    Skip repeating business effect; record duplicate attempt.

If key exists and canonical payload differs:
    CONFLICT_SAME_EVENT_ID
    Do not overwrite silently; quarantine, alert, and HOLD per policy.

If ledger/transaction is unavailable:
    UNKNOWN_DEPENDENCY
    Retry/hold; never assume the key has not been processed.
~~~

This fixture assumes all deliveries have valid `event_id`, schema, and currency. Production must **validate keys, payloads, and tenant/source contracts prior to admission**, preventing NULL keys, blank `event_id`s, or malformed payloads from polluting the ledger.

### 4.5. Expected Outcome Summary

| Verdict | Arrivals | Count | Meaning |
|---|---|---:|---|
| **ACCEPT_FIRST** | 1–8 | **8** | First eight logical events |
| **DUPLICATE_REDELIVERY** | 9, 10, 11 | **3** | Payload-identical redeliveries |
| **CONFLICT_SAME_EVENT_ID** | 12 | **1** | Same ID with altered amount |
| **UNKNOWN_DEPENDENCY** | — | **0** | Ledger assumed healthy |
| **Total deliveries** | 1–12 | **12** | Every delivery accounted for |

\[
12=8+3+1
\]

Metrics with explicit denominators:

\[
\text{Exact duplicate delivery rate}
=\frac{3}{12}=\mathbf{25.00\%}
\]

\[
\text{Conflict delivery rate}
=\frac{1}{12}=\mathbf{8.33\%}
\]

\[
\text{Not-first delivery rate}
=\frac{3+1}{12}=\mathbf{33.33\%}
\]

\[
\text{Accepted logical event coverage}
=\frac{8}{8}=\mathbf{100\%}
\]

**8/8** coverage comes from an **independent** source manifest and only confirms all eight logical IDs were observed in the fixture; it does not prove conflicts are resolved or data is ready for publication.

### 4.6. Why Naive Raw SUM Is Inflated

If a pipeline sums all **12 deliveries** into paid revenue:

~~~text
First eight logical events      555 USD
Exact duplicate EVT-103          75 USD
Exact duplicate EVT-101         100 USD
Late replay EVT-106              80 USD
Conflicting duplicate EVT-104   999 USD
----------------------------------------
Naive delivery sum             1809 USD

Correct first-accepted sum      555 USD
Naive inflation                1254 USD
~~~

\[
1809-555=\mathbf{1254\ USD}
\]

**Duplicate volume** is strictly **3 deliveries**, and conflict volume is **1 delivery**. Never fold conflicts into "successfully deduplicated" just to polish metrics, because an unresolved source inconsistency remains.

### 4.7. Batch/Publication Gate in the Lesson

Output contract requires:
- Source manifest is FINAL with exactly eight logical event IDs and 555 USD.
- Accepted keys have no multiplied side effects.
- Every same-`event_id` conflict has an evidenced resolution.
- Finalized projection does not pull amounts from conflicting deliveries.
- Audits exist for duplicates/replays and transactions guard side effects.

~~~text
SOURCE_MANIFEST_MATCH       PASS (8/8 keys, 555 USD)
ACCEPTED_EVENT_UNIQUENESS  PASS (8 unique keys)
EXACT_REDELIVERIES         3, skipped business side effects
CONFLICTING_DELIVERIES     1 (EVT-104)
BATCH_GATE                 HOLD_CONFLICT_IDENTITY
PUBLICATION                BLOCKED
CLEAN_CANDIDATE            8 logical events, 555 USD
~~~

**The eight clean candidates sit in staging.** If the data product publishes **batch-reconciled** totals, do not release a snapshot while an uninvestigated conflict exists. A pipeline may **quarantine only the conflicting key** and keep processing independent partitions, yet that **does not authorize releasing an unflagged whole-batch report**.

## 5. Distinguishing Redeliveries From Corrections and Updates

### 5.1. A New Event for the Same Order Is Not Necessarily a Duplicate

Suppose after EVT-104 (`ORDER_PAID`, O104, v1, 120 USD) is confirmed, the business system emits a **new** event:

~~~text
event_id = EVT-109
order_id = O104
event_type = ORDER_AMOUNT_CORRECTED
order_version = 2
new_amount_usd = 125
reason = adjustment approved by source
~~~

Event EVT-109 carries a **new `event_id`**, so it is **not a redelivery of EVT-104**. Consumers must apply correction semantics to update the projection from **120 → 125**, rather than adding another 125 as separate revenue.

If a source correction uses the **same event ID + revision number**, policy must explicitly define revision identity—e.g., `(event_id, immutable revision_id)`—and prevent broker redeliveries from altering it. This lesson uses immutable `event_id`s for clean verification.

### 5.2. State Versions and Out-of-Order Deliveries

Suppose a consumer receives order version 2 before version 1. That can be **out-of-order**, not a duplicate. Depending on the contract, options include:

- Apply only when **`version > current_version`**, checking gaps and lineage.
- Hold events missing predecessors in a **pending/reorder buffer**.
- Use per-aggregate/per-partition sequencing when guaranteed by the source.
- If receiving a **lower** version already proven applied, skip projection mutation while preserving audit.
- If a newer version arrives under an old `event_id` with a conflicting payload, follow the **conflict protocol** rather than treating it as an update.

**Deduplication alone does not solve ordering.** You can process every logical event exactly once yet corrupt final state if updates apply in the wrong business order.

### 5.3. CDC Replays, Snapshots, and Tombstones

For Change Data Capture:

- A **snapshot row** captures current state rather than an incremental update event; never add both into the same event-count metric.
- CDC records can use **source commit position + transaction ID + row ordinal** to identify **a single mutation**, provided the connector/source preserves that identity stably across backfills.
- A valid **DELETE/tombstone** is a business state change; never filter it out merely because its value payload is empty.
- Resetting a connector and republishing can shift transport offsets, breaking dedup keyed on new topic offsets.
- When initial snapshots overlap live streams, enforce **snapshot boundary/LSN/version reconciliation** so changes are not applied twice.
- You may need **per-entity last-applied version** alongside the **inbox `event_id` ledger**.

Saying "deduplicate CDC by source primary key" holds only when keeping **current entity state**, not for systems retaining **full update history**.

## 6. TTL, Watermarks, and Inspection Horizons

### 6.1. Dedup-State TTL Is Not Allowed Event Lateness

A stream processor may expire state keys after a **time-to-live** to bound memory. However, ask:

- What is the longest historical replay window?
- How many days later can consumers or brokers redeliver?
- How many months later might operators replay a DLQ?
- Can batch backfills re-read old archives?
- How far back can a data product restate the past?
- Does a durable DB inbox/unique constraint preserve older identities?

If TTL is **24 hours** and arrival 11 arrives **over 48 hours later**, an in-memory cache forgets EVT-106 and accepts it again. Financial reporting needs a **durable idempotency ledger** sized to business retention policy, never relying on RAM TTL as the sole correctness fence.

### 6.2. Watermarks and Allowed Lateness Serve Different Roles

- **Event time:** business occurrence timestamp; determines reporting windows.
- **Received time:** when broker/consumer saw the delivery; tracks ingest lag and retries.
- **Processing time:** when consumer executes; measures throughput/latency.
- **Watermark:** processor event-time progress policy; determines window closing readiness.
- **Allowed lateness:** policy for events arriving after watermark progression—routing to side output, correction, or drop per contract.
- **Dedup retention:** how long seen identities are remembered to block reapplication; does not automatically equal allowed lateness.

An event whose **`event_at` is last month** replayed this month remains the **same logical event** if its key matches; never treat it as a brand new event merely because last month's event-time window closed.

### 6.3. Window by Event Time, Not `received_at`

An event redelivered today may belong to last week's revenue window. Grouping by `received_at` lets a redelivery inflate this week's numbers, causing **drift and phantom revenue**.

Deduplicate before computing business projections, retain original `event_at`, and publish corrections/backfills to prior periods only under a **revision policy**. Never erase timeliness traces showing the data arrived late.

### 6.4. Preventing Out-of-Retention Replays From Corrupting Correctness

Safeguards:

1. Retain the durable key ledger across the required replay protection horizon.
2. If forced to purge by retention, require **idempotent recompute from snapshot** or long-term destination unique constraints.
3. Tag replays in isolated namespaces/batches with `run_id`, while **preserving original logical event keys** to block double business effects.
4. Never inject `replay_run_id` into the logical event dedup key unless building a strictly isolated output that will not merge back into live state.
5. Test idempotency across **broker retries, service restarts, long-term archive replays, and operator DLQ replays**.
6. If dedup coverage cannot be verified after ledger purge, return **UNKNOWN_REPLAY_HISTORY** instead of assuming old keys are new and mutating finalized reports.

## 7. PostgreSQL: Auditing Deliveries and Identifying True Duplicates

This section uses **PostgreSQL** temporary tables/views so the example reproduces cleanly without touching production data. Queries in Sections 7.1–7.9 run sequentially in a single session. The contract guarantees stable `event_id` per **`source_system + tenant_id`**, with deterministic `arrival_no` solely to replay the fixture.

### 7.1. Loading 12 Parsed Deliveries

~~~sql
CREATE TEMP TABLE dq_stream_deliveries (
    arrival_no integer PRIMARY KEY,
    scope_id text NOT NULL,
    source_system text NOT NULL,
    tenant_id text NOT NULL,
    event_id text NOT NULL,
    order_id text NOT NULL,
    event_type text NOT NULL,
    order_version integer NOT NULL CHECK (order_version > 0),
    amount_usd numeric(12,2) NOT NULL CHECK (amount_usd >= 0),
    currency_code text NOT NULL,
    event_at timestamptz NOT NULL,
    received_at timestamptz NOT NULL
);

INSERT INTO dq_stream_deliveries
(arrival_no, scope_id, source_system, tenant_id,
 event_id, order_id, event_type, order_version,
 amount_usd, currency_code, event_at, received_at)
VALUES
(1,'SCOPE-A','PAYMENT','T1','EVT-101','O101','ORDER_PAID',1,
 100.00,'USD','2026-11-15 02:00:00+00','2026-11-15 02:00:05+00'),
(2,'SCOPE-A','PAYMENT','T1','EVT-102','O102','ORDER_PAID',1,
  50.00,'USD','2026-11-15 02:01:00+00','2026-11-15 02:01:05+00'),
(3,'SCOPE-A','PAYMENT','T1','EVT-103','O103','ORDER_PAID',1,
  75.00,'USD','2026-11-15 02:02:00+00','2026-11-15 02:02:05+00'),
(4,'SCOPE-A','PAYMENT','T1','EVT-104','O104','ORDER_PAID',1,
 120.00,'USD','2026-11-15 02:03:00+00','2026-11-15 02:03:05+00'),
(5,'SCOPE-A','PAYMENT','T1','EVT-105','O105','ORDER_PAID',1,
  40.00,'USD','2026-11-15 02:04:00+00','2026-11-15 02:04:05+00'),
(6,'SCOPE-A','PAYMENT','T1','EVT-106','O106','ORDER_PAID',1,
  80.00,'USD','2026-11-15 02:05:00+00','2026-11-15 02:05:05+00'),
(7,'SCOPE-A','PAYMENT','T1','EVT-107','O107','ORDER_PAID',1,
  60.00,'USD','2026-11-15 02:06:00+00','2026-11-15 02:06:05+00'),
(8,'SCOPE-A','PAYMENT','T1','EVT-108','O108','ORDER_PAID',1,
  30.00,'USD','2026-11-15 02:07:00+00','2026-11-15 02:07:05+00'),

-- Exact redelivery: immutable payload unchanged.
(9,'SCOPE-A','PAYMENT','T1','EVT-103','O103','ORDER_PAID',1,
  75.00,'USD','2026-11-15 02:02:00+00','2026-11-15 03:00:00+00'),
(10,'SCOPE-A','PAYMENT','T1','EVT-101','O101','ORDER_PAID',1,
 100.00,'USD','2026-11-15 02:00:00+00','2026-11-15 04:00:00+00'),
-- Replay >48 hours later, exceeding a 24h cache TTL.
(11,'SCOPE-A','PAYMENT','T1','EVT-106','O106','ORDER_PAID',1,
  80.00,'USD','2026-11-15 02:05:00+00','2026-11-17 03:00:00+00'),
-- Same event_id EVT-104 with amount 999 instead of 120.
(12,'SCOPE-A','PAYMENT','T1','EVT-104','O104','ORDER_PAID',1,
 999.00,'USD','2026-11-15 02:03:00+00','2026-11-17 04:00:00+00');
~~~

**`arrival_no`** only fixes ordering in the fixture. Across distributed consumers/partitions, no synthetic global sequence replaces transactions, unique constraints, and source semantics.

**`SCOPE-A`** spans evaluation receipts across November 15 and 17, without meaning all 12 deliveries share one event-time day. It is not part of the logical key.

### 7.2. Profiling Keys and Delivery Attempt Counts

~~~sql
SELECT
    source_system,
    tenant_id,
    event_id,
    count(*) AS delivery_attempts,
    min(arrival_no) AS first_arrival,
    min(received_at) AS first_received_at,
    max(received_at) AS last_received_at
FROM dq_stream_deliveries
GROUP BY source_system, tenant_id, event_id
ORDER BY event_id;
~~~

Expect 8 keys: EVT-101, EVT-103, EVT-104, and EVT-106 each have **2 deliveries**; the other four have one. However, **`count=2` alone cannot separate exact redeliveries from payload conflicts**.

~~~sql
SELECT
    count(*) AS delivery_rows,
    count(DISTINCT (
        source_system, tenant_id, event_id
    )) AS distinct_logical_keys,
    sum(amount_usd) AS naive_delivery_amount
FROM dq_stream_deliveries;
~~~

Expected:

~~~text
delivery_rows=12
distinct_logical_keys=8
naive_delivery_amount=1809.00
~~~

**Never collapse rows sharing a key with DISTINCT and assume safe deduplication.** Verify payload equality against the accepted original; flag conflicts whenever payloads differ.

### 7.3. Identifying First Deliveries in the Fixture

~~~sql
CREATE TEMP VIEW dq_first_deliveries AS
SELECT DISTINCT ON (
    source_system, tenant_id, event_id
)
    arrival_no AS first_arrival_no,
    scope_id,
    source_system,
    tenant_id,
    event_id,
    order_id,
    event_type,
    order_version,
    amount_usd,
    currency_code,
    event_at,
    received_at AS first_received_at
FROM dq_stream_deliveries
ORDER BY
    source_system,
    tenant_id,
    event_id,
    arrival_no;
~~~

**`DISTINCT ON` here merely builds the reference first delivery for auditing**, without deleting the remaining 4 deliveries and without providing race-free concurrency across live consumers. Production requires unique keys and transactions.

### 7.4. Classifying All Deliveries Including Conflicts

~~~sql
CREATE TEMP VIEW dq_delivery_audit AS
SELECT
    r.scope_id,
    r.arrival_no,
    r.source_system,
    r.tenant_id,
    r.event_id,
    r.order_id,
    r.amount_usd,
    r.event_at,
    r.received_at,
    f.first_arrival_no,
    f.amount_usd AS first_amount_usd,
    CASE
        WHEN r.arrival_no = f.first_arrival_no
            THEN 'ACCEPT_FIRST'
        WHEN ROW(
            r.order_id,
            r.event_type,
            r.order_version,
            r.amount_usd,
            r.currency_code,
            r.event_at
        ) IS NOT DISTINCT FROM ROW(
            f.order_id,
            f.event_type,
            f.order_version,
            f.amount_usd,
            f.currency_code,
            f.event_at
        )
            THEN 'DUPLICATE_REDELIVERY'
        ELSE 'CONFLICT_SAME_EVENT_ID'
    END AS delivery_verdict
FROM dq_stream_deliveries AS r
JOIN dq_first_deliveries AS f
  ON f.source_system = r.source_system
 AND f.tenant_id = r.tenant_id
 AND f.event_id = r.event_id;
~~~

**`ROW ... IS NOT DISTINCT FROM ROW ...`** compares every field including NULL semantics. The fixture enforces NOT NULL business fields; production should still validate beforehand so incomplete payloads never pollute the ledger.

**`received_at` must be excluded from payload comparison** because it naturally changes across deliveries. Amount 999 in arrival 12 differs from 120, yielding **CONFLICT_SAME_EVENT_ID**.

~~~sql
SELECT
    arrival_no,
    event_id,
    amount_usd,
    first_arrival_no,
    first_amount_usd,
    delivery_verdict
FROM dq_delivery_audit
ORDER BY arrival_no;
~~~

Key output:

~~~text
1..8:   ACCEPT_FIRST
9:      EVT-103 75.00  -> DUPLICATE_REDELIVERY
10:     EVT-101 100.00 -> DUPLICATE_REDELIVERY
11:     EVT-106 80.00  -> DUPLICATE_REDELIVERY
12:     EVT-104 999.00 -> CONFLICT_SAME_EVENT_ID
~~~

### 7.5. Aggregating Results and Denominator-Accurate Rates

~~~sql
SELECT
    scope_id,
    count(*) AS deliveries,
    count(*) FILTER (
        WHERE delivery_verdict = 'ACCEPT_FIRST'
    ) AS first_accepted,
    count(*) FILTER (
        WHERE delivery_verdict = 'DUPLICATE_REDELIVERY'
    ) AS exact_redeliveries,
    count(*) FILTER (
        WHERE delivery_verdict = 'CONFLICT_SAME_EVENT_ID'
    ) AS conflicting_deliveries,
    sum(amount_usd) AS naive_all_deliveries_amount,
    sum(amount_usd) FILTER (
        WHERE delivery_verdict = 'ACCEPT_FIRST'
    ) AS first_accepted_amount,
    sum(amount_usd) FILTER (
        WHERE delivery_verdict = 'DUPLICATE_REDELIVERY'
    ) AS duplicate_delivery_amount,
    sum(amount_usd) FILTER (
        WHERE delivery_verdict = 'CONFLICT_SAME_EVENT_ID'
    ) AS conflicting_delivery_amount,
    round(
        100.0 * count(*) FILTER (
            WHERE delivery_verdict = 'DUPLICATE_REDELIVERY'
        ) / nullif(count(*), 0), 2
    ) AS exact_redelivery_pct,
    round(
        100.0 * count(*) FILTER (
            WHERE delivery_verdict = 'CONFLICT_SAME_EVENT_ID'
        ) / nullif(count(*), 0), 2
    ) AS conflict_pct
FROM dq_delivery_audit
GROUP BY scope_id;
~~~

Output:

~~~text
deliveries                 = 12
first_accepted             = 8
exact_redeliveries         = 3
conflicting_deliveries     = 1
naive_all_deliveries_amount= 1809.00
first_accepted_amount      = 555.00
duplicate_delivery_amount  = 255.00
conflicting_delivery_amount= 999.00
exact_redelivery_pct       = 25.00
conflict_pct               = 8.33
~~~

Invariant check:

\[
12=8+3+1;\qquad
1809=555+255+999
\]

For **finalized output reporting**, 555 USD is the **correct first-delivery candidate**, yet because an unresolved conflict remains, the publication gate can still block the entire scope.

### 7.6. Reconciling Against the Expected Logical Events List

A manifest containing only a count of 8 can be fooled if **one ID is missing and an unexpected ID takes its place**. An independent authoritative list of expected event IDs or reconcilable ledger is needed.

~~~sql
CREATE TEMP TABLE dq_expected_logical_events (
    scope_id text NOT NULL,
    source_system text NOT NULL,
    tenant_id text NOT NULL,
    event_id text NOT NULL,
    PRIMARY KEY (
        source_system, tenant_id, event_id
    )
);

INSERT INTO dq_expected_logical_events VALUES
('SCOPE-A','PAYMENT','T1','EVT-101'),
('SCOPE-A','PAYMENT','T1','EVT-102'),
('SCOPE-A','PAYMENT','T1','EVT-103'),
('SCOPE-A','PAYMENT','T1','EVT-104'),
('SCOPE-A','PAYMENT','T1','EVT-105'),
('SCOPE-A','PAYMENT','T1','EVT-106'),
('SCOPE-A','PAYMENT','T1','EVT-107'),
('SCOPE-A','PAYMENT','T1','EVT-108');
~~~

Find logical events **expected by source yet never received**:

~~~sql
SELECT e.event_id
FROM dq_expected_logical_events AS e
LEFT JOIN dq_first_deliveries AS f
  ON f.source_system = e.source_system
 AND f.tenant_id = e.tenant_id
 AND f.event_id = e.event_id
WHERE f.event_id IS NULL
ORDER BY e.event_id;
~~~

Find logical events **received yet missing from manifest**:

~~~sql
SELECT f.event_id
FROM dq_first_deliveries AS f
LEFT JOIN dq_expected_logical_events AS e
  ON e.source_system = f.source_system
 AND e.tenant_id = f.tenant_id
 AND e.event_id = f.event_id
WHERE e.event_id IS NULL
ORDER BY f.event_id;
~~~

In the fixture, **both queries return 0 rows**. Production may encounter post-cutoff arrivals, cross-scope events, or unclosed manifests; assign `UNKNOWN`/`OUT_OF_SCOPE` per contract rather than dropping rows.

### 7.7. Scope-Level Manifest and Quality Gate

~~~sql
CREATE TEMP TABLE dq_stream_manifest (
    scope_id text PRIMARY KEY,
    expected_unique_events integer NOT NULL
        CHECK (expected_unique_events >= 0),
    expected_amount numeric(14,2) NOT NULL,
    source_final boolean NOT NULL,
    reference_final boolean NOT NULL
);

INSERT INTO dq_stream_manifest VALUES
('SCOPE-A', 8, 555.00, true, true);
~~~

~~~sql
CREATE TEMP VIEW dq_stream_release_gate AS
WITH stats AS (
    SELECT
        scope_id,
        count(*) AS deliveries,
        count(*) FILTER (
            WHERE delivery_verdict = 'ACCEPT_FIRST'
        ) AS first_accepted,
        count(*) FILTER (
            WHERE delivery_verdict = 'DUPLICATE_REDELIVERY'
        ) AS exact_duplicates,
        count(*) FILTER (
            WHERE delivery_verdict = 'CONFLICT_SAME_EVENT_ID'
        ) AS conflicts,
        coalesce(
            sum(amount_usd) FILTER (
                WHERE delivery_verdict = 'ACCEPT_FIRST'
            ), 0
        ) AS accepted_amount
    FROM dq_delivery_audit
    GROUP BY scope_id
)
SELECT
    m.scope_id,
    m.expected_unique_events,
    coalesce(s.deliveries, 0) AS deliveries,
    coalesce(s.first_accepted, 0) AS first_accepted,
    coalesce(s.exact_duplicates, 0) AS exact_duplicates,
    coalesce(s.conflicts, 0) AS conflicts,
    m.expected_amount,
    coalesce(s.accepted_amount, 0) AS accepted_amount,
    CASE
        WHEN m.source_final IS NOT TRUE
          OR m.reference_final IS NOT TRUE
            THEN 'UNKNOWN_SOURCE_NOT_FINAL'
        WHEN coalesce(s.first_accepted, 0)
             <> m.expected_unique_events
          OR coalesce(s.accepted_amount, 0)
             <> m.expected_amount
            THEN 'FAIL_MANIFEST_RECONCILIATION'
        WHEN coalesce(s.conflicts, 0) > 0
            THEN 'HOLD_CONFLICT_IDENTITY'
        ELSE 'PASS_RELEASE'
    END AS batch_verdict
FROM dq_stream_manifest AS m
LEFT JOIN stats AS s
  ON s.scope_id = m.scope_id;
~~~

~~~sql
SELECT
    scope_id,
    expected_unique_events,
    deliveries,
    first_accepted,
    exact_duplicates,
    conflicts,
    expected_amount,
    accepted_amount,
    batch_verdict
FROM dq_stream_release_gate;
~~~

Output:

~~~text
scope_id= SCOPE-A
expected_unique_events=8
deliveries=12
first_accepted=8
exact_duplicates=3
conflicts=1
expected_amount=555.00
accepted_amount=555.00
batch_verdict=HOLD_CONFLICT_IDENTITY
~~~

**Candidate counts and totals match the manifest, yet the batch stays on HOLD due to the same-`event_id` conflict.** This gate prevents 999 USD from silently overwriting state or conflicts from being ignored without review.

**Illustrative scope limit:** this gate evaluates only the listed rules; production adds schemas/versions, source checksums, finalized watermarks, per-partition completeness, amount/currency validity, correction approvals, idempotency ledgers, and rollback plans. When expected ID lists are mandatory, move both anti-joins from Section 7.6 into the **official gate** rather than keeping them manual checks.

### 7.8. Separating Accepted Candidates and Conflicts

~~~sql
CREATE TEMP VIEW dq_accepted_event_candidates AS
SELECT
    scope_id,
    source_system,
    tenant_id,
    event_id,
    order_id,
    amount_usd,
    event_at
FROM dq_delivery_audit
WHERE delivery_verdict = 'ACCEPT_FIRST';

CREATE TEMP VIEW dq_delivery_conflicts AS
SELECT
    scope_id,
    arrival_no,
    source_system,
    tenant_id,
    event_id,
    first_amount_usd,
    amount_usd AS conflicting_amount,
    received_at
FROM dq_delivery_audit
WHERE delivery_verdict = 'CONFLICT_SAME_EVENT_ID';
~~~

There are **8 clean candidates** and **1 conflicting delivery**. These are staging views for validation and investigation, **not cleared for publication**.

Exact duplicates should still be logged in **delivery attempt audits** with `received_at`, transport offsets, retry counts, origins, and trace IDs, without entering revenue totals.

### 7.9. Query Proving Replay Beyond 24 Hours

~~~sql
SELECT
    r.event_id,
    f.first_received_at,
    r.received_at AS replay_received_at,
    r.received_at - f.first_received_at AS elapsed_since_first,
    r.amount_usd
FROM dq_stream_deliveries AS r
JOIN dq_first_deliveries AS f
  ON f.source_system = r.source_system
 AND f.tenant_id = r.tenant_id
 AND f.event_id = r.event_id
WHERE r.arrival_no = 11;
~~~

For EVT-106, `first_received_at` is **11-15 02:05:05 UTC** and `replay_received_at` is **11-17 03:00:00 UTC**—an interval exceeding **48 hours**. A 24-hour dedup cache TTL would have expired and failed to stop this replay without a durable ledger or downstream idempotency.

## 8. Designing an Idempotent Consumer With Durable Transactions

### 8.1. Idempotency Inbox Ledger and Business Effects

In the serving database, the **idempotency ledger (inbox)** requires a **PRIMARY KEY on logical event identity**. Business side effects within the same database should update **inside the same transaction** that claims the key as processed.

Reference PostgreSQL schema:

~~~sql
-- Architectural illustration; not required
-- to run against the temporary tables in Section 7.
CREATE TABLE IF NOT EXISTS example_event_inbox (
    source_system text NOT NULL,
    tenant_id text NOT NULL,
    event_id text NOT NULL,
    order_id text NOT NULL,
    event_type text NOT NULL,
    order_version integer NOT NULL,
    amount_usd numeric(12,2) NOT NULL,
    currency_code text NOT NULL,
    event_at timestamptz NOT NULL,
    canonical_schema_version integer NOT NULL,
    processed_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (source_system, tenant_id, event_id)
);

CREATE TABLE IF NOT EXISTS example_event_business_effect (
    source_system text NOT NULL,
    tenant_id text NOT NULL,
    event_id text NOT NULL,
    order_id text NOT NULL,
    amount_usd numeric(12,2) NOT NULL,
    PRIMARY KEY (source_system, tenant_id, event_id)
);
~~~

Production requires appropriate FKs, source snapshots, partitioning, audits, retention, security, and migrations.

Recording **one logical event** in a single transaction:

~~~sql
BEGIN;

WITH newly_claimed AS (
    INSERT INTO example_event_inbox (
        source_system, tenant_id, event_id,
        order_id, event_type, order_version,
        amount_usd, currency_code, event_at,
        canonical_schema_version
    )
    VALUES (
        'PAYMENT','T1','EVT-101',
        'O101','ORDER_PAID',1,
        100.00,'USD',
        TIMESTAMPTZ '2026-11-15 02:00:00+00',
        1
    )
    ON CONFLICT (source_system, tenant_id, event_id)
        DO NOTHING
    RETURNING
        source_system, tenant_id, event_id,
        order_id, amount_usd
)
INSERT INTO example_event_business_effect (
    source_system, tenant_id, event_id, order_id, amount_usd
)
SELECT
    source_system, tenant_id, event_id, order_id, amount_usd
FROM newly_claimed;

COMMIT;
~~~

On first arrival, **`newly_claimed`** returns one row and writes one business effect. If the key already exists, no second effect is written.

**Important:** This snippet illustrates only the claim path and omits **payload conflict handling**. When `ON CONFLICT DO NOTHING` returns no rows, the consumer must still fetch the stored canonical payload, verify match vs. conflict, and write the proper audit. Never treat every unique-key collision as an exact redelivery.

Never split **SELECT to check if key exists** and **INSERT business effect** across separate transactions without a unique constraint. Concurrent consumers could both read "absent" and double-apply effects. **PK/UNIQUE** must arbitrate races, with proper isolation around conflict inspection too.

### 8.2. Commit Before ACK

~~~mermaid
flowchart TD
    A["Consumer receives event"] --> B["Validate key, schema, and payload"]
    B --> C["Begin DB transaction"]
    C --> D{"Logical event key already claimed?"}
    D -->|No| E["Write inbox + business effect"]
    D -->|Yes| F{"Canonical payload matches?"}
    F -->|Yes| G["Duplicate attempt, skip side effect"]
    F -->|No| H["Conflict audit + quarantine + HOLD"]
    E --> I["COMMIT DB"]
    G --> I
    H --> I
    I --> J["ACK/commit broker offset"]
    J --> K["Continue"]
~~~

If the transaction fails, never ACK as successful. The broker can redeliver, and the ledger/unique constraint prevents duplicate side effects.

For poison messages or conflicts, either **durably quarantine then ACK to advance the offset** or **pause the partition** per contract. Never ACK and drop payloads without keeping raw bytes, reasons, source/version, and retry metadata.

### 8.3. Crash-Point Analysis

| Crash Point | DB Business Effect | Broker May Redeliver? | Required Behavior |
|---|---|---|---|
| Before BEGIN | None | Yes | Process normally |
| Inside transaction, before COMMIT | Rolled back | Yes | Retry cleanly |
| After COMMIT, before ACK | **One effect committed** | Yes | Dedup blocks second effect |
| After ACK | Committed | Possible manual replay later | Ledger still blocks |
| After external API call, before ledger commit | API may already have executed | Yes | External API idempotency / outbox required |

No single ACK ordering alone replaces **transactional idempotency at the point of side effect**.

### 8.4. Outbox for External Side Effects Outside the DB

When a consumer must send email, publish messages, or invoke a payment API:

1. In the **same DB transaction**, persist the inbox processed record and an **outbox command** with a stable idempotency key.
2. The outbox worker may dispatch commands more than once across crashes.
3. The target service must enforce the **idempotency key** and record receipts per contract.
4. The worker marks completion only after reliable confirmation.
5. Track attempt counts, responses, deadlines, and retry/compensation policies.

**An outbox guarantees intent is never lost within the DB transaction**, yet **does not by itself prove an external API executes only once**. When targets lack idempotency support, build reconciliation and compensation.

### 8.5. Durability, Concurrency, and Retention

- Enforce a **unique index/PK** on `source + tenant + event_id`; never rely on in-memory `Map` locks across multiple consumer instances.
- Record processed keys and business effects **atomically in the same transaction**.
- On payload conflicts, preserve both old and new records for investigation; never apply last-write-wins.
- Across partitions or shards, ensure **one consistent arbiter per logical key**.
- When reference/DB is unreachable, return **UNKNOWN_DEPENDENCY** and retry/hold rather than treating events as unseen.
- Size retention to cover the full replay policy, or execute **isolated rebuilds from raw/snapshots** without adding into live tables.
- When old ledgers must be purged and key history is no longer verifiable, **never apply historical replays into finalized reports**; return `UNKNOWN_REPLAY_HISTORY`.
- Minimize personal payload exposure; store minimal keys/fingerprints when appropriate, backed by access controls and audits.

## 9. Java 17: Reproducing the Same Measurements and Policy

The program below uses an **in-memory `Map`** to **demonstrate classification rules**, **not a durable exactly-once implementation**. Restarts wipe the `Map`; production requires DB inbox tables or checkpointed state stores paired with transactional side effects.

### 9.1. Complete Java 17 Code

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public final class StreamRedeliveryDedupInspector {
    enum Verdict {
        ACCEPT_FIRST,
        DUPLICATE_REDELIVERY,
        CONFLICT_SAME_EVENT_ID
    }

    enum Publication {
        PASS_RELEASE,
        FAIL_SOURCE_MANIFEST,
        HOLD_CONFLICT_IDENTITY
    }

    record EventKey(
        String sourceSystem,
        String tenantId,
        String eventId
    ) {}

    record Payload(
        String orderId,
        String eventType,
        int orderVersion,
        BigDecimal amountUsd,
        String currencyCode,
        Instant eventAt
    ) {}

    record Delivery(
        int arrivalNo,
        String scopeId,
        EventKey key,
        Payload payload,
        Instant receivedAt
    ) {}

    record Decision(
        int arrivalNo,
        EventKey key,
        BigDecimal amount,
        Verdict verdict
    ) {}

    static Delivery d(
            int arrival,
            String eventId,
            String orderId,
            String amount,
            String eventAt,
            String receivedAt) {
        return new Delivery(
            arrival,
            "SCOPE-A",
            new EventKey("PAYMENT", "T1", eventId),
            new Payload(
                orderId,
                "ORDER_PAID",
                1,
                new BigDecimal(amount).setScale(
                    2, RoundingMode.UNNECESSARY),
                "USD",
                Instant.parse(eventAt)
            ),
            Instant.parse(receivedAt)
        );
    }

    static void check(boolean condition, String label) {
        if (!condition) {
            throw new AssertionError(label);
        }
    }

    static void assertMoney(
            BigDecimal actual, String expected) {
        if (actual.compareTo(new BigDecimal(expected)) != 0) {
            throw new AssertionError(
                "Expected " + expected + ", got " + actual);
        }
    }

    public static void main(String[] args) {
        List<Delivery> deliveries = List.of(
            d(1, "EVT-101", "O101", "100.00",
                "2026-11-15T02:00:00Z",
                "2026-11-15T02:00:05Z"),
            d(2, "EVT-102", "O102", "50.00",
                "2026-11-15T02:01:00Z",
                "2026-11-15T02:01:05Z"),
            d(3, "EVT-103", "O103", "75.00",
                "2026-11-15T02:02:00Z",
                "2026-11-15T02:02:05Z"),
            d(4, "EVT-104", "O104", "120.00",
                "2026-11-15T02:03:00Z",
                "2026-11-15T02:03:05Z"),
            d(5, "EVT-105", "O105", "40.00",
                "2026-11-15T02:04:00Z",
                "2026-11-15T02:04:05Z"),
            d(6, "EVT-106", "O106", "80.00",
                "2026-11-15T02:05:00Z",
                "2026-11-15T02:05:05Z"),
            d(7, "EVT-107", "O107", "60.00",
                "2026-11-15T02:06:00Z",
                "2026-11-15T02:06:05Z"),
            d(8, "EVT-108", "O108", "30.00",
                "2026-11-15T02:07:00Z",
                "2026-11-15T02:07:05Z"),

            d(9, "EVT-103", "O103", "75.00",
                "2026-11-15T02:02:00Z",
                "2026-11-15T03:00:00Z"),
            d(10, "EVT-101", "O101", "100.00",
                "2026-11-15T02:00:00Z",
                "2026-11-15T04:00:00Z"),
            d(11, "EVT-106", "O106", "80.00",
                "2026-11-15T02:05:00Z",
                "2026-11-17T03:00:00Z"),
            d(12, "EVT-104", "O104", "999.00",
                "2026-11-15T02:03:00Z",
                "2026-11-17T04:00:00Z")
        );

        Map<EventKey, Payload> seen = new HashMap<>();
        Map<Verdict, Integer> counts =
            new EnumMap<>(Verdict.class);
        for (Verdict v : Verdict.values()) {
            counts.put(v, 0);
        }
        List<Decision> audit = new ArrayList<>();

        BigDecimal acceptedAmount = BigDecimal.ZERO;
        BigDecimal naiveDeliveryAmount = BigDecimal.ZERO;
        BigDecimal duplicateAmount = BigDecimal.ZERO;
        BigDecimal conflictAmount = BigDecimal.ZERO;

        for (Delivery delivery : deliveries) {
            check(
                !delivery.receivedAt()
                    .isBefore(delivery.payload().eventAt()),
                "Invalid time order");

            EventKey key = delivery.key();
            Payload candidate = delivery.payload();

            if (key.sourceSystem().isBlank()
                    || key.tenantId().isBlank()
                    || key.eventId().isBlank()
                    || candidate.amountUsd().signum() < 0
                    || !"USD".equals(candidate.currencyCode())) {
                throw new IllegalArgumentException(
                    "Invalid key/value at arrival "
                    + delivery.arrivalNo());
            }

            naiveDeliveryAmount =
                naiveDeliveryAmount.add(candidate.amountUsd());

            Verdict result;
            Payload previous = seen.get(key);
            if (previous == null) {
                seen.put(key, candidate);
                acceptedAmount =
                    acceptedAmount.add(candidate.amountUsd());
                result = Verdict.ACCEPT_FIRST;
            } else if (previous.equals(candidate)) {
                duplicateAmount =
                    duplicateAmount.add(candidate.amountUsd());
                result = Verdict.DUPLICATE_REDELIVERY;
            } else {
                conflictAmount =
                    conflictAmount.add(candidate.amountUsd());
                result = Verdict.CONFLICT_SAME_EVENT_ID;
            }

            counts.merge(result, 1, Integer::sum);
            audit.add(new Decision(
                delivery.arrivalNo(), key,
                candidate.amountUsd(), result));
            System.out.printf(
                "%02d %s %s %s%n",
                delivery.arrivalNo(),
                key.eventId(),
                candidate.amountUsd(),
                result);
        }

        int first = counts.get(Verdict.ACCEPT_FIRST);
        int duplicates =
            counts.get(Verdict.DUPLICATE_REDELIVERY);
        int conflicts =
            counts.get(Verdict.CONFLICT_SAME_EVENT_ID);

        // Simulated manifest from independent source.
        int expectedUniqueEvents = 8;
        BigDecimal expectedAmount =
            new BigDecimal("555.00");

        Publication publication;
        if (first != expectedUniqueEvents
                || acceptedAmount.compareTo(expectedAmount) != 0) {
            publication = Publication.FAIL_SOURCE_MANIFEST;
        } else if (conflicts > 0) {
            publication = Publication.HOLD_CONFLICT_IDENTITY;
        } else {
            publication = Publication.PASS_RELEASE;
        }

        check(audit.size() == 12, "Delivery audit incomplete");
        check(seen.size() == 8, "Logical key count");
        check(first == 8, "First count");
        check(duplicates == 3, "Duplicate count");
        check(conflicts == 1, "Conflict count");
        check(
            first + duplicates + conflicts == deliveries.size(),
            "Missing delivery verdicts");

        assertMoney(acceptedAmount, "555.00");
        assertMoney(duplicateAmount, "255.00");
        assertMoney(conflictAmount, "999.00");
        assertMoney(naiveDeliveryAmount, "1809.00");

        check(
            publication == Publication.HOLD_CONFLICT_IDENTITY,
            "Expected blocked publication");

        Delivery lateReplay = deliveries.get(10);
        Delivery firstE106 = deliveries.get(5);
        Duration elapsed = Duration.between(
            firstE106.receivedAt(),
            lateReplay.receivedAt());
        check(
            elapsed.compareTo(Duration.ofHours(48)) > 0,
            "Replay must be later than 48h");

        System.out.println("DELIVERIES=12");
        System.out.println(
            "FIRST=8 DUPLICATES=3 CONFLICTS=1");
        System.out.println(
            "ACCEPTED_AMOUNT_USD=" + acceptedAmount);
        System.out.println(
            "NAIVE_AMOUNT_USD=" + naiveDeliveryAmount);
        System.out.println("PUBLICATION=" + publication);
    }
}
~~~

### 9.2. Expected Output

~~~text
01 EVT-101 100.00 ACCEPT_FIRST
02 EVT-102 50.00 ACCEPT_FIRST
03 EVT-103 75.00 ACCEPT_FIRST
04 EVT-104 120.00 ACCEPT_FIRST
05 EVT-105 40.00 ACCEPT_FIRST
06 EVT-106 80.00 ACCEPT_FIRST
07 EVT-107 60.00 ACCEPT_FIRST
08 EVT-108 30.00 ACCEPT_FIRST
09 EVT-103 75.00 DUPLICATE_REDELIVERY
10 EVT-101 100.00 DUPLICATE_REDELIVERY
11 EVT-106 80.00 DUPLICATE_REDELIVERY
12 EVT-104 999.00 CONFLICT_SAME_EVENT_ID

DELIVERIES=12
FIRST=8 DUPLICATES=3 CONFLICTS=1
ACCEPTED_AMOUNT_USD=555.00
NAIVE_AMOUNT_USD=1809.00
PUBLICATION=HOLD_CONFLICT_IDENTITY
~~~

### 9.3. Limitations and Production Requirements

- **The `Map` is an educational model only**, losing state on restart; never rely on it for exactly-once promises.
- **Claiming the logical key must be atomic with the business effect**, using PK/UNIQUE constraints and transactions.
- `Payload.equals` checks canonical fields with `BigDecimal` normalized at `scale=2`. Canonical schema updates require versioning and migration.
- Real source validation also checks schemas, required fields, `event_id` namespaces, signatures/checksums, manifests, and currency semantics.
- Never ACK a conflict without durable raw/evidence persistence; advance offsets only under an explicit quarantine or pause policy.
- UTC timestamps and `received_at` are separate from `event_at`. Timeliness, clock skew, and business timezones require dedicated rules.
- Valid corrections require contract-defined identity/versioning; never mutate historical ledger payloads just because a delivery reused an ID.
- Across multiple consumer instances, use contention-safe DB/stream state stores rather than an unlocked shared `Map`.
- External side effects demand outboxes and idempotency at destination systems.
- Arrival 11 proves a 24-hour TTL cannot guard against two-day replays without a long-term ledger.
- Having clean accepted candidates does not grant publication permission while conflicts remain open.

## 10. Monitoring Metrics for Deduplication and Timeliness

### 10.1. Metrics That Must Be Reported Separately

Never lump every non-`ACCEPT_FIRST` delivery into one error bucket. **Exact redeliveries** can be normal broker retry behavior, whereas **same-ID conflicts** are severe source bugs requiring resolution.

| Metric | Numerator / Denominator | Meaning |
|---|---|---|
| **`DELIVERY_ATTEMPTS`** | Total raw deliveries in scope | Actual received transport load |
| **`FIRST_ACCEPTED_COUNT`** | Logical keys validly admitted first time | New logical events |
| **`EXACT_DUPLICATE_DELIVERY_RATE`** | Exact duplicates / deliveries | Payload-identical redelivery frequency |
| **`CONFLICT_DELIVERY_RATE`** | Conflicts / deliveries | Frequency of same ID with altered payload |
| **`NOT_FIRST_DELIVERY_RATE`** | (Exact duplicates + conflicts) / deliveries | Non-new deliveries; must still split both types |
| **`UNIQUE_EVENT_COVERAGE`** | Unique accepted IDs / expected source IDs | Whether all expected logical events arrived |
| **`ACCEPTED_AMOUNT_RECONCILIATION`** | Accepted sum − expected source sum | Monetary gap post-dedup |
| **`BUSINESS_EFFECT_DUPLICATE_COUNT`** | Logical keys with >1 durable side effect | Downstream uniqueness risk |
| **`CONFLICT_QUARANTINE_BACKLOG`** | Unresolved conflicts | Investigation debt |
| **`CONFLICT_AGE_P95`** | P95 age of unresolved conflicts | Resolution SLA |
| **`REDELIVERY_AGE`** | Current `received_at` − `first_seen_at` | Redelivery/replay span |
| **`REDELIVERY_AFTER_TTL_RATE`** | Deliveries past TTL / duplicate deliveries | Exposes forgotten-key exposure |
| **`INBOX_LEDGER_ERROR_RATE`** | Ledger read/write errors / lookup attempts | Control reliability |
| **`SOURCE_FRESHNESS/INGEST_LAG`** | `received_at` − `event_at` | Timeliness, distinct from dedup |
| **`CONSUMER_LAG`** | Broker/consumer progress delta per broker metrics | Processing backlog, not duplicate count |
| **`DLQ_REPLAY_SUCCESS_RATE`** | Verified replays / completed replays | Recovery quality |
| **`PUBLICATION_BLOCK_RATE`** | Scopes/batches HOLD/BLOCKED / expected scopes | Consumer impact |

**A low duplicate input metric does not prove clean output.** A broken ingestion path might drop an event completely, leaving zero duplicates to observe. An independent source manifest/ledger is needed to evaluate completeness.

### 10.2. Example Denominators Must Be Explicit

~~~text
Scope SCOPE-A:
  Expected logical events (source manifest): 8
  Raw deliveries received:                   12
  First accepted keys:                        8
  Exact redeliveries:                          3
  Payload conflicts:                           1
  Unknown dependency:                          0

  Unique accepted coverage:             8/8 = 100.00%
  Exact duplicate delivery rate:       3/12 = 25.00%
  Conflict delivery rate:              1/12 = 8.33%
  Not-first delivery rate:             4/12 = 33.33%

  Naive delivery sum:                  1809.00 USD
  Accepted candidate sum:               555.00 USD
  Expected source sum:                  555.00 USD
  Publication:                          BLOCKED
~~~

**100% coverage** here does not mean every raw delivery was valid or conflict-free. **Publication BLOCKED** does not mean the eight logical events were lost; they remain in accepted-candidate staging.

If expected source count equals **0**, coverage must return **N/A / EMPTY_EXPECTED** per contract and confirm that period legitimately expected zero events, rather than dividing into 100%.

### 10.3. Segmenting to Avoid Masking Anomalies

Slice metrics by:
- `source_system`, `tenant_id`, topic/partition, or stream shard;
- `producer_version`, `schema_version`, `consumer_version`, and deployment;
- `event_type`, currency, region, business effective window;
- `retry_attempt`, `replay_run_id`, DLQ reason, and replay origin;
- cohorts with differing SLAs or retention windows.

An aggregate 2% duplicate rate can hide a single tenant experiencing **90%** replayed events while others are normal. When error rates climb post-deploy, break down by **source, version, and release timestamp**.

### 10.4. Audit Fields Needed to Reproduce a Run

~~~text
evaluation_run_id / metric_id / metric_version
source_system / tenant_id / event_id
source_snapshot_id / expected_manifest_version
canonical_payload_schema_version / fingerprint_algorithm
event_type / entity_id / source_event_version
event_at / received_at / processed_at / as_of
broker/topic/partition/offset / delivery_attempt
first_seen_at / first_processed_at / last_replayed_at
logical_key_status / delivery_verdict / reason_codes
first_payload_reference / conflicting_payload_reference
inbox_tx_id / idempotency_record_version
business_effect_id / outbox_id / downstream_receipt
retry_count / next_retry_at / DLQ incident_id / owner
watermark / finalization_state / TTL_policy_version
batch_gate / publication_state / published_at
revision / supersedes_evaluation_run_id
~~~

Avoid exposing raw PII or payment credentials in dashboards. Retain **secure pointers, access controls, retention bounds, and audit identifiers** sufficient for post-hoc audit within data-minimization rules.

### 10.5. Never Game Rates by Switching Denominators

Common reporting mistakes:

- Using **8 accepted events** as the duplicate-rate denominator and claiming zero duplicates. Correctly use **12 delivery attempts** for redelivery rates.
- Folding conflicts into exact duplicates just because keys collide, hiding source inconsistencies in dashboards.
- Deriving expected source counts solely from received events, hiding completely missing events.
- Treating `raw_delivery_count` as `business_order_count`, inflating apparent revenue.
- Pruning post-TTL messages from logs, hiding late-replay exposure.
- Assigning late-arriving events to receipt day, corrupting timeliness and event-time windows.
- Deleting defective records after correction without keeping revisions, breaking forensic trails.

Attach **numerator, denominator, scope, time window, version, and P/F/UNKNOWN** to every metric.

## 11. Runbook for Spikes in Duplicates, Replays, or Conflicts

### 11.1. Triage Root Cause Before Acting

| Signal | Likely Cause | Primary Owner | First Action |
|---|---|---|---|
| Exact duplicates spike after restart | ACK/offset after commit, stale checkpoint | Consumer/platform | Check idempotency ledger and ACK ordering |
| Duplicates spike after broker failover | Broker redelivery | Messaging platform | Inspect retries, backlog, partitions |
| Same ID with differing payloads | Producer ID reuse, schema/canonical mismatch | Producer/data owner | HOLD key, compare source raw vs. contract |
| Multi-day replay exceeds TTL | Dedup state expired | State/DB owner | Block merge, verify durable ledger |
| Many events missing after dedup | Overly broad key like `order_id`/amount | DQ/data product | Verify legitimate distinct events |
| Source `event_id` changes on retry | ID generated at consumer/envelope instead of source | Producer/integration | Fix identity contract |
| Projection applies updates out of order | Unchecked state versions/gaps | Business consumer | Inspect per-entity versions and ordering |
| DLQ replay generates extra revenue | Missing DB/output idempotency | Platform/finance | Freeze publishing, reconcile ledger |
| Inbox DB timeout | Unknown whether key was processed | DB/platform | `UNKNOWN_DEPENDENCY`, bounded retries |
| Accepted count below manifest | Missing source, validation rejects, or over-dedup | Ingestion/data owner | Check source coverage and reason breakdown |

### 11.2. Handling a Same-`event_id` Conflict

Example: arrival 12 sends EVT-104 with 999 USD while the ledger already holds 120 USD.

1. **Preserve raw data for both deliveries**, including `event_id`, `event_at`, `received_at`, transport provenance, and canonical schema version.
2. **Never overwrite accepted 120 with 999**, never add 999, and never eliminate with `DISTINCT` without evidence.
3. Verify the `event_id` namespace, producer deployments, canonicalization rules, and possible currency/serializer bugs.
4. Reconcile against the **source outbox/transaction ledger**: which event did the source actually commit, and how was the original signed/recorded?
5. If 999 was emitted with a reused ID in error, require the source to send a **contract-compliant correction** or void the erroneous event with audit.
6. Re-evaluate the affected scope and projections under a **new snapshot/rule version**.
7. Once resolved, record **incident verdict, reviewer, `resolved_at`, and reason code**.
8. Release only after all gates pass; if bad data was already published, emit a **revision and notify consumers** rather than silently rewriting history.

Even if a conflict affects only one order, closed financial reporting policies may require **holding the entire period**. Never assume isolating a single key automatically clears the whole batch.

### 11.3. Safe DLQ Replay Operations

Before replaying:
- Define **scope, source snapshot, event ID namespace, replay run ID, retention, and cutoff**.
- Confirm the **durable idempotency key ledger** still covers that history.
- For full pipeline recomputation, prefer building a **new isolated projection version**, comparing checksums/counts/totals, and performing an **atomic swap** rather than mutating live tables.
- Preserve **original `event_at`** alongside replay metadata; never let new `received_at` shift occurrence dates.
- Enforce **rate limits and circuit breakers** during replay so live consumers are not starved.
- Define **rollback/abort conditions** if conflicts, mismatches, or unexpected side effects rise.
- Obtain **owner approval and consumer notification plan** before altering a FINAL period.

After replay, reconcile **expected source IDs, accepted-first IDs, exact duplicates, conflicting IDs, totals, event-time revisions, and downstream receipts**. Never declare a replay successful solely because the queue drained to zero.

### 11.4. Handling a Duplicate Storm

Suppose a broker fault causes hundreds of thousands of redeliveries for 1,000 logical events:

1. Offload lookups with a cache/Bloom filter **strictly as an optimization**, never replacing durable uniqueness checks.
2. Group alerts by **incident/source/partition** instead of paging per delivery.
3. Measure backlog, retry rate, inbox latency, consumer lag, and conflict rate.
4. Verify destination business effects **do not scale with delivery attempts**.
5. Check post-commit ACKs, offset checkpoints, and exponential backoff retry configs.
6. If the DB ledger saturates, trip circuit breakers / buffer safely while preserving zero-loss guarantees.
7. Post-recovery, reconcile manifests and output totals; if duplicates leaked into publications, issue revisions/corrections.

Bloom filters have **false positives**; never rely on one alone to drop a financial logical event, as it could **wrongly discard an unseen event**.

### 11.5. Blocking Publication Differs From Halting All Processing

A scope containing one conflict can:
- Keep ingesting raw attempts, validating unrelated events, and preparing clean candidates.
- Block **conflicting business side effects** and associated FINAL reports.
- Route conflicts to quarantine/DLQ with reason codes and owners.
- Across independent partitions, pause only truly dependent scopes.
- Where a consumer tracks single entities, keys can be isolated; summary reporting still requires a **batch gate**.

This preserves observability and diagnostics without silently leaking conflicting figures to consumers.

## 12. Fault Injection and Regression Testing

### 12.1. Minimum Test Matrix

| Scenario | Behavior to Prove |
|---|---|
| Valid new event | One `ACCEPT_FIRST`, one business effect |
| Redelivery with same key/same canonical payload | `DUPLICATE_REDELIVERY`, no second business effect |
| Redelivery with same key/different amount | `CONFLICT_SAME_EVENT_ID`, quarantine and HOLD |
| Two distinct `event_id`s with identical amount | **Both admitted** if valid; never dedup by amount |
| Same `order_id`, valid different `event_type` | New event retained; state machine applies transition |
| Consumer crash before DB COMMIT | Retry succeeds cleanly, no lost event |
| Consumer crash after COMMIT before ACK | Retry hits ledger, no doubled effect |
| Two concurrent consumers claim same key | Unique constraint arbitrates; exactly one effect |
| DB ledger unavailable | `UNKNOWN_DEPENDENCY`; never treats key as unseen |
| Replay past cache TTL | Durable ledger still prevents reapplication |
| DLQ replay after period FINAL | Revision/manifest reconciliation; no silent overwrite |
| Update v2 arrives before v1 | Not marked duplicate; resolved via version/order policy |
| CDC tombstone | Valid DELETE event not filtered out |
| Producer canonical schema change | Migration/version prevents false conflicts |
| Broker republish shifts offsets | Logical event ID still prevents duplicate side effects |
| Event missing from source manifest | `FAIL/UNKNOWN_COMPLETENESS`; never PASS just from 0 duplicates |

Run these in isolated environments using **deterministic fixtures**, asserting expected counts, amounts, and **post-retry DB state**. Backtest operational as-of behavior against historical source snapshots known at evaluation time rather than leaking future corrections.

### 12.2. Testing SQL and Java Under One Contract

Both hands-on implementations share:
- key = **`source_system, tenant_id, event_id`**;
- canonical fields = **`order_id, event_type, order_version, amount, currency, event_at`**;
- fixture order = **`arrival_no`**;
- **12 deliveries, 8 logical IDs**;
- **8 `ACCEPT_FIRST`, 3 `DUPLICATE_REDELIVERY`, 1 `CONFLICT_SAME_EVENT_ID`**;
- accepted amount **555 USD**, naive raw sum **1,809 USD**;
- conflict yields **`HOLD_CONFLICT_IDENTITY`** regardless of manifest total match;
- arrival 11 **over 48 hours** after EVT-106's first arrival.

Also test: NULL/empty keys, numerically equal amounts at different scales per contract, schema evolution, differing timezone offsets representing the same `Instant`, identical `event_id`s across tenants, source version updates, non-FINAL data, and real concurrency.

**Never compare rounded string/float representations for monetary equality.** Use domain-approved canonical decimals, scales, and rounding policies.

## 13. Scenario Exercises

### Exercise 1 — Logical Event vs. Delivery Attempt

Broker delivers logical event E100 three times because the consumer crashes twice after DB commit yet before ACK. How many logical events and delivery attempts occurred? How many business effects should persist?

### Exercise 2 — Choosing a Dedup Key

A system serves tenants T1 and T2. Both emit `event_id` EVT-500 from source PAYMENT. Do you choose `event_id` alone, `(tenant_id,event_id)`, or `(source_system,tenant_id,event_id)`? Explain the risks of dropping namespace fields.

### Exercise 3 — Does Duplicate `order_id` Always Mean Duplicate Event?

Order O101 emits `ORDER_CREATED`, `ORDER_PAID`, and `ORDER_REFUNDED` with three distinct `event_id`s. Can you deduplicate by `order_id`? What else must be checked for an accurate state projection?

### Exercise 4 — Classifying 12 Deliveries

In the fixture, the first eight arrivals carry eight distinct event IDs; arrivals 9, 10, and 11 match prior deliveries identically, and arrival 12 reuses EVT-104 while changing amount 120 → 999. Count `ACCEPT_FIRST`, `DUPLICATE_REDELIVERY`, and `CONFLICT_SAME_EVENT_ID`.

### Exercise 5 — Computing Redelivery Rates

Given 12 deliveries, 3 exact duplicates, and 1 conflict, calculate exact duplicate rate, conflict rate, and not-first rate. Why must you not label all four repeat arrivals as exact duplicates?

### Exercise 6 — Inflated Revenue Totals

The first eight events sum to 555 USD. Three exact duplicates carry amounts 75, 100, and 80; one conflict carries 999. Compute the naive 12-row sum and total inflation. Why must you not pick 999 as the latest truth just because it arrived later?

### Exercise 7 — Source Manifest Matches Yet Publication Holds

An independent manifest expects eight logical IDs totaling 555 USD. Accepted candidates match completely, yet one same-`event_id` conflict exists. The data product requires audited figures. What should the batch verdict be?

### Exercise 8 — Cache TTL vs. Long Replay

A dedup cache keeps keys for 24 hours, while replay E106 arrives 48 hours 54 minutes after first receipt. Without another idempotency ledger, what could happen? Name two fixes.

### Exercise 9 — ACK and Commit Ordering

A consumer commits to DB then crashes before ACK. The broker redelivers. How do you prevent double-counting revenue? Conversely, what risk arises if it ACKs before DB commit and then crashes?

### Exercise 10 — Two Consumers Competing for the Same Key

Two consumer instances receive EVT-101 concurrently. Both execute `SELECT` and see the key absent. Why does separate-transaction `SELECT` then `INSERT` fail to guarantee idempotency? What atomic boundary is required?

### Exercise 11 — Payload Hash and Schema Changes

A source adds a non-business field to its transport envelope. If the consumer hashes the entire envelope, can a normal redelivery trigger a false conflict? Which fields belong in the canonical payload and which metadata must be excluded?

### Exercise 12 — Two Events Sharing the Same Amount

EVT-301 and EVT-302 both carry 100 USD for different orders. If you deduplicate by amount hash, what data gets lost? Which key should be used?

### Exercise 13 — Valid Correction

After EVT-104 v1 amount 120, the source emits EVT-109 `ORDER_AMOUNT_CORRECTED` v2 amount 125 for the same order. Is this a duplicate? If a data product tracks current order amount, by how much does that order's total change relative to the prior version?

### Exercise 14 — Out-of-Order Updates

A consumer receives order status version 3 before version 2. Distinct event IDs mean both pass `ACCEPT_FIRST`. Why can current state still end up wrong, and what rule is needed alongside dedup?

### Exercise 15 — Exactly-Once With External HTTP APIs

PostgreSQL inbox + business effect run inside one transaction, yet the consumer also invokes an external payment HTTP API outside it. After the API succeeds, the consumer crashes and retries. Are single charges guaranteed? Propose how to reduce risk.

### Exercise 16 — Replay Into Old Event-Time Periods

An event with last week's `event_at` is replayed today. A dashboard uses `GROUP BY received_at`. How does data skew? When should a prior-period revision be emitted?

### Exercise 17 — Lost Events With Zero Duplicates

A producer omits 20 of 100 expected logical events; the 80 delivered events are all unique with zero conflicts. Monitoring only `exact duplicate rate = 0`, can you declare data quality passing? Which metrics/sources are missing?

### Exercise 18 — DLQ Replay Beyond Retention

An operator wants to replay year-old events, yet the inbox table keeps only six months and the current projection already reflects last year. Can those replay messages flow straight into the live consumer? Design a safer approach.

### Exercise 19 — Bloom Filter False Positives

An engineer wants to use a Bloom filter alone to drop events and save DB queries. Why is that dangerous for financial transactions? What role should a Bloom filter play?

### Exercise 20 — Incident Runbook

Design a runbook when `conflict_same_event_id` surges 100× after a deployment. Which evidence must be preserved, who owns triage, what scope should pause, when can publication resume, and how do you reconcile impact with consumers?

### Exercise 21 — Metric Contract Definition

Specify **`STREAM_LOGICAL_EVENT_DEDUP`**: grain, logical key, event time, immutable fields, manifest, outcomes, denominator, retention, P/F/UNKNOWN, SLA, batch gate, owner, and replay policy.

### Answers and Guidance

1. **One logical event, three deliveries, one business effect** when properly idempotent. Brokers may deliver multiple times, never credit revenue multiple times.
2. Choose **`(source_system,tenant_id,event_id)`** when `event_id` is unique within that namespace. Bare `event_id` risks dropping valid events from other tenants or sources.
3. **No.** `order_id` is an entity key, and the three event IDs represent legitimate lifecycle transitions. Use logical-event dedup separately alongside a **state machine / version ordering** for projections.
4. **8 `ACCEPT_FIRST`, 3 `DUPLICATE_REDELIVERY`, 1 `CONFLICT_SAME_EVENT_ID`**. The conflict must be quarantined for investigation.
5. Exact duplicate rate = **3/12 = 25.00%**, conflict = **1/12 ≈ 8.33%**, not-first = **4/12 ≈ 33.33%**. Delivery 12 altered the payload, so it is not an exact duplicate.
6. Naive sum = **555+75+100+80+999 = 1,809 USD**, inflation = **1,254 USD**. `event_id` is immutable; last-write-wins has no contract basis and could alter settled transactions.
7. **`HOLD_CONFLICT_IDENTITY`**, publication BLOCKED. Manifest totals matching does not mean a conflicting delivery is harmless.
8. The expired cache forgets the key and risks **applying the business effect twice**. Fixes: durable ledger/unique constraints with sufficient retention; or **isolated projection rebuild and atomic swap** for historical replays.
9. With COMMIT before ACK, redelivery checks the ledger, **skips writing a second effect**, then ACKs. ACKing before commit risks **permanent event loss on crash**.
10. Both `SELECT`s read "absent." Enforce **PK/UNIQUE constraints, transactions, and atomic key-claim + side effect**, plus safe payload-conflict inspection when a claim collides.
11. Yes. Trace/offset/`received_at` vary across deliveries, so full-envelope hashing causes false conflicts. Compare only contract-defined immutable business fields and log `canonical_schema_version`.
12. Deduplicating by amount risks **dropping valid distinct transactions**. Use a stable source/tenant-scoped logical event key, never monetary values.
13. **No.** EVT-109 has a new logical key; O104's current amount shifts **120 → 125**, a **+5 USD** delta rather than adding another 125.
14. Dedup only bounds each `event_id` to at most once; v2 arriving after v3 can regress state. Enforce **source sequence / entity version** with gap and out-of-order rules.
15. **Not guaranteed.** Use a transactional outbox or equivalent and an **idempotency key on the target API**. If unsupported, implement reconciliation/compensation.
16. `GROUP BY received_at` **artificially inflates this week** while leaving last week short. Keep original `event_at`, deduplicate, and publish a prior-period revision when policy allows corrections.
17. **No.** Zero duplicate rate misses 20 undelivered events. Require **source manifest/ledger**, expected-vs-accepted ID coverage, partition tracking, and freshness.
18. **Do not send directly** into the live projection once keys are purged. Cross-check archive/manifest keys or **rebuild in an isolated snapshot/epoch**, reconcile, and atomic-swap; lacking evidence, return `UNKNOWN_REPLAY_HISTORY`.
19. Bloom filters suffer **false positives** that could mistakenly discard unseen events, breaking completeness. Use only as a **pre-filter hint** backed by an authoritative durable ledger.
20. Freeze impacted releases; preserve raw conflicting payloads, source outbox/ledger, producer+schema versions, canonicalization rules, and audits; assign producer/data owner; roll back if warranted; replay/reconcile before FINAL and notify consumers.
21. Specify **`metric_id/version`, key=`(source,tenant,event_id)`, immutable payload fields, `event_at`/`received_at`, expected source IDs, dedup retention, duplicate/conflict/UNKNOWN rates, manifest and publication gates, owner/SLA, retry/DLQ/replay versions, and run/snapshot/audit references**.

## 14. Pre-Deduplication and Stream Release Checklist

- [ ] Defined **logical event grain**, entity key, source namespace, and stable `event_id`.
- [ ] Avoided using `order_id`, amount, `received_at`, delivery ID, or standalone offsets as dedup keys outside contract guarantees.
- [ ] Distinguished **new event, exact redelivery, conflicting same-ID payload, and legitimate correction**.
- [ ] Defined **canonical immutable business payload**, version, and equality/hashing policy.
- [ ] Kept raw attempts in audit logs rather than hiding them to inflate uniqueness metrics.
- [ ] Deployed a **durable inbox/unique constraint** rather than relying solely on RAM `Map`/cache TTLs.
- [ ] Wrapped **key claim and business effect in one atomic transaction**.
- [ ] ACKs/commits offsets **only after DB commit**, with verified crash/retry behavior.
- [ ] Protected external DB side effects with **outboxes, downstream idempotency, or reconciliation/compensation**.
- [ ] Stopped treating unique-key conflicts as exact duplicates without comparing payloads.
- [ ] Tested **concurrency, retries, service restarts, and broker failovers**.
- [ ] Sized TTL/retention to cover the replay horizon or enabled isolated rebuilds.
- [ ] Tested **replays past 48 hours, past TTL, and after batch FINAL**.
- [ ] Separated **event time, received time, processing time, watermark, and allowed-lateness policies**.
- [ ] Implemented **version ordering/state machines** for updates, corrections, and CDC/tombstones.
- [ ] Paired with an independent expected-event **manifest/ledger**, never inferring expected counts from accepted events.
- [ ] Reported **8/3/1** across distinct verdicts in the fixture rather than lumping everything under duplicates.
- [ ] Verified **accepted amount, naive amount, duplicate side-effect counts, and source reconciliation**.
- [ ] Enforced **PASS/FAIL/UNKNOWN** with explicit numerators/denominators, source maturity, and publication gates.
- [ ] Provided conflict quarantine/DLQs with owners, SLAs, reason codes, and durable raw pointers.
- [ ] Established **idempotent replays, grouped incidents, alerting, and run revisions**.
- [ ] Enforced **atomic publish / scoped hold**, never releasing "clean" data while material conflicts persist.
- [ ] Cross-verified **PostgreSQL and Java 17** logic under matching keys and canonical semantics.
- [ ] Independently assessed **completeness, validity, accuracy, consistency, uniqueness, and timeliness**.

**Conclusion:** Stream deduplication is far more than running `DISTINCT` over received messages. **One logical event can arrive multiple times**, yet must apply business effects **idempotently** at most once; meanwhile **two distinct logical events must never be dropped simply for sharing an entity ID or monetary amount**. By scoping keys cleanly by namespace, separating exact replays from same-ID conflicts, writing inbox records and side effects transactionally, governing TTL/watermarks/corrections, reconciling against manifests, and enforcing batch publication gates, **DATA_QUALITY** teams can recover safely from retries and replays while maintaining trustworthy metrics and audit trails.
