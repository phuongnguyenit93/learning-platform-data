# Limits When Porting a Design Across Platforms

> **Key Takeaway:** Apache Beam lets you describe a pipeline using a unified programming model, yet portability across runners does not mean every runner supports the same features, produces the same execution plan, offers identical delivery guarantees, or achieves the same performance. Portability must be evaluated across multiple layers: APIs and transforms, data semantics, connectors, windows/state/timers, coders, runtime environment, operations, security, and cost. A pipeline is truly portable only once its critical contracts have been verified on the target runner.

This lesson belongs to the **Tools and Ecosystem** chapter of the **DATAFLOW_PROGRAMMING** module. The module studies the dataflow paradigm, pipelines, dependencies, scheduling, backpressure, distributed processing, and implementations using `CompletableFuture` or Reactive Streams. Within the Apache Beam context, this lesson focuses on the limits of porting a design across `DirectRunner`, `DataflowRunner`, `FlinkRunner`, `SparkRunner`, or other execution environments. The goal is to separate what belongs to the Beam model from what depends on the runner, and how to verify portability before migrating.

## 1. Portability Is More Than Compiling Cleanly

A pipeline may compile with the Beam SDK yet still fail to run on a target runner because the runner lacks required capabilities, connectors are incompatible, or deployment settings are incomplete.

Even when a job runs, operational behavior can still differ:
- Transforms fuse into different stage boundaries.
- Shuffling and serialization incur different network costs.
- Parallelism, worker sizing, and autoscaling differ.
- Window triggers, state, timers, or late-data behaviors may have runner/version constraints.
- Sources/sinks have differing delivery semantics and checkpoint integration.
- Logging, metrics, IAM, networking, and secret management differ.

~~~mermaid
flowchart TD
    D["Beam pipeline design"] --> A["API and transform portability"]
    A --> S["Data semantics portability"]
    S --> I["IO and delivery portability"]
    I --> R["Runtime and deployment portability"]
    R --> O["Operations and security portability"]
    O --> P["Performance and cost portability"]
~~~

Thus, portability is not a binary yes/no property. You must identify which layers port directly, which require adapters or dedicated configuration, and which require redesign.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish the Beam programming model from runner capabilities.
2. Evaluate portability at the API, semantics, I/O, runtime, and operational layers.
3. Identify differences in bounded/unbounded handling, windows, triggers, state, and timers.
4. Check coders, schemas, keys, and serialization when switching environments.
5. Analyze delivery guarantees, retries, and side effects of sources and sinks.
6. Avoid relying on local state, local filesystems, accidental ordering, or runner-specific configs.
7. Build a capability matrix and migration test plan.
8. Balance portability against performance and platform-specific features.

## 2. Beam Decouples the Logical Model from the Runner

The Beam SDK provides APIs to build a graph of `Pipeline`, `PCollection`, and `PTransform`. The runner translates that graph into executable work on a specific environment.

| Component | Role | How Platform-Dependent Is It? |
| --- | --- | --- |
| Pipeline graph | Describes source, transform, and sink relationships | Generally high portability |
| PCollection | Represents bounded/unbounded datasets | Shared semantics, runtime details can differ |
| PTransform | Describes data transformations | Requires runner support for corresponding transforms/capabilities |
| DoFn | Element processing logic | Portable if adhering to contracts and runtime rules |
| IO connector | Reads/writes sources and sinks | Depends on connector, runner, and target service |
| PipelineOptions | Job configuration | Usually split between common and runner-specific options |
| Runner | Executes the graph | Tied to the deployment environment |

A graph can share transform code across runners, yet runners need not use identical partitioning, scheduling, fusion, or resource strategies.

### 2.1. Graph Construction Is Not an Execution Plan

`apply` calls construct the logical graph. The runner decides how to turn that graph into stages, bundles, workers, shuffles, and checkpoints.

Do not use the order of `apply` calls in source code to infer global processing order. Distributed `PCollection`s do not default to `List` ordering.

### 2.2. API Portability vs. Behavior Portability

