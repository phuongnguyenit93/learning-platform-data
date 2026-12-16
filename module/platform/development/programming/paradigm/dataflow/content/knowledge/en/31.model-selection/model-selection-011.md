# Recording Assumptions and Conditions for Changing Models

Choosing a processing model is not a decision that stays right forever. A pipeline may start as synchronous functions inside one process, then evolve into asynchronous dataflow, continuous streaming, or a distributed graph as workload, latency, reliability, or operations change. What matters is knowing **which assumptions the initial decision rested upon, which assumptions are currently verified, and which signals require re-evaluating the model**.

If assumptions live only inside a designer's head, the team typically realizes they broke only after queues spike, p99 breaches SLOs, state balloons, or a business change renders the graph unwieldy. A good decision record turns assumptions into measurable checks, assigns an owner, and specifies actions when conditions no longer hold.

This lesson belongs to the **Model Selection** chapter of the `DATAFLOW_PROGRAMMING` module. It covers creating dataflow decision records, distinguishing facts/assumptions/hypotheses/constraints, setting thresholds for changing models, tracking evidence, managing decision lifecycles, and executing controlled migrations.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish verified facts, assumptions, testable hypotheses, and mandatory constraints.
2. Document why imperative, dataflow, batch, stream, async, reactive, or distributed execution was chosen.
3. Translate assumptions into verifiable metrics, thresholds, and observation windows.
4. Identify triggers indicating the current model no longer satisfies requirements.
5. Distinguish changing the model from parameter tuning or scaling capacity.
6. Author decision records with owners, evidence, review dates, rollback plans, and statuses.
7. Design experiments before switching execution models.
8. Track decisions post-deployment and update them when workloads or requirements change.

## 1. Why Document Assumptions?

Dataflow models are typically chosen based on a workload snapshot at design time: record counts, payload sizes, independent branch counts, statefulness, latency budgets, replayability, and downstream capacity. All of these can change.

For example, a synchronous pipeline handling 200 records per minute can be simple and easy to run. Once a partner starts sending bursts of 20,000 records, that same pipeline holds requests too long, builds backlog, and misses p99. The algorithm is not necessarily wrong; assumptions about arrival rates and concurrency no longer hold.

Documenting assumptions helps:

- Clarify why the model was selected and under which conditions that choice holds.
- Separate real requirements from unverified predictions.
- Identify what to measure after deployment and who monitors it.
- Detect early when workloads or business requirements drift from the design.
- Avoid swapping frameworks over a bad metric that parameter tuning could fix.
- Help future maintainers understand historical choices and their boundaries.
- Ground migration-cost versus expected-benefit comparisons in evidence.

### Model Decisions Have an Expiration Horizon

A decision should be treated as valid within an operating envelope: input types, rates, state sizes, latency, failure rates, dependencies, and operational capabilities. When the system leaves that envelope, the decision must be revisited.

Not every change demands changing the model. Sometimes you only need larger batch sizes, adjusted partitions, operator optimizations, or extra connections. Decision records should specify which signals trigger tuning versus which signals show foundational assumptions broke.

## 2. Distinguishing Facts, Assumptions, Hypotheses, and Constraints

These four categories should not be lumped together under "requirements".

| Type | Meaning | Example | How to Handle |
| --- | --- | --- | --- |
| Fact | Measured or confirmed from a trusted source | Current input averages 5,000 events/s during peak hours | Record source, timestamp, and measurement scope. |
| Assumption | Temporarily treated as true for design, lacking full proof | Bursts will not exceed 2x average for 15 minutes | Attach owner, confidence, and validation method. |
| Hypothesis | Prediction needing experimental verification | Switching to async fan-out will cut p95 by 30% | Define experiment, baseline, and pass/fail criteria. |
| Constraint | Mandatory business/technical/operational condition | Data must be processed within the designated region | Treat as a design boundary; changes require formal approval. |

### Classification Examples

- “Producers send an average of 2 MB/s” is a fact if pulled from broker metrics over a representative window.
- “Load will grow no more than 10% per quarter” is an assumption without an approved forecast or commitment.
- “Adding partitions will scale throughput linearly” is a hypothesis requiring benchmarks; contention and hot keys can disprove it.
- “Acknowledged events must never be lost” is a durability/delivery constraint that must become concrete guarantees and tests.

A number is not automatically a fact. Record measurement method, duration, environment, and reliability. A high-confidence assumption remains an assumption until verified.

## 3. Categories of Assumptions to Record for Dataflow

You do not need to log every implementation detail. Record assumptions that could alter correctness, execution models, capacity, or operational costs.

### Workload and Data Shape

- Events/records per second or per batch; average, peak, bursts, and growth rate.
- Average, p95, and max payload sizes; ratio of large to small records.
- Partition counts, key cardinality, skew, and hot-key ratios.
- Average and max fan-out/fan-in; dependencies per record.
- Rates of malformed, duplicate, late, and out-of-order data.
- Batch sizes, batch intervals, and maximum backfill volume.

