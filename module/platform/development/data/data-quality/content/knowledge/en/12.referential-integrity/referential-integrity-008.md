# Handling References to Not-Yet-Loaded Objects

An order event arrived in the pipeline at **10:00** carrying customer code `C-200`. The customer table did not yet contain `C-200` at that moment, so a `LEFT JOIN` returned `NULL`. By **10:12**, however, the customer record was loaded with an effective timestamp prior to when the order occurred. Was the 10:00 event a **broken foreign key**, or did it simply **arrive before its reference data**?

If we immediately flag it as bad data and drop the order, we risk losing real transactions. If we attach an `UNKNOWN` customer and publish unchecked, customer-level reports become wrong. If we wait indefinitely, the pipeline may never complete. The core challenge is **handling references to not-yet-loaded objects using clear states, evidence, and wait deadlines**.

This lesson belongs to the **Referential Integrity** chapter of the **DATA_QUALITY** module. Learners evaluate data across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, using data profiling, SQL/Java, rule and metric definitions, anomaly detection, defective record quarantine, and pipeline quality controls. The focus here is **referential integrity in asynchronous data systems**, where business events and referenced entities do not necessarily arrive in the same order.

> **Principle:** `NOT_FOUND_NOW` does not automatically mean `INVALID_REFERENCE`. You must distinguish **absent from the current reference snapshot**, **exists yet not loaded yet**, **genuinely invalid**, and **insufficient evidence to conclude**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why a reference key not yet found in a target table is **insufficient** to conclude the source record is wrong.
2. Distinguish **missing reference keys**, **references to not-yet-loaded objects**, **expired waiting references**, **confirmed invalid references**, and **ambiguous references**.
3. Design composite-key contracts, namespaces, effective times, reference versions, load schedules, and wait thresholds.
4. Choose appropriate strategies: **hold in staging/pending**, retry, quarantine, **inferred member**, or **controlled unknown member**.
5. Write PostgreSQL queries checking references by **tenant, business key, event time, and when reference data became available**.
6. Use Java 17+ to classify reference states, separating business logic from retry and publishing mechanisms.
7. Define metrics, quality gates, and recovery workflows ensuring zero lost orders, zero duplicated transactions, and zero published bad links.

## 2. Why Can Data Arrive Before Its Referenced Object?

Consider two independent ingestion streams:

```text
ORDER Source                            CUSTOMER Source
09:58  Create order O-101 -> C-200       09:40  Customer C-200 created
10:00  Order O-101 received              10:12  Customer CDC reaches warehouse
          │                                         │
          ▼                                         ▼
     stg_order_event                          dim_customer_history
          │                                         │
10:00  JOIN: C-200 not seen yet         10:12  Re-JOIN: C-200 found
          │                                         │
          └──────── pending / retry ────────────────┘
```

At **10:00**, `O-101` cannot find the customer, yet `C-200` has existed in the source system since **09:40**. The discrepancy comes from **ingestion timing**, not a business defect. This is a **late-arriving dimension/reference**: the referenced object is loaded **after** the event needing to link to it.

Common causes:

- Two Kafka topics or CDC connectors run on different schedules or latencies.
- The order pipeline runs ahead of the customer pipeline.
- Reference records undergo retries or sit in a slow queue.
- Initial CDC snapshot has not finished, yet transactional data already entered processing.
- Dimension tables require normalization, entity resolution, or approval before loading.
- Historical data is backfilled while matching reference snapshots are not ready.
- Customers have time-bounded versions (SCD Type 2) where the right version has not loaded yet or overlaps.

**Warning:** Not every empty JOIN result is "late-arriving." Wrong codes, cross-tenant references, cross-system namespaces, missing keys, deleted references, wrong effective times, or mapping bugs also cause unmatched JOINs.

## 3. Distinguishing States Instead of Only True/False

A state machine can use these labels:

| State | Criteria | Handling |
|---|---|---|
| `RESOLVED` | Found **strictly one** valid reference object matching key, version, and effective time | Eligible for publication if other rules also pass. |
| `INVALID_KEY` | Mandatory key is `NULL`, blank, or invalid format/namespace | Quarantine, request source fix; do not retry JOIN indefinitely. |
| `PENDING_REFERENCE` | No matching object yet, yet still within approved wait window | Hold, retry when reference updates, monitor pending age. |
| `EXPIRED_UNRESOLVED` | Wait deadline passed with still no eligible object | Alert/block/quarantine or approved exception. |
| `CONFIRMED_INVALID` | Authoritative source confirms key does not exist or is invalid in scope | Remediate source defect; do not treat as normal lag. |
| `AMBIGUOUS_REFERENCE` | **More than one** version/object matches eligibility | Block and fix reference/SCD model; never pick arbitrarily. |
| `UNKNOWN_CHECK` | Unable to check due to missing reference snapshot, watermark, access error, or timestamp | Do not mark PASS; log reason and retry/investigate. |

`EXPIRED_UNRESOLVED` **is not synonymous** with `CONFIRMED_INVALID`. It only states that **the SLA wait deadline has expired**. Asserting a key is genuinely bad requires strong evidence: finalized authoritative reference catalog, verification response from the source system, or contract proving complete key coverage in the period.

### 3.1. Missing Key Differs from Key Not Found