- **API portability:** code uses standard Beam APIs and compiles against the SDK.
- **Graph portability:** the runner understands the transforms and can construct an execution plan.
- **Semantic portability:** outputs satisfy identical business contracts, timestamps, windows, ordering, and failure behaviors.
- **Operational portability:** jobs can be deployed, observed, secured, and recovered in the new environment.
- **Performance portability:** achieves acceptable throughput, latency, and cost.

Passing the API layer does not prove the remaining layers hold.

## 3. Build a Capability Matrix Before Migrating

Before switching runners, inventory the features your graph actually uses and check support across your exact Beam SDK, runner, connector, and environment versions.

| Capability to Check | Questions |
| --- | --- |
| Core transforms | Does the runner support every transform in the graph? |
| Unbounded sources | Can it read streaming sources and checkpoint progress? |
| Event time / windows | Does it support the required windows, triggers, and allowed lateness? |
| Stateful processing | Does it support the state and timers used? |
| Splittable DoFn | Does it support dynamic splitting if required by sources/transforms? |
| Side inputs / outputs | Are there size limits, window-mapping rules, or materialization constraints? |
| Coders / schemas | Are data types and coders supported and deterministic? |
| IO connectors | Are connectors compatible with the target runner and service version? |
| Metrics | Do custom metrics and system exports work? |
| Retries / checkpoints | Do failure recovery and commit semantics meet requirements? |
| Deployment | Are SDK harnesses, artifacts, containers, and dependencies compatible? |

Do not rely on an outdated capability chart or generic runner name. Support changes across SDK, runner, connector, and configuration versions. Record verification sources, tested versions, and remaining limitations.

## 4. DirectRunner Is Not a Production Simulator

`DirectRunner` helps during development, debugging, and transform testing with small datasets. It does not faithfully represent distributed runner behavior.

Differences arise across:
- Worker count and parallelism.
- Network shuffling.
- Bundle sizes and fusion.
- Checkpoints, retries, and recovery.
- Autoscaling and worker lifecycles.
- Connector authentication and networking.
- State backends, timers, and watermarks.
- Resource limits and throughput.

Passing tests on `DirectRunner` proves only that the pipeline runs inside that local test environment. Before migrating, run integration and load tests on the target runner.

## 5. Shared Transforms vs. Runner-Dependent Transforms

Core transforms such as `MapElements`, `FlatMapElements`, `Filter`, `ParDo`, `GroupByKey`, `Combine`, `Flatten`, and `Window` are generally a solid starting point for portable graphs. Still, verify exact capabilities for your runner and version.

Portability risk increases when using:
- Transforms available only in a single SDK extension or runner.
- Connectors tied to a specific cloud service.
- Native libraries present only in one container image.
- Custom transforms relying on internal runtime APIs.
- Newer state/timer features unsupported on other runners.
- Cross-language/external transforms requiring a separate expansion service.

### 5.1. Separate Business Logic from Platform Adapters

A sound structure keeps pure business logic inside independent transforms while placing platform dependencies at boundaries.

~~~mermaid
flowchart LR
    S["Portable domain transforms"] --> A["Source adapter"]
    S --> B["Sink adapter"]
    A --> R1["Runner A IO"]
    A --> R2["Runner B IO"]
    B --> W1["Runner A sink"]
    B --> W2["Runner B sink"]
~~~

For example, order normalization logic should not care whether orders arrive from Kafka or Pub/Sub. The source adapter reads data, assigns timestamps, and yields a `PCollection` matching a shared contract. The sink adapter writes according to the target system's semantics.

Avoid hiding genuine platform differences behind an overly generic interface. If two platforms differ in delivery or transactional semantics, adapters should surface those differences explicitly.

## 6. Bounded and Unbounded Data Across Runners

A bounded `PCollection` represents finite data; an unbounded `PCollection` continuously receives elements.

A batch pipeline that runs cleanly on a local runner requires careful review when ported to a streaming runner:
- Can the source split and read in parallel?
- Are offsets or cursors checkpointed?
- Where are event timestamps assigned?
- How do watermarks advance from the source?
- Do windows and triggers emit accurate outputs?
- Does the sink handle updates or late results?

