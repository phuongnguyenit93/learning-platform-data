# Distinguishing Result Data from Logs and Monitoring Metrics

A **DATA_PROCESSING** pipeline reads sales events, normalizes product codes, filters out error data, joins reference tables, groups by day and category, and computes revenue. At the end of a run, the system produces very different artifacts: a revenue summary table, log lines reporting files read or errors encountered, records-per-second counters, a trace for a slow request, and a list of quarantined records. All of these might loosely be called "outputs", yet **they do not share the same meaning, reliability, lifecycle, or publication rights**.

Suppose a dashboard displays "Today's revenue: 4,400 cents". That figure must come from **verified, published business results**, not by summing `processed amount=...` log lines or reading the `records_processed_total` metric counter. When a worker crashes and replays an event, logs and attempt counters can increment twice while valid revenue must be added **only once**. Conversely, a metric saying "500 events quarantined" does not tell you *which* events need fixing: you need **quarantine/audit records** persisted per protocol.

This lesson belongs to the **Output Publication** chapter of **DATA_PROCESSING**, focusing on identifying, governing, and using **result data**, **logs/audit trails**, and **monitoring metrics**. Examples connect to Java Collections and the Stream API, batch, streaming, distributed execution, state, time windows, backpressure, failures, and verification.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish business result data, diagnostic logs, audit logs, metrics, traces, and quarantine data by **intended purpose**.
2. Design independent contracts for each output category: schema, keys, durability, retention, access permissions, commit mechanisms, and intended readers.
3. Explain why **processing attempts**, **unique events**, **committed effects**, and **emitted records** are different quantities.
4. Build structured logs, counter/gauge/histogram metrics, and trace correlations without turning them into the source of truth for revenue.
5. Identify which data may be **published**, which is solely for operational observability, and which must be retained for auditing/replay.
6. Write Java 17 code demonstrating separation of result snapshots, audit decisions, operational logs, and metrics—covering replays, skips, and quarantine.
7. Apply the same boundaries to batch, streaming with windows/revisions, shuffles, multi-worker runs, checkpoints, and sinks.
8. Test results and observability using separate invariants, avoiding "green metrics" as a substitute for data-quality evidence.

## 2. Classify by **Contract**, Not by File Format

A `.json` file can hold business events, logs, metric exports, or report results. A Kafka topic can be an **official input event stream** or merely carry diagnostic logs. An SQL table can likewise be a transaction ledger, summary table, audit trail, or telemetry store.

Therefore, you cannot conclude "it's called a log so it doesn't matter" or "it's in a database so it's official results". Examine **purpose**, **identity**, **semantics**, **writers**, **readers**, and **commit mechanics**.

| Data Type | Question Answered | Example |
|---|---|---|
| **Source events / business facts** | What happened per the source contract? | `OrderCreated(eventId, amount, currency)` |
| **Processing results / business output** | After valid transformations, what is the business value? | `daily_sales[USD,PHONE] = 1400 cents` |
| **Operational / application logs** | What did the system attempt, and what warnings/errors occurred? | `stage=join error=DB_TIMEOUT attempt=2` |
| **Audit / decision trail** | Which effective decision was recorded and under which rule? | `eventId=E7 outcome=QUARANTINED rule=INVALID_CURRENCY` |
| **Metrics** | How fast, slow, error-prone, or saturated is execution? | `queue_depth=280`, `retry_attempts_total=53` |
| **Distributed traces** | Which services/stages did one task traverse, and where was time spent? | `traceId` linking ingest -> enrichment -> sink |
| **Quarantine / DLQ** | Which records were ineligible for processing and need repair/replay? | Original payload ref + reason + source position |
| **Publication metadata** | Which result version is authorized to be visible? | `active_run_id, revision, FINAL` |

**Important note:** an **event log with an immutable contract, durable IDs, and replay support** can itself serve as the business source of truth (*event sourcing*). By contrast, diagnostic `logger.info(...)` lines usually **do not** satisfy that contract. Having "log" in the name does not determine data's legal or technical standing.

## 3. Running Example: One Event, Multiple Traces

Suppose the source carries an event:

```text
source       = sales-events
partition    = 0
offset       = 102
eventId      = E-102
kind         = SALE
category     = PHONE
currency     = USD
amountCents  = 1200
eventTime    = 2026-11-29T09:59:00Z
```

After normalizing, filtering, and validating, the event contributes to `(USD,PHONE,2026-11-29)`. The worker writes the result yet crashes before receiving the ACK. During recovery, the event is redelivered.

Artifacts across two attempts:

| Artifact | First Attempt | Replay Attempt | Final Expectation |
|---|---|---|---|
| Source record deliveries | 1 | +1 | May be **2 reads** |
| Log `handling event` | Yes | May repeat | Logs trace execution |
| Metric `attempts_total` | +1 | +1 | May reflect **2 tries** |
| Dedup marker / event ID | Committed on successful attempt | Detects already processed | Same event ID has one effective state |
| Published total revenue | +1200 on valid commit | Must not add +1200 again | **One 1200 contribution** |
| Audit commit | Records one business decision with durable ID | May separately record attempt history | Effective commit stays reconcilable |

If a system counts by **attempt**, two log lines or two counter increments do not prove two business transactions occurred. If the summary table adds twice, that is a **business/commit bug**, even if metrics and logs were collected flawlessly.

## 4. Three Planes: Processing, Control, and Observability

An architecture can separate responsibilities cleanly:

```mermaid
flowchart LR
    A[Source facts / offsets] --> B[Normalize + filter]
    B --> C[Join + aggregate + state]
    C --> D[Staging result]
    D --> E[Validate + publish]
    E --> F[Published result API/table]
    B -.-> L[Structured logs]
    C -.-> L
    E -.-> L
    B -.-> M[Metrics / tracing]
    C -.-> M
    E -.-> M
    B --> Q[Decision / quarantine]
    Q --> R[Audit + replay workflow]
```

In the diagram:

- **Data plane:** transforms data and builds **business outputs**; requires accuracy, identity, versions, commits, and reconcilability.
- **Control/publication plane:** decides runs, checkpoints, quality gates, which version is visible, and which records go to quarantine.
- **Observability plane:** logs/metrics/traces reveal system health, latency/errors, and alerts.

Observability should **observe** progress rather than deciding business state. If the metrics exporter fails, we lose visibility; we must never report all committed revenue as 0 because of it. Conversely, if a report is wrong, you cannot "fix" it by tweaking a metric dashboard without fixing the source of truth and publication pipeline.

## 5. Contract of **Result Data**

Results are what business consumers rely on to settle money, render reports, feed partners, or drive downstream pipelines. Hence they require a stronger contract than a log line.

| Attribute | Example | Rationale |
|---|---|---|
| **Dataset/result key** | `(businessDay,currency,category)` | Distinguishes groups/versions |
| **Value schema** | `event_count: long; total_cents: long` | Enforces types and units |
| **Identity/scope** | `sourceSnapshot, logicVersion` | Reproduces source data and rules |
| **Dedup/commit** | Each valid event creates one effect | Retries do not double-count |
| **Quality gate** | Unit completeness, join cardinality, reconciliation | Blocks publishing missing/wrong results |
| **Visibility** | `STAGING/PROVISIONAL/FINAL` | Tells consumers when safe to use |
| **Revision** | `revision=4` | Corrections and history |
| **Retention** | Retain snapshots for backfill/audit | Future reconciliation |
| **Authorization** | Only authorized roles read dataset | Protects sensitive data |

