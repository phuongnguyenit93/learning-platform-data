# Browser error metrics in web application monitoring

Browser error metrics are aggregate indicators of errors encountered by users in the browser when loading pages, running JavaScript, calling APIs, or fetching resources. These metrics tell operations teams which routes experience errors, across which browser cohorts, after which release versions, and how many user journeys are impacted.

An API server may return `200 OK` while the UI remains broken due to a JavaScript exception, CSP blocking a script, CORS preventing code from reading the response, or critical assets failing to load. Conversely, a `404` response might be normal behavior for an optional feature. Therefore, events must be classified and denominators clearly defined before using browser error metrics as operational signals.

In browser application security, metrics also detect unexpected shifts after deploying CSP, Trusted Types, cookie policies, CORS, HSTS, or authentication flow changes. Monitoring data must be detailed enough for investigation without becoming a repository for tokens, cookies, form contents, or personal data.

After this lesson, you will be able to:

- Classify JavaScript errors, promise rejections, HTTP errors, request failures, and resource load failures.
- Define numerators, denominators, and measurement units for each browser metric.
- Collect Real User Monitoring (RUM) from browsers with minimal data.
- Design dashboards segmented by route, browser, release, and impact severity.
- Establish SLIs/SLOs, alert thresholds, and severity-based investigation workflows.
- Control sampling, cardinality, access permissions, and telemetry retention.

## 1. What do browser error metrics measure?

Browser error metrics reflect real client-side outcomes. They complement server logs and metrics by observing what the browser sees: whether JavaScript ran, whether requests completed, whether responses were readable, and whether required assets loaded successfully.

Primary signal categories:

| Category | Example | Observation source |
|---|---|---|
| JavaScript runtime error | Unhandled exception in script | `window` `error` event |
| Promise rejection | Rejected promise without an appropriate handler | `unhandledrejection` event |
| HTTP response error | API returns `4xx` or `5xx` | Fetch/XHR client; Network diagnostics assist investigation |
| Request failure | DNS, TLS, CORS, offline, connection reset, or browser error | Fetch/XHR rejection and browser diagnostics |
| Request cancellation | Navigation or newer action cancels prior request | `AbortController`, app code, and fetch wrappers |
| Resource load failure | Script, stylesheet, font, image, or frame fails to load | Capturing `error` event and resource checks |
| Policy violation | CSP, Trusted Types, or content policies deny an action | Browser Console and Reporting API |
| User-visible failure | User cannot complete a key workflow | Business events or clearly defined UI flows |

Do not sum all categories into a single number and call it "browser error rate." A request canceled when a user navigates away has a different meaning than a payment API returning `500`, and a CSP report may reflect an intentionally blocked violation rather than a server bug.

### 1.1. Distinguishing browser errors from server errors

Common scenarios:

- API returns `500`: the server or gateway returned an error response. This is an HTTP error.
- `fetch()` rejects: could be a network error, CORS error, or aborted request. JavaScript cannot reliably distinguish every cause from the generic exception alone.
- API returns `200`, but `response.json()` throws: the request succeeded at the HTTP layer, yet the response did not match the JSON format expected by the app.
- Script blocked by CSP: the browser refused to execute the resource per policy; the server may still have returned `200` for the script file.
- Analytics image fails to load after the user leaves the page: likely a canceled request with no impact on the primary experience.

Metrics should capture the observation layer and event type. When a request ID or trace ID is available, correlate it with server logs; never assume the absence of server logs means the browser failed to send a request, as proxies or gateways may handle requests before the application.

### 1.2. Real User Monitoring and synthetic monitoring

**Real User Monitoring (RUM)** collects data from real browser sessions. It reflects actual browsers, devices, networks, locations, and usage flows, though it is subject to sampling, consent, ad blockers, and telemetry delivery reliability.

**Synthetic monitoring** actively runs scripted checks from predefined environments. It catches outages early and reproduces key flows deterministically, yet does not represent every user device or network condition.

Combine both where appropriate: synthetic probes verify availability of critical paths, while RUM reveals real-world impact across user cohorts. Never treat a passing probe from one network region as proof that all browser traffic is healthy.

## 2. Defining metrics and denominators

