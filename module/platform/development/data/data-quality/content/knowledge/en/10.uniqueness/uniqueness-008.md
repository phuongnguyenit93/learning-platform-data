# Detecting Duplicates from Redelivery, Replay, and Overlapping Backfills

**Chapter:** Uniqueness  
**Module:** `DATA_QUALITY`

A payment event `EVT-7001` appears three times in the *raw* data zone: first sent by the producer, second redelivered by the message broker when the consumer failed to acknowledge in time, and third when operations re-ran a batch. Are these **three payment transactions**? Not necessarily. If all three are merely **the same logical event**, they may be retained for auditing yet must never trigger **three ledger postings or charges**.

Worse still, a backfill pipeline can overlap an already-loaded data range; two receipts with the same ID yet different amounts can signal **the source mutated the event**, **a wrong mapping**, **different record versions**, or a **payload conflict**. `SELECT DISTINCT` can shrink row counts without solving any business problem.

This lesson explains three common duplication mechanisms—**redelivery/retry**, **replay/re-read**, and **overlapping backfill**—along with how to classify, measure, and handle them in the `DATA_QUALITY` module. The focus is **uniqueness**, anchored to **completeness, validity, accuracy, consistency, and timeliness** checks so "zero duplicates" is never mistaken for "completely healthy data."

## Learning Objectives

After completing this lesson, learners can:

1. Distinguish **physical receipts**, **logical events**, **business entities**, and **change versions** before concluding duplication.
2. Recognize duplication mechanisms caused by **at-least-once delivery, re-read offsets/checkpoints, retries, and intersecting backfill windows**.
3. Design identifying keys by namespace, time, and version; separate **identical-content replays** from **same-key conflicts**.
4. Write PostgreSQL SQL to profile duplicate groups, find cross-run duplicates, and detect overlapping load windows.
5. Use Java to build a classifier for new events, replays, and conflicts; explain why single-process memory cannot guarantee idempotency in distributed systems.
6. Compute metrics at the right grain, keeping **missing-key data**, **safe duplicates**, **content conflicts**, and **repeated business effects** separate.
7. Design storage-layer prevention, pipeline monitoring, and evidence-backed idempotent recovery.

## 1. Three Mechanisms That Cause One Event to Appear Multiple Times

| Mechanism | What Happens | Example | Initial Conclusion |
| --- | --- | --- | --- |
| **Redelivery / retry** | Producer or broker **redelivers the same message** due to timeout, lost ACK, or retry. | Consumer wrote data yet failed before ACK; broker redelivers `EVT-7001`. | May be a **valid protocol retry**; check side effects. |
| **Replay / re-read** | Job intentionally or accidentally re-reads a source slice due to offset reset, checkpoint failure, or file/snapshot rerun. | Batch A reads events 100–500; batch A' re-reads 300–500. | May overlap already-processed data; reconcile identities. |
| **Overlapping backfill** | Two load runs or a backfill cover **the same time range, sequence, or IDs**. | Daily job and backfill job both read events on 11/01. | Distinguish **overlapping read ranges** from **actually duplicated records**. |

All three mechanisms can occur together. A backfill job may re-read messages previously redelivered by the broker; the same `event_id` can appear across **multiple runs** and **multiple times within a single run**.

### 1.1. Redelivery: Different Receipt, Not Necessarily Different Event

Under **at-least-once delivery**, a broker may deliver a message multiple times to reduce data-loss risk. A consumer might:

1. Receive event `EVT-7001`.
2. Write records and complete business effects.
3. Crash **before committing its ACK/checkpoint**.
4. Receive `EVT-7001` again upon process recovery.

Thus a message can appear twice even when the source emitted only one logical event. Retries are not automatically a **business uniqueness** error; the error arises if the processor **duplicates canonical events or executes side effects a second time**.

### 1.2. Replay: A Checkpoint Is Not a Business Boundary

Suppose a consumer processed up to source offset 450 while its last durable checkpoint was 400. After a restart, the system re-reads offsets 401–450. This is a **checkpoint-driven replay**, not proof of 50 new business events.

Conversely, if a job "resumes from offset 450" after committing the checkpoint **before** downstream data was durably written, **records can be lost**. Hence both **uniqueness** and **completeness** must be controlled, rather than focusing solely on duplicate rows.

### 1.3. Overlapping Backfills: Same Window Does Not Always Mean Same IDs

For example, a pipeline has two event windows:

~~~text
Run A: [2026-11-01 00:00, 2026-11-02 00:00)
Run B: [2026-11-01 18:00, 2026-11-02 12:00)
                       |-- intersection --|
~~~

Under **[start, end)** convention, the two intervals intersect for **6 hours**. Yet not every event inside those 6 hours is duplicated: one run might filter a different transaction type, read a different partition, or backfill only missing portions. **Intersecting windows are a risk signal**; confirming actual duplicates requires comparing **logical event keys** across both runs' data.

**The converse also holds:** two non-intersecting `received_at` windows can still hold the same event due to next-day retries or backfills re-reading older events. Deduplicating only within one receipt day misses cross-day duplicates.

## 2. Selecting the Right Target Entity and Uniqueness Scope

Duplicate evaluation must start with **grain**: what does each row in the table represent?

| Data Layer | Grain | Appropriate Key (Illustrative) | Rule |
| --- | --- | --- | --- |
| `raw_event_ingest` | One **physical receipt**. | `ingest_id` | Each receipt has its own ID; `event_id` may repeat for auditability. |
| `immutable_domain_events` | One **logical immutable event**. | `(tenant_id, producer_id, event_id)` | One canonical row per event ID in the confirmed namespace. |
| `entity_change_log` | One **revisioned change** of an entity. | `(tenant_id, entity_id, source_revision)` | Multiple revisions per entity are valid; a single revision must not conflict. |
| `orders_current` | One **current order**. | `(tenant_id, order_id)` | One current row; multiple events can mutate one order. |
| `payment_ledger` | One **logical payment posting**. | Business/document key confirmed by ledger. | Never post twice on replay; enforce idempotency where side effects occur. |

**Do not equate** `ingest_id`, `event_id`, `payment_id`, and `order_id`. They identify **different levels of abstraction**.

### 2.1. Namespace and Composite Keys

Suppose producers `POS-01` and `WEB-01` both issue `event_id = 7`. If IDs are unique only within each producer, the logical key must include `producer_id`:

~~~text
(tenant=A, producer=POS-01, event_id=7) -> Event X
(tenant=A, producer=WEB-01, event_id=7) -> Event Y
~~~

These are **two distinct events** and must not be merged. Conversely, if multiple connectors merely **relay the same event from a shared identity source**, adding connector name to the key can cause the same event to be written twice. Namespaces must come from the **ID-issuing contract**, not inferred from file paths or job names.

