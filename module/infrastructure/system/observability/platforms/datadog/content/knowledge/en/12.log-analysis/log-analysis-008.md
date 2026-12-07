# Pivoting from Logs to Traces, Hosts, Containers, and Source Code

An error log is an entry point to an investigation, not the whole story. A trace can show which operations a request went through; host and container views reveal resource conditions; source code helps explain the logic of the exact running version.

Datadog can provide transitions across these views when corresponding data, instrumentation, and integrations are configured. Coexisting in one platform does not automatically wire every link. Each pivot requires valid identifiers and target data still available within your access scope.

This lesson walks through starting from a log, checking context, and drilling deeper without mistaking time correlation for causal proof.

## 1. Four investigation paths from a log

```mermaid
flowchart TD
    L[Log under investigation] --> T[Trace: execution path and timing]
    L --> H[Host: machine or node conditions]
    L --> C[Container/Pod: specific workload and lifecycle]
    L --> S[Source code: logic of deployed artifact]
    X[Service, env, version, and time] --> L
    X --> T
    X --> H
    X --> C
    X --> S
```

| Pivot target | Primary question | Required identifier/context |
| --- | --- | --- |
| Trace | Which operation failed or was slow, and where did the request go? | Trace ID, span ID where applicable, `service`/`env`, and time |
| Host | Does the machine/node show signs of resource constraints? | Source-accurate host, lifecycle, and time |
| Container/Pod | Which workload emitted the log; were there restarts/limits/replacements? | Container/Pod identifiers and deployment metadata |
| Source code | Which logic produced the situation and in which version? | Repository, commit/artifact, file/line, or required mapping info |

Not every source has a host or container. Serverless or managed service logs have different resource models. Do not fabricate a host just to create a link.

## 2. Inspect the log before switching screens

Open the details of a representative record and note:

- `service`, environment, and `version` when present.
- Official timestamp and investigation window.
- Event type, outcome, and severity level.
- Recognized trace/span ID if present.
- Host, container, Pod, namespace, and cluster per source.
- Error type, message, and stack trace if relevant.
- Version/source code metadata per supported mechanisms.

### 2.1. Distinguish source fields from normalized fields

A JSON string containing `hostname` or `trace_id` does not prove Datadog recognized them for linking. A pipeline may need to parse or remap them into supported formats.

Check the final context in the record. If a field still sits inside `message` as plain text, it may not participate in correlation as intended.

### 2.2. Preserve time across pivots

A log can arrive later than the event timestamp. Target views need a time window containing the event, not just the moment the user opened the log.

Note a shared window with enough pre/post context for the hypothesis. If changing windows, record why so you avoid comparing data from different phases.

## 3. From log to trace

### 3.1. Trace ID and span ID have distinct roles

A Trace ID identifies the trace of a tracked unit of work. A Span ID identifies an operation within that trace. A distributed trace can cross multiple services.

Tracing context can be injected into logs by supported libraries. Illustrative example:

```json
{
  "service": "checkout-api",
  "env": "lab",
  "version": "lab-v1",
  "message": "Synthetic payment timeout",
  "request_id": "lab-demo-001",
  "dd.trace_id": "<TRACE_ID_PROVIDED_BY_TRACER>",
  "dd.span_id": "<SPAN_ID_PROVIDED_BY_TRACER>"
}
```

These IDs are placeholders, not for generating real correlation data. Actual field names and formats must follow your active library and pipeline.

### 3.2. Request ID is not automatically a trace ID

An application may generate a `request_id` for log searching. That value is helpful, but it cannot automatically open a trace without a corresponding correlation mechanism.

Do not truncate, cast numerically, or copy `request_id` into a trace field just to populate a matching field name. Keep the identifier format emitted by the tracer intact to avoid precision loss or unsupported representations.

### 3.3. Pivot via the provided link

If log details include a correlation link to a trace, open it and verify:

1. The trace contains the expected service and operation.
2. Timestamps align with the investigation window.
3. The associated span makes contextual sense for the log.
4. Route, dependency, or outcome do not contradict.