- `customer_id IS NULL`: **key completeness/validity** failed.
- `customer_id = 'C-200'` yet not seen in dimension: **referential check unresolved**.
- `customer_id = 'C-200'` with strictly one valid reference: **referential check passed**.
- Reference matches key yet belongs to another tenant: **must not join**.
- Reference exists yet was not effective at `order_event_at`: **must not be used** merely because codes match.

Separating these cases enables targeted actions. Retries cannot cure `NULL` or genuinely invalid keys, whereas hastily deleting a pending reference can lose valid transactions.

## 4. Defining Grain, Keys, and Reference Time

Suppose:

- An order event is identified by `(tenant_id, source_system, event_id)`.
- A customer in the dimension is business-identified by `(tenant_id, customer_business_id)`.
- Customers can have multiple SCD Type 2 versions. Each version has `valid_from` and `valid_to` forming half-open interval **`[valid_from, valid_to)`**.
- Orders reference the customer version effective at **`order_event_at`**, not by default when ETL runs.
- Column `loaded_at` marks when the dimension version **became queryable**, not when the customer was actually created.

**Link contract:**

```text
Reference key:
  order.tenant_id              = customer.tenant_id
  order.customer_business_id   = customer.customer_business_id

Temporal condition:
  customer.valid_from <= order.order_event_at
  AND (
    customer.valid_to IS NULL
    OR order.order_event_at < customer.valid_to
  )

Visibility at evaluation time:
  customer.loaded_at <= as_of

Expected match:
  exactly one valid customer version
```

Without `tenant_id`, two customers sharing code `C-200` across two organizations could cross-match. Without effective time, a historical transaction could join the **current customer version** rather than the version valid when the transaction occurred.

### 4.1. Dimension Grain and Uniqueness

Before checking events, ensure:

1. Mandatory reference keys are neither missing nor blank.
2. Two dimension versions sharing `(tenant_id, customer_business_id)` **do not have overlapping effective intervals** when the contract requires strictly one version per instant.
3. Reloads do not duplicate the same version.
4. `customer_sk` (warehouse surrogate key) is unique and stable per version.
5. Versions have trustworthy `valid_from`, `valid_to`; effective time **differs from** load time.

If two reference rows match one event, never use `LIMIT 1` or `MAX(customer_sk)` as a "fix." That is `AMBIGUOUS_REFERENCE`; uncontrolled queries can double-count revenue on JOIN.

## 5. Setting Wait Deadlines and Evidence Requirements

This lesson uses an illustrative policy: **customers may arrive up to 2 hours late from when the order enters staging**.

```text
first_seen_at = 10:00
reference_wait_sla = 2 hours (wall-clock)
deadline_at = 12:00

10:00 - 11:59:59...  dimension absent -> PENDING_REFERENCE
12:00 onward:        dimension absent -> EXPIRED_UNRESOLVED
Any time:            strictly 1 valid version -> RESOLVED
```

**Why use `first_seen_at`/`ingested_at`?** It is a pipeline timestamp the platform knows and controls, suited to measuring wait time inside the platform itself. If the SLA starts from `source_published_at` or business event time, change the formula **deliberately** rather than mixing timestamps in the same metric.

A real-world contract should specify:

| Component | Example |
|---|---|
| `rule_id` | `ORDER_CUSTOMER_REFERENCE` |
| `rule_version` | `1.0.0` |
| `source_event_grain` | `(tenant_id, source_system, event_id)` |
| `reference_key` | `(tenant_id, customer_business_id)` |
| `reference_snapshot_version` | `customer-cdc-snapshot-017` |
| `temporal_match` | Dimension version effective at `order_event_at` |
| `wait_timeout` | `PT2H`, wall-clock |
| `clock_start` | `first_seen_at` |
| `calendar_policy` | 24/7; if counting business hours only, specify calendar version |
| `as_of` | Fixed `Instant` at evaluation |
| `publication_policy` | Do not publish financial facts lacking customer links if rule is mandatory |
| `owner` | Customer data owner and order data owner |
| `evidence` | Manifest/CDC checkpoint, reference feed status, snapshot hash/ID |

The **2-hour** threshold is a teaching example, not a universal standard. For payments or access control, unresolved references may require immediate **BLOCK**. For exploratory analytics, policy may permit logging flagged `UNKNOWN` records for later enrichment, provided no wrong decisions are triggered.

## 6. Handling Strategies and Trade-Offs

| Strategy | Suitable When | Risks to Control |
|---|---|---|
| **Hold in staging/pending** | Link is mandatory and reference is expected shortly | Pending backlog growth, SLA breaches, rising storage/memory costs. |
| **Scheduled retry + CDC-triggered wakeups** | Lag follows source cadence and IDs are idempotent | Retry storms, double processing, starvation, or dropped records after incidents. |
| **Quarantine after timeout** | Wait window expired or critical evidence missing | Fact unpublished; must report impact on completeness and SLA. |
| **Inferred member (temporary derived member)** | Data warehouse allows creating a placeholder for a known business key | Descriptive attributes incomplete; placeholder might be mistaken for a verified record. |
| **Unknown member (generic unknown surrogate)** | Summary reports need fact rows even when dimension cannot yet be assigned | "Unknown" bucket hides errors without metrics and restatement workflows; unsuitable for all consumers. |
| **Immediate rejection** | Mandatory key clearly missing/invalid, authorization, or high-risk transactions | Must ensure not-yet-loaded references are not mislabeled as bad keys. |

