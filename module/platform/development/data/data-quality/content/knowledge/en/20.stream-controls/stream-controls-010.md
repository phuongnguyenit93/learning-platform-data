# Handling Backpressure and Check-Capacity Degradation

## Learning Objectives

After this lesson, learners can:

1. Explain **backpressure** in data streams and distinguish it from **source latency, consumer lag, output bottlenecks, growing state memory, and reference service overload**.
2. Distinguish **data processing capacity** from **the capacity to complete quality checks** across the six dimensions: **completeness, validity, accuracy, consistency, uniqueness, and timeliness**.
3. Use **bounded** queues, concurrency limits, credits/rate-limiting mechanisms, pausing and resuming consumption, traffic shaping, partitioning, and work prioritization **without losing traceability**.
4. Design **controlled degradation policies**: classify mandatory rules, deferrable rules, inconclusive results, reviews, replays, and provisional data products; **never report PASS when rules have not run**.
5. Define **budgets for processing capacity, latency, backlog, checkpoints, data deadlines, and reference sources**, and identify when the system risks running out of memory or exceeding message retention.
6. Properly handle **offsets/acks, at-least-once + idempotency, retries, dead-lettering, checkpoints, and transactions/outbox** so that overload does not drop or duplicate records.
7. Practice with **PostgreSQL** to persist evidence for each stream window/session, compare received/checked/pending/quarantined record counts, detect missing rules, and monitor backlog, lag, and degradation state.
8. Practice with **Java 17+** to build a worker model with a bounded queue and explicit rejection policy; preserve source/record identifiers, ack only after processing/result persistence is confirmed, and detect overload.
9. Build runbooks, alerts, incident testing, recovery, and auditing for **stream data quality** following fail-closed principles at critical release gates.

**Context:** This lesson belongs to the **Stream Controls** chapter of the **DATA_QUALITY** module. The module focuses on data profiling, rules, metrics, anomaly detection, defective data handling, and pipeline monitoring using **SQL/Java**; quality must be evaluated across all six dimensions rather than format alone. The direct topic is **backpressure and check-capacity degradation** when incoming data volume exceeds the capacity to ingest, validate, store evidence, or release.

> **Core principle:** Under overload, a system may **run slower, throttle, pause, offload work to a durable queue, or publish provisionally with labels and authorization**. It must never turn **"unchecked"** into **"passed"**, lose source records, lose evidence, or silently bypass mandatory control gates.

## 1. Scenario: 10,000 Events/Second Arriving at a System Checking Only 6,000

A continuous stream of orders arrives from a broker:

```text
Incoming rate                   = 10.000 events/second
Full DQ validation throughput   =  6.000 events/second
Net backlog growth              =  4.000 events/second
Configured in-memory queue     = 60.000 events
```

If the rates are treated as **steady** and the queue is **initially empty**, the theoretical time to fill is:

\[
t_{\mathrm{fill}}
=\frac{60\,000}{10\,000-6\,000}
=15\ \text{seconds}.
\]

This is an **illustrative approximation**, excluding burst variance, message size, partition skew, GC, retry overhead, and producer throttling. A 60,000-record queue does not guarantee 15 seconds of protection under all conditions.

If the system tries to keep accepting unboundedly:

- Memory grows, GC slows down, or out-of-memory occurs.
- Slow checks and reference lookup timeouts increase retry attempts.
- Consumer lag grows; data misses its usability deadline or exceeds broker retention.
- Workers may commit offsets before saving DQ evidence, causing **loss of re-validation capability**.
- High-volume groups/partitions monopolize resources and starve critical groups.

Two wrong "fixes":

```text
if overloaded:
    skip_all_quality_rules()
    label_output("PASS")  # WRONG: turns unchecked into PASS

if overloaded:
    commit_source_offset()
    drop_message()       # WRONG: loses data and lineage
```

The right solution depends on the system contract: **apply backpressure upstream when possible, limit inflight work, guarantee durable storage, track unchecked record counts, and use inconclusive quality states**. If a data product allows provisional data, it must explicitly state `PROVISIONAL`, coverage level, missing checks, and the approved policy/owner.

### 1.1. When Infrastructure Finishes Processing Before Checks Finish

Suppose there are 10,000 messages:

| Processing category | Messages | Meaning |
| --- | ---: | --- |
| All rules checked and passed | 5,800 | `PASS` per snapshot and policy |
| All rules checked and violated | 200 | `FAIL/QUARANTINED` |
| Durably saved for later validation | 3,500 | `PENDING_VALIDATION` |
| Retrying due to reference timeout | 500 | `EVALUATION_ERROR/REFERENCE_NOT_READY` per evidence |
| **Total** | **10,000** | Requires consistent grain/identity across groups |

The system **must not** report a pass rate of `5800/6000=96.67%` as if all 10,000 had been checked. It may report **the PASS rate among the 6,000 conclusively evaluated records**, but must display **coverage 6,000/10,000=60%** and **4,000 inconclusive records**. If the unchecked group contains more errors, the true rate of the entire population can differ substantially.

On the same record, some rules may have finished while others have not. In that case, total `evaluated_record_n` must be defined against the **applicable mandatory rule set**; never treat "ran one rule" as "record fully validated".

## 2. What Is Backpressure and Which Way Does It Flow?

**Backpressure** is the mechanism by which a **downstream** processing layer signals or enforces limits on an **upstream** layer so that the rate of introducing new work does not exceed safe processing/storage capacity. It can take the form of:

- A consumer **reducing how many messages it fetches** or pausing specific partitions.
- A request/response server returning `429/503` with an explicit retry policy instead of holding unbounded requests.
- Reactive Streams allowing a subscriber to **request only N items** and request no more until processing completes.
- A producer receiving slowdown signals via queue fullness, credits, or rate limits.
- The system halting checkpointing/publishing when the evidence store does not confirm durable writes.

**Backpressure does not simply mean "increase queue size."** A larger queue only **relocates and delays when overload happens**. It can absorb short bursts, but does not resolve a sustained gap between arrival rate and service rate.

### 2.1. Bottleneck Diagram

```mermaid
flowchart LR
    P["Producers"] --> B["Broker / durable log"]
    B --> C["Consumer poll / in-flight credits"]
    C --> Q["Bounded validation queue"]
    Q --> V["DQ validators"]
    V --> R["Reference lookups"]
    V --> E["Evidence + result store"]
    E --> O["Release gate / output"]
    R -. "reference latency" .-> V
    E -. "write latency / errors" .-> V
    Q -. "queue full" .-> C
    C -. "pause or limit intake" .-> B
```

Pressure can originate in many places: slow validation rules, overloaded reference store, congested findings sink, broker partition loss, CPU/GC, or blocked downstream publication. You must **measure each layer** before increasing concurrency; adding validation workers can make a **reference DB even slower**.

### 2.2. Metrics That Must Be Distinguished

| Metric | Unit | What it measures | What it does not imply on its own |
| --- | --- | --- | --- |
| `arrival_rate` | msg/s | Rate arriving from source | Data quality |
| `ingest_rate` | msg/s | Consumer poll/receive rate | Whether enough rules ran |
| `validation_completion_rate` | records/s | Records completing applicable rule set | Whether evidence is durably saved |
| `durable_commit_rate` | records/s | Rate of confirmed results/evidence | Whether records PASSED |
| `queue_depth` | records/bytes | Work waiting in internal queue | How much remains in broker |
| `inflight_count` | records | Work received not yet acked/checkpointed | Distinct source records if retrying |
| `consumer_lag` | offsets / messages | Offset gap between broker and consumer | Exact time lag if message rate varies |
| `lag_time` | seconds | Estimated delay in receipt/processing | Does not prove event-time coverage |
| `watermark_lag` | seconds | Delay in event-time watermark progress | Does not prove completeness if watermark is weak |
| `validation_p95_latency` | ms | Latency to finish validation | Rule correctness |
| `reference_timeout_rate` | % | Share of checks hit by dependency failure | Source invalid rate |
| `evidence_write_failure_rate` | % | Evidence persistence failures | Source data errors |
| `pending_validation_records` | distinct records | Without full conclusive checks | "Clean" or "dirty" |
| `quarantined_records` | distinct records | Verified policy violation and isolated | All defective records (some still pending) |
| `retry_attempts` | attempts | Number of retry attempts | Distinct records |

**Consumer lag measured at the broker differs from quality evaluation lag.** A system can poll fast enough to keep broker lag near 0 while pushing 1 million messages into an in-memory queue with DQ still unchecked. You must therefore track **validation lag**, queue/inflight depth, and the **durable checkpoint** position separately.

## 3. Capacity and Deadline Models

### 3.1. Backlog Conservation Law

Suppose over an interval, arrivals and completions are counted at the **same distinct-record grain**:

\[
B(t+\Delta t)
\approx \max(0,\ B(t)+\lambda\Delta t-\mu\Delta t),
\]

where:

- `B`: backlog awaiting validation completion.
- `λ`: arrival rate, records/s.
- `μ`: completed-and-durable-validation rate, records/s.

When `λ=10.000` and `μ=6.000`, the backlog grows by **4,000/s**. Only backpressure/throttling or raising processing capacity so that `μ≥λ` on long-term average prevents unbounded backlog growth.

**Limitations:** This formula ignores variance, retries, sampling, source corrections, duplicate messages, partition skew, and storage degradation. Use it as a **capacity estimate**, never as proof that records were validated properly.

### 3.2. Little's Law and How to Use It Correctly

In a **steady-state** system, with arrival throughput `λ` and time in system `W`:

\[
L=\lambda W.
\]

If 5,000 distinct records/s complete and mean time in the system is 2 seconds, average work in the system is roughly `L=10.000` (depending on measurement scope). **Do not apply the law as an exact forecast while backlog is growing unstably.** When retries exist, be consistent about whether you count **attempts** or **logical records**.

### 3.3. Retention Budget and Catch-Up Time

With a backlog `B=2.000.000` records, when arrival drops to `λ=3.000/s` and service capacity is `μ=5.000/s`:

\[
t_{\mathrm{drain}}
\approx \frac{2\,000\,000}{5\,000-3\,000}
=1\,000\,s
\approx 16{,}67\ \text{minutes}.
\]

If `μ≤λ`, there is **no finite drain time** in the steady-state model; increasing queue size does not solve it.

The system must compare estimated `t_drain` against **remaining broker retention**, data deadlines, SLOs, and raw/evidence retention periods. If old data is about to be deleted by the broker before the consumer reads it, you need a plan for **durable capture, capacity scaling, or recovery from an authoritative source**. Never promise to replay a message once it has fallen out of retention with no valid source copy remaining.

### 3.4. Memory Must Be Budgeted in Bytes, Not Only Records

A queue of 50,000 records can contain:

```text
50.000 × 1 KiB  ≈  48,8 MiB raw payload
50.000 × 40 KiB ≈ 1.907 MiB raw payload
```

This is **raw payload bytes** only; object headers, Java references, decoded strings, field maps, and parser state can consume far more memory. Enforce a **message-count cap**, a **byte budget**, a **max record size**, max processing time, and a cap on rule-finding fan-out. Never use an unbounded `BlockingQueue` for untrusted inputs.

## 4. Distinguishing Types of Check-Capacity Degradation

A pipeline may **keep processing messages** while its ability to reach quality conclusions degrades:

| Actual state | Evidence | Correct outcome | Avoid |
| --- | --- | --- | --- |
| A rule is slow but running | Inflight status and explicit deadline | `PENDING_VALIDATION` | Early auto-PASS |
| Queue full, cannot admit more | Queue high watermark, pause reason | `BACKPRESSURED`/waiting | Drop and ack |
| Reference store timeout | Attempt timeout, unverified reference version | `EVALUATION_ERROR` | Marking source invalid |
| Authoritative source not finalized | Reference manifest state | `REFERENCE_NOT_READY` | Comparing against empty table and reporting 0 diffs |
| Only foundational rules checked | Complete expected required-checks manifest | `PARTIALLY_VALIDATED` | Calling "fully clean" |
| A mandatory rule FAILED | Evidence + threshold | `FAIL/BLOCKED` | Offsetting with a quality score |
| Approved sampling fallback | Sampling frame, seed, N, n, uncertainty | `SAMPLED_ESTIMATE`/provisional | Treating 0/100 errors as 0 errors in full population |
| Difficulty saving evidence | Sink errors, failed artifact pointer | `INCOMPLETE_EVIDENCE` | Marking PASS just because validator ran |
| Message durably stored awaiting replay | Raw ref, queue offset, retry schedule | `DEFERRED_VALIDATION` | Deleting raw early |
| Broker retention expired before capture | Missing source/offset evidence | `SOURCE_GAP/INCIDENT` | Fabricating records and PASS |

### 4.1. "Degraded" Is Not a Single Label

Separate at minimum:

```text
execution_health = NORMAL | PRESSURED | DEGRADED | FAILED
validation_coverage = COMPLETE | PARTIAL | NONE | UNKNOWN
rule_outcome = PASS | FAIL | NOT_EVALUATED |
               EVALUATION_ERROR | REFERENCE_NOT_READY |
               REVIEW_REQUIRED | NOT_APPLICABLE
release_state = BLOCKED | INDETERMINATE |
                PROVISIONAL_BY_POLICY | ELIGIBLE
```

**Execution health NORMAL** can coexist with **rule FAIL** when data is genuinely invalid. **Execution health DEGRADED** can coexist with **rule PASS on the checked subset**, while the full batch lacks sufficient coverage. Never collapse these two dimensions into one label that makes dashboards misleading.

### 4.2. One Record Can Have Different States Across Rules

An order:

```text
schema_validity       = PASS
required_fields       = PASS
amount_reconciliation = PENDING_VALIDATION
customer_reference    = REFERENCE_NOT_READY
uniqueness            = PENDING_WINDOW_FINALIZATION
```

The conclusion is **record fully validated = false**. Emitting `record_state=PASS` from the first two rules causes a loss of control when amount or uniqueness later becomes FAIL.

### 4.3. Window Completeness Over Time

In streams, a consistency or uniqueness rule may require an **event-time window**:

- Before watermark closes the window: outcome `PENDING_WINDOW`.
- Once watermark passes end + allowed lateness per contract: current snapshot can be finalized.
- Late event arriving after finalization: handle per **late data/retraction/correction policy**, never silently overwrite all historical results.

**Watermarks are typically a progress heuristic, not an absolute proof that no late events remain.** If the source has a stronger producer completeness manifest/commitment, document its semantics and version. Do not substitute `MAX(event_time)` for a properly designed watermark.

## 5. Backpressure and Capacity-Limiting Strategies

There is no single "enable backpressure" switch for every architecture. You must consider **whether upstream can slow down, whether data is already durable, whether per-partition ordering is mandatory, and what latency is allowed**.

| Mechanism | Purpose | Risk / additional requirement |
| --- | --- | --- |
| **Bounded queue** | Caps internal work items by count/bytes | Queue-full behavior must be explicit; never drop and ack |
| **Consumer pause/resume** | Pauses intake on congested partitions | Must not lose messages already returned by `poll` |
| **Semaphore/credits** | Caps N concurrent validation tasks | Forgetting to release permits risks deadlock |
| **Rate limiting** | Keeps lookup/validation QPS within dependency budget | Can raise lag; must monitor retention |
| **Bulkhead** | Isolates capacity by source, tenant, rule tier | Requires fairness and starvation guards |
| **Circuit breaker** | Stops piling retries onto failing reference service | OPEN does not mean rule PASS; record dependency pending |
| **Retry with backoff + jitter** | Prevents thundering herd on transient failures | Retry storms or missed deadlines if unbounded |
| **Batching/chunking** | Reduces remote call and write overhead | Overly large batches cause memory spikes / head-of-line blocking |
| **Autoscaling** | Adds workers when CPU/sink/broker have headroom | Ineffective if bottlenecked on reference/quota/partition count |
| **Priority scheduling** | Prioritizes mandatory gates or deadlines | Lower-priority rules/sources can starve |
| **Durable buffer / log** | Moves waiting work to storage with retention/replay | Requires checkpointing, idempotency, cost, and security |
| **Controlled provisional output** | Allows some consumers temporary data under policy | Must not carry FINAL/PASS labels or bypass prohibited hard gates |

