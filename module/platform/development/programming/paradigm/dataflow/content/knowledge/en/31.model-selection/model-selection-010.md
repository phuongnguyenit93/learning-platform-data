# Evaluating Operational Cost and Solution Explainability

Choosing a dataflow model is not merely choosing an API to wire processing steps together. That model determines how many resources the system consumes, which components the team must operate, how incidents are recovered, and whether engineers can explain why a record traversed a particular execution path.

A solution that runs fast in a small benchmark can still prove costly in production if it requires multiple workers, state backends, checkpoint storage, dashboards, and on-call staffing. Conversely, a simple graph may be easy to explain yet fail to meet throughput, backpressure, or recovery needs as load rises. Evaluation must therefore weigh total cost of ownership (TCO), operability, observability, and pipeline behavioral explainability together.

This lesson belongs to the **Model Selection** chapter of the DATAFLOW_PROGRAMMING module. The comparison scope covers local dataflow using `CompletableFuture`, streaming pipelines using Reactive Streams/`Flow`, and distributed dataflow with schedulers, state, checkpoints, and recovery mechanisms. This is a decision framework; illustrative scores and workloads must be replaced with measurements from your real system.

## 1. Evaluation Objectives

After this lesson, learners will be able to:
- Distinguish initial build cost from long-term operational cost.
- Construct a TCO model covering compute, memory, network, storage, observability, on-call, and failure recovery.
- Assess explainability using graphs, data lineage, traces, state transitions, and replay.
- Compare dataflow models using the same workload and identical criteria.
- Use hard constraints to eliminate solutions failing SLOs or recovery objectives.
- Compute weighted scores, run sensitivity analyses, and document assumptions.
- Make decisions that can be verified after deployment.

## 2. What Does Explainability Mean in Dataflow Engineering?

In this lesson, **explainability** means the ability to answer operational and technical questions about a pipeline run:
- Which source did this record come from, which schema/version did it carry, and which operators did it traverse?
- Why did operator B run only after A completed or emitted data?
- Why was a record delayed, dropped, retried, or routed to a dead-letter path?
- Which task holds a large backlog, state, or memory footprint?
- From which inputs and by which rules was an aggregate result computed?
- After a restart, from which checkpoint did the pipeline recover and which records could be replayed?
- How do changes to configuration, partitioning, or schemas affect outputs?

This is not about explaining a machine learning model's predictions. It focuses on dependencies, data flow, state, execution schedules, data provenance, and the causes of outcomes.

## 3. Models to Compare Side by Side

| Model | Execution Organization | Primary Operational Components |
|---|---|---|
| `CompletableFuture` / local DAG | Asynchronous stages in one process, dependencies linked via futures | Executors, thread pools, queues, timeouts, application metrics |
| Reactive Streams / `Flow` | Publishers emit data per Subscriber demand, with backpressure | Publisher/subscriber lifecycles, demand, bounded buffers, schedulers, cancellation |
| Distributed dataflow | Graph executes across multiple tasks/workers with partitioning, state, and recovery | Coordinators, workers, network shuffles, state backends, checkpoints, storage, deployment, and monitoring |

These architectural options can be combined. One service might use `CompletableFuture` for I/O fan-out, Reactive Streams for backpressured ingress, and then publish data to distributed dataflow for large-scale stateful processing. When comparing, define clear boundaries for each solution so components are neither omitted nor double-counted.

## 4. Separating Build Cost from Operational Cost

Build cost typically covers design, coding, migration, testing, training, and integration. Operational costs recur throughout the lifecycle:
- Compute, memory, storage, and network infrastructure.
- State, checkpoints, backups, retention, and restoration.
- Logging, metrics, tracing, dashboards, and alerts.
- On-call rotation, incident handling, capacity planning, and upgrades.
- Schema management, compatibility, replay, and data corrections.
- Security, secrets, access control, and auditing.
- Cost of outages, corrupted data, or prolonged recovery.