Even an active link needs content verification. Mispropagated context across async tasks can attach an ID that does not describe the right operation.

### 3.4. Read the trace to place the log in the execution path

The log might say "payment timeout", while the trace shows:

- Which call spent the wait time.
- Whether retries or sequential calls occurred.
- Whether the request recovered from a child span error.
- Whether portions of time are uninstrumented.

Do not sum all span durations to infer total latency; spans can nest or run in parallel. A failing child span also does not automatically prove the final request outcome failed.

### 3.5. Why might a log have an ID yet fail to open a trace?

Possibilities include:

| Possibility | What to check |
| --- | --- |
| ID not recognized properly | Field, type, and format after parse/remap |
| Trace not ingested/retained | Sampling and data policies along the tracing path |
| Trace/log past retention | Availability window for each telemetry type |
| Wrong `service`/`env` or window | Identity and time configuration |
| Missing permissions | Target data access scope |
| Context lost in async/threads | Instrumentation mechanism and context lifecycle |

Not finding a trace does not prove the request never occurred. Logs and traces have separate collection, sampling, and retention paths.

## 4. From log to host

### 4.1. Host must be the relevant source

In pipelines using a forwarder or collector, the transport component's host can differ from the application machine. If misattributed, pivoting leads to a resource that cannot explain the error.

For containers, `host` typically relates to the node running the container, not a dedicated machine exclusive to one service. Keep scope clear.

### 4.2. Check resources in the same time window

In the appropriate host view, inspect data that can test the hypothesis:

- CPU usage and capacity/limits.
- Memory, pressure, or signs of process termination.
- Disk/filesystem and I/O.
- Network/connections per collection capabilities.
- Other processes or workloads sharing resources.

High host CPU coinciding with error logs is a correlation requiring further inspection. It could come from another workload or reflect legitimate heavy processing.

### 4.3. Host identity and lifecycle

Hostnames can be reused or underlying instances replaced. Current metrics do not necessarily describe the same resource present when an older log occurred.

Combine time, cloud/instance resource identifiers, and provided metadata. Do not rely solely on matching display names.

### 4.4. When no host data exists

The source may be managed/serverless, host monitoring may not be enabled, or history may have expired. Document the gap and use a resource view suited to the platform.

Do not overwrite `hostname` in a pipeline just to force logs onto a host that happens to have data.

## 5. From log to container or Pod

### 5.1. Container ID differs from logical name

A container ID identifies one concrete resource instance. A `service`, Deployment, or application name identifies a logical layer that outlives individual containers.

A service rollout creates multiple containers over time. Verify the container in the log was the one running at event time.

### 5.2. Kubernetes metadata needs full context

Dimensions like Pod, namespace, cluster, and node help pinpoint workloads. Identical namespace names can exist across multiple clusters.

In multi-container Pods, distinguish the application container from sidecars. A proxy sidecar log is not automatically an application code log, even though both serve the same request journey.

### 5.3. Signals to inspect

| Info group | Question |
| --- | --- |
| Lifecycle | Did the container/Pod restart, get replaced, or fail readiness? |
| Resources | Did it approach CPU/memory limits or get throttled? |
| Capacity | Did replica/worker counts change? |
| Version | Which image/artifact is the container running? |
| Context | Do node, namespace, and cluster match the log source? |

These capabilities depend on collected metadata and metrics. Having a container ID in a log does not guarantee full historical metrics or events remain for that container.

### 5.4. Relating containers and hosts

If multiple Pods on the same node fail together, the host/node view helps check shared resource domains. If only one container is affected, inspect that workload's limits and configuration.

This is a narrowing heuristic, not an absolute causal rule. A remote dependency can also affect only a subset of Pods due to routing or config.

## 6. From log or stack trace to source code

### 6.1. Conditions for source code links

Opening the right code requires enough information to identify:

- The repository containing the code.
- The deployed commit or artifact version.
- The corresponding file and line, or runtime metadata/debug mapping.
- Supported connectivity and repository read permissions.

Having `service:checkout-api` alone does not tell you which repository or line of code ran.