### 5.1. Recommended Response Order

1. **Observe** the bottleneck across CPU, IO, reference lookups, evidence writes, broker partition skew, and SLAs.
2. **Protect safety boundaries**: cap inflight count and queue bytes; reject or pause intake before OOM.
3. **Keep data durable**: broker/raw storage and offset checkpoints must remain sufficient for replay if checks are incomplete.
4. **Relieve dependency pressure**: circuit breakers, bounded concurrency, budgeted timeouts, and retry with backoff/jitter.
5. **Increase capacity if it truly helps**: scale workers, improve batch efficiency, add partitions, optimize rules/indexes.
6. **If still overloaded**, activate an **approved** degraded mode while still recording expected rule coverage and blocking publication when required.
7. **Recover**: drain backlog, re-evaluate deferred records, reconcile source/offset/evidence, and publish an eligible version with lineage.

Never scale concurrency blindly. Going from 20 to 100 workers overloads a reference DB rated for 500 QPS even further. Throughput then **drops**, latency rises due to timeouts/retries, and a congestion-amplification loop begins.

### 5.2. Bounded Queues and Admission Control

A streaming processing API can compute:

```text
AVAILABLE_CREDITS = bounded_queue_free_slots
                  ∧ downstream_validation_permits
                  ∧ evidence_sink_capacity
```

When credits run out:

- **Synchronous API:** return `429 Too Many Requests` or `503 Service Unavailable` with explicit retry semantics, and **do not mark the request as accepted**.
- **Kafka consumer:** pause fetching from the affected partitions; keep polling/heartbeating per client contract; do not commit offsets of non-durable records.
- **Reactive streams:** do not request more when demand=0; request more only as downstream completes and frees credits.
- **Durable event queue:** if upstream cannot slow down, use persistent buffering with quotas and an overflow policy instead of an unbounded in-RAM queue.

Once a source adapter **has already returned a batch from `poll`**, `pause` **does not push returned messages back to the broker**. The adapter must keep them in a bounded buffer or `seek`/redeliver at the proper offset per contract; never drop references and commit skipped offsets.

### 5.3. High/Low Watermarks With Hysteresis

For example, on a queue of capacity 10,000:

```text
queue >= 8.000 -> pause fetching new work
queue <= 3.000 -> resume fetching
```

Use two distinct thresholds to prevent **rapid pause/resume oscillation** around a single value. Thresholds should consider **bytes**, task latency, available broker retention, and inflight count; do not treat 8,000/3,000 as optimal for every system.

**Caution:** Even if queue depth drops back to 3,000, do not resume every partition if the reference service is still failing. Admission decisions must consider the **actual bottleneck** and drain time of pending work.

### 5.4. Fairness Across Tenants, Partitions, and Rule Tiers

If tenant A sends 90% of traffic, a global FIFO queue can push tenant B out of SLA. Options include:

- Per-tenant/source queues or credit budgets; **prevent one source from exhausting** all memory and workers.
- Weighted fair scheduling or round-robin across partitions.
- Dedicated resource pools for **mandatory checks** versus optional analytic checks.
- Aging mechanisms so lower-priority groups do not face **indefinite starvation**.
- Per-dependency rate limits (reference services) independent of CPU workers.

However, fairness never permits **dropping hard gates for a slow tenant**. It governs **execution order**, whereas release eligibility must still depend on expected checks and each data product's policy.

### 5.5. Retry Storm Impact

A reference lookup timing out after 2 seconds and immediately retrying 5 times multiplies dependency QPS without producing extra results. Design for:

```text
max_attempts / total_retry_budget
per-attempt timeout
exponential backoff with jitter
retryable vs permanent error classification
circuit-breaker OPEN state
dead-letter or deferred validation record when exhausted
idempotent result write keys
```

Exhausting the retry budget **does not** mean the data is invalid. Without a trustworthy result, record `EVALUATION_ERROR/DEFERRED_VALIDATION`, an owner, and a deadline, preserving the source locator for reprocessing.

## 6. Risk-Based Check Degradation Policies

### 6.1. Classifying by Mandatory Status and Deferrability

| Rule group | Examples | Under overload |
| --- | --- | --- |
| **Mandatory integrity** | Proper raw capture, safe schema/encoding, message identity | Do not skip; if unexecuted, keep PENDING/BLOCKED |
| **Mandatory business gate** | Required payment keys, debit-credit balance, unique active order ID | Defer and block release; or complete full check before publish |
| **Mandatory reference-dependent** | Reconciliation against verified account / finalized ledger | `REFERENCE_NOT_READY`, never implicit PASS |
| **Mandatory windowed** | Cross-5-minute window duplicates, inter-event conditions | Wait for event-time watermark and allowed lateness per policy |
| **Review / anomaly candidate** | Distribution drift, rare patterns, outlier scores | May defer or compute labeled estimates per policy |
| **Optional diagnostics** | Extra profiling, debug histograms, enriched context | May defer/downsample with logging |

**Degradation does not mean only disabling rules.** CPU can be saved by **rescheduling execution**: run basic record-level checks immediately, and run expensive reference/aggregation checks later over durable raw records; publish only once **all applicable mandatory rules have trustworthy results**.

### 6.2. Decision Gates Under Partial Validation

Suppose a window has 20,000 records:

```text
Expected mandatory rules: 5
Rules conclusive for full window: 3
Rules pending due to backpressure: 2
Confirmed mandatory FAIL: 0
```

`CONCLUSIVE_RULE_COVERAGE=3/5=60%`. You **cannot** decide `PASS` from the 3 rules that ran. The right outcome is **`INDETERMINATE`** or `BLOCKED_PENDING_VALIDATION`. If one of the 3 executed rules FAILS, the conclusion is **BLOCKED_MANDATORY**, while keeping `pending=2` for investigation.

### 6.3. Provisional Output vs. Final Output

A data product serving **near-real-time observation** might allow provisional data:

```json
{
  "data_product": "live_operations_preview",
  "source_window": "2026-12-10T01:00:00Z/2026-12-10T01:01:00Z",
  "snapshot_version": "preview-v1",
  "release_class": "PROVISIONAL",
  "quality_state": "PARTIALLY_VALIDATED",
  "expected_required_rules": 5,
  "conclusive_required_rules": 3,
  "pending_required_rules": 2,
  "affected_records_pending": 4000,
  "source_coverage_state": "INDETERMINATE",
  "approved_policy_ref": "restricted:policy/live-preview-v2",
  "recheck_required": true,
  "consumer_restrictions": [
    "NOT_FOR_FINANCIAL_SETTLEMENT",
    "NOT_FOR_FINAL_REGULATORY_REPORTING"
  ]
}
```

**Never use provisional output to bypass mandatory gates of a final product.** Policy must specify **which data product**, who approves, which fields/rules may be deferred, the re-evaluation deadline, allowed consumer uses, how corrections/retractions work, and notifications when the final result differs from the preview.

### 6.4. Sampling Fallback — Very Easy to Mislead

Suppose an accuracy rule randomly checks 100 records out of 100,000:

```text
sample_size = 100
observed_errors = 0
sample_estimate_error_rate = 0/100
```

This **does not prove** all 100,000 records are error-free. If sampling fallback is used:

- Persist sampling frame, selection method, seed/version, `N`, `n`, strata/weights, and record types excluded from the frame.
- Persist statistical bounds/uncertainty and measurement units.
- Never record a sampling result as `FULL_CENSUS PASS`.
- If a rule mandates **population-wide zero defects**, sampling cannot replace the gate unless a policy was explicitly designed and approved to accept inferential risk.

**Do not sample only from records that already passed basic validation and infer quality for the entire source**, as that introduces selection bias; hard-to-parse or late records may concentrate most of the defects.

## 7. Kafka/Stream Offsets: When to Ack and What Is Guaranteed?

### 7.1. Offsets That Must Be Distinguished

In Kafka, committed offset usually represents the **next offset** the consumer will read on resume. With asynchronous processing, track at least:

```text
broker_log_end_offset       = latest observed offset of the partition
fetched_next_offset        = next offset polled/fetched
raw_durable_next_offset    = contiguous boundary captured durably as raw
validated_next_offset      = contiguous boundary with durable DQ/hold decision
committed_next_offset      = safely committed consumer checkpoint
```

These markers can **differ**. For example:

```text
broker_end_next      = 1000
fetched_next         = 950
raw_durable_next     = 850
validated_next       = 700
committed_next       = 700
```

If the contract permits ack only after full DQ and durable evidence, `committed_next≤validated_next`. If an architecture uses **durable raw capture as a handoff point** to an asynchronous validation pipeline with its own work ledger, it may commit up to `raw_durable_next` **only when** downstream validation has solid replay, lineage, and reconciliation; it then requires a separate DQ checkpoint and must never treat messages as validation-complete.

**Real Kafka offsets can have gaps** due to read-committed/transactional visibility, compaction, and broker semantics. Do not build an `n+1` counter assuming every offset integer exists without accounting for **offsets actually delivered to the consumer, evidenced skipped records, and safe contiguous progress**.

### 7.2. Asynchronous Processing and Contiguous Commit

A partition has events at offsets 100, 101, 102, 103. Workers finish 100, 102, 103, while **101 is still unfinished**. Committing **104** because "the highest processed offset is 103" risks **losing 101** on a crash.

The checkpoint ledger must advance only across a **contract-defined contiguous range of durable work**, e.g., moving commit from 100 to 101 and waiting for 101 before advancing to 104. Where offset gaps exist due to broker semantics, keep **evidence of delivered positions and rule-skipped positions**; never blindly treat a gap as a processed record.

### 7.3. A Safe Write Ordering

```text
1. Receive message + source locator (cluster/topic/partition/offset).
2. Validate parser and rules, or capture raw durably for later validation.
3. Persist per-rule outcomes, evidence references, quarantine/hold state.
4. Persist downstream side effects or an outbox event atomically where possible.
5. Confirm durable writes, update contiguous completion ledger.
6. Commit source checkpoint according to the documented handoff contract.
```

If a crash happens at step 4 before commit, the consumer can re-read the message: **unique source identity + idempotent result keys** prevent duplicating findings. Committing before step 3 and crashing makes DQ results **unrecoverable** — a critical failure mode during overload.

### 7.4. At-Least-Once Does Not Mean "Each Record Processes Only Once"

An event:

```text
topic=orders.v1
partition=2
offset=441
record_version_id=R441
```

May be observed across **multiple attempts** while its logical source identity stays single. A DQ result key can include:

```text
(stream_run_id, source_namespace, topic, partition, offset,
 rule_id, rule_version, scope_key)
```

If the same key receives **the same outcome and content fingerprint**, that can be a benign retry. If the same key carries different outcomes/evidence, raise `CONFLICTING_RESULT` for investigation instead of blindly ignoring via `ON CONFLICT DO NOTHING`.

### 7.5. Dead-Letter Queues Are Not a Dumping Ground for Every Problem

Distinguish:

- **Verified invalid source record:** quarantine/DLQ with raw ref, rule reasons, owner, and release policy.
- **Transient evaluation error:** bounded retry or deferred validation; do not blame producer for "bad data."
- **Reference not ready:** hold by dependency and cutoff, retry once authoritative reference finalizes.
- **Poison message / parsing failure:** retain bytes in an access-controlled zone with bounded attempts and structured reason code.
- **System overloaded:** apply backpressure and persist state; do not copy unbounded payloads into DLQ and commit the source.

If the DLQ itself is overloaded or failing writes, never consider "sent to DLQ" successful without **durability confirmation**. Use transactional outbox or reconciliation across raw ledger, findings, and queue.

## 8. Event-Time Windows, State Stores, and Degradation Control

### 8.1. A Window Can Remain Inconclusive Even After Records Enter the Queue

Suppose a rule says:

```text
Within a 5-minute event-time window, each active order_id may appear
at most once, after accounting for version-contract corrections/upserts.
```

Final uniqueness cannot be decided by checking each event individually upon arrival: a duplicate record may arrive late in the same window. Record **window ID, source partitions, event-time bounds, watermark, allowed lateness, state store snapshot, and rule version**.

### 8.2. Windows and Release Decisions

```mermaid
flowchart TD
    A["Record received + durable lineage"] --> B["Record-level mandatory checks"]
    B --> C{"Can validation finish within budget?"}
    C -->|"No"| D["DEFERRED: pending evidence + pause/throttle"]
    C -->|"Yes"| E["Store conclusive check outcomes"]
    D --> F["Durable retry / re-evaluation"]
    F --> E
    E --> G["Stateful event-time window checks"]
    G --> H{"Window watermark/inputs finalized?"}
    H -->|"No"| I["PENDING_WINDOW / partial coverage"]
    H -->|"Yes"| J["Reconcile expected rules + source coverage"]
    I --> J
    J --> K{"Any mandatory FAIL?"}
    K -->|"Yes"| L["BLOCKED + findings"]
    K -->|"No"| M{"Unknown/pending/evidence gaps?"}
    M -->|"Yes"| N["INDETERMINATE / policy provisional"]
    M -->|"No"| O["ELIGIBLE_TO_RELEASE_APPROVAL"]
```

### 8.3. State Store TTL and Lateness Policy

A stateful rule may need to retain key/window state until:

```text
window_end
  + allowed_lateness
  + checkpoint/recovery safety margin
  + any approved correction/replay horizon
```

**Never set a TTL shorter than possible lateness and then report "no duplicates" because state was evicted.** An overly long TTL bloats state stores and checkpoint cost. Sizing must be grounded in profiled lateness data, producer contracts, replay sources, memory/storage budgets, and risk.

### 8.4. Late Data and Retraction/Correction

An event arriving after `window-v1` has already been released:

- If the data product allows **updates/retractions**, emit `window-v2`/change event and consumers must understand revisions.
- If the ledger result cannot be edited directly, emit an **adjustment record** or follow an approved correction workflow.
- If replay is impossible because state/raw fell out of retention, record an **EVIDENCE_EXPIRED/SOURCE_GAP** incident and document reproducibility limits; never fabricate a PASS evaluation.

### 8.5. Watermark Lag Caused by Backpressure Differs From Late Producers

If the consumer is congested, the event-time watermark may lag **because already-arrived events haven't been processed yet**, not necessarily because the producer emitted late. Separate:

```text
producer/event generation lag
broker append/arrival lag
consumer fetch lag
validation completion lag
event-time watermark lag
window finalization lag
```

Each lag has a different owner and remediation. A pipeline measuring freshness purely via `NOW()-MAX(event_at in processed)` can mistake **consumer backpressure** for **producer silence**.

## 9. Designing Evidence for a Stream Check Phase

For batches we can freeze a file list; for unbounded streams we typically need an **epoch**, **event-time window**, **checkpoint interval**, or identifiable snapshot unit. The name `epoch` below refers to a **pipeline-defined validation phase**, not by default a Kafka consumer group generation or transaction epoch.

### 9.1. Objects That Must Be Persisted

| Object | Grain and key | What it proves |
| --- | --- | --- |
| **Stream epoch/window** | `epoch_id + source snapshot + window` | Data/rule/cutoff scope |
| **Partition progress** | `epoch_id + cluster/topic/partition` | Broker end, fetched, raw durable, validated, committed offsets |
| **Record journal** | `epoch_id + source partition + offset` | Raw ref, check status, outcomes, evidence |
| **Expected rule manifest** | `epoch_id + rule_id + rule_version` | Which rules are mandatory to run |
| **Rule result** | `epoch + record_version + rule` | PASS/FAIL/UNKNOWN, evidence, and version |
| **Execution attempt** | `run/epoch + attempt ID` | Timeouts, retries, worker/version |
| **Degradation event** | `epoch + sequence` | Reason for pause/throttle/defer/resume |
| **Release decision** | `epoch + policy version + decision ID` | Why release was allowed or blocked |

### 9.2. Evidence Envelope When Degraded Mode Is Active