### 5.1. Choosing Suitable Result Keys

A windowed revenue summary might use:

```text
OutputKey = (
  datasetId,
  logicVersion,
  currency,
  category,
  windowStart,
  windowEnd
)

Revision = 1,2,3,...
Value    = (count, totalCents, visibility)
```

If two currencies share a category, never sum them together. With sliding windows, one event can validly contribute to **multiple windows** per contract; output row count does not equal input event count.

### 5.2. Results Can Be Facts, Aggregates, or Snapshots

Not every result is a single scalar total:

1. **Fact output:** one clean record with stable ID and schema.
2. **Joined output:** matched source key pairs plus join rule version.
3. **Aggregate output:** group/window keys with `SUM/COUNT` or properly mergeable partial state.
4. **Snapshot/table:** set of results sharing `runId`, source snapshot, and revision.
5. **Changelog/upsert:** update/retraction replacing a published result.

Business figures must read from the proper **result type**. Never sum `UPsert total=300` and `UPsert total=350` as if they were two separate transactions.

## 6. Contract of **Operational Logs**

Operational logs answer "*What did the system try to do and what did it encounter?*", not "*How much money did the ledger record?*".

Log levels:

- **DEBUG:** detailed diagnostics, toggleable per environment.
- **INFO:** job lifecycle milestones, batch start/end, snapshot validation, publish notices.
- **WARN:** retries, growing queues, late events, quality near thresholds.
- **ERROR:** STOP-inducing errors, failed transactions, unrecoverable checkpoints.
- **Security/audit logs:** may carry distinct retention and tamper-resistance rules, **separate** from standard application logs.

### 6.1. Write Structured Logs

Instead of:

```text
Cannot write record: something went wrong.
```

Prefer records with stable fields:

```json
{
  "level": "WARN",
  "service": "DATA_PROCESSING",
  "stage": "sink",
  "runId": "sales-run-42",
  "partition": "sales-0",
  "attempt": 2,
  "errorCode": "SINK_TIMEOUT",
  "retryable": true,
  "traceId": "trace-example-89",
  "message": "Sink request timed out; retry scheduled"
}
```

Logs help debug **an execution attempt**, yet should not dump raw payloads, tokens, payment details, PII, or secrets by default. For sensitive fields, use safe internal IDs, hashes/fingerprints, or pointers into access-controlled audit stores.

### 6.2. Why Not Parse Logs to Compute Revenue?

Suppose code logs:

```java
logger.info("Processed amountCents=" + cents);
```

A log collection pipeline can:

- Drop lines on agent/network failure or sampling.
- Duplicate lines on retries.
- Split/merge messages or alter formatting across releases.
- Collect across nodes with skewed clocks.
- Omit lines when log levels are raised.
- Purge logs under shorter retention than reconciliation windows.

Without unique event IDs, transactions, and clear merge rules, summing numbers scraped from logs **is not** reliable aggregation. If an organization **deliberately** uses a durable append-only log as its ledger, it must design schemas, identities, commits, retention, and replay like official source data—a completely different contract from standard loggers.

### 6.3. What to Log at Critical Boundaries?

| Boundary | Useful Log Fields | What Cannot Be Concluded from Logs Alone |
|---|---|---|
| Source read | Source, partition, offset range, attempt | Output committed |
| Validation | Rule/version, error counts, reason codes | Error data repaired |
| Retry | Error code, attempt, deadline/backoff | Prior request had no side effect |
| Checkpoint | Checkpoint ID, start/complete/fail | External sinks committed |
| Quarantine | Quarantine ID/source/reason, commit status | Record returned to business path |
| Publication | Run/revision, gate PASS/FAIL, pointer commit | Consumer caches updated immediately |

A `publish started` log **is not** proof of `publish committed`. If a client times out post-commit, client logs may report an error even though the database already switched pointers. Always query durable state by run/revision/idempotency key.

## 7. **Audit Trails** Differ from DEBUG/INFO Logs

Audit/decision trails answer "*who or which rule accepted, skipped, quarantined, amended, or published a record/version?*". Depending on business needs, they record:

```text
decisionId
sourceName + sourcePartition + sourceOffset + sourceVersion
eventId / businessKey / revision
contractVersion + logicVersion
decision = APPLIED | SKIPPED | QUARANTINED | STOPPED
reasonCode / actor / timestamp
commitId / resultRunId / publicationId
payloadHash or protectedPayloadRef
```

### 7.1. Does Auditing Need Exactly-Once?

If the audit records each **committed effect**, you need unique constraints/identities and transactions so two conflicting "applied" entries cannot coexist. Yet sometimes audits also record **every attempt**, where two attempts for one event are both legitimate.

Separate:

- **Attempt history:** multiple rows may exist for one ID; aids retry debugging.
- **Committed decision state:** one effective decision per key/version; used for progress reconciliation.

A `QUARANTINED` audit record also differs from `APPLIED`: the event is safely held for fixing and **has not** contributed to business output. Never use a single `processed=true` boolean for both if quarantined items must replay later.

### 7.2. Audits Need Durability and Dedicated Access Controls

If auditing serves compliance or reconciliation, never emit it via `logger.info` hoping the log shipper loses nothing. Use transactional outboxes, access-controlled append-only tables, immutable-retention storage, or a formal ledger contract.

**There is no universal rule forcing every audit record into the same transaction as results**; that depends on commit boundaries. Yet if you promise "every committed output has an audit marker" or "never ACK source before quarantine persists", enforce that via the commit protocol rather than two non-transactional statements.

## 8. Contract of **Metrics**

Metrics answer quantitative questions over time, such as:

- How many **records/second** is the pipeline processing?
- What is p95/p99 processing or sink-wait latency?
- How many **bytes** sit in queues?
- Are retries, timeouts, or quarantines spiking?
- How far behind the source are checkpoints/watermarks lagging?

Metrics typically export periodically to monitoring backends. They can experience **lag, dropped samples, resets on process restart**, or cross-instance aggregation. Document units, labels, and definitions explicitly.

### 8.1. Counters, Gauges, Histograms

| Type | Example | How to Read? |
|---|---|---|
| **Counter** | `records_attempted_total` | Increments per measured occurrence; may reset per process lifecycle |
| **Counter** | `sink_retry_attempts_total` | Retry count, not distinct business transactions |
| **Gauge** | `queue_depth_records` | Current waiting items at sample time; rises and falls |
| **Gauge** | `outstanding_payload_bytes` | Bytes held in RAM/in-flight |
| **Gauge** | `active_windows` | Open windows/states |
| **Histogram** | `record_processing_seconds` | Latency distribution; p95/p99 derived per backend math |
| **Histogram** | `sink_commit_seconds` | Commit latency distribution; does not track business state |

Never name a counter vaguely as `processed_total`. "Processed" could mean **parsed**, **started**, **committed**, **published**, or **observed by consumer**. Name metrics to reflect exact boundaries:

```text
source_read_attempts_total
records_validated_total
records_applied_committed_total
records_skipped_committed_total
records_quarantined_committed_total
sink_commit_attempts_total
sink_commit_failures_total
publication_commits_total
```

If `records_applied_committed_total` increments in a pre-commit callback, **the metric name is lying**. Commit counters should fire/recover off **committed** facts; even then, monitoring systems drop samples or reset. For exact effective totals, query the durable ledger/results/commit markers.

