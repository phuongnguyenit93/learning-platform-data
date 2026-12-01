# Incident Investigation Dossiers and Reproducible Experiment Libraries

## Why Maintain Investigation Dossiers and Reproducible Experiments?

Database performance optimization often starts from a concrete incident: an API p99 spike, transactions waiting on locks, reporting queries spilling to temporary storage, a lagging replica, or a sudden jump in storage latency. The operations team gathers metrics, inspects execution plans, tweaks parameters, and observes results. If that information only lives in chat threads, terminal scrollback, ephemeral dashboards, or the on-call engineer's memory, the next investigation may start from scratch and easily repeat faulty hypotheses.

An incident investigation dossier records what happened, who was affected, which data was observed, which hypotheses were tested, which changes were applied, and what evidence proves the system recovered. A good dossier lets others understand decisions made at the time, distinguish facts from inferences, and continue investigating without guesswork.

A performance experiment library stores standardized tests that can be rebuilt in a controlled environment. Each experiment specifies the database version, schema, indexes, dataset, statistics, configuration, workload, load generator, run conditions, metrics, and outcomes. When these components are clearly recorded, teams can compare before/after performance, verify regressions after upgrades, and determine whether an optimization still holds as data or workloads evolve.

The two practices reinforce each other:
- The incident dossier answers: what problem occurred, what evidence supports the conclusion, and why did the team pick that remediation?
- The experiment library answers: how do we reproduce the observed conditions, test hypotheses, and validate changes with repeatable measurements?

In database performance optimization, dossiers and experiments must connect to query fingerprints, execution plans, statistics, wait events, workloads, transaction behavior, I/O, memory, and engine configuration. This lesson explains how to structure dossiers, preserve verifiable evidence, author experiment manifests, manage datasets and environments, compare results fairly, protect sensitive data, and curate post-incident knowledge.

## Distinguishing Facts, Hypotheses, Findings, and Actions

A trustworthy dossier must clearly express the certainty level of every entry. Never record an assumption as a fact merely because it fits the chosen remediation.

| Information Type | Meaning | Example |
|---|---|---|
| Fact | Directly observed or confirmed from a concrete source | p99 rose from 120 ms to 900 ms over 10 minutes |
| Hypothesis | An explanation requiring verification | A new query is causing increased logical reads |
| Evidence | Data supporting or refuting a hypothesis | Query fingerprint X increased in calls and shared reads |
| Finding | Interpretation grounded in reviewed evidence | Query X accounts for most of the increased read volume |
| Action | Change executed or assigned | Restored index and re-ran workload |
| Outcome | Measured result after the action | p99 dropped, reads/call dropped, write latency nearly unchanged |

A statement like "the database is slow because an index is missing" is a premature conclusion without plans, actual rows, logical reads, and workload comparison. Record the hypothesis "the query may be reading excessive pages due to lacking a suitable access path," and promote it to a finding only once evidence confirms it.

Also record rejected hypotheses. For example, the team suspected slow storage yet measured stable storage latency while lock waits climbed. Preserving rejected hypotheses keeps future responders from re-investigating the same dead end without new evidence.

## Structure of an Incident Investigation Dossier

### 1. Identification

Each dossier needs a unique identifier and enough metadata to locate it later:
- Incident ID and short title.
- Service, module, database/cluster, and environment.
- Impact level or severity per organizational convention.
- Start, detection, mitigation, and resolution timestamps.
- Incident coordinator, participating teams, and update owner.
- Links to related tickets, deployments, change requests, or dashboards.
- Dossier status: investigating, mitigated, closed, or monitoring.

Avoid using personal names or customer names in IDs unnecessarily. Incident IDs should be stable, contain no secrets, and be usable across metrics, logs, and related documents.

### 2. Impact Summary

The summary must give readers quick clarity on blast radius and severity:
- Which APIs, jobs, or query groups were affected.
- Number of impacted requests, tenants, or users if measurable.
- p50/p95/p99 before and during the incident.
- Throughput, error rate, timeouts, and queue depth.
- Impact on reads/writes, replication, backups, or background tasks.
- Whether data loss or data corruption occurred vs. latency degradation only.
- Which SLO/SLAs were breached and for what duration.