Do not equate low infrastructure bills with low TCO. A self-managed pipeline may save on compute yet burn many engineering hours handling retries, rebalancing, state corruption, or backpressure.

## 5. Total Cost of Ownership (TCO) Model

A simple model over an evaluation horizon of `H` months:

\[TCO_H = C_{build} + H(C_{infra}+C_{ops}+C_{obs}+C_{support}+C_{risk})\]

Where:
- `C_build`: initial design, development, integration, and migration cost.
- `C_infra`: compute, memory, storage, network, licenses, and managed services.
- `C_ops`: on-call time, upgrades, capacity planning, incidents, and maintenance.
- `C_obs`: metrics, logs, traces, dashboards, retention, and telemetry pipelines.
- `C_support`: training, platform support, schema governance, and release processes.
- `C_risk`: expected monthly risk cost from downtime, data loss, duplicate side effects, or slow recovery.

Units can be currency, engineering hours, or converted into a common monetary unit. When converting engineering hours, use a consistent fully loaded rate and avoid double-counting the same hours in both `C_ops` and `C_support`.

## 6. Calculating Infrastructure Costs by Workload

Do not estimate resources solely from records per second. Measure:
- Average, peak, and burst arrival rates and burst durations.
- Serialized and in-memory retained record sizes.
- CPU time per record and cost distribution across keys.
- In-flight requests and dependency latencies.
- State bytes per key/window and state growth rate.
- Queue/buffer capacities, checkpoint sizes, and recovery throughput.
- Shuffle bytes, network fan-out, and sink throughput.

For instance, two pipelines each receiving 50,000 records/s can have vastly different costs. A pipeline that merely maps a single field can be CPU-light; a pipeline joining two streams, retaining state across millions of keys, and checkpointing continuously demands far more memory, network, and storage.

## 7. Costs of `CompletableFuture` and Local DAGs

Operational advantages:
- Usually needs only one application deployment and properly configured executors.
- Needs no cluster coordinator or distributed state backend if state stays in-process.
- Can reuse existing service logs, metrics, and tracing.
- Easy to run local integration tests and reproduce a small graph.

Costs/risks to include:
- Thread pools, queues, and connection pools must be sized, bounded, and monitored.
- A future does not automatically propagate backpressure upstream; unbounded fan-out can spawn excessive tasks or requests.
- Process restarts can lose in-flight work without durable sources/offsets and idempotent sinks.
- Timeouts/cancellation must propagate explicitly; cancelling a future does not automatically roll back remote side effects.
- As graphs grow, callback chains and exception paths become hard to read without stage naming and correlation context.

Local DAGs typically yield low TCO for moderate workloads, short-lived state, and a single deployment boundary. Costs escalate quickly if the team builds custom durable queues, retries, checkpoints, distributed coordination, or replay capabilities that platforms already provide.

## 8. Costs of Reactive Streams

Reactive Streams provides a demand/backpressure protocol between Publisher and Subscriber. This lets a pipeline regulate emission rates and avoid pushing data into consumers faster than they can process.

Operational advantages:
- Demand (`request(n)`) and bounded buffers make flow control explicit.
- Transformations/filters/merges compose cleanly along streams.
- Cancellation and error signals are built into the protocol.
- Fits continuous ingress, async I/O, and workloads requiring rate regulation.

Costs/risks to include:
- The team must understand demand, subscription lifecycles, terminal signals, and thread boundaries.
- Buffers can exist across multiple operators; a single unbounded buffer defeats backpressure benefits.
- One slow Subscriber can bottleneck the pipeline; monitor request rates, queue depths, and downstream latency.
- Debugging async callbacks requires correlation IDs, trace context, and operator naming.
- Reactive Streams does not inherently provide durable state, distributed checkpoints, or exactly-once side effects.

Reactive Streams lowers memory/overload risks while adding learning curves, instrumentation needs, and stream-lifecycle operations.

## 9. Costs of Distributed Dataflow

Distributed dataflow fits when scale-out, partitioning, stateful processing, checkpoints/recovery, or multiple high-volume streams are needed.

