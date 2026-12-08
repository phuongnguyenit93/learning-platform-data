# Client security telemetry

## Objectives

Client security telemetry is observational data collected from browsers to help operations teams identify security misconfigurations, behaviors blocked by browser policies, and anomalous indicators within web applications. These signals complement server, CDN, WAF, and centralized monitoring logs.

Within browser security, telemetry typically focuses on mechanisms such as Content Security Policy (CSP), Trusted Types, asset loading, session state, and outcomes of application-executed security operations. Browser-originating data has trust limitations and can leak sensitive information if collected without strict controls.

After this lesson, you will be able to:

- Identify which security signals can be collected from browsers and the limitations of each signal.
- Configure CSP Reporting and listen for CSP violation events.
- Design data-bounded telemetry schemas that can be filtered, aggregated, and correlated with server logs.
- Test telemetry emission, ingestion, schema validation, rate limiting, and alerting.
- Evaluate anomalous indicators without treating client-sent data as absolute authenticated proof.

## 1. Role and limitations of client-side telemetry

Browsers enforce numerous security policies before application code can proceed. For instance, CSP can block unauthorized scripts, Trusted Types can prevent unsafe strings from entering certain DOM sinks, and Same-Origin Policy restricts cross-origin data reads. These enforcement actions generate signals useful for uncovering misconfigurations or unexpected data flows.

Client-side telemetry answers questions such as:

- Did a new release increase `script-src` violations?
- Which pages are generating `require-trusted-types-for` violations?
- Are legitimate resources being blocked by CSP due to missing allowlist sources?
- Is the rate of requests rejected due to expired sessions or permission changes rising abnormally?
- Are Service Workers or UI code emitting security errors after a new deployment?

Telemetry does not replace defensive controls. CSP must still be configured for the browser to enforce the policy; CSP reports merely provide visibility into violations. Similarly, logging a rejected request does not replace server-side authorization checks.

Client-derived data is also not an absolute source of truth. Users can disable JavaScript, run request-blocking extensions, alter in-page code, or POST forged payloads directly to telemetry endpoints. Browsers and networks may delay, batch, or drop reports. Therefore:

- Use client telemetry to spot trends, pinpoint areas for investigation, and enrich context.
- Correlate against server, CDN, WAF, and authentication logs before drawing conclusions.
- Never use a single client report as the sole basis to lock an account, block an IP address, or grant privileges.
- Never place critical authorization, authentication, or anti-fraud decisions in JavaScript executing on user devices.

## 2. Browser security signal sources

| Signal source | Observable data | Limitations to understand |
|---|---|---|
| CSP Reporting | Violated directive, enforce/report-only mode, blocked resource at browser-provided granularity, source location in some cases | Reports can be spoofed, dropped, or batched; URLs and source samples may contain sensitive data |
| `securitypolicyviolation` event | CSP violations emitted inside the running document | Captures only events the browser fires while page code remains active to receive them; does not cover all network errors |
| Trusted Types | CSP violations tied to sinks requiring Trusted Types | Support depends on browser; events still require interpretation alongside directive and app version |
| Application API outcomes | HTTP statuses like 401, 403, 429; logout states; server-returned token validation errors | Never log tokens, bodies, or user data; certain network/CORS errors expose no status to JavaScript |
| Resource loading and runtime | Script, stylesheet, or asset load failures; unhandled JavaScript errors | Cannot conclude an attack from a single `error` event; details may be masked or truncated by browsers |
| Service Worker | Worker version, update errors, page control state, and app-logged caching flow errors | Workers may be disabled, broken, or not yet controlling the page; observations do not represent all clients |
| Server and edge logs | Auth, authorization, CSRF, rate limit, WAF, upstream status, and cache decisions | Not pure client telemetry, yet vital reference sources for verifying client signals |

Key interpretation limits to keep in mind:

- JavaScript cannot arbitrarily read response headers of all requests. For cross-origin requests, headers are readable only when the server permits via CORS and explicitly exposes them. Never infer response security policies from headers the page cannot observe.
- When `fetch()` hits a CORS error or certain network failures, page code usually receives only a generic `TypeError`; it cannot reliably distinguish CORS, DNS, TLS, extension blocks, or dropped connections.
- Browsers do not provide a universal JavaScript event for every internal security engine decision. Rely on dedicated reports and server logs rather than guessing from UI glitches.
- A single user may operate multiple tabs, devices, or sessions. Never treat a client session identifier as a verified user identity.