If metrics are unavailable, explicitly mark "unmeasured" or "estimated" alongside the source and method. Never present a user estimate as an exact measurement.

### 3. System Description and Recent Changes Around the Incident

Document components capable of affecting performance:
- Database engine, version, edition, and topology.
- Primary/replicas, shards, partitions, or availability groups.
- CPU, RAM, storage tier, IOPS/throughput limits, and networking.
- Connection pools, session counts, and timeout settings.
- Schema, indexes, partitions, extensions, and recent migrations.
- Deployed application, driver, ORM, and runtime versions.
- Queries, batches, ETL, backups, maintenance, or background jobs.
- Configuration changes, deployments, data growth, or traffic pattern shifts.

Distinguish "changed shortly before the incident" from "believed to be related." Temporal proximity does not prove causation. Record deployment IDs, config revisions, or migration IDs whenever possible.

### 4. Timeline

A timeline is a chronological sequence of events in one consistent timezone, preferably stating the explicit UTC offset. Each entry should list timestamp, event, source, and confidence level.

| Timestamp | Event | Source | Significance |
|---|---|---|---|
| 09:02:10 | API p99 starts climbing | APM dashboard | First signal |
| 09:04:30 | Timeout alert breaches threshold | Alert manager | Incident detected |
| 09:07:00 | Query fingerprint Q17 calls spike | Query statistics | Investigation lead |
| 09:12:20 | Lock waits rise on orders table | DB monitoring | Contention evidence |
| 09:18:00 | Reduced batch concurrency | Change log | Mitigation action |
| 09:25:00 | p99 drops below alert threshold | APM dashboard | Provisional confirmation |

This example only illustrates formatting. In real dossiers, never enter guessed timestamps as facts. If application and database clocks differ, note the known skew and timestamp source. Never mix local time and UTC without annotation.

### 5. Evidence and Sources

Each piece of evidence should include:
- Evidence ID.
- Collection timestamp and time window.
- Source: APM, database views, logs, execution plans, OS metrics, network telemetry, or benchmarks.
- The question the evidence answers.
- Data scope and limitations.
- Link or storage location of the artifact.
- Hash/checksum if file integrity verification is needed.
- Person or system that collected it.

Examples:
- E01: 15-minute per-endpoint latency histogram.
- E02: query statistics delta for fingerprint Q17.
- E03: actual execution plan for query Q17 on a test dataset.
- E04: wait statistics for the same timeframe.
- E05: CPU and storage latency from the database host.
- E06: deployment/config revisions before and after the change.

A dashboard screenshot does not replace raw source data when deep analysis is needed. Save CSV/JSON exports or query outputs with timestamps and metadata when policy permits. If only a screenshot exists, mark it as visual evidence and note what data cannot be recovered from the image.

## Hypothesis-Driven Investigation Workflow

### Step 1: Define Symptoms and Scope

Write symptoms in measurable terms. Examples:
- p99 for `/orders` endpoint jumped from 150 ms to 1.2 s.
- Write throughput dropped 30%.
- Log flush waits tripled.
- Replica replay queue grew steadily.
- One query fingerprint increased in logical reads/call.
- Connection acquisition p95 exceeded 500 ms.

Determine whether the incident affects one query, one workload class, one node, or the whole cluster. Never start changing indexes or memory before knowing where the symptom sits.

### Step 2: Establish a Baseline

Pick a pre-incident window with comparable workload and record:
- Query mix and calls/sec.
- Rows/call, logical reads/call, physical reads, and bytes.
- CPU time, elapsed time, and wait events.
- p50/p95/p99, throughput, and error rate.
- Active sessions, pool waits, and transaction duration.
- Cache/buffer behavior, memory grants, and spills.
- I/O latency, queue depth, and log flushes.
- Replication lag if applicable.

