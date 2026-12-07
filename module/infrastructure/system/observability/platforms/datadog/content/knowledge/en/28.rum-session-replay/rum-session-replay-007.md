# Linking Browser Requests with Backend Traces

When users report the cart screen is slow, API CPU graphs and page load timings each reveal only isolated fragments. Reaching the root cause requires picking the exact request the browser sent, opening the backend trace that handled it, and inspecting its spans, errors, and related resources.

This lesson belongs to the **RUM and Session Replay** chapter, focusing on Datadog Browser RUM and APM for HTTP requests made via Fetch or XMLHttpRequest. You will learn how trace context propagates, how to configure allowed targets, verify the link, and troubleshoot mismatches. Domains, services, versions, and numbers below are constructed examples. Code and hands-on steps belong strictly in authorized lab environments; no live production systems are modified.

## 1. Where the Two Data Streams Meet

Browser RUM describes the browser-side experience. APM describes server-side execution. Linking both signals lets you jump from an HTTP resource to its corresponding trace and back into frontend context. This capability is covered in [Datadog Monitoring Resource Performance](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/monitoring_resource_performance/).

```mermaid
flowchart LR
    UI[User interaction] --> BR[Browser with Browser RUM]
    BR -->|Resource and view context| RI[RUM intake]
    BR -->|HTTP with trace context| GW[Gateway or reverse proxy]
    GW --> API[cart-api with APM]
    API --> INV[inventory-api with APM]
    API -->|Spans| TI[APM intake]
    INV -->|Spans| TI
    RI --> DD[Linked inside Datadog]
    TI --> DD
```

The diagram separates telemetry paths from business API traffic. The API still processes the cart; the Browser SDK ships observability payloads separately. A successful API call does not prove RUM data reached Datadog, nor does seeing RUM prove the backend emitted spans.

For instance, a single screen might issue three resources: loading a product image, reading the cart, and fetching third-party recommendations. A cart investigation must pick the cart-read resource. A recommendation API trace near the same timestamp does not prove it caused the delay.

## 2. Distinguish Session, View, Resource, and Trace

RUM context spans multiple levels. Resources and sibling events attach to a view via `view.id`; `session.id` identifies the RUM session. Fetch/XHR resources carry attributes like HTTP method, URL, and status code. This model is detailed in [RUM Browser Data Collected](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/data_collected/).

| Identifier or concept | Answers | Keep distinct |
| --- | --- | --- |
| RUM session | Which observed journey do views belong to? | One session can hold many API calls |
| RUM view | In which screen context did the resource occur? | One view can have parallel resources |
| RUM resource | Which specific request execution is inspected? | The same URL may be called repeatedly |
| Trace ID | Which distributed execution do spans belong to? | Never substitute session ID for trace ID |
| Span ID and parent relationship | Which operation spawned the next? | Child span IDs differ from parent span IDs |
| Business operation ID | Which workflow may span multiple requests? | Does not replace distributed trace structure |