### 6.1. Persisting Pending Records and Bounded Retries

A pending system should persist state **durably**, not solely in RAM:

```text
order_id / event_id
tenant_id, source_system, customer_business_id
first_seen_at, deadline_at
last_checked_at, attempt_count, next_retry_at
reference_snapshot_checked, reason_code, state
source_payload_ref / payload_hash
```

Actions:

1. Write events to staging/raw, preserving original keys and payloads.
2. Validate mandatory keys. If invalid, classify separately—do not enter infinite reference retries.
3. If dimension is missing within timeout, place into `PENDING_REFERENCE`.
4. Retry using **bounded backoff**, or trigger when the relevant reference record loads.
5. Once strictly one valid reference is found, pass the event through quality gates and publish via **idempotent** writes.
6. If expired, mark `EXPIRED_UNRESOLVED`, alert/quarantine. Late-arriving references can still recover via **audited replay**, without erasing SLA breach history.

**Avoid busy loops** polling millions of missing keys every second. Index by `tenant_id/customer_business_id` and `next_retry_at`, cap retry counts, manage dead-letter queues, and alert on backlog growth.

### 6.2. How Does an Inferred Member Differ from an Unknown Member?

**Inferred member:** creates a temporary dimension record for a **known business key**, such as `(T1,C-200)`, assigning a stable surrogate key and `is_inferred = TRUE`. When real customer data arrives, enrich attributes per approved policy. Never assume descriptive fields like region, customer tier, or legal status are accurate merely because the key exists.

**Unknown member:** all unresolved references temporarily point to a shared surrogate key, e.g., `customer_sk = 0`. The fact row then has no specific dimension link to `C-200`, so **the original business key and unresolved status** must be stored in a traceable column/table for later repair. Unknown members cannot tell two waiting customers apart if traceability keys are discarded.

With **SCD Type 2**, updating an inferred member must align effective timestamps and history. Never overwrite a dimension record in a way that corrupts historical facts. Any provisional publishing requires versioned rules, consumer consent, and auditing.

**Never create inferred members for untrusted or domain-invalid keys**, as that spawns hard-to-purge "ghost customers." For financial facts or access controls, keep records pending/quarantined until strong evidence arrives.

## 7. PostgreSQL Hands-On Schema

Examples use **PostgreSQL 15+**. The tables below are learning models; production requires partitioning, indexes, access control, transactions, and edit history per organizational standards.

### 7.1. Order Events and Historical Dimensions

```sql
CREATE TABLE stg_order_event (
    batch_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    customer_business_id TEXT,
    order_event_at TIMESTAMPTZ,
    first_seen_at TIMESTAMPTZ NOT NULL,
    amount_vnd NUMERIC(18,2),
    PRIMARY KEY (tenant_id, source_system, event_id)
);

CREATE TABLE dim_customer_history (
    customer_sk BIGINT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    customer_business_id TEXT NOT NULL,
    valid_from TIMESTAMPTZ NOT NULL,
    valid_to TIMESTAMPTZ,
    loaded_at TIMESTAMPTZ NOT NULL,
    is_inferred BOOLEAN NOT NULL DEFAULT FALSE,
    CHECK (valid_to IS NULL OR valid_to > valid_from)
);
```

The sample contract assumes `(tenant_id, source_system, event_id)` is unique **across all time**. If the source guarantees ID uniqueness only per batch, adjust keys to the true namespace; never add `batch_id` to the PK just to legitimize duplicate retries.

`tenant_id`, `source_system`, and `event_id` are declared `NOT NULL` yet could still contain whitespace strings: check `BTRIM(...) = ''` before accepting. An event with `customer_business_id = NULL` must never be coerced into `C-UNKNOWN` and falsely joined into the dimension.

**Historical constraint:** within `(tenant_id,customer_business_id)`, `[valid_from,valid_to)` intervals must not overlap if the system requires strictly one version per instant. Row-level `CHECK` **cannot prevent overlaps across two rows**; add exclusion constraints/tests and detect `AMBIGUOUS_REFERENCE` at runtime.

### 7.2. Why Not Put a Direct FK on Early-Arriving Data?

If you add `stg_order_event.customer_business_id → dim_customer_history.customer_business_id` right on ingestion, business-valid records will be rejected **solely due to load order**.

Proper understanding of FK behavior:

- `FOREIGN KEY` fits when the referenced table is complete and parent keys are governed; checks can be deferred to transaction commit with `DEFERRABLE`, yet **cannot be deferred 10 minutes or 2 hours past transaction commit**.
- In SCD2, `customer_business_id` is usually **non-unique** across versions; a direct FK on business key cannot enforce effective-time conditions.
- `fact_orders.customer_sk` can carry an FK to `dim_customer_history.customer_sk` **after resolution**; staging/pending retains business keys until surrogate keys exist.
- Dropping FKs altogether to "let data in" without equivalent quality gates makes referential integrity defects invisible.

The typical solution is **separating the asynchronous landing zone** from the **quality-committed fact layer**.

## 8. SQL: Classifying References at Evaluation Time

Suppose parameter `$1` is `batch_id` and `$2` is the **shared `as_of` timestamp** for a single evaluation run. Only evaluate events received at or before that cutoff. Illustrative wait limit is **2 hours from `first_seen_at`**.