Baselines require context. A quiet overnight period is not a valid baseline for peak business hours.

### Step 3: Form Testable Hypotheses

Each hypothesis should state:
- Mechanism causing the symptom.
- Expected signs if the hypothesis is true.
- Data required to collect.
- What result would falsify the hypothesis.
- Smallest experiment capable of distinguishing alternatives.

| Hypothesis | Expected Signs | Required Evidence |
|---|---|---|
| Query plan regression | Rows/reads or elapsed rise post-deploy | Before/after plans, query stats |
| Lock contention | Lock waits rise while CPU may stay modest | Blocking chains, transaction age |
| Storage bottleneck | I/O latency and queues rise | OS/storage metrics, DB I/O waits |
| Buffer churn | Reads rise while scan workload runs | Buffer stats, query fingerprints |
| Pool exhaustion | Acquisition wait and pending borrowers rise | Pool metrics, connection usage |
| Replica apply lag | Receive/replay queues grow | Replication status and node metrics |

You do not need to test every hypothesis simultaneously. Prioritize hypotheses that explain multiple symptoms and have clear discriminating measurements.

### Step 4: Capture Plans and Statistics Properly

For critical queries, save:
- Normalized SQL or query fingerprint.
- Representative parameters and parameter distribution.
- Estimated execution plan.
- Actual execution plan in a safe environment.
- Estimated rows vs. actual rows.
- Logical reads, physical reads, CPU, and elapsed time.
- Sort/hash spills, memory grants, and temp I/O.
- Related wait events and blocking.
- Engine version, schema/index state, and statistics timestamp.

Actual plans may contain parameter values or sensitive data details. Handle per security policy. For DML, never run `EXPLAIN ANALYZE` or equivalent executing tools in production without evaluating side effects.

### Step 5: Change One Factor at a Time

Each test should isolate one variable:
- Modify SQL or parameter binding.
- Add/remove one index in a test environment.
- Update statistics.
- Change batch size.
- Cap concurrency.
- Adjust memory grants/workload groups.
- Change pool size or timeouts.
- Isolate reporting workloads from OLTP.

Changing multiple things at once may improve results while hiding which factor drove the gain or introduced side effects.

### Step 6: Verify After Changes

Compare under identical workloads and conditions:
- Are business outputs accurate?
- Did throughput improve?
- Did p95/p99 drop?
- How did CPU, I/O, memory, and temp usage change?
- Were write latency or other workloads impacted?
- Did errors, timeouts, retries, or replication lag increase?
- Are results repeatable across multiple runs?

A faster query that sharply slows writes due to a new index may be an unacceptable trade-off. Dossiers must document both gains and side costs.

### Step 7: Conclude and Monitor

Classify findings:
- **Confirmed:** direct evidence supports the mechanism and changes improved target metrics.
- **Likely:** evidence aligns, though unexcluded limitations remain.
- **Rejected:** data contradicts the hypothesis.
- **Inconclusive:** measurements or environment are insufficient to conclude.

Record post-deployment monitoring conditions, rollback thresholds, and accountable owners. Never declare root cause confirmed based solely on temporal correlation.

## Designing a Performance Experiment Library

### Every Experiment Needs an Objective and Hypothesis

An experiment record should answer:
- What question is being tested?
- What is the hypothesis and expected mechanism?
- Which independent variable is varied?
- Which control variables must remain fixed?
- Which metrics determine success?
- What are the stop or rollback criteria?
- Who owns the experiment and who reviewed the results?

Example:
- Question: does a composite index reduce reads for queries filtering by tenant and time range?
- Hypothesis: an index starting with `(tenant_id, created_at)` reduces scans on high-selectivity workloads.
- Independent variable: index present vs. absent.
- Control variables: engine version, dataset, statistics, query parameters, concurrency, cache state.
- Primary metrics: logical reads/call and p95 latency.
- Guardrails: write throughput, insert latency, index size, and CPU.

### Distinguishing Experiment, Run, and Artifact

