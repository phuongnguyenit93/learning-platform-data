# Pipeline Observability

During the build and deployment of a Domain-Specific Language (DSL), source code passes through multiple stages before becoming a program running in a target environment. A pipeline may parse syntax, type-check, validate business rules, generate code, package artifacts, run tests, publish, and deploy. Each stage consumes inputs, performs a group of tasks, and produces outputs for the next stage.

**Pipeline observability** is the ability to understand what a pipeline is doing, which steps it has traversed, how long they took, how resources were used, which artifacts were created, and why a step succeeded or failed. Good observability helps teams detect failures, identify root causes, find performance bottlenecks, track release reliability, and trace relationships between DSL sources and running systems.

Pipeline observability combines interconnected signals: logs record events and details; metrics measure counts, rates, and durations; traces follow an execution path across components; pipeline states show progress; and artifact metadata and provenance show which source, tools, and configuration produced the result.

For DSLs, observability must understand concepts from both language building and program execution. A parser error differs from a type checker error, a generator error differs from a deployment error, and a workflow runtime error may stem from a previously compiled DSL version. If only a single "build failed" line appears, teams lack the information to pinpoint the failing layer.

This lesson covers pipeline models, observable stages, logs, metrics and traces, correlation IDs, dashboards, alerting, failure diagnosis, performance, artifact provenance, telemetry security, CI/CD integration, and designing a pipeline observability system for a DSL.

## 1. Pipelines in a DSL Ecosystem

A pipeline is a chain of dependent stages. One stage's output can become the next stage's input. A DSL pipeline typically includes the following stages:

~~~text
DSL Source
    |
    v
Parse
    |
    v
Semantic Analysis
    |
    v
Validation
    |
    v
Compile / Generate
    |
    v
Package
    |
    v
Test
    |
    v
Publish Artifact
    |
    v
Deploy
    |
    v
Runtime
~~~

Not all systems follow this exact sequence. Some steps run in parallel, some repeat upon changes, and some pipelines stop at validation without producing artifacts.

### 1.1. DSL Construction Pipelines

Language construction pipelines process the toolchain's own source code and components:

- Reading and analyzing grammars.
- Generating or updating parsers.
- Compiling compiler modules.
- Running tests for parsers, type checkers, and generators.
- Packaging compilers, runtimes, and plugins.
- Releasing toolchain versions.

Observing this pipeline catches regressions in the DSL platform itself, such as slow parser builds, growing test suite times, or packages missing modules.

### 1.2. DSL Program Processing Pipelines

A project using a DSL may pass through:

- Loading workspaces and resolving dependencies.
- Parsing source files.
- Resolving symbols and types.
- Checking constraints.
- Generating SQL, JSON Schema, bytecode, or host code.
- Running tests and static analysis.
- Creating artifacts.
- Deploying artifacts to target environments.

Each stage should maintain distinct statuses and diagnostics so users know where errors occur.

### 1.3. Workflow Execution Pipelines

After deployment, a workflow DSL can drive execution pipelines at runtime:

~~~text
Receive Event
    |
    v
Resolve Workflow Instance
    |
    v
Evaluate Guard
    |
    v
Run Action
    |
    v
Persist State
    |
    v
Publish Result Event
~~~

Runtime pipelines often have many concurrent instances. Observe both individual instance states and overall runtime health.

### 1.4. Pipelines Are Not Strictly Linear

Steps can branch:

~~~text
                 +--> Unit Tests -----+
Source -> Build -+                     +--> Package
                 +--> Static Analysis -+
~~~

A test branch can run in parallel with static analysis. Packaging proceeds only when required branches succeed. Observability should expose the dependency graph, per-branch status, and waiting conditions.

## 2. Goals of Pipeline Observability

Pipeline observability is not merely about showing logs. It must answer concrete operational questions.

### 2.1. Current State

- Is the pipeline queued, running, succeeded, or failed?
- Which step is currently executing?
- Are any branches waiting on dependencies?
- Was the pipeline cancelled or timed out?
- Have artifacts been created and published?

### 2.2. Root Cause and Impact

- Which step failed first?
- Which DSL file and source location originated the diagnostic?
- Does the error affect one module or the entire workspace?
- Did a failed deployment alter the live environment?
- Which artifacts or services depend on the failed output?

### 2.3. Duration and Resources

- How long did the pipeline take end-to-end?
- Which step took the most time?
- Is the parser, generator, or test suite the bottleneck?
- How were CPU, memory, I/O, and network utilized?
- How much time was spent waiting in queues?

### 2.4. Comparisons and Trends

- Is the current build slower than previous builds?
- How is the pipeline success rate trending?
- Are new diagnostics increasing or decreasing?
- Do deployment times differ across environments?
- Which compiler versions fail most often?

### 2.5. Result Traceability

- Which commit, source revision, and DSL version produced the artifact?
- Which compiler and generator versions ran?
- Which build config and dependency lockfile were used?
- Which artifact was deployed to which environment?
- Which artifact is a runtime execution using?

## 3. Three Core Signals: Logs, Metrics, and Traces

These three telemetry types complement each other. None fully replaces the other two.

