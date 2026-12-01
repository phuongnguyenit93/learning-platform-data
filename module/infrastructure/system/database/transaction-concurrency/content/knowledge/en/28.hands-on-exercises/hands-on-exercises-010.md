# Writing an Evidence Report on Correctness, Performance, and Limitations

## Purpose of the Report

When evaluating a concurrency design, saying "the tests passed" or "the benchmark was fast" is not enough for someone to decide whether the design is ready for production. An engineering report must show **what was verified, under what conditions it was verified, what results were observed, and where the conclusions stop applying**.

For database transaction concurrency, the report should answer three groups of questions:

1. **Correctness:** When multiple transactions run concurrently or encounter failures, do business invariants still hold? Does the system prevent lost updates, duplicate writes, reading invalid data, and partial states?
2. **Performance:** How much work does the design handle per unit of time? What are the percentile latencies? As concurrency rises, where does saturation begin and at which layer does the bottleneck sit?
3. **Limitations:** How do the results depend on the database engine, isolation level, schema, workload, data, hardware, connection pool, and failure model? Which scenarios have not been tested yet?

A strong report helps readers distinguish observed facts from inferences, and test-environment results from operational production guarantees.

## Evidence Is Different from Claims

A report typically contains three kinds of statements:

| Statement type | Example | What evidence is required? |
| --- | --- | --- |
| Description of what was done | "Two sessions updated the same product." | Scripts, test configuration, code version, and execution steps. |
| Observed result | "Only one transaction claimed the last slot." | Post-commit data state, affected row counts, SQL results, or logs. |
| Conclusion/interpretation | "Conditional updates preserve quota under contending requests." | Link between invariant, scenario, and results; explicitly state tested scope. |

Never write a conclusion stronger than the evidence. If you only ran 100 iterations in a test database, write "all 100 runs in the stated configuration preserved the invariant," not "the design can never fail." If the benchmark used a small in-memory dataset, do not extrapolate to production workloads with far larger data volumes.

### Every Claim Needs Verifiable Conditions

Instead of writing:

> This locking mechanism is safe and fast.

Write:

> On MySQL InnoDB 8.4, `READ COMMITTED` isolation, with the `inventory` table having a primary key on `product_id`, two workers updated the same product using `UPDATE ... WHERE quantity >= ?`. Across 500 concurrent runs using two independent connections, zero runs produced negative `quantity`; the number of successful updates equaled the number of accepted orders. Throughput and p99 are reported separately in the benchmark section.

The second statement tells the reader the engine, isolation level, schema, mechanism, trial count, and observed invariant. It also makes no claims about untested databases or workloads.

## Define Questions and Invariants Before Running Tests

Do not start by writing arbitrary SQL scripts. First, describe the business rules the system must uphold regardless of how transactions interleave.

Inventory examples:

- Inventory quantity must never be negative.
- An order may reserve stock only once for the same request ID.
- Total reserved quantity must not exceed available quantity.
- If the order-creation transaction rolls back, the stock reservation in the same database must also roll back.

Payment examples:

- A partner payment reference may be recorded only once.
- Total debits and credits must balance according to accounting rules.
- Retrying with the same idempotency key creates no extra transaction.
- If the provider outcome is uncertain after a timeout, the system must not assume the payment definitely failed.

Express invariants as verifiable conditions. For example:

```sql
-- No negative inventory.
SELECT COUNT(*) AS invalid_rows
FROM inventory
WHERE quantity < 0;

-- No duplicate coupon issuance to the same user within a campaign.
SELECT campaign_id, user_id, COUNT(*) AS copies
FROM issued_coupons
GROUP BY campaign_id, user_id
HAVING COUNT(*) > 1;

-- Each idempotency scope has at most one record.
SELECT tenant_id, operation, idempotency_key, COUNT(*) AS copies
FROM idempotency_records
GROUP BY tenant_id, operation, idempotency_key
HAVING COUNT(*) > 1;
```