- **Experiment:** defines the question, hypothesis, variables, and evaluation criteria.
- **Run:** a single execution of an experiment under a specific configuration.
- **Artifact:** outputs of a run such as plans, logs, histograms, metrics, and result summaries.
- **Finding:** conclusion drawn from one or more runs.
- **Decision:** decision to adopt, reject, or test further.

An experiment can have multiple runs. Never overwrite prior run results when re-running; give each run its own ID and timestamp.

### Environment Manifest

A manifest enables reproducing conditions. Store a YAML file with fields such as:

~~~yaml
experiment_id: dbperf-index-orders-001
title: Composite index for tenant order history
owner_team: database-performance
created_at: "2026-11-19T09:00:00+07:00"

target:
  engine: PostgreSQL
  engine_version: "16.4"
  topology: single-primary
  driver: "PostgreSQL JDBC"
  driver_version: "42.x"

schema:
  migration_revision: "2026.11.12.3"
  schema_fingerprint: "sha256:..."
  index_state: "baseline-without-candidate-index"

dataset:
  generator_revision: "git:abc1234"
  seed: 84127
  row_counts:
    orders: 20000000
  distribution_profile: "tenant-skew-v2"
  data_fingerprint: "sha256:..."

workload:
  script_revision: "git:def5678"
  query_fingerprint: "orders-by-tenant-date"
  concurrency: 32
  duration_seconds: 900
  warmup_seconds: 180
  model: closed
  parameter_profile: "tenant-size-mix-v3"

measurement:
  metrics:
    - throughput
    - latency_p50
    - latency_p95
    - latency_p99
    - logical_reads
    - cpu_time
    - write_latency
  repetitions: 5

change:
  candidate_index: "orders(tenant_id, created_at DESC)"
  expected_effect: "reduce rows and pages read"

result:
  status: pending
  artifacts_path: "runs/run-2026-11-19-001/"
~~~

This is a reference structure. Version, schema fingerprint, dataset generator, and workload revision fields must reflect your project's real tooling. Do not invent fake values to make a manifest look complete; mark unknown fields as `unknown` or `pending`.

### Schema and Data Fingerprints

Recording only a migration revision may be insufficient if schemas were altered manually. Compute a fingerprint from normalized schema metadata: tables, columns, types, nullability, constraints, indexes, partitions, and extensions. Normalize ordering before hashing so the fingerprint stays deterministic.

Dataset fingerprints can incorporate:
- Generator version and seed.
- Per-table/partition row counts.
- Cardinality, skew, and NULL distributions.
- Min/max of time or key columns.
- Per-chunk checksums or controlled sampling.

You do not need to hash massive datasets on every run. Store per-partition/chunk fingerprints and summary statistics. The aim is detecting dataset differences large enough to sway results—not making measurement costlier than the experiment itself.

## Reproducing Data and Workloads

### Use Deterministic Generators

Data generators should specify version, seed, and distribution parameters. The same seed and version must produce identical data within defined bounds. If the generator's algorithm changes, bump its version even if the seed stays the same.

Document:
- Row counts and data sizes.
- Per-key cardinalities.
- NULL and duplicate ratios.
- Tenant, status, timestamp, and hot-key distributions.
- Cross-table relationships.
- Data skew and outlier values.
- Insert/update/delete ratios if the experiment performs writes.

Completely uniform datasets can lead the optimizer to choose different plans than production. For per-tenant queries, include small, medium, and very large tenants. For time-series data, include hot and cold ranges. For indexes, reflect realistic selectivity distributions.

### Separate Correctness Fixtures from Performance Datasets

Small fixtures speed up logic tests and verify expected outputs. Large datasets test cardinality, memory, spills, I/O, and plans. Never rely on a small fixture to claim production-scale performance.

Maintain:
- Small, deterministic fixtures for correctness.
- Medium datasets for plan regression checks.
- Large or synthetic production-like datasets for capacity testing.
- Anonymized datasets if permitted and privacy risks are mitigated.