Switching from a bounded file source to an unbounded topic is not merely swapping one I/O transform. It alters data lifecycles and how final results are defined.

### 6.1. Do Not Assume Unbounded Pipelines Terminate

Streaming jobs typically run indefinitely. Global aggregations or terminal behaviors suited to batch often fail when inputs never end.

Specify explicitly whether outputs represent:
- One final result upon source completion.
- Updated panes per window.
- Periodic snapshots.
- A continuous stream of deltas.

## 7. Windows, Watermarks, and Triggers Are Sensitive Areas

Windowing governs core streaming semantics. When switching runners, verify the full contract:
- Window type: fixed, sliding, or session.
- Timestamp source and assignment.
- Watermark behavior.
- Triggers and early/late firings.
- Accumulation mode.
- Allowed lateness.
- Timestamp combiners.
- Cleanup and state retention.

~~~mermaid
flowchart LR
    E["Events with event time"] --> W["Window assignment"]
    W --> T["Trigger and watermark"]
    T --> P["Pane outputs"]
    P --> S["Sink with update semantics"]
~~~

Two runners may both support windowing while differing in capabilities, configuration, or operational execution of specific features. Never assume identical output timing merely because both use `FixedWindows`.

### 7.1. Event Time vs. Processing Time

If business logic depends on when events occurred, timestamps must come from a reliable source field. When porting runners, ensure timestamps do not silently fall back to worker ingestion time.

If timestamps drift, watermarks and late-data policies break even with identical transform logic.

### 7.2. Sinks Must Understand Panes and Updates

When triggers emit multiple panes per window, the sink must know whether outputs are:
- Append-only events.
- Upserts by key/window.
- Deltas to accumulate.
- Snapshots replacing prior results.

An append-only sink can create duplicates if the pipeline re-emits updated panes without deduplication or update keys.

## 8. Stateful DoFn and Timers

Stateful processing depends on keys, windows, state coders, timer domains, and lifecycles. The target runner must support these capabilities and persist/restore state according to contract.

Before switching runners, verify:
1. Do keys have deterministic coders?
2. Which key and window own the state?
3. Are the state types supported?
4. Do timers use event time or processing time?
5. Are timers preserved across failures?
6. Can late events mutate already-emitted state?
7. Are cleanup and TTL compatible?
8. Does state schema migration work across version upgrades?

Never use static fields, singletons, or local maps inside a `DoFn` for distributed state. Workers can be replaced, bundles retried, and the same key routed to different workers.

If you only need mergeable aggregations, `Combine` is generally more portable and easier to optimize than custom stateful logic.

## 9. Coders, Schemas, and Serialization

`PCollection`s move across workers via shuffles or checkpoints, so elements must serialize cleanly. Coders affect both correctness and performance.

When switching platforms, verify:
- Are coders inferred or explicitly declared?
- Are key coders deterministic?
- Does the same logical key always encode identically?
- Do Java classes rely on internal serialization quirks?
- How does schema evolution handle added, removed, or retyped fields?
- How are nulls, timezones, decimals, and precision encoded?
- Do runtimes share identical dependencies and class definitions?

### 9.1. Key Encoding Must Be Deterministic

`GroupByKey` and stateful processing require consistent key comparisons. A non-deterministic coder can encode equal logical keys differently, breaking grouping or state lookups.

Use immutable key types, clear canonical rules, and tested coders. Never use mutable objects or object identity as business keys.

### 9.2. Schema Evolution

When producers and consumers deploy on different schedules, schemas can drift across versions. Verify compatibility:
- Do new fields have defaults or optional semantics?
- Are renamed fields mapped?
- Do enum changes break older consumers?
- Can older coders read newer data?
- Does historical data replay remain valid?

Switching runners often exposes preexisting schema coupling.

## 10. Source and Sink Connectors Are Not Universally Portable

I/O connectors depend on both target services and runner capabilities.

