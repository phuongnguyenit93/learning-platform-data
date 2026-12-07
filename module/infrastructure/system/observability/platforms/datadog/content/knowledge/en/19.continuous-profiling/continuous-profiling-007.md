# Connecting Profiles to Services, Versions, and Traces

## 1. Learning Objectives

A profile can point to code consuming high CPU, yet to use that finding operationally, you must know which service, which version, and which operation is under investigation. Attributing the wrong version or attributing an entire process profile to a single request can lead you to fix a real hotspot that is not the incident's cause.

Connecting profiles with APM in Datadog starts with consistent identity tags, followed by time windows and runtime integration capabilities. The goal is not merely opening two screens side by side; you need to know what each link actually proves.

After this lesson, you will be able to:

- Design `service`, `env`, and `version` tags to correlate profiles with traces and metrics.
- Distinguish metadata-based correlation from trace/span context-based linking.
- Select the right span and version inside a multi-service distributed trace.
- Explain why a profile exists without a matching trace, or why a trace lacks profiling data.
- Troubleshoot mismatched metadata, missing versions, misaligned time windows, and insufficient attribution data.
- Evaluate a change using profiles from the exact deployed version, matching workload, and operational outcomes.

Direct linking capabilities and granularity depend on language, runtime, tracer/profiler versions, and configuration. This lesson does not assume every application shares the same linking mechanism.

## 2. Three Levels of Correlation to Distinguish

Correlation can be viewed as three levels of evidence:

| Level | Shared data | What you can state | What you cannot yet state |
|---|---|---|---|
| Same logical scope | Service, env, version, time | Profile and trace belong to the workload group under investigation | All CPU in the profile belongs to that request |
| Same execution scope | Also process, instance, or matching metadata if present | Narrowed to the relevant process or resource | All work in that process belongs to one trace |
| Integration-supported linking | Context or association per runtime capability | Profiling data is tied to an operation via a specific mechanism | Every stack of every execution was recorded |

Sharing tags and timestamps is useful evidence for narrowing where to look. It does not automatically establish causality for every CPU sample. One process can concurrently serve many requests, consumers, schedulers, and background tasks.

Conversely, having a direct link from APM does not remove sampling limits. Understand which data, time window, and unit the association covers before interpreting it.

## 3. Stable Identities Bring Signals Together

Three dimensions commonly used to align telemetry are:

- `service`: the logical application or service being observed.
- `env`: the operating environment, such as staging or production.
- `version`: the software version running within the identified scope.

Example of an instance with intended configuration:

```text
service = checkout-api
env     = staging
version = checkout-2026.11.29.1
```

Values must reflect the same workload across profiles, spans, and relevant metrics. Do not just look at a dashboard named “checkout” and assume all underlying telemetry carries identical identity tags.

| Component | Expected value in example |
|---|---|
| Spans from checkout app | Service `checkout-api`, env `staging`, version `checkout-2026.11.29.1` |
| Profile from checkout process | Same service, env, and version for that process |
| Metrics used for comparison | Able to select the matching workload and environment |
| Deployment metadata | Running artifact actually matches the declared version |

This is an identity contract to verify, not a guarantee that every telemetry source inherits tags identically. Confirm what data was actually emitted.

## 4. Service Is a Logical Name, Not an Instance Name

If every pod or restart generates a new `service` name, viewing trends and comparing profiles of the same application becomes difficult. Instance names, hostnames, pods, or containers belong to a separate resource-identity layer.

Example distinction:

```text
Logical service: checkout-api
Instance: a specific pod or process
Version: checkout-2026.11.29.1
```

Multiple instances of the same service and version can be aggregated to understand workload behavior. When one instance is anomalous, narrow down with appropriate resource metadata instead of changing the service name.

One process can also emit spans for multiple dependency types or have integration rules that rename services on client spans. Do not assume every service name appearing in a distributed trace has a separate profiler-instrumented process of that same name.

For instance, a JDBC span representing a database call does not mean the database server is profiled by the application JVM's profiler. The JVM profile shows client-side code and in-JVM work; understanding database server resources requires appropriate database-side telemetry.

## 5. Env Prevents Cross-Environment Contamination