```sql
WITH checked AS (
    SELECT
        o.batch_id,
        o.tenant_id,
        o.source_system,
        o.event_id,
        o.customer_business_id,
        o.order_event_at,
        o.first_seen_at,
        o.first_seen_at + INTERVAL '2 hours' AS deadline_at,
        m.match_count,
        m.only_customer_sk
    FROM stg_order_event AS o
    CROSS JOIN LATERAL (
        SELECT
            COUNT(*) AS match_count,
            MIN(d.customer_sk) AS only_customer_sk
        FROM dim_customer_history AS d
        WHERE d.tenant_id = o.tenant_id
          AND d.customer_business_id = o.customer_business_id
          AND o.order_event_at >= d.valid_from
          AND (
              d.valid_to IS NULL
              OR o.order_event_at < d.valid_to
          )
          AND d.loaded_at <= $2::TIMESTAMPTZ
          AND d.is_inferred IS FALSE
    ) AS m
    WHERE o.batch_id = $1
      AND o.first_seen_at <= $2::TIMESTAMPTZ
),
classified AS (
    SELECT
        *,
        CASE
            WHEN tenant_id IS NULL
              OR BTRIM(tenant_id) = ''
              OR source_system IS NULL
              OR BTRIM(source_system) = ''
              OR event_id IS NULL
              OR BTRIM(event_id) = ''
              OR customer_business_id IS NULL
              OR BTRIM(customer_business_id) = ''
                THEN 'INVALID_KEY'
            WHEN order_event_at IS NULL
                THEN 'INVALID_EVENT_TIME'
            WHEN match_count > 1
                THEN 'AMBIGUOUS_REFERENCE'
            WHEN match_count = 1
                THEN 'RESOLVED'
            WHEN $2::TIMESTAMPTZ < deadline_at
                THEN 'PENDING_REFERENCE'
            ELSE 'EXPIRED_UNRESOLVED'
        END AS reference_status
    FROM checked
)
SELECT
    tenant_id,
    source_system,
    event_id,
    customer_business_id,
    reference_status,
    match_count,
    CASE
        WHEN reference_status = 'RESOLVED'
        THEN only_customer_sk
        ELSE NULL
    END AS resolved_customer_sk,
    first_seen_at,
    deadline_at
FROM classified
ORDER BY tenant_id, source_system, event_id;
```

### 8.1. Why Is This Query More Than Just a LEFT JOIN?

- `CROSS JOIN LATERAL` with `COUNT(*)` returns **one aggregated outcome per event**, even when zero dimensions match; thus orders are never multiplied in classification output.
- `match_count > 1` catches **overlapping SCD2 versions**, rather than picking an arbitrary customer SK.
- `MIN(customer_sk)` extracts the ID only when **`match_count = 1`**. When multiple matches exist, `MIN` is ignored; never use it to resolve ambiguity.
- `loaded_at <= as_of` prevents using dimensions **loaded much later** when reconstructing past evaluations. Still, dimension records must be **immutable/historized**: if updates overwrite rows in place, `loaded_at` alone cannot reproduce old snapshots.
- `d.is_inferred IS FALSE`: this lesson treats only **verified real** references as `RESOLVED`. If policy permits inferred members, emit a separate **`PROVISIONAL`** status rather than merging into resolved.
- If input data has untrusted timestamps or orders updated backward in time, apply pre-check rules. `NULL` in `order_event_at` must not be interpreted as a missing customer.
- The query **does not prove** `EXPIRED_UNRESOLVED` is a bad key: it only indicates wait timeout. `CONFIRMED_INVALID` requires confirmation from an authoritative source.

In production, index `dim_customer_history(tenant_id, customer_business_id, valid_from)` and pending scheduling columns; scope queries to finalized batches/snapshots to bound cost.

### 8.2. Newly Arriving Reference Data Changes Outcomes

For `O-101 → C-200`:

```text
order.first_seen_at        10:00
order.order_event_at       09:58
customer.valid_from        09:40
customer.loaded_at         10:12

as_of = 10:05 -> match_count = 0 -> PENDING_REFERENCE
as_of = 10:15 -> match_count = 1 -> RESOLVED
```

The difference between the two evaluations is **the reference finished loading**, not that two customers existed or order data changed. If `loaded_at=12:30` against a 12:00 deadline, at 12:05 it is `EXPIRED_UNRESOLVED`; at 12:35 it can resolve via replay, **yet the SLA breach must remain in history**.

## 9. SQL: Checking Time-Overlapping Dimensions

Before resolving historical references, verify whether multiple versions are concurrently effective:

```sql
SELECT
    a.tenant_id,
    a.customer_business_id,
    a.customer_sk AS customer_sk_a,
    b.customer_sk AS customer_sk_b,
    a.valid_from AS a_from,
    a.valid_to AS a_to,
    b.valid_from AS b_from,
    b.valid_to AS b_to
FROM dim_customer_history AS a
JOIN dim_customer_history AS b
  ON a.tenant_id = b.tenant_id
 AND a.customer_business_id = b.customer_business_id
 AND a.customer_sk < b.customer_sk
 AND tstzrange(a.valid_from, a.valid_to, '[)')
     && tstzrange(b.valid_from, b.valid_to, '[)')
ORDER BY a.tenant_id, a.customer_business_id;
```