## 3. CSP Reporting

CSP can operate in enforcing mode or report-only mode. When an enforcing policy blocks an action, the browser may send a report to a configured endpoint. Report-only mode observes violations without blocking; this is helpful when rolling out new policies and assessing impact before enforcement.

### 3.1. Declaring reporting endpoints

Example header configuration for a test application:

```http
Reporting-Endpoints: csp="https://telemetry.example.test/reports/csp"
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'self'; script-src 'self' 'nonce-{RANDOM_PER_RESPONSE}'; frame-ancestors 'none'; report-to csp; report-uri /reports/csp
```

In this example:

- `Reporting-Endpoints` declares an endpoint group named `csp`.
- `report-to csp` binds the CSP policy to that reporting group.
- `report-uri` is kept as a compatibility fallback for older browsers; it is a legacy mechanism and should not be the sole choice for new deployments.
- Nonces must be generated randomly per response and match between the CSP header and authorized script tags. `{RANDOM_PER_RESPONSE}` is merely a placeholder here.

During evaluation phases, use a report-only policy:

```http
Reporting-Endpoints: csp="https://telemetry.example.test/reports/csp"
Content-Security-Policy-Report-Only: default-src 'self'; object-src 'none'; base-uri 'self'; script-src 'self'; report-to csp; report-uri /reports/csp
```

Under report-only, violations are reported without being blocked by that policy. Consequently, test both modes independently: report-only to evaluate impact, and enforce to confirm browsers actually block out-of-policy behavior. Support for `report-to` and report schemas varies across browsers; test against target browsers and keep needed compatibility fallbacks.

### 3.2. Reading CSP reports

CSP reports may provide fields such as:

| Field | Usage |
|---|---|
| `effective-directive` / `effectiveDirective` | Directive enforced at violation time, e.g., `script-src-elem` or `style-src` |
| `violated-directive` / `violatedDirective` | Directive reported as violated |
| `blocked-uri` / `blockedURL` | Information on blocked resource; normalize before storing |
| `document-uri` / `documentURL` | Page incurring violation; map to route template instead of storing raw URL |
| `disposition` | Whether policy is in `enforce` or `report` mode |
| `source-file` / `sourceFile` | Source provided by browser in some cases; may contain sensitive paths |
| `line-number`, `column-number` | Source location, useful when hunting bugs in specific releases |
| `original-policy` | Policy associated with the report; limit length and normalize |
| `sample` | Snippet of relevant content when policy uses `report-sample`; may contain code or user data—do not collect by default |

Modern browsers may deliver reports in Reporting API format with metadata and a `body` field; older browsers or legacy mechanisms use differing formats. Endpoints must handle enabled formats without assuming every field is always populated.

### 3.3. Listening for CSP violations in-page

Listeners can supplement telemetry directly within the app. The example below transmits only normalized fields, omitting full URLs, blocked content, or source samples:

```javascript
function classifyBlockedResource(value) {
  if (!value) return "unknown";

  const normalized = value.toLowerCase();
  if (normalized === "inline" || normalized === "eval") {
    return normalized;
  }

  try {
    const blocked = new URL(value, window.location.href);
    return blocked.origin === window.location.origin
      ? "same-origin"
      : "cross-origin";
  } catch {
    return "other";
  }
}

document.addEventListener("securitypolicyviolation", (event) => {
  const telemetryEvent = {
    schemaVersion: 1,
    type: "csp_violation",
    effectiveDirective: event.effectiveDirective,
    disposition: event.disposition,
    blockedResourceClass: classifyBlockedResource(event.blockedURI),
    routeId: window.appTelemetryRouteId || "unknown",
    appVersion: window.appVersion || "unknown",
  };

  sendSecurityTelemetry(telemetryEvent);
});
```

`securitypolicyviolation` is emitted by the browser upon detecting a CSP violation. `blockedURI` may be a special keyword like `inline` or `eval`, or a URL. This example retains only same-origin/cross-origin classifications to minimize collection. If deeper investigation is required, add allowlisted and data-policy-filtered fields; never store full URLs by default.

In-page listeners are a supplementary observation source. Do not rely on them in place of browser-managed CSP Reporting, as listeners fail to run if scripts are blocked, pages close, or earlier application code throws.