A metric can mislead if numerator and denominator scopes diverge. Before implementing, document which events are counted, whether the unit is request or page view, how cancellations are excluded, and how deduplication works.

### 2.1. Core metric set

| Metric | Suggested formula | Meaning |
|---|---|---|
| `browser_js_error_rate` | Page views with at least one uncaught JS error / total page views × 1,000 | Rate of page views encountering JavaScript errors |
| `browser_unhandled_rejection_rate` | Page views with unhandled rejection / total page views × 1,000 | Prevalence of unhandled Promise errors |
| `browser_api_http_5xx_rate` | `5xx` API responses / total eligible API responses × 100% | Rate of server/gateway error responses |
| `browser_api_http_4xx_rate` | `4xx` API responses / total eligible API responses × 100% | Tracks validation, auth, permissions, rate limits, and routing |
| `browser_request_failure_rate` | Non-canceled failed requests / attempted requests × 100% | Rate of requests yielding no usable response |
| `browser_resource_failure_rate` | Critical resource load failures / critical resource load attempts × 100% | Rate of critical assets failing to load |
| `browser_action_failure_rate` | Failed business actions / started business actions × 100% | Direct impact on user tasks |
| `browser_error_affected_session_rate` | Sessions with at least one error in category / total eligible sessions × 100% | Percentage of user sessions impacted |

Example: out of 10,000 page views, 120 encounter at least one uncaught JavaScript error. Then:

\[
\text{browser\_js\_error\_rate}
= \frac{120}{10.000}\times 1.000
= 12 \text{ error page views / 1,000 page views}
\]

If 40 API requests return `5xx` out of 2,000 API responses, the HTTP 5xx rate is 2%. Do not divide 40 by page views if the goal is measuring request failure rate; the two metrics answer different questions.

### 2.2. Choosing measurement units

Common units:

- **Per request:** suits APIs and resource loads. A single page view can issue many requests.
- **Per page view:** suits measuring the share of page loads impacted.
- **Per session:** suits estimating the share of users encountering errors during a session.
- **Per business action:** suits login, profile saves, checkout, or form submissions.

Do not conflate event counts with user counts. An error repeating 100 times in a render loop emits 100 events while affecting only one page view. Dashboards should present both raw event counts and deduplicated impacted units.

### 2.3. Defining error inclusion rules

Before computing metrics, specify:

1. Which routes or APIs are in scope.
2. Which status codes constitute errors under the endpoint contract.
3. Whether `401`, `403`, or `404` are errors or expected business outcomes.
4. Whether cancellations from navigation or newer actions are excluded from request failure rates.
5. Whether timeouts are tracked separately or folded into request failures.
6. Whether retries count as one attempt or one logical operation.
7. Whether repeated errors in the same page view count once for affected-page-view metrics or multiple times for event metrics.

For example, a `404` on an optional search endpoint may be valid, whereas a `404` on a JavaScript bundle referenced by HTML usually indicates a deployment bug. Metrics must account for request types and contracts.

### 2.4. Recording page view and session denominators

In multi-page apps, a page view corresponds to each document load. In SPAs, emit a page view event after the router completes navigation to a new route; do not count every component render as a page view.

For deduplication, generate a random `page_view_id` per navigation and attach it to events within that page view. This is a short-lived technical correlation ID, not a user ID; never use it as a metric label or reuse it to track users across sessions. Session denominators require clear inactivity timeouts and consent policies.

If sampling page views, sample upfront before recording both the page view denominator and associated error events. Sampling only errors against unsampled traffic—or vice versa—skews calculated rates.

## 3. Classifying errors before ingesting into metrics

A stable taxonomy prevents dashboards from shifting semantics across releases.

| Classification code | Condition | Count in request failure? |
|---|---|---|
| `http_5xx` | Response status 500 to 599 | Yes |
| `http_4xx_unexpected` | `4xx` outside contractually permitted outcomes | Depends on endpoint |
| `network_or_policy_failure` | Fetch/XHR rejected excluding cancellations | Yes, noting root cause is undistinguished |
| `timeout` | Client aborted request due to deadline expiration | Tracked in timeout metric; optionally request failure per SLI |
| `cancelled` | User, navigation, or UI flow intentionally aborted | Typically excluded from failure rate |
| `parse_or_schema_error` | Response received but failed parsing or validation | Count in application error metric |
| `resource_load_failure` | Critical resource failed to load | Depends on resource criticality |
| `js_uncaught` | Unhandled exception | Count in JS error metric |
| `unhandled_rejection` | Promise rejection lacking handler | Track separately; avoid double-counting with JS errors |
| `policy_violation` | Browser CSP/Trusted Types or content policy reported violation | Track separately and distinguish blocked vs. report-only |