### 2.2. Immutable Events vs. Versioned Update Records

For an **immutable event**, the same ID carries the same meaning and approved payload; same ID with differing content requires investigation.

For a **CDC/upsert change**, the same `entity_id` can appear at revisions 10, 11, and 12. These are **three valid changes**. Deduplicating solely on `entity_id` drops revisions 11 and 12. If the same `(entity_id, revision)` appears multiple times:

- Matching canonical payloads may be a replay.
- Differing payloads → revision conflict, requiring source reconciliation.

If the producer does not emit revisions, select a versioning strategy based on **commit sequence/LSN, event identity, or a confirmed protocol**. Never replace revisions with target receipt time and assume ordering is solved.

### 2.3. Applicability Conditions and Missing-Key Data

Before comparing duplicates, verify `tenant_id`, `producer_id`, and `event_id` are **present and valid**. Three rows with `event_id = NULL` do not prove **one** event duplicated three times; they belong to the **unidentified** group.

Values like `''`, whitespace-only strings, or placeholders like `'UNKNOWN'` must be classified per contract. If the source contract forbids blank IDs, these rows are **INVALID_KEY**, and must not be dropped from all reports or skipped by `COUNT(DISTINCT event_id)` as if they did not exist.

## 3. Minimum Metadata Needed to Explain a Repeated Receipt

Do not store only payload and `event_id`. To investigate duplicate root causes, each receipt should carry provenance:

| Field | Meaning | Used For |
| --- | --- | --- |
| `ingest_id` | Distinct technical key for **each receipt**. | Full raw traceability. |
| `tenant_id / producer_id / event_id` | **Logical event** key per contract. | Cross-run/cross-partition deduplication. |
| `source_topic / source_partition / source_offset` | Source message coordinates, if available. | Distinguishing re-reads of the same broker record from producer resends at a new offset. |
| `source_commit_position` / `source_revision` | Trusted CDC change marker, if available. | Separating valid revisions from re-reads of the same change. |
| `load_run_id` | Run/batch ID. | Knowing whether duplicates span one or multiple runs. |
| `load_kind` | `STREAM`, `REPLAY`, `BACKFILL`, `RETRY` per convention. | Analyzing root-cause hypotheses; does not determine identity on its own. |
| `window_start / window_end` | Data interval the job intended to read. | Detecting overlapping source windows. |
| `event_at` | Business occurrence timestamp. | Selecting the proper event-time window. |
| `received_at` | Physical system receipt timestamp. | Analyzing retries, latency, ingestion windows. |
| `canonical_payload` | Content normalized **per contract**. | Comparing receipts sharing a key. |
| `canonicalization_version` | Normalization rule version. | Avoiding comparing payloads transformed under two different rules. |
| `processing_status` / `effect_ref` | Processing status and side-effect reference. | Verifying whether business effects executed twice. |

**A key capable of identifying an event does not prove its content is valid.** Data may have a valid `event_id` yet wrong amount/currency (accuracy/validity), broken order linkage (consistency), late arrival (timeliness), or missing companion events (completeness).

### 3.1. Re-Reading the Same Offset vs. Producer Resends

| Scenario | Event ID | Source Offset | Clue |
| --- | --- | --- | --- |
| Consumer receives the **same broker record** again | Usually unchanged | Usually same topic/partition/offset | Likely broker redelivery or consumer replay. |
| Producer **re-emits** an event into a new broker record | May stay unchanged | New offset | Likely producer retry; compare logical event ID. |
| Backfill pulls data from another source store | May stay unchanged | May lack broker offset | Must rely on business keys and provenance to reconcile. |
| New event for the same order | Different event ID | New offset | May be valid, especially status changes or refunds. |

Never use **offset alone** as a global key: offsets only have meaning within **one stream/topic partition** and the lifecycle defined by the source system. Two partitions can both have offset 100 while holding completely different records.

## 4. Classifying Duplicates After Confirming Identity

| Outcome | Condition (Illustrative for Immutable Events) | Meaning | Action |
| --- | --- | --- | --- |
| `FIRST_SEEN` | Logical key is new in a trusted idempotency store. | Event processed for the first time. | Atomically claim key, execute once. |
| `IDENTICAL_REDELIVERY` | Same key, compatible canonical payload and normalization version. | Repeated receipt of the same event. | Log retry, **do not repeat side effects**. |
| `PAYLOAD_CONFLICT` | Same key, differing payloads under the same contract/version. | Same identity yet inconsistent content. | Quarantine, reconcile source; do not auto-pick latest. |
| `UNVERIFIABLE_PAYLOAD` | Missing payload, missing version, or incompatible normalizations across receipts. | Insufficient grounds to prove receipts match. | Keep raw, verify; do not auto-approve as safe replay. |
| `INVALID_KEY` | Missing/invalid key component. | Cannot determine logical event. | ID completeness/validity rule; quarantine if needed. |
| `VERSIONED_CHANGE` | Same entity yet **different valid revision** per CDC contract. | Intentional business mutation. | Process revision ordering; do not dedup purely by entity ID. |
| `CHECK_ERROR` | Cannot reach key store or classifier. | Uniqueness cannot yet be verified. | Bounded retry / block high-risk side effects; do not default to PASS. |

### Why `IDENTICAL_REDELIVERY` Does Not Prove Non-Duplicate Side Effects

A consumer can recognize the same event ID in the **raw table** yet still execute a **charge** twice before checking the idempotency key at the business layer. Hence **two questions** are needed:

1. Is canonical data unique per logical event?
2. Was each business operation—ledger posting, coupon issuance, email sending, points accrual—executed **the exact number of times permitted by the contract**?

If an email-sending event replays and sends two emails, `canonical_events` may still have just one row. Verifying **effect** uniqueness requires an idempotency key at the **execution point** or downstream records.

## 5. Overlapping Windows and Counting Duplicate Records

### 5.1. Example: Three Sequence-Based Loads

Suppose a producer issues **strictly increasing, unique integer sequences** within a namespace. Three loads read **half-open** intervals:

~~~text
Run A (STREAM)   : [500, 700)   -> 200 events
Run B (REPLAY)   : [650, 800)   -> 150 events
Run C (BACKFILL) : [700, 750)   ->  50 events
~~~

Each sequence from 500 to 799 corresponds to exactly one logical event; no events are missing or filtered, and no retries exist outside these three runs.