### 3.4. Monitoring Trusted Types

Trusted Types restrict passing untrusted strings into sensitive DOM sinks. Enforcement can be enabled via CSP:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app; report-to csp; report-uri /reports/csp
```

In this configuration, the app allows only a policy named `app` to construct Trusted Types values by design. When code attempts to pass plain strings to protected sinks, the browser can block the call and emit a corresponding CSP report.

When deploying, follow these steps:

1. Use report-only or staging environments to discover sinks still receiving plain strings.
2. Trace data sources and HTML/script generation sites; refactor flows to use Trusted Types properly.
3. Keep the policy allowlist minimal, audit policy internals, and avoid overly permissive default policies.
4. Enable enforcement after addressing legitimate flows.
5. Monitor reports by directive, route, and release version to catch regressions.

Do not treat every Trusted Types violation as proof of successful XSS. It shows an operation violated a type constraint; inspect call paths, input data, and actual execution outcomes to pinpoint root causes.

## 4. Designing telemetry schemas

Consistent schemas enable grouping, deduplication, and cross-release comparisons. A client-side security event should be compact, versioned, and contain strictly fields required for investigation.

Conceptual schema example:

```json
{
  "schemaVersion": 1,
  "eventId": "random-event-id",
  "type": "csp_violation",
  "occurredAt": "2026-11-22T09:00:00.000Z",
  "appVersion": "web-2026.11.22.1",
  "environment": "production",
  "routeId": "account-profile",
  "effectiveDirective": "script-src-elem",
  "disposition": "enforce",
  "blockedResourceClass": "cross-origin",
  "correlationId": "short-lived-correlation-id"
}
```

Fields to consider:

- `schemaVersion`: enables controlled structural evolution.
- `eventId`: random identifier to deduplicate client retries.
- `type`: allowlisted event type, such as `csp_violation`, `trusted_types_violation`, `auth_denied`, or `service_worker_update_error`.
- `occurredAt`: client-recorded time; prone to skew and does not replace server receipt timestamps.
- `appVersion` and `environment`: ties events to releases and environments.
- `routeId`: application-defined route identifier, never an arbitrary URL.
- Event-specific fields: use enums or length caps to prevent arbitrary payloads.
- `correlationId`: short-lived correlation token issued by the server or trusted mechanism, never used as an access credential.

Not every event needs every field. Define explicit per-event schemas and reject unexpected fields or oversized payloads server-side.

## 5. Data minimization and privacy protection

Security telemetry can accidentally harvest sensitive data. URLs can contain emails, order numbers, or tokens; stack traces can include parameters; error messages can leak form inputs. CSP reports can capture asset paths or source samples. Design client-side filtering alongside server-side re-validation at ingestion endpoints.

**Never collect by default:**

- Cookies, session IDs, access tokens, refresh tokens, authorization headers, or CSRF tokens.
- Passwords, form inputs, payment details, chat contents, or DOM personal data.
- Full query strings, fragments, or URLs potentially containing identifiers and tokens.
- CSP `sample` contents, blocked HTML, full stack traces, or raw request/response bodies.
- Detailed device fingerprints, font lists, plugins, exact screen dimensions, or attributes unnecessary for investigation.

Prefer:

- Defined route templates or route IDs, e.g., `account-profile` instead of `/account/12345?token=...`.
- Resource classifications like `same-origin`, `cross-origin`, `inline`, `eval` instead of full URLs.
- Browser family and major version only when truly needed for compatibility grouping.
- Short-lived, rotated correlation IDs unusable for account access.
- Purpose-bound short retention periods, restricted access controls, and telemetry access audit logs.
- Sampling for high-frequency events without discarding high-severity signals entirely.

Client-side filtering reduces data in transit, yet is insufficient on its own. Endpoints must enforce allowlists, normalize URLs, and cap payload sizes. Where compliance or privacy policies require notice/consent, collection flows must abide by regulations governing the product and operating regions.

## 6. Sending telemetry from the browser

For app-generated events, `navigator.sendBeacon()` can transmit small payloads as pages unload. This API dispatches background transmissions without blocking page navigation. A return value of `true` indicates only that the browser queued the payload; it does not confirm server receipt or persistence.

Example sending a normalized event to a same-origin endpoint:

```javascript
const SECURITY_TELEMETRY_ENDPOINT = "/_telemetry/security";