### 3.1. `fetch()` and HTTP statuses

`fetch()` does not reject merely because the server returns `404`, `429`, or `500`. Applications must inspect `response.status` or `response.ok` to classify HTTP errors. Rejected promises generally indicate failures preventing response delivery to JavaScript, such as network failures, CORS blocks, or aborts.

```javascript
const response = await fetch("/api/profile");

if (!response.ok) {
  // This is an HTTP response error, not a fetch rejection.
  recordHttpStatus(response.status);
}
```

With XHR or HTTP client libraries, verify callback/interceptor contracts since libraries may automatically convert non-2xx statuses into exceptions.

### 3.2. Cancellations are not always errors

Autocomplete widgets frequently abort stale search requests as users type new characters. SPAs may also abort pending requests during route transitions. These cancellations are typically normal behavior.

Counting every `AbortError` as a request failure inflates failure metrics when users interact quickly, even while backend and UI operate properly. Distinguish intentional cancellations, client-imposed deadlines, and unexplained aborts.

### 3.3. Masked CORS and network errors

JavaScript rarely receives granular details distinguishing CORS blocks from connection errors. Both may surface simply as `TypeError: Failed to fetch`. Label them `network_or_policy_failure` on the client, then leverage browser Console, CSP/CORS reports, RUM context, and server logs for deeper investigation.

Never claim client metrics accurately measure "CORS error rate" if instrumentation only observes generic Promise rejections. Measuring CORS specifically requires supplementary browser or server-side policy telemetry.

## 4. Collecting RUM data in the browser

RUM should emit classified events alongside a bounded context. Never send raw Error objects, request bodies, full URLs, or cookies to telemetry endpoints.

### 4.1. Tracking JavaScript errors

`window` fires `error` events for certain script failures. Listeners in the capture phase also observe asset load failures for scripts, stylesheets, or images. These two share an event name yet have distinct event structures.

To keep cardinality bounded, map error names to an allowlisted enum before sending:

```javascript
const knownErrorClasses = new Set([
  "Error", "TypeError", "ReferenceError", "RangeError",
  "SyntaxError", "URIError", "EvalError", "AbortError",
  "NetworkError", "SecurityError", "NonErrorRejection"
]);

function normalizeErrorClass(value) {
  return knownErrorClasses.has(value) ? value : "OtherError";
}
```

```javascript
window.addEventListener("error", event => {
  if (event instanceof ErrorEvent) {
    emitBrowserMetric("js_uncaught", {
      errorClass: normalizeErrorClass(event.error?.name || "Error"),
      route: window.APP_ROUTE_TEMPLATE || "unknown"
    });
    return;
  }

  const target = event.target;
  const tagName = target instanceof Element
    ? target.tagName.toLowerCase()
    : "unknown";

  emitBrowserMetric("resource_load_failure", {
    resourceType: tagName,
    route: window.APP_ROUTE_TEMPLATE || "unknown"
  });
}, true);
```

`APP_ROUTE_TEMPLATE` is the router-provided template, such as `/orders/:orderId`; avoid using actual `pathname` if it could contain emails, account IDs, or sensitive data. The example logs only resource type and error class; no messages, stacks, or full URLs are transmitted.

For cross-origin scripts lacking proper sharing headers, browsers may expose only a generic `Script error.` without stack traces. Never bypass this restriction by harvesting sensitive content; enable CORS and `crossorigin` attributes on scripts only when the asset host is trusted and detailed diagnostics are genuinely required.

### 4.2. Tracking unhandled promise rejections

```javascript
window.addEventListener("unhandledrejection", event => {
  const reason = event.reason;
  const errorClass = normalizeErrorClass(
    reason && typeof reason === "object" && reason.name
      ? String(reason.name)
      : "NonErrorRejection"
  );

  emitBrowserMetric("unhandled_rejection", {
    errorClass,
    route: window.APP_ROUTE_TEMPLATE || "unknown"
  });
});
```