If an invariant is enforced by `UNIQUE`, `CHECK`, a foreign key, or an atomic update, state the exact constraint/statement name and post-test check results. Do not inspect only HTTP responses; database state is what reveals whether final data upholds the rules.

## Define the Test Scope and Environment

Results are meaningful only when readers know where they were produced. Record at minimum:

| Category | Information to record |
| --- | --- |
| Application | Git commit, build/version, JVM, framework, and transaction configuration. |
| Database | Engine, exact version, edition if relevant, storage engine, isolation level, and key settings. |
| Schema | DDL, primary/unique/foreign keys, indexes, triggers, and data types. |
| Infrastructure | CPU, core count, RAM, storage, filesystem, network, and relative placement between app and database. |
| Connections | Pool implementation, min/max, acquisition timeout, instance count, and total max pool size. |
| Data | Row counts, table/index sizes, key distribution, hot-key ratio, and cache state. |
| Workload | Read/write ratio, worker count, transaction mix, think time, duration, and arrival rate. |
| Execution | Script/test command, seed, warm-up, iteration count, and metric collection method. |

You do not need to list every machine detail if irrelevant, but you must record factors capable of changing the results. In particular, never merge results from MySQL, PostgreSQL, and SQL Server into one table while omitting differing isolation levels or schemas.

### Describe the Topology

A small diagram often clarifies where concurrency and queues sit:

```mermaid
flowchart LR
    C[Load generator / clients] --> A[Application instances]
    A --> P[Connection pools]
    P --> D[(Database primary)]
    D --> S[Metrics / lock observations]
    A --> O[Logs and traces]
```

If there are read replicas, message brokers, Redis locks, external API providers, or object storage, add them to the diagram. Clarify which parts sit inside the database transaction and which side effects sit outside it.

## Design Correctness Evidence

Correctness must be demonstrated with reproducible scenarios. Each scenario should include:

1. **Goal:** which bug or invariant is being tested?
2. **Preconditions:** initial data, schema, isolation, and transaction state.
3. **Execution schedule:** which session/thread runs which step, and where it waits.
4. **Expected outcome:** observable pass/fail criteria.
5. **Captured evidence:** query output, logs, SQLState, deadlock trace, or lock metrics.
6. **Limitations:** which conditions are not covered.

### Correctness Test Matrix

| ID | Scenario | Invariant/expectation | Evidence to save |
| --- | --- | --- | --- |
| C-01 | Two transactions update the same row | No lost updates or balance/inventory rule violations. | Before/after values, affected rows, transaction schedule. |
| C-02 | Two requests compete for the last slot | Only the valid quota-permitted count is accepted. | Per-request results and final DB state. |
| C-03 | Reading the same data under two isolation levels | Results match the chosen semantics. | Two-session script, isolation, value of each read. |
| C-04 | One transaction holds a lock, another updates | Blocking/timeout and commit order match expectations. | Lock waits, start/end timestamps, session IDs. |
| C-05 | Deadlock | One transaction chosen as victim; app recovers per policy. | Error code, deadlock graph/trace, retry count. |
| C-06 | Constraint conflict | Database rejects violating data. | Constraint name, SQLState/vendor code, final state. |
| C-07 | Mid-transaction failure | No partial data committed unintentionally. | Table states before/after rollback. |
| C-08 | Retry with same idempotency key | No duplicate business effect created. | Key, request hash, stored response, business record count. |
| C-09 | Commit succeeds but response is lost | Retry returns the committed result. | Commit log, simulated dropped response, retry outcome. |
| C-10 | Worker commits then crashes before ACK | Redelivered message does not apply the effect twice. | Inbox/dedup record, delivery count, business state. |

Not every project needs all scenarios. Pick the scenarios tied to real risks and clearly state what was left untested.

## Construct Reproducible Execution Schedules

To test race conditions, actively force interleaving. A sequential script does not prove behavior when two transactions genuinely contend.

