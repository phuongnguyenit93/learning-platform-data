# Detecting Data Correctness and Freshness Issues

> **Chapter:** Incident Detection  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT  
> **Focus:** Recognizing when data is **wrong, missing, inconsistent, or stale** even while APIs return HTTP 200, jobs report `SUCCESS`, and CPU/RAM look normal; connecting this evidence to triage, impact classification, Incident Command, recovery, and blameless postmortems.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **correctness**, **freshness**, **completeness**, **consistency**, and **timeliness** in data pipelines and application services.
2. Build data-quality metrics tied to **user journeys**, instead of checking only process liveness, HTTP 2xx responses, or error-free job exits.
3. Design checks for **business invariants**, source-to-target reconciliation, watermarks, update lag, missing/duplicate records, and late-arriving data.
4. Set alert thresholds aligned with service quality objectives (SLI/SLO) per region, partition, or key customer cohort; handle low traffic and **missing measurement data**.
5. Triage using metrics, logs, traces, content-checking synthetics, and support/partner evidence; coordinate safe mitigation for bad data to prevent widening blast radius.
6. Verify recovery via business outcomes and reconciliation, then translate systemic causes and detection blind spots into runbooks, tests, and drills.

## 2. "Green" Services Serving Wrong Data to Users

Suppose a revenue reporting dashboard API returns 200 in 120 ms, the database responds normally, and the scheduler logs job `SUCCESS`. Yet after a consumer silently skips update messages, one branch's revenue report misses 15% of transactions for 40 minutes. All standard technical signals remain green; for decision makers, the report is untrustworthy.

Similar failures occur when:

- Product prices update quickly on the site yet show the **wrong currency** after a conversion-rule change.
- An access-control system exposes the wrong tenant's data: **a correctness bug and potentially a security incident**.
- Search returns syntactically valid results while **missing newly published documents** because indexing lags.
- An order API returns `202 Accepted`, yet some orders **never transition to completed**.
- Report totals sum accurately over present rows while **missing an entire partition**.
- Caches return HTTP 200 very fast with **outdated** data.

These are silent degradations: users receive responses that look valid, yet the value or timing violates the service contract.

**Detection must shift from "did the system respond?" to "did users receive accurate, complete, and timely data?"** Infrastructure metrics remain useful for root-cause hunting, but cannot replace output-quality measurement.

## 3. Distinguishing Dimensions of Data Quality

| Dimension | Verification Question | Failure Example | Viable Measurement |
| --- | --- | --- | --- |
| **Correctness / accuracy** | Do values reflect truth per business rules? | Wrong total amount, incorrect payment state | Ratio of records passing invariant checks and reconciliation against authoritative source |
| **Freshness** | Is data updated close enough to the latest eligible change? | Report displays data from 50 minutes ago | Snapshot age, lag between eligible source data and published data |
| **Completeness** | Are all expected records, fields, and partitions present? | Missing 200 orders from one region | Ratio of source records/batches arrived at target; key/sequence/watermark checks |
| **Consistency** | Do replicas or views agree under the consistency contract? | Order API shows `completed`, report shows `pending` | Divergence across read models after allowable sync window |
| **Uniqueness / idempotency** | Is a business event counted the exact number of times? | Retries create two payment rows | Duplicate business key count, repeated side effects, reconciliation results |
| **Timeliness** | Does the job produce results before the business deadline? | End-of-day report arrives after settlement cutoff | Ratio of batches/journeys finishing before deadline |
| **Validity** | Does data conform to schemas and value domains? | Negative item quantities, invalid timestamps | Ratio of records passing schema/range/constraint checks |

**Freshness does not guarantee correctness:** a newly updated report can still be wrong. **Correctness does not guarantee freshness:** yesterday's data may be accurate for yesterday yet useless today. **Completeness alone does not prove correctness:** having all 1,000 rows with wrong totals is still an incident.

These properties do not substitute for each other; each service should prioritize the failure modes that genuinely harm users and define matching SLIs and thresholds.

### 3.1. Eventual Consistency Does Not Equal Failure

Many distributed systems allow replicas, search indexes, or data warehouses to lag behind the source. Divergent states **within an agreed lag bound** may be expected behavior by design. Treat it as degradation only when:

- Lag exceeds what users need or operational commitments promise.
- Outcomes violate forbidden invariants, such as double charges or cross-tenant reads.
- The system marks data complete when it is actually incomplete.
- Delay prevents a critical journey from finishing before its deadline.

Checks must therefore account for the system's **consistency model and deadlines**, rather than alerting whenever source and target momentarily differ.

## 4. Defining Data Contracts from User Journeys

The first step is not picking a monitoring tool, but describing **acceptable outcome conditions**.

| Journey | Which Data Must Be Correct? | How Fresh Must It Be? | Verifying Authority |
| --- | --- | --- | --- |
| Payments | Amount, currency, charge count, final status | Result visible within transaction deadline | Transaction system and payment provider reconciliation |
| Inventory management | Sellable stock count, reservation state | Fresh enough to avoid overselling | Authoritative stock ledger |
| Executive reporting | Transaction set, total revenue, posting date, unit | e.g., updated within 10 minutes | Source system and reconciliation table |
| Search | Valid content, accurate permissions, no missing published items | e.g., new docs searchable within 5 minutes | Document source and search index checks |
| Identity and permissions | Access rights match current state | Revocations take effect within required window | Identity system and policy store |

Timeframes in the table are **educational examples**. Real contracts must be agreed upon with product owners, data owners, engineering, and business risk stakeholders.

A minimal data-quality specification should state:

1. **Observation unit:** an order, record, event, batch, or snapshot.
2. **Authoritative source:** transaction table, ledger, partner, raw event log, or system of record.
3. **Acceptance criteria:** which keys and states must match, allowed tolerances, exception rules.
4. **Time bounds:** when data falls due, sync window, and acceptable event-time delay.
5. **Scope:** region, partition, tenant group, pipeline, version, or input source.
6. **Ownership and response:** who receives alerts, who can halt publication or remediate.
7. **Verification evidence:** target-side measurement and independent cross-check confirming remediation.

Avoid generic "data quality = 99%" metrics that hide where the 1% error lives, what harm it causes, or which dataset was actually tested.

## 5. Defining Correctness SLIs

### 5.1. Valid-Record Ratio SLIs

Given a set of \(N\) records **eligible for checking and past due**, where \(G\) records have accurate values, states, and business relationships:

\[
\mathrm{Correctness\ SLI}=\frac{G}{N}
\]

Corresponding error ratio:

\[
\mathrm{Incorrect\ ratio}=\frac{N-G}{N}
\]

**Mandatory requirement:** \(N\) must be determined without depending solely on the very system that may be dropping records. Checking only rows that reached the warehouse can make a completely missing partition look 100% accurate. Always pair correctness with a **completeness SLI** or source event counts.

Example:

- Source confirms **10,000 transactions** for a closed period.
- Target holds **9,800 transactions**; of those 9,800, **50** rows have wrong values.
- You cannot conclude "99.49% accurate" from \(9{,}750/9{,}800\) while ignoring 200 missing rows.
- Report separately: **completeness = 9,800/10,000 = 98%**, **correctness on present rows = 9,750/9,800 ≈ 99.49%**; and explicitly note **250 source transactions lack an accurate target record** if the 200 missing and 50 wrong sets are disjoint.

### 5.2. Business Invariants

**Invariants** are rules that must hold across data or state transitions, for example:

- One `payment_id` has only **one effective payment outcome**; retries never create an unintended second charge.
- Order total equals line items plus fees and taxes after applying rounding rules.
- A `completed` order never contains line items belonging to another tenant.
- Available stock never goes negative if business rules forbid backorders.
- `refunded` payment records must reference a real transaction and carry a valid state classification.
- All published records must conform to a supported schema version.
- Reports at time \(T\) must share consistent cutoffs and exclusion policies.

Invariants can be checked at write time, read time, or via independent reconciliation jobs. Critical safety rules should be enforced **near the write path** via constraints, transactions, permission checks, and idempotency; downstream monitoring checks do not replace prevention.

### 5.3. Schema, Domain, and Consistency Checks

| Check | Example | Limitation |
| --- | --- | --- |
| **Schema/contract** | Required `currency` field, integer `amount_minor` | Schema-valid records can still carry wrong prices |
| **Range/domain** | `quantity >= 0`, status in allowed set | Cannot catch wrong values that remain within valid bounds |
| **Uniqueness** | No duplicate business keys per source rules | Requires handling updates, refunds, and history rows |
| **Referential integrity** | Every `order_item` references an existing `order` | Eventual consistency may cause brief sync gaps |
| **Cross-system reconciliation** | Totals/transaction keys in ledger and report match per cutoff | Requires aligned cutoffs, currency, timezones, reversals |
| **Sample audit** | Compare random sample against secondary source | Can miss rare bugs; results must state sample size and coverage |

Reconciling two replicas sharing the **same buggy logic** can report "matched" even when both are wrong. Pick evidence sources with **adequate independence**, such as transaction ledgers, signed raw records, or third-party settlements, and validate the checks themselves.

## 6. Data Freshness: Distinguishing Timestamps

Asynchronous event pipelines involve multiple timestamps:

```text
10:00:00  event_time            When the business event occurred at source
10:00:02  ingested_at           System received the event
10:00:10  processed_at          Worker finished computation
10:00:12  published_at          Record/report became ready at target
10:00:20  visible_at            Users can view the result
10:04:00  checked_at            Monitoring ran verification
```

Each lag metric answers a different question:

| Measure | Illustrative Calculation | Question Answered |
| --- | --- | --- |
| **Ingestion delay** | `ingested_at - event_time` | How late did events enter the pipeline? |
| **Processing delay** | `processed_at - ingested_at` | How long did queuing and processing take? |
| **Publication delay** | `published_at - processed_at` | How long until data was published? |
| **End-to-end visibility delay** | `visible_at - event_time` | How long until users saw the update? |
| **Snapshot age** | `checked_at - snapshot_as_of` | How old is the cutoff reflected in the current snapshot? |
| **Source-to-target lag** | `source_watermark - target_watermark` | How far behind confirmed source progress is the target? |

**Caution:** `event_time` originates from sources and can suffer wrong timezones, clock skew, late arrival, or edits. Do not treat raw timestamp subtraction as absolute proof without clear clock conventions and semantics. Where source clocks are untrusted, check sequence numbers, commit offsets, or server-assigned timestamps.

### 6.1. Watermarks and Late-Arriving Data

In stream processing, a **watermark** estimates the event-time threshold beyond which most late events are expected to have arrived under the configured lateness policy. A watermark **does not strictly guarantee zero late events**. It lets the system decide when to close windows and how to handle subsequent late arrivals.

Example:

- An order occurs at 10:00 but arrives in the stream at 10:03.
- The 10:00–10:01 report window allows 5 minutes of lateness.
- Closing early at 10:01 drops data; holding windows too long delays user reports.
- Quality contracts must define **publication deadlines**, **late-event handling**, **conditions for restating published figures**, and **historical mutability tolerance**.