Do not call `event.preventDefault()` by default solely to suppress Console messages; doing so hides valuable application debugging signals. Cross-origin rejections may have details restricted by browsers for security. Consequently, metrics cannot guarantee observing every promise rejection.

### 4.3. Measuring HTTP statuses and request failures

Instrument shared API clients so each request carries a stable operation name. Operation names like `profile.read` or `orders.list` maintain lower cardinality than arbitrary URLs.

```javascript
async function measuredFetch(operation, input, init = {}) {
  const startedAt = performance.now();

  try {
    const response = await fetch(input, init);
    const responseHeadersMs = Math.round(performance.now() - startedAt);

    if (!response.ok) {
      emitBrowserMetric("api_http_error", {
        operation,
        status: response.status,
        responseHeadersMs
      });
    } else {
      emitBrowserMetric("api_request_success", {
        operation,
        status: response.status,
        responseHeadersMs
      });
    }

    return response;
  } catch (error) {
    const cancelled = error?.name === "AbortError";
    emitBrowserMetric(cancelled ? "api_request_cancelled" : "api_request_failed", {
      operation,
      errorClass: cancelled ? "AbortError" : "FetchRejected",
      elapsedUntilFailureMs: Math.round(performance.now() - startedAt)
    });
    throw error;
  }
}
```

This example returns the response to the caller for parsing and handling. If JSON parsing fails in the caller, emit a dedicated `api_response_parse_error` metric at that layer. Do not equate a `200` status with business success if the body violates schema or the workflow fails.

`fetch()` resolves as soon as response headers arrive, before reading the full body. Thus, `responseHeadersMs` does not represent full body download time or business action completion; measure body consumption separately if needed.

Never embed arbitrary URLs in metrics. Use allowlisted operation names or access-controlled logs/traces when investigating specific endpoints. Track `cancelled` separately for abortable requests; include them in SLIs only if service definitions treat those cancellations as real user failures.

### 4.4. Sending metrics safely

Telemetry emitters can use `navigator.sendBeacon()` to reduce event loss during page unloads. Endpoints should be same-origin or enforce strict CORS policies.

```javascript
function emitBrowserMetric(name, fields = {}) {
  const payload = {
    name,
    timestamp: new Date().toISOString(),
    release: window.APP_RELEASE || "unknown",
    route: window.APP_ROUTE_TEMPLATE || "unknown",
    fields
  };

  const body = new Blob([JSON.stringify(payload)], {
    type: "application/json"
  });

  const queued = navigator.sendBeacon?.("/rum/browser-events", body);
  if (queued) return;

  // Fallback bypasses the instrumented API client to avoid telemetry loops.
  fetch("/rum/browser-events", {
    method: "POST",
    body,
    credentials: "same-origin",
    keepalive: true
  }).catch(() => {
    // Do not emit secondary error events when the telemetry endpoint itself fails.
  });
}
```

`sendBeacon()` returns whether the browser queued the payload for transmission; it does not guarantee server receipt or storage. Telemetry endpoints require appropriate validation, rate limiting, payload size caps, schema validation, and stripping of non-allowlisted fields. When telemetry delivery fails, ensure errors do not trigger recursive telemetry loops.

Client timestamps can skew due to device clocks. Use server ingestion time as the canonical axis for time-series aggregation; retain client timestamps only for ordering events within a session while accounting for clock skew.

## 5. Resource Timing and asset performance

The Resource Timing API exposes load durations for scripts, stylesheets, images, and fetch/XHR calls. `PerformanceObserver` can collect entries without continuously polling the full performance buffer.

```javascript
const observer = new PerformanceObserver(list => {
  for (const entry of list.getEntries()) {
    if (entry.entryType !== "resource") continue;

    emitBrowserMetric("resource_timing", {
      resourceType: entry.initiatorType,
      durationMs: Math.round(entry.duration),
      transferBytes: entry.transferSize || 0
    });
  }
});

observer.observe({ type: "resource", buffered: true });
```

