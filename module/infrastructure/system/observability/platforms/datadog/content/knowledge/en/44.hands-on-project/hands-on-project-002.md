# Standardizing Tags and Correlating Metrics, Logs, Traces, and Profiles

In this hands-on lab, you standardize the telemetry identity of a two-service application, then use Datadog to go from an aggregate fluctuation to the related request, log, and profile. The goal is to prove data belongs to the right environment, service, and version while understanding which links identify a specific request and which only narrow down a dataset.

Sharing the same `service` tag does not automatically tie a log to a trace. An aggregated metric does not represent a single request either. A profile is sampled data over a time window, not a complete recording of every execution. Distinguishing these correlation levels keeps investigations evidence-based.

This lab uses a reference deployment path with the Datadog Java SDK on Linux where the profiler and trace-to-profile linking are supported. You can apply the same identity contract to another runtime, provided you use that runtime's configuration documentation and supported linking capabilities.

## 1. Required deliverables

After the lab, you should have:

- A tag convention table with clear owners and configuration sources.
- Two services emitting telemetry with accurate `env`, `service`, and `version`.
- Custom metrics filterable/groupable by the chosen dimensions.
- Logs parsed into attributes with correlation IDs whenever an active span exists.
- A distributed trace connecting the two services properly.
- Profiles for the right service/version, along with supported correlation evidence.
- A new version rollout distinguishable from the old version.
- A brief report on the tag faults tested, fixes applied, and observation limits.

You do not need to enable every feature or capture all traffic. Choose a small lab scope to verify, and record sampling, indexing, and the time window used for verification.

## 2. Lab application model

Reference flow:

```text
Tester
   → checkout-api: GET /checkout
       → pricing-api: GET /quote
       → return response

Each service:
  JSON logs + spans + custom metrics
  profiler on a supported runtime
```

Values used in this lab:

| Component | env | service | version | team |
| --- | --- | --- | --- | --- |
| Initial Checkout | lab | checkout-api | 2.1.0 | commerce |
| Pricing | lab | pricing-api | 1.4.0 | commerce |
| Checkout after rollout | lab | checkout-api | 2.1.1 | commerce |

Having different versions across the two services is normal. `version` represents a service's own code release, not a global value forced across the entire system.

Services keep stable names across restarts and rollouts. Do not use pod name, container ID, or ephemeral hostname as the application's service name.

## 3. Prerequisites and scope

You need:

1. A lab Datadog organization/site and permissions to view the products used in this lab.
2. A verified Agent or collection path for the required metrics, logs, APM, and profiles.
3. Two lab applications with supported HTTP client/server instrumentation.
4. The Datadog Java SDK loaded before the application starts.
5. A logging framework and JSON encoder capable of outputting logging context.
6. A runtime/OS supporting the expected profiles and correlation.
7. A controlled way to send test requests with a defined duration, count, and scope.

Record the Agent, SDK, JDK, framework, and application image versions. Do not treat enabling an environment variable as proof that a feature actually works.

This lab does not require putting credentials into source code. Use the lab's existing secrets mechanism; the examples below contain only identity configuration.

If you do not have an application yet, you can build two services following the contract below. If you already have equivalent applications, keep the business flow and adapt the example names appropriately, using them consistently across all evidence.

## 4. Defining the tag contract before configuration

Datadog's Unified Service Tagging uses three tags—`env`, `service`, and `version`—to connect telemetry views. `version` should reflect the deployed application build. [Unified Service Tagging](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/)

Lab contract table:

| Key | Meaning | Convention | Responsible source |
| --- | --- | --- | --- |
| env | Execution environment | lab | Deploy configuration |
| service | Logical application identity | checkout-api or pricing-api | Per-workload configuration |
| version | Running code build | 2.1.0, 2.1.1, 1.4.0 | Build/deploy |
| team | Owning team | commerce | Application/infra metadata |
| region | Location if needed | Actual lab region value | Infrastructure |
| operation | Bounded work type | checkout, quote | Instrumentation |

Additional tags should only be added when a specific question requires them. Do not put request ID, user ID, timestamps, or URLs with dynamic data into metric tags.