Example testing the final quota slot with two sessions. Suppose `campaigns.issued_count = 9`, `coupon_limit = 10`:

**Session A**

```sql
START TRANSACTION;

UPDATE campaigns
SET issued_count = issued_count + 1
WHERE id = 42
  AND issued_count < coupon_limit;

-- Record ROW_COUNT() or affected rows from the client.
-- Hold transaction open so Session B must contend.
```

**Session B**, executed while A has not committed:

```sql
START TRANSACTION;

UPDATE campaigns
SET issued_count = issued_count + 1
WHERE id = 42
  AND issued_count < coupon_limit;

-- May wait for A to release its lock; outcome determined afterward.
```

Then commit A, let B proceed, and commit B if its update succeeded. Re-read:

```sql
SELECT issued_count, coupon_limit
FROM campaigns
WHERE id = 42;
```

Expectation: at most one update succeeds; `issued_count` never exceeds `10`. Record when B started its statement, lock wait time, and affected rows. Syntax for affected rows depends on client/engine; the report must document the exact measurement method.

If a test runs two sessions within one process, verify each session uses its own connection. Two threads sharing a single connection do not create two independent transactions.

### Testing Lost Updates

A read-then-write scenario can demonstrate lost updates:

1. Session A starts a transaction and reads `quantity = 10`.
2. Session B reads the same value `10`.
3. A computes `9` and writes `quantity = 9`.
4. B also computes `9` from its stale snapshot/value and writes `quantity = 9`.
5. Both complete; quantity decreased by only one instead of two.

To force this exact schedule, place a test-layer latch/barrier after both sessions finish reading and before writing. Then re-run the same scenario using an atomic update:

```sql
UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 42
  AND quantity > 0;
```

Compare outcomes and affected rows. The report should keep scripts for both the broken version and the fixed version, as side-by-side comparison shows readers which mechanism eliminated the race condition.

### Testing Isolation with Two Sessions

When claims involve dirty reads, non-repeatable reads, phantoms, or snapshots, record:

- isolation level configured for each session;
- when each transaction began;
- type of `SELECT` (consistent read vs. locking read);
- value returned by each statement;
- when the other transaction committed;
- expected result under engine semantics.

Do not make generic statements like "REPEATABLE READ always does X" without naming the database. InnoDB, PostgreSQL, and SQL Server differ in snapshots, predicate/range locks, and locking read behavior. The report must cite engine/version alongside statement types.

### Testing Deadlocks and Recovery

To prove an application handles deadlocks, do not merely write "deadlock occurred." Capture:

- which locks two or more transactions acquired;
- resource acquisition order;
- which transaction was chosen as victim;
- error code/SQLState;
- whether the application retried the entire transaction or only the statement;
- whether business outcomes after retry were duplicated.

If retrying the entire transaction, prove that work prior to the deadlock rolled back and that retrying created no duplicate external side effects. For HTTP/email/providers, separate idempotency or recovery workflows are required.

## Collecting Evidence from the Database

A test showing only final outputs sometimes fails to explain why transactions waited or rolled back. Collect metadata and traces appropriate for your engine.

| Engine | Common observation sources | Evidence available |
| --- | --- | --- |
| MySQL InnoDB | Performance Schema, `SHOW ENGINE INNODB STATUS`, `information_schema.innodb_trx`, and version-specific lock tables. | Running transactions, lock waits, latest deadlock, SQL/sessions. |
| PostgreSQL | `pg_stat_activity`, `pg_locks`, `pg_stat_statements`, and lock/deadlock logs. | Blocked/blocking PIDs, wait events, query duration, query stats. |
| SQL Server | DMVs such as `sys.dm_exec_requests`, `sys.dm_tran_locks`, `sys.dm_os_waiting_tasks`, Extended Events. | Wait types, lock resources, sessions, deadlock graphs, and queries. |
| Oracle | Dynamic performance views such as `V$SESSION`, `V$LOCK`, `V$SQL`, and AWR/ASH if licensed. | Blocking sessions, wait events, SQL IDs, and performance history. |
| SQLite | APIs/pragmas and application logs; internal lock observability is more limited than server databases. | Error codes, busy wait durations, transaction states, and journal mode. |