When checking completeness, compare only cohorts **due for reconciliation** per agreed watermarks/cutoffs. Never flag events legitimately still in flight as lost data.

### 6.2. When the Source Has No New Events

An alert saying "no new record published in 15 minutes" can false-alarm when the source legitimately **generated zero events** during those 15 minutes. Distinguish:

- **Genuine data lag:** source has new events or a due batch that the target has not reflected.
- **Legitimately idle source:** no new transactions occurred; the target cannot fabricate fake records.
- **Broken source:** producer lost its heartbeat and stopped emitting events despite active business activity.
- **Broken measurement:** exporter/collector stopped sending metrics; dashboards went blind.
- **Snapshot with business TTL:** even when idle, users may need confirmation that periodic snapshots are still being verified.

Accurate alerting requires **expected update schedules**, independent heartbeats, recorded source event counts, or source watermarks. Subtracting "now minus last event timestamp" is not enough for every pipeline.

## 7. SLIs for Freshness, Timeliness, and Completeness

### 7.1. Event-Based Freshness SLI

If every valid source event must appear at the target within deadline \(D\):

\[
\mathrm{Freshness\ SLI}=
\frac{\text{eligible events visible at target within }D}
{\text{total eligible source events due for evaluation}}
\]

This is a **per-event** SLI. For streams with retries, updates, and late events, attach business IDs or versions so one logical event is never counted twice. Track each event's final state, mark overdue events as late, and define how subsequent corrections are accounted for.

### 7.2. Snapshot-Based Freshness

For batch-published reports, define:

- `expected_publish_at`: scheduled publication time.
- `published_at`: when the new snapshot was confirmed ready.
- `snapshot_as_of`: source data cutoff reflected and finalized.
- `checked_at`: monitoring check timestamp.

A snapshot published at 10:05 that covers data only up to 09:00 is **newly published yet stale in content**. Check both **publication time** and the **source cutoff covered by the snapshot**.

Example snapshot SLO: *"99.5% of valid reporting periods are published within 10 minutes after cutoff, containing complete data up to the stated cutoff."* This SLO pairs **timeliness** with **content completeness**. Checking only job exit status lets an empty report appear compliant.

### 7.3. Completeness and Reconciliation SLIs

For each finalized batch/cohort:

\[
\mathrm{Completeness}=
\frac{\text{valid source events present exactly once at target}}
{\text{valid source events expected at target}}
\]

Supplement with **reconciliation pass rate** per batch, plus count and amount deltas:

\[
\Delta_{\mathrm{count}}=N_{\mathrm{source}}-N_{\mathrm{target}}
\]

\[
\Delta_{\mathrm{amount}}=
\mathrm{SUM}_{\mathrm{source}}-\mathrm{SUM}_{\mathrm{target}}
\]

Align cutoffs, status definitions, currencies, and refund/cancel policies; matching totals **do not prove row-level accuracy** because errors can cancel out. For high-risk transactions, reconcile by keys, versions, or permissioned discrepancy lists.

## 8. Hands-On SQL Reconciliation

Assume two hypothetical tables:

- `source_orders`: finalized transactions from the authoritative source.
- `report_orders`: corresponding records published in the read model.
- Both store `region`, `batch_id`, `order_id`, `amount_minor_units`, `status`.

For batches **past due** sharing the same cutoff, an illustrative PostgreSQL query:

```sql
WITH src AS (
    SELECT region, batch_id,
           COUNT(*) AS n,
           SUM(amount_minor_units) AS total_amount
    FROM source_orders
    WHERE status = 'confirmed'
      AND batch_id IN ('batch-001', 'batch-002')
    GROUP BY region, batch_id
),
dst AS (
    SELECT region, batch_id,
           COUNT(*) AS n,
           SUM(amount_minor_units) AS total_amount
    FROM report_orders
    WHERE status = 'confirmed'
      AND batch_id IN ('batch-001', 'batch-002')
    GROUP BY region, batch_id
)
SELECT
    COALESCE(src.region, dst.region) AS region,
    COALESCE(src.batch_id, dst.batch_id) AS batch_id,
    COALESCE(src.n, 0) AS source_count,
    COALESCE(dst.n, 0) AS report_count,
    COALESCE(src.n, 0) - COALESCE(dst.n, 0) AS count_delta,
    COALESCE(src.total_amount, 0) AS source_total,
    COALESCE(dst.total_amount, 0) AS report_total,
    COALESCE(src.total_amount, 0)
      - COALESCE(dst.total_amount, 0) AS amount_delta
FROM src
FULL OUTER JOIN dst
    ON src.region = dst.region
   AND src.batch_id = dst.batch_id;
```

**Limitations of this query:**

1. It compares aggregates by batch/region and misses **individual order bugs** when errors offset each other.
2. `COUNT(*)` can be inflated by target duplicates; add a **`order_id` uniqueness** check.
3. Filtering both tables by `confirmed` can hide status mismatches; query key-level status divergence separately.
4. Hardcoded `batch_id` values here are illustrative; production queries should select from a table of batches **ready for reconciliation**, excluding in-flight batches.
5. If post-cutoff edits or refunds exist, align versions/commit boundaries and adjustment rules.
6. Control query permissions and load on production sources; for large datasets, use batch summary tables and bounded detail checks.

A query detecting duplicate orders in the read model:

```sql
SELECT region, batch_id, order_id, COUNT(*) AS copies
FROM report_orders
WHERE batch_id IN ('batch-001', 'batch-002')
GROUP BY region, batch_id, order_id
HAVING COUNT(*) > 1;
```