Each dataset needs documented purpose, size, distribution, and limitations.

### Reproducible Workload Specifications

Workload manifests must record:
- Query mix and weights per query fingerprint.
- Arrival rate/frequency or concurrency.
- Closed/open model and think time.
- Transaction size and statements per transaction.
- Connection pool size and timeouts.
- Parameter distribution and random seed.
- Fetch size, response size, and result consumption pattern.
- Warm-up, ramp-up, steady-state, and cooldown phases.
- Retry policy and request deadlines.

A script saying merely "run 100 users for 10 minutes" is not reproducible. Specify what each user executes, on which data, pause intervals, and where latency is measured.

## Controlling Measurement Conditions

### Cache State

Cold-cache and warm-cache are distinct regimes. Document:
- Whether the database just restarted or has been running long.
- Whether the buffer pool/shared buffers were warmed up.
- Whether OS page caches were dropped.
- Whether storage caches were controlled.
- Warm-up duration and readiness criteria.

Never drop production caches to run benchmarks. For cold-cache tests, use an isolated test environment and document how the cold state was prepared. Restarting a database does not automatically clear OS or storage caches.

### Statistics and Plan Caches

The optimizer depends on statistics, histograms, cardinalities, and plan caches. Record:
- When statistics were updated.
- Sampling or analyze settings if applicable.
- Relevant parameter sniffing/parameter-sensitive behaviors.
- Prepared statement and plan cache state.
- Plan IDs or plan hashes if exposed by the engine.
- Key optimizer configuration settings.

Never run a test after updating statistics and compare it against a run from before without documenting that change. If the primary goal is evaluating an index, hold statistics controlled so the two effects are not conflated.

### Resources and Environment

Record:
- CPU model, cores/vCPUs, and quotas.
- RAM and container/VM memory limits.
- Storage class, IOPS/throughput limits, and latency.
- Filesystems, volumes, and placement of log/data/temp.
- Network bandwidth and RTT across generator, app, and DB.
- OS/kernel or image/container revision.
- Database configuration and workload/resource groups.
- Other workloads sharing the same host or storage.

On cloud instances, record the exact instance type and storage tier rather than just "8-CPU machine." Burst credits or throttling can shift results over time.

### Measurement Stability

Execute warm-up, ramp-up, steady-state, and cooldown phases per script. Repeat runs if metrics fluctuate. Record:
- Duration of each phase.
- Number of repetitions.
- Median and spread across runs.
- Outliers and exclusion rationale if any.
- Background events such as backups, checkpoints, vacuuming, compaction, or deployments.

Never discard outliers just because they look unfavorable. If a run must be excluded, document the exclusion rule and retain that run's artifacts for peer review.

## Fair Before/After Comparisons

### Keep Conditions Comparable

When comparing baseline and candidate, hold non-test factors constant:
- Same engine/version and topology.
- Same schema except the tested change.
- Same dataset and seed.
- Same statistics state or refresh procedure.
- Same query mix, parameters, and arrival rate/concurrency.
- Same cache condition.
- Same generator capacity and network path.
- Same duration and warm-up.

If multiple conditions had to change, mark the comparison non-equivalent and do not attribute differences solely to one variable.

### Choosing Primary Metrics and Guardrails

Do not pick only metrics that make the candidate look good. For example, for a new index:
- Primary metrics: p95 query latency, logical reads/call.
- Guardrails: insert/update latency, write throughput, index size, storage I/O, replication lag.

For a connection pool change:
- Primary metrics: acquisition p95, throughput.
- Guardrails: database sessions, CPU, lock waits, memory, and query latency.

For a memory change:
- Primary metrics: spill bytes and elapsed time.
- Guardrails: memory pressure, concurrency, temp I/O, and latency of other workloads.

### Comparing Percentiles Properly

Do not average p95s across runs or load generators to compute an overall p95. Merge histograms or raw sample distributions via a valid merge method, then compute percentiles. Record sample counts and time windows.