In PostgreSQL, `tstzrange(start, NULL, '[)')` models an unbounded upper interval, matching `valid_to IS NULL`. The query finds **overlapping effective intervals**; never drop the time columns and simply count duplicate business keys, since multiple SCD2 versions per customer are not inherently wrong.

If a customer has two overlapping intervals, **do not publish affected orders** to an arbitrary customer version. Fix SCD2 or resolve via authoritative rules first, then rerun.

## 10. Persisting Evaluation Results and the Pending Queue

For traceability, do not store only resolved rows. Maintain **append-only per-run audits** alongside **current operational state**.

### 10.1. Per-Check Audit Table

```sql
CREATE TABLE dq_reference_evaluation (
    run_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    checked_at TIMESTAMPTZ NOT NULL,
    rule_version TEXT NOT NULL,
    reference_snapshot_id TEXT NOT NULL,
    reference_status TEXT NOT NULL,
    match_count BIGINT,
    resolved_customer_sk BIGINT,
    deadline_at TIMESTAMPTZ,
    reason_code TEXT,
    PRIMARY KEY (run_id, tenant_id, source_system, event_id),
    CHECK (reference_status IN (
        'RESOLVED', 'INVALID_KEY', 'INVALID_EVENT_TIME',
        'PENDING_REFERENCE', 'EXPIRED_UNRESOLVED',
        'CONFIRMED_INVALID', 'AMBIGUOUS_REFERENCE', 'UNKNOWN_CHECK'
    )),
    CHECK (
        resolved_customer_sk IS NULL
        OR reference_status = 'RESOLVED'
    )
);
```

Each `run_id` must bind to an `as_of`, source snapshot, dimension version, SQL/Java build, and policy. **Never overwrite old run audit rows** when a reference arrives later; create a new run and store `supersedes` or `resolved_from_run_id` links when needed.

### 10.2. Pending Queue Keyed by Immutable Business Key

```sql
CREATE TABLE dq_reference_pending (
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    customer_business_id TEXT NOT NULL,
    first_seen_at TIMESTAMPTZ NOT NULL,
    deadline_at TIMESTAMPTZ NOT NULL,
    next_retry_at TIMESTAMPTZ NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    current_state TEXT NOT NULL,
    last_checked_at TIMESTAMPTZ,
    PRIMARY KEY (tenant_id, source_system, event_id),
    CHECK (deadline_at >= first_seen_at),
    CHECK (attempt_count >= 0)
);
```

**An event has one current pending state**, yet can have many audit entries. When retry time arrives:

1. Claim a batch of events using transactions/row locks or visibility-timeout queues.
2. Re-check the dimension snapshot and effective time.
3. If resolved, **publish idempotently** and transition state to resolved in a consistent transactional workflow.
4. If unresolved and not expired, advance `next_retry_at` per backoff policy.
5. If expired, set state to expired and emit alerts/quarantine.
6. When new reference CDC arrives, wake up events waiting on matching `(tenant_id, customer_business_id)`.

In PostgreSQL, `SELECT ... FOR UPDATE SKIP LOCKED` allows multiple workers to claim queue items concurrently. This coordinates work yet **does not automatically ensure exactly-once** writes to external systems. Use idempotency keys, unique constraints on facts, and outbox/controlled retry patterns where needed.

## 11. Measuring Reference Quality Metrics

### 11.1. Counts by Status and Source

Suppose `dq_reference_evaluation` stores complete outcomes for **a single run** over the exact denominator of events in the batch. Using `$1` for `run_id`:

```sql
SELECT
    source_system,
    COUNT(*) AS evaluated_rows,
    COUNT(*) FILTER (
        WHERE reference_status = 'RESOLVED'
    ) AS resolved_rows,
    COUNT(*) FILTER (
        WHERE reference_status = 'PENDING_REFERENCE'
    ) AS pending_rows,
    COUNT(*) FILTER (
        WHERE reference_status = 'EXPIRED_UNRESOLVED'
    ) AS expired_rows,
    COUNT(*) FILTER (
        WHERE reference_status = 'AMBIGUOUS_REFERENCE'
    ) AS ambiguous_rows,
    COUNT(*) FILTER (
        WHERE reference_status IN (
            'INVALID_KEY', 'CONFIRMED_INVALID'
        )
    ) AS invalid_reference_rows,
    COUNT(*) FILTER (
        WHERE reference_status = 'UNKNOWN_CHECK'
    ) AS unknown_check_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE reference_status = 'RESOLVED'
        ) / NULLIF(COUNT(*), 0), 4
    ) AS resolved_pct_of_evaluated
FROM dq_reference_evaluation
WHERE run_id = $1
GROUP BY source_system;
```

If a run only stores **failing** rows and drops passing rows, `resolved_pct` will be wrong. Before computing ratios, confirm every event was evaluated **exactly once** across consistent scope, status, run, and source; otherwise also measure `evaluation_coverage` against the full source set.

### 11.2. Recommended Metric Suite