### 8.2. Counters Are **Not** Ledgers

Seeing `records_applied_committed_total=10000` never tells you for sure:

- Which exact `eventId`s applied.
- Whether cross-partition duplicates crept in.
- Which currencies/days/categories they belonged to when labels are bounded.
- Whether samples dropped during exporter/collector outages.
- Whether a restart reprocessed an older snapshot.

Metrics suit **trend monitoring and alerting**, not ID/key-level accounting reconciliation.

### 8.3. Label Cardinality

Sensible labels:

```text
service=DATA_PROCESSING
stage=normalize|join|aggregate|sink
outcome=applied|skipped|quarantined
reason=invalid_amount|unknown_schema|timeout
pipeline_version=sales-v3
```

Avoid `eventId`, `orderId`, `customerId`, raw SQL, request bodies, or `traceId` as metric labels: each distinct value spawns a new time series, exploding cardinality and leaking data. Keep granular IDs in access-controlled traces, logs, and audits.

## 9. Traces: Linking a Task's Journey

A record may traverse:

```text
ingest -> parse -> normalize -> enrich -> join -> aggregate -> sink
```

Traces use trace/span contexts to connect steps, especially across services or threads. A trace shows whether a **join lookup took 190 ms** or a **sink commit took 2 seconds**.

Yet traces:

- May be **sampled**; not every event gets a trace.
- Capture **invocations/work**, not necessarily committed business outcomes.
- May hold spans from **multiple retries** of one event.
- Never replace business audits or quarantine records.

A clean pattern puts `traceId`/`runId` in logs, stage spans in traces, and **event identity + commit identity** in audits/results. That lets you correlate across layers without conflating them.

```mermaid
flowchart TD
    A[Event ID / source position] --> B[Commit decision / output result]
    A -.-> C[Trace spans / attempt]
    C -.-> D[Structured log]
    C -.-> E[Aggregated metrics]
    B --> F[Publication revision]
    F --> G[Business consumer]
    E --> H[Operations dashboard]
```

Dashed lines are **observability links**, not transactional proof of results.

## 10. Four Kinds of "Counts" That Must Stay Distinct

Suppose a source batch has six unique business events:

```text
4 valid events -> APPLY
1 heartbeat    -> SKIP per contract
1 bad-amount   -> QUARANTINE
```

Then the source replays two valid events after a worker restart. Observed numbers may be:

| Quantity | Illustrative Value | Meaning |
|---|---|---|
| **Unique source identities** in scope | 6 | Six distinct business/control records |
| **Read attempts** | 8 | Includes two redeliveries |
| Committed `APPLIED` decisions | 4 | Only four records contribute to output |
| Committed `SKIPPED` | 1 | Heartbeat produces no business output |
| Durably saved `QUARANTINED` | 1 | Record withheld from business processing |
| Log lines `handling record` | Possibly 8 or fewer | Depends on log level, sampling, shipper |
| Output groups | Possibly 1–4 | Not equal to event count |

Across a committed scope with non-overlapping identities:

```text
UniqueCommittedInput
  = AppliedUnique
  + ContractuallySkippedUnique
  + DurablyQuarantinedUnique
```

In the example: `6 = 4 + 1 + 1`. **Never** put the two retry attempts on the right-hand side. If `STOP`/uncommitted records exist, add a `NotYetCommitted` term or restrict reconciliation to the committed prefix.

### 10.1. When One Event Spawns Multiple Outputs

One event can:

- Feed multiple sliding windows.
- Produce multiple pairs in a one-to-many join.
- Emit multiple upsert/retraction versions for one output key.
- Produce both a fact row and a corresponding aggregate update.

Thus `result_rows_total` does not always equal `input_events_applied_total`. Check **transformation cardinality rules** rather than forcing both numbers equal.

### 10.2. When an Event Produces No Output Yet Is Valid

A `filter` dropping out-of-scope records, heartbeats, or superseded corrections may be intentional. "Zero output rows" is **not** automatically an error. Define clear reason codes and contracts distinguishing `SKIPPED`, `QUARANTINED`, and `FAILED`.

## 11. Retries, Crashes, and Observability Can Diverge from Business Effects

Consider:

```text
Attempt A:
  read E-102 -> normalize -> write sink -> COMMIT succeeded
  -> client timed out before ACK

Attempt B:
  read E-102 -> sees idempotency marker -> skips effect
```

Observations may show:

```text
read_attempts_total   += 2
sink_attempts_total   += 1 or more
duplicate_skipped     += 1
published_revisions   += 0 or 1
business_applied_once = true
```

**Do not try to force logs and metrics to match results 1:1 when they measure attempts.** Instead, name metrics accurately and reconcile business effects against durable source identities and commit ledgers.

### 11.1. Do Lost Metrics on Crash Lose Outputs?

If the sink commits inside a transaction and the process dies before the metrics exporter flushes updates, metric counts can under-report by one. **Output remains accurate.** This reflects an observability accuracy gap, not necessarily a business failure.

If an exact "total committed transactions" metric is mandatory, **derive it from durable data** (e.g., querying `COUNT(*)` on the ledger or snapshot) and export an accurately named gauge/counter. Even then, remember query lag and collector outages.

### 11.2. Audit Before or After Commit?

`logger.info("committed")` before `db.commit()` lies if the transaction rolls back. Logging after `db.commit()` can drop if the process crashes right after committing. To guarantee durable "committed" trails, write **commit markers/audit rows inside the transaction** or use a reconcilable outbox/transaction log; application logs reflect only control-flow attempts.

## 12. Result Publication: Only Gate-Cleared Results Reach Consumers

Each output category typically follows its own channel:

```mermaid
flowchart LR
    A[Valid business input] --> B[Process result]
    B --> C[Staging run + immutable data]
    C --> D{Quality / completeness gate?}
    D -->|PASS| E[Publish snapshot pointer]
    E --> F[Result API / table / topic]
    D -->|FAIL| G[BLOCKED / PROVISIONAL per contract]
    H[Logs / metrics / traces] -.-> I[Operations monitoring]
    J[Quarantine decisions] --> K[Durable quarantine + replay]
```

### 12.1. Written Results Are Not Necessarily Visible

A batch writes 19/20 output partitions while the 20th fails. Many rows already sit in staging; however, **FINAL** should appear only once:

1. Required sources/partitions are complete per source snapshot.
2. Schema, currency/units, logic, and reference versions match.
3. Dedup, join cardinality, aggregation, and reconciliation pass.
4. Quarantine/open errors stay within contract limits.
5. All staging artifacts are durably committed.
6. The publication pointer/manifest switches **atomically** per protocol.

`job completed` logs or `worker_active=0` metrics prove none of these six conditions.

### 12.2. PROVISIONAL Must Be Explicitly Labeled

If product requirements allow near-real-time numbers prior to full completeness, publish:

```text
dataset        = daily-sales
businessDay    = 2026-11-29
revision       = 7
visibility     = PROVISIONAL
completedUnits = 19
expectedUnits  = 20
quality        = PARTIAL
```

Consumers must see it is **provisional** and never treat it as official FINAL settlement data. Once complete, the publisher emits revision 8 FINAL and swaps the active snapshot.

## 13. Batch: Results, Processing Logs, and Metrics at Different Moments

