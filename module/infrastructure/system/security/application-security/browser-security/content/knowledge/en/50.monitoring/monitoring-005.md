# XSS signal

XSS signals are observable indicators suggesting an application may be experiencing Cross-Site Scripting (XSS) exploitation attempts, has executed unwanted content, or possesses an unsafe data-processing path. Signals can originate from the browser, CSP, Trusted Types, JavaScript errors, application servers, reverse proxies, WAFs, and customer support channels.

A single isolated signal is usually insufficient to conclude that XSS occurred. For example, a CSP report indicates the browser encountered a policy violation; it could stem from an attack payload, a misconfigured legitimate script, or a user's browser extension. A request containing XSS-like strings might simply be content a user typed into a rich text editor. Good monitoring correlates multiple sources, establishes context, and retains enough evidence for investigation.

Within the browser security module, XSS signals help operations teams detect suspicious activity early, locate vulnerable routes or components, assess impact, and verify the effectiveness of defenses such as output encoding, sanitizers, CSP, and Trusted Types. Signals aid detection and response; they do not replace XSS prevention controls in application design.

## Distinguishing signals, events, and incidents

These three concepts must be kept distinct:

- **Signal:** observational data potentially related to XSS, such as a CSP violation, Trusted Types violation, or WAF rule match.
- **Security event:** a specific confirmed behavior, such as the browser blocking an inline script lacking a nonce on a route.
- **XSS incident:** evidence showing unauthorized code executed or an attacker exploited an XSS path to impact users or data.

Do not escalate every signal into an incident. Conversely, do not dismiss a signal merely because it has not yet proven code execution. Evaluate the source, context, reproducibility, route sensitivity, and corroborating evidence.

XSS is commonly categorized into three types:

| Type | Data path | Observable signals |
|---|---|---|
| Reflected XSS | Request carries data echoed into the HTML response | Anomalous requests, CSP reports immediately following requests, parser errors, or suspicious behavior on parameterized routes |
| Stored XSS | Malicious data is persisted and rendered to other users | CSP/Trusted Types signals across multiple sessions, users, or shared content; support reports referencing a specific record |
| DOM-based XSS | Client-side JavaScript passes untrusted data into a DOM sink | Trusted Types violations, runtime errors, CSP violations, or telemetry from data-handling components |

These types can overlap. A payload may be stored on the server, then read by client-side JavaScript and passed into a dangerous sink. Therefore, investigations must trace requests, storage locations, responses, and DOM operations end-to-end.

## XSS signal sources

No single telemetry source detects all XSS. Each source observes a different portion of the attack chain.

| Source | What it can reveal | Limitations |
|---|---|---|
| CSP violation report | Browser blocked or reported a policy-violating action | Not all XSS violates CSP; reports can stem from misconfigurations or extensions |
| `securitypolicyviolation` event | Document received a CSP violation event at runtime | Exists only while the document is active; delivery to server is not guaranteed |
| Trusted Types enforcement | Data without the right Trusted Type entered a protected sink | May be legitimate legacy application code; supported only on enforcing browsers |
| JavaScript errors and unhandled rejections | Runtime errors triggered when policies block operations or code processes payloads | Error messages do not prove an attack and may contain sensitive data |
| WAF or reverse proxy | Requests matching suspicious patterns, sources, or abnormal rates | Subject to false positives; payloads may be encoded, fragmented, or evade rules |
| Application logs | Routes, operations, object IDs, and server-side processing results | Useful only if intentionally structured; cannot directly observe browser execution |
| SAST/DAST and active testing | Dangerous sinks, untrusted sources, or exploitable test payloads | Point-in-time test evidence, not continuous runtime telemetry |
| User and support reports | Unexpected rendering, redirects, or unintended actions | Requires reproduction and verification; screenshots do not always show execution source |

Correlating client and server signals improves investigations. For example, a `script-src` CSP report on a profile page can be cross-referenced with recent profile-update requests, frontend versions, and recent deployments.

## CSP as an XSS detection source

Content Security Policy can block certain unauthorized script execution paths and send violation reports. Effective CSP must be designed to permit legitimate scripts—typically via nonces or hashes—and avoid overly broad sources.

Example response headers for a nonce-based application:

~~~http
Reporting-Endpoints: csp="https://reports.example.com/csp"
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-RANDOM_PER_RESPONSE'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; report-to csp; report-uri https://reports.example.com/csp
~~~

`RANDOM_PER_RESPONSE` is a placeholder in this example; the system must generate a fresh random nonce per HTML response and apply the matching value to authorized script tags. Never use a static string in production. `report-to` references the endpoint group in `Reporting-Endpoints`; `report-uri` can be retained as a compatibility fallback for older browsers during transition. Reporting support varies by browser, so test across your real client matrix.

To observe a new policy before blocking, use `Content-Security-Policy-Report-Only` with the same target policy. Report-Only helps uncover legitimate scripts missing from the allowlist. Once reports are triaged and the policy is verified, switch to enforced CSP. Do not treat Report-Only as XSS prevention because it does not block under that policy.

### Report fields to watch

CSP reports may contain fields such as:

- Report type and `effectiveDirective`, e.g., `script-src` or `script-src-elem`.
- `blockedURL` or `blocked-uri`: URL or resource type blocked; values can be `inline`, `eval`, `data`, or a URL.
- Document URL, referrer, source file, line, and column where the violation occurred.
- `disposition`: whether the policy is enforcing or report-only.
- `originalPolicy`: content of the evaluated policy.
- `sample`: snippet of violating content if the policy enables collection via `report-sample` and the browser supports it.

Field names and formats differ between legacy CSP reports and the newer Reporting API. Ingestion endpoints must detect the content type and schema accordingly rather than assuming all browsers send a single structure.

Do not retain raw reports indefinitely. URLs can contain tokens, emails, profile IDs, or search parameters; `originalPolicy` can expose nonces; `sample` can contain user data. Retain only required fields, truncate URLs, and enforce appropriate retention.

## Collecting in-page CSP violations

Browsers fire the `securitypolicyviolation` event on the document when a CSP violation occurs. Applications can use this event to capture minimal client-side fields.

~~~javascript
function safeOrigin(value) {
  try {
    const url = new URL(value);
    return url.protocol === 'https:' || url.protocol === 'http:'
      ? url.origin
      : null;
  } catch {
    return null;
  }
}

document.addEventListener('securitypolicyviolation', (event) => {
  const signal = {
    type: 'csp-violation',
    directive: String(event.effectiveDirective || '').slice(0, 80),
    disposition: String(event.disposition || '').slice(0, 20),
    blockedOrigin: safeOrigin(event.blockedURI),
    sourceOrigin: safeOrigin(event.sourceFile),
    line: Number.isInteger(event.lineNumber) ? event.lineNumber : null,
    appVersion: window.APP_VERSION || 'unknown'
  };

  const body = JSON.stringify(signal);
  const blob = new Blob([body], { type: 'application/json' });
  if (typeof navigator.sendBeacon === 'function') {
    navigator.sendBeacon('/telemetry/security-signal', blob);
  }
});
~~~

This illustrates client-side telemetry. `safeOrigin()` intentionally retains only the origin, dropping path, query, and fragment. In production, account for `connect-src` since `sendBeacon()` is governed by the browser's connection policy; the endpoint must be permitted under `connect-src`. Do not send `event.sample`, `event.originalPolicy`, or full URLs without clear purpose and data controls.

Client telemetry can be lost when pages close, go offline, browsers block requests, or endpoints fail. If a CSP report endpoint is already configured, client events may duplicate reports sent directly by the browser. Use deduplication keys and event sources to avoid double counting. Never depend solely on JavaScript listeners to detect XSS.

## Trusted Types and DOM XSS signals

Trusted Types help protect certain DOM sinks by requiring typed values such as `TrustedHTML`, `TrustedScript`, or `TrustedScriptURL`. When `require-trusted-types-for 'script'` is enforced, passing plain strings to protected sinks can be rejected by the browser.

Example CSP:

~~~http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-sanitizer; object-src 'none'; base-uri 'self'
~~~

If the application attempts to assign a non-`TrustedHTML` string to `innerHTML`, the browser can throw a `TypeError` and generate a Trusted Types/CSP violation signal. This signal is valuable for finding code paths passing untyped data into sinks.