Advantages:
- Can scale parallelism and distribute workloads across workers.
- Built-in platform support for partitioning, shuffling, state, and checkpoints.
- Recovery and replay can integrate with source/sink connectors.
- Can decouple heavy compute from request-serving services.

Costs/risks:
- Multiple components to deploy, upgrade, configure, and monitor.
- Shuffling introduces network, serialization, and storage costs.
- State backends, checkpoints, and recovery create baseline overhead even at low throughput.
- Partition skew can leave one task hot even when cluster resources remain idle.
- Debugging requires stitching traces across coordinators, workers, partitions, checkpoints, and sinks.
- Schema evolution, connector compatibility, savepoints, and rolling upgrades require formal processes.

Distributed costs are typically justified when scale, state, or recovery requirements exceed a single process. For small workloads, a cluster imposes fixed costs and complexity exceeding its benefits.

## 10. Comparing Operational Costs by Category

| Category | Local DAG | Reactive Streams | Distributed Dataflow |
|---|---|---|---|
| Compute | One or a few service instances | Service instances and schedulers/executors | Scale-out workers/tasks and coordinators |
| Memory | Heap, in-flight futures, local caches | Heap, operator buffers, and queues | Worker heap/off-heap, state, and network buffers |
| Network | Mostly dependency/sink calls | Dependency calls and stream transport | Network shuffles, sources/sinks, and control plane |
| Durable state | Custom DB/cache integration if needed | Usually requires external storage | State backends/checkpoints may be platform-managed |
| Recovery | Service and source retries/restarts | Stream retries/cancellation; durability still must be designed | Checkpoints, restores, replay, and failover |
| Observability | Application traces/logs/metrics | Plus demand, queue, and operator metrics | Plus job/task/partition/checkpoint/shuffle metrics |
| On-call | Fewer components | Must understand stream lifecycles | Requires distributed-platform operational capability |

No column is always cheapest. Populate each cell with real measurements from your workload and deployment scale.

## 11. Observability Costs

Observability both adds cost and cuts investigation time. Account for:
- Span/record volume and sampling rates.
- Log volume, retention, and indexing/search costs.
- Metric label cardinality.
- Dashboards, alert rules, and telemetry storage.
- Hot-path instrumentation overhead.
- Engineering hours needed to find incident root causes.

Insufficient traces prolong incidents; overly verbose traces explode telemetry costs and cardinality. Choose observability depth according to the questions you must answer, rather than collecting every field at every stage.

## 12. Measuring Explainability Across Dimensions

Evaluate explainability using verifiable evidence:

| Evaluation Dimension | Required Evidence | Verification Question |
|---|---|---|
| Graph clarity | DAG/stream topology with clear stage and edge names | Are dependencies and fan-out/fan-in visible? |
| Data provenance | Source ID, event ID, schema version, lineage | Can an output be traced back to its inputs? |
| Execution trace | Traces/spans across operators and external calls | Can the stage causing latency be pinpointed? |
| State visibility | State size, keys/windows, checkpoint metadata | Can you tell where state lives and why it grows? |
| Flow control | Demand, queue depth, backpressure signals | Can you explain why a source slowed down? |
| Failure semantics | Retry counts, error categories, DLQ, recovery points | Can transient vs. permanent errors be distinguished? |
| Deterministic replay | Input snapshots, versions, seeds/configs, and replay procedures | Can a run's output be reproduced? |
| Change impact | Schema/graph/config versions and deployment history | Can you tell which change altered outputs? |

## 13. Explainability Scoring Rubric

Use a consistent 1–5 scale:

| Score | Level | Interpretation |
|---:|---|---|
| 1 | Very weak | Cannot trace a record's path; incidents rely mostly on guesswork |
| 2 | Weak | Fragmented logs lacking correlation, state, or replay context |
| 3 | Acceptable | Basic graph, metrics, and logs exist; some failure paths remain hard to reproduce |
| 4 | Good | Cross-stage traces/provenance, observable state and retries; documented replay procedures |
| 5 | Excellent | Explicit lineage/versioning, policy-complete traces, deterministic replay, and outputs explainable back to inputs |