| Metric | Denominator / Meaning |
|---|---|
| `raw_event_rows` | Total source events in finalized batch/snapshot |
| `invalid_business_key_rows` | Rows missing/invalid tenant or reference code |
| `eligible_reference_rows` | Rows with valid reference keys and timestamps |
| `resolved_reference_rows` | Rows finding **strictly one** valid target |
| `pending_reference_rows` | Rows waiting, not yet expired |
| `expired_unresolved_rows` | Rows past wait deadline |
| `confirmed_invalid_rows` | Rows confirmed bad code by authoritative source |
| `ambiguous_reference_rows` | Rows matching more than one dimension version |
| `unknown_reference_check_rows` | Missing snapshot/checkpoint or check error |
| `pending_age_p95_minutes` | p95 duration from `first_seen_at` to `as_of` for pending rows |
| `reference_resolution_latency_p95` | p95 wait time until reference resolved, over resolved rows only |
| `source_to_fact_key_mismatch` | Source keys improperly processed or orphan/duplicated facts |
| `quarantine_rows`, `recovered_after_deadline_rows` | Quality impact and post-SLA recovery |

Example rates:

```text
resolved_pct
    = 100 × resolved_reference_rows / eligible_reference_rows

pending_pct
    = 100 × pending_reference_rows / eligible_reference_rows

expired_unresolved_pct
    = 100 × expired_unresolved_rows / eligible_reference_rows
```

When `eligible_reference_rows = 0`, rate is **NOT_MEASURED/UNKNOWN**. Never treat zero records as `100% integrity` if the source was expected to produce events. Denominators may differ by metric definition; always retain **numerator, denominator, rule version, as_of, and slice**, not percentages alone.

### 11.3. 10,000-Row Example

A batch has **10,000** order events:

| State | Rows |
|---|---:|
| `INVALID_KEY` | 20 |
| `RESOLVED` | 9,850 |
| `PENDING_REFERENCE` | 100 |
| `EXPIRED_UNRESOLVED` | 25 |
| `AMBIGUOUS_REFERENCE` | 5 |
| **Total** | **10,000** |

Events with valid keys for referential evaluation equal **9,980** (assuming valid timestamps). Hence:

- `resolved_pct = 9850 / 9980 × 100 ≈ 98.6974%`.
- `pending_pct = 100 / 9980 × 100 ≈ 1.0020%`.
- `expired_unresolved_pct = 25 / 9980 × 100 ≈ 0.2505%`.
- `ambiguous_pct = 5 / 9980 × 100 ≈ 0.0501%`.
- `invalid_key_pct_on_raw = 20 / 10000 × 100 = 0.20%`.

**Do not lump pending into confirmed invalid** to inflate "defect" numbers, and never lump pending into resolved to inflate "pass" numbers. These are distinct operational states that transition over time.

## 12. End-to-End Reconciliation After Late References Arrive

Resolving the customer key is just one step. You must guarantee after retries that **every source event is processed strictly once**, with no duplicate revenue or dropped rows:

```text
Raw events (unique key) ────────► Staging
                                    │
                         ┌──────────┴─────────┐
                         ▼                    ▼
                      RESOLVED          PENDING / QUARANTINE
                         │                    │
                         ▼              reference arrives later
                       FACT ◄────────────── replay
                         │
                  reconcile keys + amounts + SLA
```

If `fact_order` is expected to hold **one row per accepted event**, reconcile raw/staging → fact by key:

```sql
-- fact_order(tenant_id, source_system, event_id,
--            customer_sk, amount_vnd, ...)
SELECT
    o.tenant_id,
    o.source_system,
    o.event_id,
    COUNT(f.event_id) AS fact_occurrences
FROM stg_order_event AS o
LEFT JOIN fact_order AS f
  ON f.tenant_id = o.tenant_id
 AND f.source_system = o.source_system
 AND f.event_id = o.event_id
WHERE o.batch_id = $1
GROUP BY o.tenant_id, o.source_system, o.event_id
HAVING COUNT(f.event_id) <> 1;
```

**Do not use this query to demand facts for still-pending rows:** filter explicitly to the publication-eligible set and reconcile against the accepted/quarantined ledger. For pending rows, `fact_occurrences=0` can be **policy-compliant**. Add a **fact → source** anti-join to catch orphan facts, verify key uniqueness in each table, and compare `SUM(amount_vnd)` across the same accepted set.

When dimensions arrive later and replay runs:

1. Verify the dimension version matches effective time, not merely the latest version.
2. Upsert the fact using idempotency key `(tenant_id, source_system, event_id)`.
3. Never add revenue twice because a retry reprocessed the same event.
4. If the fact previously pointed to an inferred/unknown member, update the link under restatement policy while keeping before/after audit trails.
5. Record resolution timestamp and whether the deadline was exceeded without retroactively rewriting SLA history.

## 13. Java 17+: Classifying References Against Dimension History

The Java example below does not touch a database; it receives dimension versions **already loaded and visible at `asOf`**, applying the same logic as the SQL query. `Duration.ofHours(2)` is an illustrative wait threshold.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Objects;

public final class LateReferenceClassifier {
    public enum State {
        RESOLVED, PENDING_REFERENCE, EXPIRED_UNRESOLVED,
        INVALID_KEY, INVALID_EVENT_TIME, AMBIGUOUS_REFERENCE
    }

    public record OrderRef(
        String tenantId,
        String sourceSystem,
        String eventId,
        String customerBusinessId,
        Instant eventAt,
        Instant firstSeenAt
    ) {}