### Dependencies and Semantics

- Which branches are independent versus requiring per-key or global ordering.
- Whether dependencies form a DAG or contain feedback/state cycles.
- Whether data can be recomputed or intermediate results must be persisted.
- Whether results are deterministic and sources provide stable versions/snapshots.
- Whether exactly-once effect, at-least-once delivery, or best-effort suffices.
- Whether side effects are idempotent, transactional, or compensatable.

### Time and Latency

- End-to-end latency budgets and p50/p95/p99 SLOs.
- Event time, ingestion time, processing time, and allowed lateness.
- Tolerance for stale data; freshness objectives.
- Deadlines, timers, business calendars, and process lifetimes.
- Late-event ratios and maximum producer lag.

### State and Durability

- State entry counts, bytes, cardinality, and growth rate.
- State TTLs, window retention, join horizons, and cache lifetimes.
- Checkpoint intervals, snapshot sizes, and restore durations.
- RPO/RTO, replay horizons, and source-offset recovery capability.
- Whether workflow state must persist across restarts/deployments.

### Resources and External Dependencies

- CPU quotas, memory limits, network bandwidth, and storage IOPS.
- Database connection pools, API rate limits, broker quotas, and concurrency caps.
- Executor sizes, queue capacities, in-flight limits, and retry budgets.
- Dependencies with fluctuating latency/availability or maintenance windows.

### Operations and Organization

- Who is on call and who owns schemas, graphs, and sources/sinks.
- Observability over queues, lag, watermarks, state, and lineage.
- Maturity of deployments, rollbacks, schema migrations, and incident response.
- Number of services/runtimes to operate and team skill sets.

## 4. Decision Records for Model Selection

A decision record is a concise document capturing context, choice, rationale, assumptions, evidence, and re-evaluation conditions. You can use ADRs (Architecture Decision Records) or an equivalent template in the repository.

A useful record should contain these fields:

| Field | What to Document |
| --- | --- |
| ID and status | Decision identifier, proposed/accepted/superseded/rejected. |
| Context | Problem, graph scope, actors, and related systems. |
| Decision | Selected model and applicability boundaries. |
| Alternatives | Options considered and why they were not chosen. |
| Assumptions | Assumptions with IDs, owners, confidence, and validation methods. |
| Evidence | Metrics, benchmarks, incidents, tests, or contracts supporting the decision. |
| Consequences | Benefits, costs, failure modes, and operational burden. |
| Triggers | Thresholds/observation windows requiring review or model change. |
| Actions | Tuning, experiments, migration, or rollback to execute. |
| Ownership | Person responsible for monitoring and approver for changes. |
| Review date | Scheduled review date or events forcing early review. |

### Sample Decision Record

```yaml
decision_id: ADR-DATAFLOW-014
title: Select batch dataflow for revenue reporting
status: accepted
scope: sales-reporting
decision:
  model: batch-dag
  runtime: in-process
  reason: finite input snapshots, scheduled execution, and replayable
assumptions:
  - id: A1
    statement: peak_input_rate will not exceed 2x baseline
    confidence: medium
    owner: data-platform
    validation: broker metrics during peak hours
  - id: A2
    statement: 30-minute report freshness satisfies business needs
    confidence: high
    owner: product-analytics
    validation: confirm SLA with consumers
evidence:
  - benchmark: benchmark-2026-12
  - metric_window: 30 days
triggers:
  - metric: report_completion_lag_seconds
    condition: above 1800 seconds for 3 consecutive runs
    action: review micro-batch or streaming model
  - event: consumer freshness requirement changes
    action: reopen decision
owner: data-platform
review_date: 2027-03-01
```

Values in this sample merely illustrate structure. Real thresholds must come from your system's actual SLAs, benchmarks, and costs—never copy defaults straight into production.

### Writing Testable Assumptions

A well-written assumption includes:

- **Statement:** what we temporarily treat as true.
- **Scope:** which service, dataset, tenant, graph version, or workload.
- **Metric/observation:** data used to verify.
- **Threshold:** boundary where it remains valid.
- **Window:** duration/sample size to observe.
- **Owner:** who is responsible for verifying.
- **Action:** what to do if the assumption proves false.

Good example: “Over the last 30 days, event-to-sink p99 remains under 5 seconds at 8,000 events/s peak; if p99 exceeds 5 seconds across 3 consecutive 15-minute windows while queues and downstream still have headroom, the Data Platform team benchmarks operator parallelism and re-evaluates synchronous boundaries.”

Weak example: “The system will be fast and load won't be large.” It lacks scope, metrics, thresholds, and actions.

## 5. Assigning Confidence and Risk Levels