Score each dimension from Section 12 separately. Do not award a 5 merely for having dashboards; verify via an incident drill or tracing a sample record from source to sink.

## 14. Measurable Explainability Metrics

These metrics turn explainability into operational criteria:
- **Trace coverage:** share of sampled requests/records carrying trace context across required stages.
- **Lineage coverage:** share of critical outputs traceable to sources, schema versions, and transformation versions.
- **Correlation coverage:** share of log/metric events carrying an appropriate correlation ID or operation ID.
- **Time to explain:** time required for an engineer to answer where a record went, where it slowed down, and why.
- **MTTR:** mean time to restore service after an incident; an outcome metric, not a substitute for trace coverage.
- **Replay reproducibility:** share of cases whose results can be recreated identically from input snapshots, code/config versions, and seeds.
- **State diagnosis time:** time required to identify which key/window/state partition caused memory or backlog growth.

Set thresholds by SLO and risk. For instance, a payment pipeline demands higher lineage and correlation coverage than a non-critical telemetry aggregation pipeline.

## 15. Weighted Selection Rubric

Score each criterion from 1 to 5; higher scores are always better. For cost criteria, 5 means lower or more predictable TCO. For capability criteria, 5 means stronger compliance.

| Criterion | Illustrative Weight | Score 1 | Score 5 |
|---|---:|---|---|
| TCO over evaluation horizon | 20% | Very expensive / unpredictable | Low, predictable cost |
| Operational simplicity | 15% | Many components, lacking ops skills | Few components, clear procedures |
| Explainability | 20% | Hard to trace and reproduce | Clear lineage/traces/replay |
| Backpressure and flow control | 15% | Unbounded or hard to regulate | Demand/queues/buffers bounded and observable |
| State and recovery | 10% | Hard to recover, state loss, or manual replay | Documented recovery with measured times |
| Scaling headroom | 10% | Hard to scale or fixed bottlenecks | Scales smoothly with workload |
| Integration fit | 10% | Many adapters and system changes | Fits cleanly with existing sources/sinks |

Total score:

\[Score = \sum_{i=1}^{n} weight_i \times score_i\]

Normalize weights from 0 to 1 so totals fall in 1–5. This score compares options that passed hard gates; it does not replace technical testing.

## 16. Hard Gates: Conditions Not Compensated by Total Score

A solution failing mandatory conditions must be disqualified or require a remediation plan before selection, regardless of high weighted score.

Typical hard gates include:
- Correctness: no record loss, no duplicate side effects beyond allowed semantics.
- Latency: p95/p99 satisfies SLOs at normal and peak loads.
- Capacity: handles peak and bursts with defined headroom.
- Resource safety: queues, buffers, memory, state, and retries are bounded.
- Recovery: meets business RTO/RPO or recovery objectives.
- Security: meets authn/authz, secret handling, encryption, and audit requirements.
- Operability: assigned owners, runbooks, and rollback procedures exist.
- Minimum explainability: able to trace failure causes and provenance of critical outputs.

For example, a pipeline with a great TCO score that cannot recover state after restart fails the hard gate if business rules mandate near-zero RPO.

## 17. Case Study: Order Enrichment Pipeline

A service receives `OrderEvent` from three sources, validates schemas, calls Customer API and Inventory API in parallel, merges data, and emits `OrderEnriched` downstream.

Hypothetical case-study requirements:
- Average 8,000 events/s, sustained peak 12,000 events/s.
- Short bursts reach 80,000 events/s for 30 seconds; the solution must regulate via backpressure or admission policies with bounded buffers and a clear drain policy.
- End-to-end p99 under 300 ms at sustained peak; bursts are evaluated separately via queue bounds, memory, and backlog drain objectives.
- Bounded buffers; when dependencies slow down, upstream must be throttled.
- Capable of replaying from the broker within 90 seconds after a restart.
- Every `OrderEvent` has a stable event ID; the sink handles idempotency.
- The team operates Java services well, yet lacks deep experience with distributed state backends.