Datadog provides Source Code Integration and code linking in supported contexts. It must be configured for your runtime, build process, and integration; do not assume every stack trace automatically produces accurate links.

### 6.2. Git and version metadata

Fields/tags like repository URL and commit SHA can participate in linking per supported capabilities. Various build/instrumentation flows provide this metadata differently, so confirm against your active deployment.

`version` is a release identity; it may be a build label rather than a commit SHA. If a label is reused across artifacts, pinpointing exact source becomes unreliable.

A contract might document:

```text
Service: checkout-api
Release version: release-42
Repository: managed repository
Commit: SHA of the code building artifact release-42
Artifact/image: deployed and verifiable build
```

Never place tokens or passwords inside repository URLs in telemetry.

### 6.3. Line numbers must match the deployed build

Suppose a synthetic stack trace shows:

```text
SyntheticPaymentTimeout: payment attempt timed out
  at com.example.checkout.PaymentClient.authorize(PaymentClient.java:87)
  at com.example.checkout.CheckoutService.submit(CheckoutService.java:142)
```

Files and line numbers are illustrative. Line 87 on the current default branch may differ from line 87 of the commit built for deployment.

When opening source, verify commit and path before analyzing. Matching filenames do not prove the code you are reading is the code that ran.

### 6.4. Debug info and mapping

Some runtimes/artifacts need line tables, source maps, or equivalent mapping artifacts to link accurately. Optimized, bundled, or transpiled code may need dedicated supporting data.

Know whether the build step generates and supplies those artifacts via supported mechanisms. Do not guess a line of code from a message when mapping evidence is missing.

### 6.5. Where the error throws differs from deeper cause

The line throwing a timeout may be where the issue was caught, not what slowed the dependency. A stack can include wrappers and inner causes.

Use source to understand timeout, retry, exception handling, and logging logic, then compare with traces and effective runtime config. Values hardcoded in source may also be overridden by environment config.

## 7. Keep scope consistent when moving across views

Switching screens can alter filters or time bounds. Before concluding, verify:

| Context | What to keep explicit |
| --- | --- |
| `service` | The service under investigation or a dependency in the trace? |
| `env` | Did lab/test/prod shift? |
| `version` | Which release is being viewed? |
| Time | Does the window include both the log and target telemetry? |
| Resource | Do host/container match lifecycle and source? |
| Dataset/permissions | Which data is available to the current identity? |

A valid trace can span multiple services, so keep the originating service in mind to anchor entry without forcing every span to share one name.

A host view aggregates multiple workloads, so do not attribute every fluctuation there solely to the service under review.

## 8. Example investigation from a timeout log

### Starting point

A log from `checkout-api`, in `lab`, from a specific test version reports a timeout to the payment dependency. The record includes trace context and container metadata.

### Step 1: inspect the trace

The trace shows the request spent most of its duration in two sequential calls to the dependency. The log corresponds to one timed-out attempt; the final outcome must be read from the corresponding parent span/response.

This separates a single attempt's error from the end-user request's final failure.

### Step 2: inspect the container

Check whether the container restarted or hit resource limits in the same window. If no such signs appear, the container-resource hypothesis lacks support from available data.

Do not assert absolutely "container is unrelated" from a single normal metric; note collection limits and carry forward unanswered questions.

### Step 3: inspect the host/node

Check CPU, memory, I/O, or relevant data. If sibling workloads on the same node look normal, that adds context on blast radius without proving the dependency is root cause.

### Step 4: open source at the exact commit

Inspect timeout/retry logic at relevant frames. Compare against runtime config for the deployed version, since code may hold only defaults.

If you spot a retry policy change, treat it as a hypothesis to verify against deploy timestamps, representative traces, and before/after data.

### Step 5: confirm after action

After adjusting per lab procedure, generate new requests and check traffic, latency, errors, traces, and logs. A log disappearing once traffic stops is not sufficient proof of recovery.

## 9. When links are missing or point to the wrong place

