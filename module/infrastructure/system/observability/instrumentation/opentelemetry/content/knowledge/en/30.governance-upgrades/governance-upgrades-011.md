# Boundaries for Experimenting with New Signals Like Profiles

OpenTelemetry continues expanding observability capabilities beyond traces, metrics, and logs. Profiles are an example of a newer signal that can answer questions the three traditional signals do not fully explain: which function consumes CPU, where time is spent holding locks, which allocations create garbage collection pressure, or which execution threads hold resources during a window. However, emerging signals often vary across versions in maturity, data formats, SDKs, Collector components, and backend support.

Therefore, clear boundaries must be set for profiling experiments: define the question to solve, bound workloads and collection durations, isolate experimental pipelines from stable telemetry flows, control sensitive data, and measure overhead before expanding. Profiles should complement traces, metrics, and logs—not replace existing signals or become a mandatory production dependency before the ecosystem meets operational requirements.

## What Questions Do Profiles Answer?

Traces describe the path of a request or operation; metrics show trends and resource utilization; logs record events and error details. Profiles sample execution activity or resource usage over time to show where costs concentrate in code.

Common profile types:

| Profile type | Questions it can answer | Notes for experimentation |
| --- | --- | --- |
| CPU profile | Which functions or call stacks consume CPU? | Choose a representative duration and sampling rate; avoid profiling too long. |
| Wall-clock profile | Where is wall time spent, including waiting on I/O or scheduler? | Interpreted differently from CPU profiles; waiting time does not mean CPU is busy. |
| Allocation profile | Which code paths create excessive objects or allocations? | Can add overhead and large payloads; limit duration. |
| Heap profile | Which objects retain memory at snapshot time? | May reveal internal data structure details; restrict access control. |
| Lock/mutex profile | Which threads wait on or hold locks for long periods? | Meaningful only if the runtime/profiler supports this profile type. |
| Thread/goroutine profile | What states are execution threads in? | Capabilities and terms depend on runtime; in Java distinguish platform threads and virtual threads. |

For Java/Spring Boot, CPU, allocation, heap, and lock contention are common practical questions. Profile producers may be in-JVM profilers, agents, or external runtime mechanisms. Clearly establish where profiles are generated, at what process level, and how they tie to service/version/environment before ingesting them into an OpenTelemetry platform.

## Distinguishing Profiles from Traces, Metrics, and Logs

| Signal | Unit of observation | Typical use | Boundaries to preserve |
| --- | --- | --- | --- |
| Traces | Spans and relationships between operations | Finding slow requests, errors, and dependencies | Do not equate trace sampling with profile sampling. |
| Metrics | Measurements aggregated over time | Tracking SLIs/SLOs, rates, errors, and saturation | Never turn stack frames or function names into high-cardinality metric labels. |
| Logs | Point-in-time events/records | Explaining specific events and errors | Never dump profile payloads or sensitive data into logs for debugging convenience. |
| Profiles | Execution samples, call stacks, or resource distributions over an interval | Finding CPU hotspots, allocations, memory retention, and contention | Manage overhead, symbolization, duration, and access controls separately. |

A profile typically spans a broader time range and workload than a single span. A trace identifies which request was slow; a profile in that window can pinpoint the CPU-burning code path. Metrics show CPU rising; a profile breaks that usage down by call stack. Logs record deployments or concurrent events. When signals share consistent Resources and timestamps, operators can move seamlessly from problem detection to root-cause localization.

## Why Set Experimentation Boundaries?

Profiles and emerging signals can evolve across releases in data models, semantic conventions, OTLP support, SDK APIs, Collector pipelines, and backend ingestion. Enabling them broadly before verifying compatibility can cause issues:

- Producers emit profiles while the Collector lacks the corresponding receiver or exporter.
- The backend accepts payloads without properly supporting queries or symbolization.
- Different versions interpret attributes, sample types, or resource metadata differently.
- Overly frequent profile collection spikes CPU, memory, network, or disk.
- Stack/symbol data or labels expose internal details inappropriate for broad sharing.
- An experimental component destabilizes steady traces, metrics, or logs pipelines.
- Dashboards or alerts depend on an unstable schema, making future upgrades difficult.

Experimentation boundaries let you test value and cost within a reversible scope. They also clarify whether experimental data informs production decisions or serves purely for technical evaluation.

## Evaluating Maturity and Compatibility

Before choosing a tool or configuration, build a versioned compatibility matrix:

| Component | What to verify | Questions to answer |
| --- | --- | --- |
| Profiler/JVM integration | JVM version, profiler version, Java Agent/SDK integration | Does it support the runtime and profile types needed? |
| Data model | Profile sample types, stack representations, timestamps, and attributes | Which schema represents the data? |
| SDK/exporter | APIs and protocol supporting profiles | Does the producer export the format the Collector expects? |
| OTLP/protocol | Protocol version and signal support | Are producer and receiver compatible? |
| Collector | Distribution, version, receivers, processors, exporters, and feature gates | Does the actual binary include profile components? |
| Backend | Ingest, storage, query, symbolization, and retention | Can the backend read and render profiles properly? |
| Instrumentation context | Resource, service version, trace/span correlation | Can profiles be attributed to the right service and workload? |

Do not assume a Collector supporting traces, metrics, and logs automatically supports profiles. Certain capabilities may exist only in specific distributions or versions while components remain experimental. Verify documentation and release notes for the exact binary rather than copying configs untested from another environment.

### Recording the Compatibility Matrix

An experiment record should contain at minimum:

- Java runtime and Spring Boot versions.
- Profiler or agent version, attachment method, and required privileges.
- OpenTelemetry SDK/Java Agent version if involved in exporting.
- Collector distribution, image digest, and version.
- Components/feature gates required for profiles.
- Protocol/schema version and supported profile types.
- Backend version, ingest mode, and symbolization capability.
- Results from export, query, overhead, and recovery tests.

Tie the compatibility matrix to config revisions or release records. When upgrading any component, you can immediately see which version pairs are tested and which require re-verification.

## Isolating Experimental Scope from Stable Pipelines

Never allow an experimental profiles pipeline to disrupt the processing path of SLO-serving traces, metrics, and logs. Isolate along these boundaries:

- **Workload:** select only one service or a canary group not carrying critical traffic.
- **Runtime:** use dedicated profiler configs, limiting which processes or containers allow attachment.
- **Endpoint:** use an internal endpoint dedicated to profile traffic.
- **Collector:** use an experimental Collector instance or deployment when components are still experimental or have distinct resource profiles.
- **Pipeline:** separate signals/pipelines and exporters per supported capabilities; never assume every Collector version shares identical `profiles` pipeline support.
- **Backend:** use a dedicated tenant, project, or namespace to avoid mixing experimental data with production data.
- **Retention:** enforce short retention and restricted access on experimental profiles.

The boundary model can be visualized as follows:

```mermaid
flowchart LR
    A[Canary Java service] --> B[Profiler / profile producer]
    B --> C[Experimental endpoint]
    C --> D[Isolated Collector]
    D --> E[Experimental profile backend]
    F[Stable traces metrics logs] --> G[Stable Collector pipeline]
    G --> H[Production backends]
```

This diagram illustrates the isolation principle, not specific component names. Receiver, exporter, and pipeline names for profiles depend on the distribution/version; enable them only after confirming binary support.

### Protecting Stable Pipelines

If sharing a Collector process, measure the impact of profile ingestion on CPU, memory, queues, disk, and exporter workers. If profile payloads are large or components remain experimental, a separate Collector instance establishes cleaner fault and resource isolation. When sharing a process, bound resources and queues, and ensure experimental configs do not alter processor or exporter ordering on existing pipelines.

Never make an experimental extension/processor a required dependency for stable traces, metrics, or logs pipelines. Enable features in an isolated canary environment first and merge only after verifying compatibility, reliability, and rollback.

## Selecting Workloads and Collection Windows

Profiles need representative workloads. A service with zero traffic or trivial synthetic tests produces profiles unrepresentative of production behavior. Conversely, attaching profilers to every instance during peak hours can add substantial overhead.

Design experiments in steps:

1. Pick a service with a clear performance question, such as rising CPU after a release.
2. Pick a canary instance or small cohort that can be observed separately.
3. Capture a baseline window before enabling the profiler.
4. Run a representative workload covering request rate, concurrency, and dependencies.
5. Enable profiling with bounded duration and sampling rate.
6. Disable profiling and compare CPU, memory, latency, throughput, and error rates against the baseline.
7. Repeat at different load levels if needed to correlate load with hotspots.

Do not collect heavy continuous profiles merely because the backend can store them. Match the profile type to the hypothesis; a CPU profile does not directly answer memory retention questions, and a heap profile cannot replace an allocation profile.

## Measuring Overhead and Application Impact

Each profiler collects differently. Sampling profilers sample periodically or on events; instrumentation-based profilers add cost at instrumented points. Real-world impact depends on the JVM, runtime flags, workload, profile type, and sampling frequency.

Measure at minimum:

- Application CPU usage before, during, and after profiling.
- Heap usage, allocation rate, and GC pauses.
- Request latency p50/p95/p99 and throughput.
- Error rates and timeouts.
- Profile payload size and network bytes.
- CPU/memory of the profiler, agent, and Collector.
- Processing, ingest, and symbolization time at the backend.