~~~mermaid
flowchart LR
    A["Order sources"] --> V["Schema + business validation"]
    V --> F["Fan-out: Customer + Inventory"]
    F --> J["Join by orderId"]
    J --> E["OrderEnriched"]
    E --> S["Idempotent sink"]
~~~

Three options:

**A. Local DAG with `CompletableFuture`.** Uses bounded executors, fans out two requests, joins by `orderId`, and publishes results. Easy to integrate with the current service, yet requires custom admission control, queue bounds, replay, and in-flight request limits.

**B. Reactive Streams inside the service.** An ingress `Publisher` emits by demand, operators perform validation, async enrichment, and joining; bounded buffers regulate rates. Still requires a durable broker and idempotent sink to recover after process restarts.

**C. Distributed dataflow.** Runs sources, enrichment, and keyed joins on distributed workers; uses checkpoints/state backends and scale-out. Superior scalability and recovery as workloads/state grow, yet requires additional platform operations, schema/connector governance, and on-call readiness.

## 18. Illustrative Scorecard for the Case Study

Scores below are hypothetical to demonstrate the method, not benchmarks or universal conclusions.

| Criterion | Weight | A. Local DAG | B. Reactive Streams | C. Distributed |
|---|---:|---:|---:|---:|
| TCO | 20% | 5 | 4 | 2 |
| Operational simplicity | 15% | 4 | 3 | 2 |
| Explainability | 20% | 4 | 4 | 3 |
| Backpressure | 15% | 2 | 5 | 5 |
| State/recovery | 10% | 2 | 3 | 5 |
| Scaling headroom | 10% | 3 | 4 | 5 |
| Integration fit | 10% | 5 | 4 | 3 |
| **Total Score** | **100%** | **3.70** | **3.90** | **3.35** |

Under these assumptions, Reactive Streams scores highest because the workload needs flow control yet fits within a single service scale, and the team lacks deep cluster-operations expertise. Local DAG is cheap and familiar, yet requires building extensive throttling controls. Distributed dataflow excels at recovery and scale, yet its platform costs are not justified at current load.

## 19. Example 12-Month TCO Estimate

For illustration, assume the organization converts all costs into **internal budget units (BU)**. Numbers do not represent real cloud pricing or salaries.

| Component | A. Local DAG | B. Reactive Streams | C. Distributed |
|---|---:|---:|---:|
| One-time build/migration | 80 BU | 100 BU | 160 BU |
| Monthly infra | 8 BU | 9 BU | 18 BU |
| Monthly ops/on-call | 12 BU | 9 BU | 16 BU |
| Monthly observability | 3 BU | 4 BU | 8 BU |
| Monthly expected risk cost | 2 BU | 1 BU | 0.5 BU |
| **12-Month TCO** | **380 BU** | **376 BU** | **670 BU** |

Formula for the table:

\[TCO_{12} = C_{build} + 12(C_{infra}+C_{ops}+C_{obs}+C_{risk})\]

Reactive Streams has a higher build cost than local DAG, yet lowers monthly ops/risk costs under these assumptions. Distributed has lower expected risk cost, yet higher fixed infrastructure and ops costs. If workload multiplies severalfold or recovery objectives tighten, components shift and outcomes can flip.

## 20. Decision Sensitivity Testing

Never lock a decision based on a single set of weights. Test varying:
- Throughput increasing 3–5x.
- Bursts extending from 30 seconds to 10 minutes.
- State shifting from short-lived to billions of keys/windows.
- RTO tightening from 90 seconds down to 30 seconds.
- The team adding engineers experienced in operating distributed engines.
- Dependency APIs frequently timing out or enforcing quotas.
- Trace retention or data lineage becoming mandatory for audits.