Finite batch:

```text
read file -> parse -> validate -> join -> partial SUM/COUNT
          -> merge -> stage -> reconcile -> publish
```

**Results:**

- Output set bound to `runId`, source snapshot, and logic version.
- Uses staging tables/files, manifests, checksums, and keyed counts/totals.
- Published only when the run covers all units and passes quality checks.

**Logs:**

- Which files/partitions started, finished, or failed.
- Retry counts, attempt IDs, slow stages.
- Multiple logs across workers and retries for the same file.

**Metrics:**

- Files/s, records/s, bytes/s, processing latency.
- CPU, heap, GC, queue depth, sink commit lag.
- Can reset per run; use bounded-cardinality run/stage labels.

### 13.1. When a File Is Rerun

If unit `part-004` committed and the runner retried due to a lost ACK:

- Logs may show `part-004 started` twice.
- Attempt metrics may increment twice.
- The result manifest must **accept strictly one committed attempt** per work-unit identity.
- If audits track both attempts, carry separate attempt IDs; committed output keeps one logical effect.

### 13.2. Technically Successful Yet Unpublished

Suppose `20/20` files wrote, yet one file used a mismatched mapping version. Metric `files_processed_total=20` does not prove quality. The gate blocks FINAL; operators inspect logs/traces or query audits to find the bad unit, then rebuild and publish a new revision.

## 14. Streaming: Window State, Output Revisions, and Time Metrics

In streaming, events arrive out of order, late, or very late. Output components:

| Component | Content | Purpose |
|---|---|---|
| Keyed/window state | Sums/counts, dedup IDs, join state, timers | Compute right results as events arrive |
| EARLY/ON_TIME/FINAL results | Window totals and revisions | Business consumers display per visibility |
| Late-data side output | Events split per policy | Corrections/backfills/quarantine |
| Logs | Watermark stalls, checkpoint failures, overly late events | Diagnostics |
| Metrics | `watermark_lag`, `open_windows`, `late_events_total` | Operations and alerting |

### 14.1. Example of a Window With Multiple Updates

```text
Window W = [10:00, 10:05)

Result revision 1: EARLY    count=1 total=100
Result revision 2: ON_TIME  count=2 total=300
Result revision 3: UPSERT   count=3 total=350
Result revision 4: FINAL    count=3 total=350
```

**Business total at revision 4 is 350**, not `100+300+350+350=1100`. Metric `window_updates_emitted_total=4` counts emitted update messages—it is neither revenue nor unique event count.

### 14.2. Watermarks Are Progress Metrics, Not Sole Reconciliation Proof

A `watermark_lag_seconds` gauge can look healthy when fast partitions move ahead; yet if one partition is wrongly flagged idle, windows close early and drop valid events. Never treat `watermark lag = 0` as standalone proof that all sources are complete.

Combine event-time contracts, allowed lateness, partition availability, checkpoint/source progress, and correction/backfill paths.

### 14.3. Internal State Is Not Published Results

`HashMap<Key,WindowSum>` in a worker or state backend changes on every event, replay, and checkpoint. Consumers should never query live mutating state directly as official reports without a snapshot/commit/publication boundary.

## 15. Distributed Processing: Each Node Has Its Own Logs, Metrics, and Attempts

Suppose three workers handle three partitions:

```text
Worker A: partition 0 -> 4,000 events accepted
Worker B: partition 1 -> 3,000 events accepted
Worker C: partition 2 -> 3,000 events accepted
```

Worker B crashes and replays 500 events. The system may observe:

```text
worker_read_attempts ≈ 10,500
unique_input_events  = 10,000
business_contributions_committed = 10,000 (assuming all valid)
```

If the pipeline uses partial `SUM/COUNT` combiners, shuffle message counts can be **smaller** than input event counts; with one-to-many joins, output fact counts can be **larger** than input event counts. Never force intermediate stage metrics to equal business output row counts.

### 15.1. Aggregating Multi-Worker Metrics

- Process counters reset on worker restarts; monitoring tools need counter-reset handling for rates.
- `queue_depth` gauges sum meaningfully across independent queues with matching units; p99 latencies **cannot** be averaged across workers.
- Aggregate latency histograms by buckets per your monitoring system, respecting distributions and sample counts.
- `max partition backlog` matters because one hot key can choke one reducer while cluster averages stay low.
- `workerId/runId` labels help debugging yet require cardinality and lifecycle bounds to avoid unbounded time series on scaling.

### 15.2. Correctness of Partial Results

For `SUM/COUNT`:

```text
FinalSum(key) = SUM(CommittedPartialSum(key) from non-duplicate units)
FinalCount(key) = SUM(CommittedPartialCount(key))
```

If a mapper retries and the reducer accepts partials from two attempts of the same unit, results break even though `shuffle_bytes_total` accurately counts transferred bytes. **Execution metrics are not a commit protocol.** Enforce unit/attempt IDs, manifests, or effect dedup per contract.

## 16. Quarantine, DLQs, and Error Metrics

An event missing `amountCents`:

```text
Input: E-204 (missing amount)
Business result: zero revenue contribution yet
Quarantine: store raw payload/ref + reason + source position
Log: WARN MISSING_AMOUNT, no sensitive payload leaked
Metric: records_quarantined_total{reason="missing_amount"} increments
```

If the record is later fixed:

1. The quarantine entry transitions state with audit trail—never erased without provenance.
2. Replay preserves identity/revision per contract.
3. The new business effect commits idempotently.
4. A new result version or aggregate revision publishes.
5. Logs/metrics can separately track replay attempts, resolved counts, and publication events.

**Never compute `quarantined_total - replay_success_total` to estimate open unresolved records if counters measure attempts or differing scopes.** Query **durable quarantine state** by identity for exact open counts, optionally exporting a derived gauge.

### 16.1. STOP Does Not Mean Error Metrics Increment Once

A "poison pill" record can trigger 100 retries before STOP. The error attempt counter reads 100, yet only one unique business record failed. Name metrics distinctly: `processor_failures_total` for attempts vs. `quarantine_open_records` for current state.

## 17. SQL: Separating Result Tables, Audit Ledgers, and Metric Views

A simple PostgreSQL model:

```sql
-- 1. Results: business figures per run, not logs.
CREATE TABLE result_snapshots (
    run_id       TEXT NOT NULL,
    currency     TEXT NOT NULL,
    category     TEXT NOT NULL,
    event_count  BIGINT NOT NULL CHECK (event_count >= 0),
    total_cents  BIGINT NOT NULL,
    PRIMARY KEY (run_id, currency, category)
);

-- 2. Decision ledger: one ID holds one effect per projection.
CREATE TABLE processing_decisions (
    projection_id   TEXT NOT NULL,
    event_id        TEXT NOT NULL,
    source_partition TEXT NOT NULL,
    source_offset   BIGINT NOT NULL,
    outcome         TEXT NOT NULL CHECK (
        outcome IN ('APPLIED','SKIPPED','QUARANTINED')
    ),
    reason_code     TEXT NOT NULL,
    logic_version   TEXT NOT NULL,
    committed_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (projection_id, event_id)
);

-- 3. Publication pointer: only authorized visible run.
CREATE TABLE active_results (
    dataset_id     TEXT PRIMARY KEY,
    active_run_id  TEXT NOT NULL,
    revision       BIGINT NOT NULL CHECK (revision > 0),
    visibility     TEXT NOT NULL CHECK (
        visibility IN ('PROVISIONAL','FINAL')
    )
);
```

