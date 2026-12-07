# Investigating Cold Starts, Timeouts, Errors, and Execution Duration

A request to a serverless application can slow down before the handler runs, while calling a dependency, or after the handler has returned a response. An invocation can also appear failed to the caller while a data write actually succeeded. Effective investigation requires placing metrics, logs, and traces onto a single timeline, identifying which limit was hit, and checking the final business outcome.

This lesson belongs to the **Cloud and Serverless** chapter, using Datadog to distinguish cold starts, timeouts, execution errors, and duration variance. The main example is AWS Lambda with standard on-demand event invocations. For Azure Functions, Google Cloud, or other Lambda modes, keep the investigation method while checking the corresponding lifecycle, metric units, retry policies, and timeout scopes. Numbers in the practice scenario are illustrative data.

## 1. Learning Outcomes

After this lesson, learners can perform an evidence-backed investigation:

- Isolate the exact function, environment, account, region, and version that actually handled the request.
- Separate initialization time, execution time, dependency wait time, and user-perceived latency.
- Test whether cold starts explain the slow request group or merely coincided with it.
- Distinguish client, intermediary, function, and downstream call timeouts.
- Correlate errors, resources, retries, and business outcomes instead of relying on a single duration chart.
- Propose changes verifiable under equivalent load and before/after metrics.

You do not need every telemetry source enabled to begin. You need to know which segment each available source observes, how delayed it is, and which request subsets are missing.

## 2. Start with the Request Timeline

Map the request's actual path before reading percentiles. For synchronous APIs, callers generally care when the full response arrives. For asynchronous processing, when the API accepts the event and when business work finishes can be far apart.

```mermaid
flowchart LR
    A[Client or event source] --> B[Gateway or queue]
    B --> C[Environment preparation if needed]
    C --> D[Runtime and application code init]
    D --> E[Handler execution]
    E --> F[Dependent services]
    F --> E
    E --> G[Return response or acknowledge result]
    G --> H[Post-runtime work if any]
```

The diagram shows regions to inspect, not a claim that every region runs strictly sequentially. Extension, runtime, and application initialization can interact; telemetry may be sent during processing. Multiple downstream calls can run in parallel. Do not add child span durations together to infer total request latency.

Establish three separate observation milestones: **client start/response received**, **function received/replied**, **business work confirmed complete**. A fast HTTP 202 does not prove queued work ran quickly. A client timeout does not prove data was not written either.

## 3. Identify Scope Before Comparing

The same function name can exist across multiple accounts and regions. An alias can point to a new version or split traffic; an application `version` tag may not match the platform-assigned version number. Record both when investigating deployments.

| Identity Dimension | Example Value | Purpose |
|---|---|---|
| Environment | `env:staging` | Avoid mixing production data |
| Logical service | `service:order-enricher` | Connect metrics, logs, and APM |
| Application version | `version:2026.11.29.1` | Compare releases |
| Physical function | `order-enricher-handler` | Isolate execution resource |
| Account and region | test account, selected region | Distinguish identically named resources |
| Executed version | value from platform telemetry | Confirm where the alias routed |
| Caller source | API, queue, or schedule | Separate workloads and retries |

Tag names can differ among cloud integration metrics, enhanced metrics, logs, and spans. Open one sample data point from each source, confirm actual tags, and then build filters. If a filter returns empty, check tags and time range before concluding the function was not invoked.

Request ID, event ID, and trace ID are helpful for opening exact events in logs/traces. Do not put these nearly unique identifiers into custom metric tags, as they create massive time-series cardinality.

## 4. Read Metric Names Together with Definitions and Units

Datadog can receive Lambda metrics from cloud integration and enhanced metrics. The two sources differ in granularity and arrival timing; one chart line does not replace all information from the other. For enhanced metrics, current documentation describes:

| Metric | Brief Meaning | Unit in Documentation |
|---|---|---|
| `aws.lambda.enhanced.init_duration` | Initialization during cold start | seconds |
| `aws.lambda.enhanced.duration` | Recorded execution duration | seconds |
| `aws.lambda.enhanced.runtime_duration` | Up to returning response, excluding post-runtime | milliseconds |
| `aws.lambda.enhanced.post_runtime_duration` | Post-response portion by extension | milliseconds |
| `aws.lambda.enhanced.timeouts` | Number of timeouts | count |

Always inspect metadata and availability on the actual collected data. [Datadog: AWS Lambda metrics](https://docs.datadoghq.com/serverless/aws_lambda/metrics/).

One chart showing `2` seconds and another showing `2000` milliseconds describe the same magnitude. Normalize units before placing them side by side. Annotate widgets with units; check aggregations and metric types too, not just axis labels.

Do not turn duration into a billing estimate via an arbitrary multiplier. Billed time, extra resource costs, deployment types, and platform pricing policies must be checked separately. The first goal here is explaining execution behavior.

## 5. Set the Investigation Window in Datadog

Choose a window covering normal baseline before the incident, the change timestamp, and part of the post-incident period. Note the time zone, deployment time, and when telemetry sources became visible. Delayed metrics do not mean the incident started late.

In the Serverless UI or corresponding function view, filter to the identified resource. Open invocations, duration, errors, timeouts, throttling, and concurrency together if collected. Then pivot to logs and APM with the same scope. UI menu names and paths can vary by account setup; keep filter criteria identical when switching screens.

Construct three comparison groups when data suffices:

1. Same function, same version, before vs. after the incident.
2. Same version and request type, cold vs. warm.
3. Same time window and workload, new version vs. control version.

If traffic volume or payload sizes shifted sharply, comparing overall before/after averages easily misleads. Note sample sizes per group and any workload portions lacking telemetry.

## 6. Cold Start Is a Hypothesis to Test

Cold starts involve preparing the environment and initializing before handling requests. Lambda describes Init, Invoke, and Shutdown phases; a failure after Invoke can trigger re-initialization called a suppressed init, which may not appear as a separate INIT line in normal logs. [AWS: Lambda execution environment lifecycle](https://docs.aws.amazon.com/lambda/latest/dg/lambda-runtime-environment.html).

When seeing a slow request group, look for evidence across all three conditions:

- Were the slow invocations flagged as cold starts or backed by reliable init data?
- Did init account for a substantial portion of latency in those exact invocations?
- Did comparable warm invocations remain fast or also slow down?

If warm calls also slowed and database spans grew by the same amount, optimizing initialization packages will not fix most of the incident. If only a few cold requests breach latency targets, measure their user impact rather than tracking system-wide cold-start rate alone.

Do not invent rules like “zero traffic for N minutes guarantees the next run is cold.” Environment lifetime and reuse are not contracts controlled by the application. Reused initialized resources must handle cases where a new environment spins up or stale connections fail.

## 7. Break Down Causes of Increased Initialization Time

Split release changes into testable categories: larger packages/layers, new library imports, config loading, SDK client construction, dependency container wiring, database connections, or model loading. “Init rose after deploy” is a directional clue; it does not yet identify which step grew.

Use timestamped logs for key init stages or init-observability features supported by runtime and instrumentation. Record step name, duration, and outcome. Avoid logging full configurations, secrets, or payloads just to chase a few milliseconds.

Example self-designed data in a test environment:

```text
version=A: import=70ms, config=40ms, client_setup=25ms
version=B: import=75ms, config=610ms, client_setup=28ms
```

The next hypothesis is the config-loading path in B, checking network errors, retries, and caching. Moving that load from init into the handler may lower `init_duration` while users still wait just as long. Measure both total response time and execution cost to confirm real improvement.

Initializing reusable clients outside the handler reduces repeated work; per-request state must stay scoped to the request. AWS also recommends idempotent handling and care with state surviving across invocations. [AWS: Best practices for working with AWS Lambda](https://docs.aws.amazon.com/lambda/latest/dg/best-practices.html).

## 8. Distinguish Timeout Types by Who Sets the Deadline

| Location | Signs to Look For | Additional Evidence |
|---|---|---|
| Caller client or SDK | Client stops waiting, cancels, or retries | Configured timeout and attempt count |
| Gateway/proxy | Error response at intermediary layer | Access logs, integration latency |
| Function | Platform/runtime report records timeout | Request ID and termination status |
| Downstream HTTP/database | Child call exceeds client library limit | Span, exception, and child deadline |
| Queue/event | Work expires before completion | Event age, backlog, retries |

Replace “request timeout” with “which party stopped waiting, at what point, under which limit.” If the gateway times out before the function, raising the function timeout will not make the gateway wait longer. If a dependency is unresponsive, raising all timeouts may simply hold more concurrent invocations waiting.

Timeout limits and post-deadline behavior depend on function type, runtime, and deployment mode. Check actual configuration and current documentation; synchronous callers can time out ahead of the function. [AWS: Configuring Lambda timeouts](https://docs.aws.amazon.com/lambda/latest/dg/configuration-timeout.html).

Do not assume every Lambda mode runs one invocation per environment. When changing deployment modes, re-verify resource sharing, task termination, and how duration is measured.

## 9. Build a Time Budget with Headroom

Consider a test API targeting a 2.5-second response. A budget plan might allocate time for gateway transit, local processing, dependencies, and controlled error handling. This is an application plan, not a template configuration value for every system.

```text
Remaining budget when preparing dependency call: 1400ms
Reserved to close work and build response:        250ms
Limit for next step:                            <=1150ms
```

If retries are needed, all attempts and backoff must fit within the remaining budget. Never let each attempt consume the entire function timeout. For parallel calls, budget by critical path and synchronization points rather than mechanically summing all calls.

In actual code, pass deadlines or timeouts into supporting libraries. Verify whether cancellation actually aborts I/O or merely stops awaiting results. A write already sent to a dependency can still complete after the caller gives up.

Timeouts set close to average duration easily fail in the distribution tail. Pick budgets from business requirements, real data, and necessary margin while reducing underlying slowness. A longer timeout is only a limit change, not proof of improved performance.

## 10. Classify Errors Before Calculating Rates

A function can return an application-contract HTTP error response while finishing execution normally. Conversely, an unhandled exception, runtime crash, or timeout fails the invocation at the platform layer. Therefore, track indicators for both **invocation outcome** and **business outcome**.

For AWS Lambda metrics, `Invocations` excludes throttled requests; `Errors` counts invocations with function/runtime errors. `Throttles` is a separate group. Never use `Errors / Invocations` to infer all failed user requests. [AWS: Lambda metric types](https://docs.datadoghq.com/lambda/latest/dg/monitoring-metrics-types.html).

Create a local classification table for the service:

| Category | Example | Investigation Direction |
|---|---|---|
| Validation/business | Invalid input data | API contract and caller type |
| Dependency | Database refuses connection | Pool, quota, network, latency |
| Runtime/configuration | Failed to load library | Runtime, architecture, package, permissions |
| Resource | Out of memory or other limits | Resource metrics, termination log |
| Timeout | Exceeded defined deadline | Active step and budget |
| Request acceptance | Throttled or rejected pre-handler | Concurrency, quota, caller rate |

A batch can contain multiple successful records and some failures. Confirm partial-response and retry behavior for the event source before reporting “one invocation = one transaction.”

## 11. Read Duration Distributions Rather Than Averages Alone

A low average can hide a very slow request group. Open distributions or percentiles supported by the metric source, alongside sample counts and maximums. Under low traffic, p99 can reflect a single observation; inspect specific invocations rather than extrapolating a steady trend.

Slice data by version, caller source, and bounded workload categories. If a cold-start tag exists on that source, use it to compare groups. Avoid splitting across too many dimensions, leaving too few samples per bucket.

Never compute an overall p95 by averaging p95s across functions or minutes. Never take percentiles of averaged metric points and call them invocation percentiles. Choose proper data types and aggregations; when full distributions are unavailable, note the limitation of the numbers.

Timed-out invocations are usually capped at a limit. Their recorded duration does not tell how long the work truly needed to finish. Reporting only successful requests can accidentally strip out the slowest cases and make charts look better while errors climb.

## 12. Use Traces to Find the Critical Path

In APM, open a representative trace for each group: normal success, slow success, slow cold start, and error/timeout if available. Inspect the root/function span, downstream spans, and unexplained gaps. Traces must be filtered to the exact service and version to avoid inspecting an unrelated concurrent request.

For example, a handler takes roughly 1.2 seconds: two HTTP calls run in parallel taking ~900ms each, followed by 200ms of data transformation. Child span totals may approach 2 seconds while the handler's critical path stays near 1.2 seconds. Optimizing a dependency off the critical path may not reduce response time.

A gap on a trace only indicates no span explains that interval. It may represent CPU, uninstrumented I/O wait, in-app queuing, or collection limits. Use timestamped logs and resource data to tell them apart.

When a runtime stops or work is canceled, the final span might not close or flush. A trace lacking an error span does not prove the request succeeded. Cross-check platform logs, response codes, and business outcomes. Retained traces can also be a sampled subset; errors seen in traces do not automatically represent total system errors.

## 13. Use Logs to Stitch Together One Invocation

Search logs by the platform request ID, then link event ID or trace ID if present. Keep identifiers as strings and avoid conversions that lose precision. With asynchronous processing, one business event can span multiple request IDs across attempts.

Example of a team-defined structured application log:

```json
{
  "message": "dependency_call_finished",
  "service": "order-enricher",
  "env": "staging",
  "version": "2026.11.29.1",
  "platform_request_id": "demo-invocation-42",
  "operation": "inventory_lookup",
  "elapsed_ms": 840,
  "attempt": 1,
  "outcome": "dependency_timeout"
}
```

Fields in this example are not a mandatory Datadog schema. Configure pipelines and correlation to match real data. If trace IDs are needed, let a compatible library inject context in its supported format; never invent a fake ID expecting Datadog to link traces automatically.

Read init logs, completion/report logs, and application logs by both timestamp and request ID. A `handler_started` line does not prove the handler finished. A `write_requested` line does not prove the transaction committed either. Never enable logging of full payloads, tokens, or personal data in place of recording milestones and outcome codes.

## 14. Test Resource and Downstream Hypotheses Specifically

| Observation | Plausible Hypothesis | Additional Evidence Needed |
|---|---|---|
| Duration grows with payload size | CPU or algorithm | Local processing time, profile if supported |
| Memory climbs steadily across invocations | Unbounded cache or retained objects | Per-environment trend, matching heap/runtime data |
| Heavy time spent connecting | Connection setup, pool, or network | DNS, TCP/TLS, pool wait, dependency errors |
| Concurrency rises, DB slows in lockstep | Too many connections or downstream load | Active connections, quota, DB latency |
| Duration steady, backlog rises | Total throughput trails incoming rate | Event age, throughput, retries, and throttles |

Evaluate function memory alongside the metric's reporting scope. One peak value does not prove a memory leak; an invocation with a large payload can legitimately spike. Runtime/OOM logs strengthen the hypothesis rather than relying solely on an automated detector.

Increasing memory can also change compute capacity depending on the platform. If testing it, hold workload constant and measure latency, errors, throughput, and cost. If a database is already saturated, raising concurrency can worsen wait times.

## 15. Evaluate Observability Overhead Fairly

Adding instrumentation or an extension can alter initialization time and resource consumption. In standard Lambda mode, post-response telemetry flushing can increase reported duration without increasing client wait time proportionally. Flush behavior also depends on deployment mode. [Datadog: Lambda Extension and overhead](https://docs.datadoghq.com/serverless/libraries_integrations/extension/).

When suspecting overhead, compare builds sharing runtime, memory, package, inputs, and traffic. Record library/extension versions. Observe client latency, runtime duration, post-runtime duration, init, and resource consumption separately. A single invocation may not represent steady-load delivery behavior.

Do not disable observability across all of production just because one duration chart rose. Test small changes in a controlled environment or canary group, keeping one collection path sufficient to assess results. If lowering telemetry flush frequency, document effects on data latency and potential tail loss when environments shut down.

If metrics/logs/traces are missing, investigate the collection path as its own issue. Duplicate logs over two routes can raise error line counts without increasing invocations. Conversely, dropped telemetry does not make real invocations disappear.

## 16. Track Retries and Business Outcomes

One business request can trigger multiple real invocations. Distinguish this from one invocation emitting duplicate telemetry copies. The tuple **business event ID + execution request ID + attempt** clarifies both situations when designed and logged properly.

Retries depend on the caller and event source; direct calls, async calls, and event source mappings behave differently. Never assume one fixed retry count across all sources. [AWS: Lambda retry behavior](https://docs.aws.amazon.com/lambda/latest/dg/invocation-retries.html).

Pay special attention to this scenario: the function sends a payment request, downstream commits successfully, yet the response returns slowly. The function or client times out, and a retry repeats the operation. Investigate downstream state and idempotency; a timeout metric does not indicate whether the transaction occurred.

For queues or streams, add backlog, event age, receive counts, record errors, and configured failure destinations. An invocation succeeding after retries can still violate end-to-end business completion targets. Rising invocation counts can also reflect retry cost rather than new demand.

## 17. Scenario: After Deploy, Both Cold Starts and Timeouts Rise

Suppose function `order-enricher` deploys version B. Observations in an equivalent load window:

| Group | Observed Init | Typical Runtime | Outcome |
|---|---|---|---|
| A, warm | No new init needed | 180ms | Normal |
| B, warm | No new init needed | 210ms or near deadline | A group of timeouts |
| B, cold | Around 700ms | 220ms or near deadline | Slow requests and timeouts |

Some B traces show ~180ms database spans, while others wait very long to connect. Init logs show config loading takes longer than A. Simultaneously, database connection counts climb with concurrency post-deploy.

There are at least two independent investigation tracks: slow init explains cold runs that succeed yet respond late; database connectivity explains warm timeouts as well. Do not lump every symptom into “cold starts caused errors.”

Suggested verification steps: bound load in a test environment, compare config-loading and connection creation/teardown paths between A and B, and change one factor at a time. If reducing init leaves warm timeouts intact, keep the conclusion scoped to init. If fixing connections lowers timeouts, re-measure concurrency, DB latency, and completion rates to verify the bottleneck did not simply shift elsewhere.

## 18. Decision-Oriented Dashboards and Alerts

A compact investigation dashboard can follow four storylines:

1. **Impact:** client/gateway latency, API errors, and business completion rate.
2. **Function:** invocations, execution errors, timeouts, throttles, duration, and concurrency.
3. **Explanation:** init/cold where available, runtime, post-runtime, resources, and dependencies.
4. **Context:** versions, deployments, config changes, backlog, and retries.

Sources must share the same filter scope or explicitly label differing scopes. Do not place an all-accounts widget next to a single-version widget and interpret them as the same request population.

Choose monitors by impact and load pattern. For critical APIs, monitor errors and latency conditioned on sufficient traffic. For async work, work age and completion rate can be more practical than handler p95. For infrequently scheduled functions, a single failure may warrant immediate investigation, whereas rate alerts on tiny samples require special interpretation.

Datadog provides recommended insights/warnings for high duration, cold starts, and resources. Treat them as starting points, setting thresholds to match your service and business goals. [Datadog: Serverless Warnings](https://docs.datadoghq.com/serverless/guide/serverless_warnings/).

## 19. Controlled Hands-On Practice

Practice on a test function, synthetic data, and a dependency you control. Prepare a fast revert to baseline configuration, invocation caps, and a stop time. Never induce timeouts, out-of-memory conditions, or concurrency spikes on user-serving resources just to collect samples.

### Step 1: Record the Baseline

Send a fixed-size batch of requests. Record version, memory, timeout, caller source, load level, sample count, and timestamp. Confirm each metric's unit. Pick one normal invocation to cross-check logs and traces.

### Step 2: Observe Initialization

Deploy a test revision with a small init step measured by log milestones. Send an initial batch and a follow-up batch, then check whether data actually distinguishes cold vs. warm runs. Waiting an arbitrary time does not guarantee a cold start; never label runs by guesswork.

### Step 3: Slow Down a Dependency

Have the mock dependency delay responses within a bounded limit. Watch child spans and runtime. Then set a child timeout shorter than remaining budget to observe a controlled failure. Record who set the deadline and who kept working.

### Step 4: Observe Execution Timeout

In a tightly capped test, run a task exceeding the function's chosen timeout. Check platform status, final logs, and remaining visible trace parts. Do not expect every span to flush before runtime termination.

### Step 5: Observe Business Retries

Use a synthetic event with a stable identifier and an idempotent write path. Trigger retries per your chosen caller source's mechanics. Count logical events, invocations, and distinct write results separately; do not let log line count stand in for all of them.

### Step 6: Conclude and Clean Up

Revert to baseline test config, stop load generators, turn off extra debug logging, and verify resources stop receiving requests. The lab output is an evidence table for each symptom plus observability limits, not merely a dashboard screenshot.

## 20. Investigation Record Template

```text
Scope:
  service / env / account / region / function:
  app version / executed version / caller source:
  time window and time zone:

Impact:
  affected requests or events:
  errors at client, platform, or business layer:
  sample count and missing data portions:

Evidence:
  metrics, units, aggregations, and filters:
  related request ID / event ID / trace:
  slow init or downstream steps:
  each party's deadline:

Hypotheses and tests:
  supporting observations and unexplained observations:
  one proposed change, test scope, and stop criteria:

Results:
  before/after latency / errors / completions / retries / resources:
  cost impact, telemetry completeness, and test cleanup:
```

A strong report might state “confirmed database connection wait in timeout samples; insufficient evidence to blame all slow requests on cold starts.” Conclusion certainty must match gathered evidence.

## 21. Pitfalls That Skew Conclusions

- **Treating handler duration as user wait time:** misses gateway, queue, init, or response transfer.
- **Blaming every post-deploy spike on cold starts:** skips checking warm runs and dependency changes.
- **Raising timeouts and calling it a performance fix:** fails to re-measure response times, concurrency, and business outcomes.
- **Equating HTTP errors with invocation failures:** conflates application contract with platform execution outcome.
- **Summing durations with mismatched units or parallel spans:** invents time that does not exist on the critical path.
- **Looking only at traces with complete spans:** misses timeouts, unsampled events, and telemetry export issues.
- **Counting retries as new demand:** overlooks one logical event spawning multiple executions.
- **Putting event IDs into metric tags:** inflates cardinality where logs/traces are better suited for detailed lookup.
- **Inspecting one sample and generalizing to the whole system:** lacks comparisons of load, version, sample size, and missing data.

## 22. Investigation Exit Criteria

An investigation can close once impacted scope, the slowing/failing layer, relevant deadlines, and business state of critical cases are identified. Remediation changes require proper before/after comparisons monitoring tail latency, errors, retries, and resources.

If telemetry remains missing for an invocation group, document that limitation and add the minimal required measurements. Preserve identifiers, units, filters, and timestamps in the report so others can reproduce the exact same data view. Once sufficient evidence is collected, turn off debug settings and test configurations so collection costs return to agreed levels.