If changing a single assumption flips the winning option, the decision is sensitive to that assumption. Document assumptions explicitly and set re-evaluation triggers, such as sustained throughput crossing a threshold or state size exceeding budget.

## 21. When Total Score Is Not Enough

Weighted scores can mask risk when high TCO scores offset weak recovery scores. Apply hard gates first, weighted scoring second. You can also apply Pareto analysis: an option is dominated if another option is no worse on every criterion and strictly better on at least one.

If two options score closely, run a targeted PoC measuring the most uncertain bottlenecks and costs. You do not need to build a full production system; measure factors that could sway the decision, such as queue growth, p99, state size, replay duration, and the effort to trace one event.

## 22. How Explainability Differs Across Models

| Aspect | Local DAG | Reactive Streams | Distributed Dataflow |
|---|---|---|---|
| Dependency graph | Visible directly via future composition; dynamic graphs must be named/logged | Operator chains exist; `merge`/`flatMap` and scheduler boundaries can obscure graphs | Topology is usually displayed as a job graph; dynamic operators and generated stages need mapping |
| Record lineage | Manually propagate correlation/event IDs across futures | Must propagate context across callbacks/operators and async boundaries | Can combine source offsets, partitions, operators, and checkpoint metadata |
| Backpressure diagnosis | Must instrument executor queues, semaphores, and in-flight requests | Measure demand, requested/emitted counts, buffer occupancy, and cancellation | Measure source lag, busy/backpressured tasks, network buffers, and downstream throughput |
| State explanation | State usually lives in app-managed service/DB | Stream state may be in operators or external stores; requires clear ownership | Keyed state/windows/checkpoints can be inspected via engine tooling and state backends |
| Replay | Relies on durable sources, event logs, and app versions | Relies on durable sources; stream protocol alone provides no replay | May provide checkpoints/savepoints and connector-driven source replay |
| Failure attribution | Stack traces and stage metrics inside the process | Error signals propagate along streams; needs operator-boundary tracing | Requires correlating job/task/attempt/partition/checkpoint and external dependencies |

Do not assume a distributed engine is easier to explain merely because it ships a UI. Without attaching event IDs, source offsets, and transformation versions, a UI may show a red task without answering which input record produced which output.

## 23. Designing Explainability into the Graph from the Start

An easily operated graph should have:
- Stage names reflecting business responsibilities, e.g., `validate-order`, `fetch-customer`, `join-inventory`, `publish-enriched`.
- Named edges/channels and explicit schema contracts.
- Marked async, thread, partition, and external I/O boundaries.
- Explicit error, retry, timeout, and DLQ paths.
- Correlation IDs/event IDs propagated across transforms, fan-out, and fan-in.
- Per-stage and per-dependency metrics; avoid unbounded-cardinality labels.
- Graph/config/schema versions recorded alongside deployments.

When fan-out creates multiple branches, each branch should retain the parent correlation ID and emit its own span. On fan-in, traces should show which branches completed and which slowed down or failed. This is especially vital when one output depends on multiple sources.

## 24. Unit Economics: Cost per Unit Processed

Total TCO shows period cost, yet fails to show efficiency as throughput changes. Add unit costs:

\[CostPerMillion = \frac{TCO_{period}}{ProcessedRecords_{period}} \times 1{,}000{,}000\]

Track separately:
- Cost per million input records.
- Cost per million successful output records.
- Cost per GB shuffled or stored.
- Cost per 1,000 checkpoint/recovery operations.
- Engineer-hours per incident or per release.

Pick the denominator matching business intent. If a pipeline validly filters out 20% of records, cost/input and cost/output answer different questions. Never optimize cost/output by silently dropping records that should be processed.

## 25. Managing Costs After Selecting a Model

Costs need budgets and owners:

| Cost Driver | Control Lever | Metric / Guardrail |
|---|---|---|
| Compute | Autoscaling with min/max, right-sized CPU | CPU utilization, cost per million records |
| Memory/state | TTLs, state cleanup, bounded caches | State bytes, heap/off-heap, GC pauses |
| Queues/buffers | Bounded queues and admission control | Queue occupancy, enqueue wait, dropped/rejected counts |
| Network/shuffle | Local combining, partition tuning, fewer exchanges | Shuffle bytes, network egress, skew ratios |
| Checkpoints/storage | Tune intervals, retention, and incremental snapshots | Checkpoint size/duration, storage growth |
| Observability | Sampling, retention tiers, cardinality budgets | Log GB/day, trace GB/day, active time series |
| On-call | Runbooks, alert quality, automation, and ownership | MTTR, pages per service, repeat incident rate |

Never cut observability by stripping trace/error context required for audits. Selectively tune sampling or retention tiers while preserving full fidelity for critical business flows.

## 26. Staffing Costs and Ownership Models

Identify who owns each part:
- Product/service team: business logic, contracts, SLOs, and sink semantics.
- Dataflow/platform team: runtimes, clusters, checkpoints, upgrades, and capacity.
- SRE/operations: alerts, incidents, recovery drills, and reliability reviews.
- Security/data governance: access, retention, lineage, and audits.

A solution can be cheap on infrastructure yet expensive in people if every incident requires one lone specialist. A low bus factor, missing runbooks, and logic buried inside tangled callbacks inflate operational risk.

In TCO, include training, code reviews, after-hours on-call, scheduled upgrades, and support time. If an engine demands specialized operators, identify the owning team before choosing it.

## 27. PoCs to Reduce Uncertainty

A PoC should test assumptions capable of flipping the decision, rather than merely demonstrating the happy path.

Minimum PoC matrix:

| Experiment | Measurements | Decision Question |
|---|---|---|
| Baseline/peak load | Throughput, p95/p99, CPU, memory | Do capacity and latency gates pass? |
| 10x burst | Queue growth, post-burst recovery | Does backpressure keep memory within budget? |
| Dependency slowdown | In-flight requests, timeouts, retries | Does one slow dependency exhaust resources across the graph? |
| Process/worker restart | Replay time, duplicates, data loss | Are recovery objectives met? |
| Skew/hot key | Max task duration, state, spills | Are there hot tasks or partition imbalances? |
| Record trace drill | Trace coverage, time to explain | Can a single record be explained end-to-end? |
| Schema/config rollout | Error rate, compatibility, rollback time | Can changes be rolled out safely? |

PoCs must use identical datasets, semantics, and SLOs across candidates. Record code versions, configs, JDKs, hardware, seeds, and run counts. Use warm-ups and multiple iterations; report median/p95 rather than cherry-picking the best run.

## 28. Decision Process

1. Describe the workload: rates, bursts, record sizes, key distributions, state, and dependencies.
2. Lock down correctness semantics: ordering, delivery, idempotency, late events, and replay.
3. Document SLOs/SLAs, RTO/RPO, and resource budgets.
4. Eliminate options failing hard gates.
5. Estimate TCO over the same horizon and in identical units.
6. Score explainability based on trace/provenance/replay evidence.
7. Calculate weighted scores and test weight sensitivity.
8. Run PoCs on the highest-risk bottlenecks and failure modes.
9. Document the decision, assumptions, owners, re-evaluation triggers, and rollback paths.
10. Post-production, compare actual costs/metrics against forecasts and update the decision.

## 29. Decision Record Template

~~~text
Decision ID:
Workload / business capability:
Owner / reviewers:
Date / review date:

Workload assumptions:
- Average / peak / burst rate:
- Record size and key distribution:
- State and retention:
- Source / sink / dependency:

Required guarantees:
- Ordering / delivery / idempotency:
- SLO / RTO / RPO:
- Security / audit / lineage:

Hard gates and evidence:
- Correctness:
- Latency / capacity:
- Resource limits:
- Recovery:
- Explainability:

Options evaluated:
- Local DAG / CompletableFuture:
- Reactive Streams:
- Distributed dataflow:

TCO horizon and assumptions:
Weighted score and sensitivity:
PoC evidence:
Selected option and rationale:
Known trade-offs / residual risks:
Operational owner / runbook:
Revisit trigger:
Rollback / migration plan:
~~~

Decision records must explicitly distinguish measured, estimated, assumed, and unknown items. Never turn estimates into operational commitments without benchmarks and owner sign-off.

## 30. Common Mistakes When Evaluating Cost and Explainability

| Mistake | Why It Skews Decisions | Fix |
|---|---|---|
| Comparing only compute bills | Omits ops, telemetry, storage, and incidents | Compute full TCO over a shared horizon |
| Using peak throughput alone | Ignores bursts, tail latency, and queue growth | Measure steady state, bursts, and recovery |
| Treating dashboards as explainability | Dashboards may not trace record lineage | Run trace drills and replay drills |
| Scoring by intuition | Hard to repeat and biased toward familiar tech | Use rubrics and evidence |
| Letting weighted scores override hard gates | Can pick solutions failing correctness/recovery | Hard gates first, scoring second |
| Ignoring team capabilities | Platform costs turn into operational toil | Record owners, training, and on-call costs |
| Ignoring migration/exit costs | Lock-in and future transitions are underestimated | Document connector portability, exports, and rollback |
| Optimizing unit costs by dropping data | Cheap numbers yet broken semantics | Measure successful outputs alongside correctness |

## 31. Applied Exercise

A pipeline reads telemetry from many devices, normalizes records, joins metadata, computes rolling aggregates per device, and emits alerts. Current workload is 5,000 records/s, potentially growing to 50,000 records/s within a year. Some devices emit bursts, state is kept for 24 hours, and the operations team currently only has experience with Java services.

**Questions:**

1. Which data must be gathered before estimating TCO?
2. Which components in a local DAG can cause unbounded work?
3. At which boundary does Reactive Streams regulate flow, and what does it leave unsolved?
4. When does distributed dataflow justify the cost of coordinators, workers, and checkpoints?
5. How do you evaluate explainability of a rolling aggregate?
6. Which hard gates should apply to latency, state, recovery, and correctness?
7. Which weights should increase if audit lineage is mandatory?
8. Which PoC tests hot keys and bursts?
9. When can cost per million records be misleading?
10. Which triggers should prompt the organization to re-evaluate the chosen model?

**Suggested Answers:**

1. Average/peak/burst rates, record sizes, key skew, state cardinality/retention, CPU costs, sink throughput, SLOs, and recovery objectives.
2. Unbounded fan-out, unbounded executor queues, in-flight requests without semaphores, and unbounded retries.
3. Demand/bounded buffers control speed between publisher and subscriber; they do not inherently provide durable state, checkpoints, or exactly-once side effects.
4. When throughput/state/recovery exceeds hard gates of a single service, or when custom-building durability costs more than operating the platform.
5. Trace from output back to source events, device ID, event time, window boundaries, schema/transform versions, and associated state/checkpoints; test replaying identical inputs.
6. Correctness and idempotency, p99 under SLO, state within memory budget, recovery within RTO, and sufficient lineage for audits.
7. Increase weights for lineage, trace coverage, replay reproducibility, and audit retention, while keeping hard gates intact.
8. Generate a hot device sending most events, apply a 10x burst, and measure max/mean, CV, queue depth, p99, and post-burst recovery.
9. If filter/drop rates vary, cost per input diverges from cost per successful output; state the denominator and correctness explicitly.
10. Sustained throughput growth, state exceeding budget, tighter recovery objectives, rising MTTR, or changing audit/security requirements.

### Key Takeaways

**A good solution is one that meets semantics and SLOs at a controllable TCO while keeping data, state, and incident behavior explainable.** Account for infrastructure, telemetry, people, and risk; enforce hard gates before weighted scoring; verify via PoCs and trace/replay drills. When workloads or requirements shift, re-evaluate using fresh measurements rather than clinging to outdated decisions.