| Signal | Answers | Example |
| --- | --- | --- |
| Log | What happened and what are the details? | Parser emitted diagnostic in `order.dsl` |
| Metric | How often did it happen, and for how long? | p95 compile time increased |
| Trace | Which components did a run traverse? | Build flowed from queue to compiler, tests, and registry |

### 3.1. Logs

Logs are point-in-time event records. A log can hold severity, timestamp, component, pipeline ID, step ID, and contextual fields.

Good logs should be structured for filtering and querying. Free-text messages remain useful for humans, while structured fields enable aggregation and correlation.

### 3.2. Metrics

Metrics are measurements aggregated over time. Examples:
- Pipelines started.
- Succeeded and failed pipelines.
- Per-stage durations.
- Diagnostics by severity.
- Artifacts created.
- Queue depth.
- Memory usage.
- Retry counts.

Metrics need controlled names, types, units, and labels.

### 3.3. Traces

Traces represent a single execution flowing across components. Each trace comprises spans, where each span represents a stage or call.

Example:

~~~text
Trace: build-8f21
  queue.wait                  120 ms
  workspace.resolve           85 ms
  parser.run                 340 ms
  semantic.analysis          510 ms
  generator.run              760 ms
  tests.run                 2400 ms
  artifact.package           190 ms
  registry.publish           230 ms
~~~

Traces reveal where time is spent and parent-child relationships among operations.

### 3.4. Combining the Three Signals

A metric alert may report rising build failure rates. Operators open a trace to find the failing stage, then open logs for that span to read the exact diagnostic. All three signals should share trace IDs, pipeline IDs, or corresponding correlation fields.

## 4. Observability Data Model

An observability system needs a consistent schema across pipelines, stages, tasks, artifacts, and runtime executions.

### 4.1. Pipeline Run

A pipeline run can store:

~~~text
PipelineRun
  pipelineId
  runId
  projectId
  sourceRevision
  definitionVersion
  trigger
  environment
  startedAt
  finishedAt
  status
  actor
  correlationId
~~~

`runId` identifies one execution. `pipelineId` identifies the pipeline definition or kind. Never collapse both concepts into one ID.

### 4.2. Stages and Tasks

~~~text
StageRun
  stageId
  runId
  name
  status
  startedAt
  finishedAt
  attempt
  parentStageId
  inputReferences
  outputReferences
~~~

A stage can contain multiple tasks or substages. `parentStageId` reconstructs the execution tree.

### 4.3. Standardized Statuses

Statuses may include:

- `QUEUED`: waiting for a worker.
- `RUNNING`: executing.
- `SUCCEEDED`: completed successfully.
- `FAILED`: failed.
- `CANCELLED`: cancelled.
- `SKIPPED`: skipped due to conditions.
- `TIMED_OUT`: exceeded time limit.
- `BLOCKED`: unable to run due to dependencies.
- `RETRYING`: waiting for the next attempt.

Distinguish `SKIPPED` from `SUCCEEDED`. A stage skipped due to an unmet condition is not equivalent to a stage that ran and succeeded.

### 4.4. Timestamps and Durations

Store start and end timestamps in a uniform standard, typically UTC. Compute duration from timestamps or measure with monotonic process clocks to prevent clock-skew errors.

### 4.5. Resource Identity

All logs and diagnostics attached to files or artifacts should use stable URIs or resource IDs. Never store only worker-machine absolute paths, as those paths are meaningless to viewers on other machines.

## 5. Correlation IDs and End-to-End Tracing

A pipeline can span editors, APIs, queues, workers, compilers, artifact registries, deployment controllers, and runtimes. A mechanism is needed to link those events.

### 5.1. Identifier Types

- Pipeline ID: pipeline kind or definition.
- Run ID: one specific execution.
- Stage ID: a stage within the pipeline.
- Task ID: a small unit of work.
- Trace ID: a distributed trace.
- Span ID: a span inside a trace.
- Correlation ID: links related business operations.
- Artifact ID: output identifier.
- Deployment ID: a deployment run.

IDs can be linked but should not be used interchangeably.

### 5.2. Propagating Correlation Context

When one stage spawns the next task, it forwards appropriate context:

~~~text
Pipeline Run
  runId = run-123
  traceId = trace-abc
  correlationId = order-domain-build-7

Compile Task
  runId = run-123
  traceId = trace-abc
  parentSpan = compile-stage
~~~

Across API calls or messages, propagate context via protocol headers or metadata.

### 5.3. Async Boundaries

Queues and message brokers break synchronous call chains. Producers must attach trace context to messages; consumers restore context upon processing. Otherwise, traces terminate at publish and start unrelated traces in consumers.

### 5.4. Fan-Out and Fan-In

When a stage spawns parallel branches, each branch gets child spans or trace links. When branches converge, the parent stage waits for required results and records aggregate status.

### 5.5. Avoid Unstable Identifiers

Do not use emails, usernames, or source contents as correlation IDs. IDs should avoid personal data, be unpredictable where needed, and have appropriate lifecycles.

## 6. Observing Each DSL Pipeline Stage

Each stage emits characteristic metrics and diagnostics. Per-stage observability separates language, toolchain, and deployment environment errors.