function sendSecurityTelemetry(event) {
  const payload = JSON.stringify({
    schemaVersion: 1,
    events: [event],
  });

  const body = new Blob([payload], {
    type: "application/json",
  });

  if (navigator.sendBeacon &&
      navigator.sendBeacon(SECURITY_TELEMETRY_ENDPOINT, body)) {
    return;
  }

  fetch(SECURITY_TELEMETRY_ENDPOINT, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: payload,
    credentials: "same-origin",
    keepalive: true,
  }).catch(() => {
    // Never disrupt primary flows if telemetry fails to send.
  });
}
```

In production implementations, add bounded queues, batching, sampling, and error handling. Never retry infinitely, as that can create transmission storms during endpoint outages. Avoid emitting telemetry on every render or DOM mutation.

Same-origin endpoints simplify CORS and minimize sharing data with third parties. If cross-origin endpoints are used, explicitly define CORS policies, credentials handling, access rights, storage, and vendor governance.

## 7. Protecting the ingestion endpoint

Telemetry endpoints expose a public ingestion surface to browsers. Any client can forge, replay, or flood oversized payloads. Servers must treat all client-supplied fields as untrusted data.

Required controls:

1. **Structural validation:** accept only defined content types and schemas; reject malformed JSON, unexpected fields, or invalid types.
2. **Size limits:** enforce byte limits per request and event limits per batch.
3. **Rate limiting:** rate limit using appropriate edge signals; never rely solely on IP due to shared NATs.
4. **Abuse prevention:** bound string lengths, field counts, frequency, and repetition; strip unnecessary control characters prior to logging.
5. **Origin controls:** prefer same-origin endpoints. CORS is not a sender-authentication mechanism because non-browser clients can send HTTP requests directly.
6. **Zero execution:** never render HTML, fetch report URLs, execute samples, or interpolate telemetry into query strings.
7. **Log safety:** encode outputs on display, prevent log injection, and restrict dashboard access.
8. **Endpoint observability:** monitor 4xx/5xx rates, latency, payload sizes, rate-limited counts, and storage consumption.

Do not require users to send session cookies merely to prove telemetry events are valid. When correlating events with app sessions is necessary, use short-lived server-issued correlation IDs and assess privacy impact. Endpoints must remain resilient against spoofed requests.

## 8. Analysis and alerting

Avoid alerting on isolated single events if those events occur routinely during normal traffic. Group by application, version, route, directive, browser family, and time interval.

| Signal | Analysis method | Investigation direction |
|---|---|---|
| Post-release rise in `script-src` | Compare violation rates by version and route pre/post-deploy | New script, nonce mismatch, stale CDN-cached HTML, or unlisted dependency |
| `require-trusted-types-for` violations clustered on one route | Group by route and release version | DOM sink still accepting plain strings, new input flow, or overly narrow Trusted Types policy |
| Many `blocked-uri` entries from one domain | Use origin classification and check approved source list | CSP missing required domain, dependency shift, or unexpected request |
| Rise in 401/403 on sensitive APIs | Correlate client events with access logs and auth logs | Expired sessions, permission changes, integration bugs, or endpoint probing |
| Post-deploy spike in Service Worker update errors | Group by worker version and browser family | Unloadable worker file, cache version mismatch, or blocked resource |
| Sudden spike in telemetry volume | Check client counts, releases, endpoints, and rate limits | Event emission loop, misconfiguration, spoofing bots, or bug triggering mass violations |

Useful alerts require thresholds and baselines. For example, alert when `script-src` CSP enforce violation rates rise significantly above the baseline for the same route and version. Exclude intentional staging tests and check sampling rates before comparing raw counts.

During investigation, correlate:

- Client telemetry to see what the browser observed.
- Application logs to identify endpoints and handling decisions.
- Auth/authorization logs to verify user states.
- CDN/WAF logs to check whether requests were cached, blocked, or forwarded.
- Release metadata to tie anomalous spikes to code or policy changes.

## 9. Telemetry testing workflow

Execute in staging using mock accounts and synthetic data. Never intentionally generate load against production endpoints.

### 9.1. Testing CSP report-only

1. Configure a report-only policy with a reporting endpoint.
2. Create a test page containing a controlled violation, such as an un-nonced inline script when policy permits only approved sources.
3. Load the page across supported browsers.
4. Confirm the endpoint receives the report with accurate directive and disposition fields.
5. Confirm the page still executes the violating behavior under report-only mode.

Passing criteria: reports are ingested and classified accurately; the report-only policy does not block the test action. Never use real XSS payloads or sensitive data to trigger violations.

### 9.2. Testing CSP enforce

1. Switch the test policy to an enforce header.
2. Repeat the controlled violation.
3. Confirm the browser blocks the action per directive.
4. Confirm a report is sent with `enforce` disposition where supported by the browser.
5. Confirm legitimate scripts continue operating normally.

Passing criteria: out-of-policy behavior is blocked and observed; legitimate flows remain unaffected.

### 9.3. Testing Trusted Types

On a test page enforcing Trusted Types, attempt to assign a plain string to a protected sink:

```javascript
const target = document.createElement("div");