However, not every `TypeError` indicates an attack. It may be unconverted legacy code, test fixtures, or a third-party library. Record the sink/component, release, route, and directive, then inspect the data source feeding the sink.

Do not create a default policy that passes input strings through unchanged merely to silence errors in legacy code. Doing so defeats the purpose of Trusted Types. Policies must invoke an evaluated sanitizer, include tests for appropriate HTML contexts, and never trust data solely because it originated same-origin.

When browsers lack Trusted Types enforcement, maintain alternative controls: use `textContent` for plain text, appropriate sanitizers when HTML is required, context-aware encoding, template controls, and audits of sinks such as `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, and script URLs. Polyfills cannot replace native browser enforcement.

## JavaScript errors and client-side signals

Some XSS attempts blocked by CSP or Trusted Types accompany JavaScript errors. Applications can capture global errors to assist diagnostics:

~~~javascript
window.addEventListener('error', (event) => {
  const signal = {
    type: 'client-error',
    name: String(event.error?.name || 'Error').slice(0, 80),
    appVersion: window.APP_VERSION || 'unknown',
    route: location.pathname
  };

  queueSecurityTelemetry(signal);
});

window.addEventListener('unhandledrejection', (event) => {
  const reason = event.reason;
  const signal = {
    type: 'unhandled-rejection',
    name: String(reason?.name || typeof reason).slice(0, 80),
    appVersion: window.APP_VERSION || 'unknown',
    route: location.pathname
  };

  queueSecurityTelemetry(signal);
});
~~~

`queueSecurityTelemetry` is an application function that must implement rate limiting and error handling. The example intentionally omits `event.message`, stack traces, rejection payloads, and query strings because they may contain user data and secrets. If stack traces are required for investigation, sanitize data, restrict access, and limit retention.

Generic JavaScript errors have low specificity for XSS. Classify Trusted Types errors, CSP errors, parser errors, and general application errors separately. Never automatically conclude a user is under attack merely because the browser logged a `TypeError`.

## Server, WAF, and application signals

The server observes requests before and after data processing. It is a vital source for linking suspicious activity to specific routes and objects.

Trackable indicators include:

- Requests containing strings or structures common in XSS payloads, after safe layer-appropriate decoding.
- Multiple requests probing HTML variants, event attributes, URL schemes, or script syntax on the same parameter.
- A WAF-flagged request followed closely by CSP violations on the route rendering that data.
- User-created records containing unusual markup rendered across multiple accounts or sessions.
- Sudden spikes in template, sanitizer, or encoding errors on a route post-release.
- A user action producing responses with unexpected content, abnormal redirects, or out-of-flow DOM operations.

WAFs can provide rule IDs, parameters, detection locations, and actions (allow, block, log). Use these fields to spot attack patterns, but never rely on a WAF as a complete XSS filter. Multi-layer encoding, Unicode, parser differentials, and split payloads can obscure signals; legitimate rich-text editor content can also trigger rules.

Application logs should capture structured details: route template, action, object type, validation outcome, app version, request ID, and rule ID if present. Never write full HTML, cookies, tokens, or raw payloads to general logs. If samples must be retained for investigation, store them in an access-controlled, encrypted store with short retention.

## Normalizing signals

Telemetry sources often use different schemas. Convert them into an internal normalized structure for filtering, comparison, and deduplication.

A minimal schema may include:

| Field | Purpose |
|---|---|
| `event_type` | `csp_violation`, `trusted_types_violation`, `client_error`, `waf_match`, or `app_validation` |
| `observed_at` | Time the system received the signal, not assumed to be browser generation time |
| `app_version` | Release version to correlate with recent changes |
| `route_template` | Normalized route, free of sensitive queries or IDs |
| `browser_family` and `browser_version_major` | Compatibility analysis at the necessary granularity |
| `directive` or `rule_id` | Related CSP directive, Trusted Types sink, or WAF rule |
| `blocked_origin` | Origin of blocked resource if safely normalizable |
| `disposition` | Enforce vs. report-only for CSP |
| `request_id` | Link to server logs if available; never used as an auth secret |
| `source` | Collection source: browser report, client event, WAF, or application |

Exclude session cookies, access tokens, form contents, query-bearing URLs, and raw payloads from the default schema. If user correlation is necessary, prefer short-lived event codes or pseudonymous identifiers, and only with appropriate privacy justification.

## Deduplication and severity classification

A single action can trigger multiple reports: browser direct reports, client listeners, and WAF logs. A blocked script across multiple pages can also produce identical reports. Counting every report as an incident inflates dashboard metrics.

Construct fingerprints from low-sensitivity fields:

~~~text
fingerprint = hash(
  event_type + route_template + directive_or_rule + blocked_origin + app_version
)
~~~

Combine fingerprints with time windows to group nearby reports. Exclude raw payloads or full URLs from fingerprints unnecessarily; those values may contain secrets and cause unbounded group counts.

Initial triage can classify by severity and confidence:

| Level | Example | Action |
|---|---|---|
| Informational | Deprecation notice or client error unrelated to XSS sinks | Log and monitor trends |
| Low | Isolated CSP report on test resource or extension, no signs of exploitation | Verify source and config; do not auto-lock users |
| Medium | Multiple CSP/Trusted Types signals on the same route with corresponding suspicious requests | Alert app team, reproduce in staging, and inspect source data |
| High | Evidence of unauthorized code execution, stored payload rendered across users, or unauthorized post-render actions | Open incident, isolate data path, patch vulnerability, and assess affected sessions |

Severity depends on impact location, user privileges, accessible data, and exploitability. A violation on an admin page typically carries higher impact than the same signal on a static marketing page.

## Correlating and triaging an XSS signal

When an alert fires, investigate sequentially:

1. **Identify source:** did the signal come from CSP endpoint, browser event, Trusted Types, WAF, application logs, or user reports? Check schema and source reliability.
2. **Identify route and release:** determine relevant route template, app version, browser/version, and deployment timestamp.
3. **Identify directive or sink:** e.g., `script-src`, `script-src-elem`, `require-trusted-types-for`, or a WAF rule.
4. **Inspect related requests:** were parameters or objects recently created/updated? Are there requests sharing a request ID or nearby timestamp?
5. **Trace the data:** where did the data originate, where was it stored, how was it encoded/sanitized, and which DOM sink did it reach?
6. **Reproduce safely:** use synthetic data and test browsers in staging; never open suspected payloads in profiles holding real accounts.
7. **Assess impact:** determine affected users, routes, data types, and reachable privileges.
8. **Document conclusion:** distinguish false positive, misconfiguration, blocked attempt, and executed XSS; note missing evidence.

Example: WAF flags a request containing markup in `displayName`; seconds later, the CSP endpoint receives a `script-src-elem` report on `/profile`. Investigation must check whether the field was persisted, whether `/profile` renders it via `innerHTML`, whether the report shares the browser/test session or merely coincides in time, and whether the browser actually blocked the script. If the payload rendered as plain text, defenses blocked the attempt; if the script executed, it is an XSS incident.

## Protecting report-receiving endpoints

CSP report endpoints typically accept requests without application login cookies. Any client able to send HTTP requests can spoof report-shaped JSON. Hence, reports are untrusted telemetry, not authenticated identity proof.

The endpoint must:

- Accept only supported content types and schemas; handle legacy and modern reports on separate branches.
- Limit body size, reports per batch, request rate, and processing time.
- Limit string lengths, field counts, and nesting depth; reject oversized or malformed payloads.
- Never fetch `blockedURL`, `sourceFile`, `documentURL`, or any report-supplied URL; doing so creates SSRF risk.
- Encode data when rendering dashboards; never render reports as raw HTML.
- Never use `Origin`, `Referer`, or `User-Agent` as authentication mechanisms.
- Return compact responses, typically `204 No Content`, and process expensive analysis asynchronously.
- Apply quotas, deduplication, and retention so spoofed reports cannot exhaust resources.

Report endpoints need dedicated monitoring: error request rates, rejected batches, average payload sizes, report distributions by browser, and queue health. Do not allow report ingestion endpoints to become a DoS vector or an uncontrolled store of personal data.

## Protecting privacy when collecting XSS signals

Security telemetry can inadvertently capture excess data. URLs, referrers, source samples, error messages, and stack traces may contain personal data or secrets.

Apply minimization principles:

- Store route templates instead of full URLs; strip query strings and fragments.
- Retain only the origin of blocked resources when investigations do not require paths.
- Never enable `report-sample` by default; enable only narrowly, temporarily, and with access control.
- Never log cookies, tokens, authorization headers, form inputs, or full HTML.
- Restrict access to raw reports; aggregate dashboards can serve wider teams.
- Set separate retention periods for raw reports, normalized data, and incident evidence.
- Document collection purpose, accountable owner, and handling of data deletion requests.

Do not use XSS telemetry to build detailed user fingerprints. If event correlation within an investigation is needed, use short-lived random correlation IDs restricted to responders.

## Testing the XSS signal pipeline

Monitoring pipelines must be actively tested to confirm signals traverse the full collection path. Use controlled origins, accounts, and benign test payloads.

Basic test cases:

1. **CSP enforce:** create a fixture with an inline script lacking a nonce/hash. Confirm the browser blocks execution, emits `securitypolicyviolation`, and sends a report if the browser supports the configured endpoint.
2. **CSP Report-Only:** trigger the same violation under a Report-Only policy. Confirm the report is recorded without blocking execution solely from the Report-Only policy.
3. **Trusted Types:** in supporting browsers, pass a plain string into a protected sink. Confirm the operation is rejected and the signal is classified accurately.
4. **Request/WAF:** send a benign test string to a designated fixture to verify rule logging. Never use live exploit payloads against production systems.
5. **Deduplication:** trigger the same event across multiple sources to confirm dashboards do not count it as multiple independent incidents.
6. **Privacy:** supply a mock query string containing sensitive values in a fixture and verify the pipeline strips queries, samples, and unnecessary fields.
7. **Endpoint resilience:** send malformed JSON, oversized batches, and high rates in test environments. Confirm the endpoint enforces resource limits without leaking stack traces.
8. **Unsupported browsers:** confirm the application continues operating safely when Reporting API or Trusted Types are absent; dashboards clearly reflect missing telemetry.

Example browser event test using Playwright against a test-only fixture route:

~~~javascript
import { test, expect } from '@playwright/test';

test('records a blocked inline script as a CSP signal', async ({ page }) => {
  const signals = [];
  await page.exposeFunction('recordSignalForTest', (signal) => {
    signals.push(signal);
  });

  await page.addInitScript(() => {
    document.addEventListener('securitypolicyviolation', (event) => {
      window.recordSignalForTest({
        directive: event.effectiveDirective,
        disposition: event.disposition
      });
    });
  });

  await page.goto('/__test/xss-signal');

  await expect.poll(() => signals.length).toBeGreaterThan(0);
  expect(signals.some((signal) =>
    signal.directive === 'script-src' || signal.directive === 'script-src-elem'
  )).toBe(true);
});
~~~

Fixture `/__test/xss-signal` must return enforced CSP and contain an unauthorized benign inline script. `recordSignalForTest` is solely a test observation channel; never use it as production telemetry. The test should also verify the script did not execute, e.g., via an unset test flag. Do not use `page.evaluate()` to inject scripts and infer that CSP blocked payloads in the document parser, because automation commands may hold different execution privileges than inline HTML scripts.

## Handling confirmed XSS

When evidence confirms XSS executed or data was accessed without authorization, handle it as a security incident:

1. Record route, release, browser, timestamp, source signals, and sanitized evidence.
2. Identify source and sink; locate every instance sharing the same component or template.
3. Temporarily disable or restrict the affected feature if necessary to halt further data flow through the vulnerable path.
4. Fix the root cause with context-aware output encoding, proper sanitizers, safe DOM APIs, and URL/script-loader controls.
5. Use CSP and Trusted Types as defense-in-depth layers; never rely solely on adding rules blocking a single payload.
6. Audit stored records to check whether stored payloads render elsewhere.
7. Assess potential exposure of cookies/sessions or account data. If evidence indicates session compromise, revoke sessions and tokens per incident response procedures.
8. Deploy the patch, run regression tests, and monitor post-release signals to confirm remediation.
9. Document impact scope, notification decisions, and preventive measures.

Do not delete original reports or logs before preserving required evidence. At the same time, never copy raw payloads or personal data into broadly accessible tickets; use sanitized summaries and reference access-controlled evidence stores.

## Operational metrics and alerting

XSS signal dashboards should support trend views and drill-down by route, release, browser, directive, and telemetry source. Useful metrics include:

- CSP violation counts by directive and disposition (enforce/report-only).
- Trusted Types violation counts by route and application version.
- WAF match counts by rule ID, action, and endpoint.
- Duplicate signal ratio post-deduplication.
- Count of routes receiving coinciding signals from multiple sources within a time window.
- Valid report rates, rejected reports, and ingestion-to-processing latency.
- Time from alert to triage, confirmation, and remediation.

Do not set alerts solely on system-wide total report counts. A CSP rollout can spike reports without any attack. Compare against baselines by route, release, and browser; alert on anomalous changes or corroboration across multiple independent sources.

Illustrative alert rule: raise a priority alert when a sensitive route sees a sudden spike in CSP `script-src` violations alongside WAF detections of XSS-like requests on the same route after a recent app version change. Require on-call confirmation of correlation rather than automatically locking accounts based solely on this pattern.

## Common mistakes when operating XSS signals

| Mistake | Consequence | Fix |
|---|---|---|
| Treating every CSP report as successful XSS | Creates false incidents and erodes alert trust | Distinguish blocked attempts, misconfigurations, and confirmed execution |
| Treating zero reports as zero XSS | Misses XSS bypassing CSP or non-reporting browsers | Combine testing, SAST/DAST, app logs, and user reports |
| Storing raw URLs and samples | Leaks tokens, PII, or user content | Normalize routes, truncate URLs, and restrict samples |
| Trusting `Origin` or `User-Agent` in reports | Spoofed clients distort analysis | Treat payloads as untrusted telemetry; verify via other sources |
| Skipping deduplication | One behavior generates multiple alerts | Use fingerprints from sanitized fields and time windows |
| Auto-blocking users on a single WAF rule | Blocks legitimate content and enables DoS abuse | Triage by context and require multiple signals |
| Using regex to conclude payload execution | Misses variants and misclassifies valid content | Verify source-to-sink paths and runtime behavior |
| Collecting only JavaScript errors | Misses XSS that runs cleanly without throwing | Combine CSP, Trusted Types, server logs, and active tests |

## XSS signal checklist

- [ ] Inventory of signal sources maintained: CSP, Trusted Types, client errors, WAF, and application logs.
- [ ] Signals, blocked events, and confirmed XSS incidents clearly distinguished.
- [ ] CSP enforce and Report-Only configured and tested across target browsers.
- [ ] `securitypolicyviolation` events transmit only required fields without raw nonces/samples.
- [ ] Trusted Types violations classified separately from general JavaScript errors.
- [ ] Report endpoint validates schemas, limits size/rate, and treats payloads as untrusted.
- [ ] URLs, queries, referrers, source samples, cookies, and tokens minimized or stripped.
- [ ] Signals normalized, deduplicated, and correlated with routes/releases.
- [ ] Dashboards include baselines and breakdowns by directive, browser, route, and disposition.
- [ ] Triage, safe reproduction, evidence preservation, and incident response procedures exist.
- [ ] Active tests verify pipeline functionality and detect browsers lacking telemetry.
- [ ] Remediations target source/sink root causes rather than blocking individual payloads.

## Self-check questions

1. Why doesn't a CSP violation equate to executed XSS?
2. Which fields in a CSP report can contain sensitive data?
3. How do Trusted Types violations help locate DOM XSS bugs, and why might they still reflect ordinary application bugs?
4. Why are WAF matches or requests containing payload-like strings insufficient to conclude XSS?
5. How can CSP reports be correlated with server requests without storing cookies or full URLs?
6. Why must pipelines be tested on browsers lacking Reporting API or Trusted Types support?
7. When should an XSS signal be escalated into an incident, and what evidence must be preserved?

XSS signals are valuable when collected selectively, placed in proper context, and corroborated with additional evidence. Use CSP and Trusted Types to observe browser behavior, server logs to trace data flows, and active testing to verify the pipeline. When anomalies arise, prioritize locating the source and sink causing the issue, assessing impact, and fixing the root cause.