Not every assumption warrants the same verification priority. Evaluate along two axes:

- **Confidence:** reliability based on current evidence (low/medium/high).
- **Impact if false:** consequences if the assumption breaks (low/medium/high).

| Confidence | Impact | Priority | Handling |
| --- | --- | --- | --- |
| High | Low | Low | Monitor periodically. |
| Low | Low | Low-medium | Verify opportunistically or before scaling. |
| High | High | Medium | Keep metric guardrails and review when context shifts. |
| Low | High | High | Test early, limit rollout, or design fallbacks. |

A low-confidence/high-impact assumption can completely invalidate a model choice. For instance, not knowing whether a source supports replay while relying on at-least-once replay; verify before depending on that recovery mechanism.

### Risk Register Linked to Decision Records

For each critical assumption, document the failure mode if false, detectability, mitigations, and owner. Avoid maintaining a detached risk register unlinked to concrete decisions or metrics.

## 6. Turning Assumptions into Measurable Thresholds

Model-change thresholds must tie directly to what the system protects. Do not pick a number simply because a metric exists.

### Workload Thresholds

| Assumption | Metrics | Possible Review Trigger |
| --- | --- | --- |
| Batch finishes within operating window | Job duration, schedule lag | Job misses deadline across consecutive runs. |
| Record count stays within capacity | Input rate, queue age, queue depth | Queue age climbs steadily while completion rate lags behind input. |
| Partitions stay reasonably balanced | Per-partition lag/throughput | Specific partitions sustain high lag despite spare cluster capacity. |
| Payloads fit memory budget | p95/max payload bytes, heap, GC | Heap/GC exceeds budget under representative load. |
| Fan-out stays controlled | Child tasks per parent, in-flight count | Fan-out breaches limits and causes bursts/rejections. |

### Latency and Freshness Thresholds

- End-to-end p95/p99 versus SLO.
- Event-to-processing lag and processing-to-sink lag.
- Watermark delay and late-event ratio.
- Batch completion lag versus consumer freshness requirements.
- Time spent queued versus compute time.

### State and Recovery Thresholds

- State bytes/entries versus storage/memory budgets.
- Checkpoint duration and checkpoint failure rate.
- Restore time versus RTO.
- Replay duration versus recovery windows.
- State cleanup lag and rate of expired state still being read.

### Correctness and Business Thresholds

- Duplicate side effects, missing records, or reconciliation mismatches.
- Stale results / version mismatches between graph and consumers.
- Late events exceeding allowed lateness.
- Rejected workflow transitions or rising compensation counts.
- Number of processes requiring manual recovery.

### Operational Thresholds

- Incident frequency, time-to-detect, and time-to-recover.
- Manual steps per deployment/recovery.
- Components needing on-call coverage and failure modes lacking runbooks.
- Compute/storage/network cost per unit of output.

## 7. Picking the Right Trigger: Alert, Tune, or Change Models?

A metric crossing a threshold does not automatically mean switching execution models. Classify responses into three tiers:

| Tier | When | Example Actions |
| --- | --- | --- |
| Observe / alert | Early signs of drift without breaking requirements | Investigate queue age, dependency latency, and data skew. |
| Tune / capacity | Model still fits; parameters/config are suboptimal | Add partitions, adjust batch sizes, optimize operators, tune executors. |
| Re-evaluate / change model | Foundational assumptions broke or correctness/durability cannot be met | Batch → stream, sync → async graph, in-process → distributed, dataflow → hybrid workflow. |

### Examples of Distinction

- Queues grow due to low executor parallelism while dependencies are independent and downstream has headroom: tune workers/partitions first.
- Queues grow because producers continually exceed capacity without backpressure support: review admission, contracts, and possibly adopt streaming flow control.
- p99 spikes due to a slow SQL query: optimize the query/connection pool before distributing the graph.
- A process must survive multi-day restarts yet lives only in in-memory futures: this is a durability mismatch; adopt durable workflow/job state.
- Business rules require approvals and compensation while logic is scattered across callbacks: evaluate separating a workflow boundary.

### Triggers Must Specify Actions

A good trigger answers three questions: which condition occurs, over what duration/sample size, and who acts. “Review if the system gets slow” is not an actionable operational trigger.

## 8. Avoiding Noisy Triggers and Overreacting

Metrics fluctuate by hour, day, campaigns, and maintenance windows. Changing configurations or models on every threshold blip causes constant churn without solid evidence.

### Use Windows and Signal Persistence

- Require threshold breaches across consecutive windows instead of a single sample.
- Compare matching timeframes (weekday/weekend, peak/off-peak) for cyclic workloads.
- Use percentiles and distributions, not averages alone.
- Separate transient spikes from sustained saturation.
- Require a minimum request/record volume before treating p99 as statistically meaningful.

### Hysteresis