Emit mismatch counts as **aggregated metrics** by pipeline/region/batch type linked to permissioned audit reports. Never put `order_id` or customer details into metric labels.

## 9. Metrics and Alerts for Data Freshness

### 9.1. Suggested Instrumentation Model

| Illustrative Metric | Type | Meaning | Sensible Labels |
| --- | --- | --- | --- |
| `data_last_successful_publish_timestamp_seconds` | Gauge | Timestamp of last valid published dataset | `pipeline`, `region` |
| `data_published_source_watermark_seconds` | Gauge | Source milestone fully reflected at target | `pipeline`, `region` |
| `data_source_watermark_seconds` | Gauge | Source milestone ready for reconciliation | `pipeline`, `region` |
| `data_validation_outcomes_total` | Counter | Passed and failed validation checks/records | `pipeline`, `region`, `result` |
| `data_reconciliation_mismatch_total` | Counter | Verified mismatch count | `pipeline`, `region`, `category` |
| `data_expected_records` and `data_observed_records` | Gauge | Source vs. target size of finalized batches | `pipeline`, `region`, `batch_type` |
| `data_pipeline_heartbeat_timestamp_seconds` | Gauge | Last pipeline heartbeat timestamp | `pipeline`, `region` |

**Metric names are examples only**; finalize emission points, update timing, and semantics before implementation. Avoid unbounded `batch_id` labels on long-lived metrics; use job metadata and permissioned logs to drill down.

### 9.2. Alerting on Stale Snapshots

If a pipeline is **designed to publish a valid snapshot at least every 5 minutes**, measure time since last publication:

```promql
time() -
data_last_successful_publish_timestamp_seconds{
  pipeline="orders-report"
}
```

Example alert condition **over 10 minutes**:

```promql
(
  time() -
  data_last_successful_publish_timestamp_seconds{
    pipeline="orders-report"
  }
) > 600
```

This alert tracks **time since last publish**. It is meaningful only if snapshots follow that regular schedule; it does not prove the snapshot's contents are accurate or complete.

### 9.3. Alerting When Source Progress Outpaces Target

When matching source and target watermarks exist, grouped by pipeline/region:

```promql
(
  data_source_watermark_seconds{pipeline="orders-report"}
  -
  data_published_source_watermark_seconds{pipeline="orders-report"}
) > 300
```

This illustrates alerting on **watermark lag over 5 minutes**; it does not directly measure user-facing latency. Both watermarks must share identical definitions and labels; negative values indicate clock skew or mismatched semantics. In stream systems, a watermark pausing when zero events arrive can still be normal.

### 9.4. Validation Failure Ratio

Given a validation counter with `result="good|bad"`:

```promql
sum by (pipeline, region) (
  rate(data_validation_outcomes_total{result="bad"}[15m])
)
/
sum by (pipeline, region) (
  rate(data_validation_outcomes_total[15m])
)
```

To use this as an SLI/alert, ensure a **representative denominator**, consistent per-unit classification, and no accidental double-counting. Failure ratios computed solely over data that **arrived** must be paired with independent completeness checks.

### 9.5. Missing Measurement Data

If the exporter stops emitting, snapshot-age or error-ratio expressions may **return no series**. Add explicit checks:

```promql
absent_over_time(
  data_last_successful_publish_timestamp_seconds{
    pipeline="orders-report",
    region="region-c"
  }[15m]
)
```

This expression checks **one specific expected series**. With multiple regions, enumerate expected regions explicitly; a pipeline-wide absent check will miss a single silent region. Complement with `up`, scrape, collector, heartbeat age, and outside-in synthetic checks.

**Never infer "no samples = 0 errors."** When telemetry disappears, flag the blind spot and verify independently.

## 10. Designing Alerts by Impact and Risk

A correctness flaw can be severe even on a small number of records; conversely, data delayed a few seconds may stay well within the designed SLO. Separate signal tiers:

| Signal | Example | Handling |
| --- | --- | --- |
| **Severe correctness failure** | Billing bug, cross-tenant write, duplicate charge | Urgent escalation per policy; isolate risk, preserve evidence |
| **Widespread freshness SLO breach** | On-time reporting failing repeatedly across regions | Page on-call when critical journeys suffer; apply mitigation |
| **Local staleness** | One partition serving a small group lags 20 minutes | Check cohort and criticality; open incident if risk is significant |
| **Completeness drop** | One closed batch misses 5% of records | Trigger reconciliation, restrict publication of incomplete data, identify affected users |
| **Slow degradation** | Mismatch rate creeping upward steadily | Owned investigation ticket; track error budget and trend |
| **Predictive overload/lag** | Queue age nearing deadline before breaching SLI | Early warning to shed load; does not always require paging |
| **Missing telemetry** | Validation/heartbeat metrics vanish | Restore monitoring coverage, verify via independent sources |

### 10.1. Connecting SLIs/SLOs and Error Budgets

If an SLO targets **99.9% of valid updates published on time** over 30 days, allowed misses equal 0.1%. At an observed 2% late rate:

\[
\mathrm{burn\ rate}=\frac{0.02}{0.001}=20\times
\]

Burn rate measures **error budget consumption for the defined SLO**, but is valid only when numerator and denominator capture all expected updates, including updates that never arrived at the target. Short/long window alerts reduce noise. Never use burn rate to automatically assign severity for billing errors, cross-tenant exposure, or irreversible data loss: those require dedicated escalation paths, potentially after **a single credible signal**.

### 10.2. Setting Thresholds Around Schedules and Expected Times

For a daily batch running at 00:00 UTC:

- "Nothing published in 10 minutes" pages all day if the batch runs once every 24 hours.
- A better alert is **expected batch not finalized by 00:30 UTC**.
- Holidays, planned maintenance, or idle sources require published operational calendars/policies.
- An on-time publish failing checksum or completeness checks **must not count as a success**.

Never set thresholds on a raw timestamp without understanding publication schedules and source conditions.

## 11. Combining Metrics, Logs, Traces, and User-Perspective Checks

### 11.1. Four Complementary Sources

| Source | Answers What? | Example Usage for Bad/Stale Data |
| --- | --- | --- |
| **Metrics/SLIs** | Magnitude, scope, trend, impact thresholds | Freshness by region, batch mismatch count, valid/invalid ratios |
| **Structured logs** | Processing events and reasons | `schema_validation_failed`, `late_event_dropped`, `checkpoint_committed` |
| **Distributed traces** | Path and latency across stages | API → queue → transformer → storage → materialized view; spot slow or broken hops |
| **Content-verifying synthetics / canaries** | Do external users see accurate, fresh data? | Create safe test event, wait until deadline, query API, verify value/snapshot version |
| **Domain reconciliation** | Does business truth match? | Reconcile transaction keys, missing/duplicate rows, and monetary totals |

Synthetics checking only `GET /health` or HTTP 200 **do not verify data content**. Good checks use controlled fixtures to validate values, versions, and update deadlines without writing real transactions that cause unwanted side effects.

### 11.2. End-to-End Pipeline Correlation

```mermaid
flowchart LR
  A[Authoritative Source] --> B[Event / CDC]
  B --> C[Broker / Queue]
  C --> D[Transformer / Consumer]
  D --> E[Materialized View / Warehouse]
  E --> F[User API / Dashboard]
  A --> R[Independent Reconciliation]
  E --> R
  B --> M[Watermarks, Throughput, Schema Checks]
  C --> M
  D --> M
  E --> M
  F --> S[Content & Freshness Synthetics]
  R --> I[Incident Signal]
  M --> I
  S --> I
  I --> IC[On-Call / Incident Command]
```

Structured event logs should carry sanitized diagnostic context: `service`, `pipeline`, `region`, `partition`, `schema_version`, `batch_id`, `event_type`, `event_time`, `processed_at`, `checkpoint`, and `trace_id` where helpful. Never put transaction IDs, emails, tokens, or sensitive payloads into metric labels or shared incident channels. Only authorized accounts should look up individual records in log/audit systems.

Traces across asynchronous flows can break; propagate trace context or use span links where supported. Still, **one healthy trace does not prove pipeline completeness**: pair tracing with source record counts and watermarks.

## 12. Triage Workflow for Suspected Wrong or Stale Data

```mermaid
flowchart TD
    A[Quality SLI Drop / Reconciliation Mismatch / User Report] --> B[Capture Symptom and Scope]
    B --> C{Are Measurement Sources Trustworthy?}
    C -- No --> D[Check Exporters, Collectors, Heartbeats, Independent Sources]
    D --> E[Identify Authoritative Source, Cutoff, and Closed State]
    C -- Yes --> E
    E --> F[Isolate Region, Pipeline, Partition, Batch, Version]
    F --> G[Compare Source vs Target by Watermark and Deadline]
    G --> H[Logs, Traces, Queue Lag, DLQ, Deploys/Changes]
    H --> I{Risk / Impact Requires Incident?}
    I -- Yes --> J[IC Coordinates, Preserves Data, Mitigates Safely]
    I -- Monitor --> K[Assign Owner and Re-verification Time]
    J --> L[Controlled Backfill / Replay / Rollback]
    L --> M[Re-reconcile, Synthetics, Cohort SLI]
    M --> N{Data Accurate, Complete, and Fresh Again?}
    N -- No --> G
    N -- Yes --> O[Communicate, Close Incident, Postmortem]
    K --> G
```

### 12.1. Ten-Step Workflow

1. **Describe the symptom:** are users seeing wrong values, missing rows, or stale snapshots? Gather sanitized examples, timestamps, and specific products.
2. **Determine impact:** how many transactions/batches/users, which regions/tenants/partitions, what decisions depend on the data, and the risk of continued publication.
3. **Verify telemetry reliability:** are metrics updating, probes running, jobs heartbeating, or are counters resetting / denominators zero?
4. **Lock comparison boundaries:** identify the authoritative source and which cutoffs/batches/versions are actually due; avoid comparing target data not yet expected to finalize.
5. **Separate correctness from freshness:** has data not arrived yet, arrived corrupted, or arrived fine while users hit a stale cache?
6. **Narrow scope:** pipeline, region, partition, `schema_version`, consumer group, provider, app version, deploy timestamps, and differences between healthy and failing cohorts.
7. **Trace the pipeline:** queue lag, DLQ, retries, checkpoints, schema-rejection logs, transform/store/publish traces, backpressure.
8. **Escalate as needed:** assess risk, activate Incident Command and security/data-integrity paths if relevant; assign investigation and communications owners.
9. **Mitigate safely:** display data-warning banners, halt publication of bad slices, revert to the latest verified good snapshot with its timestamp, roll back configs, or run controlled replays.
10. **Verify recovery:** independent reconciliation passes; completeness, correctness, freshness, and cohort synthetics meet targets over a representative window; backlogged consequences are resolved or covered by an active plan.

You do not need proven root cause before reducing ongoing harm. Still, for critical transactional data, know the exact **side effects before replaying, rolling back, or backfilling**.

### 12.2. Signals That Commonly Mislead Investigators