- A and B intersect at sequences **650–699**, i.e., **50 events**.
- B and C intersect at sequences **700–749**, i.e., **50 events**.
- A and C do **not** intersect because A ends immediately before 700.
- Total physical receipts: \(200+150+50=400\).
- Distinct sequences in the union of all three runs: **300**, from 500 to 799.
- **Excess receipts:** \(400-300=\boxed{100}\).
- **Key groups appearing multiple times:** 100, each having exactly two receipts under our assumptions.

\[
\operatorname{ExtraReceiptRate}
=\frac{100}{400}\times100\% = 25\%.
\]

\[
\operatorname{RepeatedKeyGroupRate}
=\frac{100}{300}\times100\% \approx33.33\%.
\]

The two rates differ because their numerators/denominators have **different grains**. Never naively sum pairwise intersection sizes when **three or more runs overlap simultaneously**: an event can appear three times, in which case duplicate groups is **one** while excess receipts is **two**. The reliable formula is:

\[
\text{Extra receipts} =
\sum_{k\in K} \max(0,\operatorname{receipts}(k)-1),
\]

where \(K\) is the set of **valid logical keys** in the observation scope.

### 5.2. Overlapping Windows Do Not Guarantee Identical Identities

The example above could compute exact counts only because it **assumed sequences are stable event keys**, each sequence maps 1:1 to an event, and no filters exist. In practice:

- Two runs may apply different filters or pull from different sources/partitions.
- Producers may assign **new event IDs on resend**, preventing event-ID matching from catching duplicate business effects.
- Backfills may load **corrections** for the same entity rather than the same immutable event.
- Event time can be old while receipt time is new; using the wrong timestamp skews results.
- Batches may publish **partial data** when failing mid-run.

Therefore, window-overlap statistics are a **risk check**, while official duplicate counts must come from **verified logical keys and versions**.

### 5.3. Time Boundaries and Checkpoints

Prefer **[start, end)** intervals for time batches: an event at exact `end` belongs to the next batch, not the prior one. If Run A uses `event_at <= end` and Run B uses `event_at >= start` with `start = end`, an event on the exact boundary gets read twice.

For offset checkpoints, understand their exact semantics:

- **Last successfully processed offset** → next run starts at the next offset, if that is the system convention.
- **First unprocessed offset** → next run reads starting at that exact offset.
- **Offset read yet not committed downstream** must never be treated as business-processed.

Exact conventions depend on the source/broker; never apply a universal `+1` formula across all checkpoint types.

## 6. PostgreSQL SQL: Classifying Duplicate Groups on Raw Data

Suppose the system stores **one row per physical receipt**, including retries and backfills:

~~~text
raw_event_ingest(
    ingest_id BIGINT PRIMARY KEY,
    tenant_id TEXT,
    producer_id TEXT,
    event_id TEXT,
    load_run_id TEXT,
    load_kind TEXT,                 -- STREAM / REPLAY / BACKFILL
    source_topic TEXT,
    source_partition INTEGER,
    source_offset BIGINT,
    canonical_payload JSONB,
    canonicalization_version TEXT,
    event_at TIMESTAMPTZ,
    received_at TIMESTAMPTZ NOT NULL
)
~~~

**Assumptions for the queries:** `event_id` identifies an **immutable event** within `(tenant_id, producer_id)`. `canonical_payload` follows the contracted representation; two payloads may be compared only when `canonicalization_version` matches. `received_at` is recorded by the ingestion layer. Every `ingest_id` is unique, whereas event IDs may appear multiple times.

To profile one receipt day, use `[2026-11-01 00:00, 2026-11-02 00:00)` in UTC+07. **Measuring within this window alone does not prove no replays occurred on other days.**

### 6.1. Grouping Present Keys and Evaluating Content

~~~sql
WITH scoped AS (
    SELECT
        ingest_id, tenant_id, producer_id, event_id,
        load_run_id, load_kind, canonical_payload,
        canonicalization_version, received_at
    FROM raw_event_ingest
    WHERE received_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND received_at <  TIMESTAMPTZ '2026-11-02 00:00:00+07'
),
valid_keys AS (
    SELECT *
    FROM scoped
    WHERE tenant_id IS NOT NULL AND BTRIM(tenant_id) <> ''
      AND producer_id IS NOT NULL AND BTRIM(producer_id) <> ''
      AND event_id IS NOT NULL AND BTRIM(event_id) <> ''
),
per_key AS (
    SELECT
        tenant_id, producer_id, event_id,
        COUNT(*) AS physical_receipts,
        COUNT(DISTINCT load_run_id) AS distinct_runs,
        COUNT(*) FILTER (
            WHERE load_run_id IS NULL OR BTRIM(load_run_id) = ''
        ) AS receipts_without_run,
        COUNT(*) FILTER (
            WHERE load_kind = 'BACKFILL'
        ) AS backfill_receipts,
        COUNT(DISTINCT canonical_payload) AS payload_variants,
        COUNT(DISTINCT canonicalization_version) AS normalization_versions,
        COUNT(*) FILTER (
            WHERE canonical_payload IS NULL
               OR canonicalization_version IS NULL
               OR BTRIM(canonicalization_version) = ''
        ) AS unverified_receipts,
        MIN(received_at) AS first_received_at,
        MAX(received_at) AS last_received_at
    FROM valid_keys
    GROUP BY tenant_id, producer_id, event_id
),
classified AS (
    SELECT *,
        CASE
            WHEN unverified_receipts > 0
              OR normalization_versions <> 1
                THEN 'UNVERIFIABLE_PAYLOAD'
            WHEN physical_receipts = 1
                THEN 'SINGLE_RECEIPT'
            WHEN payload_variants = 1
                THEN 'IDENTICAL_REDELIVERY'
            ELSE 'PAYLOAD_CONFLICT'
        END AS duplication_state
    FROM per_key
)
SELECT
    tenant_id, producer_id, event_id,
    physical_receipts,
    physical_receipts - 1 AS extra_receipts_in_scope,
    distinct_runs, receipts_without_run, backfill_receipts,
    payload_variants, duplication_state,
    first_received_at, last_received_at
FROM classified
WHERE physical_receipts > 1
   OR duplication_state = 'UNVERIFIABLE_PAYLOAD'
ORDER BY physical_receipts DESC, tenant_id, producer_id, event_id;
~~~

**Avoiding false conclusions:**