Set distinct activation and recovery thresholds to prevent flip-flopping. For instance, open a review only when queue age exceeds 10 seconds across three 5-minute windows; once mitigated, consider it stabilized only after queue age stays under 4 seconds for six consecutive windows. These numbers illustrate hysteresis design, not universal defaults.

### Combining Multiple Signals

A trigger can require simultaneous conditions:

```text
REVIEW if:
  p99_latency > SLO across 3 consecutive windows
  AND queue_age is rising
  AND downstream_latency does not explain most of the delay
  AND current tuning has hit the capacity budget
```

This avoids switching models when the true culprit is an external dependency or a single code regression.

### Do Not Use High-Cardinality Metrics in Aggregate Triggers

Operational triggers should rely on metrics aggregated by operator, partition group, tenant tier, or dependency. Event IDs and user IDs belong in investigative logs/traces; do not put them in metric labels.

## 9. Change Conditions Along Each Model Axis

Each transition type requires different triggers. Document which assumption broke and which limitation the replacement model solves.

### Imperative Pipeline → Dataflow Graph

Consider when:

- Independent branches multiply and require complex nested callbacks/conditions.
- Runtime is dominated by dependency chains with clear parallelization opportunities.
- Multiple consumers share intermediate results or need node-level caching/recomputation.
- Per-stage lineage, retries, or scheduling observability is needed.
- Changing one step routinely forces rewriting multiple control-flow paths.

Do not switch merely because two functions can run in parallel. With few dependencies, short runtimes, and no need for a dedicated scheduler, imperative code often stays easier to maintain.

### Synchronous → Asynchronous Composition

Consider when:

- I/O latency dominates runtime and independent dependencies can overlap.
- Request threads sit blocked waiting on remote calls, capping throughput.
- Fan-out/fan-in is cleanly expressible via futures/continuations without blocking.
- Appropriate executors, cancellation, timeouts, admission control, and error policies exist.

Do not switch solely to reduce thread counts. Async complicates error propagation, tracing, cancellation, and lifecycles; for small CPU work or strict sequential order, sync may be superior.

### Batch → Micro-Batch / Stream

Consider when:

- Freshness requirements sustainably drop below the current batch interval.
- Batches repeatedly miss deadlines despite compute and I/O optimizations.
- Consumers must react to events before the next batch cycle.
- Event time, late-event policies, state TTLs, replay, and backpressure can be defined.

Keep batch if inputs are finite snapshots, consumers accept current freshness, and streaming state/operational costs outweigh gains.

### In-Process → Distributed Dataflow

Consider when:

- One process cannot fit CPU/memory/network budgets after reasonable optimization and vertical scaling.
- Independent partitions can be distributed without breaking ordering/consistency.
- Fault isolation or per-stage/per-resource scale-out is needed.
- Data and compute can partition/rebalance, with clear checkpoint and recovery semantics.

Do not distribute simply because record counts rise. Networking, serialization, coordination, checkpoints, and operations can raise latency and cost. If hot keys or global state are the bottleneck, adding nodes will not fix it on its own.

### Dataflow → Hybrid Workflow + Dataflow

Consider when:

- Next steps depend on approvals, policy decisions, human actions, timers, or business state.
- Processes must survive restarts/deployments and support pause/resume/manual intervention.
- Side effects need compensation or process-level auditing.
- Callback graphs hold business lifecycles in memory or branching logic becomes untraceable.

Workflows should own business state; dataflow owns computation graphs and data-processing state. Define contracts with process IDs, input versions, result statuses, idempotency keys, and lineage references.

## 10. Decision Record Example: Revenue Reporting

### Initial Context

A team builds a per-store revenue report. The source produces nightly snapshot files; the graph reads files, validates, normalizes, groups by store/day, enriches catalog/exchange rates, and writes to a reporting table. Consumers accept results before 06:00.

The initial decision is a batch DAG running in one runtime. Key assumptions:

| ID | Assumption | Initial Evidence | Owner |
| --- | --- | --- | --- |
| A1 | Inputs close as daily snapshots | Source contract and manifest | Source team |
| A2 | Report finishes within 20 minutes | 30-day data benchmark | Data platform |
| A3 | Consumers only need results before 06:00 | Consumer SLA | Product analytics |
| A4 | Snapshots can be replayed on job failure | Object store retention and read permissions | Data platform |
| A5 | Group keys distribute reasonably evenly | Key histogram analysis | Analytics engineering |

### Review Conditions

- Job completion p95 exceeds 20 minutes for 5 consecutive runs.
- Job risks missing 06:00 for two consecutive days.
- Consumers tighten freshness requirements to updates under 2 minutes.
- Snapshots stop closing or sources begin emitting continuous events.
- A hot store/partition creates stragglers unresolvable via repartitioning/local combining.

### Actions by Trigger