Datadog normalizes metric/span tags under specific rules; log attributes have different case-sensitivity behavior. Choose lowercase and consistent formatting to reduce inconsistencies at the source. [Getting Started with Tags](https://docs.datadoghq.com/getting_started/tagging/)

A contract must specify exact values, not just key names. `env:lab`, `env:test`, and `env:development` do not automatically merge into the same scope.

## 5. Separating application identity from infrastructure identity

A host may run multiple services or environments. Do not assign a single application service tag to a shared host and expect all inherited data to be accurate.

Example:

```text
Host metadata:
  owner_platform:shared-compute
  region:<actual region>

Checkout workload:
  env:lab
  service:checkout-api
  version:2.1.0
  team:commerce
```

Host-level tags describe the host; workload-level tags describe the workload. For shared infrastructure metrics, do not force one application's `version` onto the entire host unless there is a strict one-to-one relationship.

Tags can be assigned via the Agent, integrations, API, or DogStatsD; in containers, workload configuration and Autodiscovery are the primary places to reconcile. [Assigning Tags](https://docs.datadoghq.com/getting_started/tagging/assigning_tags/)

During verification, mark which signals must carry `version`. Application custom metrics and profiles in this lab need `version` to compare rollouts; a shared host metric may appropriately carry only host/region scope.

## 6. Configuring identity at the workload

For the Docker reference path, set SDK variables and labels on the application containers. This is a configuration fragment to merge into an existing lab deployment, not a complete Compose file:

```yaml
checkout-api:
  environment:
    DD_ENV: "lab"
    DD_SERVICE: "checkout-api"
    DD_VERSION: "2.1.0"
    DD_LOGS_INJECTION: "true"
    DD_PROFILING_ENABLED: "true"
    DD_AGENT_HOST: "<verified-agent-host>"
  labels:
    com.datadoghq.tags.env: "lab"
    com.datadoghq.tags.service: "checkout-api"
    com.datadoghq.tags.version: "2.1.0"

pricing-api:
  environment:
    DD_ENV: "lab"
    DD_SERVICE: "pricing-api"
    DD_VERSION: "1.4.0"
    DD_LOGS_INJECTION: "true"
    DD_PROFILING_ENABLED: "true"
    DD_AGENT_HOST: "<verified-agent-host>"
  labels:
    com.datadoghq.tags.env: "lab"
    com.datadoghq.tags.service: "pricing-api"
    com.datadoghq.tags.version: "1.4.0"
```

Do not set both services on the Agent container. The Agent has its own identity, distinct from application identities.

Verify the Agent address according to your topology. Loopback inside an application container does not default to the Agent on the node. Logs, DogStatsD, and APM may also use separate transports or settings, so a working address for one signal does not prove all signals are configured properly.

On Kubernetes or other deployment models, use the corresponding mechanism and verify runtime values. Avoid manually entering `version` in multiple uncontrolled places; it is better to source it from the same build/deploy metadata.

## 7. Verifying the SDK and profiler are loaded

Example Java startup command in a lab environment that already has the SDK:

```shell
java -javaagent:/opt/datadog/dd-java-agent.jar -jar checkout-app.jar
```

The path is illustrative; replace it with your environment's managed artifact. Do not load another SDK just to use an instrumentation API without clarifying the provider and pipeline.

With Java, the profiler can be enabled alongside the SDK via appropriate configuration; the `-javaagent` JVM argument must appear before the application JAR. Check current runtime requirements and actual received profiler data. [Enabling the Profiler](https://docs.datadoghq.com/profiler/enabling/java/)

Record:

```text
Checkout:
  SDK version:
  JDK and OS:
  runtime env/service/version:
  Agent endpoint:
  Tracing active:
  Profiler active:

Pricing:
  same fields
```

Do not just read values in a manifest. Startup diagnostics, runtime state, and data arriving in Datadog must match the expected configuration.

## 8. Endpoint contract for generating data

The lab application needs bounded behaviors:

| Mode | Behavior | Observation expectation |
| --- | --- | --- |
| normal | Checkout calls Pricing and returns success | Cross-service trace, logs, and count |
| cpu | A bounded computation block inside Checkout | CPU work visible in profiles given enough samples |
| wait | Wait on a test dependency or bounded delay | Latency increases without necessarily increasing CPU |
| error | Intentional test error | Error log and error span per instrumentation |

These modes exist only in the lab or authorized test mechanisms, not as public admin endpoints in production.

Pseudocode:

```text
handle_checkout(mode):
    log_json("checkout.started", mode)
    call_pricing_using_instrumented_client()

    if mode == "cpu":
        run_bounded_cpu_work()
    if mode == "wait":
        wait_for_bounded_test_dependency()
    if mode == "error":
        record_expected_test_failure()
        log_json("checkout.failed", mode)
        return controlled_error_response()

    increment_checkout_completed_metric()
    log_json("checkout.completed", mode)
    return success_response()
```

Logs must be emitted within the active request span when request correlation is needed. `mode` must not inject user information into tags or resources.

Note explicitly that the "completed" counter increments only upon success. Endpoint call counts, attempt counts, and completion counts do not necessarily match.

## 9. Standardizing custom metrics

Choose two small metrics:

```text
lab.checkout.completed
  Meaning: number of checkouts completed successfully
  Submission: count per event
  Tags: env, service, version, team

lab.checkout.queue_depth
  Meaning: number of items waiting at observation time
  Submission: gauge
  Tags: env, service, team
```

`queue_depth` should only include `version` if the measured object is tied to that version. If all replicas read the same shared queue, specify which reporter measures it and how to aggregate to avoid summing the same state multiple times.

With a DogStatsD client, pass the required tags according to the client's capabilities or verified enrichment mechanisms. Do not assume `DD_ENV` and `DD_VERSION` on the tracer automatically attach to every metric emitted by a separate library.

DogStatsD counts are time-normalized and may be stored as rates; check the metric type and use the appropriate representation when reconciling completion totals. [Metric Submission: DogStatsD](https://docs.datadoghq.com/metrics/custom_metrics/dogstatsd_metrics_submission/)

Illustrative query after verifying the actual metric:

```text
sum:lab.checkout.completed{env:lab,service:checkout-api} by {version}.as_count()
```

Read counts by bucket/window rather than assuming each point is one request. Do not attach Trace ID to a metric to force a metric into per-request data.

## 10. Verifying metrics before correlating signals

In Metrics Explorer:

1. Search the exact name without filters to confirm data exists.
2. Add `env:lab`.
3. Add `service:checkout-api`.
4. Group by `version` if the metric is designed with that dimension.
5. Check type, unit, and window.
6. Compare against the success count confirmed at the lab source.

Record the results:

```text
Metric name:
Actual type:
Unit:
Actual received tags:
Query:
UTC window:
Source success count:
Metric window result:
Explanation for any discrepancy:
```

A metric path having the right `env` does not prove `version` is right. Verify each dimension needed for rollout comparison.

If a metric is missing `version` while traces have it, locate the actual source emitting the metric. Fixing tracer configuration does not necessarily fix an independent metrics client.

## 11. Standardizing logs into structured data

Each event needs a timestamp, severity level, message/event name, and identity. Example template; correlation IDs must come from the SDK at log time:

```json
{
  "timestamp": "<actual-UTC-time>",
  "level": "INFO",
  "message": "checkout.completed",
  "env": "lab",
  "service": "checkout-api",
  "version": "2.1.0",
  "team": "commerce",
  "test_case": "normal",
  "dd.trace_id": "<trace-id-provided-by-SDK>",
  "dd.span_id": "<span-id-provided-by-SDK>"
}
```

This is a template, not an event with valid IDs to send verbatim.

Enabling log injection does not guarantee the JSON encoder prints all logging context fields. Inspect a raw line at the source and then the parsed event in Datadog.

Datadog log–trace correlation requires parsed IDs and identity attributes; logs and traces are sampled independently, so a log with an ID can still reference a trace that was not ingested or retained. [Correlate Logs and Traces](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/)

Do not consider a message line containing the text `"trace_id=..."` as finished parsing. The fields used for correlation must be properly recognized.

## 12. Checking official service and attribute mapping

In Log Explorer, open an event and check:

- Is the official `service` set to `checkout-api`?
- Do `env` and `version` match the runtime values?
- Are Trace ID and Span ID recognized?
- Does the timestamp match when the request ran?
- Is `level` properly mapped for severity/status?
- Are values sitting under a different path due to nesting or the encoder?

The log's reserved `service` attribute enables pivoting from Logs to APM; it needs the same service identity when using both products. Reserved attributes and standard attributes play distinct roles in log normalization. [Attributes and Aliasing](https://docs.datadoghq.com/logs/log_configuration/attributes_naming_convention/)

If a pipeline receives `app_service` while the official `service` remains the image name, simply changing your search filter to `app_service` does not fix the identity properly. Choose the appropriate mapping/remapping and re-verify a new event in the lab scope.

Avoid creating multiple near-synonym fields like `service`, `app.service`, and `application_name` without a convention. If an old field must stay for compatibility, document the standard field and which consumers read it.

## 13. Enabling and verifying Java log injection

In the lab path, explicitly set `DD_LOGS_INJECTION=true` and use a supported logging framework. JSON output must print the correlation context.

The Java documentation describes automatic injection and notes reserved attribute configuration if IDs sit at paths other than `dd.trace_id`. Without an active span, there are no valid IDs for request correlation. [Correlating Java Logs and Traces](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/java/)

Send a `normal` request, pick a log written inside the handler, and compare:

```text
Log service = active span's service
Log version = version of the serving process
Log Trace ID = Trace ID in compatible representation
Log Span ID = span active at log write time
```

Startup logs or scheduled tasks outside a request should not be forced to carry the Trace ID of the most recent request. Do not copy stale IDs into a process-wide MDC just to make correlation links appear.

For async work, ensure context is propagated and scopes are closed. If a log from request B contains request A's ID, that is a bug to investigate, not successful correlation.

Keep IDs as strings per SDK and parser support. Do not convert long IDs to floating-point numbers or truncate them to make two formats look similar.

## 14. Verifying the distributed trace across two services

Send a `normal` request and verify:

```text
Checkout entry:
  service=checkout-api, env=lab, version=2.1.0

Checkout client → Pricing:
  context injected by supported SDK

Pricing entry:
  service=pricing-api, env=lab, version=1.4.0
  same distributed trace per design
  parent linked to the corresponding outbound span
```

Do not rename Pricing's `service` to `checkout-api` to "unify" them. Unification means each identity carries its true meaning across all signals for that service.

If the trace splits into two:

1. Check whether client and server have appropriate instrumentation.
2. Check whether context leaves Checkout and reaches Pricing.
3. Check the propagator and trace-continuation policy.
4. Check whether spans go to the same site/org.
5. Separate propagation errors from sampling/export issues.

Having the same `service` tag does not stitch two traces together. The relationship must be established via proper context when a request crosses a boundary.

## 15. Correlating logs with a single request's trace

In a recent window with data:

1. Select a `checkout-api` trace in `env:lab`.
2. Open the span that logged `checkout.completed`.
3. Navigate to related logs via the UI capability.
4. Open the event and check IDs, `service`, and `version`.
5. Pivot back from the log to the trace if the corresponding data is still accessible.
6. Select a Pricing log from the same request and check its own `service`.

Evidence requires matching IDs and identities, not just two tabs opened around the same time.

A trace has many spans, so a log may carry a Span ID different from the entry span. That is valid if the log was emitted inside the right child span. Check the active span rather than forcing every log to point to the root.

If a log has an ID but cannot open the trace, check the time range, site, ingestion, and retention. Do not manually edit IDs to make a link appear.

Document one boundary case, such as a log outside an active span or an unretained trace, along with its explanation. Understanding limits is part of verification.

## 16. Correlating metrics with logs and traces by scope

Aggregate metrics reveal when and in which service/version a fluctuation happened. From there, choose the right time range and scope to find sample requests.

Investigation chain:

```text
Metric by env/service/version and time
→ corresponding scope in traces
→ a representative trace
→ logs with correlation IDs
```

For example, suppose the completion metric for `version:2.1.1` drops in a window. Filter traces and logs to that exact version, inspect errors or durations, and pick a concrete request.

This is correlation by dataset and time window. Do not claim one metric point is an individual request, and do not add `trace_id` as a metric tag.

Some infrastructure metrics do not carry an application `version`. In that case, join through host/container/resource and matching time, while noting the limitation. On a shared host, node CPU cannot automatically be attributed entirely to one service just because it runs on that node.

## 17. Verifying profiles for the right service/version

Generate a bounded workload long enough for the profiler to gather samples across the required intervals. Search profiles by `env:lab`, `service`, and `version`, then verify:

- The time window matches the workload.
- The runtime/process matches the right service.
- The profile type is meaningful for the mode being run.
- Old and new versions can be distinguished.
- There is no stray fallback service created from an image name or binary.

In `cpu` mode, expect computational work to appear if enough samples are collected. In `wait` mode, higher latency does not require CPU to rise correspondingly. Choose profile types supported by the runtime for investigation.

Do not raise load indefinitely just to get a pretty flame frame. Workloads must stay bounded and not destabilize the lab host.

Profiles are sampled data. Not seeing a short method in one period is not enough to conclude the method did not run or tags are wrong. Check runtime, time window, and workload volume first.

## 18. Going from trace to profile and understanding limits

Datadog supports trace-to-profile correlation when the application and runtime support it. For Java, the trace-to-profile documentation notes support on Linux/macOS and limitations on Windows; custom spans require proper scope activation to correlate. [Investigate Slow Traces or Endpoints](https://docs.datadoghq.com/profiler/connect_traces_and_profiles/)

The reference lab path uses an environment meeting those requirements. On other runtimes, document the conditions per the docs rather than turning on identical tags and assuming all features work.

Steps:

1. Select a trace/span whose duration aligns with the workload run.
2. Open the Profiles section when the feature is available.
3. Verify `service`/`version`/process and timestamp.
4. Inspect the linked code path or timeline.
5. Cross-check a profile in the same scope inside the profiling UI.

Do not treat a profile as a complete instruction-by-instruction trace of a request. It provides samples or supported data to form hypotheses about CPU, allocations, or waiting.

If the profiler has data while the linked tab is empty, check runtime support, scope activation, and timing. Do not change the `service` tag arbitrarily to work around a feature limitation.

## 19. Generating bounded test traffic

An illustrative plan:

| Run | Mode | Request count | Goal |
| --- | --- | ---: | --- |
| 1 | normal | 20 | Verify baseline path |
| 2 | cpu | 10 | Generate bounded CPU work samples |
| 3 | wait | 10 | Distinguish latency from CPU |
| 4 | error | 5 | Verify error/log/trace |

Adjust duration and pacing to lab capacity. This is not a capacity stress test.

Example shell call with `curl` after deploying the endpoint per contract:

```shell
curl --max-time 10 "http://localhost:8080/checkout?mode=normal"
```

The illustrative address applies only if the lab app is exposed there. Error mode may return an intentional error response; record the source outcome rather than calling every non-200 response an unexpected system failure.

Record UTC start/end times, `version`, and success/failure counts. These serve as ground truth when checking counts, logs, sample traces, and profiles.

Do not expect log count to equal request count if the handler emits multiple events. Do not expect found traces to equal all requests when sampling is active.

## 20. Rolling out a new version and verifying scope

Keep `service=checkout-api`, `env=lab`; update the lab code or artifact to `version=2.1.1`. Update both deployment metadata and runtime values from the chosen build source.

Pricing remains `version=1.4.0` if it is not redeployed with new code. Do not change a dependency's version just to make tables look uniform.

Repeat the `normal` workload and another mode you want to observe. During rollout, both `2.1.0` and `2.1.1` may coexist; record the overlap window.

Verify:

| Signal | Question |
| --- | --- |
| Custom metric | Does the `version` group include the expected set? |
| Logs | Do new events have the right official `service` and `version`? |
| Traces | Does new Checkout report `2.1.1` while Pricing remains `1.4.0`? |
| Profiles | Are profiles present for the `2.1.1` runtime? |
| Container metrics | Did workload metadata update appropriately? |

Compare equivalent load windows when evaluating performance changes. The main goal here is proving rollout identity; a few dozen requests are not enough to conclude a small p99 shift is meaningful.

## 21. Deliberate tag-fault drills

Run only in the lab, one fault at a time with a rollback configuration ready.

### Fault A: metric env differs from traces

Change the custom metrics tag source to `env:test` while the tracer remains on `env:lab`. Querying `env:lab` loses the metric while traces remain.

Prove that the unfiltered metric name has data and that the actual received tag differs. Fix the metrics client or metadata source; do not broaden every production query to include wrong values.

### Fault B: log has a custom field while official service is wrong

Configure a log path to keep `app_service=checkout-api` while the official `service` takes another name. Open an event to contrast the two fields.

Fix the mapping and identity source per lab convention. Re-verify a new event, log–trace correlation, and related consumers.

### Fault C: new version updated only on the tracer

Keep container labels/metadata or client metrics at `2.1.0` while the tracer is already `2.1.1`. Compare signals in the same window to spot the inconsistency.

Fix the shared configuration source and verify rollout completion. Never alter historical data to pretend everything was always consistent.

### Fault D: JSON encoder drops correlation context

Keep tracing active and log injection enabled, but omit IDs from the JSON output. Raw logs lack the fields so the backend cannot parse IDs.

Restore the proper encoder/context and check an event inside an active span. Never fabricate fake IDs inside a processor.

For each fault, record the symptom, faulty source, evidence, change made, and post-fix result.

## 22. Troubleshooting table when signals fail to correlate

| Symptom | First check |
| --- | --- |
| Entire signal missing | Collection path, endpoint, site/org, and time window |
| Unfiltered has data, filtered disappears | Actual received tag values |
| Traces present, metric lacks version | Custom metric emission/enrichment source |
| Log has ID in message but does not link | Parsing, attribute path, and ID data type |
| Log service differs from span service | Official `service` and mapping |
| Async log points to a different request | Context capture/activation and cleanup |
| Profiles exist, trace-to-profile missing | Runtime support, scope, and time window |
| New version appears in only one signal | Metadata/runtime/client not sharing the same source |
| Host CPU has no application version | Shared infrastructure scope |
| Log has ID but trace cannot be found | Sampling, retention, site, and time window |

Start from a single known event or request rather than a multi-service aggregate dashboard. A pretty aggregate chart can hide a branch with missing tags.

Explicitly record "insufficient evidence" when you do not know whether a dataset was retained. Do not turn every symptom into a tagging error.

## 23. Keeping cardinality and cost within lab scope

The three standard tags need values with clear lifecycles. `service` does not vary per request; `env` is a finite set; `version` changes per deployed code build.

Additional dimensions must answer a concrete question. Before adding a metric tag, ask:

- Do we need to filter or group by it?
- How many values and combinations can it produce?
- Is it stable over time?
- Could it contain user data or secrets?
- Does it belong on a log/span attribute instead of a metric tag?

Do not turn Trace ID / Span ID into metric tags for correlation. Use them where per-request detail makes sense, and keep metrics to aggregate dimensions.

Monitor data volume before/after the lab, sampling settings, and profile workloads. Stop test modes and temporary configurations per plan. Do not leave error/debug workloads running just because you finished taking screenshots.

The `team` tag helps identify owners, but does not automatically prove every product allocates costs by that tag. Check separate governance mechanisms if your project requires cost reporting.

## 24. Verification record

Report template:

```text
Architecture and runtime:
Lab site/org:
Agent/SDK/JDK versions:
Authoritative metadata source:
env/service/version/team table:

Workload and UTC window:
Metric:
  name, type, unit, tags, query, and reconciliation
Logs:
  raw event, parsed identity, ID paths
Trace:
  Trace ID, services, expected parent/span
Profile:
  service/version/runtime/time and type
Correlation:
  metric scope → sample trace
  trace → logs → trace
  trace/span → profile when supported

Rollout:
  old/new versions and per-signal evidence
Deliberate faults:
  symptom, cause, fix, and readback of fresh data
Sampling/indexing:
  configuration and limits affecting results
Usage/overhead:
  observations within lab scope
Temporary configurations ended:
Remaining limitations:
```

Screenshots or query links must preserve enough scope and time context for someone else to verify. Do not include API keys, sensitive payloads, or unrelated data in the report.

A working navigation button alone is not sufficient verification. You must check IDs/identities and prove the link leads to the right data.

## 25. Completion criteria and self-check

| Criterion | Met when |
| --- | --- |
| Convention | `env`/`service`/`version` are meaningful with clear owners and sources |
| Runtime | Effective runtime config matches artifact/deployment |
| Metrics | Tags/type/unit and aggregation match the contract |
| Logs | Structured attributes and official `service` are correct |
| Correlation IDs | Taken from active context, parsed properly, no fake IDs |
| Distributed trace | Two services preserve distinct identities and proper relationship |
| Profiles | Accurate runtime/service/version/time |
| Trace-to-profile | Verified on a supported platform with limits stated |
| Rollout | Old and new version data are distinguishable |
| Diagnosis | At least one tag fault proved and fixed at the source |
| Governance | No unbounded dimensions or forgotten test workloads |

Answer these questions:

1. Why should two applications not be given the exact same `service` name?
2. Why are matching `env`/`service`/`version` insufficient to prove a log belongs to a specific request?
3. Why should a metric not use Trace ID as a tag?
4. When a log has an ID but the trace cannot be found, is it always an injection bug?
5. Does a profile not showing a short method prove the method did not run?
6. Should a dependency's `version` change when only Checkout rolls out?
7. When the official log `service` is wrong while a custom field is right, which layer must be checked?
8. What evidence shows you fixed the configuration source rather than merely loosening the query?

The outcome of this lab is an investigation chain with consistent identity: metrics select the scope and time window, traces show the execution path, logs provide per-request events, and profiles surface code-level hypotheses. Each step preserves the semantics and limits of its signal so correlated data drives operational decisions.