```json
{
  "epoch_id": "stream-epoch-20261210-0100-v1",
  "stream_id": "orders-live",
  "source_snapshot_id": "broker-orders-partitions-asof-v1",
  "policy_version": "stream-dq-policy-v3",
  "expected_rule_manifest_version": "rules-v4",
  "evaluation_mode": "FULL_CENSUS_REQUIRED",
  "window_start": "2026-12-10T01:00:00Z",
  "window_end": "2026-12-10T01:01:00Z",
  "evaluation_as_of": "2026-12-10T01:01:15Z",
  "health": "DEGRADED",
  "degradation_reason": "EVIDENCE_SINK_BACKPRESSURE",
  "queue_depth": 8000,
  "queue_capacity": 10000,
  "validated_record_n": 6000,
  "pending_record_n": 4000,
  "mandatory_rule_coverage": "PARTIAL",
  "release_decision": "INDETERMINATE",
  "raw_snapshot_ref": "restricted:stream/raw-snapshot-v1",
  "remediation_action": "PAUSE_AND_REPLAY",
  "owner": "stream-data-quality"
}
```

This is a **simulated** example, not live measurements. `validated_record_n=6000` must come from **distinct source identities having all mandatory rules complete**, not counting a record that only ran the schema rule. `queue_depth` is an internal signal, not a substitute for consumer lag or undelivered broker records.

### 9.3. Critical Fields on State Transitions

A `PAUSE` event should record:

```text
event_id, epoch_id, stream/partition scope
from_health, to_health
queue_depth, inflight_count, reference_latency
broker_end_next, raw_durable_next, validated_next, committed_next
trigger_metric + threshold/policy version
reason_code + severity
actor/process identity
occurred_at + evidence_ref
recovery_condition
```

To reconstruct history, do not overwrite everything with `stream_health='NORMAL'` after recovery. Evidence must answer **when pausing occurred, on which metric, which backlog slice was replayed, whether late records/retention gaps occurred, and who authorized publication**.

## 10. PostgreSQL: Schema for Stream State and Evidence

The examples below use **PostgreSQL** and adopt the convention that one source record equals **one message under namespace/cluster/topic/partition/offset**. Production systems may pack multiple business records per message; in that case add `logical_record_ordinal` to keys and redefine the grain. This is a lab model, not a replacement for transactions/checkpoints/watermarks of Kafka/Flink or any specific stream engine.

### 10.1. Epochs, Snapshots, and State

```sql
CREATE TABLE dq_stream_epochs (
    epoch_id                 TEXT PRIMARY KEY,
    stream_id                TEXT NOT NULL,
    cluster_id               TEXT NOT NULL,
    source_snapshot_ref      TEXT NOT NULL,
    policy_version           TEXT NOT NULL,
    policy_state             TEXT NOT NULL
        CHECK (policy_state IN ('APPROVED','DRAFT','REVOKED')),
    expected_rule_manifest_version TEXT NOT NULL,
    expected_rule_manifest_state TEXT NOT NULL
        CHECK (expected_rule_manifest_state IN (
            'FINALIZED','DRAFT','REVOKED'
        )),
    window_start             TIMESTAMPTZ NOT NULL,
    window_end               TIMESTAMPTZ NOT NULL,
    evaluation_as_of         TIMESTAMPTZ NOT NULL,
    watermark_at             TIMESTAMPTZ,
    processing_state         TEXT NOT NULL
        CHECK (processing_state IN (
            'COLLECTING','DEGRADED','FINALIZED',
            'FAILED','REVOKED'
        )),
    created_at               TIMESTAMPTZ NOT NULL,
    finalized_at             TIMESTAMPTZ,
    CHECK (window_end > window_start),
    CHECK (
        processing_state <> 'FINALIZED'
        OR finalized_at IS NOT NULL
    )
);
```

**Note:** `watermark_at` reflects progress under the framework/producer semantics and does not prove message completeness by itself. `source_snapshot_ref` must point to retrievable, access-controlled offset ranges/manifests; a plain TEXT field alone does not create an immutable snapshot.

### 10.2. Per-Partition Progress

```sql
CREATE TABLE dq_stream_partition_progress (
    epoch_id                 TEXT NOT NULL
        REFERENCES dq_stream_epochs(epoch_id),
    topic                    TEXT NOT NULL,
    partition_id             INTEGER NOT NULL
        CHECK (partition_id >= 0),
    start_next_offset        BIGINT NOT NULL
        CHECK (start_next_offset >= 0),
    broker_end_next_offset   BIGINT NOT NULL,
    fetched_next_offset      BIGINT NOT NULL,
    raw_durable_next_offset  BIGINT NOT NULL,
    validated_next_offset    BIGINT NOT NULL,
    committed_next_offset    BIGINT NOT NULL,
    queue_depth              BIGINT NOT NULL
        CHECK (queue_depth >= 0),
    inflight_count           BIGINT NOT NULL
        CHECK (inflight_count >= 0),
    pause_state              TEXT NOT NULL
        CHECK (pause_state IN ('RUNNING','PAUSED','RESUMING')),
    pause_reason             TEXT,
    measured_at              TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (epoch_id, topic, partition_id),
    CHECK (
        start_next_offset <= committed_next_offset
        AND committed_next_offset <= validated_next_offset
        AND validated_next_offset <= raw_durable_next_offset
        AND raw_durable_next_offset <= fetched_next_offset
        AND fetched_next_offset <= broker_end_next_offset
    )
);
```

The model enforces a **commit-after-full-DQ-validation contract**, so `committed_next≤validated_next`. If a pipeline uses raw-capture-first with commit before DQ, **never falsify numbers** to satisfy the check; use a more transparent schema/checkpoint contract with an independent DQ checkpoint. The markers are **next offsets within a progress snapshot**; because brokers can have gaps, they are evidence of **progress positions**, not distinct record counts in every scenario.

### 10.3. Record Journal Linking Source Locator and Quality State

```sql
CREATE TABLE dq_stream_record_journal (
    epoch_id            TEXT NOT NULL,
    topic               TEXT NOT NULL,
    partition_id        INTEGER NOT NULL,
    message_offset      BIGINT NOT NULL
        CHECK (message_offset >= 0),
    record_version_id   TEXT NOT NULL,
    raw_evidence_ref    TEXT NOT NULL,
    event_at            TIMESTAMPTZ,
    received_at         TIMESTAMPTZ NOT NULL,
    validation_state    TEXT NOT NULL
        CHECK (validation_state IN (
            'COMPLETE_PASS','COMPLETE_FAIL',
            'PENDING','EVALUATION_ERROR',
            'REFERENCE_NOT_READY'
        )),
    decision_evidence_ref TEXT,
    updated_at          TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        epoch_id, topic, partition_id, message_offset
    ),
    UNIQUE (epoch_id, record_version_id),
    FOREIGN KEY (epoch_id, topic, partition_id)
        REFERENCES dq_stream_partition_progress(
            epoch_id, topic, partition_id
        ),
    CHECK (
        validation_state NOT IN (
            'COMPLETE_PASS','COMPLETE_FAIL'
        )
        OR NULLIF(BTRIM(decision_evidence_ref),'') IS NOT NULL
    )
);
```

`COMPLETE_PASS` in this table is the **DQ producer's assertion**; verification requires **joining each required rule and its evidence**. Never treat the journal status as ground truth if rule results are missing. Rows in `PENDING/EVALUATION_ERROR` still preserve raw refs for reprocessing. Production requires append-only status events instead of silent UPDATEs, tenant/source namespaces, and signature/access checks on raw artifacts.

### 10.4. Expected Rule Manifest, Outcomes, and Attempts

```sql
CREATE TABLE dq_stream_expected_rules (
    epoch_id              TEXT NOT NULL
        REFERENCES dq_stream_epochs(epoch_id),
    rule_id               TEXT NOT NULL,
    rule_version          TEXT NOT NULL,
    required              BOOLEAN NOT NULL DEFAULT TRUE,
    applies_to            TEXT NOT NULL,
    evaluation_mode       TEXT NOT NULL
        CHECK (evaluation_mode IN (
            'FULL_CENSUS','SAMPLE','WINDOW'
        )),
    PRIMARY KEY (epoch_id, rule_id)
);

CREATE TABLE dq_stream_rule_results (
    epoch_id             TEXT NOT NULL,
    record_version_id    TEXT NOT NULL,
    rule_id              TEXT NOT NULL,
    rule_version         TEXT NOT NULL,
    outcome              TEXT NOT NULL
        CHECK (outcome IN (
            'PASS','FAIL','EVALUATION_ERROR',
            'REFERENCE_NOT_READY','REVIEW_REQUIRED',
            'NOT_APPLICABLE'
        )),
    reason_code          TEXT,
    evidence_ref         TEXT,
    evaluated_at         TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (epoch_id, record_version_id, rule_id),
    FOREIGN KEY (epoch_id, record_version_id)
        REFERENCES dq_stream_record_journal(
            epoch_id, record_version_id
        ),
    FOREIGN KEY (epoch_id, rule_id)
        REFERENCES dq_stream_expected_rules(epoch_id, rule_id),
    CHECK (
        outcome <> 'FAIL'
        OR NULLIF(BTRIM(reason_code),'') IS NOT NULL
    ),
    CHECK (
        outcome NOT IN ('PASS','FAIL')
        OR NULLIF(BTRIM(evidence_ref),'') IS NOT NULL
    )
);

CREATE TABLE dq_stream_validation_attempts (
    epoch_id            TEXT NOT NULL,
    record_version_id   TEXT NOT NULL,
    attempt_id          TEXT NOT NULL,
    worker_build        TEXT NOT NULL,
    attempt_state       TEXT NOT NULL
        CHECK (attempt_state IN (
            'STARTED','SUCCEEDED','FAILED_RETRYABLE',
            'FAILED_PERMANENT','CANCELLED'
        )),
    error_code          TEXT,
    started_at          TIMESTAMPTZ NOT NULL,
    finished_at         TIMESTAMPTZ,
    diagnostic_ref      TEXT,
    PRIMARY KEY (epoch_id, record_version_id, attempt_id),
    FOREIGN KEY (epoch_id, record_version_id)
        REFERENCES dq_stream_record_journal(
            epoch_id, record_version_id
        )
);
```

**Checks still needed in services/triggers:** `dq_stream_rule_results.rule_version` must match the expected rule version; `NOT_APPLICABLE` requires record/scope applicability evidence; a `COMPLETE_PASS` record must have all applicable mandatory rules passing with a valid source. This schema omits a `window-level rule results` table for multi-record stateful rules; those must be keyed by window/source scope, **never stuffed per-record and treated as independent**.

### 10.5. Persisting Degradation Transitions and Release Decisions

```sql
CREATE TABLE dq_stream_degradation_events (
    epoch_id             TEXT NOT NULL
        REFERENCES dq_stream_epochs(epoch_id),
    event_seq            INTEGER NOT NULL
        CHECK (event_seq > 0),
    event_type           TEXT NOT NULL
        CHECK (event_type IN (
            'PRESSURE_DETECTED','PAUSED','RESUMED',
            'CIRCUIT_OPEN','DEFERRED_VALIDATION',
            'RECOVERY_VERIFIED'
        )),
    reason_code          TEXT NOT NULL,
    affected_scope       TEXT NOT NULL,
    observed_queue_depth BIGINT,
    observed_lag         BIGINT,
    policy_version       TEXT NOT NULL,
    evidence_ref         TEXT NOT NULL,
    occurred_at          TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (epoch_id, event_seq)
);

CREATE TABLE dq_stream_release_decisions (
    epoch_id              TEXT PRIMARY KEY
        REFERENCES dq_stream_epochs(epoch_id),
    decision              TEXT NOT NULL
        CHECK (decision IN (
            'BLOCKED_MANDATORY','INDETERMINATE',
            'PROVISIONAL_BY_POLICY','ELIGIBLE_TO_RELEASE'
        )),
    reason_code           TEXT NOT NULL,
    expected_record_n     BIGINT NOT NULL,
    fully_validated_n     BIGINT NOT NULL,
    confirmed_invalid_n   BIGINT NOT NULL,
    pending_record_n      BIGINT NOT NULL,
    evidence_ref          TEXT NOT NULL,
    policy_version        TEXT NOT NULL,
    decided_at            TIMESTAMPTZ NOT NULL,
    publication_allowed   BOOLEAN NOT NULL,
    CHECK (
        expected_record_n >= 0
        AND fully_validated_n >= 0
        AND confirmed_invalid_n >= 0
        AND pending_record_n >= 0
    )
);
```

**Never let the application arbitrarily set `publication_allowed=true`.** The decision service must verify source/offset/evidence/rule coverage and policy approvals before deciding. With a `COMPLETE_FAIL` record, a mandatory gate may block the **entire window** depending on the use case; never assume all consumers can consume the remainder.

**Snapshot note:** Progress/health tables may be updated to reflect current status, but **historical events and evaluation evidence must be retained**. Comparing against an earlier cutoff requires snapshot/version history; a latest-progress table alone is insufficient.

## 11. PostgreSQL: 10-Record Fixture With Backlog and Partial Checks

To make reproduction easy in SQL, we simulate **one epoch with one Kafka partition**, with contiguous message offsets **0 through 9**. In real systems, Kafka offsets may be non-contiguous; the number `10` below is a **fixture size**, not a production algorithm for counting messages via unconditional offset subtraction.

### 11.1. Epoch and Progress Markers

```sql
INSERT INTO dq_stream_epochs (
    epoch_id, stream_id, cluster_id,
    source_snapshot_ref, policy_version, policy_state,
    expected_rule_manifest_version,
    expected_rule_manifest_state,
    window_start, window_end, evaluation_as_of,
    watermark_at, processing_state, created_at, finalized_at
) VALUES (
    'E1','orders-live','cluster-demo',
    'restricted:stream-snapshot-E1',
    'stream-dq-v3','APPROVED','rules-v4','FINALIZED',
    TIMESTAMPTZ '2026-12-10 01:00:00+00',
    TIMESTAMPTZ '2026-12-10 01:01:00+00',
    TIMESTAMPTZ '2026-12-10 01:01:15+00',
    TIMESTAMPTZ '2026-12-10 01:00:50+00',
    'DEGRADED',
    TIMESTAMPTZ '2026-12-10 01:00:00+00',NULL
);

INSERT INTO dq_stream_partition_progress (
    epoch_id, topic, partition_id, start_next_offset,
    broker_end_next_offset, fetched_next_offset,
    raw_durable_next_offset, validated_next_offset,
    committed_next_offset, queue_depth, inflight_count,
    pause_state, pause_reason, measured_at
) VALUES (
    'E1','orders.v1',0,0,10,10,10,6,6,
    4,2,'PAUSED','VALIDATION_CAPACITY_EXCEEDED',
    TIMESTAMPTZ '2026-12-10 01:01:15+00'
);
```

`validated_next=6` indicates that only offsets `0..5` have **contiguous durable DQ conclusions**. Offsets 6..9 were captured durably as raw but are not yet fully validated. `queue_depth=4` and `inflight_count=2` are **independent illustrative measurements**; in practice inflight may be a subset of the work queue or external to it, so define them to avoid double counting.

### 11.2. Record Journal: 5 PASS, 1 FAIL, 4 Inconclusive

```sql
INSERT INTO dq_stream_record_journal (
    epoch_id, topic, partition_id, message_offset,
    record_version_id, raw_evidence_ref, event_at,
    received_at, validation_state, decision_evidence_ref,
    updated_at
)
SELECT
    'E1','orders.v1',0,n,
    'E1-R' || n::text,
    'restricted:raw/E1/offset-' || n::text,
    TIMESTAMPTZ '2026-12-10 01:00:00+00'
        + n * INTERVAL '1 second',
    TIMESTAMPTZ '2026-12-10 01:00:20+00'
        + n * INTERVAL '1 second',
    CASE
        WHEN n BETWEEN 0 AND 4 THEN 'COMPLETE_PASS'
        WHEN n = 5 THEN 'COMPLETE_FAIL'
        WHEN n IN (6,7) THEN 'PENDING'
        WHEN n = 8 THEN 'EVALUATION_ERROR'
        ELSE 'REFERENCE_NOT_READY'
    END,
    CASE WHEN n <= 5
        THEN 'restricted:dq/E1/result-' || n::text
        ELSE NULL END,
    TIMESTAMPTZ '2026-12-10 01:01:15+00'
FROM generate_series(0::bigint,9::bigint) AS g(n);
```

**Here `COMPLETE_PASS/FAIL` is the claimed state**; in Section 12, the expected-rule audit query will check whether it actually matches per-rule results. Never treat journal status as independent proof.