| Trigger | First Step | When to Change Models |
| --- | --- | --- |
| Job slow while CPU stays low | Profile I/O, queries, and object-store latency | Only if dependency/latency patterns require broader async or parallel I/O. |
| One slow partition | Inspect skew, keys, and partition strategy | If rebalancing/scale-out is required, evaluate a distributed graph. |
| Job misses deadline due to steady input growth | Benchmark chunks, workers, and incremental processing | If batch can no longer meet freshness/deadlines post-tuning, move to micro-batch/stream. |
| Consumers require < 2-minute freshness | Verify event sources and event-time semantics | Switch to streaming if sources, state, replay, and operations are ready. |

The new decision should not say “switch to streaming because data is big”. Record which assumption broke, which evidence proves batch can no longer satisfy requirements, and what new costs are accepted.

## 11. Expressing Triggers via Metrics and Events

Not every model-change condition appears as a metric. There are three trigger categories:

| Category | Examples | Detection |
| --- | --- | --- |
| Quantitative triggers | p99, queue age, state bytes, checkpoint duration, cost/output | Metrics, SLO dashboards, capacity reports. |
| Qualitative / contract triggers | Consumers demand new freshness, sources change delivery semantics, human approvals added | Contract reviews, product changes, architecture reviews. |
| Failure / incident triggers | Data loss, restore missing RTO, retried duplicate side effects, rising manual recovery | Incidents/postmortems, recovery drills, reconciliations. |

### Mapping Metrics to Assumptions

| Assumption | Metrics / Evidence | Example Trigger |
| --- | --- | --- |
| Input bursts stay within capacity | `input_rate`, `queue_age`, `queue_depth` | Queue age exceeds SLO over multiple windows while completion rate trails input rate. |
| Batch meets freshness | `batch_completion_lag_seconds` | Job repeatedly fails to complete before deadline. |
| State stays within budget | `state_bytes`, `state_entries`, `checkpoint_duration` | State grows continuously and checkpoints breach RTO budget. |
| Partitions stay balanced | `partition_lag`, `records_per_partition` | One partition sustains lag while others stay idle. |
| Async overlaps I/O | `dependency_latency`, `request_thread_occupancy`, `p99` | Workers remain occupied waiting on I/O and latency SLO breaches. |
| Workflow does not need durable state | `process_restart_loss`, `manual_replay_count` | Processes must resume across restarts while current state is non-durable. |

Use stable metric names, explicit units, scopes, and bounded-cardinality labels. Every trigger should link to a dashboard/runbook or an owner who can investigate.

### Event-Based Triggers

Certain events must open a decision review even when current metrics look healthy:

- Business contracts alter SLAs/freshness or mandate new approvals/audits.
- Sources switch from snapshot files to continuous events.
- Downstream deprecates batch APIs or imposes new rate limits.
- Retention/residency regulations force relocating state storage.
- Team ownership or on-call capabilities shift significantly.
- Runtimes/libraries hit end-of-support or vulnerabilities affecting the execution model.

## 12. Hysteresis, Escalation, and Non-Automatic Decisions

Triggers should open a review, not automatically swap architectures. Model changes carry new schemas, checkpoints, deployments, costs, and semantics.

### Three Escalation Levels

1. **Watch:** metrics approach thresholds; increase monitoring or check data quality.
2. **Review:** thresholds remain breached long enough / across enough samples; owners analyze root cause and decide between tuning or changing models.
3. **Migration:** approved decision exists, experiments pass criteria, and rollback plans are ready.

### Example Decision State Transitions

```mermaid
stateDiagram-v2
    [*] --> Proposed
    Proposed --> Accepted: evidence and owner approved
    Accepted --> Watch: trigger approaches
    Watch --> Accepted: signal recovers
    Watch --> Review: threshold sustained
    Review --> Accepted: tune is sufficient
    Review --> Migration: model mismatch confirmed
    Migration --> Superseded: new model validated
    Migration --> Accepted: rollback
    Superseded --> [*]
```

### Hysteresis for Reviews and Recovery

If a trigger fires when p99 crosses 2 seconds, do not close the review the moment p99 dips to 1.99 seconds for one minute. Use a lower recovery threshold, a longer stabilization window, and confirm related guardrails also recover.

Escalation thresholds should match risk severity. A durability violation or cross-tenant correctness bug may demand immediate action; a brief latency spike may require only observation.

## 13. Distinguishing Model Changes from Tuning

Before switching models, inspect layers in order:

| Layer | Question | Example Adjustments |
| --- | --- | --- |
| Code / algorithm | Are there inefficient algorithms or queries? | Indexing, vectorization, avoiding recomputation, cutting allocations. |
| Operator tuning | Are granularity, batching, buffers, or parallelism right? | Chunk sizes, batch sizes, partition counts, operator fusion. |
| Resource / capacity | Is the system starved of CPU, memory, connections, or quotas? | Scale workers within budget, adjust pool/limit settings safely. |
| Topology / model | Have assumptions about dependencies, time, durability, or ownership failed? | Batch → stream, in-process → distributed, dataflow → hybrid workflow. |

