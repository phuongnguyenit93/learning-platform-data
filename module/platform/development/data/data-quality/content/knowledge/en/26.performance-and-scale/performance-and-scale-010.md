# Setting Time, Resource Limits, and Behavior on Overdue Checks

A pipeline ingests 10 million records and runs three quality rules. The dashboard reports **100% PASS**, yet two resource-heavy checks were killed because they ran past deadline; only completed checks made it into the report. Concluding that data quality is spotless **lacks sufficient evidence**. Conversely, a runaway validation query can monopolize CPU, I/O, memory, and connections on an operational database, causing operational damage even when its rule logic is exact.

The lesson **“Setting Time, Resource Limits, and Behavior on Overdue Checks”** belongs to the **Performance and Scale** chapter in the **DATA_QUALITY** module. Learners design **deadlines, timeouts, quotas, admission control, retry budgets, cancellation, and publish gates** across **completeness, validity, accuracy, consistency, uniqueness, and timeliness** checks—progressing from data profiling and DQ metrics to PostgreSQL, Java 17, pipeline monitoring, result-skew analysis, and incident runbooks for timed-out checks.

> **Principle:** A timeout is an **incomplete execution state**, neither proof that records PASS nor proof that data FAILS. A trustworthy DQ system must both **bound resource impact** and **honestly disclose missing verification coverage**.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **query execution time**, queue wait, connection wait, lock wait, fetch time, run deadline, freshness lag, and business SLAs.
2. Set bounds per **rule, partition, run, tenant, source, and criticality tier**.
3. Compute remaining budget against **monotonic time**, never resetting deadlines upon starting a retry.
4. Distinguish **`PASS`, `FAIL`, `TIMEOUT`, `RESOURCE_EXHAUSTED`, `CANCELLED`, `NOT_EVALUATED`, `UNKNOWN`, and `NOT_APPLICABLE`**.
5. Design an **evaluation manifest** instead of using arrived results as the planned-check denominator.
6. Compute coverage, conditional pass rate, unverified share, and the feasible bounds on KPIs.
7. Build **bounded queues, concurrency caps, admission/backpressure, fair-share quotas, and retry policies**.
8. Understand the resource effects of scans, sorts, hashes, connection pools, CPU, memory, IOPS, network, and disk spills.
9. Configure and differentiate PostgreSQL's `statement_timeout`, `lock_timeout`, `work_mem`, and `temp_file_limit` alongside transaction lifecycles.
10. Apply Java 17 `ExecutorService`, `Future.get(timeout)`, `cancel(true)`, `System.nanoTime()`, bounded `ThreadPoolExecutor`, and JDBC timeouts.
11. Recognize the limits of cooperative cancellation, off-heap resources, and client vs server timeouts.
12. Design **retries with backoff, jitter, shared budgets, idempotency**, and total load caps.
13. Work through the **12 partitions × 3 required rules = 36 checks** example: 26 PASS, 4 FAIL, 4 TIMEOUT, 2 `NOT_EVALUATED`.
14. Explain why `30/36 = 83.33%` coverage and `26/30 = 86.67%` pass rate **never allow** claiming 86.67% quality across the entire dataset.
15. Design **`HOLD`, `QUARANTINE`, `PROVISIONAL`, `REPLAY`, and `ESCALATE`** policies by rule severity.
16. Write SQL and Java modeling execution budgets, resources, outcomes, and audit trails.
17. Design benchmarks, load tests, circuit breakers, capacity reviews, and P95/P99 monitoring.
18. Apply checklists and worked exercises to handle overdue checks properly.

## 2. Why are performance limits a quality control?

A DQ job is a real production workload competing for CPU, RAM, I/O, buffer caches, locks, connections, and network bandwidth alongside business transactions.

| Scenario | Consequence | Control mechanism |
| --- | --- | --- |
| Unbounded full scan | Blocks reporting or degrades OLTP | Query deadlines, plan optimization |
| Hundreds of concurrent checks | Exhausts pools, memory, DB slots | Bounded concurrency and queues |
| Massive sorts/hashes | Temp disk overflow, high IOPS | Indexes/partitioning, `work_mem`/temp limits |
| SQL waiting on locks | High latency without high CPU | Lock timeouts and wait metrics |
| Client times out while DB keeps running | Zombie query keeps burning resources | Server statement timeouts, verified cancel |
| Blind retries during overload | Retry storm worsens degradation | Backoff/jitter/circuit breakers |
| Reporting only completed `PASS`/`FAIL` | Hides `TIMEOUT`/`UNKNOWN` from KPIs | Evaluation ledger, planned denominator |
| Treating `TIMEOUT` as data `FAIL` | Misattributes execution fault to source data | Separate data outcome from execution outcome |
| Disabling heavy rules to cut latency | Fake green quality KPIs | Rule coverage and approval gates |
| Tracking average latency | Masks P99 tail partitions | Histograms/percentiles and slow-cohort tracking |

**Two goals always travel together:** (1) protect system stability; (2) preserve honest semantics of data quality evidence.

## 3. Multi-layered time budgets

A check typically passes through:

~~~mermaid
flowchart LR
  A["Planned check"] --> B["Admission / queue"]
  B --> C["Connection acquire"]
  C --> D["Lock + planning"]
  D --> E["Query execution"]
  E --> F["Fetch + evaluate"]
  F --> G["Persist outcome"]
  G --> H["Aggregate and publish"]
~~~

| Measure | Span covered | Purpose |
| --- | --- | --- |
| `queue_wait_ms` | Enqueue → worker pickup | Measure backlog/admission pressure |
| `connection_wait_ms` | Pool request → connection acquired | Measure pool saturation |
| `lock_wait_ms` | Lock wait start → lock granted | Diagnose lock contention |
| `db_statement_ms` | SQL start → finish/cancel | Query optimization |
| `fetch_ms` | ResultSet read → full consumption | Network and result-set sizing |
| `check_elapsed_ms` | Check admitted → terminal state | Per-check budget |
| `partition_elapsed_ms` | Partition start → checks finish | Partition SLA |
| `run_elapsed_ms` | Run start → publish decision | Full-run deadline |
| `event_to_availability_ms` | Business event → data ready | Timeliness dimension |
| `source_close_to_publish_ms` | Period close → KPI published | Report freshness |

**Timeouts** bound a single operation or stage; **deadlines** bound completion from a fixed origin; **quotas** cap resource/concurrency shares; **SLOs** describe observed targets over a population. They are not interchangeable. A query may execute in 200 ms yet sit queued for 20 minutes—the SQL isn't slow, yet the reporting deadline is already blown.

### 3.1. Deadlines measured on a monotonic clock

In Java, measure elapsed intervals via `System.nanoTime()`; never subtract two wall-clock timestamps for deadline enforcement because NTP adjustments can jump clocks. For audits, persist `Instant`/`TIMESTAMPTZ`, timezone, and event-time policy. Never assume two hosts share perfectly synchronized wall clocks when assigning lateness.

If each check has per-rule limit $B_r$, while partition and run have remaining budgets:

\[
B_{\mathrm{available}}=
\min\bigl(B_r,\ B_{\mathrm{partition,remaining}},\
B_{\mathrm{run,remaining}}\bigr).
\]

Reserve `cleanup_reserve` for cancellation, rollback, and persisting evidence:

\[
B_{\mathrm{execution}}\leq
\max(0, B_{\mathrm{available}}-B_{\mathrm{cleanupReserve}}).
\]

If a partition has 300 ms left and cleanup reserves 50 ms, a rule with a 1,100 ms nominal cap receives at most **250 ms to execute**. When remaining budget falls below the minimum useful execution time, emit **`NOT_EVALUATED_BUDGET`** instead of launching a check doomed to time out.

## 4. Illustrative budgets by rule, partition, and run

Suppose a run validates **12 partitions**, three required rules, **max 3 workers**, a **9-second** run deadline, and a **1,800 ms** partition budget. These figures are purely illustrative, **not production defaults**.

| Rule | Work | Server-side cap | Parent condition |
| --- | --- | ---: | --- |
| `EXPECTED_COUNT` | Count/reconcile records against manifest | 250 ms | Independent |
| `CUSTOMER_ID_NONBLANK` | Confirm required ID is present | 700 ms | Independent |
| `CUSTOMER_REFERENCE` | Validate ID against authoritative master | 1,100 ms | `NONBLANK` must PASS |

~~~text
run_wall_deadline             = 9_000 ms
partition_wall_budget         = 1_800 ms
max_active_check_workers      = 3
max_active_database_queries   = 3
max_pending_checks            = 6
lock_wait_cap                 = 200 ms
max_attempts_per_check        = 2 (retry only when authorized)
retry_min_backoff             = 100 ms + bounded jitter
cleanup_reserve               = 50 ms
~~~

The sum of the three rule caps is **2,050 ms**, exceeding the 1,800 ms partition budget. That is completely consistent when each cap is a **per-rule maximum**, not a fresh time grant. The scheduler checks `remaining` before each step rather than handing 1,100 ms to the last rule when only 300 ms remain.

### 4.1. Tiering by criticality

- **Critical gates:** evaluated before publishing; incomplete checks trigger `HOLD` or fail-closed per policy.
- **Important:** delays trigger `PROVISIONAL` and open an incident, optionally letting downstream consume conditionally.
- **Diagnostic/profiling:** can defer to a separate run, run over samples with disclosed metadata, or take lower priority.
- **Expensive cross-dataset accuracy:** execute against pinned source/reference snapshots; never drop accuracy checks when business mandates verification.

Avoid stamping the same short timeout on every rule: indexed counts, full deduplication, and authoritative master reconciliations carry distinct resource profiles and business risk. **Set limits from empirical measurements and business contracts**, not wishful thinking that dashboards always finish early.

## 5. Outcomes: data `FAIL` differs from overdue execution

When a DQ rule finishes, it concludes **`PASS`** or **`FAIL`**. When it cannot finish, assign a distinct operational state:

| Status | Sufficient rule evidence verified? | Meaning |
| --- | --- | --- |
| **`PASS`** | Yes | Snapshot/policy satisfies rule |
| **`FAIL`** | Yes | Rule violated; record-level evidence saved |
| **`TIMEOUT`** | No | Time limit expired before returning outcome |
| **`RESOURCE_EXHAUSTED`** | No | Exhausted RAM/temp/connections/quotas or rejected by system |
| **`CANCELLED`** | No | Cancelled by run, operator, or upstream |
| **`NOT_EVALUATED_DEPENDENCY`** | No | Parent condition not satisfied |
| **`NOT_EVALUATED_BUDGET`** | No | Never launched due to exhausted remaining budget |
| **`NOT_APPLICABLE`** | Not needed | Rule excluded under approved scope |
| **`UNKNOWN_REFERENCE`** | No | Authoritative master unavailable or unverified |
| **`ERROR_INTERNAL`** | No | Code bug, SQL syntax error, connection/serialization failure |
| **`STALE_RESULT`** | Yes, for older snapshot/version | Cannot serve as `PASS` for the current evaluation |

**`TIMEOUT` is not a data `FAIL`.** A pipeline may **block publication** when a critical check times out; that yields `publish_gate=HOLD`, not `rule_outcome=FAIL`.

Store dimensions separately:

~~~text
data_outcome  = PASS | FAIL | NO_RESULT
exec_outcome  = COMPLETE | TIMEOUT | RESOURCE_EXHAUSTED
              | CANCELLED | ERROR | NOT_STARTED
applicability = REQUIRED | NOT_APPLICABLE
gate_decision = ALLOW | HOLD | QUARANTINE | PROVISIONAL
cause_class   = DATA | INFRA | RULE_CODE | REFERENCE | UNKNOWN
~~~

Never collapse all non-passes into `status=FAILED`: an aborted SQL statement and corrupted business data belong to **different owners, evidence, and fixes**.

### 5.1. When is retrying safe?

| Situation | Retry? | Constraints |
| --- | --- | --- |
| Transient network error, HTTP 503 | Permitted | Bounded, backoff, jitter, preserve original deadline |
| Lock timeout under transient contention | Conditionally permitted | Bounded wait; avoid concurrent job collisions |
| Query timeout on giant full scan | Do not immediately retry identically | Optimize/partition or switch to approved plan |
| Memory or temp disk exhausted | Do not retry identically under same load | Cut concurrency/partition size; adjust resources |
| Confirmed data `FAIL` | Never retry hoping it turns `PASS` | Fix data or re-evaluate a new snapshot |
| `UNKNOWN` master outage | Retry per reference SLA | Never turn `UNKNOWN` into `FAIL`/`PASS` |
| Operator `CANCELLED` | Never auto-retry | Follow run/cancel policy |
| Ambiguous timeout (server stop unverified) | Never launch duplicate immediately | Confirm cancellation and cleanup first |

Every retry shares the **same idempotent evaluation key**, increments `attempt_number`, and never emits two terminal outcomes for the same `(run, rule, entity)`. Re-running against a new input snapshot creates a **new evaluation generation**.

## 6. Rule dependencies and behavior when parent checks fail to complete

The fixture defines three rules:

~~~mermaid
flowchart TD
  A["EXPECTED_COUNT"] --> D["Completeness / arrival KPI"]
  B["CUSTOMER_ID_NONBLANK"] --> C["CUSTOMER_REFERENCE"]
  B --> E["Presence KPI"]
  C --> F["Referential integrity KPI"]
~~~

Illustrative policy stipulates that **`CUSTOMER_REFERENCE` runs on a partition only when `CUSTOMER_ID_NONBLANK=PASS`**. Thus:

- `NONBLANK` **`PASS`** → reference eligible to run.
- `NONBLANK` **`FAIL`** → reference becomes **`NOT_EVALUATED_DEPENDENCY`** under partition-wide gating.
- `NONBLANK` **`TIMEOUT`** → reference becomes **`NOT_EVALUATED_DEPENDENCY`**; data validity remains unverified.
- `NONBLANK` **`UNKNOWN`** → reference cannot assume valid inputs.
- Reference timeout → `NONBLANK` stays `PASS`; never retroactively flip parent to `FAIL`.

This conservative partition-wide policy is **not mandatory everywhere**. Real systems often evaluate references across **valid-ID rows** even when some rows lack IDs, provided per-record denominators and eligibility are tracked and unassessed rows aren't hidden.

### 6.1. Why not fabricate extra data failures?

When a blank Customer ID causes `NONBLANK FAIL` and skips `REFERENCE`, do not report “two data failures” on that record since the reference check never ran. Conversely, when `NONBLANK` times out, you have zero evidence that Customer IDs are blank.

A dependency DAG must:

1. Be versioned with explicit parent/child semantics.
2. Be acyclic, verified prior to deployment.
3. Persist into the evaluation ledger alongside `not_evaluated_reason`.
4. Define explicit handling when parents hit timeout, cancellation, or resource exhaustion.
5. Never promote skipped children to **`PASS`**.
6. Distinguish **record-level partial evaluation** from **partition-level all-or-nothing** policies.
7. Separate `UNKNOWN` due to **missing master data** from `UNKNOWN` due to **query execution failures**.

## 7. Resource limits beyond timeouts

| Resource | Overload signal | Guardrail / protection |
| --- | --- | --- |
| CPU | DB runnable queue, high utilization | Admission control, per-job/tenant quotas, off-peak scheduling |
| JVM RAM | GC pauses / OOM | `-Xmx`, streaming, bounded buffers |
| DB RAM | Rising sort/hash/worker memory | Workload shaping, conservative `work_mem` |
| Temp disk | Heavy hash/sort spills, disk pressure | `temp_file_limit`, indexes/partitioning |
| Network | Large result sets, slow fetches, socket stalls | Server-side aggregation, fetch size, I/O timeouts |
| DB connections | Exhausted pools, high acquire wait | Dedicated DQ pools, acquire deadlines |
| Row/table locks | Lock waits / transaction contention | `lock_timeout`, short read-only transactions |
| IOPS | Full scans degrading OLTP | Resource isolation, appropriate replicas, incremental checks |
| Queues | Growing depth and task age | Bounded queues, rate limits, fair scheduling |
| Reference services | Lookup spikes, HTTP 429/503 | Batched queries, TTL/as-of caching, circuit breakers |

**A limit only helps when telemetry shows when it tripped.** Lumping every failure under `TIMEOUT` blinds operators to lock waits vs slow scans vs pool starvation vs network stalls.

### 7.1. PostgreSQL query memory multiplies

`work_mem` sets a **memory budget per sort/hash operator** in a query plan, not per connection. Complex queries spawn multiple operators and parallel workers, and hash nodes can apply hash-specific multipliers depending on version/settings. **Raising `work_mem` broadly while scaling parallelism elevates OOM risk dramatically.**

`temp_file_limit` caps temporary files created by a PostgreSQL backend for eligible operations—it is **neither a RAM cap, a cluster disk cap, nor a blanket cap on all I/O**. Exceeding it aborts the query and rolls back the transaction; classify that as **`RESOURCE_EXHAUSTED`**, never data `FAIL`.

### 7.2. Concurrency and resources must be coordinated

If each check allocates roughly 200 MB in practice and three run concurrently, active work consumes near 600 MB **before counting driver buffers, JVM heap, DB shared buffers, connection overhead, and parallel query workers**. Treat this as an **estimate**, not a hard cap. Never size simply via `3 × 200` across heterogeneous JVM/DB footprints or multi-node sort/hash plans.

**Higher concurrency does not always cut latency.** Past storage or DB saturation, every check slows down, triggering cascading timeouts and retry storms.

## 8. Admission control, backpressure, and fairness

Checks can arrive faster than execution capacity. Instead of admitting without limit:

1. Cap active execution at **3 query slots** for the illustrative workload.
2. Maintain a **bounded pending queue** (e.g., 6 check tasks) rather than spawning one thread per partition.
3. When the queue is full, return **`REJECTED_CAPACITY` / `DEFERRED`** with evidence—never block forever or downgrade to `PASS`.
4. Track `queue_wait_ms` and **task age** to avoid starving important partitions.
5. Prioritize **critical gates** while applying tenant fairness/quotas so no single tenant monopolizes slots.
6. Preserve each check's absolute deadline while queued; queue waiting consumes budget.
7. Launch work only when remaining time covers useful execution, cleanup, and outcome persistence.
8. Rate-limit incoming runs and retries against authoritative limits.

### 8.1. Why unbounded thread pools are dangerous

With 1,000 planned checks, spawning 1,000 threads/connections “in parallel” spikes memory, exhausts DB connection limits, and thrashes context switches. Once the DB slows, all 1,000 time out and retry in unison, worsening the outage.

**A bounded executor's value** is not making all 1,000 checks succeed—it is **bounding resource complexity and surfacing explicit capacity rejections**.

### 8.2. Deadlines include queue wait

Never start the clock for `timeout = 1,100 ms` only after a worker picks up the task when the contract specifies “1,100 ms from schedule/admission”. Record all of:

~~~text
scheduled_at / scheduled_mono_nanos
started_at
queue_wait_ms
execution_deadline_mono
completed_at
over_budget_ms
not_started_reason
~~~

If queued work never gets picked up before its deadline, record **`NOT_EVALUATED_BUDGET`** or **`REJECTED_CAPACITY`**, never `PASS` or `FAIL`.

## 9. Choosing among full checks, incremental checks, and sampling

| Strategy | Resources / accuracy | When appropriate |
| --- | --- | --- |
| Full exact scan | Covers entire population; high cost | Critical gates when volume and budgets allow |
| Indexed check | Exact for index-supported predicates | Key, non-null, and uniqueness checks with fitting indexes |
| Incremental delta check | Targets new/changed rows; needs lineage/baseline | Streaming/batch with trustworthy changelogs |
| Partitioned check | Splits by date/tenant/hash | Large workloads with completeness manifests |
| Materialized aggregate | Fast queries; carries staleness/refresh policy | Dashboards and metrics not needing instant real-time |
| Probabilistic / sketch | Saves RAM; carries error margins | Profiling and distinct estimates—never pretend exact |
| Sampling | Cheap; cannot certify 100% population | Drift alerts and exploratory profiling |
| Async deferred evaluation | Offloads critical path if policy permits | Non-critical diagnostics or slow references |

**Never switch from full scan to sampling while keeping the label “100% records validated”.** Disclose `sample_size`, sampling frame, selection method, estimator, and confidence/error limits. When a critical check cannot finish inside budget, proper options are **optimizing, partitioning, controlled scaling, or `HOLD`**—never dropping the rule to hit a nominal SLA.

### 9.1. Profiling predicts cost before setting caps

Before setting hard limits, record per-partition distributions:

- Row counts, distinct keys, average/max payload bytes.
- Null fractions, string lengths, nested array depth.
- Join cardinalities against references and key skew/hot spots.
- Query plans and estimated vs actual row counts (in staging).
- P50/P95/P99 elapsed query time, CPU, temp bytes, cache misses.
- Connection acquisition and lock-wait distributions.
- Data drift across tenants, sources, and time.
- Historical retry, timeout, and resource-exhaustion rates per rule.
- Late/missing partition frequency around source close.

**Skew matters:** two 1-million-row partitions can differ drastically in RAM/CPU if one concentrates on a hot key or giant nested payloads.

## 10. Case study: 12 partitions, three rules, and a bounded run

Simulate 12 partitions `P01`–`P12` for tenant `T1`, business date `2026-12-09`. Each partition expects **10,000 logical orders** per a closed source manifest. Rules match Section 4; zero `NOT_APPLICABLE` rules exist in the fixture.

- `P02`: observed **9,998** instead of 10,000 → `EXPECTED_COUNT=FAIL`.
- `P11`: observed **10,010** instead of 10,000 → `EXPECTED_COUNT=FAIL`.
- `P05`: 50 records carry blank Customer ID → `CUSTOMER_ID_NONBLANK=FAIL`; reference skipped per partition-wide dependency policy.
- `P08`: three Customer IDs present yet absent from the closed MDM snapshot → `CUSTOMER_REFERENCE=FAIL`.
- `P03`, `P06`, `P12`: `CUSTOMER_REFERENCE=TIMEOUT`.
- `P09`: `CUSTOMER_ID_NONBLANK=TIMEOUT`; reference becomes `NOT_EVALUATED_DEPENDENCY`.
- All remaining fixture checks are **`PASS`**.

### 10.1. Complete status matrix

| Partition | `EXPECTED_COUNT` | `CUSTOMER_ID_NONBLANK` | `CUSTOMER_REFERENCE` |
| --- | --- | --- | --- |
| `P01` | PASS | PASS | PASS |
| **`P02`** | **`FAIL`** | PASS | PASS |
| **`P03`** | PASS | PASS | **`TIMEOUT`** |
| `P04` | PASS | PASS | PASS |
| **`P05`** | PASS | **`FAIL`** | **`NOT_EVALUATED_DEPENDENCY`** |
| **`P06`** | PASS | PASS | **`TIMEOUT`** |
| `P07` | PASS | PASS | PASS |
| **`P08`** | PASS | PASS | **`FAIL`** |
| **`P09`** | PASS | **`TIMEOUT`** | **`NOT_EVALUATED_DEPENDENCY`** |
| `P10` | PASS | PASS | PASS |
| **`P11`** | **`FAIL`** | PASS | PASS |
| **`P12`** | PASS | PASS | **`TIMEOUT`** |

Total **36 planned evaluations**:

~~~text
PASS                      = 26
FAIL                      =  4
TIMEOUT                   =  4
NOT_EVALUATED_DEPENDENCY  =  2
TOTAL                     = 36
~~~

All statuses here are **stipulated in the fixture** to teach reporting and operations rather than live PostgreSQL timeouts. Cheap rules finish across most partitions while expensive references time out; run-level policies must separate **partial results** from **run certification**.

### 10.2. Outcome breakdown per rule

| Rule | PASS | FAIL | TIMEOUT | SKIPPED | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| `EXPECTED_COUNT` | 10 | 2 | 0 | 0 | 12 |
| `CUSTOMER_ID_NONBLANK` | 10 | 1 | 1 | 0 | 12 |
| `CUSTOMER_REFERENCE` | 6 | 1 | 3 | 2 | 12 |
| **Total** | **26** | **4** | **4** | **2** | **36** |

`CUSTOMER_REFERENCE` completed only **7/12** checks: the unassessed share is large enough that claiming “full-period referential integrity verified” is invalid even if completed checks mostly passed.

## 11. PostgreSQL: building the fixture and manifest check plan

These SQL scripts use **`TEMP TABLE`/`TEMP VIEW` within one PostgreSQL session**, touching no production data. Their goal is **constructing the deterministic outcome ledger**, computing KPIs, and demonstrating control policies—not benchmarking real DB scheduler limits. Production pulls partition manifests, rule catalogs, and snapshots from authorized closed sources.

### 11.1. Manifest of 12 partitions

~~~sql
CREATE TEMP TABLE dq_perf_manifest (
    run_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    business_date DATE NOT NULL,
    partition_id TEXT NOT NULL,
    source_snapshot TEXT NOT NULL,
    expected_rows INTEGER NOT NULL
        CHECK (expected_rows>=0),
    manifest_closed BOOLEAN NOT NULL,
    PRIMARY KEY (run_id,tenant_id,partition_id)
);

INSERT INTO dq_perf_manifest
    (run_id,tenant_id,business_date,partition_id,
     source_snapshot,expected_rows,manifest_closed)
SELECT
    'DQ-RUN-20261209',
    'T1',
    DATE '2026-12-09',
    'P'||lpad(n::TEXT,2,'0'),
    'ORD-SNAP-20261209',
    10000,
    TRUE
FROM generate_series(1,12) AS g(n);
~~~

`manifest_closed=TRUE` is a lesson assumption; production finalizes only after verifying source manifest/partition closure. `expected_rows` counts logical policy records rather than physical delivery retries.

### 11.2. Observed source summary with intentional defects

~~~sql
CREATE TEMP TABLE dq_perf_observed AS
SELECT
    m.run_id,m.tenant_id,m.partition_id,
    CASE
      WHEN m.partition_id='P02' THEN 9998
      WHEN m.partition_id='P11' THEN 10010
      ELSE 10000
    END::INTEGER AS actual_rows,
    CASE
      WHEN m.partition_id='P05' THEN 9950
      WHEN m.partition_id='P02' THEN 9998
      WHEN m.partition_id='P11' THEN 10010
      ELSE 10000
    END::INTEGER AS nonblank_customer_rows,
    CASE
      WHEN m.partition_id='P08' THEN 3
      ELSE 0
    END::INTEGER AS missing_mdm_refs
FROM dq_perf_manifest AS m;

ALTER TABLE dq_perf_observed
    ADD PRIMARY KEY (run_id,tenant_id,partition_id);
~~~

**Never mistake this summary fixture for a production oracle.** Real systems pin independent source manifests, reference authorities, effective-time snapshots, and rule engines. Columns `nonblank_customer_rows` and `missing_mdm_refs` act as **synthetic ground truth**; when checks time out, never sneak them in as evaluated DQ results.

### 11.3. Rule catalog and dependencies

~~~sql
CREATE TEMP TABLE dq_perf_rules (
    rule_id TEXT PRIMARY KEY,
    execution_order INTEGER NOT NULL UNIQUE,
    per_rule_timeout_ms INTEGER NOT NULL CHECK (
      per_rule_timeout_ms>0
    ),
    depends_on_rule TEXT,
    severity TEXT NOT NULL CHECK (
      severity IN ('CRITICAL','HIGH','MEDIUM','LOW')
    )
);

INSERT INTO dq_perf_rules VALUES
('EXPECTED_COUNT',1,250,NULL,'CRITICAL'),
('CUSTOMER_ID_NONBLANK',2,700,NULL,'HIGH'),
('CUSTOMER_REFERENCE',3,1100,
 'CUSTOMER_ID_NONBLANK','HIGH');
~~~

Production registries also store rule policy version, applicability, source/reference snapshots, owners, and estimated cost; the fixture keeps only fields immediately used here.

### 11.4. The planned evaluation universe sets the denominator

~~~sql
CREATE TEMP VIEW dq_perf_plan AS
SELECT
    m.run_id,m.tenant_id,m.partition_id,
    m.business_date,m.source_snapshot,
    m.expected_rows,m.manifest_closed,
    r.rule_id,r.execution_order,
    r.per_rule_timeout_ms,r.depends_on_rule,
    r.severity
FROM dq_perf_manifest AS m
CROSS JOIN dq_perf_rules AS r;
~~~

~~~sql
SELECT rule_id,COUNT(*) AS planned_n
FROM dq_perf_plan
GROUP BY rule_id
ORDER BY rule_id;
~~~

Returns **12 rows per rule, totaling 36**. **Never** compute the denominator as `COUNT(*)` on finished execution rows, or checks never admitted by the scheduler silently disappear from KPIs.

## 12. PostgreSQL: evaluation ledger with separated outcomes

### 12.1. Applying synthetic outcomes to every planned key