This is a minimal example; production setups require filtering to critical resources, sampling, and capping event counts. Never transmit `entry.name` verbatim if URLs may contain sensitive queries or user identifiers.

Limitations:

- Detailed cross-origin timing may be restricted unless responses include an appropriate `Timing-Allow-Origin` header.
- A `transferSize` of `0` does not necessarily mean zero payload; the asset may have been served from cache or timing details restricted.
- Resource Timing does not replace error events or fetch instrumentation; some failed loads produce no usable timing entry.
- Never substitute client `duration` for server API latency; browser timing includes DNS, TLS, queuing, and network transit.

To measure overall UX, also track Core Web Vitals such as LCP, INP, and CLS. These are performance/UX metrics rather than browser error metrics; display them separately and correlate them with error rates.

## 6. Context dimensions for metrics

Metrics are actionable when operators know where errors occurred and under which conditions. Choose investigative dimensions while bounding cardinality.

| Dimension | Example | Notes |
|---|---|---|
| `environment` | production, staging | Never mix staging and production data |
| `release` | build version or commit tag | Enables pre/post-deployment comparison |
| `route_template` | `/login`, `/orders/:id` | Never send URLs containing live IDs or queries |
| `browser_family` | Chrome, Firefox, Safari, Edge | Group versions by major release if needed |
| `os_family` | Windows, macOS, Android, iOS | Full user-agent strings unnecessary for baseline metrics |
| `device_class` | desktop, mobile, tablet | Avoid granular device fingerprinting |
| `api_operation` | `profile.read`, `orders.list` | Use strictly predefined operation names |
| `error_category` | `http_5xx`, `js_uncaught`, `timeout` | Use stable enums |
| `region` | broad geographic region | Do not store exact coordinates unnecessarily |
| `connection_type` | effective type or online/offline bucket | May be absent or inaccurate on certain browsers |

Never use the following as metric labels:

- User IDs, emails, phone numbers, or account IDs.
- Full URLs, query strings, fragments, or routes containing identifiers.
- Custom error message text, raw stack traces, or unbounded request IDs.
- Tokens, cookies, session IDs, form values, or response bodies.
- Full IP addresses or identifying device attributes without explicit need.

High-cardinality metric labels inflate storage costs and degrade dashboard readability. Use access-controlled logs or traces for per-event detail; keep metrics limited to stable grouping dimensions.

## 7. Deduplication and error fingerprinting

A single exception may fire repeatedly due to render loops, retries, or shared components across routes. Distinguish raw occurrence counts from unique errors and affected page views/sessions.

A fingerprint can be built from normalized, low-sensitivity fields:

- Error class (`TypeError`, `ReferenceError`, `SyntaxError`, or application code).
- Operation or component name.
- Route template.
- Release version.
- An application-defined internal error code.

Never use full stack traces or error messages as metric labels. When finer fingerprints are needed, hash stack traces after stripping URLs, queries, lines with sensitive data, and variable tokens; store hashes in bounded logs/events, never as unbounded labels in time-series metrics.

Compute distinct aggregations:

- `error_events`: raw event total.
- `unique_error_fingerprints`: distinct fingerprints in the window.
- `affected_page_views`: page views experiencing at least one error.
- `affected_sessions`: sessions experiencing at least one error.

Looking solely at event counts lets one noisy loop overshadow new bugs impacting far more users. Looking solely at unique fingerprints can understate rare yet severe failures. Monitor both frequency and blast radius.

## 8. Privacy, consent, and telemetry protection

RUM can capture data tied to user activity. Apply data minimization directly on the client rather than relying solely on downstream pipeline filtering.

### 8.1. Data to exclude

- Cookies, `Authorization` headers, access tokens, refresh tokens, or API keys.
- Passwords, OTP codes, form inputs, and payment details.
- Query strings with signatures, reset tokens, or personal data.
- Raw response bodies or request bodies.
- Stack traces containing internal paths or user data unless sanitized.

When logging form errors, send only the form/operation name and predefined validation codes. Never transmit user-entered field values.

### 8.2. Consent and user preferences

Determine which telemetry is strictly operationally necessary versus requiring consent under applicable policies, regulations, and organizational standards. Honor opt-outs, respect DNT/GPC signals where required by product policy, and never attempt to bypass ad blockers or browser privacy protections.