### 11.3. Two Required Rules Applying to Every Message in the Fixture

```sql
INSERT INTO dq_stream_expected_rules (
    epoch_id, rule_id, rule_version, required,
    applies_to, evaluation_mode
) VALUES
('E1','RAW_SCHEMA_VALID','1.0.0',TRUE,
 'ALL_MESSAGES','FULL_CENSUS'),
('E1','CUSTOMER_REFERENCE_VALID','2.0.0',TRUE,
 'ALL_MESSAGES','FULL_CENSUS');

-- Schema check completed at offsets 0..5,8,9.
INSERT INTO dq_stream_rule_results (
    epoch_id, record_version_id, rule_id,
    rule_version, outcome, reason_code,
    evidence_ref, evaluated_at
)
SELECT
    'E1','E1-R' || n::text,'RAW_SCHEMA_VALID',
    '1.0.0','PASS',NULL,
    'restricted:dq/E1/schema-' || n::text,
    TIMESTAMPTZ '2026-12-10 01:01:00+00'
FROM generate_series(0::bigint,9::bigint) AS g(n)
WHERE n NOT IN (6,7);

-- Reference rule: 0..4 PASS, offset 5 FAIL.
INSERT INTO dq_stream_rule_results (
    epoch_id, record_version_id, rule_id,
    rule_version, outcome, reason_code,
    evidence_ref, evaluated_at
)
SELECT
    'E1','E1-R' || n::text,'CUSTOMER_REFERENCE_VALID',
    '2.0.0',
    CASE WHEN n = 5 THEN 'FAIL' ELSE 'PASS' END,
    CASE WHEN n = 5 THEN 'CUSTOMER_REF_MISMATCH'
         ELSE NULL END,
    'restricted:dq/E1/customer-' || n::text,
    TIMESTAMPTZ '2026-12-10 01:01:01+00'
FROM generate_series(0::bigint,5::bigint) AS g(n);

-- Offset 8: execution error, offset 9: reference not ready.
INSERT INTO dq_stream_rule_results (
    epoch_id, record_version_id, rule_id,
    rule_version, outcome, reason_code,
    evidence_ref, evaluated_at
) VALUES
('E1','E1-R8','CUSTOMER_REFERENCE_VALID','2.0.0',
 'EVALUATION_ERROR','REFERENCE_TIMEOUT',
 'restricted:attempts/E1-R8',
 TIMESTAMPTZ '2026-12-10 01:01:02+00'),
('E1','E1-R9','CUSTOMER_REFERENCE_VALID','2.0.0',
 'REFERENCE_NOT_READY','REFERENCE_SNAPSHOT_NOT_FINALIZED',
 'restricted:reference/E1-R9-pending',
 TIMESTAMPTZ '2026-12-10 01:01:02+00');
```

**Row counts:** 8 schema results + 6 conclusive customer results + 2 unready customer results = **16 actual rule rows**, while there are **10 records × 2 required rules = 20 expected record-rule pairs**. Offsets 6 and 7 have no result on either rule. Offsets 8 and 9 have schema PASS while customer is inconclusive. **Never** call records 8 and 9 fully validated just because schema PASSED.

### 11.4. Recording a Failed Attempt and Backpressure Events

```sql
INSERT INTO dq_stream_validation_attempts (
    epoch_id, record_version_id, attempt_id,
    worker_build, attempt_state, error_code,
    started_at, finished_at, diagnostic_ref
) VALUES (
    'E1','E1-R8','A-R8-1',
    'validator-v4','FAILED_RETRYABLE','REFERENCE_TIMEOUT',
    TIMESTAMPTZ '2026-12-10 01:01:00+00',
    TIMESTAMPTZ '2026-12-10 01:01:02+00',
    'restricted:attempts/E1-R8'
);

INSERT INTO dq_stream_degradation_events (
    epoch_id, event_seq, event_type, reason_code,
    affected_scope, observed_queue_depth, observed_lag,
    policy_version, evidence_ref, occurred_at
) VALUES (
    'E1',1,'PRESSURE_DETECTED',
    'VALIDATION_CAPACITY_EXCEEDED','orders.v1/partition-0',
    4,4,'stream-dq-v3',
    'restricted:degradation/E1/event-1',
    TIMESTAMPTZ '2026-12-10 01:01:13+00'
),(
    'E1',2,'PAUSED',
    'QUEUE_HIGH_WATERMARK','orders.v1/partition-0',
    4,4,'stream-dq-v3',
    'restricted:degradation/E1/event-2',
    TIMESTAMPTZ '2026-12-10 01:01:15+00'
);
```

In the fixture, `4` is the number of inconclusive records, not a global queue capacity threshold from the scenario in Section 1. When evaluating over time, preserve the **exact scope and unit** before comparing against alert thresholds.

## 12. PostgreSQL: Measuring Rule Coverage Without Hiding Unchecked Work

The key is to **start from captured sources and the expected rule set**, not from the results table. Even if records 6/7 were never processed by a validator, a `LEFT JOIN` must still materialize expected rows with `NULL` results.

### 12.1. Per Record–Rule Audit View

```sql
CREATE VIEW dq_stream_record_rule_audit AS
SELECT
    j.epoch_id,
    j.topic,
    j.partition_id,
    j.message_offset,
    j.record_version_id,
    j.validation_state AS journal_state,
    e.rule_id,
    e.rule_version AS expected_rule_version,
    e.evaluation_mode,
    r.rule_version AS actual_rule_version,
    r.outcome AS recorded_outcome,
    r.evidence_ref,
    CASE
        WHEN r.rule_id IS NULL
            THEN 'NOT_EVALUATED'
        WHEN r.rule_version IS DISTINCT FROM e.rule_version
            THEN 'INCOMPLETE_EVIDENCE'
        WHEN r.outcome IN ('PASS','FAIL')
          AND NULLIF(BTRIM(r.evidence_ref),'') IS NULL
            THEN 'INCOMPLETE_EVIDENCE'
        WHEN r.outcome IN ('PASS','FAIL')
            THEN r.outcome
        WHEN r.outcome IN (
            'EVALUATION_ERROR', 'REFERENCE_NOT_READY',
            'REVIEW_REQUIRED'
        ) THEN r.outcome
        WHEN r.outcome = 'NOT_APPLICABLE'
            THEN 'N_A_NEEDS_SCOPE_EVIDENCE'
        ELSE 'INDETERMINATE'
    END AS audited_outcome
FROM dq_stream_record_journal AS j
JOIN dq_stream_expected_rules AS e
  ON e.epoch_id = j.epoch_id
 AND e.required
 AND e.applies_to = 'ALL_MESSAGES'
 AND e.evaluation_mode = 'FULL_CENSUS'
LEFT JOIN dq_stream_rule_results AS r
  ON r.epoch_id = j.epoch_id
 AND r.record_version_id = j.record_version_id
 AND r.rule_id = e.rule_id;
```

**View limitation:** This demonstrates only two `FULL_CENSUS` rules over **all messages**. For `WINDOW` rules, rules scoped to certain country/payment types, or rules with dependencies, a separate **expected scope manifest / applicability evidence** is required. Never omit other rules from the view and treat the two present rules as proof of full data-product coverage. `evidence_ref` in the table is also just metadata: production must verify the real artifact and access permissions.

### 12.2. Per-Record Outcome Query

```sql
WITH per_record AS (
    SELECT
        epoch_id, record_version_id,
        COUNT(*) AS expected_rule_n,
        COUNT(*) FILTER (
            WHERE audited_outcome IN ('PASS','FAIL')
        ) AS conclusive_rule_n,
        COUNT(*) FILTER (
            WHERE audited_outcome = 'FAIL'
        ) AS failed_rule_n,
        COUNT(*) FILTER (
            WHERE audited_outcome NOT IN ('PASS','FAIL')
        ) AS pending_rule_n
    FROM dq_stream_record_rule_audit
    WHERE epoch_id = 'E1'
    GROUP BY epoch_id, record_version_id
)
SELECT
    record_version_id, expected_rule_n,
    conclusive_rule_n, failed_rule_n, pending_rule_n,
    CASE
        WHEN pending_rule_n > 0 AND failed_rule_n > 0
            THEN 'BLOCKED_BUT_NOT_FULLY_VALIDATED'
        WHEN pending_rule_n > 0
            THEN 'NOT_FULLY_VALIDATED'
        WHEN failed_rule_n > 0
            THEN 'COMPLETE_FAIL'
        ELSE 'COMPLETE_PASS'
    END AS audited_record_state
FROM per_record
ORDER BY record_version_id;
```

**Expected output:**

| Record versions | Expected | Conclusive | Pending | Audited record state |
| --- | ---: | ---: | ---: | --- |
| E1-R0 to E1-R4 | 2 | 2 | 0 | COMPLETE_PASS |
| E1-R5 | 2 | 2, including 1 FAIL | 0 | COMPLETE_FAIL |
| E1-R6 and E1-R7 | 2 | 0 | 2 | NOT_FULLY_VALIDATED |
| E1-R8 and E1-R9 | 2 | 1 | 1 | NOT_FULLY_VALIDATED |

**Summary:** 10 records, **6 fully validated**, 4 incomplete. When a record has both FAIL and pending, the overall decision can be **BLOCKED** immediately, but **you must not state the record was fully checked**.

### 12.3. Aggregating Rule-Level and Record-Level Coverage

```sql
WITH pairs AS (
    SELECT *
    FROM dq_stream_record_rule_audit
    WHERE epoch_id = 'E1'
),
record_rollup AS (
    SELECT
        record_version_id,
        BOOL_AND(audited_outcome IN ('PASS','FAIL'))
            AS fully_evaluated,
        BOOL_OR(audited_outcome = 'FAIL')
            AS has_confirmed_fail
    FROM pairs
    GROUP BY record_version_id
),
rule_rollup AS (
    SELECT
        COUNT(*) AS expected_record_rule_pairs,
        COUNT(*) FILTER (
            WHERE audited_outcome IN ('PASS','FAIL')
        ) AS conclusive_rule_pairs,
        COUNT(*) FILTER (
            WHERE audited_outcome = 'PASS'
        ) AS pass_rule_pairs,
        COUNT(*) FILTER (
            WHERE audited_outcome = 'FAIL'
        ) AS fail_rule_pairs,
        COUNT(*) FILTER (
            WHERE audited_outcome NOT IN ('PASS','FAIL')
        ) AS unknown_rule_pairs
    FROM pairs
),
record_counts AS (
    SELECT
        COUNT(*) AS total_record_n,
        COUNT(*) FILTER (
            WHERE fully_evaluated
        ) AS fully_validated_record_n,
        COUNT(*) FILTER (
            WHERE fully_evaluated AND has_confirmed_fail
        ) AS confirmed_invalid_record_n,
        COUNT(*) FILTER (
            WHERE NOT fully_evaluated
        ) AS pending_record_n
    FROM record_rollup
)
SELECT
    rc.*,
    rr.*,
    ROUND(
        100.0 * rc.fully_validated_record_n
            / NULLIF(rc.total_record_n,0),2
    ) AS fully_validated_pct,
    ROUND(
        100.0 * rr.conclusive_rule_pairs
            / NULLIF(rr.expected_record_rule_pairs,0),2
    ) AS conclusive_rule_pair_pct
FROM record_counts AS rc
CROSS JOIN rule_rollup AS rr;
```

**Fixture expectations:**

| Metric | Value |
| --- | ---: |
| `total_record_n` | 10 |
| `fully_validated_record_n` | 6 |
| `confirmed_invalid_record_n` | 1 |
| `pending_record_n` | 4 |
| `expected_record_rule_pairs` | 20 |
| `conclusive_rule_pairs` | 14 |
| `pass_rule_pairs` | 13 |
| `fail_rule_pairs` | 1 |
| `unknown_rule_pairs` | 6 |
| `fully_validated_pct` | 60.00% |
| `conclusive_rule_pair_pct` | 70.00% |

Journal `record_state=COMPLETE_PASS` and the full-rule completeness check **are not two independent measurements if emitted by the same engine**, so production should add artifact digests, source-identity reconciliations, and audit writes to catch logic bugs or missing writes.

**Do not report `1/6` as the defect rate across all 10 records without stating scope.** `1/6≈16.67%` is the defect rate **among the 6 fully evaluated records**; that sample may be **biased** because harder-to-check records are waiting. `1/10=10%` is the **confirmed-invalid share** among the 10 captured records, **not an accurate estimate of the final defect rate** across all 10 records.

### 12.4. Finding Every Inconclusive Pair

```sql
SELECT
    record_version_id,
    rule_id,
    recorded_outcome,
    audited_outcome,
    expected_rule_version,
    actual_rule_version
FROM dq_stream_record_rule_audit
WHERE epoch_id = 'E1'
  AND audited_outcome NOT IN ('PASS','FAIL')
ORDER BY record_version_id, rule_id;
```

**Expected output:** 6 rows: E1-R6 and E1-R7 each have two `NOT_EVALUATED` rules; E1-R8 has `CUSTOMER_REFERENCE_VALID=EVALUATION_ERROR`; E1-R9 has `CUSTOMER_REFERENCE_VALID=REFERENCE_NOT_READY`. This is the **pending work backlog**, not a list of invalid source data.

### 12.5. Checking Whether Journal Status Matches Rule Results

```sql
WITH per_record AS (
    SELECT
        epoch_id, record_version_id,
        BOOL_AND(audited_outcome IN ('PASS','FAIL'))
            AS conclusive_all_rules,
        BOOL_OR(audited_outcome = 'FAIL')
            AS any_rule_failed
    FROM dq_stream_record_rule_audit
    WHERE epoch_id = 'E1'
    GROUP BY epoch_id, record_version_id
)
SELECT
    j.record_version_id,
    j.validation_state,
    p.conclusive_all_rules,
    p.any_rule_failed
FROM dq_stream_record_journal AS j
JOIN per_record AS p
  ON p.epoch_id = j.epoch_id
 AND p.record_version_id = j.record_version_id
WHERE j.epoch_id = 'E1'
  AND (
      (j.validation_state = 'COMPLETE_PASS'
       AND (NOT p.conclusive_all_rules OR p.any_rule_failed))
      OR (j.validation_state = 'COMPLETE_FAIL'
       AND (NOT p.conclusive_all_rules OR NOT p.any_rule_failed))
      OR (j.validation_state NOT IN (
           'COMPLETE_PASS','COMPLETE_FAIL'
       ) AND p.conclusive_all_rules)
  );
```

**Expected output:** 0 rows. If a message is recorded as `COMPLETE_PASS` while missing its reference rule result, this query flags a mismatch. **Limitation:** the query still assumes the two-rule manifest is sufficient and PASS/FAIL results carry genuine evidence; source, window, privacy, and publication gates are checked separately.

## 13. PostgreSQL: Measuring Lag Types and Detecting Dangerous Checkpoints

### 13.1. Broker Fetch Lag and DQ Validation Lag Are Not the Same

```sql
SELECT
    epoch_id, topic, partition_id, measured_at,
    broker_end_next_offset - fetched_next_offset
        AS fetch_position_gap,
    fetched_next_offset - raw_durable_next_offset
        AS raw_capture_position_gap,
    raw_durable_next_offset - validated_next_offset
        AS dq_validation_position_gap,
    validated_next_offset - committed_next_offset
        AS validated_not_committed_gap,
    broker_end_next_offset - committed_next_offset
        AS broker_commit_position_gap,
    queue_depth, inflight_count, pause_state, pause_reason
FROM dq_stream_partition_progress
WHERE epoch_id = 'E1';
```

**Fixture expectations:** fetch position gap=0, raw capture gap=0, **DQ validation position gap=4**, validated not committed gap=0, broker commit position gap=4. **Looking only at fetch lag=0**, operators could assume all data has been checked. Even though `fetched_next=10`, DQ has completed contiguously only up to next offset=6.

**Warning:** These offset subtractions are **position gaps**, not always equal to **exact logical message counts**; a partition with gaps, compaction/read-committed semantics, or multi-record messages makes them diverge. Dashboards should state units and use journal/broker metadata to compute distinct logical work when needed.

### 13.2. Detecting Committed Offsets Ahead of Validated Range