View names, columns, and permissions can vary by version or edition. Run supported observation queries in test environments; never deploy heavy monitoring queries in production without assessing impact.

### Store Traceable Evidence

Assign a `run_id` to every test run. Attach it to application logs, test data, and benchmark outputs:

```text
run_id=concurrency-2026-11-14-001
scenario=C-02
engine=mysql-8.4.x
isolation=READ-COMMITTED
worker_count=2
connection_count=2
```

Never use timestamps as unique identifiers. Include `run_id`, `scenario_id`, request ID, and transaction/session ID whenever possible. Synchronize clocks between application and database hosts or document clock sources; when measuring durations, prefer an in-process monotonic clock rather than subtracting timestamps across machines with skewed clocks.

## Designing Performance Evidence

Concurrency benchmarks must describe a representative workload and measurement methodology. A TPS number is meaningless if readers do not know what each transaction does, how many rows exist, how many requests failed, or whether the load generator actually drove sufficient load.

### Define the Workload

Specify:

- transaction mix by type, e.g., 70% read, 25% update, 5% insert;
- number of SQL statements per transaction;
- data and index sizes;
- uniform key distribution vs. hot keys;
- whether transactions call external services;
- client/worker count and arrival rate;
- max pool size and application instance count;
- warm-up duration and measurement duration;
- retry policy, timeouts, and error accounting.

Two benchmarks with identical worker counts but different data distributions can produce vastly different lock contention. A benchmark updating 10,000 independent rows does not represent a workload where 90% of requests update a single counter row.

### Open-Loop vs. Closed-Loop

In a closed-loop test, each worker sends a new request only after the previous request finishes. When the system slows down, the sending rate drops accordingly. This models scenarios with a fixed client population where each client waits for a response before continuing.

In an open-loop test, the load generator issues requests at a configured arrival rate independent of response time. It reveals queue buildup when arrival rate exceeds service capacity. Bound the backlog and record sent, completed, timed-out, and dropped request counts.

Never directly compare the two test types without stating the load model. Closed-loop tests can mask overload because clients throttle themselves when the server slows down; open-loop tests can accumulate huge backlogs if unbounded.

### Stepping Concurrency Gradually

A straightforward measurement sweeps through 1, 2, 4, 8, 16, 32, and 64 workers sequentially. Each step needs adequate warm-up and measurement windows. Change only one variable at a time—such as pool size—while holding workload and database configuration fixed.

```text
Warm-up -> Measure 1 worker -> Cooldown
        -> Measure 2 workers -> Cooldown
        -> Measure 4 workers -> Cooldown
        -> Measure 8 workers -> Cooldown
        -> ...
```

If steps run back-to-back on the same database, caches, buffer pools, autovacuum, checkpoints, log flushes, and data state can carry over from the previous step. Reset or document conditions; repeat in a different order if order effects are plausible.

### Key Performance Metrics

| Metric | Meaning | Why record it |
| --- | --- | --- |
| Throughput (TPS) | Transactions completed per second. | Shows actual processing capacity. |
| p50 latency | 50% of requests finish at or below this value. | Describes typical user experience. |
| p95 latency | 95% of requests finish at or below this value. | Shows slow tail behavior. |
| p99 latency | 99% of requests finish at or below this value. | Exposes severe tail latency. |
| Error/timeout rate | Share of transactions failing to complete properly. | High TPS with high errors is not success. |
| Pool acquisition wait | Time waiting to borrow a connection. | Identifies queuing inside the application. |
| Lock wait | Time waiting on locks inside the database. | Detects data contention. |
| Transaction duration | From begin/first operation to commit/rollback. | Long transactions hold locks and connections longer. |
| CPU, memory, I/O | Resource utilization. | Identifies capacity limits. |
| Deadlock/retry count | Number of transactions rolled back/retried. | Measures contention cost and recovery load. |

