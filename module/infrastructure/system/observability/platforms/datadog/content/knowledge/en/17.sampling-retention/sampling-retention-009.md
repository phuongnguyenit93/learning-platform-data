# Impact of Sampling on Correlation Across Logs, RUM, and Traces

In the **Sampling and Retention** chapter of the Datadog module, this lesson examines a consequence easily overlooked when reducing collected data volume: each signal may still function individually, yet the cross-signal investigation path from user experience to backend and logs becomes less complete.

For example, a user encounters an error during payment. RUM shows which interaction failed; the trace shows which service was slow or errored; logs provide business messages and processing details. To traverse all three signals, data must be generated, carry proper context, be collected, and remain searchable at investigation time.

This lesson focuses on **Browser RUM, backend APM, and logs**. Specific parameters of mobile SDKs may differ. After this lesson, you can explain a missing link, choose an appropriate verification check, and tune sampling with clear investigative goals.

## 1. Correlation is conditional data joining

Picture a checkout transaction:

```text
RUM session
  |
  +--> View: Checkout
        |
        +--> Resource: POST /checkout
                      |
                 HTTP trace context
                      |
                      v
                 checkout-api span
                      |
                      +--> payment span
                      |
                      +--> backend log carrying trace context
```

There are at least three edges to evaluate separately:

| Correlation edge | Context enabling join | Investigation question |
| --- | --- | --- |
| RUM resource → backend trace | Distributed tracing context | Where did the browser request travel? |
| Backend trace → server logs | Trace ID, possibly with Span ID | What did the service log while processing? |
| RUM view/session → browser logs | Session and view context | What did the browser record? |

Datadog uses trace ID, span ID, and `env`, `service`, `version` fields in logs to support correlation with APM. Service and environment fields narrow scope; trace identifiers link into a specific execution. [Source: Connect Logs and Traces](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/).

A trace ID in a log is evidence of context at log write time. It does not prove the corresponding trace was ingested, retained, or remains searchable days later.

Similarly, an errored RUM page does not guarantee its backend request has an available trace. Correlation only uses data that actually exists on both ends and is recognized properly.

## 2. Different sampling layers act differently

Before reading rates, identify the **sampled unit** and **decision location**:

| Layer | Unit to inspect | Observable impact |
| --- | --- | --- |
| RUM session sampling | User session | Presence or absence of frontend session context |
| Browser trace sampling | Request/request group per SDK mechanics | Whether resource can link to backend trace |
| Backend ingestion sampling | Trace or spans per collection mechanics | Which APM data reaches Datadog |
| APM retention/indexing | Ingested APM data | Which data can be retrieved later |
| Browser Logs sampling | Session/logs per SDK config | Presence or absence of browser-side logs |
| Backend log filtering/indexing | Log or log group | Which processing details remain searchable |

These layers are not a single global sampling knob. Reducing log indexing does not equate to reducing trace ingestion; raising RUM rates does not automatically ensure the backend stores more traces.

To speak precisely about a change, phrase it specifically: "Reduced Browser RUM collected session rate from X to Y" or "Reduced indexing rate of success logs in the lab index." Saying "lowered sampling to 10%" is insufficient for an on-call engineer to know what will be missing during an investigation.

For each layer, record configuration, SDK version, activation timestamp, service scope, and storage/indexing status. Those factors separate intended behavior from misconfiguration.

## 3. Which part of the picture does RUM session sampling remove?