1. `physical_receipts` is the **receipt count**, while each `per_key` row is **one logical key group**.
2. `COUNT(DISTINCT canonical_payload)` in PostgreSQL ignores `NULL`. Hence `unverified_receipts` is required; if one receipt lacks a payload, you **cannot** conclude the whole group is an identical replay.
3. If payload normalization changed across runs, `normalization_versions <> 1` keeps the status unverified; re-normalize under one approved version before comparing.
4. `distinct_runs > 1` proves the same key arrived across **multiple runs**; `backfill_receipts > 0` suggests backfill involvement, though it does not prove backfill was the sole cause.
5. `PAYLOAD_CONFLICT` simply means the same immutable event key has **multiple canonical representations** when eligible for comparison. It could stem from producer bugs, mapping errors, incompatible schema evolution, or misused event IDs; investigate the source.
6. This check filters by **`received_at`** on one day. A replay on another day will not appear in the same group when scanning only this day; lifecycle-wide uniqueness requires a **durable key store** and appropriate historical queries.

### 6.2. Computing Metrics by Key Group

**Keep the four CTEs `scoped`, `valid_keys`, `per_key`, and `classified` from the previous section**, replacing the final `SELECT` with:

~~~sql
SELECT
    tenant_id, producer_id,
    COUNT(*) AS distinct_logic_events,
    SUM(physical_receipts) AS receipts_with_valid_key,
    SUM(physical_receipts - 1) AS extra_receipts,
    COUNT(*) FILTER (
        WHERE physical_receipts > 1
    ) AS repeated_event_keys,
    COUNT(*) FILTER (
        WHERE duplication_state = 'IDENTICAL_REDELIVERY'
    ) AS identical_replay_keys,
    COUNT(*) FILTER (
        WHERE duplication_state = 'PAYLOAD_CONFLICT'
    ) AS conflicting_keys,
    COUNT(*) FILTER (
        WHERE duplication_state = 'UNVERIFIABLE_PAYLOAD'
    ) AS unverified_keys,
    COUNT(*) FILTER (
        WHERE distinct_runs > 1
    ) AS cross_run_repeated_keys,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE duplication_state = 'PAYLOAD_CONFLICT'
        ) / NULLIF(COUNT(*), 0), 4
    ) AS conflict_key_pct,
    ROUND(
        100.0 * SUM(physical_receipts - 1)
        / NULLIF(SUM(physical_receipts), 0), 4
    ) AS extra_receipt_pct
FROM classified
GROUP BY tenant_id, producer_id
ORDER BY conflicting_keys DESC, distinct_logic_events DESC;
~~~

Never add `identical_replay_keys` into duplicate business transactions. If payloads match, what matters is **whether consumers handled them idempotently**. Also never call `distinct_logic_events` the complete count of emitted source events: measuring completeness requires expected manifests/sequences.

### 6.3. Always Publish Missing-Key Receipt Counts

Receipts missing `tenant_id`, `producer_id`, or `event_id` were excluded from `valid_keys`; report them separately:

~~~sql
SELECT
    COUNT(*) AS total_raw_receipts,
    COUNT(*) FILTER (
        WHERE tenant_id IS NULL OR BTRIM(tenant_id) = ''
           OR producer_id IS NULL OR BTRIM(producer_id) = ''
           OR event_id IS NULL OR BTRIM(event_id) = ''
    ) AS invalid_key_receipts,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE tenant_id IS NULL OR BTRIM(tenant_id) = ''
               OR producer_id IS NULL OR BTRIM(producer_id) = ''
               OR event_id IS NULL OR BTRIM(event_id) = ''
        ) / NULLIF(COUNT(*), 0), 2
    ) AS invalid_key_pct
FROM raw_event_ingest
WHERE received_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
  AND received_at <  TIMESTAMPTZ '2026-11-02 00:00:00+07';
~~~

**Why?** `COUNT(DISTINCT event_id)` skips NULL, while `GROUP BY event_id` collapses all NULLs into a meaningless group. The `INVALID_KEY` group belongs to **identity completeness/validity** and is an area where **uniqueness cannot yet be reliably evaluated**, not a single unique logical event.

## 7. SQL: Finding Overlapping Load Windows and Verifying Cross-Run Duplicates

Suppose we have a run-management table:

~~~text
load_runs(
    run_id TEXT PRIMARY KEY,
    tenant_id TEXT,
    producer_id TEXT,
    load_kind TEXT,           -- STREAM / REPLAY / BACKFILL
    window_start TIMESTAMPTZ,
    window_end TIMESTAMPTZ,
    run_status TEXT,          -- SUCCEEDED / FAILED / IN_PROGRESS
    started_at TIMESTAMPTZ
)
~~~

**Convention:** `window_start/window_end` use the **same event-time axis** and `[start, end)` intervals; every run is scoped to tenant + producer. If one run is scoped by `received_at` and another by `event_at`, the two windows cannot be compared on the same time axis.

### 7.1. Detecting Runs with Intersecting Time Coverage

~~~sql
SELECT
    a.tenant_id, a.producer_id,
    a.run_id AS run_a, b.run_id AS run_b,
    a.load_kind AS kind_a, b.load_kind AS kind_b,
    GREATEST(a.window_start, b.window_start) AS overlap_start,
    LEAST(a.window_end, b.window_end) AS overlap_end
FROM load_runs AS a
JOIN load_runs AS b
  ON b.tenant_id = a.tenant_id
 AND b.producer_id = a.producer_id
 AND b.run_id > a.run_id
WHERE a.run_status = 'SUCCEEDED'
  AND b.run_status = 'SUCCEEDED'
  AND a.window_start IS NOT NULL
  AND a.window_end IS NOT NULL
  AND b.window_start IS NOT NULL
  AND b.window_end IS NOT NULL
  AND a.window_start < a.window_end
  AND b.window_start < b.window_end
  AND a.window_start < b.window_end
  AND b.window_start < a.window_end
ORDER BY a.tenant_id, a.producer_id, overlap_start;
~~~

The condition `a.start < b.end AND b.start < a.end` finds intersections of two **half-open** intervals. Two runs merely **adjacent** at the boundary (Run A end equals Run B start) are not flagged as overlapping. This result only proves run schedules **covered the same range**; it does not prove the same event IDs were loaded twice.

### 7.2. Proving Events Appeared Across Multiple Runs

The following query finds keys **received at least twice across two different runs** within an observation span, covering both streaming and backfill runs:

~~~sql
WITH scoped AS (
    SELECT
        tenant_id, producer_id, event_id,
        load_run_id, canonical_payload,
        canonicalization_version
    FROM raw_event_ingest
    WHERE received_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND received_at <  TIMESTAMPTZ '2026-11-04 00:00:00+07'
      AND tenant_id IS NOT NULL AND BTRIM(tenant_id) <> ''
      AND producer_id IS NOT NULL AND BTRIM(producer_id) <> ''
      AND event_id IS NOT NULL AND BTRIM(event_id) <> ''
      AND load_run_id IS NOT NULL AND BTRIM(load_run_id) <> ''
)
SELECT
    tenant_id, producer_id, event_id,
    COUNT(*) AS observed_receipts,
    COUNT(DISTINCT load_run_id) AS distinct_runs,
    COUNT(DISTINCT canonical_payload) AS payload_variants,
    COUNT(DISTINCT canonicalization_version) AS norm_versions,
    COUNT(*) FILTER (
        WHERE canonical_payload IS NULL
           OR canonicalization_version IS NULL
           OR BTRIM(canonicalization_version) = ''
    ) AS unverified_receipts