Percentiles must be computed over sufficiently large request samples using a consistent time definition. Never average p99 values across small batches and call the result overall p99. If using histograms, keep bucket bounds and units consistent across runs.

### Breaking Down Request Time

Measure each segment separately:

```text
Request arrives
    |
    +--> Wait for pool connection
    |
    +--> Execute SQL / wait for database locks
    |
    +--> Application work while connection is held
    |
    +--> Commit / release connection
    |
    +--> Response completes
```

A request can hold a connection while executing application logic or waiting on external HTTP calls. Thus, `connection usage duration` does not equal `SQL execution time`. Reports should measure acquisition time, connection lease duration, and query duration separately to pinpoint root causes.

## Presenting Benchmark Results

Result tables need units and clear configuration descriptions. Example empty template:

| Workers | Pool max | TPS | p50 ms | p95 ms | p99 ms | Error % | DB CPU % | Lock wait ms |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 |  |  |  |  |  |  |  |  |
| 2 |  |  |  |  |  |  |  |  |
| 4 |  |  |  |  |  |  |  |  |
| 8 |  |  |  |  |  |  |  |  |
| 16 |  |  |  |  |  |  |  |  |
| 32 |  |  |  |  |  |  |  |  |

Never fill fabricated numbers into a real results report. When using illustrative figures in documentation or slides, label them clearly as "synthetic/example data" so they are never mistaken for measured results.

### Example Interpretation of Synthetic Figures

The table below contains synthetic data solely to illustrate interpretation, not benchmark measurements from a real system:

| Workers | TPS | p95 ms | p99 ms | Lock wait ms | Error % |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 4 | 380 | 80 | 120 | 3 | 0.0 |
| 8 | 620 | 110 | 190 | 9 | 0.0 |
| 16 | 760 | 220 | 480 | 65 | 0.1 |
| 32 | 745 | 510 | 1,300 | 240 | 1.8 |

A sound interpretation:

- TPS rises as workers increase from 4 to 16, though with diminishing returns.
- At 32 workers, throughput drops slightly while p95/p99 and lock waits surge sharply.
- The results suggest the workload is entering a contention zone; inspect blocking sessions, hot keys, and transaction duration before raising pool size further.
- Error rate climbs at 32 workers, so TPS near the 16-worker mark cannot be considered equivalent in quality.

Do not conclude lock contention is the sole cause from this table alone. Cross-check database wait events, query plans, CPU/I/O, and key distributions to confirm.

### What Should Charts Show?

With real data, plot at least:

- throughput vs. concurrency;
- p50, p95, and p99 latency vs. concurrency;
- pool wait and database lock wait vs. concurrency;
- error rate vs. concurrency.

Mark where saturation starts and which configuration was selected. Never truncate axes in ways that make tiny changes look like dramatic swings; if using log scales or dual axes, label them explicitly in captions.

## Comparing Baseline and Alternatives

A report gains real value when comparing a design against a baseline under identical conditions. For example:

| Approach | Mechanism | Questions to answer |
| --- | --- | --- |
| Baseline | Unlocked read-then-write | Do lost updates or quota overflows occur under concurrency? |
| Option A | Conditional atomic `UPDATE` | Does the invariant hold? How do throughput and latency change? |
| Option B | `SELECT ... FOR UPDATE` | How much do lock waits and transaction duration increase? |
| Option C | Optimistic versioning | Are conflict/retry rates acceptable? |
| Option D | Unique constraint | Are conflict rates and duplicate handling aligned with business rules? |

Keep seed, dataset, arrival rate, pool size, and measurement window identical when comparing mechanisms. Changing multiple factors simultaneously prevents the report from attributing outcomes to any specific change.