In Browser RUM, `sessionSampleRate` controls the percentage of sessions collected. When a session is dropped at this step, pageviews and telemetry tied to that session are not collected. [Source: Browser RUM Advanced Configuration](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/advanced_configuration/#sampling).

Suppose an exercise has 1,000 sessions, each performing strictly one checkout. If 300 sessions are collected, questions like "which pages did the user visit before the error?" can only be answered from the remaining RUM data, unless another evidence source exists.

That does not mean the backend stops processing the other 700 requests. The backend may continue generating logs and traces per its own config. An on-call engineer may find the trace yet lack the RUM action sequence explaining the experience leading up to that request.

Also distinguish RUM from Session Replay. `sessionReplaySampleRate` controls the recording rate of replays within selected RUM sessions; missing a replay does not automatically prove a missing RUM session or missing backend trace. [Source: Browser RUM and Session Replay Sampling](https://docs.datadoghq.com/real_user_monitoring/guide/sampling-browser-plans/).

Therefore, when receiving a report of "no session," clarify whether it refers to the session event, the session's views/resources, or the replay recording. Those three phrasings lead to different checks.

## 4. Browser trace sampling differs from RUM session sampling

The Browser SDK has `traceSampleRate` for tracing; this parameter does not replace `sessionSampleRate`. Linking RUM to APM also requires allowed tracing URLs, backend instrumentation, and the ability to accept distributed context. [Source: Connect RUM and Traces](https://docs.datadoghq.com/tracing/other_telemetry/rum/).

There are two semantically independent questions:

- Should the user session be collected for frontend observability?
- Should this request be selected to link with backend tracing?

"Semantically independent" does not mean the SDK's sampling algorithm is always independent coin flips. For instance, the Browser SDK v7 upgrade guide describes deterministic tracing decisions based on the RUM session ID to improve consistency of correlated data. [Source: Upgrade the RUM Browser SDK](https://docs.datadoghq.com/real_user_monitoring/guide/browser-sdk-upgrade/).

Consequently, 100 requests in the same session should not be treated as 100 independent trials expecting strictly 20 traces at a 20% rate. Inspect multiple sessions and the mechanism of the running SDK version.

When changing the SDK, record version alongside sampling configuration. A shift in link coverage or indexed volume can stem from a new algorithm even when configuration numbers stay identical.

## 5. Understanding traceContextInjection accurately

Current Browser SDK documentation has `traceContextInjection` defaulting to `sampled`. When you want the backend to continue deciding sampling for requests unselected by the browser, use this mode. `traceSampleRate` is expressed as a percentage from 0 to 100. [Source: RumInitConfiguration](https://datadoghq.dev/browser-sdk/interfaces/_datadog_browser-rum.RumInitConfiguration.html).

Datadog documentation examples distinguish:

- `all`: the browser propagates sampling decisions for both selected and unselected portions.
- `sampled`: the browser propagates decisions for the selected portion; the remainder is decided server-side per backend config. [Source: Browser sampling and context injection](https://docs.datadoghq.com/tracing/other_telemetry/rum/#setup-rum).

Consider the illustrative model posed by this lesson:

```text
100 eligible requests, each belonging to a different session
Browser selects 20 requests to keep
Of the remaining 80 requests, backend selects 25% per its config

With the sampled mechanism and above assumptions:
20 + 80 × 25% = 40 requests have a keep decision

The calculation 100 × 20% × 25% = 5
does not accurately describe this decision chain
```

This is a decision-explaining model, not a guarantee that a real system always ingests 40 complete traces. Context propagation, instrumentation, supplementary collection mechanisms, and data transport still must be confirmed.

In particular, do not conclude that `traceSampleRate: 0` with `sampled` mode is a way to turn off all backend tracing. Requests unselected by the browser still depend on the backend. If the goal is limiting APM volume, monitor actual ingestion outcomes and configure at the right layer.

## 6. Context propagation enables linking; sampling enables data presence

A request can succeed yet lose correlation because tracing headers do not reach the backend. Causes to check include URLs missing the allowlist, CORS rejecting headers, proxies stripping headers, or the backend tracer not accepting the corresponding format.

With configs using Datadog and W3C propagators, you may encounter `x-datadog-*`, `traceparent`, and `tracestate` header groups. Specific headers depend on enabled propagators. Inspect real requests in the Network panel and compare backend config; do not manually add a random trace ID to fix correlation. [Source: how RUM resources are linked to traces](https://docs.datadoghq.com/tracing/other_telemetry/rum/#how-rum-resources-are-linked-to-traces).

Two scenarios require different treatments:

| Scenario | What happened | Investigation direction |
| --- | --- | --- |
| Lost propagation | Both sides do not share the right context | Headers, proxy, CORS, propagators, extraction |
| Data was sampled | Context may have existed, yet one end was not kept/collected | Sampling decisions, ingestion, retention, timing |

A good check uses a known request: record timestamps, identify the request in the browser, open the backend span, and compare via SDK-supported correlation mechanisms. Trace ID representations across different formats may not look identical as strings; do not coerce them into JavaScript numbers for comparison.

Do not raise all rates to 100% and treat a successful result as the sole proof. That step can help in the lab, yet you still must confirm the context delivery path before evaluating sampling.

## 7. Logs have trace IDs yet the trace is not found

An illustrative backend log may carry this structure:

```json
{
  "level": "error",
  "message": "Payment provider timed out",
  "dd": {
    "trace_id": "<SDK_GENERATED_TRACE_ID>",
    "span_id": "<SDK_GENERATED_SPAN_ID>",
    "service": "checkout-api",
    "env": "lab",
    "version": "retention-009"
  },
  "lab_case": "sampling-correlation-009",
  "lab_run_id": "run-a"
}
```

Identifiers are placeholders explaining structure, not usable data to open a trace. When implementing, prefer supported tracer and logger injection features.

For example, in Node.js, Datadog supports automatic injection for structured loggers like Winston, Pino, and Bunyan; logs must be JSON. The tracer must be initialized at the proper time relative to the logger. [Source: Correlating Node.js Logs and Traces](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/nodejs/).

If a log has an ID yet the trace is not found, check sequentially:

1. Were the IDs parsed into correlation fields recognized by Datadog?
2. Was the log written within the right active context or outside request context?
3. Did the trace reach Datadog and appear in the selected search source?
4. Was the trace kept to remain retrievable at investigation time?
5. Are organization, environment, time range, and viewing permissions correct?

Increasing APM retention does not fix logs that lost IDs during parsing. Conversely, fixing the logs pipeline does not recover traces that were never ingested. Identify which end of the data is missing before picking a change.

## 8. Trace remains, logs missing: evaluate log policies separately

Log indexing has its own filters, sampling, and retention periods. Logs excluded from an index can still pass through Live Tail and be archived if configured; that does not mean the logs will appear in regular index queries. [Source: Log Indexes](https://docs.datadoghq.com/logs/log_configuration/indexes/).

Suppose one request produces five logs:

```text
request received
inventory reserved
payment attempted
payment timed out
response returned
```

If most success logs are filtered out while error logs are kept, the on-call engineer may see the final error yet miss the steps leading to it. This can be expected policy behavior, even while the trace still shows all collected spans.

Datadog supports sampling logs by an attribute representing an entity, such as Trace ID, and documents coordinating the same attribute, rate, and order across indexes to maintain consistency. Trace ID recognition in the pipeline must be accurate. [Source: sampling logs by entity](https://docs.datadoghq.com/logs/log_configuration/indexes/#sampling-consistently-with-higher-level-entities).

Selecting by group helps preserve more meaningful log sequences for some executions. However, sharing a key name or the same rate across products does not automatically guarantee all products select the exact same dataset.

Measure directly: among investigable traces, how many have the required error logs and how many have enough critical steps? A large total log volume does not answer these two questions.

## 9. Browser logs and server logs have different linking paths

Browser logs can correlate with RUM sessions and views. Datadog requires related configurations between the Browser RUM SDK and Browser Logs SDK to match for correlation to work properly. [Source: Connect RUM and Logs](https://docs.datadoghq.com/real_user_monitoring/correlate_with_other_telemetry/logs/).

The Browser Logs SDK can also operate without the RUM SDK; therefore, seeing a browser log does not prove the corresponding RUM session was collected. [Source: Browser Log Collection](https://docs.datadoghq.com/logs/log_collection/javascript/).

In tests, separate:

| Missing data | Link path to check |
| --- | --- |
| Browser log does not appear in view | RUM/Logs SDKs, session and view context, session config |
| Server log does not appear from trace | Injection, ID parsing/remapping, log index, and retention |
| RUM resource cannot open trace | Tracing URLs, propagation, backend sampling, and APM retention |

Cross-product correlation documentation also distinguishes linking browser logs with RUM from using APM to go from frontend to server logs; there is no default direct link between RUM views and server logs. [Source: Ease Troubleshooting with Cross-Product Correlation](https://docs.datadoghq.com/logs/guide/ease-troubleshooting-with-cross-product-correlation/).

If the application needs a test run ID to scope data across multiple sides, add that ID via application mechanisms. A business ID or request ID only aids search; it does not replace distributed trace context and does not reconstruct a trace missing spans.

## 10. Retention changes links over time

A link might work right when an incident occurs yet fail during an investigation several days later. Therefore, record the **inspection timestamp** alongside correlation results.

For APM, Live Search shows ingested data in a 15-minute rolling window. Current documentation describes custom retention keeping 15 days and intelligent retention keeping 30 days. [Source: Trace Explorer](https://docs.datadoghq.com/tracing/trace_explorer/).

Intelligent retention includes a branch keeping traces correlated with 1% of ingested RUM sessions that have ingested traces, via a consistent decision based on session ID. This is an investigative sample set; it does not guarantee every RUM session has a historical trace. [Source: APM one percent flat sampling](https://docs.datadoghq.com/tracing/trace_pipeline/trace_retention/#one-percent-flat-sampling).

Consider a hypothetical scenario:

- Error logs are retained for 30 days in the team's index.
- The request's trace is only available in a shorter dataset.
- During a late investigation, the log still carries the trace ID, yet the target trace is no longer available.

This is a data retention duration mismatch, not necessarily an injection bug.

Beyond duration, there is also a difference between spans indexed for search and spans visible only when opening trace context. If the problem requires searching multi-span relationships, check the index type and corresponding dataset rather than just checking that the flame graph opens.

## 11. RUM without Limits and cross-product retention

If an organization uses RUM without Limits, also check RUM retention after ingestion. A session sent by the SDK still depends on service-side data retention policies.

Cross-product retention filters can index APM traces for a percentage of sessions retained by the parent RUM filter that **have traces available**. The feature requires compatible SDK versions; current docs specify Browser SDK 6.5.0 or higher. Enabling it can increase APM indexed spans volume. [Source: RUM cross-product retention filters](https://docs.datadoghq.com/real_user_monitoring/rum_without_limits/retention_filters/#cross-product-retention-filters).

The condition "have traces available" is critical. Synchronized retention policies cannot fetch back a trace that never reached APM due to missing instrumentation, transport failure, or pre-ingestion drops.

For example, the checkout team wants to keep sessions with payment errors and related traces. The spec must state:

- Which sessions are collected and retained by RUM?
- Which requests are eligible for trace linking?
- Did related traces reach Datadog?
- To which group does the cross-product retention rate apply?
- How long do logs needed for investigation remain available?

Raising a rate at the end of the pipeline only helps data that cleared earlier conditions. Proper evaluation tests the entire chain with known cases.

## 12. Measure link coverage with clear denominators

A vague indicator like "70% correlation" is hard to use without a definition. Write indicators by operational question:

| Proposed indicator | Numerator | Denominator |
| --- | --- | --- |
| Resource opens trace | Target resources able to open an available trace | Observed target RUM resources |
| Trace has error log | Target errored traces finding corresponding error logs | Observed target errored traces |
| Complete investigation chain | Trials having RUM, trace, and required logs properly linked | Eligible trials of the lab |

These are lesson-proposed definitions, not default Datadog metric names.

A general probability model can be written:

```text
R: target RUM data available for investigation
T: needed trace available for investigation
L: needed logs available for investigation
C: IDs/context recognized and linked properly

P(complete chain)
= P(R) × P(T | R) × P(L | R, T) × P(C | R, T, L)
```

The formula uses conditional probabilities, so it does not assume sampling across products is independent. To plug config numbers into it, you must prove they represent the exact corresponding probabilities.

Example of a hypothetical verification set of 1,000 checkouts, each in a separate session:

```text
400 times target RUM is available
Of those 400, 150 times trace is available
Of those 150, 100 times required logs are available and linked properly

Chain coverage over verification set:
100 / 1,000 = 10%

Trace coverage within available RUM set:
150 / 400 = 37.5%
```

Both percentages are accurate yet answer two different questions. Do not call 37.5% the rate of all application requests having traces.

If real request counts are unknown, use an appropriate counting source or controlled lab set. Do not use log line count as request count when one request writes multiple logs.

## 13. Browser RUM configuration for a bounded test

Below is a planned config snippet for a lab with the Browser RUM SDK installed. Replace placeholders and origins with values from your practice environment:

```javascript
import { datadogRum } from '@datadog/browser-rum';

datadogRum.init({
  applicationId: '<APPLICATION_ID>',
  clientToken: '<CLIENT_TOKEN>',
  site: '<DATADOG_SITE>',
  service: 'checkout-web',
  env: 'lab',
  version: 'sampling-correlation-009',
  sessionSampleRate: 100,
  sessionReplaySampleRate: 0,
  trackResources: true,
  traceSampleRate: 100,
  traceContextInjection: 'all',
  allowedTracingUrls: [
    {
      match: (url) =>
        new URL(url).origin === 'https://api.lab.example',
      propagatorTypes: ['datadog', 'tracecontext']
    }
  ]
});
```

This snippet restricts the exact origin so learners know which requests are inside the test. It does not replace CORS configuration, backend instrumentation, log collection, or retention.

Tracing fields are documented in the Browser SDK API; verify against the project's actual package version before use. [Source: Browser RUM configuration API](https://datadoghq.dev/browser-sdk/interfaces/_datadog_browser-rum.RumInitConfiguration.html).

If using the Browser Logs SDK, pick a session config compatible with RUM in the lab baseline and inspect actual session/view context. Do not use setting both `sessionSampleRate` values to 100 as the sole proof that browser logs are correlated.

The 100% values here serve a small lab data volume to validate the correlation foundation. When moving to an operational policy, re-select rates based on required investigative coverage and observed data volume.

## 14. Lab exercise: change one decision, trace the whole chain

Prepare a lab environment authorized for changes, with a web page calling an instrumented API and JSON logging in request context. Use a test checkout endpoint whose success or error outcomes can be triggered intentionally.

### Step 1 — Tag the verification set

Pick `lab_case=sampling-correlation-009` and `lab_run_id` per batch. Put the tags into RUM context, spans, and logs using application mechanisms, then verify actual attributes on each side.

Do not assume a tag automatically travels from RUM to every backend span. If the application passes the run ID via test requests, the backend must receive and attach it as designed.

### Step 2 — Verify baseline

In a small batch:

1. Open the page after the SDK has initialized.
2. Send the target request and record the timestamp.
3. Verify the request carries tracing context in the Network panel.
4. Find the corresponding RUM resource.
5. Open the trace and verify service, resource, and ID.
6. From the trace, find the backend logs of that exact request.

Save one complete example with session/view, trace ID, and logs. If this step has not succeeded yet, resolve propagation or collection before testing rates.

### Step 3 — Test changing Browser trace sampling

Create `run-b`, hold other factors constant, and lower `traceSampleRate` in the lab. Explicitly record `traceContextInjection` mode, SDK version, session count, and actual requests.

If using `sampled`, record backend config for the remaining requests too. Do not assume every found trace was browser-selected; use appropriate sampling/ingestion evidence to explain.

If using `all`, inspect propagated decisions on requests and compare received data. Traces or spans still appearing may require checking other active collection mechanisms.

### Step 4 — Test changing log indexing

In a separate run, apply sampling/exclusion rules only to lab data within your authority. Verify whether the rule selects individual logs or groups by identifier.

Compare traces having required logs before and after the change. Record which index source logs are absent from; if using Live Tail or archives as supplementary evidence, note that source separately.

### Step 5 — Check after the Live window

Search the same set again once APM data is outside the Live window. Keep the exact request timestamps, then verify which data remains in the corresponding index sources.

If links only work right after requests, check APM, RUM, and log retention. Do not immediately blame SDK sampling without identifying at which stage data disappeared.

### Step 6 — Record results table and wrap up

| Run | RUM present | Trace present | Required logs present | Properly linked | Evidence explanation |
| --- | --- | --- | --- | --- | --- |
| run-a | Fill actual | Fill actual | Fill actual | Fill actual | Baseline |
| run-b | Fill actual | Fill actual | Fill actual | Fill actual | Changed Browser trace sampling |
| run-c | Fill actual | Fill actual | Fill actual | Fill actual | Changed log indexing |
| Late check | Fill actual | Fill actual | Fill actual | Fill actual | Verified retention |

Restore lab configuration after testing and record final state. Rates observed from few sessions are not reliable forecasts for production.

## 15. Triaging missing links

| Symptom | Evidence to gather first | Priority cause group |
| --- | --- | --- |
| RUM has resource, no trace | Request headers, URL allowlist, backend instrumentation | Propagation or APM sampling/ingestion |
| Trace present, no RUM session | RUM session context and collection decision | RUM sampling/collection/retention |
| Log has trace ID, trace won't open | Parsed ID, APM Live/index, timestamp | ID recognition or target data no longer available |
| Trace present, logs missing | Raw log, pipeline, index, exclusions, and timing | Log collection/indexing |
| Browser log not attached to view | RUM/Logs config, session/view context | Browser-side correlation |
| Only one service missing from trace | Headers across that hop and active context | Inter-service propagation/instrumentation |
| Linked today, broken next week | Data retention durations per product | Mismatched retention |
| Rates changed after SDK upgrade | Version, sampling algorithm, before/after volume | SDK behavior change |

There is no single fix-all across rows. For instance, raising `sessionSampleRate` does not fix headers stripped by a proxy; enabling injection does not fix log exclusions; raising retention does not create spans for uninstrumented steps.

A useful investigation report clearly states what was confirmed and what remains unknown. Saying "log has valid ID yet we haven't confirmed the trace was ever ingested" helps the next person pick the check better than saying "correlation is broken."

## 16. Choose policy around investigative capabilities to preserve

The checkout team might set a goal: "For errors belonging to the new release, on-call responders must be able to link RUM resource, backend trace, and error logs within the specified support window."

From that goal, evaluate choices:

| Need | Design approach to consider |
| --- | --- |
| Understand experience before error | Keep enough RUM sessions/views/resources of the target group |
| Investigate backend processing path | Ensure tracing and ingestion of target requests |
| Retrieve after several days | Coordinate retention across each product |
| Read processing event sequence | Retain critical logs with valid context |
| Reduce low-value data | Narrow by group and measure link coverage after changes |

Monitor both data volume and retrievability of known investigation cases simultaneously. A good policy must explain which data is prioritized, which data may be missing, which questions responders can still answer, and for what duration.

To self-assess, explain three cases with concrete evidence: logs remain yet trace is lost; trace remains yet RUM session is missing; all data exists yet fails to link. If you identify the right sampling, retention, or propagation layer in each case, you have grasped the practical impact of sampling on cross-signal investigation across logs, RUM, and traces.