This illustrates **data layers**, not complete production transactions, foreign keys, or retention. If `run_id` is scoped by date, add keys and constraints stopping the active pointer from pointing to the wrong dataset/day; decision tables must also identify unparseable-ID events via source identity.

### 17.1. Querying Business Output

```sql
SELECT
    a.dataset_id,
    a.revision,
    a.visibility,
    r.currency,
    r.category,
    r.event_count,
    r.total_cents
FROM active_results AS a
JOIN result_snapshots AS r
  ON r.run_id = a.active_run_id
WHERE a.dataset_id = 'daily-sales'
  AND a.visibility = 'FINAL';
```

This queries **published results**. Protect `result_snapshots` against post-publish edits; staging, validation, and publication must follow the system's commit protocol.

### 17.2. Querying Committed Decision Counts

```sql
SELECT outcome, COUNT(*) AS committed_decisions
FROM processing_decisions
WHERE projection_id = 'sales-v3'
GROUP BY outcome
ORDER BY outcome;
```

This counts the **decision ledger** within the projection scope—not `records_attempted_total`. For near-real-time error visibility, export a metric from a view or transaction log, while keeping monitoring secondary to the source-of-truth table.

### 17.3. Why Not Store All Logs Inside the Result Table?

Results have their own keys, retention, and visibility rules; logs are far higher volume, sampled, multi-attempt, and may carry stack traces. Mixing both causes:

- Fragile business schemas coupled to log formatting changes.
- Clashing access permissions and retention policies.
- Queries mistaking retry logs for real transactions.
- Heavy storage/I/O bloat on reporting tables.

**Correlating via `runId`/`traceId`/source position** beats stuffing everything into one ambiguous table.

## 18. Java 17: Separating Three Outputs Using Clear Types and Boundaries

This self-contained example simulates a single-JVM batch. Events have stable `eventId`s; duplicate IDs with matching content are recognized, while non-USD records go to quarantine per the illustrative contract. Execution:

- Computes `Map<GroupKey, Stats>` as the **candidate business result**.
- Records an in-memory `DecisionAudit` per attempt to trace classification.
- Logs via `java.util.logging.Logger` strictly **operational metadata**, omitting amounts/payloads.
- Updates `LongAdder` counters measuring **process attempts and decisions**, not pretending to be cluster-wide durable metrics.
- Produces an immutable `ResultSnapshot` marked `PROVISIONAL` while open quarantine > 0.

**Important:** this demo **does not provide database transactions, checkpoints, or durable publication**. Audit lists, dedup maps, and metrics live purely in RAM. Production must replace them with dedicated commit, source-progress, and ledger protocols.

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.atomic.LongAdder;
import java.util.logging.Logger;

public class ResultLogMetricsDemo {
    private static final Logger LOG =
            Logger.getLogger(ResultLogMetricsDemo.class.getName());

    record Event(
            String eventId,
            String kind,
            String currency,
            String category,
            long amountCents
    ) {}

    record SourceRecord(
            String partition, long offset, Event event
    ) {}

    record GroupKey(String currency, String category) {}

    record Stats(long count, long totalCents) {
        Stats plus(Stats other) {
            return new Stats(
                    Math.addExact(count, other.count()),
                    Math.addExact(totalCents, other.totalCents()));
        }
    }

    enum Outcome { APPLIED, SKIPPED, QUARANTINED }
    enum Visibility { PROVISIONAL, FINAL }

    record DecisionAudit(
            String partition,
            long offset,
            Outcome outcome,
            String reasonCode
    ) {}

    record MetricsSnapshot(
            long readAttempts,
            long appliedAttempts,
            long skippedAttempts,
            long quarantinedAttempts
    ) {}

    record ResultSnapshot(
            String runId,
            Visibility visibility,
            Map<GroupKey, Stats> groups,
            int openQuarantine
    ) {
        ResultSnapshot {
            groups = Map.copyOf(groups);
        }
    }

    static final class Engine {
        private final Map<String, Event> appliedById =
                new HashMap<>();
        private final Map<GroupKey, Stats> totals =
                new HashMap<>();
        private final List<DecisionAudit> audit =
                new ArrayList<>();

        // Process-local monitoring; NOT a durable ledger.
        private final LongAdder readAttempts = new LongAdder();
        private final LongAdder appliedAttempts = new LongAdder();
        private final LongAdder skippedAttempts = new LongAdder();
        private final LongAdder quarantinedAttempts = new LongAdder();

        private void recordDecision(
                SourceRecord source,
                Outcome outcome,
                String reason
        ) {
            audit.add(new DecisionAudit(
                    source.partition(),
                    source.offset(),
                    outcome,
                    reason));

            // Logs hold operational metadata only, never payloads.
            LOG.fine(() -> "stage=process partition="
                    + source.partition()
                    + " offset=" + source.offset()
                    + " outcome=" + outcome
                    + " reason=" + reason);
        }

        void handle(SourceRecord source) {
            readAttempts.increment();
            if (source == null || source.partition() == null
                    || source.partition().isBlank()
                    || source.offset() < 0L
                    || source.event() == null) {
                throw new IllegalArgumentException(
                        "Invalid source identity/payload");
            }

            Event event = source.event();
            if ("HEARTBEAT".equals(event.kind())) {
                skippedAttempts.increment();
                recordDecision(source, Outcome.SKIPPED,
                        "CONTROL_RECORD");
                return;
            }
            if (!"SALE".equals(event.kind())
                    && !"CORRECTION".equals(event.kind())) {
                throw new IllegalArgumentException(
                        "Unsupported event kind; STOP batch");
            }
            if (event.eventId() == null
                    || event.eventId().isBlank()
                    || event.category() == null
                    || event.category().isBlank()) {
                quarantinedAttempts.increment();
                recordDecision(source, Outcome.QUARANTINED,
                        "MISSING_REQUIRED_FIELD");
                return;
            }
            if (!"USD".equals(event.currency())
                    || ("SALE".equals(event.kind())
                        && event.amountCents() < 0L)) {
                quarantinedAttempts.increment();
                recordDecision(source, Outcome.QUARANTINED,
                        "OUT_OF_CONTRACT");
                return;
            }

            Event previous = appliedById.get(event.eventId());
            if (previous != null) {
                if (!previous.equals(event)) {
                    throw new IllegalStateException(
                            "Event ID conflict; STOP batch");
                }
                skippedAttempts.increment();
                recordDecision(source, Outcome.SKIPPED,
                        "DUPLICATE_SAME_EVENT");
                return;
            }

            GroupKey key = new GroupKey(
                    event.currency(), event.category());
            Stats old = totals.getOrDefault(
                    key, new Stats(0L, 0L));
            Stats next = old.plus(
                    new Stats(1L, event.amountCents()));

            // Single-threaded demo: updates state in one place.
            // Does not replace database transactions in production.
            totals.put(key, next);
            appliedById.put(event.eventId(), event);
            appliedAttempts.increment();
            recordDecision(source, Outcome.APPLIED, "VALID");
        }

        MetricsSnapshot metrics() {
            return new MetricsSnapshot(
                    readAttempts.sum(),
                    appliedAttempts.sum(),
                    skippedAttempts.sum(),
                    quarantinedAttempts.sum());
        }