FROM scoped
GROUP BY tenant_id, producer_id, event_id
HAVING COUNT(DISTINCT load_run_id) > 1
ORDER BY distinct_runs DESC, observed_receipts DESC;
~~~

**How to interpret:**

- `distinct_runs > 1` proves the key was **received in multiple runs** within the window; it does not automatically tell you **which run caused the fault** or whether duplicate side effects occurred.
- `payload_variants=1, norm_versions=1, unverified_receipts=0` indicates an **identical-content replay**, consistent with immutable events in this example.
- `payload_variants>1` signals a **conflict requiring investigation** when canonicalizations are compatible.
- **Within-run duplicates** can still exist, because the `HAVING` clause looks only for **cross-run** repeats; always check `per_key` as well.
- A three-day scan still does not guarantee **lifecycle-wide** uniqueness. If an ID can replay after 90 days, persist idempotency state over the approved guarantee horizon.

### 7.3. Re-Reading the Same Source Coordinates: Secondary Signal

If the source exposes `(source_topic, source_partition, source_offset)` coordinates, you can profile **broker records received multiple times**:

~~~sql
SELECT
    tenant_id, producer_id, source_topic,
    source_partition, source_offset,
    COUNT(*) AS physical_receipts,
    COUNT(DISTINCT load_run_id) AS distinct_runs
FROM raw_event_ingest
WHERE received_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
  AND received_at <  TIMESTAMPTZ '2026-11-04 00:00:00+07'
  AND tenant_id IS NOT NULL
  AND producer_id IS NOT NULL
  AND source_topic IS NOT NULL
  AND source_partition IS NOT NULL
  AND source_offset IS NOT NULL
GROUP BY
    tenant_id, producer_id, source_topic,
    source_partition, source_offset
HAVING COUNT(*) > 1;
~~~

This query finds **re-read broker records** at identical coordinates, not every producer retry. A producer may publish the same event ID into **two broker records at different offsets**. In systems reading across multiple clusters or topic generations where offsets may reset, also include **cluster/stream instance ID** in the coordinate key per contract.

## 8. Write-Time Prevention: Idempotency and Transactions

A profiling query identifies duplicates **after data has already arrived**. It **does not stop** two workers from simultaneously seeing "ID absent" and both creating transactions. Enforced prevention is needed at the execution boundary.

### 8.1. Append-Only Raw and Unique Canonical

Raw can retain all receipts for investigation; canonical stores one immutable logical event:

~~~sql
CREATE TABLE canonical_immutable_events (
    tenant_id TEXT NOT NULL,
    producer_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    canonical_payload JSONB NOT NULL,
    canonicalization_version TEXT NOT NULL,
    first_received_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_id, producer_id, event_id)
);
~~~