If adding workers merely moves the bottleneck to the database, the model might not need changing. If every reasonable tuning fails to meet freshness because batch waits on scheduled snapshots, requirements and the model no longer align.

### Signs of Model Mismatch

- New requirements cannot be expressed safely with current abstractions.
- Correctness requires a form of state/durability the current runtime lacks.
- Workload shape fundamentally shifts: finite to continuous, single-process to partitioned multi-node.
- Business state/approvals/compensation become central to the flow.
- Cost of workarounds, glue code, and manual operations exceeds migration cost.

### Insufficient Evidence to Change Models

- A single benchmark unrepresentative of production workloads.
- A queue or CPU spike limited to a maintenance window.
- A query or operator not yet profiled or optimized.
- Capacity not yet configured up to allocated quotas.
- Dashboards missing metrics so the root cause remains unknown.

## 14. Experimenting Before Making Changes

Every proposal to switch models should have an experiment capable of falsifying the hypothesis, not just a happy-path demo.

### Designing the Experiment

1. Record the baseline: identical inputs, schemas, output semantics, delivery guarantees, and resource budgets.
2. Select representative workloads: average, peak, bursts, skew, large payloads, and late events where applicable.
3. Define metrics: throughput, p95/p99, queue age, memory, state, recovery time, and cost/output.
4. Inject failures: worker restarts, downstream timeouts, duplicates, partial commits, and backpressure.
5. Run the candidate model in shadow/canary or an isolated environment.
6. Compare correctness first, then performance/cost.
7. Document limitations and failing cases; do not keep only the best run.

### Pass/Fail Criteria Table

| Criterion | Baseline | Candidate | Pass Condition |
| --- | --- | --- | --- |
| Output correctness | Current output | Candidate output | Matches approved business invariants and tolerances. |
| p99 latency | Measured prod/test | Measured on same workload | Meets SLO without degrading other consumers. |
| Throughput | Current input rate | Candidate capacity | Hits peak/burst targets with headroom. |
| Memory / state | Heap and state bytes | Candidate usage | Fits budget with stable cleanup. |
| Recovery | Current restore/replay | Candidate recovery | Meets RPO/RTO without duplicate side effects. |
| Operability | Current runbooks/on-call | Candidate burden | Metrics, alerts, rollback, and owners in place. |
| Cost | Cost per output | Candidate cost | Benefits justify migration/operational costs. |

### Do Not Compare Across Different Semantics

A streaming candidate may show lower latency than batch yet produce provisional outputs, late corrections, or different delivery semantics. Comparisons must weigh freshness, finality, duplicates, ordering, recovery, and operational costs. “Faster” does not mean “equivalent”.

## 15. Migration Plan When Assumptions Break

Once a model change is approved, break migration into observable, reversible steps.

### Recommended Sequence

1. **Re-state decision:** document old assumptions, diverging evidence, new requirements, and goals of the replacement model.
2. **Define semantic contract:** finalize ordering, delivery, replay, state, time, output finality, and side effects.
3. **Map components:** sources, operators, state stores, checkpoints, sinks, workflow boundaries, and observability.
4. **Plan data/state migration:** schema versions, snapshots, backfills, dual-read/dual-write, or replay strategies.
5. **Build candidate:** implement for representative workloads with dedicated capacity.
6. **Shadow/canary:** compare outputs, latency, resources, and failure behavior before shifting full traffic.
7. **Cutover:** shift by partition/tenant/traffic slice with explicit checkpoints/offsets.
8. **Observe:** monitor guardrails, reconciliation, duplicates, lag, and costs.
9. **Retire old path:** only after the rollback window closes and data/state are verified.
10. **Supersede decision:** update the old record to point to the new decision and record the rationale.

### What Must Remain Compatible

- Event/schema versions and serialization compatibility.
- Key/partition mappings and ordering guarantees.
- Idempotency keys and sink commit semantics.
- Checkpoint/savepoint formats or state rebuild procedures.
- Offset/replay boundaries to avoid losing or double-processing records.
- Correlation/lineage connecting old and new executions.

### Controlled Dual-Run

Running both models concurrently helps comparison yet can double side effects. Candidates should write to shadow sinks, read-only outputs, or isolated namespaces. If both write to production, enforce strict ownership/cutover rules and idempotency; never let two pipelines commit the same event twice.

## 16. Rollback and Migration Halting Conditions

Migrations need a rollback plan before canarying—do not wait for an outage to invent a retreat path.

### Rollback Triggers