~~~sql
CREATE TEMP TABLE dq_perf_evaluations AS
WITH labeled AS (
    SELECT
        p.*,
        CASE
          WHEN p.rule_id='EXPECTED_COUNT'
           AND p.partition_id IN ('P02','P11')
            THEN 'FAIL'
          WHEN p.rule_id='CUSTOMER_ID_NONBLANK'
           AND p.partition_id='P05'
            THEN 'FAIL'
          WHEN p.rule_id='CUSTOMER_ID_NONBLANK'
           AND p.partition_id='P09'
            THEN 'TIMEOUT'
          WHEN p.rule_id='CUSTOMER_REFERENCE'
           AND p.partition_id IN ('P05','P09')
            THEN 'NOT_EVALUATED_DEPENDENCY'
          WHEN p.rule_id='CUSTOMER_REFERENCE'
           AND p.partition_id IN ('P03','P06','P12')
            THEN 'TIMEOUT'
          WHEN p.rule_id='CUSTOMER_REFERENCE'
           AND p.partition_id='P08'
            THEN 'FAIL'
          ELSE 'PASS'
        END AS outcome
    FROM dq_perf_plan AS p
)
SELECT
    run_id,tenant_id,partition_id,
    business_date,source_snapshot,
    rule_id,execution_order,depends_on_rule,
    severity,per_rule_timeout_ms,
    outcome,
    CASE
      WHEN outcome='NOT_EVALUATED_DEPENDENCY' THEN 0
      WHEN outcome='TIMEOUT' THEN per_rule_timeout_ms
      WHEN rule_id='EXPECTED_COUNT' THEN 120
      WHEN rule_id='CUSTOMER_ID_NONBLANK' THEN 280
      ELSE 450
    END::INTEGER AS elapsed_ms,
    CASE
      WHEN outcome='NOT_EVALUATED_DEPENDENCY' THEN 0
      ELSE 1
    END::INTEGER AS attempt_count,
    CASE
      WHEN outcome='TIMEOUT'
        THEN 'EXECUTION_DEADLINE'
      WHEN outcome='NOT_EVALUATED_DEPENDENCY'
        THEN 'PARENT_NOT_PASS'
      WHEN outcome='FAIL'
        THEN 'RULE_PREDICATE_VIOLATED'
      ELSE NULL
    END AS reason_code
FROM labeled;

ALTER TABLE dq_perf_evaluations
    ADD PRIMARY KEY (run_id,tenant_id,partition_id,rule_id);
~~~

This ledger is **synthesized via `CASE`**, not live `statement_timeout` enforcement; `elapsed_ms` and `attempt_count` are synthetic too, allowing learners to verify counting logic, missing outcomes, and dashboards without triggering live DB timeouts.

### 12.2. SQL readback: which rules lack evidence?

~~~sql
SELECT
    rule_id,outcome,
    COUNT(*) AS evaluation_n
FROM dq_perf_evaluations
GROUP BY rule_id,outcome
ORDER BY rule_id,outcome;
~~~

Expected:

~~~text
CUSTOMER_ID_NONBLANK FAIL 1
CUSTOMER_ID_NONBLANK PASS 10
CUSTOMER_ID_NONBLANK TIMEOUT 1
CUSTOMER_REFERENCE FAIL 1
CUSTOMER_REFERENCE NOT_EVALUATED_DEPENDENCY 2
CUSTOMER_REFERENCE PASS 6
CUSTOMER_REFERENCE TIMEOUT 3
EXPECTED_COUNT FAIL 2
EXPECTED_COUNT PASS 10
~~~

### 12.3. Never multiply retries into extra outcomes

An execution may incur multiple retry attempts, yet the **terminal evaluation key** is `(run_id, tenant_id, partition_id, rule_id, policy_version)`. Each attempt records `attempt_id, attempt_number, started_at, finished_at, execution_outcome`. Aggregating directly over the attempt table without filtering to the terminal record turns a `TIMEOUT` followed by a `PASS` into two counted checks.

The fixture omits policy version from its primary key since only one policy exists. Production includes **policy version or generation** so re-evaluations never overwrite prior history needed for retention and audit.

## 13. PostgreSQL: KPIs preserving numerator, denominator, and unverified share

### 13.1. Aggregating statuses and coverage

~~~sql
WITH counts AS (
    SELECT
      COUNT(*) AS planned_n,
      COUNT(*) FILTER (
        WHERE outcome IN ('PASS','FAIL')
      ) AS completed_n,
      COUNT(*) FILTER (WHERE outcome='PASS') AS pass_n,
      COUNT(*) FILTER (WHERE outcome='FAIL') AS fail_n,
      COUNT(*) FILTER (WHERE outcome='TIMEOUT') AS timeout_n,
      COUNT(*) FILTER (
        WHERE outcome='NOT_EVALUATED_DEPENDENCY'
      ) AS dependency_skip_n
    FROM dq_perf_evaluations
)
SELECT
    planned_n,completed_n,pass_n,fail_n,
    timeout_n,dependency_skip_n,
    planned_n-completed_n AS unverified_n,
    ROUND(
      100.0*completed_n/NULLIF(planned_n,0),2
    ) AS evaluation_coverage_pct,
    ROUND(
      100.0*pass_n/NULLIF(completed_n,0),2
    ) AS pass_among_completed_pct,
    ROUND(
      100.0*pass_n/NULLIF(planned_n,0),2
    ) AS known_pass_share_of_plan_pct
FROM counts;
~~~

Result:

~~~text
planned_n = 36
completed_n = 30
pass_n = 26
fail_n = 4
timeout_n = 4
dependency_skip_n = 2
unverified_n = 6
evaluation_coverage_pct = 83.33
pass_among_completed_pct = 86.67
known_pass_share_of_plan_pct = 72.22
~~~

**Never publish 86.67% as the overall population quality score.** It is strictly the **conditional pass rate over 30 completed checks**. Six mandatory checks remain unverified alongside four confirmed `FAIL`s. Furthermore, passing one rule never guarantees a partition satisfies all quality dimensions.

### 13.2. Logical interval, not a statistical confidence interval

Out of 36 planned checks, 26 passed, 4 failed, and 6 remain unknown. Once fully resolved under fixed applicability, the population pass share lies within:

\[
\frac{26}{36} \leq
\operatorname{FullyResolvedPassShare}
\leq \frac{26+6}{36}.
\]

That is:

\[
\boxed{72.22\% \leq
\operatorname{FullyResolvedPassShare}
\leq 88.89\%}.
\]

**This is a logical bound** assuming all 6 unknown checks turn `FAIL` or `PASS` under fixed population scope—**not a confidence interval or forecast**. If some checks are later formally marked `NOT_APPLICABLE`, adjust the denominator per documented applicability policy rather than dropping timed-out checks.

### 13.3. Per-rule coverage

~~~sql
SELECT
    rule_id,
    COUNT(*) AS planned_n,
    COUNT(*) FILTER (
      WHERE outcome IN ('PASS','FAIL')
    ) AS completed_n,
    COUNT(*) FILTER (
      WHERE outcome='PASS'
    ) AS pass_n,
    COUNT(*) FILTER (
      WHERE outcome='FAIL'
    ) AS fail_n,
    COUNT(*) FILTER (
      WHERE outcome='TIMEOUT'
    ) AS timeout_n,
    COUNT(*) FILTER (
      WHERE outcome='NOT_EVALUATED_DEPENDENCY'
    ) AS dependency_skip_n,
    ROUND(
      100.0*COUNT(*) FILTER (
        WHERE outcome IN ('PASS','FAIL')
      )/NULLIF(COUNT(*),0),2
    ) AS coverage_pct
FROM dq_perf_evaluations
GROUP BY rule_id
ORDER BY rule_id;
~~~

| Rule | Planned | Completed | Pass | Fail | Timeout | Skip | Coverage |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `EXPECTED_COUNT` | 12 | 12 | 10 | 2 | 0 | 0 | **100%** |
| `CUSTOMER_ID_NONBLANK` | 12 | 11 | 10 | 1 | 1 | 0 | **91.67%** |
| `CUSTOMER_REFERENCE` | 12 | 7 | 6 | 1 | 3 | 2 | **58.33%** |

Because `CUSTOMER_REFERENCE` coverage is starkly low, publishing **6/7 = 85.71% PASS among evaluated** as “85.71% referential accuracy across the period” misleads consumers. Evidence is insufficient to classify the remaining five partitions.

### 13.4. Partitions with verified evidence for all three rules

~~~sql
SELECT
    partition_id,
    COUNT(*) AS planned_n,
    COUNT(*) FILTER (
      WHERE outcome IN ('PASS','FAIL')
    ) AS completed_n,
    BOOL_AND(outcome='PASS') AS all_pass,
    BOOL_OR(outcome='FAIL') AS any_known_fail,
    BOOL_OR(outcome='TIMEOUT') AS any_timeout
FROM dq_perf_evaluations
GROUP BY partition_id
ORDER BY partition_id;
~~~

`BOOL_AND(outcome='PASS')` returns `TRUE` **only if all three rows in the fixture are `PASS`**, though production must also confirm `COUNT(*) = planned_n` first because missing evaluation rows would otherwise make `BOOL_AND` misleading.

In the example, only four partitions achieved three `PASS`es: **`P01`, `P04`, `P07`, `P10`**. All others carry known failures, timeouts, or dependency skips. Under a **run certification policy requiring all required checks to `PASS`**, the run **cannot be certified `PASS`**, though subsets may support internal analysis labeled `PROVISIONAL`.

## 14. PostgreSQL: protecting the DB with timeouts and resource limits

### 14.1. Scoping settings to transaction/session properly

Pattern for a **read-only check**:

~~~sql
BEGIN;
SET TRANSACTION READ ONLY;
SET LOCAL statement_timeout = '900ms';
SET LOCAL lock_timeout = '200ms';
SET LOCAL idle_in_transaction_session_timeout = '2s';
SET LOCAL work_mem = '16MB';
SET LOCAL temp_file_limit = '128MB';

SELECT COUNT(*) AS observed_partitions
FROM dq_perf_observed
WHERE run_id='DQ-RUN-20261209'
  AND tenant_id='T1';

COMMIT;
~~~

Values are **illustrative** and require review per connection pool, data source, and environment. `SET LOCAL` applies within the active transaction and resets on `COMMIT` or `ROLLBACK`.

- `statement_timeout`: bounds PostgreSQL statement execution time—it does not bound **client queue wait prior to sending SQL** or Java processing afterward.
- `lock_timeout`: bounds **lock wait duration** within scope; never a substitute for `statement_timeout`. Keep it shorter than `statement_timeout` to distinguish lock contention.
- `idle_in_transaction_session_timeout`: drops connections left **idle inside a transaction**, not active statement duration; exceeding it may terminate the session.
- `work_mem`: sets per-operation sort/hash memory thresholds, **not a session memory ceiling**.
- `temp_file_limit`: caps backend temporary files within parameter scope, **not overall DB disk or all I/O**.
- `SET TRANSACTION READ ONLY`: prevents writes, yet read-only queries still burn CPU/I/O and pin snapshots.
- `BEGIN ... COMMIT`: after an error or timeout, the transaction enters an **aborted state** requiring `ROLLBACK` rather than reusing the connection directly.

**Claiming “`statement_timeout=900ms` guarantees end-to-end latency < 900 ms” is false.** Queueing, pool acquisition, result fetch, rollback, network drops, and scheduler delays lie outside server-side execution caps.

### 14.2. Never turn lock timeouts into bad-data verdicts

If `lock_timeout` aborts a query unable to take locks, record **`LOCK_TIMEOUT`/`ERROR_EXECUTION`**—the query produced zero proof of `PASS` or `FAIL`. If `statement_timeout` fires first on a long scan, record **`TIMEOUT`** alongside SQLSTATE, reason code, query tag, and effective deadline, then inspect DB wait events to separate CPU, locks, and I/O.

Query cancellation can map into shared SQLSTATE classes in some contexts; track **the caller's own deadline/cancel reason** alongside server notices rather than relying on one error text string.

### 14.3. Why even read-only transactions require cleanup

When a check times out mid-transaction:

1. Log **time budget exhausted** against the evaluation key.
2. Issue driver/server cancellation where supported.
3. **`ROLLBACK`** the transaction instead of continuing to consume partial results.
4. Confirm the connection has no active query or aborted state before **returning it to the pool**.
5. If connection health is uncertain, **discard/close the connection** rather than pooling tainted state.
6. Write one terminal outcome per evaluation generation.
7. Release the concurrency slot only once the backend is clean; track cancel/cleanup latency.
8. Retry strictly within policy and remaining deadline without running overlapping duplicates on the same snapshot.

Enforcing client timeouts without stopping server queries creates “ghost workloads”: callers already gave up while orphaned SQL keeps hammering the DB.

## 15. PostgreSQL: indexes, query plans, and resource statistics

### 15.1. When raising the timeout is the wrong fix

Suppose `CUSTOMER_REFERENCE` normally takes 100 ms yet P99 climbs to 1,100 ms due to a missing join index or hash spill. Raising the timeout to 10 seconds merely lets structural bugs burn resources longer. Proper workflow:

1. Verify current manifest, snapshots, and DB statistics.
2. Inspect partition cardinalities, key skew, and join keys.
3. Check for non-sargable predicates (casts/functions disabling index scans).
4. Verify indexes match rule filters and join predicates.
5. Review `EXPLAIN` and, where authorized, `EXPLAIN (ANALYZE, BUFFERS)` against **staging/controlled workloads**.
6. Inspect temp spills, locks, wait events, CPU, I/O, and network traffic.
7. Cap concurrency to relieve contention; evaluate incremental/partitioned designs.
8. After optimizing, re-measure latency distributions and calibrate budgets from evidence.

**Never run `EXPLAIN ANALYZE` on a hazardous query in production** just to inspect its plan—it executes the query for real. When cost is unknown, use estimate-only `EXPLAIN`, stats, representative staging clones, and DBA review.

### 15.2. Suggested indexes for real tables

Example canonical orders table partitioned/keyed by tenant, date, and partition:

~~~sql
-- Illustrative DDL; apply only after reviewing workload,
-- index write/storage overhead, and DBA sign-off.
CREATE INDEX IF NOT EXISTS
    idx_orders_tenant_date_partition
ON canonical_orders (
    tenant_id,business_date,partition_id
);

CREATE INDEX IF NOT EXISTS
    idx_customer_master_identity_valid
ON customer_master (
    tenant_id,customer_id,valid_from
);
~~~