    public record CustomerVersion(
        long customerSk,
        String tenantId,
        String customerBusinessId,
        Instant validFrom,
        Instant validTo,
        Instant loadedAt,
        boolean inferred
    ) {}

    public record Result(
        State state,
        Long customerSk,
        long matchCount,
        Instant deadlineAt
    ) {}

    private static boolean blank(String value) {
        return value == null || value.isBlank();
    }

    private static boolean validAt(
            CustomerVersion dim, Instant eventAt, Instant asOf) {
        return dim != null
            && !dim.inferred()
            && dim.validFrom() != null
            && dim.loadedAt() != null
            && !dim.validFrom().isAfter(eventAt)
            && (dim.validTo() == null
                || eventAt.isBefore(dim.validTo()))
            && !dim.loadedAt().isAfter(asOf);
    }

    public static Result classify(
            OrderRef order,
            List<CustomerVersion> dimensions,
            Instant asOf,
            Duration waitLimit) {

        Objects.requireNonNull(order);
        Objects.requireNonNull(dimensions);
        Objects.requireNonNull(asOf);
        if (waitLimit == null || waitLimit.isNegative())
            throw new IllegalArgumentException("Invalid waitLimit");

        if (blank(order.tenantId())
                || blank(order.sourceSystem())
                || blank(order.eventId())
                || blank(order.customerBusinessId())) {
            return new Result(State.INVALID_KEY, null, 0, null);
        }
        if (order.eventAt() == null
                || order.firstSeenAt() == null
                || order.firstSeenAt().isAfter(asOf)) {
            return new Result(State.INVALID_EVENT_TIME, null, 0, null);
        }

        Instant deadline = order.firstSeenAt().plus(waitLimit);
        long matches = 0;
        Long sk = null;

        for (CustomerVersion dim : dimensions) {
            if (dim != null
                    && order.tenantId().equals(dim.tenantId())
                    && order.customerBusinessId()
                        .equals(dim.customerBusinessId())
                    && validAt(dim, order.eventAt(), asOf)) {
                matches++;
                sk = dim.customerSk();
            }
        }

        if (matches > 1)
            return new Result(
                State.AMBIGUOUS_REFERENCE, null, matches, deadline
            );
        if (matches == 1)
            return new Result(State.RESOLVED, sk, 1, deadline);

        return new Result(
            asOf.isBefore(deadline)
                ? State.PENDING_REFERENCE
                : State.EXPIRED_UNRESOLVED,
            null, 0, deadline
        );
    }