- Output mismatches exceed tolerance or invariants break.
- Duplicate/missing side effects appear.
- Candidate misses p99/throughput/cost guardrails during the evaluation window.
- Checkpoint/restore or replay misses RPO/RTO.
- Queues/state grow uncontrollably or downstream overloads.
- On-call cannot diagnose or recover failures using runbooks.

### Rollback Must Be Executable

- Know which traffic/partitions shifted and their latest offsets/versions.
- Can stop the candidate without losing committed data.
- Sinks support idempotency/reconciliation for already-written outputs.
- New state can be discarded, rebuilt, or migrated back per plan.
- The old path retains sufficient capacity to serve rollback throughout the committed window.
- Authorized personnel are designated to decide and execute rollback.

Rollback is not always “flip back to old code”. If the candidate wrote new state/formats or emitted irreversible side effects, forward-fixes or compensations may be required. Document this limit in the decision record.

## 17. Versioning and Decision Lifecycle Management

A decision record is a living document, yet decision history must remain intact. When conditions change, create a revision or new decision rather than silently rewriting old rationale.

### Suggested Statuses

| Status | Meaning |
| --- | --- |
| Proposed | Gathering evidence and alternatives. |
| Accepted | Approved and currently active. |
| Watch | One or more assumptions nearing thresholds. |
| Under review | Trigger occurred; currently analyzing. |
| Superseded | Replaced by a new decision; keep link to new record. |
| Rejected | Evaluated but not chosen. |
| Deprecated | No longer applies to current scope. |

### What to Update During Reviews

- Which assumptions still hold, broke, or lack data.
- New metrics/evidence and measurement timestamps.
- Which triggers fired and which actions were taken.
- Whether to tune, experiment, migrate, or accept risk.
- Updated owner, review date, and decision status.

### Scheduled and Event-Driven Reviews

Set a review cadence matching the pace of change: after major rollouts, after peak seasons, when adding sources/consumers, on SLA changes, post-incident, or on architectural cycles. Do not wait for scheduled reviews if a severe correctness/durability trigger fires; high-risk events must open a review immediately.

## 18. Ownership and Accountability

Decision records without owners become stale documents nobody updates.

| Role | Responsibility |
| --- | --- |
| Decision owner | Accountable for the selection, reviews, and record updates. |
| Data/platform owner | Provides metrics, benchmarks, capacity, and runtime constraints. |
| Domain/product owner | Confirms freshness, correctness, business state, and SLAs. |
| Source/sink owner | Confirms schemas, delivery, replay, rate limits, and commit semantics. |
| SRE/operations | Confirms alerts, runbooks, recovery, on-call, and rollback readiness. |
| Security/data governance | Confirms access, retention, residency, and audit constraints when applicable. |

One person may wear multiple hats in small teams, yet sign-off responsibility for requirements and operations must still be explicit. Assumptions owned by external services should be confirmed by their owners rather than guessed by the dataflow team.

## 19. Common Mistakes When Recording Assumptions

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Writing assumptions as facts | Readers do not see what remains unverified | Tag type, confidence, source, and owner. |
| Recording only average workload | Misses bursts, skew, and tail latency | Record peaks, p95/p99, payload distributions, and load windows. |
| Lacking quantitative triggers | Unclear when a review is required | Attach metrics, thresholds, durations, and actions. |
| Single-metric triggers | Switching models for the wrong root cause | Combine queues, dependency latency, capacity, and correctness. |
| Auto-migrating on every threshold breach | Constant churn and risk | Triggers open reviews; migrations need evidence/approval. |
| Omitting alternatives | Trade-offs and rejection reasons are lost | Document at least the closest alternative and its costs. |
| Omitting assumption owners | Nobody verifies external dependencies | Assign owners across source/domain/platform teams. |
| No review date | Stale decisions outlive their context | Review on schedule and event triggers. |
| No rollback plan | Migrations cannot safely revert | Define offset/state/side-effect handling and rollback windows. |
| Comparing candidates with differing semantics | Choosing on latency while breaking correctness | Compare equivalent delivery, ordering, finality, and recovery guarantees. |
| Using unique IDs in metric labels | Cardinality explodes and overloads monitoring | Keep IDs in logs/traces; use bounded dimensions in metrics. |

## 20. Checklist for an Operable Decision Record

**Context and Choice**

- [ ] System goal, scope, and consumers are described.
- [ ] Data dependencies and business control dependencies are distinguished.
- [ ] Chosen model, alternatives, and rejection reasons are recorded.
- [ ] Boundaries for sources, graphs, state, sinks, and workflows are defined.

**Assumptions and Evidence**

- [ ] Every assumption has an ID, statement, scope, confidence, and owner.
- [ ] Facts cite sources, timeframes, and measurement methods.
- [ ] Hypotheses specify experiments and pass/fail criteria.
- [ ] Constraints name owners/authorities and compliance checks.
- [ ] Impact if an assumption fails has been assessed.