Do not report only the winning option. Document trade-offs: atomic updates can be simple with fewer round trips; row locks help when reading multiple fields yet hold locks longer; optimistic locking lowers lock hold times yet can raise retries under high conflict; unique constraints protect invariants yet duplicates must be translated into appropriate business responses.

## Writing the Limitations Section Concretely

The limitations section is not a generic disclaimer. It defines the boundaries outside which conclusions do not apply.

### Environmental Limitations

- Database ran on a small test machine, not representative of production hardware.
- Test dataset was far smaller than real table/index sizes.
- Buffer pool or caches were warm; cold-start or cache-miss behavior was not measured.
- Network latency between application and database was lower than in production deployment.
- Multi-AZ, failover, replication lag, and network partitions were not tested.

### Workload Limitations

- Only two workers or a single fixed concurrency level was tested.
- Key distribution was uniform, without hot keys.
- Only short transactions were tested, without long reports or batch imports.
- Retry bursts, client timeouts, and broker redeliveries were not simulated.
- Mixed workloads combining interactive requests and background workers were not tested.

### Database Semantics Limitations

- Results were verified on only one specific engine/version and isolation level.
- Not all query paths, indexes, or execution plans were tested.
- DDL/migration operations have different semantics across engines.
- Locking reads, gap/next-key locks, snapshots, and deadlock detection vary by engine.
- Tests do not prove every possible interleaving was exercised.

### External System Limitations

- An HTTP provider may still process a request even when the client times out.
- An email provider acknowledging acceptance does not mean the email reached the inbox.
- Redis leases have failure models tied to replication/failover and require fencing at the target resource.
- An outbox guarantees persisting publish intent alongside database data, yet workers can still deliver duplicates.
- File storage and databases do not automatically commit within a shared transaction.

### Statistical Limitations

- Small sample sizes may not reflect long-term variance.
- A single benchmark run does not prove stability.
- The load generator itself may bottleneck and fail to emit the intended load.
- Percentiles across separate windows cannot be arbitrarily summed or averaged.
- Runs may be skewed by caches, checkpoints, vacuuming, backups, or background tasks.

Tie limitations directly to results. For example: "We confirmed quota was never exceeded across two instances on PostgreSQL 16 with 20 workers; primary failover and MySQL were not tested. Therefore, correctness conclusions apply strictly to the tested write path and stated configuration."

## Distinguishing Correctness Evidence from Performance Evidence

A correctness test may execute only a handful of runs while orchestrating exact interleaving to trigger a race. A performance benchmark may execute millions of requests yet never hit the specific schedule needed to check an invariant. Neither type of evidence replaces the other.

| Goal | Appropriate test design | Insufficient on its own |
| --- | --- | --- |
| Never exceed quota | Two or more transactions compete for the last slot; inspect post-commit DB data. | High TPS or sequential unit tests. |
| No lost updates | Force two transactions to read the same version before writing; compare atomic update/locking/versioning. | Running many requests without controlling interleaving. |
| Correct snapshot reads | Two sessions with defined isolation and commit schedule. | Reading final state only after all transactions finish. |
| Deadlock recovery | Create reversed lock order, confirm victim and safe retry. | Simply seeing "deadlock detected" in logs. |
| Increase throughput | Representative workload, concurrency sweep, and full metrics. | A single run with high worker count. |
| Preserve tail latency | Measure percentiles over large samples and track errors/drops. | Reporting only average latency. |

## Recommended Report Structure

A complete report can use the following outline:

1. **Title and goal:** which concurrency problem is being evaluated?
2. **Scope:** involved services, endpoints, tables, transactions, and invariants.
3. **Evaluated designs:** baseline and candidate options, including isolation, constraints, locks, or retries.
4. **Environment:** engine/version, schema, hardware, topology, app build, and connection pool.
5. **Methodology:** correctness scenarios, benchmark workload, warm-up, iteration counts, and measurement methods.
6. **Correctness results:** scenario table, expected/actual outcomes, referenced artifacts.
7. **Performance results:** throughput, percentile latencies, errors, pool waits, lock waits, and resource utilization.
8. **Analysis:** what do the results show; which facts substantiate the bottleneck?
9. **Limitations:** environment, workload, engine, failure modes, and untested areas.
10. **Recommendations:** which option to adopt within which scope, rollout conditions, and metrics to monitor.
11. **Appendix:** SQL scripts, test reports, logs, query plans, deadlock traces, and raw benchmark data.

## Claim – Evidence – Conclusion Matrix Template

This central table lets reviewers trace every conclusion back to evidence:

| Claim | Scenario / method | Observed evidence | Conclusion | Limitation |
| --- | --- | --- | --- | --- |
| Quota never exceeds limit | C-02, two independent connections |  |  |  |
| No lost updates | C-01, coordinated interleaving |  |  |  |
| Retries do not duplicate payments | C-08/C-09 |  |  |  |
| Throughput meets target | Benchmark B-01 |  |  |  |
| p99 within SLO | Benchmark B-01 |  |  |  |

Each "Observed evidence" cell should point to a concrete artifact: test name, log file, run ID, query output, or dashboard snapshot. If results do not support a claim, explicitly state the claim is unproven rather than omitting failed scenarios.

## Fillable Report Template

Copy the template below for an actual evaluation. Remove bracketed guidance once filled in.

```markdown
# Evidence Report: [Feature / Transaction Name]

## 1. Goal and Scope
- Problem being evaluated: [...]
- Business flow: [...]
- Involved tables / endpoints / workers: [...]
- Invariants to preserve: [...]
- Out of scope: [...]

## 2. Evaluated Designs
- Baseline: [...]
- Alternatives: [...]
- Isolation level: [...]
- Constraints / indexes / locks: [...]
- Retry / idempotency: [...]

## 3. Environment
- Application build / commit: [...]
- Database engine / version: [...]
- Storage engine: [...]
- Schema revision: [...]
- CPU / RAM / storage: [...]
- Application instances: [...]
- Connection pool per instance / total: [...]
- Dataset size / key distribution: [...]
- Network topology: [...]

## 4. Correctness Methodology
- Scenario IDs: [...]
- Session / worker count: [...]
- Transaction schedule: [...]
- Expected invariants: [...]
- Observation method: [...]
- Iteration count: [...]

## 5. Correctness Results
| Scenario | Expected | Observed | Pass/Fail | Evidence artifact |
|---|---|---|---|---|
| C-01 | [...] | [...] | [...] | [...] |

## 6. Performance Methodology
- Workload mix: [...]
- Arrival model: open-loop / closed-loop
- Warm-up: [...]
- Measurement duration: [...]
- Concurrency levels: [...]
- Runs per level: [...]
- Metrics: [...]

## 7. Performance Results
| Workers | Pool max | TPS | p50 | p95 | p99 | Errors | Pool wait | Lock wait |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| [...] | [...] | [...] | [...] | [...] | [...] | [...] | [...] | [...] |

## 8. Analysis
- Correctness findings: [...]
- Throughput / latency trends: [...]
- Evidenced bottlenecks: [...]
- Trade-offs: [...]

## 9. Limitations
- Untested engines / versions: [...]
- Untested workloads: [...]
- Untested failure modes: [...]
- Differences from production: [...]
- Remaining risks: [...]

## 10. Conclusions and Recommendations
- Conclusions within tested scope: [...]
- Recommended option: [...]
- Rollout conditions: [...]
- Metrics / alerts to monitor: [...]
- Next tests needed: [...]

## 11. Artifacts
- SQL scripts: [...]
- Test reports: [...]
- Logs / traces: [...]
- Query plans / deadlock traces: [...]
- Raw benchmark results: [...]
```