The same service name can exist across development, staging, and production. If `env` is missing or inconsistent, a profile from a load test can slip into a production incident analysis.

A common mistake is the app setting `env=prod` while another telemetry source uses `env=production`. Both intend the same thing yet behave as two distinct values when filtering. Standardize on a convention and verify actual configuration.

When investigating, record clearly:

```text
Service being viewed:
Env being viewed:
Time range:
Which source confirms this is the intended environment?
```

Do not guess and alter queries to force old metadata to match. If historical data was sent with wrong identity tags, document the historical limitation and fix the configuration source for future runs.

## 6. Version Must Match the Running Artifact

`version` is most useful when it pinpoints a specific software build tied to artifacts and code changes. You can use a release number or an immutable build identifier per organizational convention.

Pitfalls to avoid:

- Reusing `latest` for different artifacts.
- Reusing the same version across two builds with different code.
- Using request timestamps as version.
- Putting pod IDs or user IDs into version.
- Deploying a new artifact while leaving an old version config variable in place.

If profiles report the new version while the process still runs the old artifact, any regression conclusion starts off wrong. Verify from deployment pipelines and observable runtime details, not just intended values in config files.

Version does not necessarily describe every execution condition. Two instances running the same artifact may differ in feature flags, configuration, quotas, or traffic. When such factors affect behavior, document them to explain comparisons.

## 7. A Single Consistent Configuration Source

In deployments using standard environment variables, the three values are often expressed as:

```text
DD_SERVICE=checkout-api
DD_ENV=staging
DD_VERSION=checkout-2026.11.29.1
```

This snippet illustrates identity tags, not a complete profiler activation guide. Whether profiling is enabled, the runtime is compatible, and data uploads successfully are separate checks.

Configuration sources can include deployment manifests, runtime arguments, deployment tooling, or other integrations. When multiple sources set values, know the precedence order of the exact tracer/profiler in use. Do not assume an environment variable always overrides every other source.

A sound deployment workflow pulls `service`, `env`, and `version` from a unified source and passes them to all necessary components. After process startup, verify via permitted configuration checks and actual received telemetry.

Do not dump the entire process environment into logs just to check three tags. Environments can hold API keys, tokens, or passwords. Read and record only the required identity fields through permitted operational methods.

## 8. Profile and Span Metadata Can Travel Different Paths

A system may simultaneously involve:

```mermaid
flowchart LR
    D[Deploy metadata] --> R[Runtime configuration]
    R --> T[Tracer creates spans]
    R --> P[Profiler creates profiles]
    T --> A[APM]
    P --> F[Profile analysis]
    A -. correlation or supported association .-> F
```

The diagram shows identity sources and data paths conceptually, not an internal Datadog join mechanism.

An Agent seeing a host tag does not prove the profiled process received the right application version. Likewise, a span having the right version does not automatically prove profiler configuration and profile uploads are working.

Verify independently:

1. Which artifact is the runtime actually running?
2. Which identity tags do application spans carry?
3. Which identity tags do received profiles carry?
4. Which resource tags narrow down the same instance or process if needed?
5. Is direct linking supported and properly enabled?

Keeping these questions separate avoids fixing the wrong layer. If spans are right while profiles lack `version`, do not rename the entire `service` just to force the two datasets near each other.

## 9. Choose the Right Span in a Distributed Trace

A distributed trace can cross multiple services, each running a different version:

```text
gateway       version gateway-12
    checkout  version checkout-42
        pricing   version pricing-18
        database client span
```

If investigating CPU in `checkout`, select `checkout`'s span or processing segment and the profile from the `checkout` process. `gateway`'s version is not the version of every service in the trace.

During a rollout, the same service can also run multiple active versions simultaneously. One incoming request may hit `checkout-42`, while another hits `checkout-41`. Do not attribute every trace rooted at a new version to new versions on all downstream hops.

APM reveals call relationships among operations; metadata on each service or relevant span helps select the right deployment. Profiles must be filtered to the actual workload under analysis.

If a dependency span carries a service name assigned by an integration, check whether it represents a client call or an application with its own process. Seeing that name does not automatically mean server-side profiling is collected.

## 10. Workflow from Trace to Profile

A practical sequence:

1. Select a trace or request group with clear symptoms: slow, errored, or resource-heavy.
2. Identify the span/service needing explanation instead of defaulting to the root span.
3. Note `service`, `env`, `version`, and timing of that operation.
4. If direct supported association exists, use it and read the linked data scope.
5. If not, search profiles using metadata and a matching time window, noting clearly that this is scope-based correlation.
6. Select the profile type matching your question: CPU, allocations, or supported wait data.
7. Confirm process, threads, or active filters match the intended workload.
8. Cross-check metrics and logs before concluding the cause.

You do not need to force an overly narrow time range if profiles are aggregated over a wider window. However, widening the window brings additional work into the analysis, so document that explicitly.

If there are too few samples to explain one brief request, you can analyze a group of similar requests on the same endpoint/version. When doing so, conclusions apply to the workload group rather than proving every stack of the original individual request.

## 11. Workflow from Profile to APM

Sometimes you spot a CPU increase first and see a large stack in the profile. Work in the reverse direction:

```text
Profile has hotspot
    → which service/env/version?
    → which process and time window?
    → application request work or background work?
    → which APM endpoint or operation could relate?
    → did latency, errors, and throughput change correspondingly?
```

A wide serialization branch might come from higher request volume, larger payloads, or reprocessing the same data. Profiles show only where resources go; APM and workload data help distinguish those hypotheses.

If a stack belongs to a background scheduler or consumer, do not force it into an HTTP trace to continue investigating. Background work can compete for CPU with an API without having any parent-child relationship with API requests.

In that case, inspect job schedules, job throughput, process CPU, and API latency over the same period. That is resource contention between workloads, unlike a request directly calling a slow dependency.

## 12. One Profile Can Contain Multiple Kinds of Work

During a collection window, one process can concurrently execute:

- Multiple requests across many endpoints.
- Asynchronous callbacks.
- Consumers or schedulers.
- Cache refreshes and administrative tasks.
- GC, runtime threads, and library threads.

Therefore, total CPU in a profile does not automatically belong to an open trace. If an association mechanism filters or attributes weight to an operation, understand which samples it includes and what it omits.

Especially with asynchronous work, a span may finish before background work completes, or context might not propagate cleanly across scheduling boundaries. CPU still exists in the process, yet request association may differ from expectations.

Do not fix this by copying trace IDs into every profile label or keeping a global active span. Context linking must follow supported mechanisms with proper lifecycles so context does not leak across reused worker threads.

## 13. Linking Does Not Mean Recording Every Execution

Profilers may use sampling or runtime events. A very short request may have no clear CPU samples in the window you inspect. A request waiting long on I/O may also produce little CPU despite a long span duration.

Therefore:

| Observation | Cautious interpretation |
|---|---|
| Long trace, few related CPU samples | Likely mostly waiting or insufficient samples |
| Profile has CPU, trace not found | Possibly different workload, sampling/retention, or missing context |
| Link from trace opens a wider profile | Check window and association scope |
| Stack appears in profile in the same minute | Temporal correlation, not automatic per-request attribution |
| Method missing after filtering | Possibly sparse data or outside filter scope |

An aggregated flame graph is generally not a timeline. Leftward position does not mean earlier execution, and width represents weight of the selected resource. Do not use that shape to reconstruct exact call ordering within a trace.

## 14. Sampling and Retention Are Separate Checkpoints

Traces and profiles have separate collection, selection, transport, and storage pipelines depending on product and settings. Do not assume seeing one data type guarantees the other exists in the same historical window.

Questions to separate:

```text
Did the application generate the operation/span?
Did the tracer record and send the relevant data?
Is the trace still findable within query and retention limits?
Is the profiler active?
Was that period's profile sent and is it still accessible?
Is association supported by the runtime and configuration?
```

A trace missing due to collection or retention policy does not mean the app didn't run. A profile having data also does not prove every individual request's trace was retained.

When linking is absent, check each checkpoint using configuration and telemetry evidence. Do not blindly crank up all sampling or retention just to mask metadata inconsistency. First find the true cause and minimal required change.

## 15. Time Windows and Data Latency

Spans have start/end timestamps, profiles have collection or aggregation windows, and metrics have collection intervals and resolution. These intervals may not align exactly.

When correlating, verify:

- Time zones and time ranges across each UI screen.
- Whether the profile has reached the backend or is still being collected/sent.
- Whether restarts or collection gaps occurred.
- Whether filters span both before and after a deploy instead of just one side.
- Whether requests or tasks span multiple windows.

For instance, a trace appearing immediately after a request while its related profile is not yet visible is not enough to conclude profiling is broken. Conversely, waiting very long with no data requires checking collection and transport state rather than endlessly expanding the search range.

When comparing timestamps across hosts, understand clock synchronization and how the tool renders timestamps. Never join data by comparing local monotonic clock values between two processes.

## 16. Comparing Versions During a Rollout

During a rollout, the new version may receive different traffic from the old version. A canary sometimes serves only a subset of users, regions, or endpoints. A different profile is not automatically a code regression.

Example:

| Factor | Old version | New version |
|---|---|---|
| Traffic | Mostly small requests | Canary group has large payloads |
| Cache | Already warm | Newly started |
| Resources | Higher quota | Lower quota |
| Feature flags | New feature off | New feature on |

These differences can explain CPU and latency before blaming a method. Pick comparable workload groups or explicitly document limitations.

Compare at least:

1. Same `service` and `env`.
2. `version` genuinely matching the artifact.
3. Same profile type, unit, and filters.
4. Request mix, payload sizes, concurrency, and cache state.
5. CPU or resources per unit of work, plus latency, errors, and throughput.

If the new version has higher total CPU while throughput grew even more, per-unit efficiency may actually be better. Conversely, a hotspot's percentage dropping does not guarantee absolute cost dropped when total resources grew.

## 17. Scenario: Misattributing a Hotspot to the New Release

A slow trace traverses `gateway` version 12, `checkout` version 42, and `pricing` version 18. The investigator picks a wide window, opens `checkout`'s CPU profile, and omits a `version` filter. Results mix both `checkout-41` and `checkout-42` during the rollout.

A very wide rule-parsing branch is blamed as a bug in `checkout-42`. Upon re-checking, however, most of that weight belongs to `checkout-41`, where a background job still ran the old path. Meanwhile, the slow `checkout-42` trace was mostly waiting on `pricing`.

The mistake has three layers:

- The profile was not separated by `version`.
- The process profile contained background work outside the trace.
- The trace already showed a long dependency wait that was overlooked.

The fix is choosing the right `checkout` span, reading dependency durations, filtering profiles by the exact `version`, and understanding background workloads. The outcome may be two separate issues: job CPU on the old version and `pricing` latency on the new request.

Do not force every signal into a single root cause. The goal is for each conclusion to match its scope and evidence.

## 18. Scenario: Profiles Have the Right Service but Missing Version

Operations sees profiles under service `checkout-api` and env `production`, yet `version` is empty or cannot distinguish deployments. Meanwhile, APM spans show clear versions.

Investigation path:

1. Confirm which configuration source the profiler and tracer are using.
2. Check whether actual runtime config differs from the intended deployment.
3. Check if wrappers, arguments, or higher-precedence sources override the value.
4. Confirm whether viewed profiles come from new processes or lingering old processes.
5. Verify integration version and how metadata is supported.

After fixing the configuration source, restart or apply as required by the environment, then verify new incoming data. Do not assume historical versionless data belonged entirely to the new release.

While reliable `version` is still missing, you can analyze profiles in a narrower scope if instance metadata and timestamps are clear. However, mark this as a limited correlation workaround, not a replacement for proper identity at the source.

## 19. Troubleshooting Table for Unlinked Cases

| Symptom | First check | What to avoid |
|---|---|---|
| Trace present, no profile | Is profiling enabled and uploading; is runtime supported? | Blaming trace sampling as the only cause |
| Profile present, trace not found | Time range, env, trace collection, retention, and background load | Assuming all CPU came from dropped traces |
| Different service names | Config sources, service overrides, process vs. dependency span | Bulk-renaming without understanding the source |
| Different envs | Naming conventions and actual deployment | Merging production with load tests |
| Different versions | Artifact, rollout, old processes, config precedence | Applying root span version to all downstream hops |
| Same tags, direct link missing | Integration support, context, config, and operation type | Manually stuffing IDs into labels to force linking |
| Only some traces have useful data | Sampling, CPU time, window, and workload | Expecting every request to have identical sample counts |
| Profile shows branch absent in trace | Background work, runtime, instrumentation, and scope | Creating spans for every frame to make views match |
| Data arrives at different times | Collection/send intervals, transport status, and time ranges | Changing tags immediately before data arrives |