### 6.1. Workspace Loading and Dependency Resolution

Track:
- Files and modules discovered.
- Dependency resolution duration.
- Missing or mismatched-version dependencies.
- Cache hits/misses.
- Workspace size.
- Files ignored by configuration.

Failures here can prevent the parser from ever running. Logs should identify the unresolvable dependency or resource.

### 6.2. Parsing

Track:
- Files parsed.
- Per-file and total parse duration.
- Syntax error counts.
- Warning counts.
- Source size.
- Parser cache hit rate.
- Unusually slow-parsing files.

Diagnostics should include source URI, range, error code, and clear messages. Avoid shipping full source text into telemetry.

### 6.3. Semantic Analysis

Track:
- Symbol resolution time.
- Type checking time.
- Unresolved references.
- Type mismatches.
- Dependency cycles.
- Symbol index size.
- Cache invalidation and rebuilds.

Separate semantic errors from syntax errors so users know parsing succeeded while the program is semantically invalid.

### 6.4. Validation

Validators check business constraints, security policies, schema compatibility, and project conventions.

Track:
- Rules executed.
- Rules passed/failed.
- Duration per validator.
- Rule timeouts.
- Diagnostic severities and categories.
- Rule set versions.

A slow validation rule can bottleneck pipelines even when parsing and compilation are fast.

### 6.5. Compilation and Code Generation

Track:
- Compilation time.
- AST node or IR instruction counts.
- Files generated.
- Output sizes.
- Generator warnings.
- Target profiles.
- Cache hits.
- Compiler and generator versions.

Generated code must link back to source revisions and mapping metadata.

### 6.6. Packaging

Track:
- Files in the package.
- Total artifact size.
- Packaging duration.
- Included dependencies.
- Checksums.
- Signing outcomes.
- Manifest validation.

If a package omits a module or includes the wrong dependency version, component lists and used manifests are needed.

### 6.7. Testing

Track:
- Tests discovered.
- Passed, failed, skipped counts.
- Per-suite duration.
- Flaky tests.
- Coverage if available.
- Test environments.
- Linked logs and reports.

Do not record only total failed tests. Link each failure to its test case and tested artifact.

### 6.8. Publishing and Deployment

Track:
- Target registry or environment.
- Artifact ID and checksum.
- Upload duration.
- Deployment strategy.
- Rollout progress.
- Health checks.
- Rollbacks.
- Post-deployment outcomes.

Distinguish publish success from deploy success. An artifact may be stored in the registry even if deployment fails.

### 6.9. Runtime

Post-deployment, track:
- Execution counts.
- Success and error rates.
- Processing latency.
- Queue lag.
- Retries and timeouts.
- State transitions.
- Resource consumption.
- Dependency calls.
- Running artifact versions.

Runtime telemetry must link back to artifacts and DSL definition versions for traceability.

## 7. Structured Logging

Structured logging records logs as schema-defined fields, typically serialized as JSON or equivalent formats.

Example:

~~~json
{
  "timestamp": "2026-11-15T08:30:00Z",
  "level": "ERROR",
  "service": "dsl-compiler",
  "event": "semantic_validation_failed",
  "runId": "run-123",
  "stage": "semantic-analysis",
  "traceId": "trace-abc",
  "sourceUri": "workspace://sales/order.dsl",
  "diagnosticCode": "DSL-TYPE-014",
  "message": "Expected Decimal but found String"
}
~~~

### 7.1. Common Fields

Standardize:
- `timestamp`.
- `severity`.
- `service`/`component`.
- `environment`.
- `event name`.
- `run ID`.
- `stage ID`.
- `trace ID`.
- `resource URI`.
- `error code`.
- `duration`.
- `outcome`.

### 7.2. Severity

Common levels:
- `TRACE`: very fine detail for deep investigation.
- `DEBUG`: development information.
- `INFO`: normal progress.
- `WARN`: abnormal condition that allows continuation.
- `ERROR`: an operation failed.
- `FATAL`: component cannot continue.

Use severity levels consistently. Do not log every diagnostic as `ERROR` if the pipeline is allowed to proceed per policy.

### 7.3. Stable Event Names

Use structured event names like `compile.started`, `compile.completed`, or `deploy.failed`. Avoid using full free-form sentences as event keys since they cannot be aggregated easily.

### 7.4. Diagnostic Codes

Stable error codes link logs, documentation, and quick fixes. Messages can be localized or refined while codes stay constant.

### 7.5. Log Volume

Do not emit a log for every AST node in normal builds unnecessarily. Use sampling, log levels, and configurable instrumentation detail to prevent log flooding.

## 8. Metrics and Choosing Indicators

Metrics must answer specific operational questions. Overly large or aimless metric sets clutter dashboards.

### 8.1. Counters

Counters increment on events and never decrease over the metric's lifetime:

~~~text
dsl_pipeline_runs_total
dsl_pipeline_failures_total
dsl_diagnostics_total
dsl_artifacts_published_total
~~~

Categorize using labels such as pipeline type, stage, or result.

### 8.2. Gauges

Gauges represent instantaneous values that rise or fall:

~~~text
dsl_pipeline_queue_depth
dsl_active_build_workers
dsl_active_workflow_instances
dsl_runtime_memory_bytes
~~~

### 8.3. Histograms

Histograms capture value distributions, commonly used for durations or payload sizes:

~~~text
dsl_stage_duration_seconds
dsl_compile_duration_seconds
dsl_deploy_duration_seconds
dsl_runtime_execution_duration_seconds
~~~

Histograms enable calculating percentiles such as p50, p95, and p99 depending on the metrics backend.

### 8.4. Success Rate

Success rates need explicit denominators:

~~~text
successful_runs / completed_runs
~~~

Exclude in-flight or cancelled runs from the denominator if measuring completion success rate. Publish definitions so dashboards stay consistent.

### 8.5. Throughput

Throughput measures pipelines or artifacts completed per time interval. For runtimes, measure events or workflow transitions per second.

### 8.6. Queue Metrics

Queue depth, oldest message age, and processing lag separate slow workers from genuinely long-running pipelines.

### 8.7. Resource Metrics

Monitor CPU, memory, disk, network, file descriptors, and worker utilization. When compilers process large workspaces, memory pressure can trigger GC pauses or OOMs.

### 8.8. Cardinality

Never put run IDs, full file paths, user IDs, or commit SHAs into high-cardinality metric labels. Those belong in logs and traces. Metric labels should have bounded value sets like stage, result, target, and controlled compiler versions.

## 9. Distributed Tracing

Distributed tracing follows a pipeline across multiple processes and services.

### 9.1. Traces and Spans

A trace is a tree or graph of causally linked spans. Spans record:
- Operation name.
- Start/end timestamps.
- Parent span.
- Attributes.
- Status.
- Events.
- Links to other spans.

### 9.2. Per-Stage Spans

Example:

~~~text
pipeline.run
  workspace.resolve
  parser.parse
  semantic.check
  validator.execute
  generator.compile
  tests.execute
  artifact.package
  registry.publish
  deployment.rollout
~~~

Spans identify which stage dominates execution time.

### 9.3. Span Events

A long span can record events such as cache misses, retries, emitted diagnostics, or worker reassignments without spawning separate spans for every tiny step.

### 9.4. Error Status

When a span fails, record status and error type. Do not merely mark status `ERROR` without an error code or link to a specific diagnostic.

### 9.5. Retry Spans

Each attempt can be a child span or an event within the operation's span. Represent attempts consistently so retry counts and backoff delays are visible.

### 9.6. Sampling

Not all traces need full retention. Sample by percentage, on errors, or above duration thresholds. Tail-based sampling retains error or high-latency traces, though it requires collector support and sufficient resources.

### 9.7. Trace Context Propagation

When invoking services or sending messages, propagate trace context using compatible standards such as W3C Trace Context where adopted. Avoid inventing non-standard headers if integrating multiple tools.

## 10. Pipeline State and Progress

Beyond logs and telemetry, users need an understandable state model to track progress.

### 10.1. Pipeline States

~~~text
QUEUED
  |
  v
RUNNING
  |
  +--> SUCCEEDED
  |
  +--> FAILED
  |
  +--> CANCELLED
  |
  +--> TIMED_OUT
~~~

Pipelines can also enter `BLOCKED` if prerequisites are unmet.

### 10.2. Stage States

A stage can be:
- Waiting on dependencies.
- Running.
- Succeeded.
- Failed.
- Skipped.
- Retrying.
- Cancelled.

UIs should display per-stage status rather than a single global spinner.

### 10.3. Progress Percentage

Percentages are meaningful only when weights and total work can be estimated. For pipelines with dynamic branches or unknown task counts, percentages can mislead.

Display current stage, completed task count, and remaining task count rather than false-precision percentages.

### 10.4. Dependency Graphs

UIs can render pipeline DAGs highlighting running, succeeded, and failed nodes. For large graphs, group stages or collapse subgraphs.

### 10.5. Queue Wait Time vs. Execution Time

A stage may take long because it waited on workers or dependencies. Separating queue wait time from execution time pinpoints the true cause.

## 11. Diagnostics and Linking Back to DSL Source

A key value of DSL observability is mapping build or runtime errors back to exact source locations.

### 11.1. Diagnostic Schema

A diagnostic may include:

~~~text
Diagnostic
  code
  severity
  message
  sourceUri
  sourceRange
  stage
  runId
  relatedLocations
  documentationUri
~~~

### 11.2. Source Mapping

If a DSL compiles to host code or bytecode, the compiler should store source maps linking generated locations back to DSL sources. Runtime exceptions can use these maps to display source files and lines.

### 11.3. Cross-Stage Diagnostics

A validator warning may arise during validation while pointing to a source declaration. A runtime error may occur post-deployment while pointing to a DSL expression. Diagnostics should preserve both detection location and source location.

### 11.4. Related Locations

A type error may involve both a variable's declaration and its usage site. UIs should display related locations instead of only a single line.

### 11.5. Diagnostic Deduplication

One error may surface across multiple stages or repeat across dependent files. Apply deduplication rules by code, resource, range, and context without erasing occurrence counts.

### 11.6. Build Failure Summaries