Across repeated runs, report the per-run median metric and inter-run variance. For tail latency, gather enough samples for p99 to be meaningful. With only 100 requests, p99 hinges on the last one or two samples and is highly unstable.

### Checking Side Costs

An index can lower read latency while raising write amplification. A materialized view can accelerate dashboards while raising refresh overhead. Increasing parallelism can shorten one query while slowing others through CPU and memory contention.

Reports must cover:
- Gains on the target workload.
- Impact on other read/write workloads.
- Memory, storage, and log costs.
- Operational complexity.
- Impact on recovery, replication, and backups.
- Conditions under which the benefit breaks down.

## Artifact Management and Traceability

### Reference Directory Structure

Organize by incident or experiment:

~~~text
performance-knowledge/
  incidents/
    INC-2026-0142/
      README.md
      timeline.csv
      hypotheses.md
      findings.md
      decisions.md
      evidence/
        E01-latency-histogram.json
        E02-query-stats.csv
        E03-execution-plan.json
      actions/
        change-001.md
  experiments/
    dbperf-index-orders-001/
      experiment.md
      manifest.yaml
      runs/
        run-2026-11-19-001/
          environment.json
          metrics/
          plans/
          logs/
          result.md
        run-2026-11-20-001/
          environment.json
          metrics/
          plans/
          logs/
          result.md
~~~

This is a suggested layout. Pick storage locations suited to your repositories, ticketing systems, object storage, or knowledge base. Never commit sensitive data to Git merely for convenience.

### Artifact Metadata

Each artifact should carry:
- Artifact ID and file type.
- Associated incident/experiment/run.
- Timestamp and timezone.
- Collection source and tool/version.
- Related query fingerprint or plan ID.
- Time range and metric units.
- Checksum if integrity verification is required.
- Data classification level and retention period.
- Notes on applied transformations or redaction.

Filenames should be stable and searchable. Never use names like `final2-new-latest` lacking a version or run ID.

### Version Control

Put manifests, workload scripts, SQL, migration fixtures, and documentation in version control where appropriate. Every run must reference an exact commit or revision. Large artifacts such as database dumps, traces, or raw metrics can live outside Git, while the manifest stores the URI/object ID and checksum for retrieval.

Never overwrite old runs. When re-running the same experiment, create a new run ID. If scripts or dataset generators change, bump the revision and reference it in the new run.

### Protecting Data and Secrets

Execution plans, query texts, bind parameters, logs, and dumps may contain:
- Emails, phone numbers, addresses, or customer data.
- Tokens, passwords, or connection strings.
- Business identifiers and transaction details.
- Internal schemas or organization-identifying data.

Before storing or sharing:
- Strip secrets and credentials.
- Redact or tokenize sensitive fields.
- Retain bind values only when strictly necessary and approved.
- Restrict access by team and purpose.
- Encrypt in transit and at rest per policy.
- Enforce retention periods and deletion procedures.
- Never place production dumps into personal environments or public repositories.
- Label explicitly whether data is anonymized or synthetic.

Evaluate anonymization against re-identification risk; renaming columns or dropping a few fields does not automatically eliminate risk.

## Incident Investigation Dossier Template

Start with the template below:

~~~markdown
# Incident: INC-YYYY-NNNN - <short title>

## 1. Summary
- Service/database:
- Environment/topology:
- Severity:
- Start/detected/mitigated/resolved:
- Customer or workload impact:
- SLO affected:

## 2. Symptoms and baseline
- p50/p95/p99:
- Throughput:
- Error/timeout rate:
- CPU / memory / I/O:
- Active sessions / pool wait:
- Replication lag:

## 3. Timeline
| Time with timezone | Event | Source | Confidence |

## 4. Recent changes
- Application/deployment:
- Schema/migration/index:
- Database configuration:
- Workload/data changes:

## 5. Hypotheses
| ID | Hypothesis | Expected evidence | Status |

## 6. Evidence
| ID | Artifact | Time window | Source | Limitation |

## 7. Findings
- Confirmed:
- Likely:
- Rejected:
- Inconclusive:

## 8. Actions
| Action | Owner | Change ID | Risk/rollback | Result |

## 9. Verification
- Workload used:
- Before/after metrics:
- Guardrails:
- Observation window:

## 10. Follow-up
- Prevention:
- Monitoring:
- Runbook:
- Owner and due date:
~~~

Adapt this template to your organization's incident process. Do not fill non-applicable sections with guesses; enter `N/A` or `TBD` and explain when needed.

## Experiment Report Template

A result record should include:
- Experiment ID and Run ID.
- Question, hypothesis, and varied variable.
- Commits/revisions of scripts, schemas, and generators.
- Engine/version, driver, topology, and config fingerprint.
- Dataset fingerprint, row counts, and distributions.
- Workload model, query mix, parameters, and concurrency.
- Warm-up/steady-state durations and repetitions.
- Primary metrics, guardrails, and errors.
- Artifact links/checksums.
- Findings, limitations, and next decision.

Example results table:

| Metric | Baseline median | Candidate median | Change | Guardrail |
|---|---:|---:|---:|---|
| Query p95 | 420 ms | 180 ms | -57.1% | Pass |
| Logical reads/call | 18,000 | 4,200 | -76.7% | Pass |
| Insert p95 | 12 ms | 17 ms | +41.7% | Needs review |
| Index size | 0 GB | 6.4 GB | Increased | Within limit |

Numbers illustrate presentation format only, not an actual measurement. When insert p95 climbs, you cannot declare the candidate good merely because query p95 dropped. Evaluate the trade-off against SLOs and read/write ratios.

## Turning Experiments into Reusable Knowledge

### Organize the Library by Problem and Mechanism

Categorize experiments into groups:
- Access paths and index design.
- SQL rewrites and cardinality estimation.
- Joins, sorts, and aggregations.
- Pagination and search queries.
- Transactions, locks, and concurrency.
- Write paths, WAL, and group commit.
- Buffer/cache and memory grants.
- I/O, checkpoints, and storage.
- Connection pools, networking, and drivers.
- Replication lag and read routing.
- Load generators and workload models.

Tag each experiment with engine, version, workload type, data scale, symptom, and mechanism. Tags aid discovery of similar tests without replacing detailed manifests.

### Controlled Reuse

When applying an old experiment to a new environment, verify:
- Does engine/version match?
- Are schemas and indexes equivalent?
- Are data distribution and cardinalities similar?
- Do workload mix and concurrency match?
- Did storage, memory, or topology change?
- Do metrics and success criteria still apply?

Past results are evidence under past conditions, not universal laws. When key conditions differ, re-run the experiment instead of copying conclusions.

### Assessing Knowledge Confidence

Assign each finding a confidence rating:
- **High confidence:** repeated measurements, controlled conditions, multiple consistent evidence sources.
- **Medium confidence:** consistent results, though some variables remained uncontrolled.
- **Low confidence:** sparse data, single run, or significant confounding noise.

Record the last verified date and engine version. Conclusions about an optimizer or configuration parameter may expire after an upgrade. Maintain a review or stale-marking mechanism when environments change.

## Example: Investigating a Query Regression and Saving It as an Experiment

An order history lookup endpoint sees p95 jump from 180 ms to 700 ms after a release. The investigation dossier records:
- Query fingerprint is unchanged while calls rose slightly.
- Logical reads/call jumped from 3,000 to 22,000.
- Actual plan switched from index seek/range scan to a broad scan.
- Estimated rows are many times lower than actual rows.
- Statistics on the status column are stale.
- Database CPU climbed while storage latency stayed flat.

The hypothesis is that cardinality misestimation caused the optimizer to pick a poor access path. The team rebuilds the schema and a dataset with a matching status distribution in a test container/instance, applies migrations, and generates statistics using the same procedure. They then execute runs:
1. Baseline with existing statistics.
2. Candidate after updating statistics.
3. Candidate with an index change if the plan remains unsuitable.
4. Repeat each run with identical query mix and parameters.