This table helps choose the next question, not a guaranteed list of causes. Record evidence before and after each change to avoid multiple simultaneous edits obscuring the root cause.

## 20. Lab Exercise: Verify Identity and Correlation

Use a test service with synthetic data. Pick two versions with small, controllable behavioral differences. Each version must have a clear artifact identifier and follow the same `service`/`env` convention.

Steps:

1. Run version A and generate requests along a known path.
2. Confirm received spans and profiles share the expected `service`/`env`/`version`.
3. Record the time window, profile type, and process under inspection.
4. Navigate from a trace to a profile via supported association, or correlate by metadata if unavailable.
5. Document the linking scope and what cannot be attributed to the request.
6. Run version B with an equivalent workload and repeat.
7. While both versions coexist, filter separately and verify how aggregating both alters conclusions.
8. Add a small background job to observe that process profiles can contain non-request work.

Large load is unnecessary to meet the goal. The aim is proving clear identity and analytical boundaries. If the desired association mode is unavailable in your runtime, document the limitation rather than treating the lab as a complete failure.

Results should include actual received evidence, not only screenshots of intended configs. A `version` field in a manifest does not prove profiles carry that version.

## 21. Tag Governance, Access Control, and Cost

`service` should stay stable per application; `version` changes per deployment. Avoid turning them into per-request identifiers. Dimensions with unnecessary high cardinality hinder search and can inflate cardinality across aggregated telemetry.

Trace IDs and span IDs identify individual executions, unlike workload-grouping tags. When the platform provides an official linking mechanism, use it rather than injecting IDs into every metric or profile label.

Profile data can contain class names, methods, libraries, and application metadata. Set appropriate access permissions, data scope, and retention. Do not place secrets, request bodies, tokens, or personal data into labels for search convenience.

When expanding profiling or increasing trace collection to aid investigations, monitor both overhead and product usage. Do not infer cost solely from link count or flame graph count. Check collection configuration, workload scope, and the billing model applied to your organization.

The goal is having sufficient data to answer operational questions with a clear scope. Collecting lots of misidentified data is usually harder to use than a smaller, verified scope.

## 22. Template for Recording an Investigation

```text
Symptom and goal:
Service / env:
Confirmed version and artifact:
Time window:

APM:
Trace or request group:
Span/service needing explanation:
Version of that span:
Notable latency/dependencies:

Profile:
Profile type and unit:
Actual service/env/version:
Process/instance or extra filters:
Profile window:
Hotspot/call path:

Correlation level:
Tag/time correlation or supported association:
Scope of attributed data:
Background work or other data possibly mixed in:

Cross-check metrics/logs:
Sampling/retention or data gaps:
Hypothesis:
Verification test:
Result and limitations:
```

The template clarifies in what sense “this profile relates to this trace.” Others can evaluate the evidence without guessing what filters you applied.

## 23. Self-Check Questions

1. Are matching `service`/`env`/`version` and the same minute enough to attribute an entire profile to one request?
2. Why shouldn't `service` name change per pod or per restart?
3. If spans have the right version while profiles lack version, which sources should be checked?
4. In a trace spanning three services, does the root span's version represent all three?
5. Does a database client span guarantee the JVM profiler is measuring database server resources?
6. How can a long trace with very few related CPU samples be explained?
7. Why does having profiles not guarantee every request's trace can still be found?
8. When going from a profile to APM, how do you recognize background work?
9. What conditions must be kept when comparing two versions during a canary?
10. If a profile opened from a trace covers a wider window than the trace, what conclusions require caution?
11. Why shouldn't you copy trace IDs into every metric tag to build custom linking?
12. What evidence confirms metadata reached actual telemetry rather than existing only in intended config?

Start every investigation with the right `service`, `env`, `version`, and time range, then determine the correlation level between profiles and APM operations. Linking is valuable when you know which data supports a hypothesis, which belongs to other workloads, and which verification test can confirm the conclusion.