Summaries should show:
- First failing stage.
- Error code.
- Error and warning counts.
- Affected files or modules.
- Links to logs/traces.
- Suggested next actions.

## 12. Pipeline Dashboards

Dashboards aggregate statuses and trends so users and operators quickly assess system health.

### 12.1. Overview Dashboards

May include:
- Pipeline runs over time.
- Success rate.
- Failure rate.
- Median and p95 duration.
- Queue depth.
- Active workers.
- Artifact publication rate.
- Deployment health.

### 12.2. Per-Stage Dashboards

Display average and percentile durations for parser, semantic analysis, validation, generator, tests, packaging, and deploy. Allow comparisons across compiler versions or project groups.

### 12.3. Per-Project Dashboards

Allow filtering by:
- Project.
- Branch or source revision.
- DSL version.
- Compiler version.
- Target environment.
- Trigger type.
- Outcome.

### 12.4. Runtime Dashboards

Track execution counts, state distributions, error rates, latencies, retries, timeouts, and queue lag. For workflows, inspect how many instances sit in each state and dwell times.

### 12.5. Dashboards Need Drill-Down Context

A rising failure-rate chart needs filters and links to failing runs. Aggregated numbers without drill-down are hard to investigate.

## 13. Alerting and SLOs

Alerts highlight conditions requiring action. Do not alert on every warning, as noise causes operators to ignore critical alerts.

### 13.1. Symptom-Based Alerts

Examples:
- Build failure rate exceeding threshold.
- Sustained rise in p95 compile duration.
- Oldest queued message age exceeding limit.
- Deployment health checks failing.
- Runtime error rate spiking.
- Worker memory persistently near limits.

### 13.2. Cause-Based Alerts

May alert on:
- Dependency registry unreachable.
- Compiler worker OOM.
- Schema validation service timeouts.
- Artifact signing failures.

Cause-based alerts help when signals are crisp, yet should not replace user-impacting symptom alerts.

### 13.3. SLIs

Service Level Indicators reflect service quality. Examples:
- Percentage of valid builds completing within target time.
- Deployment success rate.
- Time from commit to artifact readiness.
- Percentage of workflow executions completing without technical errors.

### 13.4. SLOs

A Service Level Objective sets targets for SLIs over a time window. For instance, 95% of standard pipeline builds finish within 10 minutes over a month. Real numbers must reflect operational needs and data.

### 13.5. Error Budgets

Error budgets represent acceptable failure or SLO violation allowances per period. As budgets deplete, teams can prioritize reliability work over shipping features.

### 13.6. Alert Fatigue

Every alert needs an owner, severity, clear condition, and runbook. Avoid duplicate alerts for one root cause or alerts that lead to no action.

## 14. Error Analysis and Troubleshooting

Good investigation workflows move from symptoms to blast radius, then follow traces and logs to root cause.

### 14.1. Start from Run ID

Locate the failed pipeline run by run ID or project and timestamp. Confirm source revision, compiler version, trigger, and environment.

### 14.2. Find the Failing Stage

Identify which stage failed first. Subsequent stages may be `SKIPPED` due to dependencies rather than independent errors.

### 14.3. Open Traces

Inspect per-span durations, retries, queue waits, and service calls. Spot spans with error status or anomalous durations.

### 14.4. Read Linked Logs

Filter logs by run ID, trace ID, stage ID, and diagnostic code. Read the first failing message, as downstream errors are often cascading consequences.

### 14.5. Inspect Artifacts and Configuration

Verify compiler, generator, dependencies, target profile, environment variables, and artifact checksums. A build may succeed yet deploy the wrong artifact.

### 14.6. Compare Passing and Failing Runs

Diff source revisions, configs, dependency locks, toolchain versions, cache states, and environments. This pinpoints regression-inducing changes.

### 14.7. Verify After Remediation

Rerun the pipeline with identical inputs where reproducible. Verify the previously failing stage, new artifacts, and deployment health. Never trust an overall `SUCCEEDED` status if critical stages were unintentionally `SKIPPED`.

## 15. Observing Performance and Bottlenecks

Slow pipelines stem from CPU processing, I/O, queues, networks, or slow external dependencies.

### 15.1. Critical Path

In a DAG, the critical path is the stage chain dictating earliest completion of the whole pipeline. Optimizing stages off the critical path may not improve total duration.

### 15.2. Queue Wait

With scarce workers or high load, pipelines wait long before starting. Measure queue wait separately from stage execution duration.

### 15.3. Cache Observability

Track:
- Cache hit rate.
- Cache miss rate.
- Cache lookup duration.
- Cache invalidations.
- Cache size.
- Cache key/version.

High cache hit rates are unhelpful if caches are stale or produce wrong outputs. Monitor cache key correctness.

### 15.4. Resource Profiling

CPU and memory metrics show high-level trends. For granular bottlenecks, attach profilers or runtime diagnostics selectively. Avoid collecting heavy profiles on every build.

### 15.5. Parallelism

Track active workers, waiting tasks, synchronization overhead, and resource contention. Adding workers raises throughput yet also increases memory use and contention.

### 15.6. Dependency Latency