**Triggers and Responses**

- [ ] Triggers include metrics/events, thresholds, windows, and actions.
- [ ] Hysteresis or rules prevent false positives.
- [ ] Observe, tune/capacity, and model change are distinguished.
- [ ] Owners and links to dashboards/runbooks exist.

**Migration and Lifecycle**

- [ ] Experiments use representative workloads and semantics.
- [ ] Shadow/canary, cutover, and reconciliation plans exist.
- [ ] Rollback triggers, state/offset plans, and rollback owners exist.
- [ ] Review dates, statuses, and links to superseding decisions exist.

## 21. Short Template for Design Reviews

The short template below can be used in pull requests or architecture reviews when changing models:

```text
DECISION:
  Which model is chosen, and for what scope?

WHY NOW:
  Which requirement or trigger prompted re-evaluation?

ASSUMPTIONS:
  A1: Statement | confidence | owner | evidence
  A2: Statement | confidence | owner | evidence

CURRENT EVIDENCE:
  Baseline, workload window, p95/p99, throughput, state, failures

TRIGGER:
  Metric/event + threshold + duration/sample + action

ALTERNATIVES:
  Tune current model | candidate model A | candidate model B

MIGRATION:
  Experiment, semantic compatibility, canary, cutover

ROLLBACK:
  Trigger, offset/state handling, side-effect reconciliation, owner

REVIEW:
  Decision owner, review date, status, superseding record
```

A short template does not replace a full decision record for high-impact changes. It helps reviews spot missing evidence or triggers before deployment.

## 22. Self-Check Exercises

**Question 1.** How does a fact differ from an assumption?

**Answer:** A fact has been measured/confirmed with a specific source and scope; an assumption is temporarily treated as true for design and must be monitored and verified.

**Question 2.** Is “The system will handle large loads” a good assumption?

**Answer:** No. Input rates, peaks/bursts, payload sizes, measurement windows, thresholds, owners, and breach actions must be specified.

**Question 3.** Why is a single p99 SLO breach insufficient to automatically change models?

**Answer:** It could be a transient spike or downstream incident. Windows, sample sizes, dependency metrics, and root-cause analysis are needed; triggers typically open a review.

**Question 4.** When should batch be evaluated for moving to streaming?

**Answer:** When freshness requirements drop below the batch interval or batches repeatedly miss deadlines after tuning, and the system has suitable event time, state, replay, backpressure, and operational readiness.

**Question 5.** If p99 is high due to a slow database query, should dataflow be distributed immediately?

**Answer:** No. Profile/optimize the query and connections/capacity first; distributing the graph will not fix a database bottleneck.

**Question 6.** What must a decision record include besides the chosen model?

**Answer:** Context, alternatives, assumptions, evidence, consequences, triggers, actions, owners, review date, and rollback plan.

**Question 7.** How does hysteresis help triggers?

**Answer:** It establishes separate activation and recovery thresholds, preventing repeated reviews/scaling/rollbacks from metrics oscillating around one threshold.

**Question 8.** Why must correctness be verified before comparing candidate performance?

**Answer:** A candidate might be faster yet alter ordering, finality, duplicates, delivery, or recovery semantics; performance never compensates for wrong results.

**Question 9.** When should `CompletableFuture` be replaced with a durable workflow?

**Answer:** When processes must survive restarts/deployments, wait hours/days for approvals/timers, support pause/resume, or require auditing and compensation that in-memory futures do not provide.

**Question 10.** Who should own assumptions regarding a downstream API's rate limit?

**Answer:** The API/service owner confirms the contract; the dataflow decision owner ties that assumption to concurrency limits and review triggers.

## Key Takeaways

- A model fits only within its envelope of assumptions regarding workload, dependencies, time, state, durability, resources, and operations.
- Distinguish facts, assumptions, hypotheses, and constraints; document sources, confidence, owners, and validation methods.
- Decision records require context, choice, alternatives, evidence, consequences, triggers, actions, owners, and review dates.
- Triggers must specify metrics/events, thresholds, windows/sample sizes, and concrete actions.
- Use multiple signals and hysteresis to avoid reacting to spikes or noisy metrics.
- Distinguish observe, tune/capacity, and model change; verify bottlenecks before migrating.
- Requirement shifts such as freshness, durability, approvals, or event continuity can invalidate foundational assumptions.
- Candidates must be verified with equivalent workloads and semantics, including failure/recovery and cost/operability.
- Migrations require shadow/canary testing, state/offset plans, reconciliation, and rollback triggers.
- Decision records need owners and must be reviewed when triggers fire or context changes.

A good model choice is not one that never changes. It is one with **explicit assumptions, verifiable evidence, and transition conditions agreed upon before the system exceeds safe limits**.