        List<DecisionAudit> audit() {
            return List.copyOf(audit);
        }

        ResultSnapshot candidate(String runId) {
            long quarantined = quarantinedAttempts.sum();
            if (quarantined > Integer.MAX_VALUE) {
                throw new IllegalStateException("Quarantine count overflow");
            }
            Visibility visibility = quarantined == 0
                    ? Visibility.FINAL : Visibility.PROVISIONAL;
            return new ResultSnapshot(
                    runId, visibility, totals, (int) quarantined);
        }
    }

    public static void main(String[] args) {
        List<SourceRecord> input = List.of(
                new SourceRecord("sales-0", 0,
                        new Event("E1", "SALE", "USD", "PHONE", 1200)),
                new SourceRecord("sales-0", 1,
                        new Event("E2", "SALE", "USD", "LAPTOP", 2500)),
                new SourceRecord("sales-0", 2,
                        new Event("H1", "HEARTBEAT", "USD", "-", 0)),
                new SourceRecord("sales-0", 3,
                        new Event("E3", "SALE", "USD", "PHONE", 300)),
                new SourceRecord("sales-0", 4,
                        new Event("E4", "CORRECTION", "USD",
                                "PHONE", -100)),
                // Replay: same E3 and payload, different offset.
                new SourceRecord("sales-0", 5,
                        new Event("E3", "SALE", "USD", "PHONE", 300)),
                new SourceRecord("sales-0", 6,
                        new Event("E5", "SALE", "EUR", "PHONE", 700)),
                new SourceRecord("sales-0", 7,
                        new Event("E6", "SALE", "USD", "BOOK", 500))
        );

        Engine engine = new Engine();
        input.forEach(engine::handle);

        ResultSnapshot result = engine.candidate("demo-run-1");
        MetricsSnapshot metrics = engine.metrics();

        Map<String, Stats> sorted = new TreeMap<>();
        result.groups().forEach((key, value) ->
                sorted.put(key.currency() + "/" + key.category(),
                        value));

        System.out.println("visibility=" + result.visibility());
        System.out.println("results=" + sorted);
        System.out.println("readAttempts=" + metrics.readAttempts());
        System.out.println("appliedAttempts=" + metrics.appliedAttempts());
        System.out.println("skippedAttempts=" + metrics.skippedAttempts());
        System.out.println("quarantinedAttempts="
                + metrics.quarantinedAttempts());
        System.out.println("auditRows=" + engine.audit().size());
        System.out.println("openQuarantine=" + result.openQuarantine());
    }
}
```

Output of the `System.out.println` lines (excluding logger output, which depends on configured log levels):

```text
visibility=PROVISIONAL
results={USD/BOOK=Stats[count=1, totalCents=500], USD/LAPTOP=Stats[count=1, totalCents=2500], USD/PHONE=Stats[count=3, totalCents=1400]}
readAttempts=8
appliedAttempts=5
skippedAttempts=2
quarantinedAttempts=1
auditRows=8
openQuarantine=1
```

**Each number carries a distinct meaning:**

- `readAttempts=8`: handle invocations received by the demo, **not** transactions added.
- `appliedAttempts=5`: five event IDs counted in this run's candidate; replayed E3 did not add twice.
- `skippedAttempts=2`: one heartbeat and one duplicate.
- `quarantinedAttempts=1`: one EUR event outside the demo's currency contract.
- `results`: three USD revenue groups totaling `500+2500+1400=4400` cents.
- `auditRows=8`: one **in-RAM** decision row per pass through `handle`; not eight distinct business events.
- `visibility=PROVISIONAL`: because an event was quarantined, the demo **withholds** FINAL even though all three USD groups have exact arithmetic.

### 18.1. Why These Data Structures?

| Java Structure | Responsibility |
|---|---|
| `Map<String,Event> appliedById` | Single-run dedup; needs persistent state in production |
| `Map<GroupKey,Stats> totals` | Candidate business aggregate |
| `List<DecisionAudit> audit` | Illustrates decision trail; non-durable |
| `LongAdder` | Local attempt counter; not a source of truth |
| `Logger` | Operational stage/reason messages for monitoring |
| `ResultSnapshot` + `Map.copyOf` | Freezes result view inside one JVM |
| `Visibility` | Display eligibility per illustrative policy |

`Event`, `Stats`, and `GroupKey` are immutable records. `Map.copyOf` prevents mutation through the published API; if values contain mutable objects, deep-freeze or serialize snapshots durably.

### 18.2. Limitations of the Illustrative Code

1. **No database transactions, broker ACKs, checkpoints, or real publication pointers.** `candidate()` builds an in-RAM snapshot, not an official published release.
2. `LongAdder` serves process monitoring; restarts wipe counters and all demo state. Never treat it as cross-instance committed transaction counts.
3. `DecisionAudit` is an in-RAM `ArrayList`; durable production audits need storage/commit protocols, idempotency, and access controls.
4. No timers or Prometheus/OpenTelemetry exporters; instrument per your concrete system.
5. Source `List` is finite and single-threaded. Parallel runs must protect shared state and merge partials safely—never call `HashMap.put` directly from multiple workers.
6. Quarantining EUR reflects only this example's contract. Real multi-currency systems group separately or convert via versioned FX rates.
7. `CORRECTION -100` is assumed to be an upstream-verified valid delta; production must link original revisions/transactions and guard against duplicate corrections.
8. Code measures neither RAM bytes, queues, sink retries, nor p99 latencies. Never benchmark from this demo.
9. Event IDs are assumed stable; code lacks cross-restart content hashes/retention. Conflicting duplicates STOP the batch rather than silently overwriting.
10. Quarantine making visibility PROVISIONAL is just the demo policy. Strict reporting contracts **BLOCK publication** instead of exposing provisional figures.

## 19. Java Collections, Stream API, and Choosing the Right Input to Aggregate

Java Streams work well over **validly classified inputs** or committed business contributions:

```java
record Sale(String currency, String category, long cents) {}

// Input here must already be valid, deduplicated contributions.
Map<String, Long> byGroup = validSales.stream().collect(
        java.util.stream.Collectors.groupingBy(
                s -> s.currency() + "/" + s.category(),
                java.util.stream.Collectors.reducing(
                        0L,
                        Sale::cents,
                        Math::addExact
                )
        )
);
```

This is an **illustrative snippet** assuming `validSales` is already properly curated, not a replacement for the full Section 18 example. If `validSales` were populated by grepping `INFO processed ...` logs or dumping raw DLQ messages, the pipeline chose the wrong source of truth.

### 19.1. Do Not Abuse `peek` for Critical Side Effects

```java
// Do not rely on side effects in peek to count
// COMMITTED records accurately:
stream.peek(row -> metrics.incrementProcessed())
      .filter(this::isValid)
      .collect(...);