When RUM cannot be transmitted due to consent or network policies, metrics must record coverage/sampling context to avoid falsely concluding there are zero errors. Never treat absent events as proof of zero incidents.

### 8.3. Securing the telemetry endpoint

- Accept only defined schemas and event names.
- Enforce payload size caps and submission rate limits.
- Reject non-allowlisted fields and normalize values.
- Protect endpoints with HTTPS, appropriate authentication, and rate limiting.
- Check `Origin`/Fetch Metadata and guard against spoofed or noisy telemetry; CORS alone does not block all cross-site requests from reaching endpoints.
- Restrict access to dashboards and raw events.
- Define retention and deletion workflows per data policy.
- Monitor telemetry pipeline errors separately to distinguish data loss from error-free applications.

Telemetry endpoints must not serve as open APIs accepting arbitrary payloads from any site. If cross-origin requests are accepted, restrict CORS via allowlists and evaluate CSRF/abuse risks per architecture.

## 9. Browser error dashboards

An operational dashboard should answer three questions: are errors rising, who/which flows are impacted, and what changes correlate?

Suggested panels:

| Panel | Content | Purpose |
|---|---|---|
| Error rate over time | JS errors, API failures, resource failures over time | Spot spikes and trends |
| Affected page views | Page views/sessions with errors | Measure blast radius |
| Top error fingerprints | Fingerprint, event count, affected sessions | Surface top error groups |
| Error by route | Route template and error category | Pinpoint impacted user flows |
| Error by release | Release version and error rate | Catch post-deploy regressions |
| Browser/device breakdown | Browser family, OS, device class | Detect compatibility regressions |
| API operation status | 4xx/5xx, timeouts, and request failures | Separate backend from client errors |
| Telemetry coverage | Sessions with RUM, sampling rate, dropped events | Assess data trustworthiness |

Always display volume alongside rates. A 50% error rate across two requests is not necessarily worse than a 2% error rate across a million requests; conversely, low-volume checkout routes may still warrant top priority due to business impact.

### 9.1. Release comparisons

When rolling out a new version, compare the current release's error rate against the prior release over equivalent time windows, routes, and browser cohorts. Check:

- Did traffic mix shift?
- Did sampling rates change?
- Were browser support targets or feature flags altered?
- Did errors begin precisely at deployment time?
- Are only specific browsers/versions impacted or all users?

A release may coincide with an ISP outage or a popular browser extension update. Use release markers and correlate with server metrics to test hypotheses.

## 10. SLIs, SLOs, and alert thresholds

An SLI (Service Level Indicator) measures service quality. An SLO (Service Level Objective) sets the target for an SLI over a time window. Browser error metrics can serve as SLIs once user scope and protected behaviors are clearly defined.

Example page-view SLI:

\[
\text{Good page-view rate}
= \frac{\text{Page views without critical errors}}{\text{Eligible page views}}\times 100\%
\]

Example API-request SLI:

\[
\text{Successful API rate}
= \frac{\text{Requests with contractually valid responses}}{\text{Eligible requests}}
\times 100\%
\]

Do not apply a single SLO across all routes. Login, payment, or data-saving flows require stricter targets than static content pages. Definitions of "good" must encompass status codes, response schemas, and required business conditions.

### 10.1. Designing alerts

Alerts should combine:

- Error rate exceeding baseline or SLO threshold.
- Minimum request/page-view floor to prevent low-volume alert noise.
- Sustained duration to filter out brief transient spikes.
- Count of affected sessions or failed business actions.
- Severity of the route and error category.
- Recent releases or configuration changes near onset.

Illustrative initial thresholds for a hypothetical service:

| Condition | Action |
|---|---|
| JS error rate doubles baseline for 10 minutes with sufficient page views | Alert frontend team |
| API 5xx exceeds SLO burn threshold across multiple windows | Alert backend/on-call team |
| Sudden spike in login action failures | High priority as users are locked out |
| Sharp rise in resource failures on one browser version | Check compatibility and rollout |
| Unusual drop in telemetry ingestion | Alert on monitoring data quality |

Actual numbers must be tuned to traffic levels, volatility, and product criticality. Never alert on a single exception; prioritize rates, volumes, and user impact.