```sql
SELECT *
FROM dq_stream_partition_progress
WHERE committed_next_offset > validated_next_offset
   OR validated_next_offset > raw_durable_next_offset
   OR raw_durable_next_offset > fetched_next_offset
   OR fetched_next_offset > broker_end_next_offset;
```

In the sample schema, a `CHECK` constraint ordinarily prevents out-of-order values from being saved. This query remains useful during **migrations, external telemetry ingestion, or audit snapshots lacking constraints**. Moreover, an offset **marked as validated** may lack sufficient actual evidence; always audit the contiguous range against the record journal and rule results before trusting `validated_next_offset`.

### 13.3. Offset Ranges Marked Complete Yet Missing Evidence

In the fixture with contiguous offsets 0..5, we can check directly:

```sql
SELECT
    j.topic, j.partition_id, j.message_offset,
    j.record_version_id, j.validation_state
FROM dq_stream_record_journal AS j
JOIN dq_stream_partition_progress AS p
  ON p.epoch_id = j.epoch_id
 AND p.topic = j.topic
 AND p.partition_id = j.partition_id
WHERE j.epoch_id = 'E1'
  AND j.message_offset < p.validated_next_offset
  AND j.validation_state NOT IN (
      'COMPLETE_PASS','COMPLETE_FAIL'
  );
```

**Expected output:** 0 rows. However, this query **does not prove every offset prior to the validated marker has a journal row**; if a row is missing completely, it will not appear as an error. To verify **no missing positions** in a contiguous-offset fixture, use:

```sql
WITH expected_positions AS (
    SELECT
        p.epoch_id, p.topic, p.partition_id,
        g.message_offset
    FROM dq_stream_partition_progress AS p
    CROSS JOIN LATERAL generate_series(
        p.start_next_offset,
        p.validated_next_offset - 1
    ) AS g(message_offset)
    WHERE p.epoch_id = 'E1'
)
SELECT e.*
FROM expected_positions AS e
LEFT JOIN dq_stream_record_journal AS j
  ON j.epoch_id = e.epoch_id
 AND j.topic = e.topic
 AND j.partition_id = e.partition_id
 AND j.message_offset = e.message_offset
WHERE j.record_version_id IS NULL;
```

**Crucial limitation:** `generate_series` makes sense only for **small, contiguous-offset fixtures**. Do not apply it to production brokers with offset gaps or billions of offsets: you need an **assigned/processed offset ledger**, interval/range audits, and verification of broker semantics; generating every offset causes heavy load and false gap alerts.

### 13.4. Signs of Growing Backlog

Suppose per-minute metrics show:

| Minute | Arrival distinct msg/s | Full DQ durable msg/s | Net delta msg/s | Action |
| --- | ---: | ---: | ---: | --- |
| 01:00 | 6,000 | 6,500 | -500 | Able to drain |
| 01:01 | 9,000 | 6,000 | +3,000 | Monitor high watermark |
| 01:02 | 10,000 | 5,000 | +5,000 | Pause/rate-limit per policy |
| 01:03 | 10,000 | 4,000 | +6,000 | Dependency/queue critical |

**This data is simulated, not measured directly from SQL fixture E1.** Alert thresholds cannot rely solely on `queue_depth`: when `arrival_rate>durable_validation_rate` across multiple windows, project `time_to_queue_full` and `time_to_retention_risk`. Reference store issues drag down completion throughput, so scaling validator workers will not always help.

## 14. PostgreSQL: Recording a Decision When Quality Is Incomplete

In E1 there is **one verified mandatory FAIL**, plus four records not yet fully validated. Under this example, the final release gate must be **BLOCKED_MANDATORY**, keeping `pending_record_n=4` so the obligation to re-evaluate is not forgotten.

```sql
INSERT INTO dq_stream_release_decisions (
    epoch_id, decision, reason_code,
    expected_record_n, fully_validated_n,
    confirmed_invalid_n, pending_record_n,
    evidence_ref, policy_version, decided_at,
    publication_allowed
) VALUES (
    'E1','BLOCKED_MANDATORY','CUSTOMER_REF_MISMATCH',
    10,6,1,4,
    'restricted:decisions/E1/blocking-proof',
    'stream-dq-v3',
    TIMESTAMPTZ '2026-12-10 01:01:15+00',
    FALSE
);
```

A real decision record must reconcile **source snapshot/manifest, all required rule scopes, window-level gates, source completeness, evidence refs, and owner/approval** before concluding. The fixture does not yet include window-level uniqueness/reconciliation, so **never infer from record-level outcomes that the whole window satisfies all quality criteria**.

### 14.1. Checking Consistency Within the Decision Row

```sql
SELECT
    epoch_id, decision, expected_record_n,
    fully_validated_n, confirmed_invalid_n,
    pending_record_n, publication_allowed
FROM dq_stream_release_decisions
WHERE epoch_id = 'E1'
  AND (
       expected_record_n
           <> fully_validated_n + pending_record_n
       OR confirmed_invalid_n > fully_validated_n
       OR (
           decision <> 'ELIGIBLE_TO_RELEASE'
           AND publication_allowed
       )
  );
```

**Expected output:** zero rows. These are only **self-consistency** constraints; a decision can look arithmetically sound yet be wrong on source, rule versions, as-of timestamp, or artifacts. You must reconcile **expected → captured → per-rule results → decision** against a locked snapshot.

### 14.2. Recomputing Record Counts From Outcomes Instead of Trusting Manual Numbers

```sql
WITH r AS (
    SELECT
        epoch_id, record_version_id,
        BOOL_AND(audited_outcome IN ('PASS','FAIL'))
            AS complete,
        BOOL_OR(audited_outcome = 'FAIL')
            AS failed
    FROM dq_stream_record_rule_audit
    WHERE epoch_id = 'E1'
    GROUP BY epoch_id, record_version_id
),
counts AS (
    SELECT
        COUNT(*) AS expected_record_n,
        COUNT(*) FILTER (
            WHERE complete
        ) AS fully_validated_n,
        COUNT(*) FILTER (
            WHERE complete AND failed
        ) AS confirmed_invalid_n,
        COUNT(*) FILTER (
            WHERE NOT complete
        ) AS pending_record_n
    FROM r
)
SELECT
    d.epoch_id,
    d.expected_record_n AS decision_expected,
    c.expected_record_n AS audit_captured,
    d.fully_validated_n AS decision_fully_validated,
    c.fully_validated_n AS audit_fully_validated,
    d.confirmed_invalid_n AS decision_invalid,
    c.confirmed_invalid_n AS audit_invalid,
    d.pending_record_n AS decision_pending,
    c.pending_record_n AS audit_pending
FROM dq_stream_release_decisions AS d
CROSS JOIN counts AS c
WHERE d.epoch_id = 'E1';
```

**Expected output:** decision and audit match at `10/6/1/4`. However, `audit_captured=10` only reflects rows present in the **record journal**; it **cannot** replace the expected producer frame if a message **was never captured**. In production, compare against the broker source manifest, offset deliveries, and committed snapshot.

## 15. Java 17+: Bounded Worker Queue, Never Ack Rejected Work

The Java model below is a **standalone demo using only JDK 17**, without a real Kafka client. It illustrates:

- A **bounded** worker queue, with `AbortPolicy` rejecting tasks when slots are full.
- A `trySubmit` gate returning `RETRY_LATER`; callers **retain the message for resubmission** rather than treating it as processed.
- Workers executing **two mandatory rules** per record and sending results to a **simulated durable sink**.
- Marking an offset processed and proposing a **contiguous next offset** for commit only after the sink **confirms persistence**.
- `FAIL` outcomes still completing processing once **findings/quarantine disposition is persisted**, without ever being allowed to publish automatically.
- Resubmitting the same source key with a different outcome is flagged as a **conflict** rather than silently overwritten.

**Important:** `InMemoryJournal` in the code is a lab mock only: it is **not crash-durable**, so `safeNextOffset` output **must never actually commit Kafka offsets in production**. Real deployment requires durable transactions/outbox/offset ledgers with verifiability, consumer group rebalance handling, and commits on the proper poll thread.

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class BoundedDqBackpressureDemo {
    enum Admission { ACCEPTED, RETRY_LATER }
    enum RuleOutcome { PASS, FAIL }

    record SourceKey(
        String cluster, String topic, int partition, long offset
    ) {}

    record SourceRecord(
        SourceKey key,
        String recordVersionId,
        String rawEvidenceRef,
        String customerId,
        String currencyCode
    ) {}

    record DurableDisposition(
        SourceKey source,
        String recordVersionId,
        String rawEvidenceRef,
        String ruleSetVersion,
        Map<String, RuleOutcome> ruleOutcomes,
        List<String> reasonCodes,
        String resultEvidenceRef
    ) {
        DurableDisposition {
            ruleOutcomes = Map.copyOf(ruleOutcomes);
            reasonCodes = List.copyOf(reasonCodes);
        }

        boolean hasFail() {
            return ruleOutcomes.values().stream()
                .anyMatch(o -> o == RuleOutcome.FAIL);
        }
    }

    static DurableDisposition validate(SourceRecord record) {
        Map<String, RuleOutcome> outcomes = new HashMap<>();
        List<String> reasons = new ArrayList<>();

        boolean customerPresent =
            record.customerId() != null
                && !record.customerId().isBlank();
        outcomes.put(
            "REQUIRED_CUSTOMER_ID",
            customerPresent ? RuleOutcome.PASS
                            : RuleOutcome.FAIL
        );
        if (!customerPresent) {
            reasons.add("MISSING_REQUIRED_CUSTOMER_ID");
        }

        boolean currencyValid =
            "VND".equals(record.currencyCode())
                || "USD".equals(record.currencyCode());
        outcomes.put(
            "APPROVED_CURRENCY",
            currencyValid ? RuleOutcome.PASS
                          : RuleOutcome.FAIL
        );
        if (!currencyValid) {
            reasons.add("CURRENCY_OUTSIDE_APPROVED_DOMAIN");
        }

        // Do not emit payload/PII as plaintext in evidence.
        return new DurableDisposition(
            record.key(),
            record.recordVersionId(),
            record.rawEvidenceRef(),
            "stream-rules-v1",
            outcomes, reasons,
            "restricted:evidence/"
                + record.recordVersionId()
        );
    }

    // MOCK ONLY: simulates an atomic durable transaction
    // for result, findings, and quarantine/hold disposition.
    // An in-memory ConcurrentHashMap does NOT survive a crash.
    static final class InMemoryJournal {
        private final Map<SourceKey, DurableDisposition> stored =
            new ConcurrentHashMap<>();

        void persistAndConfirm(DurableDisposition next) {
            if (next.source() == null
                    || next.recordVersionId() == null
                    || next.rawEvidenceRef() == null
                    || next.resultEvidenceRef() == null
                    || next.ruleOutcomes().size() != 2) {
                throw new IllegalStateException(
                    "Incomplete mandatory evidence"
                );
            }
            DurableDisposition previous =
                stored.putIfAbsent(next.source(), next);
            if (previous != null && !previous.equals(next)) {
                throw new IllegalStateException(
                    "CONFLICTING_RESULT_FOR_SOURCE_KEY"
                );
            }
        }

        int distinctSourceRecords() {
            return stored.size();
        }

        long invalidSourceRecords() {
            return stored.values().stream()
                .filter(DurableDisposition::hasFail)
                .count();
        }
    }

    // Illustrates CONTIGUOUS partition offsets 0..N as in the fixture.
    // Production must rely on a delivered/assigned-offset ledger,
    // handling broker gaps and consumer group ownership.
    static final class ContiguousCompletionTracker {
        private long nextSafeOffset;
        private final TreeSet<Long> completedOutOfOrder =
            new TreeSet<>();

        ContiguousCompletionTracker(long firstOffset) {
            nextSafeOffset = firstOffset;
        }

        synchronized void markDurablyCompleted(long offset) {
            if (offset < nextSafeOffset) return;
            completedOutOfOrder.add(offset);
            while (completedOutOfOrder.remove(nextSafeOffset)) {
                nextSafeOffset++;
            }
        }

        synchronized long nextSafeOffset() {
            return nextSafeOffset;
        }
    }

    static final class BoundedEngine {
        private final ThreadPoolExecutor workers;
        private final InMemoryJournal journal;
        private final ContiguousCompletionTracker tracker;
        private final AtomicInteger rejectedCount =
            new AtomicInteger();
        private final Set<SourceKey> processingFailures =
            ConcurrentHashMap.newKeySet();

        BoundedEngine(
            InMemoryJournal journal,
            ContiguousCompletionTracker tracker
        ) {
            this.journal = journal;
            this.tracker = tracker;
            this.workers = new ThreadPoolExecutor(
                1, 1, 0L, TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(2),
                new ThreadPoolExecutor.AbortPolicy()
            );
        }

        Admission trySubmit(SourceRecord input) {
            if (input == null
                    || input.key() == null
                    || input.recordVersionId() == null
                    || input.rawEvidenceRef() == null) {
                throw new IllegalArgumentException(
                    "Missing source provenance"
                );
            }
            try {
                workers.execute(() -> {
                    try {
                        DurableDisposition candidate =
                            validate(input);
                        // Mark completed only after mock
                        // confirms writing result/findings.
                        journal.persistAndConfirm(candidate);
                        tracker.markDurablyCompleted(
                            input.key().offset()
                        );
                    } catch (RuntimeException error) {
                        // Do not mark completed, do not auto-ack.
                        // Production adapters must schedule replay
                        // and alert with sanitized reason codes.
                        processingFailures.add(input.key());
                    }
                });
                return Admission.ACCEPTED;
            } catch (RejectedExecutionException full) {
                // Queue full: DO NOT drop message or ack.
                rejectedCount.incrementAndGet();
                return Admission.RETRY_LATER;
            }
        }

        void closeAndDrain() throws InterruptedException {
            workers.shutdown();
            if (!workers.awaitTermination(
                    30, TimeUnit.SECONDS
                )) {
                workers.shutdownNow();
                throw new IllegalStateException(
                    "Worker drain deadline exceeded"
                );
            }
        }

        int rejectedAttempts() {
            return rejectedCount.get();
        }

        int failedProcessingSourceKeys() {
            return processingFailures.size();
        }
    }

    public static void main(String[] args)
        throws InterruptedException {
        InMemoryJournal journal = new InMemoryJournal();
        ContiguousCompletionTracker tracker =
            new ContiguousCompletionTracker(0);
        BoundedEngine engine =
            new BoundedEngine(journal, tracker);

        List<SourceRecord> messages = List.of(
            new SourceRecord(
                new SourceKey("cluster-demo","orders.v1",0,0),
                "R0","restricted:raw/R0","C-001","VND"
            ),
            new SourceRecord(
                new SourceKey("cluster-demo","orders.v1",0,1),
                "R1","restricted:raw/R1","C-002","USD"
            ),
            new SourceRecord(
                new SourceKey("cluster-demo","orders.v1",0,2),
                "R2","restricted:raw/R2","","VND"
            ),
            new SourceRecord(
                new SourceKey("cluster-demo","orders.v1",0,3),
                "R3","restricted:raw/R3","C-004","VND"
            ),
            new SourceRecord(
                new SourceKey("cluster-demo","orders.v1",0,4),
                "R4","restricted:raw/R4","C-005","EUR"
            )
        );

        // Simulated DRIVER ONLY with an in-memory source list.
        // DO NOT put such sleep/retry loops directly on
        // a Kafka poll thread: it causes heartbeat/max.poll issues.
        for (SourceRecord message : messages) {
            boolean admitted = false;
            while (!admitted) {
                Admission state = engine.trySubmit(message);
                if (state == Admission.ACCEPTED) {
                    admitted = true;
                } else {
                    // Record remains owned by caller.
                    Thread.sleep(5);
                }
            }
        }
        engine.closeAndDrain();

        System.out.println(
            "journaled_records=" + journal.distinctSourceRecords()
        ); // 5 if mock sink has no errors.
        System.out.println(
            "invalid_records=" + journal.invalidSourceRecords()
        ); // 2 (R2 missing customer, R4 invalid currency).
        System.out.println(
            "next_safe_offset_proposal="
                + tracker.nextSafeOffset()
        ); // 5 since offsets 0..4 all have dispositions.
        System.out.println(
            "rejected_admission_attempts="
                + engine.rejectedAttempts()
        ); // Value may vary due to scheduling.
        System.out.println(
            "processing_failures="
                + engine.failedProcessingSourceKeys()
        ); // 0 in fixture without mock errors.
    }
}
```

### 15.1. What This Example Demonstrates

1. **Bounded queue:** Only one worker and a queue of two pending tasks; when full, `trySubmit` admits nothing more. No unbounded queue in RAM.
2. **Explicit admission reply:** `RETRY_LATER` means not admitted to the worker pool; the caller must retain the source for retry, with no offset ack on this path.
3. **Each record runs two required rules:** Currency and customer; a record can accumulate multiple findings.
4. **FAIL is not dropped:** R2 and R4 still have dispositions persisted; workers never turn them into PASS.
5. **Persist results before marking completed:** When the mock sink throws an exception, the offset is **not** marked completed, enabling replay.
6. **Contiguous completion:** The tracker advances the next safe offset only across **contiguously completed offsets**, never jumping to the highest offset.
7. **Idempotent mock journal:** Same source key/content is a harmless replay; different results/source version raises a conflict.
8. **No Kafka commit inside workers:** The driver prints only a **proposed next offset**; real consumers must commit safely according to partition ownership and checkpoint transaction contracts.

### 15.2. Limitations to Understand Before Production

| Demo limitation | Consequence if copied directly to production | Required addition |
| --- | --- | --- |
| `ConcurrentHashMap` instead of durable DB | Crashes lose all evidence | PostgreSQL transactions/outbox, immutable refs |
| Driver holds `messages` in-memory | Crashes lose unacked items if source isn't durable | Broker/source replay, durable buffer/seek |
| Single partition contiguous offsets 0..4 | Kafka has gaps/read-committed semantics | Assigned offset ledger/checkpoint reconciliation |
| Queue bounded by record count only | Record sizes vary drastically | Byte budget, max payload/field size |
| Caller retry via `Thread.sleep(5)` | Blocks Kafka poll thread and violates `max.poll.interval` | Pause/resume, heartbeat-friendly polling, scheduled retries |
| Worker exceptions tracked only in memory | Cannot recover accurately after crash | Durable retry records, exponential backoff, failure reasons |
| No cancellation/rebalance epoch | Old workers can write/commit after losing partition ownership | Fencing/lease/generation check, drain/revoke handling |
| Demo rules check only 2 fields | Leaves Accuracy/Consistency/Uniqueness/Timeliness unchecked | Full rule manifest and window/reference checks |
| Demo evidence ref carries no bytes | Cannot audit source/validator | Immutable artifact + digest + access policy |
| `shutdownNow` can cancel in-flight tasks | No guarantee work completed | No commit, durable replay, and controlled shutdown |

**Correctness during consumer rebalance:** Kafka consumers are not thread-safe; worker threads **should not call `commitSync` directly**. Send **completion events** back to the coordinator/poll thread, verify partition lease/generation, and commit only the safe **next offset** for partitions still owned. On partition revoke, drain/flush within deadline; non-durable tasks are replayed from the appropriate checkpoint.

### 15.3. If Connection to the Evidence Store Is Lost

Suppose `persistAndConfirm` fails; the code records `processingFailures` without marking the offset. That is **safe regarding non-acknowledgment**, yet not a full recovery workflow. Production requires:

```text
worker result produced
  -> evidence sink write FAIL
  -> record remains unacknowledged or durable-DEFERRED
  -> backoff + circuit breaker
  -> operator alert if SLA/retention risk
  -> retry with same source/rule/version identity
  -> compare stored evidence on duplicate key
  -> only then advance contiguous checkpoint