**This schema is purely illustrative** and is not executed in STEP 4. Effective-interval history also requires checking non-overlapping intervals, validity, and snapshot versions—a simple index alone does not enforce `as-of` correctness. Indexes carry write and memory overhead and must match real access patterns.

### 15.3. Resource stats by rule and partition

~~~sql
SELECT
    rule_id,
    COUNT(*) FILTER (
      WHERE attempt_count>0
    ) AS attempts,
    ROUND(AVG(elapsed_ms) FILTER (
      WHERE attempt_count>0
    ),2) AS mean_elapsed_ms,
    PERCENTILE_CONT(0.50) WITHIN GROUP (
      ORDER BY elapsed_ms
    ) FILTER (
      WHERE attempt_count>0
    ) AS p50_elapsed_ms,
    PERCENTILE_CONT(0.95) WITHIN GROUP (
      ORDER BY elapsed_ms
    ) FILTER (
      WHERE attempt_count>0
    ) AS p95_elapsed_ms,
    MAX(elapsed_ms) FILTER (
      WHERE attempt_count>0
    ) AS max_elapsed_ms
FROM dq_perf_evaluations
GROUP BY rule_id
ORDER BY rule_id;
~~~

This summarizes **attempt latencies on the fixture**, which contain **`TIMEOUT`s right-censored at the cap**. Fixture P95 here **is not the uncensored P95 completion latency** queries would take without timeouts. When timeouts clip the tail, publish **timeout rate and censored samples** rather than hiding censored runs or projecting uncensored P99 from capped observations.

### 15.4. Summing check times does not equal run wall time

In the fixture:

- `EXPECTED_COUNT`: `12 × 120 = 1,440 ms`.
- `CUSTOMER_ID_NONBLANK`: `11 × 280 + 700 = 3,780 ms`.
- `CUSTOMER_REFERENCE`: `7 × 450 + 3 × 1,100 = 6,450 ms`.
- Total attempt elapsed time: **11,670 ms**.

**11.67 seconds is total simulated attempt time**, not wall-clock run duration. With three independent workers, the idealized lower bound from total work alone is `11,670 / 3 = 3,890 ms`, yet real runs incur queueing, parent dependencies, locks, cleanup, network hops, and contention. Never certify a 3.89-second runtime simply by dividing; validate the 9-second run deadline using **actual measured scheduler wall time**.

## 16. Java 17: independent ledger reproducing all 36 outcomes

`QualityBudgetLedgerDemo.java` uses standard **JDK 17**, constructing the exact same 36 outcomes as the SQL fixture. It is a **synthetic consistency verifier**, **executing no SQL and triggering no real timeouts**, letting learners verify denominators, dependencies, and counts independently of SQL.

### 16.1. Source code

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

public final class QualityBudgetLedgerDemo {

    enum Rule {
        EXPECTED_COUNT,
        CUSTOMER_ID_NONBLANK,
        CUSTOMER_REFERENCE
    }

    enum Outcome {
        PASS,
        FAIL,
        TIMEOUT,
        NOT_EVALUATED_DEPENDENCY
    }

    record Evaluation(
        String partition,
        Rule rule,
        Outcome outcome,
        int limitMs,
        int elapsedMs,
        int attemptCount,
        String reason
    ) {}

    static Outcome decide(String partition, Rule rule) {
        return switch (rule) {
            case EXPECTED_COUNT ->
                partition.equals("P02")
                    || partition.equals("P11")
                        ? Outcome.FAIL : Outcome.PASS;

            case CUSTOMER_ID_NONBLANK ->
                partition.equals("P05")
                    ? Outcome.FAIL
                    : partition.equals("P09")
                        ? Outcome.TIMEOUT : Outcome.PASS;

            case CUSTOMER_REFERENCE -> {
                if (partition.equals("P05")
                    || partition.equals("P09")) {
                    yield Outcome.NOT_EVALUATED_DEPENDENCY;
                }

                if (partition.equals("P03")
                    || partition.equals("P06")
                    || partition.equals("P12")) {
                    yield Outcome.TIMEOUT;
                }

                yield partition.equals("P08")
                    ? Outcome.FAIL : Outcome.PASS;
            }
        };
    }

    static int capMs(Rule rule) {
        return switch (rule) {
            case EXPECTED_COUNT -> 250;
            case CUSTOMER_ID_NONBLANK -> 700;
            case CUSTOMER_REFERENCE -> 1100;
        };
    }

    static int elapsedMs(Rule rule, Outcome outcome) {
        if (outcome==Outcome.NOT_EVALUATED_DEPENDENCY) {
            return 0;
        }

        if (outcome==Outcome.TIMEOUT) {
            return capMs(rule);
        }

        return switch (rule) {
            case EXPECTED_COUNT -> 120;
            case CUSTOMER_ID_NONBLANK -> 280;
            case CUSTOMER_REFERENCE -> 450;
        };
    }

    static Evaluation evaluate(String partition,Rule rule) {
        Outcome outcome=decide(partition,rule);

        int attempts =
            outcome==Outcome.NOT_EVALUATED_DEPENDENCY
            ? 0 : 1;

        String reason=switch (outcome) {
            case PASS -> "RULE_SATISFIED";
            case FAIL -> "RULE_PREDICATE_VIOLATED";
            case TIMEOUT -> "EXECUTION_DEADLINE";
            case NOT_EVALUATED_DEPENDENCY ->
                "PARENT_NOT_PASS";
        };

        return new Evaluation(
            partition,rule,outcome,
            capMs(rule),
            elapsedMs(rule,outcome),
            attempts,reason
        );
    }

    static List<Evaluation> fixture() {
        List<Evaluation> result=new ArrayList<>();

        for (int n=1; n<=12; n++) {
            String partition=String.format(
                Locale.ROOT,"P%02d",n);

            for (Rule rule : Rule.values()) {
                result.add(evaluate(partition,rule));
            }
        }

        return List.copyOf(result);
    }

    static void check(
        long actual,long expected,String label
    ) {
        if (actual!=expected) {
            throw new AssertionError(
                label+": expected="+expected
                +", actual="+actual);
        }
    }

    static String pct(long n,long d) {
        if (d==0) return "N/A";

        return BigDecimal.valueOf(n)
            .multiply(BigDecimal.valueOf(100))
            .divide(
                BigDecimal.valueOf(d),2,
                RoundingMode.HALF_UP
            )
            .toPlainString()+"%";
    }

    public static void main(String[] args) {
        List<Evaluation> rows=fixture();

        Map<Rule,EnumMap<Outcome,Integer>> matrix =
            new LinkedHashMap<>();

        for (Rule rule : Rule.values()) {
            EnumMap<Outcome,Integer> counters =
                new EnumMap<>(Outcome.class);

            for (Outcome o : Outcome.values()) {
                counters.put(o,0);
            }
            matrix.put(rule,counters);
        }

        int pass=0,fail=0,timeout=0,skipped=0;
        long elapsedTotal=0;
        int attemptsTotal=0;

        for (Evaluation e : rows) {
            matrix.get(e.rule()).merge(
                e.outcome(),1,Integer::sum);

            switch (e.outcome()) {
                case PASS -> pass++;
                case FAIL -> fail++;
                case TIMEOUT -> timeout++;
                case NOT_EVALUATED_DEPENDENCY -> skipped++;
            }

            if (e.elapsedMs()<0
                || e.elapsedMs()>e.limitMs()) {
                throw new AssertionError(
                    "Bad elapsed fixture: "+e);
            }

            if (e.outcome()==Outcome.NOT_EVALUATED_DEPENDENCY
                && (e.attemptCount()!=0
                    || e.elapsedMs()!=0)) {
                throw new AssertionError(
                    "Skipped rule must not execute: "+e);
            }

            elapsedTotal+=e.elapsedMs();
            attemptsTotal+=e.attemptCount();
        }

        Map<String,Outcome> nonblank=new LinkedHashMap<>();

        for (Evaluation e : rows) {
            if (e.rule()==Rule.CUSTOMER_ID_NONBLANK) {
                nonblank.put(e.partition(),e.outcome());
            }
        }

        for (Evaluation e : rows) {
            if (e.rule()==Rule.CUSTOMER_REFERENCE) {
                boolean parentPass =
                    nonblank.get(e.partition())==Outcome.PASS;

                boolean childSkipped =
                    e.outcome()
                    ==Outcome.NOT_EVALUATED_DEPENDENCY;

                if (parentPass==childSkipped) {
                    throw new AssertionError(
                        "Dependency violation: "+e.partition());
                }
            }
        }

        check(rows.size(),36,"planned checks");
        check(pass,26,"PASS");
        check(fail,4,"FAIL");
        check(timeout,4,"TIMEOUT");
        check(skipped,2,"SKIPPED");
        check(attemptsTotal,34,"attempts");
        check(elapsedTotal,11670,"elapsed sum");

        check(matrix.get(Rule.EXPECTED_COUNT)
            .get(Outcome.PASS),10,"count pass");
        check(matrix.get(Rule.EXPECTED_COUNT)
            .get(Outcome.FAIL),2,"count fail");

        check(matrix.get(Rule.CUSTOMER_ID_NONBLANK)
            .get(Outcome.PASS),10,"nonblank pass");
        check(matrix.get(Rule.CUSTOMER_ID_NONBLANK)
            .get(Outcome.FAIL),1,"nonblank fail");
        check(matrix.get(Rule.CUSTOMER_ID_NONBLANK)
            .get(Outcome.TIMEOUT),1,"nonblank timeout");

        check(matrix.get(Rule.CUSTOMER_REFERENCE)
            .get(Outcome.PASS),6,"ref pass");
        check(matrix.get(Rule.CUSTOMER_REFERENCE)
            .get(Outcome.FAIL),1,"ref fail");
        check(matrix.get(Rule.CUSTOMER_REFERENCE)
            .get(Outcome.TIMEOUT),3,"ref timeout");
        check(matrix.get(Rule.CUSTOMER_REFERENCE)
            .get(Outcome.NOT_EVALUATED_DEPENDENCY),
            2,"ref skipped");

        int completed=pass+fail;
        int planned=rows.size();

        System.out.printf(Locale.ROOT,
            "planned=%d completed=%d pass=%d fail=%d "+
            "timeout=%d skipped=%d attempts=%d%n",
            planned,completed,pass,fail,timeout,
            skipped,attemptsTotal);

        System.out.printf(Locale.ROOT,
            "coverage=%d/%d=%s "+
            "pass_given_completed=%d/%d=%s "+
            "known_pass_share=%d/%d=%s%n",
            completed,planned,pct(completed,planned),
            pass,completed,pct(pass,completed),
            pass,planned,pct(pass,planned));

        System.out.printf(Locale.ROOT,
            "possible_pass_share=[%s,%s] "+
            "sum_attempt_elapsed_ms=%d%n",
            pct(pass,planned),
            pct(pass+timeout+skipped,planned),
            elapsedTotal);
    }
}
~~~

### 16.2. Expected output

~~~text
planned=36 completed=30 pass=26 fail=4 timeout=4 skipped=2 attempts=34
coverage=30/36=83.33% pass_given_completed=26/30=86.67% known_pass_share=26/36=72.22%
possible_pass_share=[72.22%,88.89%] sum_attempt_elapsed_ms=11670
~~~

**Code note:** `attempts=34` counts **attempted** checks (30 completed + 4 timeouts), not 34 unique business records. The six unverified checks comprise **4 `TIMEOUT`s** and **2 dependency skips**. `sum_attempt_elapsed_ms` is not wall-clock runtime and cannot prove the run met its 9-second deadline.

### 16.3. Differences between the fixture and a live runner

This code **synthesizes outcomes via `switch`** without real sleep or DB work. A production runner governs real resources, tracks monotonic elapsed time, and records `attempt_id` and cancellation statuses across components. Agreeing between Java and SQL over the **same fixed fixture** verifies accounting arithmetic, not live timeout handling or content QA.

## 17. Java 17: bounded executor, deadlines, and cancellation

A real runner must cap **concurrent active jobs**, **queue size**, **per-task time**, and **remaining partition/run time**. The standalone example below uses a `ThreadPoolExecutor` with 3 workers and a queue of at most 6 tasks. Each task is a `Callable<Boolean>`, where `TRUE`/`FALSE` is the data outcome only when **the job actually completes**.