For instance, `KafkaIO`, `PubsubIO`, `TextIO`, or database connectors can differ in:
- Authentication and credentials.
- Network routes and firewalls.
- Partition discovery.
- Offset/checkpoint integration.
- Timestamps and watermarks.
- Retries and duplicate behaviors.
- Transaction/commit semantics.
- Parallel read/write throughput.
- Connector versions and dependencies.

A source connector working on Runner A does not prove it runs on Runner B with identical semantics. Verify connector support on the target runner explicitly.

### 10.1. Delivery Guarantees Span the Entire Path

Never label an entire pipeline "exactly-once" solely because a source or runner supports checkpoints. Examine:
- Source replay and offset commits.
- Runner checkpoints and recovery.
- Transform side effects.
- Sink transactions/commits.
- Idempotency or deduplication.
- Retries when a worker crashes after performing a side effect.

If any segment is at-least-once, the end-to-end path can produce duplicates unless the sink or application handles them idempotently.

### 10.2. Idempotent Sinks

A sink that upserts by event ID or business key handles retries far more safely than blind appends. Still, keys and versions must reflect true semantics so stale updates do not overwrite newer records.

For external side effects that cannot join runner transactions, consider outboxes, idempotency keys, or reconciliation.

## 11. Side Inputs, Side Outputs, and Auxiliary Data

Side inputs can be materialized or broadcast per window; implementation details and size limits vary by runner.

Before migrating, verify:
- Is the side input bounded or unbounded?
- Does its size fit within runner limits?
- Is window mapping accurate?
- How frequently does lookup data update?
- Do workers cache data locally?
- Can caches go stale across workers?

If a lookup dataset is large or mutates continuously, side inputs may no longer fit. Consider distributed joins, keyed state, or an external lookup service.

Side outputs must also be tested for sink behavior, error routing, and retries in the new environment.

## 12. Splittable DoFn and Parallelization

Splittable DoFn (`SDF`) allows work to split into smaller restrictions for parallel execution or progressive checkpointing. Verify SDF support carefully, because the runner must implement compatible splitting, checkpointing, and resumption.

For large sources:
- Verify the source's ability to split into partitions.
- Verify restriction trackers and progress reporting.
- Check whether the runner supports the SDF version in use.
- Measure balance across restrictions.
- Test resuming after worker failures.

Do not assume every runner handles custom sources or SDF identically. If portability matters, prefer I/O connectors explicitly supported on the target runner.

## 13. SDK Harnesses, Dependencies, and Runtime Environments

Even when Beam separates the runner from the SDK harness, deployment still demands compatible environments.

Common differences include:
- Java/Python SDK versions.
- Beam SDK version vs. runner version.
- JDK/Python runtimes.
- Dependency trees and native libraries.
- Container images and CPU architectures.
- Classpath/module conflicts.
- Artifact staging and package access.
- Worker startup and initialization times.
- Environment variables and local file assumptions.

### 13.1. Do Not Rely on Worker Local Filesystems

Workers run across ephemeral machines or containers with independent lifecycles. Never use local filesystem paths to exchange data across workers or store persistent state.

Use Beam I/O, object storage, or managed storage. If config files are needed, package them as versioned artifacts or fetch them from controlled sources.

### 13.2. Dependencies Must Be Reproducible

Pin dependency versions, build reproducible artifacts, and verify runtime compatibility. Avoid relying on libraries accidentally present on a developer workstation.

A pipeline running locally via an IDE classpath can fail on a clean worker.

## 14. PipelineOptions and Runner-Specific Configuration

`PipelineOptions` typically mixes shared options with runner-specific settings such as project, region, staging location, worker type, autoscaling, temp location, or endpoints.

Avoid scattering runner checks throughout `DoFn`s. Separate:
- Portable business logic.
- Pipeline construction.
- Runner options and deployment profiles.
- Secret/IAM/network configurations.
- Monitoring/alerting configurations.

Example reading options from the command line:

~~~java
PipelineOptions options =
    PipelineOptionsFactory.fromArgs(args)
        .withValidation()
        .create();