```

If the sink actually succeeded while the worker timed out **before receiving the acknowledgment**, retries must be **idempotent and compare content fingerprints**. Never clear previous causes or emit duplicate findings merely because a new attempt ran.

## 16. Monitoring Backpressure and Check Quality

A streaming DQ dashboard should display **three metric tiers**: system load, check progress, and decision trustworthiness. Watching CPU or consumer lag alone is insufficient.

### 16.1. Minimum Monitoring Table

| Group | Metric | Meaning and caveat |
| --- | --- | --- |
| **Ingress** | `incoming_records_per_second` | Computed per source identity and window; separate duplicate attempts |
| Ingress | `incoming_bytes_per_second` | Byte budget matters when record sizes vary |
| **Processing** | `validated_durable_records_per_second` | Distinct records with durable results/evidence |
| Processing | `validation_p50/p95/p99_latency` | Validation completion latency, broken down by rule tiers/tenants |
| Processing | `active_worker_count`, `queue_depth_records/bytes` | Capacity and buffer pressure |
| Processing | `admission_rejected_attempts` | Rejections due to full queue, **not data failures** |
| **Broker** | `broker_end_next_offset`, `fetched_next_offset` | Fetch position, not DQ completion |
| Broker | `committed_next_offset`, `consumer_lag` | Checkpoint position; record counts need semantics |
| **DQ coverage** | `fully_validated_distinct_records` | Full required-rule outcome coverage |
| DQ coverage | `pending_validation_distinct_records` | Pending work or missing rule results |
| DQ coverage | `conclusive_required_rule_pair_pct` | PASS+FAIL / expected applicable record-rule pairs |
| DQ coverage | `reference_not_ready_records` | Dependency unfinalized, not source invalid |
| DQ coverage | `evaluation_error_records` | Engine/reference timeouts, not source invalid |
| **Source** | `source_manifest_expected_partitions` | Avoids treating arrived files as full source |
| Source | `raw_capture_missing_source_records` | Records missing prior to validation |
| **Results** | `confirmed_invalid_record_n` | Distinct records with verified FAIL |
| Results | `failed_rule_finding_n` | Rule violations count, may exceed record count |
| **Windows** | `event_time_watermark_lag_seconds` | Window closing progress; requires watermark semantics |
| Windows | `late_events_n`, `window_revision_n` | Risk of corrected/retracted outputs |
| **Evidence store** | `evidence_write_error_rate` | Result persistence failures that can halt acks |
| Evidence store | `orphan_artifact_n` | Results and artifacts mismatched with ledger |
| **Risk** | `oldest_pending_record_age` | SLO and retention-loss risk |
| Risk | `time_to_queue_full_estimate` | Saturation forecast under assumptions |
| Risk | `time_to_broker_retention_loss` | Time remaining to replay source |
| **Mode** | `pause_duration_seconds` | Scope and duration paused |
| Mode | `degraded_mode_seconds` | Duration without full checks and impact |
| **Publication** | `provisional_release_n` | Provisional releases with policy and consumer restrictions |
| Publication | `publication_without_required_gates_n` | Critical control incident |

### 16.2. Three Denominators to Keep Separate

\[
\mathrm{CapturedCoverage} =
\frac{\#\text{distinct records captured}}
{\#\text{expected source records (if valid manifest exists)}},
\]

\[
\mathrm{FullValidationCoverage} =
\frac{\#\text{distinct captured records with all required checks}}
{\#\text{distinct eligible captured records}},
\]

\[
\mathrm{ConclusiveRulePairCoverage} =
\frac{\#\text{required applicable record-rule pairs PASS or FAIL}}
{\#\text{expected required applicable record-rule pairs}}.
\]

**Never force division by 0 into 100%.** A stream lacking an expected source manifest or finalized scope must report `INDETERMINATE/NOT_APPLICABLE` per contract. Zero events during a confirmed holiday is a **valid empty population with evidence**, not automatic validation of all records.

### 16.3. Example Reading of Dashboard E1

```text
Stream:                  orders-live
Epoch:                   E1
Broker fetched:          10/10 message positions (fixture contiguous)
Raw durable:             10/10
Full DQ validated:        6/10
Record-level DQ pending:  4/10
Confirmed invalid:        1/10
Expected rule pairs:     20
Conclusive rule pairs:   14
Queue state:             PAUSED
Release:                 BLOCKED_MANDATORY
```

**Do not report `6/10=60%` as a quality score.** That is **coverage**. Among the 6 checked, one record FAILED and five PASSED; four records remain inconclusive. At scale, separate **coverage deficit** from **defect rate on checked items**, never merging them into a single "error" percentage.

### 16.4. Forecasting Queue Exhaustion and Unreplayable Loss

Suppose the queue has 20,000 free slots, arrival stays at 7,000/s, and durable full validation holds at 5,000/s:

\[
t_{\mathrm{queue\ full}}
\approx\frac{20\,000}{7\,000-5\,000}=10\,s.
\]

Alerts should evaluate across **multiple windows and actual byte usage**. If the oldest unprocessed record only has 9 seconds left before broker retention expires, treat that as a **very high source-loss risk**, even while queue memory still has headroom. If reference timeouts drop throughput to 2,000/s, the 10-second estimate is invalid.

### 16.5. Alerts Must Carry Owners and Next Actions

| Trigger | Interpretation | Action / owner |
| --- | --- | --- |
| Queue high watermark, completion rate below arrival | Backlog starting to accumulate | Pause/throttle, streaming owner |
| Low broker lag, high DQ lag | System polls faster than validation | Reduce intake/cap inflight, DQ owner |
| Evidence sink timing out repeatedly | Cannot prove results durable | Circuit breaker, stop acks, storage owner |
| Reference timeouts rising | Reference infra/source degraded | Throttle lookups, mark pending, reference owner |
| Watermark stalled despite broker arrival | Stalled consumer or event-time semantics | Check partitions / watermark logic |
| Oldest pending near broker retention | Risk of unreplayable loss | Prioritize durable capture / incident |
| Mandatory rule pending past SLO | Not eligible for release | Block final; data product owner |
| High-volume group starving other sources | Starvation/fairness issue | Per-tenant credits and aging |
| Same result key with different digest | Replay conflict / nondeterminism | Integrity incident and freeze release |
| DQ score jumps after skipping checks | Broken denominator/policy | Audit expected rules + coverage |
| Provisional output used downstream as final | Release contract breach | Block/quarantine product, notify consumers |

Grouped alerts should include `stream_id,epoch_id,topic/partition,rule_id,policy_version,reason_code,first_seen,last_seen,lag,queue_depth,oldest_pending_age,evidence_ref`. Never push raw payloads or PII to broad alert channels.

## 17. Runbook for Backlog and Check-Quality Degradation

### Step 1 — Isolate the Failure Source From Signals

Compare `incoming`, `fetched`, `validated-and-durable`, and `committed`:

1. Did `incoming_rate` spike due to a producer burst?
2. Did `validation_latency` spike due to slow rule computation, data skew, or state stores?
3. Did `reference_timeout_rate` rise due to the reference source?
4. Did `evidence_write_latency` rise due to output storage?
5. Did `consumer_lag` grow due to slow poll/commit or downstream DQ?
6. Did a recent deploy or new rule version increase per-record cost?
7. Does a partition/tenant have huge payloads or messages triggering quadratic parser behavior?

**Do not infer from "lag increasing" that consumer count must be scaled up** when rules call a shared congested reference service.

### Step 2 — Protect Zero-Data-Loss Boundaries

- Record `epoch_id/source/offset ranges`, queue depth, consumer group ownership, and durable raw refs.
- Identify the **current commit point** and the **earliest non-durable record**.
- Enable bounded admission, per-partition pauses, or upstream rate limiting.
- Check source retention and replay availability.
- Do not commit prior to writes/acks per contract; do not purge queues/dead-letter stores lacking a recovery source.
- If workers must restart, preserve **consumer ownership/checkpoint policies**; never reset offsets arbitrarily.

### Step 3 — Preserve Incomplete Results and Classify Release Rights

Catalog:

```text
source captured but validation pending
mandatory rules with no result
mandatory rules with confirmed FAIL
reference not ready
evaluation errors/retry budgets exhausted
window not finalized
evidence artifact missing/unavailable
```

Return `INDETERMINATE` if evidence is missing with no mandatory FAIL; return `BLOCKED_MANDATORY` once a confirmed FAIL exists, **without hiding pending rules**. If business allows provisional output, require approved policy, consumer restrictions, and a recheck schedule before release.

### Step 4 — Resolve the Bottleneck

- CPU-bound: profile/optimize validation rules, cut allocations, add workers if compute headroom exists.
- IO-bound: bounded async calls, connection pooling, budgeted timeouts.
- Reference-bound: **properly versioned/TTL-bounded** caches, circuit breakers, bulkheads, and QPS limits.
- Evidence-bound: safe batch writes, partitioned storage, outbox, increase sink capacity or reject admission.
- Partition skew: rebalance sources/keys per contract; consider repartitioning while preserving ordering/identity.
- State-store blowup: review windows/TTLs/correctness; never drop state required by mandatory checks just to free RAM.

**Optimizations must preserve rule semantics.** Switching exact uniqueness to an approximate Bloom filter changes false-positive/negative guarantees; never mark an equivalent `PASS` after changing algorithms without policy/version changes and verification.

### Step 5 — Recover, Drain, and Verify

```mermaid
flowchart TD
    A["Pressure mitigated"] --> B["Confirm source retention and replay plan"]
    B --> C["Resume bounded intake"]
    C --> D["Replay deferred records with same source identity"]
    D --> E["Persist required rule results and evidence"]
    E --> F["Reconcile captured/validated/pending per scope"]
    F --> G{"All mandatory gates conclusive?"}
    G -->|"No"| H["Keep blocked/indeterminate; retry or review"]
    H --> D
    G -->|"Yes"| I{"Any mandatory FAIL?"}
    I -->|"Yes"| J["BLOCKED + remediation"]
    I -->|"No"| K["Finalize window/source and release approval"]
    K --> L["Publish corrected/versioned output if permitted"]