### 17.1. Sample `BoundedCheckRunner.java`

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Future;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class BoundedCheckRunner {

    static final long CLEANUP_RESERVE_NS =
        TimeUnit.MILLISECONDS.toNanos(50);

    static final ThreadPoolExecutor POOL =
        new ThreadPoolExecutor(
            3,3,
            0L,TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(6),
            new ThreadPoolExecutor.AbortPolicy()
        );

    enum Status {
        PASS,
        FAIL,
        TIMEOUT,
        NOT_EVALUATED_BUDGET,
        REJECTED_CAPACITY,
        CANCELLED,
        ERROR_INTERNAL
    }

    record Task(
        String checkId,
        long limitMs,
        Callable<Boolean> operation
    ) {}

    record Result(
        String checkId,
        Status status,
        String reason,
        long elapsedMs
    ) {}

    static Result result(
        Task task,Status status,String reason,long startNs
    ) {
        long elapsed=TimeUnit.NANOSECONDS.toMillis(
            System.nanoTime()-startNs
        );
        return new Result(
            task.checkId(),status,reason,elapsed);
    }

    static Result execute(
        Task task,
        long partitionDeadlineNs,
        long runDeadlineNs
    ) {
        long startNs=System.nanoTime();
        long ruleDeadlineNs = startNs
            +TimeUnit.MILLISECONDS.toNanos(
                task.limitMs());

        long effectiveDeadlineNs = Math.min(
            ruleDeadlineNs,
            Math.min(
                partitionDeadlineNs,runDeadlineNs
            )
        )-CLEANUP_RESERVE_NS;

        if (effectiveDeadlineNs<=System.nanoTime()) {
            return result(
                task,Status.NOT_EVALUATED_BUDGET,
                "INSUFFICIENT_REMAINING_TIME",
                startNs
            );
        }

        Future<Boolean> future;
        try {
            future=POOL.submit(task.operation());
        } catch (RejectedExecutionException rejected) {
            return result(
                task,Status.REJECTED_CAPACITY,
                "BOUNDED_QUEUE_FULL",startNs);
        }

        try {
            long remainingNs =
                effectiveDeadlineNs-System.nanoTime();

            if (remainingNs<=0) {
                future.cancel(true);
                return result(
                    task,Status.TIMEOUT,
                    "QUEUE_OR_EXECUTION_BUDGET",
                    startNs);
            }

            boolean passes=future.get(
                remainingNs,TimeUnit.NANOSECONDS);

            if (System.nanoTime()>effectiveDeadlineNs) {
                // Result arrived after contract deadline:
                // keep evidence, but do not certify on-time.
                return result(
                    task,Status.TIMEOUT,
                    "COMPLETED_AFTER_DEADLINE",
                    startNs);
            }

            return result(
                task,
                passes ? Status.PASS : Status.FAIL,
                "COMPLETED",startNs
            );

        } catch (TimeoutException timeout) {
            future.cancel(true);
            return result(
                task,Status.TIMEOUT,
                "EXECUTION_OR_QUEUE_TIMEOUT",
                startNs);

        } catch (InterruptedException interrupted) {
            future.cancel(true);
            Thread.currentThread().interrupt();
            return result(
                task,Status.CANCELLED,
                "CALLER_INTERRUPTED",startNs);

        } catch (ExecutionException failed) {
            // Do not expose payload/PII in error logs.
            return result(
                task,Status.ERROR_INTERNAL,
                "TASK_EXCEPTION",startNs);
        }
    }

    public static void main(String[] args)
        throws InterruptedException {
        long runStartNs=System.nanoTime();
        long runDeadlineNs=runStartNs
            +TimeUnit.SECONDS.toNanos(9);

        long partitionDeadlineNs=runStartNs
            +TimeUnit.MILLISECONDS.toNanos(1800);

        try {
            Task quick=new Task(
                "P01/EXPECTED_COUNT",
                250,
                () -> {
                    TimeUnit.MILLISECONDS.sleep(20);
                    return true;
                }
            );

            Task slow=new Task(
                "P03/CUSTOMER_REFERENCE",
                300,
                () -> {
                    TimeUnit.MILLISECONDS.sleep(900);
                    return true;
                }
            );

            Task dataFail=new Task(
                "P02/EXPECTED_COUNT",
                250,
                () -> {
                    TimeUnit.MILLISECONDS.sleep(20);
                    return false;
                }
            );

            System.out.println(execute(
                quick,partitionDeadlineNs,runDeadlineNs));

            System.out.println(execute(
                slow,partitionDeadlineNs,runDeadlineNs));

            System.out.println(execute(
                dataFail,partitionDeadlineNs,runDeadlineNs));

        } finally {
            POOL.shutdownNow();
            boolean terminated=POOL.awaitTermination(
                1,TimeUnit.SECONDS);

            if (!terminated) {
                System.err.println(
                    "Workers still active after cancel");
            }
        }
    }
}
~~~

**Accuracy caveat:** this snippet illustrates **Future-layer** timeouts using `sleep` as mock work. It does not protect the DB when a JDBC call **ignores interrupts**. After `cancel(true)`, never assume the server stopped the SQL or freed resource slots. Production requires **server-side timeouts** plus connection isolation and cleanup.

Under normal OS scheduling, `quick` typically finishes `PASS`, `slow` hits `TIMEOUT`, and `dataFail` returns `FAIL`; **never assert deterministic timing order or exact milliseconds** because Java/OS scheduling varies. The fixture ledger in Section 16 serves as the fixed arithmetic reference.

### 17.2. Why `Future.get(timeout)` is never sufficient alone

- It bounds **how long the caller waits**, without guaranteeing physical work stopped.
- `Future.cancel(true)` sends an **interrupt request**; code must cooperate by checking interrupts and closing resources.
- JDBC drivers, sockets, and native I/O may not unblock instantaneously on a Java interrupt.
- A queued task may not have started yet; timing out still prevents finishing by deadline.
- Cancel races: a task can finish right around the timeout boundary. Enforce **one terminal state per evaluation generation** and optionally record late arrivals separately for auditing.
- `shutdownNow()` returns unstarted tasks and interrupts active threads, **without guaranteeing instant thread exit**.
- `ThreadPoolExecutor` caps **worker threads and queue slots**, not total DB resource consumption when each query spawns parallel workers.
- Never use `Thread.stop()`; rely on cooperative cancellation and resource-specific timeouts.

### 17.3. Deadline inheritance and retries

All retries inherit the **absolute end deadline** of the original planned check/run. Never grant a fresh 1,100 ms per attempt when the contract mandates completion within 1,100 ms of admission.