### 10.2. Error budgets

If an SLO specifies a minimum good page-view rate, the remainder is the error budget. Rapid consumption of the error budget signals a regression or outage. Use burn rates to prioritize response when quality degrades rapidly rather than relying solely on static thresholds.

Error budgets depend on SLIs with reliable denominators. If RUM coverage drops or consent/sampling changes go unrecorded, error budget calculations become skewed.

## 11. Investigating browser error metrics

When dashboards spike, investigate methodically to isolate scope and fault layer:

1. **Verify data:** did sampling, ingestion, release tags, or denominators change?
2. **Determine scope:** which routes, browsers, OSes, devices, regions, and releases are affected?
3. **Classify errors:** JS exceptions, HTTP statuses, request failures, cancellations, resource failures, or policy violations?
4. **Correlate timing:** did it start before or after a deploy, feature flag change, CDN update, or header change?
5. **Inspect fingerprints:** which errors contribute the most events and affected sessions?
6. **Correlate server side:** check request IDs/trace IDs, 4xx/5xx logs, latency, gateways, and dependencies.
7. **Reproduce safely:** replicate in staging using the affected browser/version and route.
8. **Remediate and verify:** monitor metrics post-fix, run regression checks, and update the incident timeline.

### 11.1. Example: JS errors rising post-deploy

After a release, `browser_js_error_rate` rises from 3 to 25 errors per 1,000 page views. Dashboards show errors concentrated on `/account` in the Chromium browser family.

Workflow:

1. Compare the new release against the previous release on the same route.
2. Identify the fastest-growing fingerprint and error class.
3. Inspect components and API responses used by that route.
4. Check CSP/Trusted Types reports if policies changed in the same release.
5. Reproduce on the corresponding browser and check Console.
6. If a regression exists, roll back the feature flag or ship a fix.
7. Watch affected page-view rates return to baseline.

Do not blame CSP simply because CSP changed at the same time. Confirm with an explicit blocked reason or violation report.

### 11.2. Example: request failures rising while server 5xx remains flat

RUM shows rising request failures while server 5xx holds steady. Causes may include CORS, DNS/TLS issues, extensions, proxies, or user networks. Compare browser families, regions, and routes; inspect Console, request timings, and CORS reports if present. Client metrics alone cannot isolate every cause, so supplementary telemetry is required.

### 11.3. Example: metrics drop while users still report errors

RUM delivery may be blocked by consent, ad blockers, CSP, DNS, or a failing telemetry endpoint. Check telemetry coverage, synthetic monitoring, server logs, and user support channels. Never interpret zero events as proof of a healthy application.

## 12. CSP and browser policy reporting

CSP can emit reports when browsers observe policy violations. Use Reporting API via `Reporting-Endpoints` and `report-to` depending on browser support; `report-uri` remains a legacy fallback seen in existing systems.

Illustrative configuration:

```http
Reporting-Endpoints: csp-endpoint="https://reports.example.test/csp"
Content-Security-Policy: default-src 'self'; object-src 'none'; report-to csp-endpoint
```

Reports can contain document URLs, blocked URLs, directives, source files, and line locations. These values can reveal internal paths or sensitive queries. Sanitize, bound retention, and enforce access control prior to storage.

Distinguish:

- **Enforcing CSP violation:** browser blocked the action under an active policy.
- **Report-Only violation:** browser logged a violation against a trial policy without blocking under it.
- **Trusted Types violation:** browser rejected untyped data at a protected sink.
- **Network error:** request failed to complete; not all request failures are CSP violations.

Do not combine CSP reports and JavaScript errors into one numerator if they measure distinct phenomena. A single CSP report can fire multiple times on one page or originate from third-party assets.

## 13. Sampling and load limits

RUM can generate high event volume. Sampling reduces load but must be designed not to distort metrics.

- Keep sampling rates constant across comparison windows or include the rate in telemetry context.
- Sample upfront per page view, then record all events tied to sampled page views.
- Retain higher rates for severe errors or critical flows while documenting the sampling strategy.
- Cap repeated events sharing the same fingerprint within a single page view.
- Enforce client-side rate limits so error loops cannot flood endpoints.
- Track dropped events, queue failures, and ingestion lag.