- Job `SUCCESS` proves only process exit; it does not prove finalized output accuracy.
- Queue depth = 0 can stem from consumers **wrongly acking** or dropping events.
- HTTP 200 and low latency can come from stale caches.
- Constant target row counts can hide corrupted edits or missing new cohorts.
- 100% validation pass rate at the target hides records **that never reached the target**.
- Frozen source watermarks can reflect a legitimately idle source **or** a broken producer.
- A 5-minute global window can hide a low-volume yet business-critical partition.
- Synthetics using the same buggy logic/data as "ground truth" create false greens.

## 13. Case Study: Revenue Report Missing and Stale After Consumer Change

### 13.1. Context

An e-commerce system publishes near-real-time regional revenue reports. The source is the **finalized transaction ledger**; events flow through a broker, transformer, and read model. Internal SLO: during active source periods, updates must appear in reports within 10 minutes; closed batches must reconcile exactly on transaction count and monetary total per currency.

A new consumer configuration slows down `region-c` partition processing while dropping certain status-adjustment events due to an unsupported schema. The reporting API still returns 200 and p95 latency does not budge.

**All timestamps and figures below are hypothetical for learning.**

| Time | Observation | Interpretation |
| --- | --- | --- |
| **09:00** | All regional reports reconcile accurately; lag under 3 minutes | Baseline |
| **09:05** | New consumer version rolled out regionally | Change marker; not proof of cause |
| **09:12** | `region-c` source watermark at 09:10, target watermark at 09:00 | Target lags 10 minutes behind source progress |
| **09:15** | Regional freshness alert breaches threshold; HTTP 200 dashboard stays green | First signal of degraded data experience |
| **09:18** | Support receives ticket: "report missing this morning's transactions" | User evidence; cross-check against source |
| **09:21** | Closed batch reconciliation: source 1,000 rows, target 980 rows; total amount off by 4.2% | Both completeness and correctness are broken, not just freshness |
| **09:24** | Consumer logs show `unsupported_schema_version` on affected partition; DLQ climbs | Hypothesis: consumer change drops events |
| **09:30** | IC assigns investigation, data lead, support, comms; blocks publishing "data complete" status | Prevents users making decisions on bad data |
| **09:38** | Controlled consumer rollback after compatibility check; idempotent DLQ replay with checkpointing | Controlled mitigation |
| **09:50** | Target watermark catches up; reconciled count hits 1,000; monetary totals match cutoff | Correctness and completeness evidence recovered |
| **10:05** | Content-checking synthetics for `region-c` pass consecutively; support confirms no new bad reports | Confirms user experience, updates residual status |

### 13.2. Analyzing Signals and Decisions

**At 09:15:** regional data age/lag surfaced the incident while HTTP 200 remained flat. Freshness SLO risk is evident; verify whether `region-c` actually produced new source events.

**At 09:21:** closed-batch reconciliation shows **20/1,000 rows missing**, i.e., 98% completeness in that cohort. A **4.2%** monetary discrepancy is a distinct correctness signal; never assume 2% missing rows means only 2% revenue discrepancy, since transaction amounts vary widely.

**At 09:24:** schema logs strengthen the consumer-change hypothesis; inspect versions, DLQ, and data lineage before locking in root cause.

**At 09:30:** if users rely on reports for decisions, clearly state that `region-c` data is under verification, display the latest trustworthy `as_of` timestamp, and allow fallback to an older verified snapshot **only if known safe**. Never claim all regions are broken.

**At 09:50:** matching counts and totals provide strong evidence, yet check transaction keys/duplicates and core invariants to rule out offsetting errors. Before moving to recovery, test real read journeys via API/UI rather than watching consumer liveness alone.

### 13.3. Postmortem Findings to Capture

- How could the pipeline report `SUCCESS` or HTTP 200 while missing a partition?
- Were source-to-target watermark alerts and **post-cutoff** reconciliation in place?
- Did canary deploys track `schema_version` and regional DLQ rates?
- Did guardrails block marking data "complete" when quality checks failed?
- Did replay runbooks enforce duplicate protection and side-effect safety?
- Between initial impact, detection, assignment, and recovery, where did missing data cause delays?

Postmortems must examine **system design and decisions under real-time uncertainty**, never blaming individuals for "missing a metric" when monitoring lacked proper instrumentation.

## 14. Safe Mitigation, Data Repair, and Recovery Verification

Detecting bad data is only half the incident. Improper repair can trigger a second outage, especially with financial transactions, inventory, access permissions, and irreversible actions.

### 14.1. Choosing Remediation by Failure Mode

| Scenario | Options to Consider | Safety Conditions to Verify |
| --- | --- | --- |
| Stale snapshot while prior version is accurate | Temporarily display explicit `as_of` or revert to verified snapshot; remove "real time" label | Prior snapshot remains fit for purpose; users see exact lag |
| Consumer incompatible with new schema | Controlled rollback/forward fix; quarantine unparseable messages | Schema/state compatibility, checkpoints, lossless non-duplicate replay |
| Partition left unassigned | Rebalance assignments, restore consumers, backfill gap | Partition boundaries and source offsets verified |
| Wrong billing/inventory data | Halt new side effects, isolate affected transactions, reconcile against authoritative source | Idempotency, audit trail, business approval for adjustments |
| DLQ growing | Fix root cause, then rate-limited replay | Event ordering, retry limits, deduplication, watch for repeat errors |
| Stale search index | Partial reindex or build fresh index and swap traffic | Fresh data complete and permissions accurate; never cut over to unverified index |
| Corrupted read model while ledger is sound | Rebuild read model from consistent log/source | Snapshot/cutoff established, zero lost updates during rebuild |