Suppose the cap is 1,100 ms and the first attempt took 800 ms, leaving 300 ms. After reserving 50 ms cleanup and 100 ms backoff, the second attempt gets at most 150 ms (assuming partition/run deadlines aren't tighter). If the DB query requires at least 500 ms to produce useful work, **do not retry**—record **`NOT_ENOUGH_RETRY_BUDGET`** and let the gate handle it.

## 18. JDBC and PostgreSQL: coordinated multi-layer timeouts

The example below uses JDK 17 `java.sql` APIs and requires a **PostgreSQL JDBC driver** on the classpath. Table `canonical_orders` is an **illustrative table in an application schema**, not the SQL fixture's `TEMP` table (`TEMP` tables live only in the session that created them). This is unexecuted teaching code.

### 18.1. `JdbcRuleBudgetExample.java`

~~~java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

public final class JdbcRuleBudgetExample {

    static long countPartition(
        String tenant,String partition
    ) throws SQLException {
        String url=System.getenv("DQ_JDBC_URL");
        String user=System.getenv("DQ_DB_USER");
        String pass=System.getenv("DQ_DB_PASSWORD");

        if (url==null || user==null || pass==null) {
            throw new IllegalStateException(
                "Missing DQ JDBC configuration");
        }

        try (Connection conn=
                DriverManager.getConnection(
                    url,user,pass)) {
            conn.setAutoCommit(false);

            try {
                try (Statement setup=
                        conn.createStatement()) {
                    setup.execute(
                        "SET TRANSACTION READ ONLY");
                    setup.execute(
                        "SET LOCAL statement_timeout = '900ms'");
                    setup.execute(
                        "SET LOCAL lock_timeout = '200ms'");
                    setup.execute(
                        "SET LOCAL work_mem = '16MB'");
                    setup.execute(
                        "SET LOCAL temp_file_limit = '128MB'");
                }

                String sql="""
                    SELECT COUNT(*) AS record_count
                    FROM canonical_orders
                    WHERE tenant_id=?
                      AND partition_id=?
                    """;

                long count;
                try (PreparedStatement ps=
                        conn.prepareStatement(sql)) {
                    // Seconds; driver-layer protection.
                    // Server statement_timeout=900ms is tighter.
                    ps.setQueryTimeout(2);
                    ps.setString(1,tenant);
                    ps.setString(2,partition);

                    try (ResultSet rs=ps.executeQuery()) {
                        if (!rs.next()) {
                            throw new SQLException(
                                "No count result");
                        }
                        count=rs.getLong("record_count");
                    }
                }

                conn.commit();
                return count;

            } catch (SQLException ex) {
                try {
                    conn.rollback();
                } catch (SQLException rollbackError) {
                    ex.addSuppressed(rollbackError);
                }
                throw ex;
            }
        }
    }

    public static void main(String[] args) {
        try {
            long count=countPartition("T1","P01");
            System.out.println("count="+count);
        } catch (SQLException ex) {
            System.err.println(
                "DQ query incomplete; SQLSTATE="
                +ex.getSQLState());
        }
    }
}
~~~

### 18.2. Three necessary protection layers

| Layer | Mechanism | Limitation |
| --- | --- | --- |
| **Run / scheduler** | Monotonic absolute deadline | Spans queue, connection acquire, DB, fetch, and persistence |
| **JDBC client** | `PreparedStatement.setQueryTimeout(seconds)`, driver socket timeouts | Cannot guarantee server cancellation or exact end-to-end deadline |
| **PostgreSQL server** | `statement_timeout`, `lock_timeout`, `temp_file_limit` | Does not cover pre-SQL queueing or client-side logic |

Setting `statement_timeout=900ms` tighter than JDBC's 2-second query timeout lets the server proactively cancel runaway SQL. **The layers can trip at different moments**, so log both the effective deadline and exact triggering reason for triage.

**Warning:** `DriverManager.getConnection()` here lacks a pool-acquisition deadline. Production requires a **bounded connection pool**, an explicit acquire timeout, and driver-level connect/socket timeouts—not query timeouts alone.

### 18.3. Proper PostgreSQL error handling

- SQL aborted due to deadline yields an incomplete check—never return `PASS`.
- After an in-transaction timeout, issue `ROLLBACK`; if rollback fails, discard the connection rather than returning it to the pool.
- `SQLSTATE` narrows down failures, yet multiple causes share SQLSTATE classes; log **explicit local reason, server message classification, and request ID**.
- Never blindly retry every `SQLException`: syntax errors, permission denials, invalid SQL, and schema mismatches are **non-transient**.
- Never dump bound SQL values containing PII or secrets to shared stdout.
- With connection pooling, reset session/transaction settings cleanly so one check's timeouts never leak onto another job reusing that connection.
- Never assume JDBC `setQueryTimeout` offers sub-second granularity; enforce millisecond budgets via server timeouts or application deadlines.
- `Statement.setMaxRows` caps returned rows, not server scan work; it is **neither a timeout nor a cost cap**.
- `setFetchSize` helps curb fetch memory, yet PostgreSQL JDBC requires proper transaction/autocommit settings for server cursors; never treat fetch size as a total memory guarantee.

## 19. Behavior when overdue: `HOLD`, `PROVISIONAL`, or continue?

The response to an incomplete check depends on **criticality, business risk, coverage, reference health, and approved fallbacks**, never one hardcoded rule across the whole platform.

| Scenario | Data outcome | Execution / coverage | Illustrative decision |
| --- | --- | --- | --- |
| Mandatory invoice amount check `TIMEOUT` | `NO_RESULT` | `TIMEOUT` | **`HOLD`** publication |
| Source manifest still unclosed | `NO_RESULT` | `INCOMPLETE_SOURCE` | **`PROVISIONAL`** or delay KPI |
| Analytics feed SKU check `TIMEOUT` | `NO_RESULT` | `TIMEOUT` | `UNKNOWN` + alert, uncertified |
| Heavy dataset quantile profiling overdue | `NO_RESULT` | `TIMEOUT` | `DEFER` / `ASYNC` diagnostic |
| Reference master unavailable | `NO_RESULT` | `UNKNOWN_REFERENCE` | `HOLD`/`PROVISIONAL` per consumer contract |
| Noncritical rule with valid exception | `NO_RESULT` | `TIMEOUT` | `CONTINUE_WITH_EXCEPTION` (time-bound + owner) |
| Queue full, task rejected | `NO_RESULT` | `REJECTED_CAPACITY` | `BACKPRESSURE` / `DEFER` |
| Critical rule `FAIL` with evidence | `FAIL` | `COMPLETED` | `QUARANTINE` / `HOLD` |
| Critical rule `PASS` on older snapshot | `STALE_RESULT` | `COMPLETE_OLD_VERSION` | Does not certify current run |
| Operator cancels run | `NO_RESULT` | `CANCELLED` | `ABORT`/`HOLD`, log reason |

### 19.1. Fail-closed does not mean data `FAIL`

When policy blocks business action absent verified checks:

~~~text
data_outcome    = UNKNOWN
exec_outcome    = TIMEOUT
publish_gate    = HOLD
incident_reason = REQUIRED_DQ_CHECK_UNVERIFIED
~~~

Never stamp `data_outcome=FAIL` unless the rule proved a data defect. Preserving this taxonomy separates **improving source data quality** from **improving validation capacity**.

### 19.2. Provisional reports must disclose conditions

A `PROVISIONAL` publication must carry:

- Source snapshot, window, and manifest-close state.
- Planned, completed, `PASS`, `FAIL`, `TIMEOUT`, skipped, and unknown counts.
- Unverified partitions and critical rules.
- Usage boundaries prohibiting sensitive decisions from provisional figures.
- Owner, investigation deadline, and approved exception reference if any.
- Publication version and subsequent `FINAL` outcome upon reprocessing.
- Restatement and consumer notification evidence.

Never let a `PROVISIONAL` result silently age into `FINAL` simply because time passed; contract-required verification or explicit sign-off is required.

## 20. Retries, backoff, circuit breakers, and fairness

Retries help only on **transient** faults when sufficient deadline budget and system headroom remain. Mass retries against an overloaded DB trigger a retry storm.

### 20.1. Retries under a shared budget

Illustrative policy:

~~~text
initial_attempts = 1
maximum_extra_attempts = 1
retryable = transient_network | temporary_lock_wait
not_retryable = data_FAIL | syntax_error | huge_full_scan
                | operator_cancel | resource_exhausted_without_change
base_backoff_ms = 100
jitter_ms = bounded_random(0,100)
deadline = original_absolute_deadline
required_cleanup = verified_before_retry
idempotency_key = run+partition+rule+policy+snapshot
~~~

Never copy 100–200 ms blindly as production defaults. Jittered backoff paired with global per-source retry budgets keeps thousands of workers from thundering awake together.

Recall the 1,100 ms example: if attempt 1 used 800 ms, only 300 ms remain. After 50 ms cleanup reserve and 100 ms backoff, attempt 2 gets at most 150 ms (or less under partition/run deadlines). When a query needs ≥ 500 ms, **skip retrying**, emit `NOT_ENOUGH_RETRY_BUDGET`, and follow gate policy.

### 20.2. Circuit breakers for persistently failing references

Continuing to hammer a master reference service returning timeouts/503s worsens outages. A circuit breaker transitions cleanly:

~~~mermaid
flowchart LR
 A["CLOSED: normal calls permitted"] --> B["OPEN: short-circuit calls during cooldown"]
 B --> C["HALF_OPEN: limited probe calls"]
 C --> A
 C --> B
~~~

While `OPEN`, emit **`UNKNOWN_REFERENCE_CIRCUIT_OPEN`** and disclose coverage gaps—never auto-`PASS`. `HALF_OPEN` lets limited monitored probes verify recovery. Error-rate thresholds, minimum sample counts, and cooldown durations belong in a **versioned, owned policy**.

### 20.3. Fair-share admission

- Per-tenant concurrency quotas and per-source rate limits.
- Priority bands for critical checks.
- Weighted fair queueing or round-robin across tenants.
- Separate pools for critical vs diagnostic workloads when necessary.
- Age-based promotion to prevent starvation.
- Explicit rejection codes with `retry-after` and remaining deadline info.
- Backpressure that avoids pushing runaway load onto OLTP systems.

Fairness never overrides deadlines: a check that waited past its SLA is still overdue even under completely fair scheduling.

## 21. Choose timeouts from observations, never guesses

Capacity-review workflow:

1. Define **SLOs** for latency, throughput, evaluation coverage, and source DB impact budget.
2. Select representative workloads spanning tenants, partition sizes, schemas, skew, and reference availability.
3. Measure in controlled environments matching hardware and load profiles.
4. Capture P50/P90/P95/P99 for **end-to-end wall time**, query execution, queue wait, and cancel cleanup.
5. Track CPU, JVM heap/GC, DB memory, connection utilization, lock waits, IOPS, temp spills, and network traffic.
6. Separate index-supported lookups, full scans, cross-table joins, remote references, and profiling queries.
7. Tune per-rule/per-partition caps and concurrency to meet run SLOs **within resource budgets**.
8. Stress-test adverse scenarios: 10× volume spikes, hot keys, lock contention, reference outages, retry storms, and worker crashes.
9. Version resource/timeout policies with owners/approvers linked in the rule catalog.
10. Re-calibrate whenever schemas, volumes, indexes, engines, or reference latencies shift.

### 21.1. Never sum stage P95s and call it total P95

Suppose staging measurements show:

| Stage | Illustrative P95 |
| --- | ---: |
| Queue wait | 120 ms |
| Connection acquisition | 80 ms |
| Lock / planning | 40 ms |
| DB execution | 500 ms |
| Fetch + validation | 60 ms |
| Persist / cleanup | 50 ms |

The **850 ms** sum is purely an illustrative budget addition, **not end-to-end P95**. The P95 of a sum diverges depending on correlation and tail shapes. Measure end-to-end histograms separately with sample sizes and scope documented.

### 21.2. Timeouts right-censor completion-latency measurements

If 5% of queries get killed at 900 ms, you have zero proof they would finish at 900 ms—only that they were **still running past cap**. Publish separately:

- `completed_latency_p95/p99` strictly over completed attempts, labeled conditional.
- `timeout_rate` grouped by resource/cause class.
- `queue_wait_p99`, `connection_wait_p99`, and `cancel_cleanup_p95`.
- Censoring metadata whenever interpreting tail latency or survival analyses.
- Stratified breakdowns by source, rule, and partition size to expose skew.
- `coverage_gap` from timeouts and count of impacted critical rules.

Never show completed-only P99 to claim “every query finishes under 900 ms” while timed-out runs were filtered out.

### 21.3. Little's Law and capacity

In steady state, Little's Law relates:

\[
L=\lambda W,
\]

where $L$ is average work items in the system, $\lambda$ completion throughput, and $W$ average residence time. This governs **long-run averages**, not per-check deadline guarantees.

With three independent workers averaging 0.5 s per check, idealized throughput nears 6 checks/s **under ideal conditions**. Whenever DB IOPS or the connection pool bottlenecks, throughput falls while latency and queue time climb. Measure capacity under load instead of dialing up threads endlessly.

## 22. Monitoring the quality of the checker itself

Every DQ dashboard needs two independent layers.

### 22.1. Observed data quality

- Known `PASS`/`FAIL` counts by rule, source, partition, and severity.
- Affected business records and issue IDs without retry inflation.
- Source manifest eligibility and reference authority snapshot IDs.
- Anomaly distributions, drift, duplicates, missingness, and timeliness.
- Rule/catalog versions, input snapshots, and as-of timestamps.
- Defect evidence—never present timeout reasons as bad-data evidence.

### 22.2. Operational health of the checker engine

| Metric | Required definition |
| --- | --- |
| `planned_check_count` | Required checks per manifest and rule applicability |
| `attempted_unique_check_count` | Planned keys with at least one attempt |
| `completed_check_count` | Keys reaching terminal `PASS` or `FAIL` |
| `execution_timeout_count` | Unique terminal `TIMEOUT` keys |
| `resource_exhausted_count` | Terminal resource-guard terminations |
| `dependency_skipped_count` | Keys unrun because parent did not `PASS` |
| `budget_skipped_count` | Keys never launched due to remaining budget |
| `queue_rejected_count` | Unique planned tasks rejected at admission |
| `evaluation_coverage` | Completed required / planned required |
| `completed_pass_rate` | `PASS / (PASS + FAIL)` with explicit denominator |
| `check_elapsed_p95/p99` | Stratified with timeout censoring policy |
| `queue_wait_p99` | Pre-worker queue wait tail |
| `cancel_cleanup_p95` | Cancel request → clean backend confirmation |
| `db_pool_active/wait` | Connection-pool saturation |
| `temp_spill_bytes` | Disk spill pressure |
| `reference_breaker_open` | Authoritative master availability |
| `stale_publication_count` | Dashboards displaying stale results |
| `replay_success_coverage` | Share of evidenced re-evaluations |

Whenever the checker fails to evaluate part of the data, **the apparent `FAIL` rate drops artificially** because defects stop being detected. Always place `coverage` right alongside pass/fail metrics.

### 22.3. Sample alerting rules

~~~text
IF critical_rule_timeout > 0
  THEN incident=BLOCKING_DQ_EVIDENCE_MISSING
       publish_gate=HOLD

IF evaluation_coverage < approved_minimum
  THEN incident=DQ_COVERAGE_DEGRADED
       metric_state=PROVISIONAL

IF db_pool_wait_p99 > configured_threshold
  THEN incident=RESOURCE_SATURATION
       action=REDUCE_ADMISSION_AND_REVIEW

IF reference_circuit_open
  THEN incident=REFERENCE_UNAVAILABLE
       reference_result=UNKNOWN
~~~

Thresholds require versions, owners, windows, and source/tenant scopes. Diagnostic rules need not block everything, yet skipping a critical rule must never hide behind many green subsidiary rules.

## 23. Runbook when checks run overdue

| Step | Action | Evidence / outcome |
| --- | --- | --- |
| **1. Confirm** | Verify run, partition, rule, policy version, and snapshot | Exact planned evaluation key |
| **2. Classify** | Separate `TIMEOUT`, lock wait, capacity reject, resource exhausted, reference outage | Execution reason code |
| **3. Inspect budgets** | Check remaining queue, connection, statement, partition, and run budgets | Monotonic timing breakdown |
| **4. Protect system** | Shed further jobs/retries, hold bounded admission, halt runaways | Resource saturation stabilized |
| **5. Clean up** | Cancel query, `ROLLBACK`, verify DB backend and connection safety | Cancellation ACK, clean pool release |
| **6. Preserve outcomes** | Write terminal `NO_RESULT` and data coverage gap | Evaluation ledger updated |
| **7. Update dependencies** | Mark dependent children `SKIPPED` without inflating `FAIL`s | Consistent DAG state |
| **8. Decide gate** | Enforce `HOLD`, `PROVISIONAL`, defer, or approved exception | Business/control owner sign-off |
| **9. Root cause** | Analyze plans, skew, locks, RAM/temp, pool, network, reference health | Observability artifacts |
| **10. Remediate** | Add index/partition, tune SQL, throttle concurrency, patch code | Change ID + replay plan |
| **11. Re-evaluate** | Run against versioned snapshot/policy without overwriting history | New evaluation generation |
| **12. Reconcile** | Verify planned keys vs terminal outcomes and downstream state | Restatement / consumer ACK |
| **13. Harden** | Add golden timeout tests, canary thresholds, resource alerts | CI / SLO checks |
| **14. Close** | Confirm target coverage/gate state and owner residual-risk sign-off | Closure evidence |

### 23.1. A `TIMEOUT` cannot be erased by yesterday's `PASS`

Suppose `P03/CUSTOMER_REFERENCE` hits `TIMEOUT` in today's run after passing yesterday. You may **reference** the prior result under an explicit caching policy recording `snapshot/reference valid time` and TTL, yet you must not silently convert today's `TIMEOUT` into `FINAL PASS` when policy mandates checking the new snapshot.

If last-known-good fallback is authorized, publish **data age, source/reference versions, risk approval, expiry, and label `STALE_PROVISIONAL`**. Critical financial/regulatory reconciliations forbid such fallbacks outright.

### 23.2. When a DB query keeps running after client cancel

- Locate the backend via safely recorded **query tag / `application_name` / run ID**.
- Inspect `pg_stat_activity` under authorized privileges to confirm whether the backend is active or cancelled.
- Any cancellation/termination must follow **DBA/on-call procedures** to avoid killing legitimate business traffic.
- Evict/close connections of unknown state and roll back open aborted transactions.
- Track cancel latency, temp space, locks, and pool slots.
- Never launch an overlapping replay on the same logical key until prior cleanup completes.
- Preserve traces and incident evidence to fix why cancellation stalled.

## 24. Common mistakes with limits and timeouts

| Mistake | Why it is wrong | Prevention |
| --- | --- | --- |
| `TIMEOUT` = data `FAIL` | Validator never finished checking | Separate execution and data outcomes |
| `TIMEOUT` = `PASS` to suppress alerts | Creates fake green KPIs | Publish coverage + `UNKNOWN` + gates |
| Resetting deadlines per retry | Blows run SLA | Enforce monotonic absolute deadlines |
| `Future.get` timeout implies DB stopped | Backend query can keep burning resources | Server caps / cancel ACK / cleanup |
| Raising `work_mem` cluster-wide | Memory multiplies by nodes/workers/sessions | Review query costs and concurrency |
| Treating `temp_file_limit` as a RAM cap | Caps only eligible temp files | Monitor process/DB memory separately |
| Replacing `statement_timeout` with `lock_timeout` | Lock wait ≠ execution duration | Combine distinct targeted guards |
| Dropping unreturned checks from denominator | Masks missing coverage | Anchor denominator on planned universe |
| Average completed latency excludes timeouts | Right-censors tail latency | Publish timeout rates and censored counts |
| Retrying identical giant full scan repeatedly | Adds load and still times out | Optimize/partition/reschedule instead |
| Sampling and claiming “100% validated” | Entire population wasn't inspected | Disclose sample contract and bounds |
| Counting raw retry rows as rule checks | Inflates counts and corrupts KPIs | Key uniquely per planned evaluation |
| Scaling workers without checking IOPS | Contention and spills worsen | Load-test to find real bottlenecks |
| Uniform budget across all rules | Costs and criticality differ widely | Tier limits per rule class |
| Silently dropping children when parent times out | Creates blind spots in coverage | Emit `NOT_EVALUATED_DEPENDENCY` |
| Marking children `FAIL` on parent `FAIL` | Double-counts defects without evidence | Enforce dependency policy cleanly |
| Reporting only `86.67%` | Hides the 6 unverified checks | Pair `26/30` with `30/36` coverage |
| Treating DB timeout as full queue deadline | Fast SQL can still miss 20-min SLAs | Track end-to-end scheduler deadlines |
| Skipping rollback after timeout | Returns aborted tx connections to pool | Roll back and evict uncertain sockets |
| Letting diagnostic timeouts fail core operations | Disproportionate business disruption | Align gates to rule severity |
| Letting financial-critical timeouts proceed unheld | Leaves high-impact risk unchecked | Enforce `HOLD` per approved policy |
| Changing timeouts without versioning policies | Distorts historical KPI/coverage trends | Version budget policies |
| Validating historical runs against live current reference | Temporal as-of mismatch | Pin snapshots and effective time |
| Ignoring DQ worker resource usage | DQ starves transactional apps | Isolate resources and enforce quotas |
| Claiming missing records before checking manifest | Source may still be open | Check manifest/watermark readiness first |

### 24.1. Three questions whenever reading a quality metric

1. **How many checks were supposed to run?** (Is the planned denominator grounded in the manifest and rule policy?)
2. **How many truly completed, and how many ran overdue?** (Are coverage, timeouts, and dependency skips visible?)
3. **Where evidence is missing, who holds authority over the gate?** (Do `HOLD`/`PROVISIONAL`/defer/exception states carry an owner, reason, version, and expiry?)

A dashboard answering those three questions is **far more trustworthy** than one showing only a single `PASS` percentage.

## 25. Independent Exercise: 8 partitions, 3 required rules, and two workers

Source `PAYMENT_ORDERS` has eight partitions `Q01`–`Q08`, each expecting **1,000 logical orders** per a closed source manifest. A DQ run applies three rules across all partitions:

- `EXPECTED_COUNT`: reconcile logical record count against manifest.
- `CUSTOMER_ID_NONBLANK`: required `customer_id` is neither NULL nor blank.
- `CUSTOMER_REFERENCE`: validate `customer_id` against authoritative snapshot, executed only when partition `NONBLANK` is **`PASS`** under this example's policy.

Illustrative budgets:

~~~text
run_deadline              = 10_000 ms
partition_budget          = 1_900 ms
active_workers            = 2
pending_queue_capacity    = 4
cleanup_reserve           = 50 ms

EXPECTED_COUNT_timeout    = 300 ms
CUSTOMER_ID_timeout       = 800 ms
CUSTOMER_REFERENCE_timeout= 1_200 ms
~~~

Simulated elapsed times for completed checks: `COUNT = 100 ms`, `NONBLANK = 300 ms`, `REFERENCE = 500 ms`. `TIMEOUT` consumes the full cap of that rule; `SKIPPED` takes `elapsed = 0 ms`. These are **fixed exercise figures**, not live DB benchmarks.

### 25.1. Outcome matrix

| Partition | `EXPECTED_COUNT` | `CUSTOMER_ID_NONBLANK` | `CUSTOMER_REFERENCE` | Evidence |
| --- | --- | --- | --- | --- |
| `Q01` | PASS | PASS | PASS | All satisfy contract |
| **`Q02`** | PASS | **`FAIL`** | **`NOT_EVALUATED_DEPENDENCY`** | 10 blank IDs |
| **`Q03`** | **`FAIL`** | PASS | PASS | 998 instead of 1,000 records |
| **`Q04`** | PASS | PASS | **`TIMEOUT`** | Reference ran full 1,200 ms |
| **`Q05`** | PASS | **`TIMEOUT`** | **`NOT_EVALUATED_DEPENDENCY`** | Insufficient nonblank results |
| **`Q06`** | PASS | PASS | **`FAIL`** | 2 Customer IDs absent from reference |
| **`Q07`** | **`FAIL`** | PASS | PASS | 1,010 instead of 1,000 records |
| `Q08` | PASS | PASS | PASS | All satisfy contract |

### 25.2. Questions: metrics and semantics

1. How many partitions and **planned required checks** exist in total?
2. For `EXPECTED_COUNT`, count `PASS`, `FAIL`, and `TIMEOUT`.
3. For `NONBLANK`, count `PASS`, `FAIL`, and `TIMEOUT`.
4. For `REFERENCE`, count `PASS`, `FAIL`, `TIMEOUT`, and `SKIPPED`.
5. Compute total `PASS`, `FAIL`, `TIMEOUT`, and `NOT_EVALUATED_DEPENDENCY`.
6. How many checks produced data outcome `PASS` or `FAIL`? Compute evaluation coverage.
7. Compute the `PASS` rate **among completed checks**.
8. Compute known `PASS` share **of the entire planned population**.
9. Compute known `FAIL` share across planned checks.
10. How many checks remain unverified?
11. Determine the lower and upper bounds on the resolved `PASS` share once all checks are evaluated under unchanged applicability.
12. Compute completion coverage specifically for `CUSTOMER_REFERENCE`.
13. Among completed reference checks, what is the `PASS` rate?
14. Why must you not call that ratio “reference quality across all 8 partitions”?
15. How many partitions definitely satisfied all three required rules?
16. `Q03` missed two records; should `Q03`'s passing `NONBLANK` and `REFERENCE` checks be flipped to `FAIL`?
17. Why is `Q02` `REFERENCE` not counted as a second data `FAIL`?
18. Why is `Q05` `REFERENCE` not `PASS`?
19. If critical publish policy requires all 24 required checks to `PASS`, can this run be certified?
20. If a report prints only `16 PASS out of 20 completed checks`, what extra context must accompany it?

### 25.3. Questions: time budgets and resources

21. Compute total simulated elapsed time for all eight `EXPECTED_COUNT` checks.
22. Compute total elapsed time for all eight `NONBLANK` checks.
23. Compute total elapsed time for attempted `REFERENCE` checks.
24. Compute total elapsed time across all attempted checks.
25. With two workers, what is the idealized work-only lower bound? Does it guarantee wall-clock runtime matches that bound?
26. How many checks were attempted, and how many never executed?
27. `CUSTOMER_REFERENCE` has cap 1,200 ms, yet the partition has only 500 ms left before deadline with a 50 ms cleanup reserve; what is the maximum available execution allowance?
28. If the reference query needs at least 600 ms to succeed under these conditions, launch or skip?
29. A check has an 800 ms per-rule timeout, waits 700 ms in queue, and runs SQL for 200 ms. Under a contract requiring ≤ 800 ms from admission, is it on time?
30. Does `Future.get(800ms)` timing out guarantee PostgreSQL stopped the query?
31. Why does `lock_timeout=200ms` not replace `statement_timeout=900ms`?
32. Raising `work_mem` from 16 MB → 128 MB per session while scaling workers from 2 → 20 risks OOM—why?
33. If two delivery retries on the same rule/snapshot yield two `PASS` rows, should planned and completed counts rise to 25?
34. If the reference service returns HTTP 503 and its circuit breaker is `OPEN`, how should `Q04`'s outcome be recorded?
35. If `Q04` passed yesterday, can yesterday's `PASS` certify today when today hits `TIMEOUT`?

### 25.4. Questions: design and operations

36. Draft PostgreSQL SQL computing completed, `PASS`, `FAIL`, `TIMEOUT`, and coverage from an evaluation ledger.
37. Write the SQL predicate detecting required planned checks completely missing an evaluation row.
38. Design a retry policy with max attempts, jitter, and deadline inheritance.
39. Name at least 12 metadata fields needed to audit a timeout.
40. List the transaction cleanup steps upon a PostgreSQL statement timeout.
41. Contrast `check_wall_elapsed_ms` with `db_statement_ms`.
42. Why is raising timeout from 900 ms to 9,000 ms not always a fix?
43. When is sampling appropriate, and which KPI labels/metadata must change?
44. Design health metrics for **the DQ checker engine itself**.
45. Sketch an operational runbook when reference checks repeatedly time out while business data correctness remains unknown.
46. Contrast when to `HOLD`, when `PROVISIONAL` is permissible, and when to `DEFER`.
47. Which golden tests cover positive/negative cases for timeouts and cancellation?
48. If a client times out while the DB backend keeps running, who responds, what gets inspected, and what evidence is gathered?
49. Can a 10-second run SLO be declared satisfied solely because total attempted elapsed time is 7,400 ms?
50. Draft a clear user-facing dashboard summary for `16 PASS / 4 FAIL / 2 TIMEOUT / 2 SKIPPED`.

## 26. Answers and Detailed Explanations

### 26.1. Numerators, denominators, and logical outcomes

**Question 1.** 8 partitions × 3 required rules each:

\[
8\times 3=\boxed{24\ \text{planned checks}}.
\]

**Question 2.** `EXPECTED_COUNT`: **6 `PASS`, 2 `FAIL`** (`Q03`, `Q07`), zero `TIMEOUT`.

**Question 3.** `NONBLANK`: **6 `PASS`, 1 `FAIL`** (`Q02`), **1 `TIMEOUT`** (`Q05`).

**Question 4.** `REFERENCE`: **4 `PASS`** (`Q01`, `Q03`, `Q07`, `Q08`), **1 `FAIL`** (`Q06`), **1 `TIMEOUT`** (`Q04`), **2 `NOT_EVALUATED_DEPENDENCY`** (`Q02`, `Q05`).

**Question 5.** Totals:

~~~text
PASS    = 6+6+4 = 16
FAIL    = 2+1+1 =  4
TIMEOUT = 0+1+1 =  2
SKIPPED = 0+0+2 =  2
TOTAL   = 24
~~~

**Question 6.** Completed = `PASS + FAIL` = **20**; coverage:

\[
\frac{20}{24}=\boxed{83.33\%}.
\]

**Question 7.** Pass rate **among completed**:

\[
\frac{16}{20}=\boxed{80\%}.
\]

**Question 8.** Known `PASS` share **of planned**:

\[
\frac{16}{24}=\boxed{66.67\%}.
\]

**Question 9.** Known `FAIL` share:

\[
\frac{4}{24}=\boxed{16.67\%}.
\]

**Question 10.** Unverified required checks = 2 `TIMEOUT` + 2 `SKIPPED` = **4**; never count them as `PASS` or data `FAIL`.

**Question 11.** Logical bounds once the four unknowns are resolved:

\[
\frac{16}{24}
\leq \mathrm{ResolvedPassShare}
\leq \frac{20}{24},
\]

meaning **66.67% to 83.33%**. Not a statistical confidence interval.

**Question 12.** Reference completed = 4 `PASS` + 1 `FAIL` = 5 out of 8 planned:

\[
\frac{5}{8}=\boxed{62.5\%}.
\]

**Question 13.** Reference `PASS` among completed:

\[
\frac{4}{5}=\boxed{80\%}.
\]

**Question 14.** Three of eight reference checks did not finish (`Q02`, `Q04`, `Q05`). `4/5` describes only the five finished checks, not all eight planned partitions—never present a completed-only ratio as full-period quality.

**Question 15.** Only **`Q01` and `Q08`** passed all three rules. `Q03` and `Q07`, despite passing reference and nonblank, **failed count**, so neither partition is fully certified.

**Question 16.** No. `Q03`'s `EXPECTED_COUNT FAIL` flags missing expected records; `NONBLANK` and `REFERENCE` can still `PASS` over the **observed/eligible records inspected**. However, an end-to-end expected-population KPI cannot claim completeness; disclose scope and denominators separately.

**Question 17.** `Q02` failed `NONBLANK` due to blank IDs, so `REFERENCE` **never executed** per the dependency contract. Never invent a second unverified data failure.

**Question 18.** `Q05` timed out on `NONBLANK`, leaving input validity unknown. `REFERENCE` never ran, giving zero evidence for `PASS`.

**Question 19.** No. Four confirmed `FAIL`s and four unverified checks remain; a critical gate requiring all rules to pass routes to `HOLD` or `QUARANTINE`, never `PASS`.

**Question 20.** Publish **20 completed / 24 planned = 83.33% coverage**, 2 `TIMEOUT`s, 2 `SKIPPED`, 4 known `FAIL`s, input snapshot, rule policy, partition scope, and risk/gate status. Label it **80% `PASS` among completed checks**, never “80% of all period data is valid”.

### 26.2. Budgets, resources, and cancellation

**Question 21.** All eight `EXPECTED_COUNT` checks took 100 ms each, including both completed data `FAIL`s:

\[
8\times 100=\boxed{800\ \mathrm{ms}}.
\]

**Question 22.** `NONBLANK` has seven completed checks at 300 ms plus one `TIMEOUT` at 800 ms:

\[
7\times 300+800=\boxed{2,900\ \mathrm{ms}}.
\]

**Question 23.** `REFERENCE` has five completed (4 `PASS` + 1 `FAIL`) at 500 ms each, one `TIMEOUT` at 1,200 ms, and two skips at 0 ms:

\[
5\times 500+1,200=\boxed{3,700\ \mathrm{ms}}.
\]

**Question 24.** Total simulated attempt time:

\[
800+2,900+3,700=\boxed{7,400\ \mathrm{ms}}.
\]

This is summed **attempt elapsed** time, not exact CPU-seconds or run wall-clock time.

**Question 25.** Idealized two-worker lower bound:

\[
7,400/2=\boxed{3,700\ \mathrm{ms}}.
\]

It cannot guarantee 3,700 ms wall time due to parent dependencies (`REFERENCE` waits on `NONBLANK`), queueing, locks, DB contention, result delivery, and cleanup. Nor does summing under 10 seconds prove the run always meets its 10-second wall deadline.

**Question 26.** Attempted checks = `8 count + 8 nonblank + 6 reference = 22`; **2 never ran** due to dependencies. Both skipped checks must carry terminal `NOT_EVALUATED` reasons in the ledger.

**Question 27.** $\min(1,200\text{ ms rule cap}, 500\text{ ms remaining partition}) - 50\text{ ms cleanup} = \mathbf{450\text{ ms}}$ maximum execution allowance (or even less if run deadline is nearer).

**Question 28.** Skip launching a query needing at least 600 ms when only 450 ms remain. Emit **`NOT_EVALUATED_BUDGET`** (or policy-defined deferred state), keep the planned key, and enforce `HOLD`/`PROVISIONAL`.

**Question 29.** Not on time. `700 ms queue + 200 ms query = 900 ms` from admission, breaching the 800 ms deadline. The SQL ran fast, yet the **end-to-end check missed SLA**.

**Question 30.** No. `Future.get` bounds caller waiting; `cancel(true)` sends a cooperative interrupt. PostgreSQL backends can keep running unless governed by `statement_timeout`, cancellation, rollback, and clean-backend checks.

**Question 31.** `lock_timeout` limits only **waiting on locks**, whereas `statement_timeout` caps server statement runtime. A lock-free scan can still monopolize CPU/I/O; combine distinct guards.

**Question 32.** `work_mem` applies per sort/hash operator and multiplies across plan nodes, parallel workers, and sessions. Raising 16 → 128 MB alongside 10× worker concurrency scales worst-case RAM sharply, risking spills, OOM, and contention. It is never a DB-wide memory ceiling.

**Question 33.** No. The planned key remains one `(rule, entity, version)`; retries are separate **attempts**. Maintain an idempotent terminal evaluation state so duplicate attempts never inflate planned or completed counts.

**Question 34.** Record **`UNKNOWN_REFERENCE_CIRCUIT_OPEN`** (or an equivalent non-evaluated reason in the taxonomy)—never data `FAIL` or `PASS`. Circuit breakers protect reference health while disclosing coverage gaps.

**Question 35.** No, unless an approved last-known-good cache policy permits it with **snapshot equivalence, TTL, as-of timestamp, and `STALE`/`PROVISIONAL` labeling**. Critical checks demanding fresh validation must **`HOLD`** when today times out.

### 26.3. SQL, auditing, and operations

**Question 36.** SQL over an evaluation ledger storing one terminal row per planned key:

~~~sql
WITH outcomes AS (
  SELECT
    COUNT(*) AS planned_n,
    COUNT(*) FILTER (
      WHERE status IN ('PASS','FAIL')
    ) AS completed_n,
    COUNT(*) FILTER (WHERE status='PASS') AS pass_n,
    COUNT(*) FILTER (WHERE status='FAIL') AS fail_n,
    COUNT(*) FILTER (WHERE status='TIMEOUT') AS timeout_n
  FROM evaluation_ledger
)
SELECT
  planned_n,completed_n,pass_n,fail_n,timeout_n,
  ROUND(
    100.0*completed_n/NULLIF(planned_n,0),2
  ) AS coverage_pct
FROM outcomes;
~~~

**Critical note:** this works only when the ledger holds **one row for every planned required key**, including `SKIPPED`/`NOT_STARTED`. If the ledger stores only attempted rows, anchor on `planned_check_manifest LEFT JOIN terminal_evaluations` (as in Question 37) to protect the denominator.

**Question 37.** SQL using the planned universe and `LEFT JOIN`:

~~~sql
SELECT
  p.run_id,p.partition_id,p.rule_id
FROM planned_checks AS p
LEFT JOIN evaluation_ledger AS e
  ON e.run_id=p.run_id
 AND e.partition_id=p.partition_id
 AND e.rule_id=p.rule_id
 AND e.rule_policy_version=p.rule_policy_version
WHERE e.run_id IS NULL;
~~~

Tables follow the exercise's illustrative schema. When retries occur, `evaluation_ledger` must be deduplicated to **terminal outcomes per key/version** (or filtered to the active terminal generation).

**Question 38.** Example policy: max **1 initial + 1 retry**, retry only transient network/lock faults, randomized jittered backoff, preserve original absolute deadline and partition/run budgets, confirm backend cancellation/cleanup first, and key idempotency on `(run, partition, rule, policy, snapshot)`. Never immediately retry identical giant full scans or resource-exhausted queries unchanged.

**Question 39.** At least 12 fields: `run_id, tenant_id, partition_id, rule_id, rule_policy_version, input_snapshot_id, source_manifest_id, reference_snapshot_id, check_id, attempt_id, attempt_number, scheduled_at, started_at, finished_at, queue_wait_ms, connection_wait_ms, lock_wait_ms, db_elapsed_ms, effective_timeout_ms, remaining_run_budget_ms, execution_status, data_outcome, reason_code, sqlstate, query_tag, worker_id, cancel_requested_at, backend_cancel_confirmed_at, resource_usage, gate_decision, owner`.

**Question 40.** On statement timeout: log reason/outcome, issue cancel if needed, **`ROLLBACK`** the aborted transaction, evict/close connections of uncertain cleanliness, verify backend exit, release concurrency slots, and measure cleanup latency. Retry only within policy and remaining budget.

**Question 41.** `check_wall_elapsed_ms` spans admission through terminal persistence (including queue, pool acquire, SQL, fetch, and cleanup); `db_statement_ms` measures SQL execution inside the server. A check can fail wall SLA via queue delays even when SQL executes quickly.

**Question 42.** Poor scan plans, lock waits, temp spills, OOMs, and overload still persist; raising timeouts prolongs resource hogging and worsens OLTP impact. Check `EXPLAIN` plans, indexes, skew, locks, CPU/I/O, concurrency, sampling options, and risk/SLOs before raising limits.

**Question 43.** Sampling works for profiling or trend alerts when contracts permit estimates; publish `sample_size`, sampling frame, selection method, estimator, and uncertainty labeled **`estimated`**. Never call sampled output “full validated / exact pass rate”.

**Question 44.** Track `planned/attempted/completed`, timeout rate, dependency skips, resource exhausted, evaluation coverage, queue wait P99, cancel cleanup P95, DB pool saturation, temp spill, last successful reference snapshot, stale publications, and alert-delivery ACKs.

**Question 45.** Check master health and source closure, throttle lookup rates, trip the circuit breaker per policy, mark reference checks `UNKNOWN` (never data `FAIL`), `HOLD`/`PROVISIONAL` impacted consumers, switch to approved caches/batching/incremental lookups, capture traces, and re-run on recovery with new generation/audits.

**Question 46.** **`HOLD`:** critical monetary, invoice, or sensitive controls lacking verification. **`PROVISIONAL`:** non-critical analytics where policy allows and dashboards display coverage. **`DEFER`:** heavy non-blocking quantile/diagnostic profiling with an assigned owner and SLA. All transitions follow approved policy.

**Question 47.** Golden tests: `PASS`/`FAIL` below timeout; slow task hitting deadline; full queue rejection; parent `FAIL`/`TIMEOUT` skipping child; mock non-interruptible JDBC cancel; aborted transaction rollback; open reference circuit breaker; resource exhaustion; retries leaving terminal counts invariant; run deadline vs cleanup reserve; stale snapshot non-certification.

**Question 48.** On-call engineer/DBA and runner owner trace query tags, backend PIDs, pool connections, `pg_stat_activity`, cancel/rollback status, locks, and temp files; gather `source/run/rule` IDs, SQLSTATE, timestamps, backend logs, and resource metrics; terminate safely without harming OLTP or launching overlapping replays before cleanup completes.

**Question 49.** No. Total attempted elapsed time **7,400 ms** omits queue wait, network hops, dependency serialization, persistence/cleanup, and contention. Even with two workers, real wall time depends on scheduling order and shared bottlenecks; verify actual scheduler run time, source closure, and publication.

**Question 50.** Sample message:

> Period `Q01–Q08`, policy `v1`, source manifest `CLOSED`: **24 required checks; 20 completed (83.33% coverage)**. Among completed checks: **16 `PASS` (80%), 4 `FAIL`**. Remaining unverified: **2 `TIMEOUT` and 2 dependency-skipped checks**. Period quality **cannot be certified `PASS`**; status is **`HOLD`/`PROVISIONAL` per contract**, assigned to the owner for investigation and a new evaluation generation upon re-check.

Never drop the four unverified checks from the denominator or use a prettier conditional `PASS` rate to pretend timeouts were resolved.

## 27. Resource-budget and overdue-handling contract template

Performance budgets should live as versioned **metadata with explicit owners and measurement sources**, not buried constants in code.

### 27.1. Illustrative YAML policy

~~~yaml
policy_id: DQ_CHECK_EXECUTION_BUDGET
policy_version: "1.0.0"
service: DATA_QUALITY
scope:
  tenant: T1
  source: PAYMENT_ORDERS
  business_window: daily
  priority: HIGH
  source_manifest_required_closed: true

evaluation:
  entity_grain: "tenant + partition + rule + run"
  required_rules:
    - EXPECTED_COUNT
    - CUSTOMER_ID_NONBLANK
    - CUSTOMER_REFERENCE
  dependency:
    CUSTOMER_REFERENCE:
      - CUSTOMER_ID_NONBLANK

deadlines:
  run_wall_ms: 9000
  partition_wall_ms: 1800
  cleanup_reserve_ms: 50
  rule_server_ms:
    EXPECTED_COUNT: 250
    CUSTOMER_ID_NONBLANK: 700
    CUSTOMER_REFERENCE: 1100
  lock_wait_ms: 200

resources:
  max_active_workers: 3
  max_active_database_queries: 3
  max_pending_checks: 6
  postgres_work_mem_mb: 16
  postgres_temp_file_limit_mb: 128
  connection_pool_acquire_deadline_required: true

retry:
  max_attempts: 2
  allowed_error_classes:
    - TRANSIENT_NETWORK
    - TRANSIENT_LOCK_WAIT
  backoff_base_ms: 100
  jitter_max_ms: 100
  inherit_original_deadline: true
  require_cancel_cleanup_confirmation: true

outcome_policy:
  pass_fail_only_if_evaluated: true
  timeout_as_data_failure: false
  dependency_not_pass: NOT_EVALUATED_DEPENDENCY
  budget_exhausted: NOT_EVALUATED_BUDGET
  reference_unavailable: UNKNOWN_REFERENCE
  critical_unverified_gate: HOLD
  noncritical_unverified_gate: PROVISIONAL
  retry_or_replay_requires_new_attempt_audit: true

governance:
  business_owner: DataQualityOwner
  rule_owner: DQEngineering
  resource_owner: DatabasePlatformOwner
  monitoring_owner: DQOnCall
  approval_state: EXAMPLE_NOT_APPROVED
~~~

**All numbers above are purely illustrative and unapproved for live environments.** Pair with deployment configs, rollback/versioning, and formal approvals. Whenever DBAs tighten DB memory or connection quotas, scheduler budgets must tighten accordingly.

### 27.2. Budget change proposal workflow

A change request should document:

| Metadata | Example |
| --- | --- |
| `change_id` | `DQ-BUDGET-REF-20261209-01` |
| Rule / source / tenant | `CUSTOMER_REFERENCE`, `T1` |
| Current cap | 1,100 ms |
| Proposed cap | 1,500 ms (pending approval) |
| Evidence | Censored P95/P99, DB wait events, query plans |
| Root-cause hypothesis | Skew, missing index, reference throttling |
| Impact | Run delay, memory/CPU, coverage, OLTP load |
| Alternatives | Partitioning, batched lookup, index, throttle concurrency |
| Acceptance criteria | Coverage/latency/DB health, zero critical regressions |
| Test plan | Golden + load + cancellation + rollback tests |
| Owners / approvers | DQ owner, DBA/platform owner, business risk owner |
| Effective window | Policy version, effective date, rollout scope |
| Historical data | Preserve all prior terminal outcomes untouched |
| Rollback trigger | Pool wait, temp spill, or OLTP latency thresholds |

**Never raise timeouts simply because quality scores look down**: inspect metric coverage, source/reference health, and query bottlenecks first. Measure shared-system impact alongside completion rates whenever raising caps.

## 28. Pre-, during-, and post-check checklists

### 28.1. Before running

- [ ] Verify source manifest, closure/watermarks, and per-partition expected keys.
- [ ] Pin rule applicability, dependency DAG, grain, and policy version.
- [ ] Classify rules in the catalog as critical, important, or diagnostic.
- [ ] Enforce **run deadlines**, **partition deadlines**, and non-resetting **per-rule timeouts**.
- [ ] Reserve headroom for cancellation, rollback, and persistence.
- [ ] Review query and resource limits with the DBA/platform owner.
- [ ] Configure dedicated/bounded pools, max active queries, and bounded queues.
- [ ] Enforce pool acquisition timeouts and explicit queue-rejection handling.
- [ ] Use read-only transactions where appropriate; never run ad-hoc probes against prod DBs.
- [ ] Verify indexes/partitioning alongside cardinality and skew profiles.
- [ ] Pin authoritative references by valid-time snapshots.
- [ ] Specify semantics for `NULL`, unknown, non-applicable, and missing inputs.
- [ ] Enforce idempotency keys across attempts, re-evaluations, and data corrections.
- [ ] Define `HOLD`/`PROVISIONAL`/defer gates per severity tier.
- [ ] Assign owners, SLAs, escalation paths, approvals, and policy versioning.
- [ ] Maintain golden tests covering timeouts, resource exhaustion, full queues, skipped children, and cancels.

### 28.2. During execution

- [ ] Persist the **planned check ledger** upfront before execution finishes.
- [ ] Keep executors and queues strictly bounded—never spawn unbounded threads.
- [ ] Measure queue wait, pool wait, DB statement, and end-to-end elapsed time separately.
- [ ] Propagate remaining deadlines across hops without resetting at start of execution/retry.
- [ ] Apply server-side timeouts prior to queries, never `Future` timeouts alone.
- [ ] Verify remaining budget and cleanup reserve before launching or retrying.
- [ ] Propagate parent `FAIL`/`TIMEOUT` cleanly into child `NOT_EVALUATED` statuses.
- [ ] Never coerce `TIMEOUT`/`ERROR`/`UNKNOWN` into `PASS` or data `FAIL`.
- [ ] Pair client cancellation with server-side cleanup and transaction rollbacks.
- [ ] Evict/close DB connections of uncertain health rather than pooling them.
- [ ] Emit resource, queue, and lock telemetry with low-cardinality safe tags.
- [ ] Keep retries jittered, attempt-capped, globally bounded, and deadline-aware.
- [ ] Monitor circuit breakers and authoritative reference health.
- [ ] Route critical timeouts immediately to `HOLD` and alerts per policy.
- [ ] Never discard raw records, manifests, or correction evidence merely for speed.
- [ ] Ensure retries never emit duplicate terminal evaluation outcomes.

### 28.3. Post-run and at publication

- [ ] Reconcile **planned vs terminal** outcomes by key set, not raw counts.
- [ ] Report full counts for `PASS`, `FAIL`, `TIMEOUT`, `CANCELLED`, `RESOURCE_EXHAUSTED`, and `SKIPPED`.
- [ ] Confirm terminal records match pinned input/reference snapshots and policy versions.
- [ ] Publish **numerator, denominator, evaluation coverage, and conditional pass rate**.
- [ ] Emit `N/A` when denominator is 0 rather than fabricating 0% or 100%.
- [ ] Publish rule-specific coverage, especially for critical and reference rules.
- [ ] Keep dashboards from treating stale/last-known-good results as `FINAL` unapproved.
- [ ] Classify timeouts across queue, DB, lock, network, reference, and resource causes.
- [ ] Document sample sizes and timeout censoring alongside P95/P99 latencies.
- [ ] Confirm monitoring shows zero orphaned ghost queries, transactions, or locks.
- [ ] Assign a new version/generation to re-evaluations while preserving attempt history.
- [ ] Issue publication generations and consumer notifications whenever restatements occur.
- [ ] Verify downstream systems consumed restatements where required.
- [ ] Track incident owners, actions, due dates, and root-cause analyses.
- [ ] Validate fixes with load/canary benchmarks rather than one lucky run.
- [ ] Confirm new budget policies do not degrade OLTP or authoritative reference services.
- [ ] Gate releases strictly on evidenced checks rather than dashboard color aesthetics.
- [ ] Convert investigated timeouts into permanent regression tests.

### 28.4. Six quick verification questions

Before trusting any DQ score, ask:

1. Is the planned check population anchored in a closed manifest and rule policy?
2. How many checks **actually finished**, vs merely attempted?
3. Are remaining checks clearly classified as timeout, dependency skip, unknown reference, or non-applicable?
4. Does the reported deadline cover queue wait, check execution, partition, or run, measured accurately?
5. On timeout, were DB and worker resources cleaned up, and who owns remediation?
6. Is this safe to publish `FINAL`, or must it hold as `HOLD`/`PROVISIONAL` with an owner and re-evaluation path?

## 29. Summary: safety bounds must pair with honest coverage disclosure

- **Timeouts represent missing execution outcomes**, not record quality verdicts. Keep evidenced `FAIL`s distinct from `TIMEOUT`, `RESOURCE_EXHAUSTED`, and `UNKNOWN`.
- **End-to-end deadlines** span queueing, connection acquire, SQL, fetch, cleanup, and outcome persistence; `statement_timeout` protects only the DB execution slice.
- **Layered limits** across runs, partitions, rules, and cleanup reserves stop one check from starving the rest.
- **Concurrency, queues, CPU, RAM, temp disk, locks, and pools** all need budgets; scaling workers or timeouts blindly can degrade overall throughput.
- **One planned evaluation key** takes exactly one terminal outcome per generation; retries must never inflate planned or completed denominators.
- **Dependency skips** carry explicit reasons and never multiply into phantom `FAIL`s or fake `PASS`es.
- The demo features **12 partitions × 3 rules = 36 planned checks**, yielding **26 `PASS`, 4 `FAIL`, 4 `TIMEOUT`, and 2 `NOT_EVALUATED_DEPENDENCY`**.
- **Evaluation coverage = 30/36 = 83.33%**, **conditional pass rate = 26/30 = 86.67%**, and known pass share of plan is only **26/36 = 72.22%**.
- Logical bounds on resolved pass share span **72.22%–88.89%** within the fixture's fixed assumptions—not a statistical confidence interval.
- **PostgreSQL** provides `statement_timeout`, `lock_timeout`, `temp_file_limit`, and transaction cleanup; **Java 17** provides bounded executors, monotonic deadlines, and cooperative cancellation. Neither layer replaces the other.
- **`Future` timeouts do not prove server SQL stopped**; monitor cancellations, rollbacks, pool hygiene, and ghost queries.
- **Retry only transient faults** with remaining budget, idempotency, jitter, and circuit breakers so retries never worsen overloads.
- **Calibrate caps from stratified benchmarks** reporting timeout censoring rather than completed-only averages or P99s.
- **Fail-closed** on critical checks enforces a policy-owned publish gate (`HOLD`), not a fabricated data `FAIL`.
- **Sampling, incremental checks, and async profiling** cut load only when semantics and metadata shift transparently—never declare “all records PASS” when slices went unverified.
- **Whenever evidence is incomplete**, hold data cleanly in `HOLD`, `PROVISIONAL`, or `UNKNOWN`, then re-evaluate with versioning and restate transparently.

**Most important question:** *“When a check is aborted for time or resource limits, does our system protect underlying data stores, track exactly which checks stayed unverified, refuse to guess `PASS` or `FAIL` without proof, and hold an owner accountable to recover, verify, and republish cleanly?”* Only when the answer is yes is a **`DATA_QUALITY`** check suite both **fast enough to scale** and **honest enough to trust for decisions**.
