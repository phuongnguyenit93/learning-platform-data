# Correlating Errors With Logs, Traces, RUM, and Source Code

A UI error can originate from frontend code, a backend request, a downstream dependency, or response handling logic. To investigate, you need to link concrete evidence rather than stitching together screens merely because they appeared around the same incident timestamp.

This lesson belongs to the **Application Debugging** chapter of the Datadog module. You will trace from an error event or Error Tracking issue to logs, distributed traces, user experience in RUM, and source code from the exact release.

The goal is to build a verifiable chain of evidence: what the user experienced, which request was involved, where the backend executed, at which step the error was logged, and which code lines of the running artifact need review.

## 1. Each Signal Answers Part of the Question

| Signal | Primary Question |
| --- | --- |
| Error Tracking | Which similar errors are recurring and need prioritization? |
| RUM | Which view/action was the user on, and how did the browser request behave? |
| Trace | Which services/dependencies did a single execution traverse? |
| Logs | Which conditions, results, or exceptions did the application record? |
| Source code | Which code from the exact build/commit produced the behavior under investigation? |

Error Tracking groups similar errors into issues and supports investigation prioritization. Additional visibility capabilities depend on the error source such as RUM, Logs, or APM. [Source: Error Tracking](https://docs.datadoghq.com/error_tracking/).

An issue is not a single request. It can contain many occurrences over time. When correlating logs or traces, select a specific occurrence/sample first.

Conversely, a single trace can contain multiple error spans or multiple error logs. Counting error logs does not automatically equal the number of affected users or failed transactions.

## 2. Map the Correlation Chain Before Searching Data

A checkout investigation path might look like:

```text
Error occurrence in RUM
       |
       v
Related session / view / action
       |
       v
Resource: POST /checkout
       |
       | distributed trace context
       v
Backend trace: checkout-api -> payment-api
       |
       +--> log of the failing span/request
       |
       +--> stack frame -> source code at exact commit

Frontend stack frame
       |
       +--> source map -> original file/line
       |
       +--> repository context of frontend build
```

Not every error event will have all of the links above. For instance, a JavaScript error occurring before sending a request will have no backend trace; a backend batch error may have no relation to RUM.

Each edge requires a specific type of evidence:

| Edge | Strong Evidence |
| --- | --- |
| RUM resource → trace | Trace context/ID recognized by the integration |
| Trace → log | Trace ID and log context |
| Error → code | Stack frame, artifact, and exact build metadata |
| Error occurrence → RUM view | Session/view/action context of the event |
| Two symptoms → same business incident | Confirmed request chain and related context |

"Same host" or "within a few seconds" are hints for further searching. They are weaker than identifiers from the same execution.

## 3. Issue Grouping Differs From Request Correlation

Error Tracking generates fingerprints from error characteristics such as type, message, and stack, and groups matching errors into issues. Explorer can unify viewing RUM, Logs, and APM error sources, but that does not turn every symptom across multiple services into the same execution. [Source: Error Tracking Explorer](https://docs.datadoghq.com/error_tracking/explorer/).

A single payment failure can produce:

- An exception in `payment-api`.
- An error log in `checkout-api`.
- An HTTP 500 received by the browser.
- A JavaScript Error recorded by the frontend to report the failed operation.

Those records may differ in type, stack, and service. Do not force them onto the same fingerprint just to make the issue list look tidier.

When inspecting an issue, note clearly:

```text
Issue:
Error sample source:
Selected occurrence:
Timestamp:
Service / env / version:
Error type / message:
Meaningful stack frame:
Available IDs/context:
```

If no detailed sample is available, inspect data collection and retention before assuming the issue "has no cause." Issue summaries and full samples can have different availability conditions.

## 4. Keep Metadata Consistent Without Mislabeling Services

A system might use:

| Component | Service | Illustrative Version |
| --- | --- | --- |
| Web frontend | `checkout-web` | `web-v14` |
| Checkout API | `checkout-api` | `api-v28` |
| Payment dependency | `payment-api` | `payment-v9` |

The `lab` environment can be shared, while each component's `service` and `version` do not need to match. Do not label the backend `checkout-web` just to make filters convenient.

For source code, each build must map to its own repository and commit. `version` can be a release label; do not assume that label is literally the Git SHA.

A controlled lab marker can be attached across signals:

```text
lab_case = application-debugging-003
lab_run_id = run-a
```

This is supplementary test data, not an automatic Datadog correlation field. The application must attach or propagate it as designed.

Do not use a lab ID in place of a Trace ID. A run ID scopes the test batch; a Trace ID identifies a single traced execution.

## 5. Ensure Errors Carry Sufficient Data for Investigation

A single message line saying `"request failed"` likely lacks enough stack and context for Error Tracking.

Datadog has per-source requirements. For APM, troubleshooting specifies fields like `error.type`, `error.message`, and `error.stack`; for RUM, error source and stack also determine whether Error Tracking processes the error. A `network` source error is not automatically processed like a JavaScript error with a stack. [Source: Error Tracking Troubleshooting](https://docs.datadoghq.com/error_tracking/troubleshooting/).

For error logs, check `service`, severity level, and schema-compliant error attributes; `error.kind` and `error.stack` play key roles in error log data. [Source: Track Backend Error Logs](https://docs.datadoghq.com/error_tracking/backend/logs/).

Illustrative JSON log:

```json
{
  "service": "checkout-api",
  "env": "lab",
  "version": "api-v28",
  "status": "error",
  "message": "Checkout failed after payment call",
  "dd.trace_id": "<TRACE_ID_GENERATED_BY_TRACER>",
  "dd.span_id": "<ACTIVE_SPAN_ID>",
  "error": {
    "kind": "PaymentFailure",
    "message": "Simulated payment dependency failure",
    "stack": "PaymentFailure: Simulated failure\n  at PaymentClient.charge(PaymentClient.java:42)\n  at CheckoutService.submit(CheckoutService.java:78)"
  },
  "lab_case": "application-debugging-003",
  "lab_run_id": "run-a"
}
```

The IDs and filenames/lines in the example illustrate structure. When verifying, use events produced by the actual application and keep identifiers as strings.

Do not just prepend the word "error" to a message and expect the system to recover missing stacks, active context, or lost attributes.

## 6. Going From Error Log to Trace

Logs must be emitted within an active tracing context or enriched with correlation via a supported SDK mechanism. Fields must be written by the encoder and parsed properly by the pipeline.

Datadog uses trace/span IDs along with `service`/`env`/`version` fields to support logs–traces correlation. A log carrying a Trace ID may still point to a trace that was not ingested or retained. [Source: Connect Logs and Traces](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/).

Verification workflow:

1. Find the error log for the right `service`, `env`, run, and timeframe.
2. Open the event to confirm the Trace ID was recognized.
3. Follow the link to open the trace.
4. Inspect resources, versions, timings, and the service chain.
5. Select the span related to the log rather than reading only the root span.

To find other logs from the same execution, use the confirmed Trace ID. When viewing Logs in the trace panel, distinguish Trace ID mode from host/container/pod mode over the same timeframe. [Source: Correlated Logs in the Trace Panel](https://docs.datadoghq.com/tracing/troubleshooting/correlated-logs-not-showing-up-in-the-trace-id-panel/).

A log on the same host may belong to a different request. A log with the same Trace ID but a different Span ID may belong to another step in the same trace and remain useful.

## 7. Going From RUM to Backend via the Right Resource

RUM lets you inspect errors in the context of views, actions, and resource requests. For requests needing correlation, the Browser SDK must be configured with appropriate URL tracing; the backend must be instrumented and accept distributed context. [Source: Connect RUM and Traces](https://docs.datadoghq.com/tracing/other_telemetry/rum/).

A workflow:

1. Select the error occurrence in RUM.
2. View the session/view/action attached to the event.
3. Locate the resource request matching the URL, method, timestamp, and context.
4. Open the backend trace from the correlated resource.
5. Confirm the backend received the exact target request.

A Session ID or View ID is not an identifier for a single HTTP request. One view can send many requests to the same URL, including retries or polling.

Also do not assume a custom JavaScript error directly carries the Trace ID of a just-finished request. You may need to pivot through the resource and use additional application-level evidence.

Counterexample: the browser hits a `TypeError` reading an undefined property before calling the API. In that case, finding no backend trace for the error may be expected behavior rather than a broken integration.

## 8. Frontend Lab Recording Errors With a Stack

Assume the lab page has the Browser RUM SDK installed, tracing configured for `https://api.lab.example`, and a backend test failure endpoint. The following snippet illustrates a manually recorded error:

```javascript
import { datadogRum } from '@datadog/browser-rum';

async function runCheckoutLab() {
  const runId = 'run-a';

  try {
    const response = await fetch(
      'https://api.lab.example/lab/checkout',
      {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-Lab-Run': runId
        },
        body: JSON.stringify({ scenario: 'simulated_failure' })
      }
    );

    if (!response.ok) {
      throw new Error(
        'Checkout lab failed with HTTP ' + response.status
      );
    }
  } catch (error) {
    datadogRum.addError(error, {
      lab_case: 'application-debugging-003',
      lab_run_id: runId
    });
  }
}
```

The `addError` API supports attaching context to the error event; custom context scopes the test while RUM context provides the linked view/session. [Source: Browser RUM Advanced Configuration](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/advanced_configuration/).

Lab prerequisites to prepare:

- The endpoint has known failure behavior and causes no real side effects.
- CORS permits the request and required test headers.
- The backend accepts the run ID if you want it recorded in logs/spans.
- The RUM resource is collected and carries distributed tracing context.
- The error occurs after SDK initialization.

The example deliberately creates a JavaScript Error when the response fails. It does not mean every HTTP 500 automatically turns into a RUM Error Tracking issue with a stack.

In real applications, define clearly when handled errors should be reported to avoid unintentionally recording the same error through multiple paths.

## 9. From Stack Trace to Code of the Exact Build

Source Code Integration links telemetry and stack frames to repositories, source snippets, and context links. [Source: Source Code Integration](https://docs.datadoghq.com/source_code/).

Opening the right code requires at least a reliable mapping across:

```text
Telemetry of the running version
        |
        v
Artifact/build
        |
        v
Repository + commit
        |
        v
File path + frame line/column
```

Datadog can read Git metadata from build artifacts and attach tags like `git.commit.sha` and `git.repository_url` to spans per SDK guidance. [Source: Service Mapping for Source Code Integration](https://docs.datadoghq.com/source_code/service-mapping/).

When opening code, confirm the commit corresponds to the version that emitted the event. Do not use the current default branch to explain an error from an older release if the code has changed.

A backend exception may be rethrown or wrapped across layers. The first application frame is an investigation starting point, not always the line that created the root cause.

If source links do not appear, distinguish among missing repository mapping, missing commit, mismatched path, repository permissions, or artifacts lacking metadata. Having connected traces does not prove Source Code Integration is complete.

## 10. Minified JavaScript Needs Matching Source Maps

Production frontends typically serve minified bundles. A stack frame pointing to a line in `app.abc123.js` is hard to read without mapping back to original source.

Source maps unminify stack traces to original files/lines/code; repository linking is an additional layer. [Source: Upload JavaScript Source Maps](https://docs.datadoghq.com/real_user_monitoring/guide/upload-javascript-source-maps/).

Current documentation covers two matching methods:

| Method | Prerequisites to Check |
| --- | --- |
| Debug ID | Bundle and source map share the same Debug ID; SDK supports it |
| Service + version | Exact event `service`/`version` and bundle path |

Debug ID is recommended by documentation, with corresponding SDK requirements; Browser RUM requires 7.6.0+ or Browser Logs requires 7.10.0+ for the documented matching behavior. [Source: Debug ID source map matching](https://docs.datadoghq.com/real_user_monitoring/guide/upload-javascript-source-maps/#debug-id-recommended).

Example expected CI commands for the Debug ID method:

```bash
datadog-ci sourcemaps inject ./dist
datadog-ci sourcemaps upload ./dist --debug-id
```

These are pipeline configuration examples, not commands to run while reading an incident. The inject step modifies artifacts; you must deploy the processed artifacts and compute byte-dependent artifacts in the right build order.

Do not combine `--debug-id` with the `service`/`version`/path flags from the other method.

## 11. Service/Version Matching and Source Map Verification

If using the `service`/`version` method, an illustrative command is:

```bash
datadog-ci sourcemaps upload ./dist --service checkout-web --release-version web-v14 --minified-path-prefix https://web.lab.example/assets
```

Values must match frontend events and where bundles are served. Source maps must match the exact minified files from the same build. [Source: service/version source map matching](https://docs.datadoghq.com/real_user_monitoring/guide/upload-javascript-source-maps/#service-and-version).

In the lab, verify with a new error once the pipeline and deployment are correct:

| Data | Evidence to Confirm |
| --- | --- |
| Event | Belongs to `checkout-web`/`web-v14` or the build under test |
| Bundle | URL/hash matches the artifact actually loaded by the browser |
| Source map | Uploaded for the chosen matching method |
| Original stack | Meaningful file/function/line |
| Repository | Opens the exact commit of the frontend build |

A successful upload does not guarantee matching works. A mismatched map may fail to unminify or point readers to a different artifact.

Also do not reuse backend source maps for the frontend merely because they share a system release number. Each bundle/build needs its own matching metadata.

## 12. Code Snippets Are Location Evidence, Not Cause Conclusions

Datadog can display code snippets inside issues and context links to open files, blame, or related commits. [Source: Code Snippets and Context Links](https://docs.datadoghq.com/source_code/snippets-and-links/).

When reading code, ask:

- Does this frame belong to the app or a dependency?
- Was the error created here or merely caught/rethrown?
- Which input values cause this branch to run?
- Is the HTTP error the cause or the consequence of a deeper failure?
- Did the commit alter the relevant logic?
- Is there any evidence refuting the current hypothesis?

The `Suspected Cause` label is an initial hypothesis classification; documentation describes it as a triage aid, not a replacement for cause investigation. [Source: Suspected Causes](https://docs.datadoghq.com/error_tracking/suspected_causes/).

Similarly, errors starting after a deployment provide useful temporal evidence, but do not prove that commit caused the bug. Traffic, feature flags, input data, or dependencies may have changed concurrently.

A grounded conclusion links code to execution conditions and verifies against a concrete case.

## 13. Case Study: Checkout Failure Caused by a Dependency

Consider hypothetical lab data:

| Evidence | Observation |
| --- | --- |
| RUM error | User sees checkout failure message |
| RUM resource | `POST /lab/checkout` returns 500 |
| Backend trace | `checkout-api` calls `payment-api`, and that call fails |
| `checkout-api` log | Logs `PaymentFailure` under the same Trace ID |
| Backend stack | `PaymentClient` and `CheckoutService` in `api-v28` |
| Frontend source | Error-response handling branch in `web-v14` |
| Backend source | Code at the commit matching `api-v28` |

Sound reasoning chain:

1. Frontend error reflects the failure visible to the user.
2. Correlated resource confirms the corresponding backend request.
3. Trace narrows the failure to the `payment-api` call path.
4. Log provides the exception/context of the processing step.
5. Exact-build source code supports forming a concrete hypothesis about the failure condition.

If the frontend simply reports an error because the backend returned 500, editing the frontend message does not fix the backend cause. Conversely, if the backend returns 200 but the frontend misparses the schema, frontend source may be what needs fixing.

Do not add one RUM error, three log errors, and two error spans together to claim six failed transactions. They may all be multiple manifestations of a single execution.

## 14. Sampling, Retention, and Permissions Create Gaps

Some links fail to open because data is no longer available, not because IDs are wrong.

| Observation | Conditions to Distinguish |
| --- | --- |
| Log has Trace ID, trace is missing | Trace not ingested/retained or outside query scope |
| Issue exists but samples are empty | Detail retention rules of the source |
| Trace exists, RUM is missing | Session not collected/retained or request did not originate from RUM |
| Source link missing | Metadata, mapping, or repository permissions |
| RUM error exists, resource missing | Resource collection, timing, or a code path that sent no request |

Error Tracking troubleshooting notes that APM samples in issues have their own retention rules; processed errors and openable error samples are not identical guarantees. [Source: Error Tracking — No error samples](https://docs.datadoghq.com/error_tracking/troubleshooting/#no-error-samples-found-for-an-issue).

During investigation, note the live/index source or corresponding data window. A link that works right when the error occurs may stop working days later if signals have different retention periods.

Do not immediately crank up sampling across all signals whenever an edge is missing. First verify where data actually existed, whether IDs were recognized properly, and whether the viewer is querying the right scope.

## 15. Hands-On Exercise: Trace an Occurrence End-to-End to Code

Prepare a lab frontend and instrumented backend with error log collection and a test failure endpoint. Configure source maps and repository integration using methods supported in your environment.

### Step 1 — Record Build Baseline

Save `service`/`env`/`version` of the frontend, backend, and dependencies; record the corresponding commits. Do not fill in the same version for all of them if they are separate artifacts.

### Step 2 — Trigger a Controlled Error

Use a new `lab_run_id` and interact in the browser. Record the timestamp, view/action, and HTTP result. If using the code from section 8, confirm the endpoint uses lab data and creates no real transactions.

### Step 3 — Select the Right Error Occurrence

In RUM or Error Tracking, filter by `env`/`service`/`version` and lab ID if present. Select the event from your run, keeping the issue ID distinct from the occurrence/event ID.

### Step 4 — Confirm Resource and Trace

From the view/action, locate the resource matching method/URL/timestamp. Follow correlation to open the trace and cross-check the run ID if logged by the backend.

Do not pick a different resource with the same URL as a stand-in just because the target request lacks a trace.

### Step 5 — Correlate Logs by Trace ID

From the relevant span, open logs by Trace ID. Inspect the exception, version, and business sequence. Read the full necessary stack, not just the first message line.

### Step 6 — Open Exact-Build Source

Frontend: confirm the stack is unminified and mapped to the right bundle/build.

Backend: confirm the repository/commit and frame file/line. If automatic links are missing, record which prerequisite is missing; do not open `HEAD` and treat it as running code.

### Step 7 — Verify With a Control Case

Pick one of these cases:

- A pure frontend error before any HTTP request is sent.
- A backend failure intentionally handled by the frontend without emitting an extra JavaScript Error.
- Another frontend build with its own source map/metadata.
- A successful run to compare trace and logs.

The objective is to see which edges should exist and which may legitimately be absent in each situation.

### Step 8 — Save the Evidence Table

| Component | Identifier/Link or Observation |
| --- | --- |
| Issue and source | Fill in actuals |
| Occurrence/error event | Fill in actuals |
| RUM session/view/action | Fill in actuals |
| Resource request | Fill in actuals |
| Trace ID and related span | Fill in actuals |
| Error log by Trace ID | Fill in actuals |
| Frontend bundle/source map | Fill in actuals |
| Backend repository/commit | Fill in actuals |
| Hypothesis | Fill in actuals |
| Next verification step | Fill in actuals |

Stop lab traffic and retain agreed-upon settings for the practice environment. Do not mark an issue fixed merely because you completed the data correlation exercise.

## 16. Quick Troubleshooting When the Chain Breaks

| Symptom | Priority Check |
| --- | --- |
| HTTP 500 does not become a RUM Error Tracking issue | Is there a JavaScript error/stack and compatible source? |
| Error log does not enter an issue | Severity, `service`, error attributes, and collection settings |
| Source log has ID, Datadog does not recognize it | JSON/parser, string type, and reserved mapping |
| RUM resource has no trace | Allowed tracing URLs, headers, backend instrumentation, and sampling |
| Same session but uncertain if same request | Resource context, Trace ID, and run ID |
| Minified stack still hard to read | Matching method, bundle, source map, and SDK version |
| Source opens right file but wrong line | Mismatched commit/build/path or map |
| Frontend and backend errors are in different issues | Grouping by attributes/service; link via execution context |
| Issue exists but has no samples | Retention and source sampling conditions |
| Data is complete but hypothesis is uncertain | Control cases, inputs, and behavioral testing |

Start near the boundary where the data is still intact. If the source log already lacks an ID, changing downstream mapping cannot recover it; if the trace is no longer retained, swapping source maps will not open the trace.

## 17. Self-Assessment

Be able to explain the following:

1. How does an Issue ID differ from a Trace ID and an error occurrence ID?
2. Why does sharing the same session/view not prove the same HTTP request?
3. Why must source code match the artifact/commit rather than just the same repository?
4. How do source maps and repository integration complement each other?
5. Under what circumstance can a log with a Trace ID but no target trace be expected behavior?
6. What evidence is needed before blaming a commit?

You have met the objective when you can trace an error from user experience to request, log, and code using the right identifiers while clearly noting any unverified edges. That chain of evidence makes application debugging well-grounded and cuts down time spent hunting across disconnected data sources.