Changing sampling from 100% to 10% drops raw event counts by roughly 90% even when true error rates remain unchanged. Dashboards must use sampling-aware aggregation or apply weighting when computing rates.

## 14. Testing instrumentation and metrics

Telemetry must be tested like any application feature. Use test environments and synthetic events; never intentionally trigger errors in production to verify pipelines.

### Exercise A: Error classification

1. Create a test page throwing an uncaught exception.
2. Create an unhandled Promise rejection.
3. Call an API returning `500`.
4. Call an unreachable test endpoint.
5. Abort a request during a route transition.
6. Reference a non-existent test script.

Expected outcome: events classify cleanly into `js_uncaught`, `unhandled_rejection`, `http_5xx`, `network_or_policy_failure`, `cancelled`, and `resource_load_failure` in their respective contexts.

### Exercise B: Verifying denominators

Simulate 100 test page views where 10 page views incur at least one JavaScript error and 15 total error events fire. Verify:

- Event count equals 15.
- Affected page views equal 10.
- Error rate equals 100 error page views per 1,000 page views.

Expected outcome: clearly separate event counts from affected page-view rates.

### Exercise C: Privacy verification

Emit an event from a page with a mock query string containing sensitive values. Verify telemetry payloads include only allowlisted route templates and operation names—zero queries, cookies, tokens, form values, or response bodies.

Expected outcome: sensitive data is stripped client-side and validated again at server ingestion.

### Exercise D: Post-release alert testing

1. Record baseline error rates for a test release.
2. Deploy a build introducing a known staging bug.
3. Observe metrics across routes, releases, and browsers.
4. Confirm alerts fire only once volume floors and defined conditions are met.
5. Remediate and confirm metrics return to baseline.

Expected outcome: alerts tie to user impact and releases rather than firing on isolated single events.

## 15. Common misconceptions

- **Zero events means zero errors:** telemetry may be blocked, sampled, or suffering ingestion failures.
- **Every exception equals an impacted user:** one page view can emit many repeated events.
- **Every `4xx` is a failure:** certain `404`, `401`, or `409` statuses are valid API contract outcomes.
- **A rejected `fetch` proves the API server is down:** failures can stem from CORS, DNS, TLS, proxies, or aborts.
- **Cancellations are always errors:** many cancellations are normal SPA navigation behavior.
- **HTTP `200` means operation succeeded:** responses may violate schemas or fail business completion.
- **Metrics can use URLs and stack traces as labels:** high cardinality and data leak risks make metrics costly and unsafe.
- **CSP reports are JavaScript errors:** policy violations must be classified separately.
- **RUM replaces synthetic monitoring:** RUM observes real users; synthetic checks test controlled scenarios.
- **Raw event counts suffice for SLOs:** clear numerators, denominators, sampling, and route scopes are essential.

## 16. Browser error metrics operational checklist

- [ ] Stable taxonomy defined for JS errors, rejections, HTTP errors, request failures, cancellations, and resource failures.
- [ ] Every metric specifies clear numerators, denominators, units, and exclusion rules.
- [ ] Event counts are distinguished from affected page views and affected sessions.
- [ ] RUM tags release, environment, route template, and essential browser family.
- [ ] No cookies, tokens, sensitive queries, form inputs, or response bodies transmitted.
- [ ] Metric labels enforce bounded cardinality; investigative details reside in controlled logs/traces.
- [ ] Sampling rates, dropped events, and telemetry coverage are tracked.
- [ ] CSP/Trusted Types reports are classified separately from runtime/network errors.
- [ ] Dashboards present volume, rates, affected users, and breakdowns by route, browser, and release.
- [ ] Alerts rely on SLOs, minimum volume floors, and user impact.
- [ ] Workflows exist to correlate RUM with server logs, traces, and synthetic probes.
- [ ] Retention, access controls, and privacy tests are enforced across the telemetry pipeline.

Browser error metrics are trustworthy only when error definitions and denominators are consistent, data is collected safely, and dashboards accurately reflect impacted users. Combining RUM with server metrics, browser policy reports, and synthetic monitoring empowers operations teams to catch regressions early, isolate fault layers, and protect user experience without over-collecting browser data.