Results show updating statistics stabilizes the plan and cuts logical reads. Adding a new index improves reads only marginally further while increasing insert p95. The team keeps the statistics update, defers the new index, and adds alerts for cardinality/reads regressions.

The incident dossier preserves the timeline, query plans, query stats, deployment ID, and decision. The experiment library stores the manifest, dataset generator revision, workload script, runs, and artifacts. When upgrading the engine later, the team can rerun the experiment to check whether the optimizer still picks a sound plan.

This example illustrates linking investigation to experimentation. Decisions must rely on real measurements from your own system; never copy conclusions or thresholds from an example.

## Common Mistakes

- **Recording only conclusions without preserving evidence:** future engineers cannot verify why the team trusted the finding.
- **Mixing facts and hypotheses:** initial guesses get mistaken for confirmed root causes.
- **Not recording rejected hypotheses:** other teams repeat the same failed checks.
- **Missing timelines and timezones:** makes aligning application logs, DB metrics, and deployments difficult.
- **Omitting query fingerprints or plans:** makes it hard to identify which query changed.
- **Recording only database version:** ignores driver, schema, index, statistics, and config details.
- **Using unskewed datasets:** benchmarks pick different plans than production.
- **Omitting cache state:** comparing cold-cache vs. warm-cache invalidates conclusions.
- **Changing multiple variables at once:** prevents knowing which change caused the effect.
- **Measuring only the target metric:** misses write latency, storage, memory, or other workload regressions.
- **Averaging percentiles:** p95s across multiple runs/generators cannot be combined via simple averaging.
- **Overwriting old artifacts:** destroys historical traceability.
- **Not versioning workload scripts:** makes it impossible to know the exact request mix executed.
- **Storing sensitive production data in the library:** creates privacy and security exposure.
- **Assuming old results stay valid forever:** engines, schemas, and workloads evolve.
- **Closing incidents as soon as the primary metric dips:** verify guardrails, concurrent workloads, and a stabilization window.

## Incident Dossier and Experiment Library Checklist

- [ ] Unique Incident ID / Experiment ID / Run ID assigned.
- [ ] Service, database, engine/version, topology, and timezone-aware timestamps recorded.
- [ ] Impact, SLOs, p50/p95/p99, throughput, and errors/timeouts documented.
- [ ] Timeline anchored to sources and confidence levels.
- [ ] Facts, hypotheses, evidence, findings, and actions clearly separated.
- [ ] Relevant query fingerprints, plans, statistics, and wait metrics saved.
- [ ] Deployment, migration, config, and workload changes recorded.
- [ ] Manifest captures engine, driver, schema, dataset, workload, and tool versions.
- [ ] Dataset specifies seed, generator revision, row counts, and distribution profile.
- [ ] Cache state, statistics state, warm-up, and repetitions documented.
- [ ] Each run stores isolated artifacts without overwriting prior runs.
- [ ] Baseline/candidate compared under equivalent conditions.
- [ ] Primary metrics and guardrails cover other workloads.
- [ ] Histograms/percentiles merged properly with sample counts recorded.
- [ ] Limitations, confidence rating, and verification date documented.
- [ ] Secrets redacted, sensitive data protected, and retention enforced.
- [ ] Owners, follow-ups, rollback conditions, and review schedule defined.

## Conclusion

An incident investigation dossier turns emergency firefighting into auditable knowledge; a performance experiment library turns tuning hypotheses into repeatable measurements. Recording clear timelines, facts, hypotheses, evidence, query fingerprints, execution plans, configurations, datasets, and workloads lets teams separate true causation from correlation and recreate the conditions behind observed results.

Version manifests, scripts, schema fixtures, and generators; preserve per-run artifacts; control cache, statistics, concurrency, and resources; evaluate primary metrics alongside guardrails; and protect sensitive data. Reuse past conclusions only when current conditions remain comparable and confidence ratings are explicit. In doing so, every incident and experiment makes future database performance decisions faster, better grounded, and easier to verify.