```

`peek` and in-stream side effects depend on execution order, terminal operations, short-circuiting, and stream optimizations. Furthermore, passing through `peek` **does not mean** the sink committed. Measure at explicit boundaries; persist business effects via commit-capable stores.

### 19.2. `parallelStream` Does Not Make Metrics Globally Exact

In a parallel stream, an unsynchronized shared `HashMap` or `long` counter races. `LongAdder` helps thread-safety for process-local counters across threads, yet concurrent counters solve only **metric thread safety**—not replays, transactions, or exactly-once effects.

## 20. Retention, Access Control, and Cost Contracts

| Data Category | Typical Lifecycle | Governance Responsibility |
|---|---|---|
| Published results | Per reporting periods and audit/backup regulations | Schemas, versions, consumer ACLs, retention |
| Source facts / ledger | Per replay window and business mandates | Identities, ordering, commits, privacy |
| Audit decisions | Per reconciliation/compliance requirements | Tamper resistance, access control, evidence |
| Application logs | Short diagnostic retention; samplable/rotatable | PII redaction, log levels, storage cost |
| Metrics | Time-series retention/downsampling | Units, labels, cardinality, aggregation |
| Traces | Often sampled with bounded retention | Correlation and protected span attributes |
| Quarantine | Until resolved / per contract retention | Payload protection, replay state, ownership |
| Staging artifacts | Until publish/rollback and recovery expiry | Safe GC, checksums, snapshot pinning |

**Never put raw payloads or sensitive details in metric labels.** Logs and traces also require masking, access control, encryption, and retention policies. Auditability does not mean every operator gets unrestricted reads of raw personal data.

### 20.1. Why Retention Periods Differ

Debug logs may need only days for incident triage; signed/published reports may need years per regulation. Using log retention to govern source facts loses the ability to replay/backfill. Keeping every raw trace indefinitely like a ledger explodes storage cost and privacy exposure.

### 20.2. Only Sum Metrics Sharing the Same Units

`queue_depth_records` cannot add to `queue_bytes`; averaging worker p99 latencies does not produce cluster p99. Proper bucketed/semantic `histogram`s are needed to merge distributions in monitoring backends. In money, `USD` and `VND` cannot sum without versioned conversion rates.

## 21. Testing with Separate Invariants

### 21.1. Business Result Invariants

Given a defined valid input set:

```text
ResultCount(group)
  = count of valid contributions in group per contract.

ResultSum(group)
  = sum of amounts in group, same currency/unit.

ResultVersion
  = exact version referenced by the publication pointer.
```

On input replay, **business results stay unchanged** unless valid corrections/revisions apply. Re-invoking the same committed event ID must enforce dedup/idempotency.

### 21.2. Audit/Decision Invariants

```text
CommittedSourceIdentities
  = APPLIED + SKIPPED + QUARANTINED
```

This equation holds across a **committed prefix** with mutually exclusive states and stable identities. When `STOP`/uncommitted records remain, separate the unfinished remainder. Attempt audits can exceed unique identities, so never sum raw audit attempt rows indiscriminately.

### 21.3. Metrics and Logging Invariants

- `attempts_total` can rise on retries; it **need not** equal unique event counts.
- `queue_depth` is non-negative; outstanding bytes stay below designed caps.
- Latency histograms observe samples at exact boundaries.
- ERROR/STOP logs carry enough reason/trace/run context for debugging without leaking sensitive payloads.
- Metric labels remain stable and bounded in cardinality per design.
- When exporters disconnect, the pipeline follows its telemetry policy—**never faking business output** to mask metric gaps.

### 21.4. Publication Invariants

```text
Every official result read:
  sees one eligible snapshot at a defined revision.

Must never:
  see half old snapshot + half new snapshot;
  see STAGING disguised as FINAL;
  treat PROVISIONAL as immutable final.