Pipeline pipeline = Pipeline.create(options);
~~~

The runner can be chosen via deployment options. Keep runner-specific options inside deployment profiles rather than altering business logic unnecessarily.

## 15. Fusion, Shuffling, and Physical Execution Plans

Runners can fuse adjacent transforms to cut overhead, or split stages at shuffles, materializations, or parallel exchanges.

The same logical graph can exhibit:
- Different stage counts.
- Different bundle sizes.
- Different shuffle strategies.
- Different worker parallelism.
- Different scheduling and autoscaling.
- Different memory pressure.

### 15.1. Do Not Rely on Fusion for Side Effects

Fusion is a physical plan optimization, not a business contract. Never rely on callback order or fusion boundaries to guarantee a side effect executes once.

Side effects must be idempotent with explicit failure semantics.

### 15.2. Shuffling and Hot Keys

`GroupByKey`, `CoGroupByKey`, or joins exchange matching keys across workers. Costs depend on:
- Total bytes.
- Key count.
- Key distribution.
- Value size.
- Serialization.
- Network and disk spill.
- Skew and parallelism.

One runner may handle shuffles better than another, yet hot keys remain a data-distribution and semantic issue. Use pre-aggregation, salting, or partial combines when operations permit valid merging.

## 16. Ordering and Determinism

`PCollection`s have no default global order. When switching runners, never rely on accidental ordering observed in local tests.

When ordering matters:
- Include sequence numbers or versions in events.
- Partition by entity key.
- Define explicit ordering boundaries.
- Use state/logic to detect out-of-order arrivals.
- Sort within bounded scopes where semantics allow.
- Check whether sinks require monotonic versions.

### 16.1. Deterministic Transforms

Transforms should yield identical outputs for identical inputs and configurations. Avoid:
- Reading the system clock arbitrarily inside a `DoFn`.
- Unseeded random calls or randomness unanchored to inputs.
- Depending on worker-local mutable static state.
- Reading unversioned local files.
- Calling external APIs with changing responses without recording results.
- Relying on unguaranteed processing order.

If current time, randomness, or external lookups are required, turn those dependencies into explicit inputs or contracts.

## 17. Retries, Checkpoints, and Side Effects

Distributed runners retry bundles or recover from checkpoints. Elements may be reprocessed depending on sources, runners, and failure boundaries.

Determine:
- Do retries happen at bundle, task, or job granularity?
- When are source offsets committed?
- Are sink commits atomic with checkpoints?
- How are side effects handled if they succeeded before an acknowledgment was lost?
- Are idempotency keys present?
- Can a data range be replayed?
- Are deduplication and reconciliation mechanisms in place?

Exactly-once is a property of the source, runner, transforms, and sink together under a specific configuration. Never infer end-to-end guarantees from a framework name.

## 18. Security, IAM, and Data Residency

Code may port while access controls and security boundaries do not port automatically.

When switching platforms, verify:
- Worker service identities.
- Read/write permissions on sources and sinks.
- Secret distribution and rotation.
- Network egress, private endpoints, and firewalls.
- Encryption in transit and at rest.
- Data residency and region constraints.
- Audit logging.
- Access to artifact registries and staging buckets.
- PII exposure in logs, metrics, and dead-letter payloads.

Never embed credentials in source code or repository-stored `PipelineOptions`. Use secret managers and identity mechanisms of the target platform.

## 19. Observability Differs Across Runners

Beam Metrics provide abstractions for counters, distributions, and gauges, yet export, querying, and display depend on the runner.

Verify:
- Do custom metrics appear on the target runner?
- Are there label/cardinality limits?
- Where are `DoFn` logs collected and queried?
- Does trace context propagate across worker boundaries?
- Are watermark lag and backlogs observable?
- Are bundle retries and worker failures metered?
- Can alerts be configured with equivalent thresholds?

Define business-level SLIs: event age, end-to-end latency, completeness, duplicate rate, error rate, and freshness. Then map SLIs onto each platform's metrics.

## 20. Performance and Cost Do Not Port Automatically