W3C Trace Context uses `traceparent` to carry trace ID, parent ID, and flags, while `tracestate` carries vendor-specific tracing state. Downstream hops create new spans and update parent context, so not all span IDs stay identical. See [W3C Trace Context Specification](https://www.w3.org/TR/trace-context/).

When inspecting screenshots or diagnostic logs, keep IDs intact as strings. Never coerce long IDs into JavaScript numbers for comparison, as unnecessary type conversions can corrupt the exact identifier.

## 3. Prerequisites for a Useful Link

Per [Connect RUM and Traces](https://docs.datadoghq.com/real_user_monitoring/correlate_with_other_telemetry/apm/?tab=browserrum), Browser RUM needs `service` declared, target URLs configured via `allowedTracingUrls`, and an instrumented HTTP backend accepting distributed tracing.

Before editing code, map out a concrete call path:

```text
Application: storefront-web
Environment: lab
View: cart
Request: GET https://api.example.test/v1/cart
Path: edge -> cart-api -> inventory-api
Observability data: lab RUM app and lab APM within defined Datadog scope
Owners: web team, edge team, cart team
```

Mapping clarifies who owns each checkpoint. Whoever manages RUM may not own gateway config; the API team needs to know whether traffic crosses an edge proxy before reaching the server.

Separately verify your account can view both the RUM app and APM service. If the lab app sends data to a different organization or site than where you search for traces, adjusting UI filters will never surface the link.

Complete evidence includes the RUM resource, the transmitted request, the matching server span, and a verifiable link. Seeing a button leading to APM without checking the trace contents can still point to the wrong call.

## 4. Name Frontend and Backend Services by Role

For example, frontend uses `service: storefront-web`, backend uses `service: cart-api`, and inventory uses `service: inventory-api`. Distinct names clarify ownership boundaries. Never merge every service under one name just to make them look connected.

Use `env` consistently to group matching environments while keeping `version` tied to each component's actual release. Web `web-lab-01` can call API `api-lab-03`; the two components do not need matching version strings.

When investigating post-deploy regressions, note both versions and rollout windows. Recording only the frontend version can hide a concurrent API change. Keeping only the URL can mix lab traffic with live traffic sharing the same path.

Service names orient and group data. Linking one resource to its exact trace still relies on request-level context propagation and that execution's spans.

## 5. Browser RUM Configuration for a Lab API

The following is an npm integration example for a lab app using a compatible Browser SDK. Assume the app's consent flow already allowed collection before initialization runs; initialize the SDK once. Replace placeholders with real lab settings and set `site` to match your Datadog organization (`datadoghq.com` illustrates US1).

```javascript
import { datadogRum } from '@datadog/browser-rum';

function isLabCartApi(rawUrl) {
  try {
    const target = new URL(rawUrl);
    return target.origin === 'https://api.example.test'
      && target.pathname.startsWith('/v1/');
  } catch {
    return false;
  }
}

// Run once after the lab app's consent decision.
datadogRum.init({
  applicationId: '<RUM_APPLICATION_ID_LAB>',
  clientToken: '<CLIENT_TOKEN_LAB>',
  site: 'datadoghq.com',
  service: 'storefront-web',
  env: 'lab',
  version: 'web-lab-01',
  sessionSampleRate: 100,
  sessionReplaySampleRate: 0,
  defaultPrivacyLevel: 'mask',
  trackResources: true,
  trackUserInteractions: true,
  trackLongTasks: true,
  propagateTraceBaggage: false,
  traceSampleRate: 100,
  traceContextInjection: 'sampled',
  allowedTracingUrls: [
    {
      match: isLabCartApi,
      propagatorTypes: ['tracecontext'],
    },
  ],
});
```

`allowedTracingUrls` accepts matchers and propagator configurations. `traceSampleRate`, `traceContextInjection`, and `propagateTraceBaggage` are dedicated tracing controls. Check types and options in [RumInitConfiguration API](https://datadoghq.dev/browser-sdk/interfaces/_datadog_browser-rum.RumInitConfiguration.html) for your installed version.

The snippet intentionally uses high sampling for short lab verification. For live traffic, choose sampling based on investigation goals and budget—never leave short-term test sampling active indefinitely.

Replay is disabled here because the goal is linking requests to traces. Whether RUM captures resources and traces does not depend on having Session Replay recordings.

## 6. Match URLs by Origin and API Scope

Strings in `allowedTracingUrls` match by URL prefix; regular expressions must be tightly anchored. Function matchers allow stricter checks. See rules in [Connect RUM and Traces](https://docs.datadoghq.com/real_user_monitoring/correlate_with_other_telemetry/apm/?tab=browserrum).

The example matcher checks `origin` first, then `pathname`. Consequently, inputs evaluate as follows:

| Example test URL | Match | Reason |
| --- | --- | --- |
| `https://api.example.test/v1/cart` | Yes | Exact origin and path prefix |
| `https://api.example.test/v1/items?limit=5` | Yes | Query string does not alter checked path |
| `https://api.example.test/admin` | No | Outside `/v1/` scope |
| `https://api.example.test.evil.test/v1/cart` | No | Host belongs to another origin |
| `https://third-party.example/v1/cart` | No | Third-party domain |
| `http://api.example.test/v1/cart` | No | Different scheme |
| `https://api.example.test:8443/v1/cart` | No | Different port |

These domain names are strictly illustrative, not endpoints to send traffic to. If your lab uses another port or origin, update the rule deliberately and test both positive and negative cases.

Never widen the matcher to all URLs simply because one request lacks a trace. Inspect the real URL in Network tools first, including host, path, and redirects. RUM intake URLs, image CDNs, and payment providers do not become your managed backends.

## 7. Both Sides Must Understand the Same Context Format

Because the example uses `tracecontext`, the backend must accept W3C Trace Context. If your stack uses Datadog propagation or another supported format, pick the format compatible across the path and SDK version rather than enabling every format indiscriminately. OpenTelemetry compatibility is covered in [Correlate RUM and Traces](https://docs.datadoghq.com/opentelemetry/correlate/rum_and_traces/).

On the service side, tracing must operate in both directions:

1. Extract incoming context before creating the server span.
2. Preserve active context across synchronous and asynchronous execution.
3. Inject context when making outbound HTTP calls to downstream services.
4. Emit spans through the configured APM ingestion pipeline.

Extraction and injection defaults vary across libraries. Datadog's [Trace Context Propagation](https://docs.datadoghq.com/tracing/trace_collection/trace_context_propagation/?tab=java) explains both directions and per-language tuning.

If `cart-api` extracts context properly while its HTTP client to `inventory-api` is uninstrumented, the first hop links while the downstream span breaks. Fix propagation between those two services; changing Browser RUM settings cannot repair a broken backend hop.

Never hand-craft headers from session IDs, reuse stale trace IDs across requests, or overwrite tracer-managed context. Let instrumentation and propagators maintain per-call causality.

## 8. Cross-Origin Calls Need CORS Matching Actual Headers

Suppose the frontend is `https://shop.example.test` and the API is `https://api.example.test`. They are distinct origins. Adding tracing headers can trigger CORS preflight checks. The browser validates methods and headers via an `OPTIONS` request whose response may be cached. See [MDN CORS Guide](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS).

The HTTP exchange below is constructed for a JSON POST using W3C Trace Context. Header lists must match actual requests; this is not a full server configuration.

```http
OPTIONS /v1/cart HTTP/1.1
Origin: https://shop.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,traceparent,tracestate
```

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://shop.example.test
Access-Control-Allow-Methods: POST, OPTIONS
Access-Control-Allow-Headers: content-type,traceparent,tracestate
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

The actual POST response also requires compatible CORS headers, such as matching `Access-Control-Allow-Origin`. With cross-origin credentials like cookies, configure credentials and explicit origins per security policy—never substitute wildcards for access control.

If you switch propagators or enable baggage, re-check actual `Access-Control-Request-Headers`. Allowing `traceparent` and `tracestate` does not automatically permit `x-datadog-*`, `b3`, or `baggage`.

`Access-Control-Allow-Headers` permits outbound request headers. `Access-Control-Expose-Headers` lets JavaScript read response headers. Changing expose headers will not fix requests blocked by preflight before leaving the browser.

## 9. Gateways, CDNs, and Reverse Proxies Are Observation Checkpoints

Build a checkpoint table for one identified lab request:

| Checkpoint | Evidence to compare | Next question |
| --- | --- | --- |
| Browser | Actual request headers post-preflight | Was trace context injected? |
| Edge ingress | Presence of tracing headers via approved tooling | Did the edge receive the right request? |
| Edge upstream forward | Forwarding policy or edge span context | Were headers preserved or context continued? |
| Server entry | Trace ID and parent relationship on server span | Did the tracer extract properly? |
| Backend HTTP client | Client span and downstream context | Does the next hop share the trace? |

An instrumented gateway can create its own span and forward updated context. A changing parent ID is normal there. Verify parent-child continuity rather than expecting every header byte to remain static across hops.

If an uninstrumented proxy strips headers, check its exact allowlist or forwarding policy. If a proxy intentionally restarts traces at a trust boundary, document that architectural decision and supported link mechanism—never disable security boundaries just to make a trace continuous.

Capture only the evidence needed for diagnostics. Never dump full request headers into shared logs, as they may carry credentials or unrelated business data.

## 10. Verify in Browser Network Tools First

Perform a controlled action after SDK initialization, such as opening a cart with fake items. In Developer Tools, locate the exact Fetch/XHR request by method, URL, and timestamp.

On the actual request, verify:

- Target matches the expected origin and path in your matcher.
- Trace context uses the selected format.
- If preflight occurred, the server permitted all actual headers.
- The request succeeded, failed CORS, aborted, or received a response.
- Redirects, caches, or Service Workers did not alter the expected path.

Datadog limits this trace linking to requests issued after SDK initialization; the initial HTML document and ultra-early requests are not guaranteed to link via this mechanism. See [Browser RUM–APM Limitations](https://docs.datadoghq.com/real_user_monitoring/correlate_with_other_telemetry/apm/?tab=browserrum).

Collecting an early resource and injecting context before the request leaves the browser are two separate steps. Seeing a resource in RUM does not prove the Browser SDK had initialized in time to inject tracing headers on that request.

Never rely solely on `curl` instead of browser testing. A passing CLI HTTP call does not prove browsers cleared CORS preflight or that the SDK instrumented the call on time.

## 11. Navigate from RUM Resource to APM and Back

In Datadog, open the matching RUM application, environment, and time window. Open the view containing the cart action and locate the API resource observed in Browser Network. Check its URL, method, status, and duration.

Datadog documentation notes querying `@_dd.trace_id:*` to find resources carrying trace references and navigating bidirectionally between RUM and APM. See [Correlate RUM and Traces](https://docs.datadoghq.com/opentelemetry/correlate/rum_and_traces/). UI section names vary slightly by product version; select the trace section of that specific resource.

```text
@type:resource @_dd.trace_id:*
```

This query is a starting point in RUM Explorer—add filters for application, env, host, or view. Having a trace reference does not guarantee the trace is still openable when investigating; verify inside APM.

Once the trace opens, confirm the server span matches the right service, endpoint, time window, and downstream chain. When jumping back to RUM, verify the resource corresponds to the original action, especially if the page polls or retries.

Share investigation links within team permissions alongside minimal context. A teammate opening a trace without knowing the web version or view cannot easily tell why a user interaction broke.

## 12. Sampling Operates in Multiple Layers with Different Goals

`sessionSampleRate` governs RUM session collection; `sessionReplaySampleRate` selects Replay within collected RUM sessions. Neither parameter replaces the other. See [Browser RUM Sampling Guide](https://docs.datadoghq.com/real_user_monitoring/guide/sampling-browser-plans/).

`traceSampleRate` controls tracing decisions from the browser. With `traceContextInjection: 'sampled'`, requests unsampled by the browser receive no browser sampling override, leaving the backend to apply its own policy. This does not guarantee every backend trace maps back to a RUM resource. See [RUM–APM Sampling Coordination](https://docs.datadoghq.com/real_user_monitoring/correlate_with_other_telemetry/apm/?tab=browserrum).

When a verification run lacks a trace, record actual settings on both browser and backend. Never assume propagation failed solely because one request was unsampled. Conversely, raising sampling cannot fix headers stripped by a proxy or a misconfigured tracer.

Do not multiply raw configured rates together to predict observed linked-request percentages. Sampling units vary across sessions and requests, and interactions per session differ. The [Browser SDK Upgrade Guide](https://docs.datadoghq.com/real_user_monitoring/guide/browser-sdk-upgrade/) notes deterministic session-level sampling changes in v7, so record SDK versions during analysis.

For small lab tests, high sampling removes one variable. In live traffic, measure actual cohort coverage rather than treating configured rates as guaranteed coverage.

## 13. Ingestion Differs from Retention and Trace Availability

Traces must pass through ingestion before retention filters can keep them. Retention filters act on ingested spans; no filter can restore an uninstrumented request or unsent span. See [Trace Retention](https://docs.datadoghq.com/tracing/trace_pipeline/trace_retention/).

A common situation is seeing a trace reference on a resource that no longer opens in the current search window. Separate four questions:

1. Did the trace reach Datadog when the request ran?
2. Is the trace still within active retention?
3. Are env, service, time range, and access permissions right?
4. Are you searching the matching dataset for that trace's retention status?

In the lab, inspect promptly after triggering the action and save evidence. Waiting too long makes distinguishing propagation bugs from retention expiration difficult.

Longer term, decide which endpoints or journeys merit retained traces, assigning owners and budgets. Expanding retention is a data-policy decision—not a blanket fix for broken links.

## 14. Resource Duration and Server Spans Measure Different Boundaries

Performance Resource Timing exposes browser fetch phases. Cross-origin assets withhold detailed timings without `Timing-Allow-Origin`. This visibility rule differs from request CORS and trace propagation. See [MDN PerformanceResourceTiming](https://developer.mozilla.org/en-US/docs/Web/API/PerformanceResourceTiming).

Suppose the browser resource takes 1,200 ms while `cart-api`'s server span takes 750 ms. The difference does not automatically equal "450 ms of network latency." Start and end boundaries can differ, alongside proxies, queueing, connections, response downloads, or uninstrumented segments.

Likewise, UI action completion can take longer than the resource due to JSON parsing, JavaScript execution, and rendering. Place all three layers side by side:

| Interval | Appropriate question |
| --- | --- |
| Frontend action or readiness | How long did the user wait for a usable result? |
| Browser HTTP resource | How did this data fetch perform? |
| Server and downstream spans | Where did the backend spend time? |

Do not sum every child span, since branches run in parallel and parent spans wrap children. Never subtract two totals and label the remainder a cause without boundary-level timing proof.

## 15. Scenario: Cart Button Waits Over Two Seconds

Suppose a lab session yields this constructed timeline:

```text
0 ms       User opens cart
120 ms     Frontend sends GET /v1/cart
1,520 ms   Resource finishes, total resource roughly 1,400 ms
2,250 ms   UI displays complete cart
```

The linked trace shows a server span around 1,100 ms, containing an inventory call of roughly 900 ms with smaller sibling spans. This reveals two independent investigation tracks:

- On the selected request, the backend spent most of its server time in an inventory call.
- After the resource finished, the frontend spent additional time before rendering a usable result.

Do not collapse this into "inventory caused all 2,250 ms." Inspect the inventory span, correlated logs if available, and infrastructure metrics in the same window. On the frontend, inspect long tasks, data processing, and rendering.

Experiments can separate optimizing the inventory call from optimizing cart rendering, each testing its own hypothesis. Re-measure under identical interactions, fake data, devices, and load to verify which change actually helps.

One trace explains one execution. Before rolling out broadly, check distributions and sample counts across the affected cohort.

## 16. Retries, Polling, and Caching Complicate Correlation

Suppose the frontend calls `GET /v1/cart`, times out, and retries. That can yield two resources and two backend executions. Matching path, session, and close timestamps are not enough to assume one request.

When picking a resource, log attempt order, timestamp, status, and visible user outcome. If the browser cancels the first request, the server may still keep running depending on architecture and cancellation support; never infer server lifecycle solely from browser cancellation.

Polling emits technically valid requests unrelated to the specific user action under investigation. Identify which call supplied the action's data rather than grabbing the first trace in the window.

If a browser or CDN serves a cached response without hitting origin, missing origin traces match real execution. Verify caches and edge layers before cranking up sampling or blaming the SDK.

If a Service Worker intercepts requests, note where handling occurs and which runtime issues the downstream fetch. Do not assume intercepted fetches behave identically to direct page HTTP calls.

## 17. Frontend Failures Without Server Errors, and Vice Versa

An HTTP 200 resource confirms only transport status. The app can still fail to parse payloads, trip over schema mismatches, or throw rendering errors afterward. Inspect frontend errors and app logic without shipping entire response bodies in telemetry.

Conversely, a failing downstream span may be handled by a backend fallback. Users still see a working screen, though quality or latency shifts. Read the request execution flow rather than equating every error span with a user-visible failure.

CORS or connection errors can block the browser from reading a response even though the server processed the request. Network evidence and server logs distinguish that from requests blocked before leaving the browser.

In conclusions, separate four states: user action, browser request, backend result, and displayed UI. Combine them into a causal chain only after verifying links.

## 18. Diagnose at the First Point Where Evidence Disappears

| Symptom | Nearest check | Evidence-driven action |
| --- | --- | --- |
| No RUM session or resource | SDK, consent, sampling, intake, and filters | Restore RUM ingestion first |
| Resource exists without tracing headers | Init timing, URL matcher, propagator, and sampling | Test on a fresh post-init request |
| Preflight fails | Actual methods and headers, OPTIONS response | Fix CORS for exact origin and request needs |
| Browser sends context, server misses it | Edge/proxy path and forwarding rules | Isolate the hop dropping headers |
| Server gets context yet starts new trace | Extractor, format, and continuation rules | Verify runtime tracer settings |
| Server span exists yet downstream breaks | HTTP client instrumentation and async context | Fix the broken backend hop |
| Trace reference exists yet trace won't open | Age, retention, permissions, and data tier | Distinguish linking from storage/retrieval |
| Trace opens yet matches wrong request | Retries, polling, redirects, and time window | Re-select resource using exact identifiers |
| Backend fast yet user still waits | Resource timing, long tasks, and readiness | Investigate work outside the server span |

Datadog lists ad blockers, network restrictions, CSP, and init order among reasons Browser RUM data goes missing. See [Troubleshooting Browser SDK Issues](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/troubleshooting/). When a browser cannot emit RUM, adjusting backend extractors will not materialize missing sessions.

This table structures investigations—not a checklist of changes to apply simultaneously. Test one hypothesis, gather confirming or refuting evidence, and re-verify.

## 19. Keep Context Within Trust Boundaries

Trace context arrives from clients and can be forged or modified outside normal app flows. Never use a trace ID, sampled flag, or baggage entry for authentication, authorization, or business decisions. Security guidance appears in [W3C Trace Context Security Considerations](https://www.w3.org/TR/trace-context/#security-considerations).

Browser SDK v7 enables `propagateTraceBaggage` by default; this affects passing user/account context and can alter CORS preflight headers. The lesson snippet sets `false` explicitly because identity propagation is unneeded there. See [Browser SDK Upgrade Guide](https://docs.datadoghq.com/real_user_monitoring/guide/browser-sdk-upgrade/).

Never inject emails, access tokens, card numbers, or sensitive business IDs into custom trace headers. Avoid putting secrets in URL query parameters in app design; Replay masking does not sanitize every URL, error, or log field.

When sharing evidence, prefer internal links and redacted attributes. If inspecting headers, view only needed fields in authorized environments—never distribute full HAR captures holding cookies or authorization tokens.

## 20. Measure Correlation Coverage and Cost with Clear Denominators

A self-defined operational metric for a cohort could be:

```text
Trace reference coverage in RUM cohort
  = eligible HTTP resources with trace reference
    / eligible HTTP resources observed in RUM
```

Define "eligible" explicitly: right application, env, first-party API, request type, time window, and config version. This describes observed RUM resources, not every HTTP request from all visitors.

Track separately what share of references open into traces under chosen permissions and windows. That reflects ingestion and retention rather than propagation. Blending both hides whether propagation broke or traces expired.

When tuning sampling or upgrading SDKs, monitor ingested bytes and indexed spans by service, env, and ingestion reason. Datadog provides usage metrics like `datadog.estimated_usage.apm.ingested_bytes` and `datadog.estimated_usage.apm.indexed_spans`; see [APM Usage Metrics](https://docs.datadoghq.com/tracing/trace_pipeline/metrics/).

One session generates multiple requests and each request emits multiple spans. Never forecast APM costs solely from RUM session counts. Define an owner, test window, usage metrics, and rollback triggers before raising collection on high traffic.

## 21. Hands-On: Connecting a Lab Request to the Backend

This exercise is a guide for learners to run in a lab, not pre-executed results. You need a team-managed frontend and API with synthetic data, a compatible Browser SDK, active APM, and permissions to view related telemetry.

1. **Pick one call path.** Note view, method, URL, backend service, and proxy hops. Pick a post-init request and avoid real payment actions.
2. **Keep scope narrow.** Enable tracing for just the lab origin/path, pick one propagator the backend supports, verify consent, and keep request volume small.
3. **Verify in browser.** Trigger one action and inspect the real request, tracing headers, and preflight if any. Never verify solely with a non-browser HTTP client.
4. **Verify in RUM.** Open the right application, env, and window, locate the resource, and confirm its trace reference.
5. **Verify in APM.** Open the trace, verify server span, service, endpoint, parent link, and downstream spans, then navigate back to the exact original resource.
6. **Introduce controlled slowness.** Use a lab-prepared slowdown mechanism such as an artificial delay on a test endpoint; avoid generating load or altering shared services.
7. **Compare boundaries.** Compare resource timing, server span duration, and UI readiness timing. Record what is known and what remains uninstrumented.
8. **Revert test settings.** Restore agreed lab sampling and slowdown flags while saving redacted findings.

You can add a negative test using a lab URL outside the matcher to verify expected exclusion. Never break CORS or turn off tracers on shared environments to stage failures.

Success means explaining a single request's path end-to-end with paired evidence from RUM and APM. A lone flame graph or header screenshot does not complete the chain.

## 22. RUM–APM Correlation Investigation Handover Template

```text
Scope:
  RUM application, site/organization, and env:
  Frontend and backend service/version:
  View, time window, browser type:

Selected request:
  Method and redacted URL:
  Attempt number, status, and resource duration:
  Proxy/CDN/Service Worker path if applicable:

Correlation chain:
  SDK init timing and active URL matcher:
  Propagator and required header evidence:
  RUM resource, trace reference, and server span:
  Verified downstream links or hop losing context:

Analysis:
  User-visible outcome:
  Resource, server, and readiness boundaries:
  Sampling, retention, or visibility limits:
  Hypothesis, evidence, and open unknowns:

Actions:
  Proposed change and owner:
  Verification method, rollout scope, and rollback:
  Impact on telemetry volume and budget:
```

Correlating browser requests with backend traces pays off when engineers preserve individual request identity across boundaries. Picking the right resource, propagating compatible context, inspecting each hop, and accounting for sampling and retention turns user symptoms into backend proof. Combine traces with frontend timings, logs, and infrastructure signals to choose verifiable fixes scoped to the actual fault.