```

Verify:

1. Backlog drained by **distinct source identities**, not merely queue depth near 0.
2. Source/captured vs. validated/pending/quarantine counts match at the snapshot.
3. Expected rule manifest has complete results, evidence refs, and rule versions.
4. All window-level gates are finalized per watermark/allowed lateness.
5. Retry results did not duplicate record findings.
6. Checkpoints advance strictly along contiguous boundaries without skipping unprocessed offsets.
7. Provisional outputs were re-evaluated and downstream received corrections if needed.
8. Historical SLA/timeliness failures remain logged even after the system returns to normal.

### Step 6 — Post-Incident

Distinguish:

```text
Detected symptom:    VALIDATION_LAG_INCREASED
Initial hypothesis:  TOO_FEW_WORKERS
Verified root cause: REFERENCE_DB_CONNECTION_EXHAUSTION
Impact:              4.000 records delayed / 2 required rules pending
Containment:         THROTTLE_AND_PAUSE
Recovery:            CIRCUIT_BREAKER + REPLAY
Preventive control:  PER_REFERENCE_QPS_BUDGET
Evidence:            epoch IDs, offset snapshots, rule/evidence refs
```

**Never declare root cause verified from symptom alone.** Backpressure may come from new data batches, a rule bug, hot keys, network issues, evidence sinks, or unbounded retries themselves.

## 18. Security and Retention of Pending-Validation Data

Unchecked or parse-failed data often contains **unsanitized information**. Enlarging buffers or enabling DLQs under overload multiplies copies of sensitive data:

| Zone | Risk | Control |
| --- | --- | --- |
| Bounded in-memory queue | PII residing in heap / heap dumps | Payload caps, dump access controls, safe handling |
| Broker retention | Long-lived raw messages in logs | ACLs, encryption, policy-compliant retention |
| Durable deferred store | Copies retained for replay | Source versioning, RBAC/ABAC, retention/erasure |
| DLQ | Unfiltered error payloads broadcast widely | Reason code + restricted raw ref only where proper |
| Validation artifacts | Contains bad values/record identifiers | Mask/limit exposure, audit access |
| Monitoring/tracing | Span tags accidentally capturing payloads | Allowed IDs only, never log raw secrets |
| Provisional output | Users misreading quality and scope | Labels, access control, consumer usage policy |

### 18.1. Overload Does Not Justify Infinite Data Retention

A stream with 7-day broker retention whose evidence policy permits only 2-day raw retention **cannot copy data into a 90-day DLQ** just to outlast backlog while violating privacy rules. Design **replay horizons, retention, data classification, and deletion workflows** up front.

If source retention expires before DQ completes:

- Record `SOURCE_RETENTION_GAP`, offset/partition/source scope, and timestamp.
- Distinguish **unchecked** from **source data no longer available to check**.
- Never silently drop expected rules or mark data passed.
- Follow authoritative source retrieval workflows if still valid; otherwise log **replay unavailable** and block/mark incomplete per policy.

### 18.2. Never Put Raw Payloads Into Exceptions/Alerts

Avoid:

```java
// Anti-pattern: DO NOT use in production.
// log.error("Queue full for record: " + rawMessage);
// metrics.tag("customer_email", emailFromMessage);
// dlq.publish(allSensitiveFieldsWithoutAccessControls);
```

Record **source locator + sanitized codes** instead:

```json
{
  "epoch_id": "E1",
  "topic": "orders.v1",
  "partition": 0,
  "offset": 8,
  "record_version_id": "E1-R8",
  "reason_code": "REFERENCE_TIMEOUT",
  "validation_state": "EVALUATION_ERROR",
  "source_ref": "restricted:raw/E1/offset-8",
  "attempt_ref": "restricted:attempts/E1-R8"
}
```

In real systems, even source refs and record IDs can be sensitive; dashboards must enforce **access restrictions** per tenant/source. Hashing an email or ID number alone does not automatically anonymize data.

### 18.3. Auditing Degraded Mode

A `NORMAL→DEGRADED` transition requires logging/ledger entries:

```text
who/what enabled degraded mode
approved policy version and rule categories affected
start/end time and source/partition scopes
queue/lag/throughput values at transition
durable source/checkpoint positions
which checks were deferred and why
whether provisional outputs were issued
replay completion and final quality decision
```

If someone turns off a mandatory rule via an unaudited toggle, dashboards look greener while real quality drops. Policies must separate **capacity operations permissions** from **authority to alter quality gate definitions**.

## 19. Common Pitfalls and How to Prevent Them

| Pitfall | Why dangerous | Replace with |
| --- | --- | --- |
| Unbounded queue to "avoid dropping messages" | OOM, GC stalls, and crash data loss | Bounded count/bytes + durable replay |
| Bigger queues solve overload | Only delays saturation if `λ>μ` long term | Capacity planning, admission/rate control |
| Fast consumer poll ⇒ DQ is done | Low broker lag while validation lag climbs | Track durable completions and pending items |
| Queue full ⇒ drop and commit | Unrecoverable record loss | REJECT/PAUSE or durable buffering; no ack |
| Kafka `pause` suffices for already-polled items | `pause` doesn't requeue returned records | Bounded adapter buffer or proper seek/replay |
| Commit highest finished worker offset | Skips incomplete gaps | Contiguous validated/durable checkpoint |
| Offset subtraction equals message count everywhere | Offset gaps/compaction/multiple logical items | Ledger of delivered positions and record grain |
| Retries guarantee "exactly once" | Results/side effects can duplicate | At-least-once + idempotency + outbox |
| `ON CONFLICT DO NOTHING` without payload check | Hides overwritten source / nondeterministic results | Content comparison and integrity incident |
| Scaling workers against congested reference DB | Amplifies timeouts and retry storms | Bounded dependency QPS, breakers, bulkheads |
| Immediate unbounded retries | Thundering herd, quota exhaustion | Backoff + jitter, retry budget |
| Retry exhaustion ⇒ source invalid | Turns infra error into data defect | EVALUATION_ERROR and deferred/review |
| Unready reference ⇒ `COALESCE(result,0)` | Treats unmeasured checks as 0 errors | REFERENCE_NOT_READY |
| Skip mandatory rule then report PASS | Violates data product contract | Pending + block final |
| Counting PASS on checked subset as whole source | Selection bias from difficult records | Separate coverage and expected frame |
| One rule PASS ⇒ record complete | Other rules may be pending/FAIL | Full applicable required-rule manifest |
| 0 errors in sample ⇒ all records clean | Omits uncertainty | Sample design, bounds, provisional label |
| High overall DQ score overrides hard gate | Severe defects still get published | Independent mandatory gates |
| Watermark equals `MAX(event_at)` | Max does not prove earlier completeness | Defined watermark/producer completeness |
| State store TTL shorter than late/replay horizon | Loses lookup/duplicate keys | TTL covering window/lateness/recovery |
| Closed window is forever PASS | Late events/retractions change results | Revision and correction policies |
| Overwriting historical states to NORMAL on recovery | Erases SLA/incident evidence | Append-only degradation events |
| Treating DLQ as infinite raw storage | PII leaks, retention violations | Restricted refs, bounded retention, access controls |
| Checkpoint written before evidence upload durable | Loses proof and replayability | Artifact-before-finalize/outbox |
| Rechecking only prior PASS records | Pending group often holds more defects | Replay all deferred/unknown items by scope |
| Autoscaling on CPU despite low partition count | Adds no useful throughput | Per-stage bottleneck/partition analysis |
| Global FIFO starves small tenants | Unfair SLA behavior | Fair scheduling/quotas |
| Disabling logging/evidence under overload | Decisions become uninvestigable | Sanitize/batch writes, tune sink, keep audit |
| Marking FINISHED when queue depth=0 | Inflight/raw/broker lag may remain | End-to-end ledger reconciliation |
| Unbounded payload/field lengths | Malicious records exhaust memory/CPU | Resource budgets, parser timeouts |
| Changing rule meaning under same rule version | Metrics incomparable across runs | Versioned rules/policies and shadow runs |
| Publishing provisional data labeled FINAL | Downstream relies on false confidence | PROVISIONAL + restrictions + correction |
| Ignoring oldest pending retention age | Broker deletes before replay | Retention risk monitor/incident |
| Synthesizing PASS for unarrived events | Hides source completeness gaps | Expected source manifest/partition incident |
| Missing source treated as "0 errors" | No data to evaluate | MISSING_SOURCE/INDETERMINATE |

## 20. Functional and Resilience Test Suite

The following cases apply to architectures with a durable broker and a validation pipeline tracking source identity. The goal is to prove **no silent data loss or false conclusions under degradation**, not merely fast worker execution.

| Test | Scenario | Expected outcome |
| --- | --- | --- |
| T01 | Sustained 10,000/s arrival, 6,000/s completion | Backlog +4,000/s; alert and backpressure |
| T02 | Queue capacity 60,000, backlog growth 4,000/s | Time-to-full ~15s if initially empty and rates constant |
| T03 | Queue full when submitting record R | Not accepted, not acked; caller retains/retries |
| T04 | Producer/API receives 429 | Proper retry policy, not treated as accepted |
| T05 | Kafka consumer pauses after poll batch | Polled messages retained or redelivered |
| T06 | Queue depth drops below low watermark | Resumes if dependency healthy and credits available |
| T07 | Queue depth high while sink healthy | Diagnose CPU/rule cost before scaling |
| T08 | Queue low while reference circuit breaker OPEN | Does not resume unconditionally |
| T09 | 50 MB payload in queue capped at 10,000 items | Byte/max-message budget stops memory blowup |
| T10 | Tenant A sends 90% of traffic | Tenant B does not starve under fairness policy |
| T11 | Reference DB timeouts increase after scaling workers | Throttle QPS/bulkhead; no unbounded retry expansion |
| T12 | Retry budget exhausted | EVALUATION_ERROR/DEFERRED, not source-invalid |
| T13 | Reference not finalized | REFERENCE_NOT_READY, not PASS |
| T14 | Schema PASS, uniqueness pending | Record not marked FULLY_VALIDATED |
| T15 | Mandatory FAIL plus 2 pending required rules | BLOCKED, preserves pending count/reasons |
| T16 | No FAIL yet one mandatory result missing | INDETERMINATE, no FINAL publication |
| T17 | Sample rule 100/100 PASS | Not treated as full census |
| T18 | Optional profiling slow | Deferrable per policy; never replaces hard gates |
| T19 | Provisional release with labels and restrictions | Permitted use cases only; requires recheck |
| T20 | Provisional output routed to settlement | Blocked by policy/security gate |
| T21 | Offsets 100, 102, 103 done; 101 unfinished | Does not commit next=104 before 101 durable |
| T22 | Offset gaps from broker visibility | Checkpoint logic understands delivered positions/gaps |
| T23 | Raw sink confirms while DQ unfinished | Raw handoff keeps separate DQ checkpoint or source uncommitted |
| T24 | DQ result persistence fails after validation succeeds | Not marked durable/acked; retried |
| T25 | Sink commit succeeds while ack response times out | Idempotent replay, compares evidence |
| T26 | Same logical key replayed with identical content | Does not duplicate findings |
| T27 | Same key replayed with different rule output | Conflict/incident raised, never silent `DO NOTHING` |
| T28 | Consumer rebalance mid-flight | Stale worker loses partition ownership and cannot commit |
| T29 | Worker shutdown with queue/inflight remaining | Drains or leaves for source replay; no non-durable ack |
| T30 | Broker fetch lag=0, DQ lag>0 | Dashboard shows pending validation |
| T31 | Window watermark still open | Window gate stays PENDING, not FINAL |
| T32 | Late event after finalized window | Re-evaluate/retract/version per policy |
| T33 | State TTL shorter than allowed lateness | Test catches risk of false uniqueness PASS |
| T34 | Slow producer while consumer fast | Source timeliness delay; not blamed on DQ |
| T35 | Timely producer while DQ congested | Validation lag flagged, producer not blamed |
| T36 | Broker retention near expiry with deep backlog | Critical alert, durable capture/recovery plan |
| T37 | Raw source expired out of retention | SOURCE_GAP/REPLAY_UNAVAILABLE, no fabricated PASS |
| T38 | E1 has 10 records, 2 required rules, 16 result rows | Audit view yields 20 expected pairs and 6 unknown |
| T39 | E1 journal lists 6 COMPLETE, 4 unready | Rule-level audit confirms 6/10 |
| T40 | Customer rule result deleted from a COMPLETE_PASS | Journal/evidence audit detects mismatch |
| T41 | Source manifest missing entire partition | Source-level incident, not auto-PASS on zero records |
| T42 | Rule version mismatches expected | INCOMPLETE_EVIDENCE; stale result ignored |
| T43 | Source count matches expected via duplicate masking missing | Identity reconciliation catches gap |
| T44 | One record produces three findings under one rule | 1 affected record, 3 findings |
| T45 | Continuous intake via bounded credits under burst | No OOM, admission decisions evidenced |
| T46 | One source exhausts reference permits | Resource isolation/fairness holds |
| T47 | Evidence artifact contains raw PII | Proper ACL/audit, no plaintext logging |
| T48 | DLQ sink fails after producer acked | Test catches lost-message risk; outbox/transaction |
| T49 | Recovery after 10 min, backlog drains to 0 | Reconciles all distinct source records and mandatory results |
| T50 | Complete new run after backfill | Preserves degraded/late history on prior run |
| T51 | Score rises after bypassing expensive checks | Coverage audit catches rule-set change |
| T52 | Repeated timeouts trigger retry storm | Circuit breaker and backoff stop amplification |
| T53 | Delayed event from out-of-order partition | Watermark follows semantics, window doesn't close early |
| T54 | Zero messages in valid off-peak hour | Expected source/calendar evidence present, not blind 100% |
| T55 | Kafka message packs multiple business items | Count/identity grain includes item ordinal where needed |
| T56 | Final release attempted with pending required gate | Fail-closed / block final and alert |

### 20.1. Invariants to Verify Continuously

```text
For each source record version in an approved epoch:
    raw_durable + full_validation + release accounting
    must be traceable by source identity.

For each required applicable rule:
    missing result != PASS
    evaluation error != source data FAIL
    reference not ready != value zero

For each partition:
    committed checkpoint must not skip non-durable work
    under the declared handoff contract.

For each finalized quality decision:
    all required source/rule/window/score gates
    must have evidence or explicit BLOCK/UNKNOWN reasons.

For each retry:
    same logical result key + different content
    is a conflict, never silent dedup.

For each provisional release:
    purpose, scope, restrictions, expiry/recheck and
    downstream correction policy must be recorded.
```

**Modeling note:** `raw_durable + full_validation + release accounting` here denotes a lifecycle chain, **not arithmetic addition of three counts**. One record can simultaneously be raw-durable and validated, so never use that phrasing as a statistical identity. Define mutually disjoint buckets at the same cutoff if constructing a conservation equation.

### 20.2. Testing Observability, Not Only Outcomes

For a record delayed because the queue was full, check:

1. Are `source locator` and raw ref present for the exact epoch/source version?
2. Is there an **admission/rejection/pause event** explaining why it wasn't validated yet?
3. Are **results of already-run rules** preserved without auto-assigning PASS to pending rules?
4. Are **retry attempts** separated from **logical results**?
5. Can you locate the earliest unfinished offset/record without confusing it with fetch position?
6. Is there enough evidence to tell whether pausing came from **CPU, reference, sink, or source**?
7. Post-recovery, can conclusive records be reconciled at the same grain?
8. If raw retention expires, does the system clearly report replay unavailability instead of generating fresh results?

## 21. Practice Exercises

### 21.1. Scenario A — Calculating Rates, Backlog, and Capacity

An event-stream validation pipeline:

```text
Input rate  = 12.000 distinct events/second
DQ completion + durable evidence rate = 8.000/second
In-memory bounded queue capacity = 100.000 events
Queue currently contains 20.000 events
```

Assume both rates are constant over a short interval and queue depth shares the same grain.

1. By how many events per second does the backlog grow?
2. Starting from 20,000 in queue, how many seconds until it hits 100,000 without throttling?
3. If the producer slows to 5,000/s while DQ maintains 8,000/s, roughly how long to drain 60,000 events?
4. If completion rate drops to 3,000/s due to reference timeouts, will raising queue capacity to 200,000 solve long-term overload?
5. At 20 KiB average payload/record, roughly how many GiB of payload does a 100,000-record queue hold, excluding object overhead?
6. Why must `Little's Law L=λW` be used cautiously while backlog is growing unstably?
7. Propose high/low watermarks for a 100,000-slot queue and explain why hysteresis is needed.
8. If the oldest record only has 15 seconds of broker retention remaining while queue saturation is projected in 20 seconds, which alert takes priority?

### 21.2. Scenario B — Inspecting Dataset E1

SQL dataset `E1` has:

```text
Captured source messages:   10 (offsets 0..9, contiguous in fixture)
Expected mandatory rules:    2 for every message
Logical rule results:       16
Conclusive rule pairs:      14
Fully validated records:     6
Confirmed-invalid records:   1
Pending records:             4
```

9. How many **expected record-rule pairs** are there?
10. How many rule pairs remain inconclusive? Classify which records are `NOT_EVALUATED` vs. `REFERENCE_NOT_READY/EVALUATION_ERROR`.
11. Compute full record validation coverage and conclusive rule-pair coverage.
12. What is `1/6≈16.67%`? Can it be reported as the error rate of the full E1 source?
13. What does `1/10=10%` allow us to conclude? What remains unknown?
14. If `CUSTOMER_REFERENCE_VALID` on E1-R2 is deleted while the journal still says COMPLETE_PASS, which query must catch it?
15. If `RAW_SCHEMA_VALID` on E1-R9 PASSES while customer reference remains NOT_READY, is that record fully validated?
16. Write SQL listing inconclusive expected record–rule pairs without omitting records that lack any result row.
17. Write SQL counting conclusive results per `rule_id` and distinguishing `PASS/FAIL` from `EVALUATION_ERROR`.
18. If the source manifest expects 11 records while the journal holds only 10, can you report `10/10 full coverage` once E1 drains? What additional control is needed?

### 21.3. Scenario C — Offsets, Checkpoints, and Idempotency

A Kafka consumer processes contiguous offsets 200, 201, 202, 203 of partition 2:

```text
offset 200 -> persisted validated PASS
offset 201 -> evidence sink timeout, not durable
offset 202 -> persisted validated PASS
offset 203 -> persisted validated FAIL and quarantine durable
```