Compilers may depend on registries, schema services, or remote APIs. Dedicated spans for each external call separate slow compilers from slow dependencies.

### 15.7. Regression Detection

Compare durations across compiler versions, project sizes, and stages. Control confounding variables such as warm/cold caches, worker types, and load levels.

## 16. Artifact Provenance and Build Reproducibility

Observability must answer which inputs produced an artifact.

### 16.1. Artifact Metadata

An artifact manifest can record:

~~~yaml
artifactId: sales-domain-2026.11.15.42
sourceRevision: 7f31c2a
dslVersion: 3.4.0
compilerVersion: 2.8.1
generatorVersion: 1.6.2
target: production-runtime
createdAt: 2026-11-15T08:30:00Z
checksum: sha256:...
~~~

This metadata enables artifact traceability and verification.

### 16.2. Build Provenance

Provenance describes:
- Source revision.
- Build definition.
- Toolchain.
- Dependencies.
- Build parameters.
- Worker environment.
- Artifact digest.
- Triggering user or system.

### 16.3. Reproducible Builds

A build is reproducible if identical sources, dependencies, and configurations produce equivalent artifacts as defined by the system.

Practices to support this:
- Pin dependency versions.
- Record toolchain versions.
- Normalize unstable timestamps or metadata where appropriate.
- Record generator configuration.
- Control environment inputs.
- Use artifact checksums.

### 16.4. Artifact Lineage

One artifact can produce another, such as DSL source generating SQL migrations or API schemas. Lineage tracks which outputs depend on which inputs.

### 16.5. Deployment Mapping

Deployment records must link artifact digests, environments, rollouts, and timestamps. When runtime errors occur, trace back to the corresponding artifact and source revision.

## 17. CI/CD Observability

CI/CD typically triggers pipelines automatically on commits, pull requests, tags, or schedules.

### 17.1. Trigger Metadata

Record trigger type, branch, revision, pull request, or scheduled run. Never treat branch names as security authorization inputs.

### 17.2. CI Stages

CI may include:
- Checkout.
- Dependency restore.
- Parsing and validation.
- Compilation.
- Unit tests.
- Integration tests.
- Static analysis.
- Packaging.

Each stage requires its own status and logs.

### 17.3. CD Stages

CD may include:
- Artifact verification.
- Approval.
- Deployment.
- Health checks.
- Traffic shifting.
- Rollback.

Observability should show which rollout phase a deployment is in and which versions are receiving traffic.

### 17.4. Approvals and Manual Gates

When a pipeline awaits approval, report status as `BLOCKED` or `WAITING_APPROVAL` rather than `RUNNING` indefinitely. Record actor, timestamp, and decision outcome.

### 17.5. Rollbacks

Rollback is a distinct pipeline activity. Record before/after artifacts, reason, health checks, and outcomes. Never erase failed deployment history.

### 17.6. Environment Parity

Configuration drift across dev, staging, and production causes failures. Record config fingerprints or version references for comparison without leaking secrets into telemetry.

## 18. Observability for DSL Runtimes

Once artifacts deploy, runtimes continue emitting telemetry.

### 18.1. Execution Identity

Each workflow execution or DSL request needs an execution ID linked to artifact version, tenant, or business key per security policy.

### 18.2. Runtime Events

Events may include:
- `ProgramStarted`.
- `WorkflowStarted`.
- `StateTransitioned`.
- `ActionStarted`.
- `ActionCompleted`.
- `RetryScheduled`.
- `TimeoutTriggered`.
- `WorkflowCompleted`.
- `WorkflowFailed`.

### 18.3. State Transition Traces

Each transition should record previous state, event, guard outcome, next state, action outcome, and duration. Guard expressions may reference sensitive data, so log outcomes or codes rather than full payloads.

### 18.4. Dependency Calls

When DSL actions invoke databases, APIs, or message brokers, emit child spans for dependency calls recording operation name, duration, outcome, and retry count.

### 18.5. Runtime Health

Track:
- Active workflow instances.
- Event queue lag.
- Action execution duration.
- Worker saturation.
- Timeout rates.
- Retry rates.
- State dwell times.
- Unhandled event counts.

### 18.6. Business Metrics

Measures like completed orders or approval rates can be tracked, though keep business metrics separate from technical metrics. Business metrics need clear definitions and data access controls.

## 19. Telemetry Security and Privacy

Logs, traces, and metrics can expose source code, configuration, customer data, or operational secrets. Observability requires data policies.

### 19.1. Data Minimization

Record only fields needed for operations. Never log full DSL source, request payloads, or context objects by default.

### 19.2. Redaction

Mask or strip:
- Access tokens.
- Passwords.
- API keys.
- Connection strings.
- Personal data.
- Payment data.
- Secrets in environment variables.

Apply redaction before telemetry leaves processes holding sensitive data.

### 19.3. Access Control

Permissions to view logs, traces, and artifact provenance may differ from permissions to view source or production data. Enforce authorization by project, tenant, environment, and sensitivity level.

### 19.4. Retention

Set retention limits per data type:
- Aggregated metrics may stay longer.
- Detailed logs may have shorter retention.
- Full traces may be sampled and stored per policy.
- Audit records may carry distinct retention mandates.