**Never fix data with ad-hoc bulk deletes or unconditional replays** just to turn dashboards green. Require a plan specifying authoritative source, scope, backups/restore points, checkpoints, idempotency, rollback plan, audit logs, independent verification, and required approvals.

### 14.2. Recovery Criteria Are Multi-Dimensional

A data incident should close only when:

1. **Correctness:** invariants and authoritative reconciliations return to acceptable levels, with no unaddressed severe errors.
2. **Freshness:** target progress catches up to source within threshold; displayed snapshots carry accurate `as_of` timestamps and are no longer stale.
3. **Completeness:** affected cohorts/partitions/batches have been audited, with no unowned missing or duplicate records.
4. **Experience:** content-reading synthetics, user-facing APIs, and live reports display accurate results—not merely running workers.
5. **Residual impact:** event backlogs, DLQs, pending transactions, and previously exposed wrong data/decisions have remediation or communication plans.
6. **Observability reliability:** monitoring stays active and quality remains stable across a window suited to the update cadence.

Do not declare "full recovery" merely because new bad rows stopped generating while incorrect published data remains live. You may transition into a tracked remediation phase with clear owners and update schedules per organizational policy.

## 15. Impact Classification and Communication in Incident Command

### 15.1. Base Severity on Consequences

Never derive severity from a single mismatch percentage. Weigh:

- **Criticality:** does the data drive billing, healthcare, access control, safety, settlements, or informational dashboards?
- **Error type:** wrong value, dropped records, staleness, cross-tenant mixup, duplicate side effects.
- **Scale:** transaction/batch/user count, affected regions/tenants/providers, historical reach, downstream dependents.
- **Duration:** time since impact started; is corruption still spreading?
- **Reversibility:** can wrong data be auto-corrected, or has it already caused double charges, bad decisions, or external disclosures?
- **Obligations and risk:** security policies, contracts, regulatory rules, and dedicated escalation paths.

A single cross-tenant write demands appropriate security handling even with a 99.999% global SLI. Conversely, 1-minute freshness lag on a system allowing 10 minutes is typically not an incident.

### 15.2. Response Role Split

| Role | Data-Related Responsibilities |
| --- | --- |
| **On-call / service owner** | Inspect alert, verify symptom, engage data owner, run initial triage |
| **Data owner / domain expert** | Identify authoritative source, invariants, cutoffs, reconciliation plan, business consequences |
| **Incident Commander** | Lock severity, mitigation goal, task owners, timeline, update cadence, closure criteria |
| **Pipeline / database engineer** | Inspect schemas, messages, watermarks, DLQs, replication; execute controlled rollback/replay |
| **Communications / support** | State which features/data may be wrong, verified scope, workarounds; update users/partners |
| **Security / privacy (when relevant)** | Handle unauthorized access, data leaks, evidence preservation, compliance obligations |

In smaller teams, one person may wear multiple hats; decisions carrying bulk data-modification risk must still have an explicit accountable approver.

### 15.3. Sample Non-Overclaiming Communication

```text
We are verifying the completeness and freshness of transaction
reports in region-c starting around 09:10. Some displayed figures may
not yet reflect all recent transactions; other regions have not shown
this symptom within our checks so far.

Operations has temporarily marked affected reports as under verification
and source reconciliation. If you must finalize figures before the next
update, please reference the "data as of" timestamp shown on the report
or contact support.

Next update: [timestamp, timezone].
```

This is an illustrative template. Real updates must rely strictly on **confirmed evidence** and approved safe workarounds. Never announce data loss or confirmed root cause prematurely.

## 16. Sample Runbook: Suspected Wrong, Missing, or Stale Data

```text
TRIGGER
- Correctness SLI drops or business invariant is violated
- Source-to-target reconciliation mismatch past valid cutoff
- Freshness / source-to-target lag breaches SLO
- Missing partition / DLQ spike / schema validation failure
- User/partner reports wrong business outcome

INITIAL TRIAGE
1. Identify journey, wrong data, timestamps, and affected cohort.
2. Verify metrics are still updating, batch schedule, watermarks.
3. Establish source of truth, cutoff, and eventual consistency window.
4. Reconcile counts, business keys, values, duplicates, statuses.
5. Compare healthy vs failing regions/partitions/versions.
6. Inspect logs/traces, source offsets, queue lag, DLQ, deploy timeline.

ESCALATE
- If correctness risks financial harm, data loss, or cross-tenant access:
  trigger urgent/specialist path per policy.
- Incident Commander aligns severity, owners, and comms channel.

MITIGATE
- Restrict publication of suspect data; show as_of timestamp and warning.
- Evaluate rollback / failover / rebuild / replay options.
- Preserve audit trail, snapshots, checkpoints; enforce idempotency.
- Track both new impact and backlogged cases.

RECOVER
- Source-to-target reconciliation passes within closed boundaries.
- Freshness/completeness/correctness meet targets across cohorts.
- User-facing synthetics read accurate results.
- DLQ, backlog, historical bad rows have owners and resolution states.
- Approve closure criteria and update stakeholders.

FOLLOW UP
- Finalize timeline for impact/detection/mitigation/recovery.
- Blameless postmortem; add SLIs, contract tests, canaries.
- Assign action items with owners, due dates, acceptance criteria.
- Drill schema mismatch, idle source, and missing telemetry scenarios.
```

## 17. Hands-On Exercise: Inventory Appears Fresh Yet Records Are Missing

### 17.1. Prompt

A retail platform has an authoritative inventory system and a user-facing search index. Update flow SLO: at least 99.9% of eligible inventory changes appear in search results **within 5 minutes**, measured over a 30-day window.

**Hypothetical** metrics at 10:30:

| Check | region-a | region-b |
| --- | ---: | ---: |
| Valid source updates due for reconciliation | 10,000 | 2,000 |
| Updates present exactly once in index | 9,995 | 1,920 |
| Updates reaching index within 5 minutes | 9,990 | 1,900 |
| Snapshot age displayed in API | 2 minutes | 1 minute |
| HTTP 5xx | 0.1% | 0.1% |
| `indexer` reports `SUCCESS` | Yes | Yes |

Some `region-b` customers report in-stock items cannot be found or ordered. Logs show a group of updates rejected under a new schema; current monitoring lacks per-region alerts. Search caches just refreshed, keeping `snapshot_age` in `region-b` very low.

**Tasks:**

1. Distinguish **completeness**, **timeliness/freshness SLI**, and **snapshot age**; compute both regions' ratios.
2. Explain why low snapshot age, low API 5xx, and job `SUCCESS` fail to prove `region-b` is healthy.
3. Identify the authoritative source and method to check key, version, and count discrepancies; explain how to avoid flagging updates not yet due.
4. Propose per-region metrics and alerts, including missing-data detection and idle-source handling.
5. Draft a triage plan, incident-declaration criteria, and safe mitigation options.
6. Specify recovery verification criteria and two owned postmortem improvements.

### 17.2. Suggested Answers

**Question 1.** For finalized data:

- `region-a`: completeness \(9{,}995/10{,}000=99.95\%\); timeliness \(9{,}990/10{,}000=99.9\%\).
- `region-b`: completeness \(1{,}920/2{,}000=96\%\); timeliness \(1{,}900/2{,}000=95\%\).

Both SLIs differ in numerator: completeness checks whether updates are **present exactly once** at reconciliation; timeliness checks whether they arrived **within the 5-minute deadline**. The hypothetical figures classify the same eligible set consistently to prevent miscounting.

**Question 2.** Low snapshot age shows only that the cache refreshed recently; it does not prove the index ingested all source updates. The API can return 200 with missing entries, and a job finishing `SUCCESS` may have dropped events.

**Question 3.** The authoritative source is the finalized inventory ledger/transaction log. Reconcile by SKU/site/version or update key per contract across partitions past the cutoff/watermark; check duplicates and offsetting updates. Never flag updates still inside their grace period as missing.

**Question 4.** Track `inventory_update_outcomes_total{region,result}` with `good/bad` and bounded `region` labels; add source-to-index watermarks, mismatch counts, DLQ/schema failures, and exporter heartbeats. Synthetics should verify a known test SKU's searchability and orderability via a safe test account. An idle source generating zero updates is handled separately via heartbeats and expected schedules.

**Question 5.** Verify search/order journey impact, slice `region-b`, inspect schema deploys, consumers, DLQ, and missing updates. Once buyable items are unsearchable or wrong stock causes significant harm, open an incident per policy; consider rolling back the indexer/halting rollout, rebuilding, or replaying missing updates **only after verifying idempotency and version ordering**.

**Question 6.** Reconcile due updates per region, confirm content-checking synthetics pass, verify SLIs recover, drain DLQ/missing updates, and instruct support to update affected users. Postmortem actions should add schema canaries and per-region completeness checks with owners, due dates, and a drill.

### 17.3. Follow-Up Question

Why can alerting on `time() - last_publish_timestamp` misfire in systems where data changes only when transactions occur?

**Hint:** If the source has zero new transactions, publishing nothing for an hour can be completely normal. You need to know when the source actually has **updates due**, snapshot schedules, heartbeats, or source watermarks, plus a way to tell if the producer/telemetry died. Freshness must reflect business needs and data contracts, not merely "new data every minute."

## 18. Operational Readiness Checklist

- [ ] Critical journeys define **accurate, complete, fresh, and timely** data from the user's side.
- [ ] Every pipeline specifies an authoritative source, cutoffs/watermarks, and consistency/lag rules.
- [ ] Correctness SLIs document eligible scope, verification methods, sample sizes, and coverage.
- [ ] Completeness detects source records that are due yet **never reached the target**.
- [ ] Freshness separates event time, publish time, snapshot `as_of`, and user-visible time.
- [ ] Telemetry slices by meaningful region, partition, or feature without leaking personal data in labels.
- [ ] Checks cover schemas, duplicate keys, business invariants, reconciliation, and outside-in journeys.
- [ ] Alerts account for legitimately idle sources, late batches, missing samples, lost exporters/collectors, and late arrivals.
- [ ] Alerts provide owners, dashboards, runbooks, evidence links, and high-risk escalation paths.
- [ ] Triage identifies ground truth, cutoffs, affected cohorts, recent changes, logs/traces, and DLQs.
- [ ] Any rollback, replay, or backfill checks **idempotency, event order, checkpoints, permissions, and side effects**.
- [ ] Recovery criteria verify correctness, completeness, freshness, synthetics, and residual consequences.
- [ ] User communications clarify which data is suspect, trustworthy cutoffs, and next update times.
- [ ] Blameless postmortems create owned action items for detection, runbooks, data tests, and drills.

## 19. Key Takeaways

**A fast system returning zero HTTP 5xx errors can still serve wrong or stale data.** Detecting data incidents requires checks anchored in **authoritative sources and business contracts**: right values, no gaps/duplicates, sufficient freshness, and on-time publication. Compare along shared cutoffs/watermarks, segment along independent failure boundaries, monitor telemetry health, and verify from the user's side. When impact hits, data accuracy is part of recovery: Incident Command coordinates safe reconciliation, mitigation, and restoration, communicates confidence levels transparently, and turns detection blind spots into concrete runbooks and drills.