A semantically valid graph can run with vastly different throughput or cost across runners.

Influencing factors include:
- Worker startup and autoscaling delays.
- Worker CPU, memory, and network profiles.
- Shuffle implementation.
- Fusion and bundle size.
- Serialization/coders.
- Connector throughput.
- State backend and checkpoints.
- Minimum worker counts and idle costs.
- Data egress and storage.
- Managed service pricing or cluster utilization.

### 20.1. Benchmarks Must Be Representative

Do not compare runners using a toy test. Benchmarks require:
- Sufficiently large datasets.
- Production-like key distributions.
- Bursts and sustained load.
- Representative payload sizes.
- Realistic windows and late events.
- Failures and retries.
- Warm-up and autoscaling intervals.
- Production-like sinks and networking.

Measure throughput, p50/p95/p99 latency, event age, resource utilization, shuffle bytes, checkpoint duration, and cost on identical workloads.

## 21. Avoid Lock-In Without Erasing Useful Platform Differences

High portability often limits graphs to APIs and semantics supported by all target runners. Yet not all platform differences should be avoided.

A managed feature can deliver substantial gains in autoscaling, security, monitoring, or operational simplicity. When those benefits outweigh cross-runner portability, adopting runner-specific capabilities can be worthwhile.

Document the decision explicitly:
- Which parts are portable.
- Which parts are platform-dependent.
- Why coupling was accepted.
- Expected migration cost if switching later.
- What adapters or fallbacks exist.
- Who owns maintaining that capability.

Never build fake "portable" abstractions when two platforms differ fundamentally in semantics.

## 22. Workflow for Migrating Between Two Runners

1. **Lock down business contracts:** outputs, ordering, freshness, completeness, and duplicate tolerance.
2. **Inventory the graph:** transforms, connectors, coders, windows, state, timers, and side inputs.
3. **Record versions:** SDK, runner, connectors, runtimes, and dependencies.
4. **Build a capability matrix:** mark supported, unsupported, conditional, and unknown.
5. **Hunt platform assumptions:** filesystems, environment variables, clocks, static state, IAM, and networking.
6. **Isolate adapters:** sources, sinks, options, metrics, and deployment.
7. **Address semantic differences:** timestamps, triggers, late data, retries, and delivery.
8. **Create golden test datasets:** inputs, expected outputs, edge cases, and replays.
9. **Run DirectRunner:** verify core logic.
10. **Run integration tests on target runner:** verify connectors, state, timers, security, and deployment.
11. **Load and failure test:** measure throughput, latency, retries, checkpoints, and recovery.
12. **Canary or shadow run:** compare outputs before shifting traffic.
13. **Cut over gradually:** keep rollback and data reconciliation ready.
14. **Monitor post-migration:** SLIs, cost, backlog, and completeness.

Never cut over solely because the new job shows status `RUNNING`. Compare business results and behavior under load.

## 23. Migration Verification Matrix

Use the table below as a review checklist:

| Area | Test | Acceptance Criteria |
| --- | --- | --- |
| Transform graph | Run golden inputs on both runners | Equivalent business outputs |
| Boundedness | Batch and streaming sources | Correct lifecycle |
| Windows / triggers | On-time, late, and expired events | Panes and outputs match contract |
| State / timers | Restarts and restores | State resumes accurately |
| Coders / schemas | Serialize, deserialize, and replay | Stable keys/values, compatible schemas |
| Sources | Restart after partial reads | No loss or duplicates beyond contract |
| Sinks | Retry after commit/timeout | Idempotent or duplicates handled |
| Ordering | Out-of-order events for same key | Versions/sequences applied cleanly |
| Security | Workers read/write target resources | Least privilege, no leaked secrets |
| Operations | Worker failure, autoscale, and shutdown | Clean recovery and observability |
| Performance | Sustained load and bursts | Meets SLOs |
| Cost | Representative workload | Within budget |

Record evidence for each row: versions, configurations, test runs, results, and unresolved limitations.

## 24. Example: Separating the Portable Graph from Runner Configuration

Business logic stays inside shared Beam transforms:

~~~java
PCollection<OrderSummary> summaries =
    orders
        .apply("Validate", ParDo.of(new ValidateOrderFn()))
        .apply("Normalize", MapElements
            .into(TypeDescriptor.of(OrderSummary.class))
            .via(OrderSummary::from));
~~~

Runner configuration comes from the deployment environment:

~~~java
PipelineOptions options =
    PipelineOptionsFactory.fromArgs(args)
        .withValidation()
        .create();

Pipeline pipeline = Pipeline.create(options);
buildGraph(pipeline);
pipeline.run();
~~~

This structure lets the same graph launch with different options. However, it is portable only if:
- The target runner supports all used transforms.
- Coders and schemas remain compatible.
- I/O adapters are compatible.
- Window/state/timer capabilities satisfy semantics.
- Runtime images include all dependencies.
- Security and networking are configured.
- Sinks and sources preserve delivery contracts.

Separating options does not automatically make a graph portable; it simply keeps environment configuration at the right boundary.

## 25. Choosing Between Portability and Platform Features

| Priority | Design Direction |
| --- | --- |
| Likely to switch runners in the future | Favor core Beam transforms, explicit coders, and multi-runner connectors |
| Need managed autoscaling/operations | Accept runner-specific deployment options where beneficial |
| Complex state/timers | Pick a runner with verified capability support |
| Specialized connectors | Evaluate connector support before choosing a runner |
| Low latency | Benchmark physical plans and networking on the target runner |
| Strict replay and delivery | Prioritize sources/sinks with matching semantics and idempotency |
| Data residency | Choose regions, networks, and services meeting compliance before optimizing portability |

Portability is an architectural goal with trade-offs. Choose your required level of portability deliberately instead of trying to make everything completely platform-agnostic.

## 26. Common Mistakes When Porting Platforms

### 26.1. Changing Only the Runner Class

Another runner may require different connectors, options, artifacts, and capabilities. Swapping one class does not complete a migration.

### 26.2. Testing Only with DirectRunner

The local runner does not simulate cluster shuffles, checkpoints, autoscaling, IAM, or production runner failures.

### 26.3. Assuming Identical APIs Guarantee Identical Semantics

Identical transform APIs do not guarantee identical timing, panes, retries, or delivery across all configurations.

### 26.4. Using Local Mutable State in DoFns

Workers can be replaced and bundles retried. Use Beam state or external durable stores per contract.

### 26.5. Relying on Locally Observed Order

`PCollection`s have no default global order. Use keys and sequence numbers when ordering is required.

### 26.6. Ignoring Sinks When Evaluating Exactly-Once

Source checkpoints do not automatically make sink side effects exactly-once. Inspect the entire path.

### 26.7. Adding Workers to Fix a Hot Key

More workers cannot split a hot key if all records still target one key. Adjust aggregation strategies or key design when semantics permit.

### 26.8. Using Large Buffers to Cure Overload

Large buffers only delay saturation while increasing memory usage, event age, and recovery times. Enforce capacity control and address arrival-vs-service rate mismatches.

## 27. Practice Exercise: Porting a Pipeline from DirectRunner to a Distributed Runner

A pipeline reads `OrderEvent`s, normalizes them, groups by store, calculates revenue over 5-minute windows, and writes to a warehouse. It uses:
- `ParDo` for validation.
- `GroupByKey` to collect payments per store.
- Windows and triggers to emit periodic results.
- A `DoFn` calling an HTTP service for enrichment.
- A sink appending results to a table.

Plan a migration to a distributed runner and answer:

1. Which transforms can remain unchanged?
2. Which target runner capabilities must be verified?
3. Can HTTP calls inside the `DoFn` be retried? How do you prevent duplicate side effects?
4. What shuffle does `GroupByKey` create, and how might key skew occur?
5. Window triggers may emit multiple panes; how must the warehouse sink handle them?
6. Where do event time and watermarks come from?
7. Is the store key coder deterministic?
8. If a worker restarts, how are source offsets and sink commits coordinated?
9. Which IAM, networking, and secret configurations are needed?
10. Which tests must run before a canary rollout?
11. Which metrics prove the new runner meets freshness, completeness, and SLOs?
12. When should you roll back?

