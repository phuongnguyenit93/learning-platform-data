# Linking Synthetic tests with APM traces

A Synthetic test reporting a slow API detects a contract violation, yet does not explain where the backend spent time. The APM trace of that exact request picks up from there: which endpoint received the request, which services participated, which operation errored or dragged, and which logs and metrics to inspect.

This lesson belongs to the **Synthetic Testing** chapter and guides how to connect a Datadog Synthetic result with its corresponding backend trace and use that link for investigation. It distinguishes HTTP API tests, Multistep API tests, and Browser tests—especially how to select the right run, attempt, step, and request. Domains, services, figures, configurations, and scenarios in this article are fabricated examples. No real tests, integration changes, or external APM edits are performed here.

## 1. Link to answer questions about a specific call

Suppose a catalog read test asserts response time under 800 ms, yet one run takes 1,600 ms. The first investigation goal is finding the trace for the request in that run—from the exact location and attempt—and reading the corresponding backend processing.

A trace of the same endpoint around a nearby timestamp is only a candidate. With retries, polling, or multiple locations running concurrently, it may belong to a different request from the failure under review.

Linking is useful when preserving the chain of evidence:

```text
Test defines the contract
  -> specific run and attempt
  -> specific step or HTTP request
  -> corresponding backend trace
  -> spans, logs, and resources to inspect
```

An "open APM" button is an investigation starting point. Continue confirming service, endpoint, timing, and outcome inside the trace rather than treating an opened flame graph as root cause found.

## 2. Determine support scope upfront