| Symptom | Where to check |
| --- | --- |
| Log has no trace ID | Instrumentation, log injection, and execution context |
| ID present but trace link fails | Parse/format, sampling/retention, permissions, and time range |
| Log links to collector host | Source/hostname mapping in forwarding path |
| Container not found now | Resource replaced, historical window, and retained data |
| Namespace right, workload wrong | Cluster, Pod, container, and logical identity |
| Source link opens current branch | Repository/commit mapping mismatch with artifact |
| File matches, line meaning differs | Commit, build artifact, debug/source mapping |
| Stack trace exists without code link | Feature support, repo/commit metadata, and repo permissions |
| One error line appears in many traces | Check context propagation, multiple events, or duplicate logging |

When automatic links are missing, you can still pivot manually using reliable identifiers. Record steps and certainty; never invent repositories, commits, or hosts to fill gaps.

## 10. Metadata quality is part of instrumentation

Points to maintain:

- Consistent `service`/`env`/`version` across logs and traces.
- Trace context preserved across async calls, threads, and service boundaries.
- Host/container metadata reflects true origin, not only transport layers.
- Timestamps parsed/remapped per contract.
- Build metadata links `version` to artifact/commit.
- Error fields and stack traces parsed per supported capabilities.

Updating a logging library, tracer, image, or forwarder can break one link in the chain. Verify after such changes with an identifiable synthetic operation.

Do not add `trace_id` to every metric tag just to correlate. Aggregated metrics and operation identifiers play different roles; logs and traces hold per-operation detail via designed mechanisms.

## 11. Access permissions and sharing evidence

Having read access to logs does not automatically grant access to traces, hosts, or repositories. Links can point to data outside an identity's scope.

When investigating, work within assigned permissions and document limitations. A link blocked by permissions does not mean source data is broken.

When sharing reports, include queries, time windows, version identifiers, and supporting fields. Do not copy unnecessary keys, headers, or payloads. For exercises, use synthetic data and authorized repositories/artifacts.

## 12. Reproducible investigation report

A brief note can cover:

```text
Starting log: service/env/version, time, and error type
Trace: valid ID/context, operation, and latency/outcome evidence
Container/Pod: lifecycle-accurate origin, limits, and related events
Host/node: same-window conditions, co-located workloads to note
Source: repository, commit/artifact, files/frames inspected
Hypothesis: what the data supports
Limitations: missing data, sampling, retention, or permissions
Next check: action or test to perform
```

Not every investigation needs all four paths. Follow the path that answers the open question. An input-data validation error might be explained in source without inspecting every host metric.

## 13. Common mistakes

| Mistake | Consequence | How to improve |
| --- | --- | --- |
| Treating `request_id` as `trace_id` | Broken link or missing trace | Use tracer context and supported formats |
| Treating forwarder host as app host | Investigating wrong resource | Preserve origin in mapping |
| Checking current container for old run's log | Mismatched version/resource | Match identifiers and lifecycle |
| Seeing high CPU simultaneously and claiming cause | Confusing correlation with mechanism | Check traces, scope, and other workloads |
| Calling a child span error a failed request | Misjudging impact | Read outcome with retries and parent span |
| Opening `main` branch at stack trace line | Reading wrong deployed code | Match commit/artifact |
| Treating source defaults as runtime config | Overlooking env overrides | Verify effective config |
| Treating missing link as no event | Ignoring sampling/permissions/retention | Classify the missing link |

## 14. Hands-on exercise: investigating from one log

In an authorized environment:

1. Generate or select a synthetic log from an instrumented operation.
2. Record `service`/`env`/`version` and official timestamp.
3. Verify trace/span IDs are properly recognized.
4. Open the trace or search by ID; confirm the related operation.
5. Identify the host/container/Pod that actually emitted the log if the source model uses those resources.
6. Inspect one same-time resource signal and state what it proves.
7. Identify the deployed artifact or commit.
8. Open the version-accurate frame/file if source integration and permissions allow.
9. Identify one missing link and what to check—do not fabricate metadata.
10. Write a conclusion with observations, hypothesis, and next verification step.

This lesson is complete when you move from a log to context matching the right origin, time, and version. Datadog's links then become pathways to corroborating evidence, enabling methodical investigation rather than opening multiple screens and inferring causality from coincidence.