<details>
<summary>Suggested Solution</summary>

Pure business transforms can remain unchanged if the runner supports their APIs. Verify `GroupByKey`, windows/triggers, state/timers if used, connectors, and coders. HTTP enrichment is an external side effect requiring timeouts, idempotency, or caching/result records; bundle retries can re-invoke the service.

`GroupByKey` shuffles by store; hot stores can concentrate load on one worker. If triggers emit multiple panes, an append sink needs pane identity/deduplication or switching to upserts keyed by store-window and version. Timestamps must come from reliable event times, with watermarks and allowed lateness matching requirements. Check deterministic coders, source checkpoints, and sink commit/retry semantics.

Before canary, run transform tests, `TestPipeline`/`PAssert`, streaming tests with late events, target-runner integration tests, restart/retry tests, load tests, and security validation. Monitor watermark lag, event age, duplicate rate, missing events, shuffle bytes, worker saturation, sink latency, and cost. Roll back if outputs violate contracts, completeness drops, duplicates spike uncontrollably, SLOs are breached persistently, or security boundaries fail.

</details>

### Self-Check Questions

1. **Is portability just compiling cleanly?** No; it also spans semantics, I/O, runtime, operations, security, performance, and cost.
2. **What does DirectRunner prove?** Basic logic locally; it does not prove production runner behavior.
3. **Why build a capability matrix?** To map graph features against target SDK/runner/connector versions.
4. **What do window triggers affect?** Emission timing, pane counts, late data, and sink update semantics.
5. **When do deterministic coders matter?** Grouping, key comparisons, and state lookups require stable encoding.
6. **What does end-to-end exactly-once depend on?** Sources, runner checkpoints, transform side effects, and sink commits/idempotency.
7. **Why avoid relying on local ordering?** Distributed `PCollection`s have no default global order.
8. **Should every runner-specific feature be avoided?** No; balance portability against the operational value of platform features.
9. **When should you re-benchmark?** Whenever changing runners, connectors, topology, data distribution, or major runtimes.
10. **When is a migration ready for cutover?** Once semantics, completeness, reliability, SLOs, security, and costs are verified on the target runner.

## 28. Key Terms

| Term | Meaning |
| --- | --- |
| **Portability** | Ability to move a design across SDKs, runners, or environments |
| **Runner capability** | Set of features supported by a runner |
| **Semantic portability** | Preserving output and processing contracts |
| **Operational portability** | Ability to deploy, observe, and recover in a new environment |
| **Capability matrix** | Table matching graph features against platform support |
| **Runner-specific option** | Configuration unique to a runner |
| **SDK harness** | Runtime environment executing SDK code on workers |
| **Coder** | Serialization/deserialization mechanism for data |
| **Watermark** | Estimate of event-time progress |
| **Trigger** | Rule controlling window pane emission |
| **Stateful DoFn** | `DoFn` managing per-key/window state |
| **Shuffle** | Distributed data exchange by key |
| **Fusion** | Merging transforms into execution stages |
| **Idempotency** | Repeated processing without incorrect side effects |
| **Canary migration** | Shifting a fraction of workload to verify before full cutover |
| **Shadow run** | Running in parallel to compare outputs before switching traffic |

## 29. Conclusion

Apache Beam provides a shared programming model for pipelines, yet the runner still governs how graphs execute and integrate with platforms. Design portability depends on transforms, boundedness, windows, triggers, state, timers, coders, connectors, retries, runtimes, security, and operational models.

Define your target portability level, build a version-specific capability matrix, and verify end-to-end source-to-sink semantics. Use `DirectRunner` for basic logic, then run integration, failure, and load tests on the target runner. Separate business logic from adapters and platform configs, keep side effects idempotent, monitor SLIs, and maintain canary/rollback plans. A platform migration is complete only when business outputs, reliability, operations, and costs all meet the agreed contract.