try {
  target.innerHTML = "<b>test</b>";
} catch (error) {
  console.log("Trusted Types blocked the assignment");
}
```

Passing criteria: supporting browsers reject the non-compliant assignment and emit violation reports when reporting is configured. Never inject untrusted test data into pages serving real users.

### 9.4. Testing endpoint robustness

Send test requests containing:

- Schema-valid JSON.
- JSON missing required fields or having mismatched types.
- Non-allowlisted event types.
- Oversized payloads.
- Batches exceeding event caps.
- Abnormally long strings or strings with control characters.
- Duplicate event IDs.
- Requests omitting `Origin` or carrying unexpected `Origin` headers.

Passing criteria: the endpoint accepts valid data, rejects or drops malformed input, enforces rate limits, and never writes malicious contents as executable markup. Never treat `Origin` as proof of authenticity since non-browser requests can spoof or omit it.

### 9.5. Testing network outages and retries

1. Disconnect networking in the test environment and trigger several events.
2. Observe behavior when the endpoint is unreachable.
3. Restore networking and check which events transmit versus drop.
4. Resend identical event IDs to verify backend deduplication.
5. Close tabs or navigate rapidly to verify practical `sendBeacon` limits.

Passing criteria: telemetry failures do not disrupt core application flows; queues remain bounded; backend handles duplicate events per policy; dashboards avoid double-counting when event IDs deduplicate. Never assume `sendBeacon` guarantees delivery.

## 10. Real-world scenario: CSP violations spiking post-release

Following a deployment, dashboards show a sharp rise in `script-src-elem` violations on the checkout page. Investigate sequentially:

1. Compare violation rates between the new version and the previous version.
2. Check route ID, browser family, and disposition to bound impact scope.
3. Check blocked resource classification; if cross-origin, verify against the app's approved script list.
4. Audit changes to dependencies, nonces, CSP headers, and CDN-cached HTML.
5. Correlate deploy logs and CDN logs to check whether stale HTML is paired with new scripts.
6. Fix configuration or release, then confirm violation rates return to baseline.

If events occur only in one browser family, reproduce on that browser and inspect CSP support differences. If reports originate from an unusual source lacking corresponding requests in application logs, investigate potential report-endpoint spoofing.

## 11. Implementation checklist

- [ ] Objectives and required signal sources defined.
- [ ] CSP report-only distinguished from CSP enforce.
- [ ] Reporting endpoints configured and tested across target browsers.
- [ ] `securitypolicyviolation` events and Trusted Types tested if utilized.
- [ ] Schemas versioned with clear event types and size caps.
- [ ] URLs, query strings, tokens, cookies, form data, and source samples stripped or normalized prior to transmission.
- [ ] Endpoints validate schemas, enforce rate limits, block oversized payloads, and prevent log injection.
- [ ] Dashboards group by route, directive, browser family, and release version.
- [ ] Alerts incorporate baselines, thresholds, and server-log correlation workflows.
- [ ] Tested for network outages, duplicate submissions, and telemetry endpoint failures.
- [ ] Data retention, access controls, and collection purposes documented.

Client security telemetry provides visibility into what browsers observe while enforcing security policies. When data is minimized, structurally validated, aggregated, and correlated with server-side logs, operations teams can spot CSP regressions, Trusted Types issues, and security flow anomalies earlier while keeping privacy risks under control.