### 19.5. Tenant Isolation

Never let dashboard queries or trace searches return another tenant's data. Enforce authorization in the backend rather than merely filtering in the UI.

### 19.6. Telemetry Integrity

Untrusted clients may emit forged logs or spoof run IDs. Telemetry ingestion services must authenticate sources and validate schemas. Critical audits need tamper-resistant storage by design.

### 19.7. Secrets in Error Messages

Exceptions can contain URLs, queries, or connection strings. Strip credentials and unnecessary details before displaying or shipping logs.

## 20. Sampling, Retention, and Cost

Telemetry incurs storage, bandwidth, query, and operational costs. Balance granularity against investigative value.

### 20.1. Log Sampling

High-frequency `DEBUG` or success logs can be sampled. Retain critical `ERROR` logs in full, while avoiding logging millions of repeats during cascading failures.

### 20.2. Trace Sampling

Head sampling decides whether to record at trace start. Tail sampling decides after observing outcomes, e.g., keeping error or high-latency traces.

### 20.3. Metric Cardinality

Restrict labels to finite value sets. Never create distinct metrics per run, user, or file.

### 20.4. Retention Tiers

Tier storage into:
- Hot data for fast short-term querying.
- Cold data for historical investigation.
- Long-term summaries for trend analysis.

### 20.5. Adaptive Detail

When pipelines fail or breach thresholds, boost log verbosity for a single run or worker group. Avoid leaving global debug logging enabled long-term.

### 20.6. Cost Attribution

Attribute costs by project, stage, or environment using CPU time, memory usage, storage, and network transfer. Keep high-cardinality identifiers out of unsuitable metric backends; use billing records or aggregated logs instead.

## 21. Tooling and Integration Standards

Observability ecosystems typically comprise instrumentation SDKs, collectors, storage, and UIs.

### 21.1. OpenTelemetry

OpenTelemetry provides APIs, SDKs, and conventions for traces, metrics, and logs. Using open standards integrates DSL toolchains with diverse backends without vendor lock-in.

### 21.2. Collectors

Collectors ingest telemetry, enrich resource attributes, batch, filter, redact, and export to backends. Collectors decouple compiler instrumentation from storage configuration.

### 21.3. Backends

Backends store:
- Metric time series.
- Log events.
- Distributed traces.
- Profiles.
- Deployment events.

Some platforms unify multiple signals; others use specialized systems.

### 21.4. Instrumentation Boundaries

Instrument at meaningful boundaries:
- Pipeline runs.
- Stages.
- Compiler phases.
- External dependency calls.
- Artifact operations.
- Deployment operations.
- Runtime executions.

Avoid overly fine-grained instrumentation without a specific operational question.

### 21.5. Semantic Conventions

Span, metric, and resource attribute names should follow shared conventions where available. This enables reusable queries and dashboards across services.

### 21.6. Avoid Backend Lock-In

Applications should emit telemetry over stable APIs or protocols. Backend-specific dashboards and alerts can be managed separately, while core business logic stays independent of visualization tools.

## 22. Pipeline Observability Design Example

Suppose a DSL project has a pipeline:

~~~text
Resolve Dependencies
Parse
Semantic Check
Validate
Generate SQL
Run Tests
Package
Publish
Deploy to Staging
Health Check
~~~

### 22.1. Pipeline Run Record

~~~json
{
  "runId": "run-2026-0042",
  "project": "sales-domain",
  "sourceRevision": "7f31c2a",
  "dslVersion": "3.4.0",
  "compilerVersion": "2.8.1",
  "target": "staging",
  "status": "FAILED",
  "failedStage": "Run Tests"
}
~~~

### 22.2. Trace

~~~text
pipeline.run
  dependency.resolve       180 ms  OK
  parser                   420 ms  OK
  semantic.check           610 ms  OK
  validation               270 ms  OK
  sql.generate             350 ms  OK
  tests                   4.8 s   ERROR
    test.order-total       1.1 s  FAILED
    test.customer-filter   0.4 s  OK
  package                 SKIPPED
  publish                 SKIPPED
  deploy                  SKIPPED
~~~

### 22.3. Diagnostics

The `order-total` test can link back to DSL source location and generated SQL. Developers inspect assertion failure, trace span, and test logs.

### 22.4. Dashboard

An overview dashboard might show:
- Last 42 runs.
- 38 succeeded, 4 failed.
- p95 duration is 7.2 seconds.
- 3 failures occurred in tests.
- 1 failure stemmed from dependency resolution.

### 22.5. Artifact Traceability

Because tests failed, no package was created. When packaging succeeds on another run, the artifact manifest stores source revision, compiler version, target, and checksum so deployments verify exact inputs.

## 23. Testing Observability Systems

Observability itself needs testing. If a pipeline runs without emitting telemetry or emits wrong data, teams lose investigative visibility during incidents.

### 23.1. Instrumentation Tests

Verify:
- Stage start and completion events.
- Accurate statuses.
- Non-negative durations.
- Attached run ID and trace ID.
- Error status set when stages fail.
- Retries recorded.

### 23.2. Context Propagation Tests