## Writing Responsible Conclusions

A conclusion should contain three parts: what was proven, what was not proven, and a decision aligned with the evidence.

Example phrasing:

> In PostgreSQL 16 under `READ COMMITTED` isolation with two application instances and 20 workers, the atomic update approach preserved `quantity >= 0` across all 1,000 coordinated test runs. Benchmarks with the same workload showed throughput scaling up to 16 workers and flattening afterward while p99 and lock waits climbed. We recommend capping workers within the measured effective range and monitoring lock waits during rollout. This report does not cover database failover, network partitions, or workloads with sharper hot-key skew than the test dataset.

This is a structural example; in an actual report, replace every number and condition with your collected measurements. Never copy illustrative numbers as project results.

Avoid absolute words like "always," "impossible," or "completely safe" without corresponding proof. Use scoped phrasing: "observed in configuration…," "preserved invariant across scenarios…," "not yet evaluated…," "results suggest…."

## Artifact Storage and Reproducibility

A report is readable yet irreproducible if scripts or configurations are missing. Store artifacts with a `run_id` and clear naming:

```text
evidence/
  concurrency-2026-11-14-001/
    environment.txt
    schema.sql
    seed.sql
    scenario-c01-session-a.sql
    scenario-c01-session-b.sql
    correctness-results.csv
    benchmark-config.yaml
    benchmark-results.csv
    database-metrics/
    application-logs/
    deadlock-traces/
    report.md
```

Never store real secrets, passwords, tokens, or unnecessary personal data in artifacts. When sharing logs, redact credentials, connection strings, and sensitive payloads while keeping run IDs, SQLStates, relative timestamps, and sufficient diagnostic context for traceability.

Record checksums or commit hashes for scripts and schemas when readers must be sure they are viewing the exact version executed. Reports should cite artifact paths or IDs; never include only a chart screenshot while discarding raw data.

## Report Handover Checklist

- [ ] Every claim maps to a specific scenario or measurement.
- [ ] Business invariants are written as verifiable conditions.
- [ ] Engine/version, isolation level, and schema revision are stated.
- [ ] Contending transactions use independent connections.
- [ ] Final post-commit/post-rollback database states are recorded.
- [ ] Lock wait/deadlock logs or traces are included where relevant.
- [ ] Benchmarks specify workload, arrival model, warm-up, and iteration counts.
- [ ] TPS, percentile latencies, and error/drop rates are all reported.
- [ ] Pool waits are separated from SQL execution and database lock waits.
- [ ] Illustrative figures are never presented as measured results.
- [ ] Engine, workload, data, and failure-mode limitations are stated.
- [ ] Artifacts carry run IDs and are sufficient for reproduction.
- [ ] Conclusions are no stronger than the evidence.

## Applied Exercise

A team implements inventory reservation using `SELECT ... FOR UPDATE`. They report the feature is "safe and fast" because 100 concurrent requests all returned HTTP 200 on a developer laptop. Plan how to rewrite the evidence report:

1. Write invariants for inventory, orders, and idempotency.
2. Define correctness scenarios testing two requests competing for the last slot, deadlocks, mid-transaction rollbacks, and retries after commit with a dropped response.
3. Document engine/version, isolation, schema/indexes, connection pool, instance count, and initial data.
4. Propose a benchmark across increasing worker counts and specify metrics to collect.
5. Distinguish pool acquisition wait, row-lock wait, SQL duration, and end-to-end latency.
6. List limitations of results run solely on a laptop with a single database container.
7. Write a conclusion grounded strictly in available evidence and explicitly list missing tests.

A good report never treats HTTP 200 as sole proof. It inspects database state after all transactions complete, proves quotas were never exceeded, preserves execution schedules and lock evidence, measures p95/p99 alongside throughput under a representative workload, and clearly bounds the tested environment. This lets reviewers evaluate both correctness and performance costs and see what else must be verified before scaling rollout.