19. If the previous checkpoint was `200`, what is the highest proposed `committed_next_offset` while 201 is unfinished?
20. Why cannot `204` be committed even though the worker handling 203 finished?
21. Once 201 persists successfully after retry, where can the checkpoint advance in a contiguous-offset fixture?
22. If the consumer polls a batch and then calls `pause`, do the already-polled messages return automatically to the broker?
23. With a raw-durable-first handoff committing before validation, what additional ledger and conditions prevent losing validation ability?
24. If retrying the same `cluster/topic/partition/offset` yields different evidence, why is `ON CONFLICT DO NOTHING` unsafe?
25. What changes when consumer rebalancing reassigns partition 2 to another worker?

### 21.4. Scenario D — Degraded Mode, Rules, and Watermarks

A data product has 5 mandatory rules: 3 are conclusive PASS and 2 remain pending due to overload. An optional anomaly profiling suite is also slow.

26. Can the final conclusion be PASS? State the appropriate outcome.
27. Can optional profiling be deferred under policy? Does that permit deferring the 2 mandatory rules and publishing final?
28. If one of the 3 checked mandatory rules FAILS, how does the overall conclusion change while 2 stay pending?
29. If a provisional dashboard must be published, what fields must the evidence envelope include?
30. With 0 defects in a 100-record sample out of 100,000 records, what conclusion is prohibited?
31. If the watermark has not passed window end + allowed lateness, can stateful uniqueness be finalized yet?
32. If an event arrives late after window output was published, what record/retraction/version is needed?
33. Why does an advancing event-time watermark not prove the producer emitted every prior event?

### 21.5. Scenario E — Operations and Security

34. High queue depth, low broker lag, high reference timeouts. What do you investigate before adding workers?
35. If the evidence store fails after the validator computes PASS in memory without persisting, what must checkpointing do?
36. How do you distinguish a silent-producer incident from a backpressured consumer?
37. One tenant sends 95% of traffic and occupies all worker slots. Propose a fairness policy without skipping mandatory checks.
38. Broker raw retention has 10 minutes left while backlog drain is projected at 40 minutes. How must recovery change?
39. A record containing PII causes a validator exception under overload. What belongs in logs and where should raw stay?
40. After backlog returns to 0, how do you prove no DQ work remains pending?

## 22. Answers and Explanations

### 22.1. Scenario A Answers — Questions 1–8

1. `λ−μ=12.000−8.000=4.000` records/s; backlog grows by 4,000/s without throttling if rates hold steady.
2. Free queue capacity is `100.000−20.000=80.000` slots. At 4,000/s net growth, `t≈80.000/4.000=20` seconds, before bursts/overheads.
3. With arrival at 5,000/s and completion at 8,000/s, net drain rate is 3,000/s. `60.000/3.000=20` seconds under steady state.
4. No. At 12,000/s arrival vs. 3,000/s completion, backlog grows at 9,000/s; enlarging the queue only delays saturation. You must cut intake, restore dependency capacity, or scale real throughput.
5. `100.000×20 KiB=2.000.000 KiB≈1.907 GiB` payload, excluding Java objects, decoded strings, and retry state. You need a byte budget and max record size.
6. Little's Law assumes **steady state** over consistent measurement boundaries. When backlog grows without bound, waiting time keeps shifting; never treat it as an exact SLA.
7. E.g., pause at ≥80,000 and resume at ≤30,000, combined with reference/sink health and latency. Hysteresis prevents continuous pause/resume oscillation.
8. **Broker retention loss risk** must fire critically first, because records can be purged by the broker **before** the queue fills up. Verify replay sources/durable capture and a recovery plan.

### 22.2. Scenario B Answers — Questions 9–18

9. `10×2=20` expected record-rule pairs in a fixture with two rules applying to every message.
10. `20−14=6` inconclusive pairs: E1-R6 and E1-R7 each lack **two** results (4 NOT_EVALUATED), E1-R8 has customer EVALUATION_ERROR, and E1-R9 has customer REFERENCE_NOT_READY (2 unready results).
11. Full validation record coverage `6/10=60%`; conclusive rule-pair coverage `14/20=70%`.
12. `1/6≈16.67%` is the confirmed-invalid share among the **6 fully validated records**; it cannot be assumed representative of the full source because pending records may not be random.
13. `1/10=10%` is the **confirmed defective rate across all 10 captured records** as of the cutoff, not the final true defect rate. Four records are incomplete and may still hide defects.
14. Query in Section 12.5: compare `journal_state` against `conclusive_all_rules/any_rule_failed` from the expected-rule audit. Dropping E1-R2's customer result turns it into `NOT_FULLY_VALIDATED` in the audit and surfaces a mismatch.
15. No. E1-R9 has schema PASS but customer reference `REFERENCE_NOT_READY`; status is inconclusive.
16. Query `dq_stream_record_rule_audit` (Section 12.1) filtering `audited_outcome NOT IN ('PASS','FAIL')`; the view drives from journal × expected rules and `LEFT JOIN`s results. Sample query:

```sql
SELECT record_version_id, rule_id, audited_outcome
FROM dq_stream_record_rule_audit
WHERE epoch_id = 'E1'
  AND audited_outcome NOT IN ('PASS','FAIL')
ORDER BY record_version_id, rule_id;
```

17. Example:

```sql
SELECT rule_id,
       COUNT(*) FILTER (
           WHERE audited_outcome IN ('PASS','FAIL')
       ) AS conclusive_pairs,
       COUNT(*) FILTER (
           WHERE audited_outcome = 'PASS'
       ) AS pass_pairs,
       COUNT(*) FILTER (
           WHERE audited_outcome = 'FAIL'
       ) AS fail_pairs,
       COUNT(*) FILTER (
           WHERE audited_outcome NOT IN ('PASS','FAIL')
       ) AS unknown_pairs
FROM dq_stream_record_rule_audit
WHERE epoch_id = 'E1'
GROUP BY rule_id;
```

`RAW_SCHEMA_VALID` has 8 conclusive / 2 unknown; `CUSTOMER_REFERENCE_VALID` has 6 conclusive / 4 unknown.

18. No. If the producer manifest expected 11 distinct records while the journal has only 10, a **source coverage gap** exists. You must use an authoritative source/partition manifest or delivery ledger rather than letting the journal define its own expected population.

### 22.3. Scenario C Answers — Questions 19–25

19. With 200 finished, next safe offset is **201**; record 201 is not durable yet so progress cannot step past it.
20. Out-of-order completion of 202/203 does not guarantee 201 was saved. Committing 204 allows a crash/restart to resume past 201, dropping validation work.
21. Once 201 succeeds, all offsets 200..203 are durably completed under the fixture, so next safe offset can become **204**.
22. No. `pause` stops fetching more from partitions; it **does not automatically requeue batches already returned by poll**. The adapter must keep them in a bounded buffer or ensure proper replay/seek without ack-and-drop.
23. Requires genuinely **durable and retrievable** raw capture, source locators, an independent DQ work ledger/checkpoint, idempotent results, retention, and reconciliation. Source commit happens only after the verified **handoff contract**; DQ still reports pending until done.
24. Same-key conflict with different content can stem from changing source versions, nondeterministic evaluators, unbumped rule versions, or storage corruption. `DO NOTHING` conceals an event needing investigation; compare fingerprints/evidence and open an incident.
25. Commits must verify **partition ownership / consumer group generation**. A worker losing ownership cannot commit offsets from stale work. Non-durable tasks must replay; coordinator/fencing protects checkpoints.

### 22.4. Scenario D Answers — Questions 26–33

26. No. Three PASS and two pending mandatory rules ⇒ `INDETERMINATE/PARTIALLY_VALIDATED`, lacking final gate coverage.
27. Optional profiling may be deferred if policy allows and audits it. That **does not permit** omitting the two mandatory rules from a final release. Provisional publication is possible **only** when permitted by product/policy, with labels/restrictions.
28. Overall conclusion should be **BLOCKED_MANDATORY**, while retaining the **two pending reasons**. Never coerce pending rules to FAIL or PASS.
29. Include `data product/scope/window,run/epoch,source snapshot,rule-set/policy version,expected/conclusive/pending checks,record coverage,owner,reason,approved provisional policy,permitted consumers,recheck deadline,correction/retraction plan,release version`.
30. You cannot conclude **0 defects across 100,000 records** from 0 defects in 100 sampled records; you need sampling frame/selection/uncertainty details and an inference policy.
31. Normally window-level uniqueness cannot be finalized per contract until watermark/inputs complete. Wait for end + allowed lateness or apply an evidenced provisional/partial policy.
32. Emit `window-v2` or a retraction/correction event per data product contract, downstream lineage, and `window-v1` history; never silently erase prior output.
33. A watermark may simply be a progress estimate or max observed event time, not proof that every prior event arrived. Use stronger producer source-completeness commitments/manifests when proof is needed.

### 22.5. Scenario E Answers — Questions 34–40

34. Check reference service latency/QPS/connection pools first. Low broker lag only reflects fetching; high DQ lag points to reference timeouts. Adding workers can worsen DB congestion.
35. Do not mark results durable and do not commit past records lacking evidence. Use bounded retries/breakers/deferred state, outbox, and storage alerts; advance checkpoints only after handoff confirmation.
36. Compare upstream producer manifests/send timestamps, broker append offsets, consumer fetch progress, and validated/durable progress. Missing before the broker differs from sitting inside the broker awaiting validation.
37. Apply per-tenant quotas/credits, weighted fair scheduling, aging, and dependency bulkheads. Small tenants still progress; all mandatory rules stay tracked as expected and must pass policy before final release.
38. With 40-minute drain exceeding 10-minute retention, **simply waiting will fail**. Enable admission controls, secure authorized durable raw capture or add capacity / shed traffic, raise a source-loss risk incident, and reconcile after recovery. Never promise broker replay past TTL expiry.
39. Log permitted `epoch/source/topic/partition/offset,reason_code,attempt_id,rule_version`; keep raw payloads inside ACL/retention-governed audited storage. Never put customer PII into exceptions/metric tags/alerts.
40. Prove end-to-end across **expected source frame → captured identities → expected applicable rules → per-rule conclusions/evidence → window gates → checkpoints → decision** for the exact snapshot. Queue depth=0 is insufficient if inflight work, unfetched source, pending references, or unpersisted artifacts remain.

## 23. Implementation Checklist for Backpressure and DQ Degradation Controls

- [ ] Clearly define **source/data product, consumer group, broker/topic/partition, record grain, and epoch/window/cutoff**.
- [ ] Maintain **source identity + immutable raw reference + retention policy** sufficient for contract-compliant replay.
- [ ] Distinguish `event_at,broker_append_at,received_at,validated_at,evidence_durable_at,committed_at,published_at`.
- [ ] Define an authoritative **expected source/partition/record frame**; never treat polled records as the entire source.
- [ ] Define **expected required rule manifest** and applicability across source, tenant, record, and window.
- [ ] Rule outcomes distinguish `PASS,FAIL,NOT_EVALUATED,EVALUATION_ERROR,REFERENCE_NOT_READY,REVIEW_REQUIRED,NOT_APPLICABLE`.
- [ ] Never coerce PASS for rules that did not run, timed out, lacked finalized references, or lack evidence.
- [ ] Separate **hard gates** by policy from deferrable quality scores/diagnostics.
- [ ] If any mandatory FAIL exists, BLOCK final; if rules/evidence are missing with no FAIL, report INDETERMINATE.
- [ ] Never treat sampling results as full-census PASS without an approved statistical policy.
- [ ] Enforce **queues bounded by record count and bytes**, max message size, parser field lengths, and timeouts.
- [ ] Return explicit **admission results**; rejected work means unaccepted, **never acked**.
- [ ] Design `pause/resume` with high/low watermarks and health conditions to avoid oscillation.
- [ ] Never treat `pause` as requeuing messages already returned by `poll`.
- [ ] Apply **fairness/credit budgets** by tenant/source/rule tier so small sources never starve.
- [ ] Separate CPU, reference, evidence-sink, and state-store bottlenecks before autoscaling.
- [ ] Cap reference service concurrency/QPS; use circuit breakers and backoff+jitter retries.
- [ ] Enforce retry budgets, schedules, and durable deferred state when transient failures cannot retry immediately.
- [ ] Separate **logical records/results** from **execution attempts**; never add retries into invalid counts.
- [ ] Tie idempotency keys to source namespace/cluster/topic/partition/offset or item ordinal and rule/version/scope.
- [ ] Compare-on-conflict; **same key different content** must raise an integrity incident.
- [ ] Explicitly specify raw-durable handoff vs. validation-complete handoff prior to source commit.
- [ ] Track **fetched, raw durable, validated, committed next offsets** and scope evidence per partition.
- [ ] Commit only contiguously safely completed positions; never use max completed worker offset.
- [ ] Handle Kafka offset gaps/transactional visibility; never assume every offset contains one logical record.
- [ ] Consumer rebalance/revoke runs **fencing/partition ownership checks** before commit.
- [ ] Workers never invoke Kafka consumer commits from unauthorized asynchronous threads.
- [ ] Checkpoints advance only after results, evidence/quarantine, and side effects are durable per contract.
- [ ] Across multiple stores, enforce outbox, reconciliation, orphan-artifact recovery, and durable work ledgers.
- [ ] Early-committed raw capture maintains an **independent DQ checkpoint** and downstream replay capability.
- [ ] Monitor **broker fetch lag** separately from **DQ validation lag**, queue depth, inflight count, and durable evidence rate.
- [ ] Measure arrival bytes/sec, msg/sec, validation latency/throughput, and reference/evidence error rates.
- [ ] Forecast time-to-full, time-to-drain, and retention-loss risk on consistent grain and assumptions.
- [ ] Mark `FULLY_VALIDATED` only when all applicable required rules complete for the record/scope.
- [ ] Both record-level gates and **window-level/stateful gates** must carry evidence before final release.
- [ ] Watermarks carry declared semantics; `MAX(event_at)` alone is not a completeness watermark.
- [ ] State-store TTL/lifecycle covers allowed lateness, checkpoint/recovery, and correction horizons.
- [ ] Maintain policies for late events/retractions/backfills; never silently overwrite published results.
- [ ] Any `PROVISIONAL` release records scope, conclusive/pending coverage, owner, restrictions, expiry/recheck, and version.
- [ ] Prohibit provisional data from entering final/settlement workflows when disallowed by contract.
- [ ] Record degradation events, reason codes, state-transition metrics, and human/system actions.
- [ ] Dashboards keep **source completeness, full-validation coverage, conclusive rule-pair coverage, confirmed invalid** as distinct numbers.
- [ ] Never divide by `0/unknown` and show 100%; preserve evidenced `UNKNOWN/N_A`.
- [ ] Upon recovery, replay **all deferred/unknown records**, not merely easy or previously PASSing ones.
- [ ] Reconcile distinct source records from expected/captured through pending/validated/quarantined to release.
- [ ] Validate all active source epoch/run versions, policy versions, evaluator versions, and artifact references.
- [ ] Never treat queue depth=0 as completion proof while broker/source/validation/window lag persists.
- [ ] Enforce ACLs on raw/DLQ/artifacts, log masking/sanitization, PII retention, and access auditing.
- [ ] Never extend raw retention indefinitely just to outwait broker retention, and never recover deleted data against policy.
- [ ] Test overload, retry storms, partial failures, rebalances, offset gaps, lost evidence, late arrivals, and source gaps.
- [ ] Establish owners/runbooks/alerts for prolonged DEGRADED state, critical mandatory gates, and retention risk.
- [ ] Preserve historical cutoff decisions after backfills, even after final quality is restored.

## 24. Key Takeaways

**Backpressure is a flow-control problem; check-capacity degradation is a decision-trustworthiness problem.** A system can shed load by throttling intake, capping concurrency, pausing partitions, or shifting to durable replay, yet it **must never erase check obligations**, skip mandatory rules, or equate "no FAIL seen" with "PASSED."

In the **DATA_QUALITY** module, protect the chain: **identified source → durable raw record → mandatory rule manifest → per-scope outcomes and evidence → safe checkpoint → authorized release decision**. Use PostgreSQL to see the exact backlog of unchecked records/rules; use Java 17 and bounded admission to prevent OOM and avoid premature acks; monitor broker lag, validation lag, reference/evidence health, and event-time watermarks independently. **Under overload, being slow yet transparent and recoverable beats being fast while dropping data or emitting unsubstantiated quality verdicts.**