Build pipelines spanning queues and service calls. Verify trace context passes across producer, message, consumer, and dependency calls.

### 23.3. Schema Tests

Validate logs and events against schemas. Field changes require appropriate versioning or migrations.

### 23.4. Failure Injection

Intentionally trigger:
- Parser errors.
- Dependency timeouts.
- Worker crashes.
- Test failures.
- Unavailable registries.
- Deployment health check failures.

Confirm statuses, logs, metrics, traces, and alerts accurately reflect conditions.

### 23.5. Sampling Tests

Verify error and high-latency traces are retained per policy while successful traces are sampled.

### 23.6. Security Tests

Verify secrets never appear in logs, traces, dashboards, or exports. Confirm users cannot query telemetry belonging to other tenants.

### 23.7. Alert Tests

Use synthetic data to verify thresholds, notification routing, deduplication, recovery, and runbook links.

### 23.8. Performance Overhead

Measure instrumentation cost enabled vs. disabled. Telemetry must not noticeably slow pipelines or cause memory pressure.

## 24. Workflow for Implementing Observability in a DSL Pipeline

Follow these steps:

### Step 1: Map the Pipeline and Dependency Graph

List stages, tasks, queues, services, artifacts, and runtime boundaries. Identify sequential, parallel, and asynchronous steps.

### Step 2: Define Operational Questions

Select questions to answer: where pipelines fail, which stages are slow, artifact provenance, active deployments, and runtime errors.

### Step 3: Standardize Identities and Schemas

Define run ID, stage ID, trace context, artifact ID, statuses, and diagnostic schemas. Avoid inventing multiple field names for the same concept.

### Step 4: Instrument Key Boundaries

Emit spans and logs for pipelines, stages, compiler phases, dependency calls, packaging, publishing, deployment, and runtime executions.

### Step 5: Choose Purposeful Metrics

Start with run counts, failure counts, durations, queue waits, worker saturation, artifact rates, and runtime error rates. Control label cardinality.

### Step 6: Propagate Context Across Async Boundaries

Attach trace context to messages, jobs, and deployment events. Test fan-out and fan-in.

### Step 7: Link Diagnostics Back to DSL Source

Preserve source ranges and generated mappings. Provide links from pipeline failures to file, line, and diagnostic code.

### Step 8: Build Dashboards and Alerts

Create overview, per-stage, per-project, and runtime dashboards. Alert on symptoms and impact, attaching owners and runbooks.

### Step 9: Establish Security and Retention

Mask data, enforce permissions, isolate tenants, control access, and configure retention per telemetry type.

### Step 10: Test and Iterate

Use failure injection, load tests, and incident reviews to add missing signals. Remove unused metrics or logs.

## 25. Common Design Mistakes

**Logging only a single `build failed` line.** Operators cannot tell which stage or cause failed. Record stage status, error code, and links to traces/logs.

**Having logs without metrics.** Hard to track trends or spot gradual degradation. Measure durations, failure rates, queue depths, and throughput.

**Having metrics without drill-down.** Dashboards flag anomalies without pointing to offending runs. Link metrics to logs and traces via shared attributes.

**Each service inventing its own correlation ID.** Traces break at queue or service boundaries. Propagate uniform context across requests and messages.

**Using run ID as a metric label.** Unbounded cardinality overloads metrics backends. Keep granular IDs inside logs and traces.

**Not separating queue wait from execution time.** Teams optimize the compiler while the real bottleneck is scarce workers. Measure both intervals separately.

**Not linking generated code to DSL source.** Runtime errors point only to generated files. Save source maps and artifact metadata.

**Not recording compiler or generator versions.** Hard to reproduce regressions. Record toolchain versions in runs and artifact provenance.

**Logging entire payloads.** Can leak source, secrets, or personal data. Minimize data, redact, and enforce access controls.

**Too many alerts.** Operators suffer alert fatigue and ignore critical alerts. Alert on symptoms with clear owners and actionable runbooks.

**Ignoring `SKIPPED` stages.** Pipelines may appear successful even though a mandatory step did not run due to misconfiguration. Record skip reasons and validate dependencies.

**Not testing telemetry.** Instrumentation can drop context or emit wrong statuses undetected. Test trace propagation, schemas, and failure scenarios.

## 26. Conclusion

Pipeline observability illuminates state, progress, performance, and failure causes across building, deploying, and executing DSLs. Effective observability unites structured logs, metrics, distributed traces, pipeline states, diagnostics, dashboards, and alerts. Signals must connect via run IDs, stage IDs, trace contexts, and artifact identities.

For DSLs, observe each stage distinctly: dependency resolution, parsing, semantic analysis, validation, code generation, testing, packaging, publishing, deployment, and runtime. Source maps together with artifact provenance trace errors from runtime back to exact DSL sources and toolchains. Security, redaction, access control, retention, and cardinality must be designed upfront so telemetry stays useful without leaks or excessive cost.

Start by mapping the pipeline and defining key operational questions, then instrument major boundaries, standardize context, and build drill-down dashboards. When every run traces from source to artifact and runtime, teams diagnose incidents faster, catch bottlenecks earlier, and deploy DSLs more reliably.