    public static void main(String[] args) {
        OrderRef order = new OrderRef(
            "T1", "WEB", "E-101", "C-200",
            Instant.parse("2026-12-10T02:58:00Z"),
            Instant.parse("2026-12-10T03:00:00Z")
        );

        CustomerVersion customer = new CustomerVersion(
            2001, "T1", "C-200",
            Instant.parse("2026-12-10T02:40:00Z"),
            null,
            Instant.parse("2026-12-10T03:12:00Z"),
            false
        );

        System.out.println(classify(
            order, List.of(customer),
            Instant.parse("2026-12-10T03:05:00Z"),
            Duration.ofHours(2)
        ).state()); // PENDING_REFERENCE

        System.out.println(classify(
            order, List.of(customer),
            Instant.parse("2026-12-10T03:15:00Z"),
            Duration.ofHours(2)
        ).state()); // RESOLVED
    }
}
```

**Limitations:**

- The illustrative code does not enforce **immutable dimension snapshots**, unique `customer_sk`, non-overlapping SCD2 intervals, or clock synchronization; those belong in the data layer.
- Java uses `String.isBlank()` while SQL uses `BTRIM()`; across differing Unicode/locale setups, normalize under a **shared contract** and cross-test SQL/Java before deployment.
- `Result.RESOLVED` only asserts **strictly one matching reference exists**, not that customer attributes or order amounts are **business-accurate**.
- The example does not perform transactions, retry queuing, or fact publishing. Production needs those layers with idempotency and audit.
- If the reference feed fails or snapshots are unready, never pass an empty dimensions list and mark all orders `PENDING_REFERENCE`. Return `UNKNOWN_CHECK` at the orchestration layer since the check lacks evidence.

## 14. Incident Workflow and Quality Gates

### 14.1. Usage-Driven Gates

| Consumer | Illustrative Policy | Decision |
|---|---|---|
| Facts serving billing, customer entitlements | Every order must have a verified customer, right tenant, right effective time | **BLOCK/quarantine** while unresolved; never use unknown members for sensitive decisions. |
| Aggregate analytics dashboards accepting partial data | May bucket `UNKNOWN` and restate later | **WARN**, disclose pending counts, monetary impact, and usage caveats. |
| Raw event store | Must preserve payload, trace keys, and timestamps | Allow **raw write**, yet do not declare referential integrity passed. |
| Historical backfill | Must use dimension snapshot/version matching historical time | Evaluate under `BACKFILL` run mode with separate SLA tracking. |

Never offset customer-linking defects on financial transactions with a high aggregate "quality score." Thresholds and exceptions require approvers and versioning.

### 14.2. Runbook for Sudden Pending Spikes

1. **Verify classification:** is it `INVALID_KEY`, `PENDING`, `EXPIRED`, or `AMBIGUOUS`? Are metrics computed on a closed batch and shared snapshot?
2. **Isolate cohort:** slice by tenant, source, reference code, CDC version, arrival time, age, and latest reference update.
3. **Inspect reference pipeline:** stopped connectors, CDC lag, schema changes, JOIN mapping bugs, clock skew, or inverted load order.
4. **Reconcile authoritative source:** did the key exist at business time; does the reference feed have complete manifests/watermarks; is a source complete?
5. **Act per policy:** wait with bounds, trigger retries, quarantine, or request source fix. Never assign a different surrogate key just to clear the gate.
6. **Fix/recover:** reload the right dimension version, fix effective intervals, wake pending rows by key, and replay idempotently.
7. **Reconcile:** preserve full event set, verify 1:1 facts over accepted set, no monetary inflation or duplicate keys, confirm resolved-reference rate.
8. **Prevent recurrence:** alert on pending p95, expired counts, reference lag, feed heartbeats, recovery duration, and source remediation effectiveness.

Record `run_id`, `rule_version`, `reference_snapshot_id`, `as_of`, owner, evidence link, affected rows/amounts, and recovery timestamp. When late references arrive, report the new result while preserving **the old evaluation** and **SLA-breach incident** for audit.

## 15. Worked Practice Exercises

Suppose a pipeline receives **10,000** order events in a closed batch. **20** events lack customer keys. Among the remaining **9,980** events, at evaluation time:

| Reference State | Events |
|---|---:|
| `RESOLVED` | 9,850 |
| `PENDING_REFERENCE` | 100 |
| `EXPIRED_UNRESOLVED` | 25 |
| `AMBIGUOUS_REFERENCE` | 5 |

The contract uses composite key `(tenant_id, customer_business_id)`, SCD2 lookup at `order_event_at`, and a **2-hour wait from `first_seen_at`**. Order `O-101` arrives at 10:00, with a customer version effective from 09:40 and loaded at 10:12. Order `O-102` arrives at 10:00 yet its customer arrives at 12:30. Another order carries code `C-900` in tenant T2; the dimension only contains `(T1, C-900)`.

**Questions:**

1. Compute `resolved_pct`, `pending_pct`, and `expired_unresolved_pct` over the 9,980 valid keys. Why not use 10,000 as the denominator without explanation?
2. What are `O-101`'s states at 10:05 and 10:15? Why did it change?
3. What are `O-102`'s states at 12:05, and at 12:35 after the customer loads? May the breach history be deleted?
4. May `(T2, C-900)` join to `(T1, C-900)`?
5. If two SCD2 records for the same customer overlap at order time, should the larger surrogate key be chosen?
6. Why can a key not be declared `CONFIRMED_INVALID` merely because its timeout expired?
7. List at least six metadata fields and three checks required when replaying resolved pending orders.
8. If business rules allow inferred members, what risks must be controlled?

### Reference Answers

1. `9850/9980 × 100 ≈ 98.6974%` resolved; `100/9980 × 100 ≈ 1.0020%` pending; `25/9980 × 100 ≈ 0.2505%` expired. Additionally `5/9980 ≈ 0.0501%` ambiguous and 20 `INVALID_KEY` rows out of 10,000. The denominators answer **two distinct questions**: key completeness/validity vs. referential resolution among eligible candidates.
2. At 10:05, no dimension is visible → **PENDING_REFERENCE**. At 10:15, strictly one customer version exists, effective before the order occurred → **RESOLVED**.
3. `O-102`'s deadline is **12:00**. At 12:05, customer is absent → **EXPIRED_UNRESOLVED**. At 12:35, it can resolve and replay per policy, yet **audit and incident records** for the 12:00 breach must remain.
4. **No.** `tenant_id` is part of the key. Cross-tenant matching is a severe accuracy error and potential security breach.
5. **No.** Two matches mean `AMBIGUOUS_REFERENCE`. Fix the dimension/version data rather than picking `MAX(customer_sk)` to hide overlaps.
6. Timeout only proves **it was not resolved on time**. Confirming invalidity requires authoritative confirmation that the key does not exist/is out of scope or complete reference snapshot evidence.
7. Retain `run_id`, `rule_id/version`, `tenant_id`, `source_system`, `event_id`, `customer_business_id`, `order_event_at`, `first_seen_at`, `deadline_at`, `as_of`, `reference_snapshot_id`, `customer_sk`, and `reason_code`. On replay: **verify event-key uniqueness, reconcile accepted/quarantine/fact row counts, and compare monetary sums**; also enforce SCD2 and idempotency conditions.
8. Track `is_inferred`, original business key, approver/scope, never treat unverified descriptive attributes as truth, finalize versions by effective time, and restate facts properly. Never create inferred customers for source codes confirmed invalid.

## 16. Key Takeaways

**A reference not yet found is not automatically a bad reference.** In asynchronous pipelines, define **composite keys, namespaces, and effective timestamps**, keep source events safe, classify **INVALID / PENDING / EXPIRED / RESOLVED / AMBIGUOUS / UNKNOWN**, enforce **versioned wait deadlines**, and handle via retry, quarantine, or inferred/unknown members **when business-approved**. When reference data arrives later, resolve the right version, replay idempotently, and reconcile **keys, row counts, monetary totals, statuses, and SLAs**. The goal is not merely getting a `JOIN` to return a row, but **linking the right entity at the right point in time without losing or duplicating data while preserving a full audit trail**.