Set experiment stop thresholds upfront—for example, automatically disabling the profiler or rolling back configs if p95 latency or error rate breaches agreed guardrails. Specific thresholds must come from the service's baseline and SLOs, never one universal percentage across all workloads.

### Separating Profiler Cost from Application Cost

When profiling raises CPU, distinguish whether the increase comes from workload shifts or the profiler. Compare the profiled canary against an unprofiled control instance over the same period and under roughly equivalent load. If only a single instance exists, alternate baseline/on/off windows while accounting for traffic changes.

Do not conclude a profiler is safe solely because average CPU rose little. Check tail latency, GC pauses, lock contention, and startup/shutdown. A profiler can heavily impact rare code paths even when service-wide averages shift little.

## Controlling Sensitive Data in Profiles

Profiles commonly include stack frames, package/class/method names, symbols, modules, thread names, runtime metadata, and producer-attached labels. These can reveal code structure, internal service names, build paths, or implementation details. If labels are drawn from request context, profiles may inadvertently carry tenant IDs, user IDs, dynamic routes, or business data.

Before exporting profiles outside a workload:

- Never attach request bodies, tokens, passwords, emails, or personal data to profile labels.
- Avoid labeling by user/session/request IDs, which are both sensitive and high-cardinality.
- Review exposure of package/class/method names to external backends or tenants.
- Protect debug symbols and source mappings; restrict access to authorized users.
- Encrypt transport and enforce least-privilege read access on the profile backend.
- Set short retention for experimental profiles and purge data once the goal is complete.
- Record profile source, service owner, environment, and collection timestamp.

While profiles may exclude raw application payloads, never assume they are harmless. Stack traces and symbols can expose internal components, and custom labels can carry sensitive values. Apply data classification before expanding collection scope.

## Correlating Profiles with Traces and Metrics

Profiles gain value when aligned with the timestamps and service context of traces/metrics. For instance, metrics show CPU spiking at 10:15; traces show `/checkout` slowing down; profiles in the same window pinpoint the CPU-heavy call stack.

For meaningful correlation:

- Use consistent `service.name`, `service.version`, environment, and host/pod metadata.
- Synchronize clocks across applications, Collectors, and backends.
- Record profile window start/end and active workloads.
- If implementations support trace/span correlation inside profiles, verify semantics and backend rendering before relying on it.
- Do not assume every profile sample carries `trace_id` or `span_id`; correlation depends on producer, protocol, and backend.
- Never copy Trace ID or Span ID into high-cardinality metric labels.

Profiles typically aggregate samples across an interval, whereas traces describe individual operations. Avoid attaching an entire profile to an artificial span without an accurate temporal/semantic relationship. Cross-reference by Resource and timestamp first; rely on trace/span links only when the data model and implementation explicitly support them.

## Collector-Layer Boundaries

The Collector can receive, process, and forward profiles if the distribution/version includes matching components. Before configuring, verify:

- Does the receiver support the profile signal and format emitted by the producer?
- Do processors preserve or properly handle profile payloads?
- Can the exporter forward profile data to the target backend?
- Does internal telemetry expose accepted/refused/sent/failed profile data?
- Are queues, memory limiters, and storage sized for profile payload sizes?
- Do components require enabling experimental feature gates?

Do not copy a traces pipeline configuration, rename it to `profiles`, and assume it works. Pipeline structure, component IDs, and signal support must match the actual Collector version. Where official distribution support is absent, keep profiles on the tool's separate experimental path rather than inside managed production pipelines.

### Pre-Deployment Support Verification

Create a binary verification table:

| Check | Result to record |
| --- | --- |
| Collector image/version | Exact tag and digest. |
| Profile receiver | Present/absent; component name and stability status. |
| Profile processor | Present/absent; supported operations. |
| Profile exporter | Present/absent; target backend and format. |
| Feature gate | Name, default state, and enable/disable setting. |
| Internal metrics | Whether accepted/refused/sent/failed metrics are observable. |
| Restart/upgrade | Whether queues/profile state are compatible and recoverable. |

If any required component is unsupported, mark the experiment ineligible for end-to-end rollout. Never rely on an unverified conversion path in production solely to make dashboards display profiles.

## Versioning and Schema Evolution

While emerging signals mature, data models and semantic conventions may shift. Record:

- Producer/profiler version and profile format.
- Exported protocol or schema version.
- Collector version and processing components.
- Backend/parser/symbolizer versions.
- Resource attribute and label mappings.
- Breaking changes across experiment waves.

Segregate experimental data by tenant/index or namespace so newer schemas do not break queries on older profiles. When upgrading versions, re-run compatibility tests and verify the backend can still parse historical data if needed.

Never treat an unstable profile schema as a mandatory cross-team integration contract. If shared, clearly publish its experimental status, version, retention, and support limits.

## Controlled Experimentation Process

A profiles experiment can be gated into stages:

### Gate 1: Define Objectives

- Write the exact performance question to answer.
- Pick the matching profile type.
- Define service, environment, owner, and experiment duration.
- Set guardrails for CPU, latency, memory, and error rate.
- Identify potential sensitive data and authorized viewers.

### Gate 2: Verify Compatibility

- Check JVM/profiler/SDK versions.
- Check Collector distribution and profile component support.
- Check protocol/schema and backend ingest/query support.
- Confirm TLS/authentication transport and storage.
- Validate configurations in a test environment.

### Gate 3: Canary

- Pick one instance or small workload.
- Capture a baseline with profiler disabled.
- Enable profiling with bounded duration/rate.
- Monitor overhead and payload quality.
- Disable profiling and verify the application returns to baseline.

### Gate 4: Evaluate

- Did the profile answer the initial question?
- Is data tagged with accurate service/version/environment?
- Does backend querying and symbolization work properly?
- Did overhead stay within guardrails?
- Did any sensitive data or unexpected cardinality appear?
- Did the Collector and backend stay stable throughout?

### Gate 5: Expansion Decision

Expand only when value is proven, components are compatible, overhead is acceptable, data handling is approved, and a rollback runbook exists. Otherwise, keep the experiment narrowly scoped or stop and document blockers.

## Rollback and Stopping the Experiment

Every experiment needs a shutdown path before starting. The runbook should specify:

1. How to disable the profiler or detach the agent.
2. How to roll back Collector configs/feature gates.
3. How to block the profile endpoint if data risks going to the wrong destination.
4. How to handle pending queues/profile payloads.
5. How to revoke credentials and backend access.
6. How to purge experimental profiles per retention/data policies.
7. How to confirm stable traces, metrics, and logs remain unaffected.

Do not wipe queues or storage immediately during rollback without accounting for pending data and retention requirements. Never leave a profiler enabled merely to avoid losing experiment data once overhead breaches guardrails; prioritize workload safety and stability.

## Acceptance Criteria for a Profiles Experiment

| Category | Criteria |
| --- | --- |
| Technical value | Profiles answer the defined question with reproducible results. |
| Compatibility | Producer, Collector, and backend support the tested format/schema. |
| Data quality | Service/version/environment, timestamps, and profile types are clear. |
| Overhead | CPU, memory, latency, and error rate remain within guardrails. |
| Security | Labels, symbols, endpoints, credentials, and retention are controlled. |
| Isolation | Experimental pipeline causes no degradation to stable traces, metrics, and logs. |
| Operations | Dashboards, owner, runbook, rollback, and time bounds are in place. |
| Governance | Experimental status and version compatibility are documented. |

## Mistakes to Avoid

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Enabling profiles across all production on day one | Unpredictable overhead and volume; hard to isolate faults. | Start with a canary workload. |
| Assuming every Collector supports profiles | Config rejected or profiles never exported. | Verify distribution/version and component support. |
| Using profiles instead of traces | Loses request-level detail and dependency relationships. | Use profiles to complement traces/metrics/logs. |
| Profiling too long or too frequently | Spikes CPU, memory, disk, and network. | Enforce explicit duration, rate, and schedule bounds. |
| Putting user/request IDs in profile labels | Data leakage and high cardinality. | Use stable Resources and strip sensitive identifiers. |
| Assuming profiles always carry trace/span IDs | Correlation queries break or fail silently. | Verify correlation support in producer/data model/backend. |
| Treating experimental schemas as production contracts | Upgrades break parsers and dashboards. | Version schemas and isolate experimental tenants/indexes. |
| Lacking a rollback plan | Difficult to halt when overhead or leaks occur. | Write and rehearse the runbook before enabling. |

## Checklist Before Expanding Profiles

- Performance question and profile type are clearly defined.
- Canary workload, duration, and sampling rate are bounded.
- JVM/profiler/SDK/Collector/backend compatibility is verified.
- Data model, protocol, and schema versions are documented.
- Profile pipeline is isolated from stable telemetry flows where needed.
- Resource attributes and timestamps sufficiently identify service/version/environment.
- Trace correlation is relied upon only when explicitly supported by implementations.
- Labels, symbols, and payloads have been reviewed for sensitive data.
- CPU, memory, latency, error rate, payload, and storage overhead stay within guardrails.
- Dashboards, alerts, owner, retention, and rollback runbook are in place.
- Existing traces, metrics, and logs remain undegraded post-experiment.

Experimentation boundaries for emerging signals like profiles let organizations evaluate benefits without jeopardizing stable observability platforms. Start from a concrete performance question, choose a canary workload, verify producer–Collector–backend compatibility, bound overhead, and control sensitive data. Profiles add call-stack and resource insights alongside traces, metrics, and logs; expand only once schema, operations, security, and rollback are all verified.