The **primary constraint** must match the **confirmed grain and namespace**. If event IDs are not immutable or allow revisions, the schema must differ (e.g., adding `source_revision` to a history table's key). Never blindly copy this key structure to every dataset type.

### 8.2. Claiming an Event Atomically by Key

The application attempts to insert the canonical event record:

~~~sql
INSERT INTO canonical_immutable_events (
    tenant_id, producer_id, event_id,
    canonical_payload, canonicalization_version, first_received_at
)
VALUES (
    'A', 'WEB', 'EVT-7001',
    '{"amount":500000,"currency":"VND"}'::jsonb,
    'v1',
    TIMESTAMPTZ '2026-11-01 09:00:00+07'
)
ON CONFLICT (tenant_id, producer_id, event_id)
DO NOTHING
RETURNING tenant_id, producer_id, event_id;
~~~

- If `RETURNING` yields one row, the transaction **successfully claimed** the new key (effective only after COMMIT).
- If zero rows return, a key duplicate exists; we do **not yet know** whether it is an identical replay or a payload conflict.
- The application must **read the existing record in a subsequent statement** within an appropriate transaction and compare `canonical_payload` and `canonicalization_version`. Under `READ COMMITTED` isolation, re-reading **in the next statement** sees the committed competing transaction that `ON CONFLICT DO NOTHING` just waited on.
- Never use `ON CONFLICT DO UPDATE SET canonical_payload=EXCLUDED.canonical_payload` for immutable events: that can **overwrite the wrong amount** when IDs collide.

Example query reading after conflict detection:

~~~sql
SELECT
    canonical_payload, canonicalization_version
FROM canonical_immutable_events
WHERE tenant_id = 'A'
  AND producer_id = 'WEB'
  AND event_id = 'EVT-7001';
~~~

If a **different** payload is found, tag `PAYLOAD_CONFLICT` and quarantine; do not ignore it just because a unique constraint exists. If the normalization version differs, prefer `UNVERIFIABLE_PAYLOAD` and re-evaluate under a shared version before deciding.

**Critical limitation:** a transaction recording an idempotency key does not automatically guarantee effects in **external services** (calling payment gateways, sending emails) execute exactly once. When key persistence and external side effects cannot share one transaction, design **outbox/inbox patterns, idempotent downstream APIs, durable task state, or reconciliation workflows**. Never claim end-to-end "exactly once" solely because a broker supports an exactly-once mode within one processing scope.

### 8.3. Checkpoints and Commits: Avoiding Both Duplicates and Losses

| Execution Order | Risk | Control |
| --- | --- | --- |
| Commit checkpoint **before** downstream data is durable. | Process crash can cause **data loss** by skipping re-reads. | Acknowledge progress only after data or processing tasks are durably persisted per protocol. |
| Execute side effect then crash **before** checkpoint. | Message may be redelivered, **repeating effects** if un-idempotent. | Durable idempotency key at the side-effect boundary, recovery protocol, and reconciliation. |
| Infinite retries for permanently failing records. | Queue clog, rising duplicates and latency. | Classify errors, bound retries, dead-letter, and investigate source. |
| Backfill bypasses watermark/idempotency store. | Duplicates canonical records or business actions. | Use the exact same key mechanisms and data checks as streaming paths. |

**Good design is not "never re-read,"** but rather **being able to re-read safely whenever needed** to recover data without creating duplicate side effects.

## 9. Java 17+: Classifying Receipts and In-Memory Limit Warnings

The illustrative code below is suited for **learning how to classify** immutable events within **one process**. It is **not** a durable key store for production.

~~~java
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

enum DedupeState {
    FIRST_SEEN,
    IDENTICAL_REDELIVERY,
    PAYLOAD_CONFLICT,
    INVALID_KEY,
    UNVERIFIABLE_PAYLOAD
}

record EventKey(
        String tenantId,
        String producerId,
        String eventId) {}

record EventReceipt(
        String tenantId,
        String producerId,
        String eventId,
        String canonicalizationVersion,
        String canonicalDigest) {}

record CanonicalSignature(
        String version,
        String digest) {}

record DedupeResult(
        DedupeState state,
        EventKey key,
        String reasonCode) {}

final class OneProcessDedupeExample {
    // Protects within a single JVM only; lost on restart.
    private final Map<EventKey, CanonicalSignature> seen =
            new ConcurrentHashMap<>();

    private static boolean blank(String value) {
        return value == null || value.isBlank();
    }

    DedupeResult evaluate(EventReceipt input) {
        if (input == null
                || blank(input.tenantId())
                || blank(input.producerId())
                || blank(input.eventId())) {
            return new DedupeResult(
                    DedupeState.INVALID_KEY,
                    null,
                    "IDENTITY_INCOMPLETE");
        }

        EventKey key = new EventKey(
                input.tenantId(),
                input.producerId(),
                input.eventId());

        if (blank(input.canonicalizationVersion())
                || blank(input.canonicalDigest())) {
            return new DedupeResult(
                    DedupeState.UNVERIFIABLE_PAYLOAD,
                    key,
                    "CANONICAL_SIGNATURE_MISSING");
        }

        CanonicalSignature candidate = new CanonicalSignature(
                input.canonicalizationVersion(),
                input.canonicalDigest());

        CanonicalSignature previous = seen.putIfAbsent(key, candidate);
        if (previous == null) {
            return new DedupeResult(
                    DedupeState.FIRST_SEEN,
                    key,
                    "FIRST_RECEIPT_IN_THIS_JVM");
        }
        if (!previous.version().equals(candidate.version())) {
            return new DedupeResult(
                    DedupeState.UNVERIFIABLE_PAYLOAD,
                    key,
                    "CANONICALIZATION_VERSION_CHANGED");
        }
        if (previous.digest().equals(candidate.digest())) {
            return new DedupeResult(
                    DedupeState.IDENTICAL_REDELIVERY,
                    key,
                    "SAME_CANONICAL_SIGNATURE");
        }
        return new DedupeResult(
                DedupeState.PAYLOAD_CONFLICT,
                key,
                "SAME_EVENT_KEY_DIFFERENT_PAYLOAD");
    }
}
~~~

**Interpreting results within their limits:**

- `ConcurrentHashMap.putIfAbsent` is atomic for a key **within the same JVM**; if two threads submit a new key concurrently, at most one sees `FIRST_SEEN` here.
- After a **restart** or across **multiple instances**, the map is lost or unshared, so two instances may both think an event is first-seen. Production requires durable storage/unique constraints or properly designed distributed idempotency mechanisms.
- Digest comparison is trustworthy only if canonicalization and digest algorithms are verified and payloads are retained/reconciled appropriately. A matching digest is not absolute proof that business semantics are unique.
- The code does not implicitly `trim` or change case in keys; if a namespace has an ID normalization policy, execute it **with versioning**, retain raw values, and measure collision impact.
- If the same `entity_id` with a different source revision is a valid update, use a **different key and processing model** rather than forcing this immutable-event code onto it.
- When the **real idempotency store is unreachable**, the integration layer must return `CHECK_ERROR` and guard side effects; **never fall back invisibly to an in-memory map** and let data proceed as if globally deduplicated.

### 9.1. Java Test Case Suite

| Case | Scenario | Expected |
| --- | --- | --- |
| T01 | Key `(A, WEB, E-1)` absent, version v1, digest H1. | `FIRST_SEEN`. |
| T02 | Resend `(A, WEB, E-1)`, v1, H1. | `IDENTICAL_REDELIVERY`. |
| T03 | Same key, v1, digest H2. | `PAYLOAD_CONFLICT`. |
| T04 | Same event ID E-1 yet producer POS. | `FIRST_SEEN` if namespaced by producer. |
| T05 | Same event ID E-1 yet tenant B. | `FIRST_SEEN` because tenant differs. |
| T06 | Missing tenant, producer, or event ID. | `INVALID_KEY`. |
| T07 | Key present yet missing digest or version. | `UNVERIFIABLE_PAYLOAD`. |
| T08 | Same key and digest yet normalization version v2. | `UNVERIFIABLE_PAYLOAD`, re-evaluation needed. |
| T09 | Two threads concurrently claim a new event in one JVM. | Only one `FIRST_SEEN`. |
| T10 | JVM restarts then receives old event again. | Map forgot; durable store required. |
| T11 | Two workers in two separate JVMs. | Both can see `FIRST_SEEN`; do not use this map to protect production. |
| T12 | Same order yet new event ID for `REFUNDED`. | Valid new event if the contract models a new business event. |

## 10. Metrics Must Measure the Right Units and Duplication Sources

Let \(K\) be the set of **valid and identifiable** logical event keys in an observation window. Let \(c_k\) be the receipt count for key \(k\):

\[
\begin{aligned}
\text{LogicalKeyCount} &= |K|,\\
\text{PhysicalReceiptsWithKey} &= \sum_{k\in K} c_k,\\
\text{ExtraReceipts} &= \sum_{k\in K}(c_k-1),\\
\text{RepeatedKeyGroups} &= |\{k\in K:c_k>1\}|.
\end{aligned}
\]

Two distinct rate formulas:

\[
\operatorname{ExtraReceiptPct}
=\frac{\text{ExtraReceipts}}
{\text{PhysicalReceiptsWithKey}}\times100\%,
\]

\[
\operatorname{RepeatedKeyGroupPct}
=\frac{\text{RepeatedKeyGroups}}
{\text{LogicalKeyCount}}\times100\%.
\]

If a denominator is 0, the rate is **undefined**; never report 0% or 100% automatically.

### 10.1. Recommended Metric Table

| Metric | Numerator / Denominator | Question Answered |
| --- | --- | --- |
| `invalid_key_receipt_pct` | Receipts missing key / total receipts. | How many raw rows lack enough identity to check duplicates? |
| `extra_receipt_pct` | Excess receipts / keyed receipts. | What share of raw traffic consists of extra receipts in scope? |
| `repeated_key_group_pct` | Logical keys with multiple receipts / total logical keys. | How many event IDs were received multiple times? |
| `identical_replay_groups` | Multi-receipt groups with verified matching content. | How many groups are likely harmless raw replays? |
| `conflicting_key_pct` | Same-key groups with differing payloads / comparable key groups per contract. | What rate of event identities conflict? |
| `cross_run_repeated_keys` | Keys appearing across multiple `load_run_id`s. | Are duplicates occurring across load runs? |
| `overlapping_run_pairs` | Run pairs with intersecting source windows. | Does the load schedule risk overlapping? |
| `duplicate_business_effects` | Side effects confirmed erroneously executed multiple times. | Have retries/backfills caused real downstream impact? |
| `backfill_reconciliation_coverage` | Expected source IDs present / expected source IDs. | Beyond deduplication, is data **complete** after backfill? |
| `check_error_count` | Failed check executions or unreachable dedup stores. | Is unverified data being published? |

### 10.2. Why Can a Low Aggregate Rate Hide Failures?

Suppose a stream has 100,000 messages and only 20 `PAYLOAD_CONFLICT` groups. **0.02%** looks tiny, yet if all 20 belong to **one small payment source with 200 events**, that source's own rate is **10%**. And if even one conflict caused a **double charge**, severity must reflect business impact rather than rate alone.

Dashboards should break down by **tenant, producer_id, event_type, schema_version, load_run_id, load_kind, receipt date, occurrence date, source partition**, always showing **counts and denominators**. Simultaneously monitor **NO_DATA** and manifests/sequences so "0 duplicates" never happens simply because a source stopped sending.

## 11. Investigation and Handling Workflow on Duplicate Detection

### 11.1. Decision Flow

~~~mermaid
flowchart TD
    A[Receive event, store raw + provenance] --> B{Complete business key?}
    B -->|No| C[INVALID_KEY: check completeness/validity]
    B -->|Yes| D[Lookup durable processed-ID store]
    D --> E{Key already exists?}
    E -->|No| F[Claim key atomically and process per contract]
    E -->|Yes| G[Compare canonical payload + version]
    G -->|Match, immutable event| H[IDENTICAL_REDELIVERY: create no new side effect]
    G -->|Differ or unverified| I[PAYLOAD_CONFLICT / UNVERIFIABLE: quarantine]
    F --> J[Reconcile business result and checkpoint]
    H --> J
    I --> K[Inspect producer, replay, backfill, mapping]
    C --> K
    K --> L[Fix source/config, idempotent replay]
    L --> J
    J --> M[Monitor coverage, duplicates, and latency]
~~~

**Dedup-store failures** require a separate `CHECK_ERROR` branch outside the simplified diagram. In high-risk systems, never default to `FIRST_SEEN` if key existence cannot be verified.

### 11.2. Seven Evidence-Backed Handling Steps

1. **Scope:** identify tenant/producer, events, timeframe, related `STREAM/REPLAY/BACKFILL` runs, and downstream scope.
2. **Preserve all receipts:** raw payload or safe reference, ingest ID, topic/partition/offset, event ID, run ID, received time, canonicalization version, processing status.
3. **Verify identity:** is the ID immutable, is the namespace right, are valid revisions involved, is any key data missing?
4. **Classify:** same key same content, same key different content, insufficient info to compare, or two new events with different IDs yet duplicated business effects.
5. **Reconcile side effects:** ledger, orders, inventory, loyalty points, emails, webhooks—verify whether actions ran the **wrong number of times**, not just raw table rows.
6. **Fix the root cause:** ACK/checkpointing, producer retries, batch windows, mappings, idempotency stores, or transactions; **never just delete duplicate rows**.
7. **Recover and verify:** replay/backfill using the same idempotency mechanism, compare keys and source manifests, measure completeness/accuracy/timeliness, and log incident closure decisions.

### 11.3. Impact-Based Response Policies

| Result | Recommended Control |
| --- | --- |
| Identical replay, no duplicate effect | Log/metric; create no new business action, tune retries if excessive. |
| Same key yet differing amount/currency | Quarantine, high-risk alert; reconcile documents and source owner. |
| Duplicate key in canonical table | Block new writes via unique constraint, investigate historical data; do not auto-pick "latest." |
| Two different event IDs suspected same transaction | Investigate **business idempotency key**/order/payment ID; do not merge just because amounts match. |
| Missing key | Route to completeness/validity checks; retain raw for repair and reload. |
| Backfill reading overlapping window | Permitted if idempotency holds and reconciled; track outcomes per run. |
| `CHECK_ERROR` from unavailable key store | Hold, bounded retry, and protect high-risk write points; do not default to PASS. |

### 11.4. Do Not Arbitrarily Purge Raw Data

Deleting a retry row in raw destroys data needed to diagnose broker behavior and redelivery timing. In many systems, raw serves as the **audit and replay** source. A sound pipeline typically:

- **Keeps raw append-only** for the approved retention period.
- Builds a **canonical view/table** with one representative per valid logical event.
- Tracks **total redelivery count**, conflict evidence, and references to original records.
- Maintains **idempotency where side effects occur**, rather than relying on upstream pre-deduplication.
- Requires approval and a recovery plan before deleting or merging business data, never running arbitrary `DELETE WHERE ...`.

## 12. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Seeing `COUNT(*) > 1` and concluding multiple real transactions occurred. | Flags valid retries as business errors. | Lock down grain, business key, payload, and side effects. |
| Checking duplicates **only within one batch**. | Misses cross-run/cross-day/cross-partition duplicates. | Lifecycle-durable ID store; cross-period queries. |
| Deduplicating only by `ingest_id`. | Retries with new ingest IDs still execute twice. | Use logical event key in the proper namespace. |
| Deduplicating by `entity_id` ignoring revisions. | Drops valid CDC changes. | Key by revision/change identity when appropriate. |
| Deduplicating by global `event_id` even though each producer issues its own IDs. | Wrongly merges events from different producers. | Composite key matching the ID-issuing contract. |
| Comparing overlapping run windows and treating overlap hours as duplicate event counts. | Fails to compute true duplicate counts. | Reconcile actual event keys across runs. |
| Two batch intervals using **inclusive** bounds on both ends. | Boundary events get read twice. | Use `[start, end)` convention and boundary unit tests. |
| `SELECT DISTINCT *` and calling data clean. | Hides replays or drops source trails; conflicts remain. | Keep raw intact; apply policy-driven canonicalization. |
| `ROW_NUMBER()=1` to pick one payload from conflicting keys. | Arbitrarily chooses a wrong value, risking financial loss. | Compare versions/sources; quarantine conflicts. |
| `COUNT(DISTINCT event_id)` without counting NULL keys. | Reports pretty rates by hiding unidentified records. | Report `INVALID_KEY` separately. |
| `ON CONFLICT DO NOTHING` without comparing payloads. | Conceals same event ID with differing content. | Classify replay vs. conflict on conflict. |
| Using only a single-process map to guard transactions. | Restarts / multiple workers still cause duplicate side effects. | Durable constraints/task state, transactions/outbox. |
| Committing checkpoint before durable write. | Risk of **data loss** after restart. | Verified commit and recovery protocols. |
| Failing to version canonicalization. | Identical content misread as different, or different content merged. | Keep raw, versioned payloads, and regression tests. |
| Setting key retention shorter than retry/backfill horizon. | Old events get reprocessed as new. | Retention matching replay lifecycle and business impact. |
| Reporting 0% duplicates when source stops sending. | Misses completeness/timeliness failures. | Monitor manifests, NO_DATA, and source expectations. |

## 13. Practice Exercises

### Scenario 1: Three Overlapping Runs

A producer has sequence-based stable event IDs, emitting exactly one immutable event per integer in 500–799. The system runs:

| Run | Load Kind | Half-Open Sequence Range | Receipts |
| --- | --- | --- | ---: |
| A | STREAM | `[500, 700)` | 200 |
| B | REPLAY | `[650, 800)` | 150 |
| C | BACKFILL | `[700, 750)` | 50 |

Assume no blank keys, no other replays, and each sequence always represents the same logical event key. Among the **100 key groups received twice**, after version-aligned payload comparison, **90 groups match** and **10 groups share the key yet differ in payload**.

**Questions:**

1. On how many IDs does A intersect B? B intersect C? Does A intersect C?
2. Total physical receipts, distinct logical events, and excess receipts?
3. What are `extra_receipt_pct` and `repeated_key_group_pct`?
4. What is the `PAYLOAD_CONFLICT` group rate over identified logical keys? How many non-conflicting groups exist?
5. If runs B and C ran on **two different receipt dates**, would a daily-only scan guarantee detecting all duplicates?
6. Why must you not immediately delete the 10 conflict groups and declare the pipeline "duplicate-free"?
7. If the source emits a new valid revision for the same entity with a different event ID, can you delete the new revision by entity ID?

### Scenario 2: Retries and Side Effects

A payment webhook sends the same `event_id = PAY-E17` to a consumer:

~~~text
09:00:00  offset 100   amount=500000 VND   ingest_id=R1
09:00:02  offset 100   amount=500000 VND   ingest_id=R2
09:15:00  offset 250   amount=500000 VND   ingest_id=R3
09:20:00  offset 251   amount=700000 VND   ingest_id=R4
~~~

Assume the namespace and event ID are confirmed **immutable**, and payloads normalize under the same version. A ledger-posting task succeeded on R1, yet the checkpoint was interrupted.

**Questions:**

1. What kind of repeated receipt does R2 indicate? What does R3 tell us differently?
2. How should R4 be classified, and why not use `last arrival wins`?
3. What extra evidence must be checked to guarantee there were no **two ledger entries**?
4. State the limitations of `ConcurrentHashMap.putIfAbsent` with two instances and across restarts.
5. If offset 251 was committed while ledger posting was not yet durable, what is the risk?
6. Propose two per-source metrics to detect producer/consumer anomalies early.

### Suggested Answers

**Scenario 1**

1. `A∩B = [650,700)` has **50 IDs**; `B∩C = [700,750)` has **50 IDs**; `A∩C` is empty because A ends at 700 and C starts at 700.
2. There are \(200+150+50=\mathbf{400}\) physical receipts, **300** logical keys (500–799), and \(400-300=\mathbf{100}\) excess receipts.
3. `extra_receipt_pct` = \(100/400=\mathbf{25\%}\); `repeated_key_group_pct` = \(100/300\approx\mathbf{33.33\%}\). The two rates differ because their denominators have different grains.
4. `PAYLOAD_CONFLICT` = \(10/300\approx\mathbf{3.33\%}\). There are **290 non-conflicting groups**: 200 single-receipt groups and 90 identical-replay groups. **Do not call these 290 groups 290 payment transactions valid across every quality dimension.**
5. **No.** Measure across runs/partitions/time or query a durable idempotency store matching event lifespans.
6. Destroys evidence of one event ID carrying two payloads; must verify producer, mappings, and side effects, and quarantine before picking a fix.
7. **No.** A new revision/new event can be a valid change. Use the **event/change** grain; do not deduplicate purely by entity ID.

**Scenario 2**

1. R2 is the same broker coordinates (`offset 100`) received again, matching **redelivery/replay of the same record**. R3 keeps the event ID yet has a different offset (`250`), matching **producer resend or source read from a new record**; offset alone cannot prove exact root cause.
2. R4 is **PAYLOAD_CONFLICT** because the same immutable event key carries a different amount; cannot pick R4 merely because it arrived later. Reconcile authoritative source documents.
3. Reconcile `payment_id`/idempotency keys in the ledger, journal entry counts, transaction IDs, and outbox/inbox audit logs. One canonical row alone does not guarantee one side effect.
4. The map is not shared across two JVMs and disappears on restart; system-wide protection requires durable state and atomic claiming.
5. **Processing loss risk**: checkpoint marks offset read while side effect is uncommitted; a restart may skip reprocessing the event.
6. Examples: `cross_run_repeated_keys` and `PAYLOAD_CONFLICT` by producer; also track `extra_receipt_pct`, invalid-key counts, consumer retries, checkpoint lag, and duplicate business effects.

## Key Takeaways

- **Redelivery**, **replay**, and **overlapping backfills** can create multiple **physical receipts** of one logical event; that does **not automatically** mean multiple business transactions.
- **Intersecting batch windows are a risk signal, not duplicate record counts**. Confirming duplicates requires comparing **business/event keys in the right namespace and version**.
- Separate **IDENTICAL_REDELIVERY**, **PAYLOAD_CONFLICT**, **INVALID_KEY**, **UNVERIFIABLE_PAYLOAD**, and **VERSIONED_CHANGE**; never let `DISTINCT` or `last arrival wins` conceal conflicting data.
- SQL supports profiling by key and run; **UNIQUE constraints, durable idempotency stores, and transactions** protect the write path. A Java map in one JVM illustrates classification only and is insufficient for distributed processing.
- Report **excess receipts, repeated key groups, conflict groups, cross-run duplicates, missing-key data, and duplicate side effects** with accurate denominators; always monitor completeness and timeliness alongside.
- In `DATA_QUALITY`, a reliable process requires **preserving raw data, reconciling with sources, preventing duplicate side effects, idempotent backfills, and end-to-end monitoring until data is complete, accurate, and timely at consumption**.