[Synthetics APM](https://docs.datadoghq.com/tracing/other_telemetry/synthetics/) documentation lists HTTP API tests, Multistep API tests, and Browser tests. Endpoints must be instrumented for APM, using HTTP servers and libraries supporting distributed tracing.

| Measurement type | How to read this lesson's scope |
| --- | --- |
| HTTP API test to instrumented backend | Look up the HTTP request trace inside run results |
| Multistep with HTTP steps | Look up per exact step and request execution |
| Browser test | Select step/resource; configure URLs receiving APM headers in Synthetic Settings |
| Standalone DNS, TCP, or SSL test | Do not assume an application request trace exists |
| gRPC or other mechanisms outside confirmed integration | Verify actual SDK/pipeline support; do not extrapolate automatically |

A DNS check failing before any HTTP request generates no processing on the resource API to trace. A TCP test connecting successfully also does not prove the backend executed a business endpoint.

For backends using different pipelines or instrumentation, verify support for your exact stack. Whether traces appear in Datadog and whether the product builds a Synthetic link are two separate things to verify.

## 3. Distinguish test ID, run, step, and trace ID

| Concept | Meaning in investigation | Confusion to avoid |
| --- | --- | --- |
| Test | Measurement config and assertions | Treating a test as a single execution |
| Run/result | One execution by schedule, manual, or CI | Mixing results across timestamps |
| Attempt/retry | Specific retry/attempt of a run | Opening a passing retry's trace to explain a failed attempt |
| Step | One step in a chain or browser action | Assuming every step fires exactly one request |
| Request/resource | Specific HTTP call | Equating all calls to the same URL |
| Trace ID | Distributed trace identifier | Using test ID as trace ID |
| Span ID / parent relationship | Hierarchy of operations inside a trace | Expecting all span IDs to be identical |

Test ID and run ID provide Synthetic context; they do not replace trace context propagated with requests. A multistep test can issue multiple separate requests, and one Browser step can trigger many parallel requests.

Keep technical IDs as strings when comparing. Never truncate or cast long IDs to numeric types to make them look alike. When viewing two different display formats, use links and comparison tools instead of manually editing values.

## 4. Two data paths jointly create evidence

```mermaid
flowchart LR
    T[Worker executes Synthetic] -->|Assertion results and timings| SR[Synthetic result]
    T -->|HTTP with integrated trace context| G[Gateway or edge]
    G --> A[Instrumented catalog-api]
    A --> B[Instrumented inventory-api]
    A -->|Spans| AP[APM ingestion]
    B -->|Spans| AP
    SR --> C[Link test result with trace]
    AP --> C
```

The worker submits measurement results, while backend instrumentation submits spans along the service's pipeline. A successful business request does not automatically prove both telemetry ingestion paths are healthy.

Trace context bridges the two sides. If the edge strips context, the tracer cannot parse the incoming format, or spans fail to send, part of the evidence may vanish even while the test records statuses and timings.

Conversely, the backend may emit traces for many other requests while the test itself fails at DNS or gets blocked before reaching the server. Anchor on the specific request rather than using general service presence in APM as proof of linkage.

## 5. Prepare a lab call path for verification

Map out the path before changing configurations:

```text
Illustrative test: lab-catalog-read
Type: HTTP API test
Method/path: GET /v1/catalog/items/synthetic-item-001
Lab target: team-managed catalog API
Location: authorized with network reachability to target
Backend: edge -> catalog-api -> inventory-api
Data: stable synthetic item
Assertions: right status and content; timing within lab budget
Owners: test team, catalog team, and edge team
```

The endpoint in APM needs confirmed activity from a known lab request, with proper instrumentation and span submission path. Check active library/version support lists rather than merely installing the Agent and assuming every framework emits server spans.

Confirm the right Datadog site, organization, data environment, and permissions to view both Synthetic and APM. If the two streams are viewed in different data scopes, tweaking filters on one screen will not bring the trace into view.

Tags like `env`, `service`, and `version` aid filtering, deploy context, and ownership. Never rename all services to one name or force test versions to equal backend versions to fabricate links; per-request correlation still requires proper context and data.

## 6. HTTP API test: let integration manage context

For HTTP endpoints meeting tracing requirements, Datadog links corresponding traces to test results via Synthetic–APM integration. See [Synthetics APM](https://docs.datadoghq.com/tracing/other_telemetry/synthetics/).

Design a minimal verification: choose one read-only GET on synthetic data, run from one location with clear status/body assertions, and record the run timestamp. Avoid starting with a complex write chain with heavy retries, which makes separating linking bugs from test-data side effects harder.

Never hard-code a static trace ID in custom headers across runs. Never copy headers from an old run into a test. The integration mechanism must generate request-specific context, while the backend continues context via active instrumentation.

If the test needs auth, pass lab credentials per contract via protected variables. Trace context does not replace auth, and application credentials must never be placed in tracing fields just to make requests look linked.

Initial tests should send minimal traffic with lab owner approval. This article only teaches design and observation; no real requests or tests are generated from these examples.

## 7. Browser test: allowlist URLs receiving APM headers in Synthetic Settings

Browser tests require declaring targets that receive APM integration headers under **Synthetic Settings → Integration Settings → APM integration for browser tests**. See [Synthetic Integration Settings](https://docs.datadoghq.com/synthetics/platform/settings/#apm-integration-for-browser-tests).

Example pattern for a lab API, to replace with your real authorized target:

```text
https://api.example.test/v1/catalog/*
```

The pattern targets a specific host and bounded path. Illustrative cases for intended scope:

| URL | Expected scope |
| --- | --- |
| `https://api.example.test/v1/catalog/items/one` | Within selected catalog path |
| `https://api.example.test/v1/billing/items/one` | Outside catalog path |
| `https://cdn.example.test/v1/catalog/image.png` | Different host |
| `https://third-party.example/collect` | Third party |

Integration docs specify domain/path wildcard rules; verify actual matching before applying broadly. Never allowlist every domain just because one resource lacks a trace. Global settings must also be checked for impact on related browser tests.

This setting belongs to Synthetic. If the app also uses Browser RUM, `allowedTracingUrls` in RUM is a separate configuration; editing it does not replace Synthetic browser integration targeting.

After updating settings in the lab, trigger a new run to verify. Do not expect historical results to retroactively display context those requests never carried.

## 8. Recognize tracing headers without fabricating identifiers

Integration docs describe Datadog and W3C headers used to carry context. Synthetic API and Browser origins are distinguished in the integration; see [Synthetics APM](https://docs.datadoghq.com/tracing/other_telemetry/synthetics/).

| Information group | Example header names | Observation purpose |
| --- | --- | --- |
| Trace identifier | `x-datadog-trace-id` or trace ID in `traceparent` | Identify the distributed execution |
| Parent relationship | `x-datadog-parent-id` or parent in `traceparent` | Link subsequent operations into context |
| Synthetic origin | `x-datadog-origin` | Distinguish integration source when passed and accepted |
| Sampling decision | `x-datadog-sampling-priority` or matching flags | Participate in trace ingestion decisions |

Do not expect every request to always carry the exact table of headers: formats, SDKs, and paths must be verified against active support configs. Never edit values manually to match documentation screenshots.

Trace context is observability metadata, not authentication material. A Synthetic origin or Trace ID grants no caller permission to invoke an API, does not replace app authentication, and is not proof a request is trustworthy based solely on headers.

When inspecting context, view only relevant fields using authorized lab tools. Never log full request headers containing authorization tokens or cookies into shared logs for easy comparison.

## 9. Backend must extract and propagate context across every hop

Instrumentation must extract incoming context before creating a server span, preserve context during processing, and inject context into downstream calls appropriately. Datadog describes extract/inject direction and context handling in [Trace Context Propagation](https://docs.datadoghq.com/tracing/trace_collection/trace_context_propagation/?tab=java).

A fabricated verification path:

```text
Synthetic request
  -> edge receives context
  -> catalog-api continues context and creates server span
  -> HTTP client in catalog-api injects context
  -> inventory-api continues and emits span
```

If an edge is uninstrumented yet forwards headers properly, the backend can still read incoming context. If the edge traces requests, it can create a span and pass new hop context downstream. Changing Parent ID along valid parent-child links does not mean a lost trace.

If `catalog-api` has a properly linked server span while `inventory-api` splits into a separate trace, check the HTTP client, async context propagation, and extractors on backend hops. Expanding the browser URL allowlist will not fix context lost after server entry.

Some systems intentionally restart or drop context at trust boundaries. Verify policies and supported linking options before changing them. Never drop a security boundary just to make trace graphs look continuous.

When multiple context formats coexist, check extractor precedence and SDK handling order. Do not enable every format blindly and treat duplicate or split traces as random behavior.

## 10. Navigate from an API test result to the exact trace

Start in test details and select the run/result under investigation with the exact timestamp and location. Note attempt or retry if applicable. For multistep tests, open the exact HTTP step before viewing traces.

API test docs describe inspecting failed results, assertions, responses, and the Traces tab when APM integration has data. See [Getting Started with API Tests](https://docs.datadoghq.com/getting_started/synthetics/api_test/).

A reading sequence:

1. Read the first assertion or error type that failed the run.
2. Identify method, URL/endpoint, status, and request duration.
3. Open the linked trace in results if present; select the exact request when multiple items appear.
4. Confirm service, resource/endpoint, timestamps, and status on the server span.
5. Save links to both the test result and trace so colleagues inspect the same evidence.

Never open a trace from a nearby passing run and attach it to a failed run. Never filter an overly narrow window or wrong timezone and conclude the backend never received the request.

If an opened trace shows a different endpoint, check redirects, selected step, and attempt. Auth endpoints and resource APIs can sit close together in one journey while explaining two separate executions.

## 11. A browser step can involve multiple traces

Browser test results show Resources and Traces per step. A single step can invoke multiple URLs and produce multiple traces depending on target configs. See [Browser Testing Results](https://docs.datadoghq.com/synthetics/browser_tests/test_results/#backend-traces).

For example, an "open catalog page" step invokes:

```text
GET /catalog                    -> HTML from web service
GET /v1/catalog/items           -> Catalog API
GET /v1/profile                 -> Test profile API
GET /assets/catalog.js          -> Static resource
```

A browser step failing because an item name is missing does not immediately show which request failed. Read errors, resources, and relevant assertions first, then pick the trace for the request tied to the missing display data.

If the profile API is slow while the page only awaits catalog data, verify dependencies on the frontend execution path before blaming the profile service. If catalog returns valid data while JavaScript fails to render, backend traces can look clean while the browser step accurately fails.

In the Traces section, verify endpoint and service for each trace. Never automatically pick the longest trace in the list just because it stands out; pick based on action dependencies and symptoms.

You do not need full sensitive payloads to confirm a trace belongs to a resource. Use method, target, timing, integration links, and permitted identifying fields first.

## 12. Multistep preserves business correlation without forcing one Trace ID

Suppose the lab chain has three requests:

```text
Step 1: POST /oauth/token
Step 2: POST /synthetic/drafts
Step 3: GET /synthetic/drafts/<newly created ID>
```

Each request can create a separate backend trace. Overall chain correlation is understood through the test run, step, and data passed between steps; there is no requirement that all share a single Trace ID.

If Step 3 fails a data assertion, open Step 3's trace first to see how the API handled the read. When suspecting data was never written properly, compare Step 2 and the corresponding ID/run key.

Do not copy Step 1's context into custom headers across all steps to force the chain into one artificial trace. That distorts relationships and makes distinct requests look like one execution without reflecting real behavior.

For chains with writes, retrying tests can create extra data. Before re-running to capture traces, check repeatability safety, cleanup, and test namespaces. A tracing link issue is never justification for resending real transactions.

## 13. A failed test does not always produce an errored server span

| Scenario | What may happen in APM |
| --- | --- |
| DNS/TCP/TLS fails before resource API | No server request yet to create an application span |
| HTTP 200 yet JSON fails assertion | Backend handled HTTP cleanly while test contract failed |
| Browser element not found | API may be fine; inspect frontend or fixture |
| Downstream errors yet backend falls back cleanly | Error span exists while user/test may still pass |
| Browser request times out while server keeps working | Trace may still exist despite caller stopping wait |
| Test uses wrong credentials | Failure may lie in auth/policy rather than endpoint logic |

Read state by layer: Synthetic check, request response, backend processing, and action outcome. Do not assume every red test is a server exception, nor assume every error-free trace means the test is misconfigured.

For instance, the API returns `available: false` for a fixture where the contract expects true. The trace may show a fast, technically valid path. Proceed to inspect data, logic version, and fixture expectations instead of hunting endlessly for a nonexistent exception.

Conversely, a cache span errors while the API falls back to the database and returns valid results. The question to ask is whether fallback pushed latency or quality outside the contract, rather than elevating every span error to a full-journey outage.

## 14. Compare timings along exact measurement boundaries

HTTP Synthetic provides timings like DNS, TCP, TLS, first byte, download, and redirects where applicable; they describe the test's client-side view. See [API Test Timings](https://docs.datadoghq.com/synthetics/guide/api_test_timing_variations/).

Server spans usually cover only part of that path. If Synthetic response time is 1,600 ms while the server span is 1,000 ms, never automatically label the remaining 600 ms "network latency." Boundaries, intermediate hops, redirects, or uninstrumented segments must be checked further.

Browser step duration also has its own semantics tied to step actions and completion conditions; do not equate it with one HTTP request or one span's time. See [How Step Duration is Determined](https://docs.datadoghq.com/synthetics/guide/step-duration/).

Keep three questions distinct:

- How long did the worker wait for the request or action to complete?
- What operations did the server spend time on inside the linked request?
- After the response, what else did the frontend do to satisfy assertions or UI state?

Inside a trace, never sum all parent/child spans or parallel branches. Use execution order, overlap, and the critical path to form hypotheses.

If an unexplained gap remains, document it as unexplained. Pick the next measurement to separate proxies, network, queues, or missing instrumentation instead of turning subtraction of two totals into a confirmed root cause.

## 15. Scenario: API returns 500 and trace shows downstream error

Suppose a lab HTTP run checking catalog receives 500. The test expects status 200 and fails. The exact request's trace shows `catalog-api` calling `inventory-api`, the inventory call erroring, and catalog returning 500 per its current error handling.

Record the chain of evidence:

```text
Selected run/attempt and location
  -> GET catalog endpoint, status 500
  -> catalog-api server span in corresponding trace
  -> failing inventory-api call span
  -> related logs/errors and timestamps if collection is configured
```

Use Trace View to inspect spans, service/resource, status, and timeline; views including flame graph and waterfall are described in [Trace View](https://docs.datadoghq.com/tracing/trace_explorer/trace_view/).

Do not stop at concluding "inventory is broken." Verify why the call failed: wrong endpoint, inter-service credentials, timeout, bad data, or internal bug. Server 500 at catalog is the final symptom, while the downstream error narrows the investigation path.

If logs correlate via trace context, open the exact request's logs. If logs lack correlation info, match using permitted fields and timestamps while noting limitations. Never assume logs exist solely because APM has spans.

Compare inventory and infrastructure metrics in the same window to test hypotheses such as pool or resource exhaustion. Coinciding high CPU alone does not prove it caused this request's failure.

## 16. Scenario: backend is fast yet the Browser step remains slow

Fabricated timeline of opening catalog:

```text
0 ms       Worker starts action to open catalog
100 ms     Catalog request is issued
500 ms     Catalog request completes
2,400 ms   Step meets measured completion condition
```

The catalog request's trace shows a server span around 220 ms. This evidence shows server processing for the linked request is small compared to the whole step, yet does not explain the remaining time.

Inspect other resources, JavaScript errors, asset downloads, pending requests, and related UI assertions/conditions. Another request may be the critical dependency, or frontend processing/rendering after data arrives may dominate.

Never optimize the API solely because it is the only trace currently open. Nor immediately blame the network by subtracting server duration from step duration. Those intervals do not share boundaries.

A meaningful experiment varies one factor in the lab while holding data, browser/device, location, and test config comparable, then re-measures. If optimizing the API by 100 ms leaves the step above two seconds, keep testing frontend or remaining-dependency hypotheses.

When using results to prioritize improvements, inspect multiple runs across the relevant cohort. One trace explains one execution; it does not automatically represent latency distributions for all users.

## 17. Linking, ingestion, and sampling are separate conditions

Trace context reaching the server does not prove spans were ingested. SDK/Agent/pipeline must transmit data, and sampling/ingestion controls can affect captured telemetry. See [Ingestion Mechanisms](https://docs.datadoghq.com/tracing/trace_pipeline/ingestion_mechanisms/).

Datadog documents Synthetic ingestion sources with dedicated ingestion reasons like `synthetics` and `synthetics-browser`. Check actual sources in usage/pipeline views when separating Synthetic from user traffic.

When traces are missing, separate these questions:

1. Did the request carry proper context from the integration mechanism?
2. Did the server tracer receive and continue that context?
3. Did spans leave the SDK/Agent over the right ingestion path?
4. Did the pipeline retain the telemetry needed for observation?
5. Are search scope, timeframe, and view permissions right?

Never crank sampling up across the entire service just because one test lacks traces. If the edge drops context or endpoints lack instrumentation, ingesting more traffic will not create missing links.

Conversely, looking solely at default sampling rates for regular traffic does not accurately describe Synthetic request handling. Check actual integration, SDK, and ingestion reasons rather than inferring from numbers belonging to another source.

## 18. Retention determines ability to investigate later

Integration docs describe 15-day retention for Synthetic traces via the **Synthetics Default retention filter**. See [Synthetics APM](https://docs.datadoghq.com/tracing/other_telemetry/synthetics/). Verify active filters, pipelines, and retention periods in your account before promising every run can always open historical traces.

Retention filters apply to ingested spans and are configured per account; see [Trace Retention](https://docs.datadoghq.com/tracing/trace_pipeline/trace_retention/). Filters cannot recover requests that never emitted spans or data never transmitted.

Keep these observed states distinct:

| Observed state | Verification direction |
| --- | --- |
| No link immediately after new run | Check support scope, context, and ingestion |
| Previously opened, later missing | Check retention, filters, and time window |
| Person A can open, Person B cannot | Check permissions and data scope; do not claim trace lost |
| Test result exists yet trace unavailable | Two data streams can have different retention lifecycles |

Hand over links to both results and traces alongside timestamps, service/version, and verified findings. An expired link in the future does not invalidate recorded facts about context propagation at runtime.

If a journey needs longer evidence retention or frequent late investigation, owners must define policies aligned with budgets. Changing retention is a data-management change, not an automatic fix for all missing traces.

## 19. Diagnose linking at the first point evidence disappears

| Symptom | Closest check | What not to rush into |
| --- | --- | --- |
| Test type has no supported HTTP request | Integration scope and actual protocol | Demanding server spans for a DNS test |
| Browser resource lacks link | URL integration settings, actual requests, and run config | Editing RUM config assuming Synthetic is fixed |
| Request sent without proper context | Integration mechanism, custom headers, and target selection | Hard-coding static trace IDs manually |
| Edge receives context, backend does not | Forwarding, proxy tracing, and trust boundaries | Raising sampling before finding the dropping hop |
| Server receives context yet trace splits | Extractors, formats, and continuation policies | Forcing all span IDs to match |
| Downstream splits from server trace | Client instrumentation and async context | Editing only browser allowlists |
| Spans never reach Datadog | SDK/Agent/pipeline and transmission paths | Widening time windows and ignoring ingestion |
| Trace exists yet missing from run | Result/attempt/request, permissions, and timestamps | Picking nearest trace by guesswork |
| Trace healthy and fast, test still fails | Assertions, fixtures, frontend, or other requests | Blaming every failure on the traced backend |

Before making edits, write down a hypothesis and what evidence confirms or refutes it. After lab changes, use a new run in the same cohort and re-verify the exact request.

For Browser tests, browser-path errors like blocked requests must be read from real browser results. Succeeding with an HTTP client outside the browser does not prove the browser path behaved as expected.

For private locations, execution location and telemetry paths are also factors. When the same test loses links at only one location, compare workers, networking, and related configs instead of changing application tracing everywhere at once.

## 20. Control data and costs of linking

Multiple locations, multiple browsers/devices, many requests per step, and retries all multiply backend executions and ingested spans. One browser run does not equal one trace or one span.

Monitor usage by service/env and ingestion reason. Datadog provides metrics such as `datadog.estimated_usage.apm.ingested_bytes` and `datadog.estimated_usage.apm.indexed_spans`; see [APM Usage Metrics](https://docs.datadoghq.com/tracing/trace_pipeline/metrics/). Test cadence and retention policies need clear owners, goals, and scopes.

Do not estimate strictly from test count or user-traffic sampling rates. Check actual requests, downstream fan-out, and Synthetic pipeline handling when expanding coverage. This article provides no pricing or billing formulas for specific accounts.

Linking does not require putting business secrets into span tags. Keep URLs, auth variables, body captures, and logs within permitted data boundaries. When inspecting context headers, do not simultaneously dump unrelated authorization headers or cookies.

Prefer synthetic data and read-only requests for labs. Internal links to results/traces are usually safer and more useful than full HAR files or screenshots carrying sensitive data; recipients still need proper permissions to evaluate evidence.

## 21. Lab practice from result to trace

These steps are for learners to run in an authorized environment. They have not been executed inside this article. You need an APM-instrumented backend, lab endpoint, reachable location, and permissions across both products.

1. **Pick an easily identifiable request.** Use a GET reading a synthetic fixture, one location, and few runs. Record service, env, version, and edge/backend path.
2. **Confirm backend tracing.** Verify instrumentation and span ingestion for the endpoint using known lab evidence. Do not assume a service name visible in APM covers every endpoint.
3. **Configure by test type.** HTTP API tests use supported integration; Browser tests require APM integration URLs in Synthetic Settings. Keep host/path scope narrow and respect config-management permissions.
4. **Trigger a controlled new run.** Record run, attempt, location, step/request, and expected assertions. Never send traffic to sample endpoints in this article.
5. **Open the corresponding trace.** Verify service/resource, timestamp, status, and downstream calls. Return to the result to confirm you are explaining the exact request.
6. **Compare timing boundaries.** Read Synthetic waterfalls/timings alongside server spans. Record what is explained and what still needs observation.
7. **Create a failure case in an isolated lab test.** You can flip an expected assertion to see a failed test while the backend still processes normally. If simulating backend latency/errors, use only prepared lab mechanisms.
8. **Conclude the experiment.** Tear down temporary configs/schedules as agreed, retain redacted evidence, and assign owners for follow-up changes.

If practicing multistep, open each HTTP step's separate trace rather than forcing shared IDs. If practicing Browser, record at least two resources from one step and explain why you picked one request to investigate.

Pass criteria include demonstrating the chain result → request → trace, distinguishing missing traces from requests never reaching servers, and stating conclusion boundaries. Never mark "verified end-to-end" merely because a Traces button appeared.

## 22. Synthetic–APM investigation handover template

```text
Context:
  Test, test type, and config version:
  Run/result, attempt/retry, and time window:
  Location, browser/device if relevant:
  Selected step and request/resource:

Contract and symptom:
  Expected assertion and actual result:
  Redacted method, endpoint, and status:
  Synthetic timing and measurement scope:

Linkage:
  Backend instrumentation and URL integration if needed:
  Edge/proxy path and verified context:
  Trace link/ID, service/resource, env, and backend version:
  Server/downstream spans and statuses:

Analysis:
  What the trace explained:
  Uninstrumented boundaries or gaps:
  Related logs/metrics and confidence level:
  Sampling/retention/permissions or observation limits:

Actions:
  Hypothesis, owner, and proposed change:
  How to re-verify with a new run:
  Data, usage, and teardown conditions for test configs:
```

Preserve the call's exact identity throughout investigation: pick the right Synthetic result, the right request, and only then inspect its trace. When context propagation, ingestion, and retention are understood, this link connects external contracts to concrete backend execution. Combine with frontend, logs, and infrastructure signals to select evidence-backed changes and re-measure within the same scope.