```

A failed publish **must never** leave the active pointer referencing an incomplete run.

## 22. Failure and Recovery Test Matrix

| Scenario | Expected Business Result | Possible Log/Metric Behavior |
|---|---|---|
| Worker crashes before sink write | Uncommitted effect excluded | Processing start logged; attempts incremented |
| Sink commits yet ACK lost | No double-add on replay | Retry/timeout logs rise |
| Log collector disconnects | Result remains accurate if sink durable | Missing logs in collector |
| Metrics exporter restarts | Business result unaffected | Process counters may reset |
| Source sends duplicate E3 | No extra contribution | `duplicate_skipped_total` rises |
| Event missing amount | Not treated as amount=0; quarantined/STOP | Error metrics and audit reasons appear |
| Quarantine sink fails | Record not ACKed as handled | Error/STOP, queue/backpressure |
| Audit commit fails when mandatory | No half-committed effect published | Error logs appear |
| Join fanout from duplicate reference | Blocked or handled per contract | Throughput metrics may still look "healthy" |
| Watermark lags | Does not prematurely FINALize | `watermark_lag` rises, warnings logged |
| Shuffle task retried | Does not merge two committed attempts | Shuffle traffic/logs/attempt counts rise |
| Publication pointer rolls back | Readers stay on prior revision | Publish-failed logs |
| Pointer commits yet notification drops | New result active in DB | Consumer/cache updates lag |
| Reader pins old snapshot | Finishes reading valid prior revision | Cache freshness metrics diverge |
| Workers concurrently mutate shared map | Races forbidden from affecting totals | Metrics race might hide broken outputs |

### 22.1. Testing Stronger Than "Green Metrics"

Pin a source snapshot, run a **sequential baseline**, and compare:

1. Unique event ID sets classified as APPLY/SKIP/QUARANTINE.
2. Results by `(currency,category,window,logicVersion)`.
3. Join relationships, valid pairs, and corrections/retractions.
4. Outputs before/after retries, restarts, and worker-count changes.
5. Visible snapshots before/after publication commit.

Metrics/logs/traces **explain** why two results differ—they never replace data-level comparison.

### 22.2. Testing Observability Fault Tolerance

Disable the logger, block the collector network, or raise sampling to drop traces. Provided the pipeline commits properly, business results must stay identical. However, if **mandatory auditing** is contractual, never treat audits like optional loggers: audit-write failures may need to block commits per contract.

## 23. Troubleshooting Guide by Data Layer

### Case A: Dashboard Shows Wrong Revenue

1. Verify active snapshot dataset, revision, currency, and scope.
2. Reconcile `COUNT/SUM` against deduplicated source facts and join/correction rules.
3. Check quarantine and uncommitted records.
4. Use logs/traces to pinpoint failing stages/sinks or workers.
5. Use metrics to spot backlogs, timeouts, or late-data spikes.

Never start by patching a `sales_total` monitoring counter and pretending revenue is fixed.

### Case B: Dashboard Is Right Yet `processed_total` Metric Is Low

1. Check whether the metric counts **attempts**, **commits**, or published records.
2. Check for exporter/collector restarts, dropped samples, or counter resets.
3. Compare durable source/snapshot counts against output.
4. Fix instrumentation/metrics pipelines and document reliability—**never** alter accurate results to match broken metrics.

### Case C: Heavy ERROR Logs Yet Zero Lost Records

Retries likely succeeded via idempotency. Check:

- How many distinct event IDs permanently failed?
- Were post-commit timeouts skipped safely on replay?
- Are error attempts triggering a retry storm?
- Are p99 latency and backlogs rising despite accurate final outputs?

Accurate results and a healthy system are **two separate goals to measure**. A system accurate after 10,000 retries still burns resources and risks SLAs; a blazing-fast system can still write wrong numbers.

## 24. Common Mistakes

1. **Summing numbers in application logs for revenue.** Logs drop, duplicate, or get sampled.
2. **Treating process-local counters as committed ledgers.** Restarts reset them and they lack event IDs.
3. **Putting `eventId` or `customerId` in metric labels.** Explodes cardinality and leaks sensitive data.
4. **Naming `processed_total` without defining boundaries.** Readers confuse attempts with effects.
5. **Treating traces as complete records of all events.** Traces get sampled or lose context.
6. **Logging `logger.info("committed")` before transaction commit.** Logs lie on rollback.
7. **Failing to separate attempt audits from committed decisions.** Replays get counted as new deals.
8. **Treating quarantine as APPLIED.** Results miss transactions while masquerading as complete.
9. **Setting `processed=true` for SKIPPED, QUARANTINED, and APPLIED alike.** Breaks replays and reconciliation.
10. **Treating `COUNT(log lines)` as `COUNT(DISTINCT eventId)`.** Retries break equality.
11. **Assuming every output row equals one input event.** Joins/windows change cardinality.
12. **Summing EARLY/UPSERT/FINAL revisions like facts.** Multiplies window figures.
13. **Reading staging tables just because rows exist.** Bypasses publication gates.
14. **Treating `worker_active=0` as all partitions committed.** Units may be missing.
15. **Hiding quality behind metrics: "low error rate means totals are right".** Join/currency bugs remain invisible.
16. **Dumping raw payloads and secrets in logs across stages.** Expands privacy exposure.
17. **Persisting mandatory audits via best-effort loggers.** Lacks compliance durability/retention.
18. **Averaging worker p99s for cluster p99.** Statistically invalid across differing distributions/volumes.
19. **Testing only happy paths.** Misses log drops, metric resets, and ambiguous commits.
20. **Ignoring retention/GC of old snapshots.** Readers pinning older revisions fail mid-read.
21. **Mutating results to match dashboard metrics.** Inverts the source of truth.
22. **Assuming a Kafka topic named `events-log` is automatically a ledger.** Still requires schemas, identities, and commit contracts.

## 25. Practice Exercises

**Exercise 1 — Classification.** Classify `daily_sales`, `logger.warn`, `http_requests_total`, `traceId`, `quarantine_table`, and `published_run_id`. What contract does each require?

**Exercise 2 — Retries.** An event succeeds on attempt 1, loses ACK, replays, and skips. Determine read attempts, committed effects, duplicate skips, and possible log line counts.

**Exercise 3 — Metrics.** Explain the differences between `records_attempted_total`, `records_applied_committed_total`, `queue_depth_records`, and `sink_commit_seconds`.

**Exercise 4 — Metric resets.** Worker A restarts three times, resetting local counters to 0 each time. Why is reading the current counter value wrong for historical totals? Propose proper rates and ledgers.

**Exercise 5 — Cardinality.** Why should `eventId` stay out of metric labels yet appear in access-controlled audit logs? Design correlation via trace/correlation IDs.

**Exercise 6 — Privacy.** An `INFO` log prints raw customer JSON and account numbers. Redesign it as structured logging with `errorCode`, `runId`, `partition`, and `offset` without leaking payloads.

**Exercise 7 — Result schema.** Design keys and schemas for daily revenue by currency, category, and `logicVersion`; explain how corrections create revisions.

**Exercise 8 — Stream API.** Over a valid `Sale` collection, write a collector computing `SUM/COUNT` by `(currency,category)` using `Math.addExact`. Why not build the input list by parsing application logs?

**Exercise 9 — Java.** Run `ResultLogMetricsDemo`, explaining why USD total is 4400 cents while `readAttempts=8` and `auditRows=8`.

**Exercise 10 — Duplicate conflict.** Modify the demo so replayed E3 carries a different amount. What behavior prevents wrong results?

**Exercise 11 — Quarantine.** Unsupported EUR records were quarantined. Once currency support is added, how do you reprocess them into results while preserving provenance?

**Exercise 12 — Log shipper.** The logging collector disconnects while the sink commits normally. Should published revenue change? What observability steps apply?

**Exercise 13 — Audit durability.** Why does a transactionally committed audit table differ from `logger.info`? Design the commit boundary when auditing is mandatory.

**Exercise 14 — Batch units.** A worker retries `part-003` twice yet only one attempt commits. Which counters, logs, and result markers differ?

**Exercise 15 — Streaming.** A window emits EARLY 100, ON_TIME 300, UPSERT 350, FINAL 350. What is the current value? How many times does `window_updates_emitted_total` increment?

**Exercise 16 — Late data.** An event arrives very late after FINAL. Distinguish business correction, quarantine record, warning log, and `late_events_total` metric.

**Exercise 17 — Shuffle.** 100 million input events map-side combine into 50,000 partial messages. Why does `shuffle_messages_total` differ from `applied_events_total` without being a bug?

**Exercise 18 — Join fanout.** One order joins three valid payments. How can total result rows exceed orders? Choose join-pair keys preventing replays without dropping valid matches.

**Exercise 19 — Snapshots.** Publisher wrote 19/20 output partitions and logged "all running workers complete". May it publish FINAL? What other evidence is needed?

**Exercise 20 — SQL.** Using `result_snapshots`, `processing_decisions`, and `active_results`, write queries reconciling committed decisions by outcome and fetching FINAL results.

**Exercise 21 — P99.** Two workers have different p99s and sample counts. Why isn't the mean of two p99s the cluster p99? Which statistics/histograms are needed?

**Exercise 22 — Backpressure.** A queue grows to 100,000 records while logs remain mostly INFO. Which metrics reveal overload, and which business decisions **must not** change just because queues are deep?

**Exercise 23 — Publication revisions.** A reader calls two APIs, getting revision 4 from API 1 and revision 5 from API 2. Design snapshot pinning for one consistent report.

**Exercise 24 — Fault injection.** Simulate a crash after sink commit before ACK, block the log collector, and reset the metrics exporter. Prove business results stay accurate and specify which observability layer loses data.

**Exercise 25 — Complete contracts.** Build a metadata table across business results, audits, logs, metrics, traces, and quarantine for a transaction pipeline: identity, retention, owner, commit, readers, and quality gates.

### Hints for Exercises 2 and 15

**Exercise 2:**

```text
Read attempts:       2
Committed effects:   1
Duplicate skips:     1
Log lines:           depends on configuration and log collector
```

**Exercise 15:**

```text
Revision 1 EARLY    100
Revision 2 ON_TIME  300
Revision 3 UPSERT   350
Revision 4 FINAL    350

Current full value = 350
Window updates emitted = 4 successful attempts if the metric
is defined to count every output emission.
```

## 26. Key Takeaways

**Result data, logs, and monitoring metrics are not interchangeable.** **Results** answer "what is the published business value?" and require schemas, identities, state/commits, reconciliation, and revisions. **Logs** answer "how did execution unfold?" and can duplicate/drop per retries, log levels, or sampling. **Metrics** answer "how is the system performing over time?" and track explicitly named attempts, queues, latencies, or states; metrics are not durable ledgers. **Audits/quarantine** carry their own contracts for preserving evidence and replaying invalid inputs.

In **DATA_PROCESSING**, derive business outputs from **verified valid inputs and state/transactions**, never by parsing logs or metrics. Tag outputs with runs, partitions, and event IDs/logic versions appropriately while keeping telemetry cardinality bounded and sensitive payloads redacted. For batch, publish only snapshots covering all units and passing quality gates; for streaming, separate window revisions from facts; for distributed jobs, separate attempt/partial/shuffle metrics from committed effects. When failures and replays happen, **reconcile results by unique identity and business keys**, inspect logs/metrics/traces to diagnose, and declare FINAL only past a durable, consistent publication boundary.
