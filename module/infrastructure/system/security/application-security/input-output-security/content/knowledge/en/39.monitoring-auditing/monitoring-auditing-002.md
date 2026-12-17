# Monitoring Parser Errors, Response Errors, and XSS Signals

Applications receive data from browsers, API clients, file uploads, message queues, and other services. Some malformed data comes from accidental client mistakes; some may be inputs probing parsers, attempting to bypass validation, or trying to trigger XSS. If operations only monitor uptime and HTTP 5xx, they can miss critical signals such as sudden spikes in parser rejections, requests blocked by the WAF, CSP violations, or sanitizers repeatedly stripping dangerous markup.

**Monitoring parser errors, response errors, and XSS signals** is a telemetry design aimed at detecting anomalies across parsing boundaries, request processing, and content rendering. The system needs to classify errors in a structured way, correlate events via a safe request/correlation ID, track trends by endpoint and version, and combine multiple signals before alerting or investigating.

Monitoring does not replace validation, sanitization, output encoding, authorization, or CSP. It helps detect when controls are exercised abnormally, when configurations change unexpectedly, or when new bugs appear. Telemetry itself is data that must be protected: never log raw payloads, tokens, cookies, passwords, dangerous HTML, or personal information just to gain extra context.

## 1. Three Signal Groups to Observe

| Group | Signal Sources | Operational Questions |
|---|---|---|
| Parser error | HTTP parser, JSON/XML/form/multipart parser, schema validator, gateway/WAF | Why was the request rejected—syntax, framing, encoding, or limits? Is it spiking abnormally by route or client? |
| Response error | HTTP status, application error code, gateway/dependency response | Is the error caused by the request, permissions, conflict, rate limits, or server issues? Is a specific endpoint spiking suddenly? |
| XSS signal | CSP reports, Trusted Types violations, sanitizer events, security test telemetry, WAF patterns | Are there abnormal markups, URLs, or DOM sinks? Are policy violations recurring or concentrated on one route? |

Do not collapse all three into a single `security_error_total` metric. Each group has different causes, severity levels, and remediation workflows. Use a shared event schema for correlation, but keep event types and error codes separate.

### 1.1. A Parser Error Does Not Equal an Attack

Malformed JSON can come from a buggy client version; an oversized file upload can be a user selecting the wrong file; an XML payload rejected for containing a DTD can come from a legacy integration. The same error types can also appear during scanning activity. A single isolated event is rarely enough to conclude an attack.

Track baselines by endpoint, client version, deployment, and time. Focus on changes in frequency, distribution, source, and event sequences instead of alerting on every validation error as an incident.

### 1.2. Response Errors Must Be Classified by Semantics

`400`, `401`, `403`, `404`, `413`, `415`, `422`, and `429` typically reflect request or policy outcomes; `500`, `502`, `503`, and `504` usually require attention to servers, gateways, or dependencies. However, a spike in `403`s could indicate probing, or it could be caused by a misconfigured role mapping in a deploy. A spike in `500`s could be a parser bug or dependency outage rather than an attack.

Keep HTTP status, application error code, parser category, and service dependency as separate dimensions so dashboards can distinguish root causes.

## 2. Designing a Safe Event Schema

Structured events allow the log pipeline to analyze records without parsing free-form messages. Every event should have a stable name, timestamp, service/environment, system-generated request ID, error category, and bounded attributes.

Conceptual schema example:

| Field | Example | Rule |
|---|---|---|
| `event_name` | `input.parser.rejected` | Fixed set of names defined by the application |
| `timestamp` | UTC timestamp | Synchronized clock; never trust a payload-supplied timestamp |
| `service` / `environment` | `profile-api` / `prod` | Configuration values, never taken from the client |
| `request_id` | Internal UUID | Generated at the trust boundary; do not use raw client headers |
| `route_id` | `profile.update` | Fixed route template/ID; never log raw URLs with query strings |
| `parser` | `json`, `xml`, `multipart` | Bounded enum |
| `error_code` | `DUPLICATE_KEY`, `BODY_TOO_LARGE` | Stable code; must not contain exception messages |
| `http_status` | `400`, `413`, `422` | Integer matching the actual response |
| `source` | `edge`, `application`, `upload-worker` | Fixed set of values |
| `release` | Build/release ID | Deployment metadata; must not contain secrets |
| `duration_ms` | Processing duration | Measurement within reasonable bounds |

Do not include raw request bodies, full headers, cookies, Authorization headers, tokens, passwords, file contents, or rejected HTML in events. If you need to record the type of data detected, log a category such as `disallowed_element` or `unsafe_url_scheme` rather than the raw value.

### 2.1. Use Route Templates Instead of Raw Paths

Do not use full URLs as metric labels or default log fields. Query strings can contain reset tokens, emails, search terms, or personal data; paths can contain account IDs or document IDs. Use route templates such as `/users/:userId/profile` or route IDs like `user.profile.update`.

If an investigation requires identifying a specific resource, use a classified internal resource identifier protected by policy, or a properly rotated keyed hash. Never put unique IDs into metric labels because they create very high cardinality.

### 2.2. Do Not Arbitrarily Log Exception Messages

Parser or library exceptions can contain input snippets, filenames, internal paths, or sensitive data. Instead of logging `error.message` verbatim, map it to a bounded error code and store controlled stack traces in a location with appropriate access controls. When diagnostic details are needed, use a test fixture to reproduce the issue in a safe environment.

## 3. Monitoring Parser Errors at Each Boundary

A request may be parsed at the edge, application framework, and business parser. Collect signals at the exact boundary to identify which component rejected the request and avoid counting one request multiple times as separate incidents.

### 3.1. HTTP Parser and Gateway

Track categories such as:

- Malformed request line or request target.
- Invalid header name/value, control characters, or ambiguous duplicate headers.
- Content-Length/Transfer-Encoding conflicts or inconsistent framing.
- Truncated body, body exceeding limits, or oversized header section.
- Invalid HTTP/2 pseudo-headers, stream resets, or downgrade errors.
- Authority/Host mismatch, or forwarded headers from untrusted sources.
- Requests rejected by WAF rules or ingress policies.

Explicitly record which component rejected the request (`edge`, `gateway`, `origin`) and the connection outcome (`closed`, `reset`, `reused`) when investigating desynchronization. Never log raw byte streams in production logs.

### 3.2. Structured Data Parsers

For JSON, XML, form, and multipart data, use stable error categories:

| Parser | Suggested Categories | Safe Information to Log |
|---|---|---|
| JSON | `MALFORMED_JSON`, `DUPLICATE_KEY`, `DEPTH_LIMIT`, `NUMBER_RANGE` | Byte count, schema ID/version, bounded field path if non-sensitive |
| XML | `MALFORMED_XML`, `DTD_BLOCKED`, `EXTERNAL_ENTITY_BLOCKED`, `DEPTH_LIMIT` | Parser mode, schema version, document size |
| Form | `INVALID_ENCODING`, `DUPLICATE_PARAMETER`, `FIELD_LIMIT` | Field count, allowlisted field names, total bytes |
| Multipart | `INVALID_BOUNDARY`, `PART_LIMIT`, `FILE_TOO_LARGE`, `INVALID_PART_HEADER` | Part count, byte count, file category; do not log file bytes or raw filenames |
| Schema validation | `UNKNOWN_FIELD`, `MISSING_REQUIRED`, `TYPE_MISMATCH`, `OUT_OF_RANGE` | Schema version, error code, and filtered field path |

If a validator returns hundreds of errors for a single payload, cap the number of logged errors to prevent log amplification. You can record the total `error_count` and the first few categories without storing the full raw error list.

### 3.3. Parser Differentials Between Edge and Application

If the proxy and the application disagree on framing, method, authority, path, or body length, this is a high-priority signal. Attach the same internal request ID across hops and compare redacted semantic summaries. A request rejected by the edge that still reaches the application must be investigated immediately.

Do not treat raw byte-stream comparison across hops as the sole invariant if the proxy performs valid protocol conversions, such as HTTP/2 to HTTP/1.1. Compare request semantics after documented transformations. Any ambiguous request framing must be rejected, and the connection handled according to a safe policy.

## 4. Monitoring Response Errors

Response telemetry must record both the status code and the application error code. One status code can have many causes; error codes enable classification without parsing arbitrary messages.

### 4.1. Foundational Metrics

Useful metrics:

| Metric | Meaning | Bounded Dimensions |
|---|---|---|
| `http_responses_total` | Response count by status | Service, route template, method, status class/code |
| `application_errors_total` | Errors by error code | Service, route ID, error code |
| `parser_rejections_total` | Requests rejected by parser/validator | Parser, error category, source component |
| `request_body_bytes` | Received body size | Route, content type category, size bucket |
| `request_parse_duration_seconds` | Parse/validation duration | Parser, route, outcome |
| `gateway_upstream_errors_total` | Upstream communication errors | Upstream service, error class |
| `rate_limit_rejections_total` | Rate-limited requests | Route, policy ID, classified client class |

Do not use request ID, raw IP, raw URL, username, email, or filename as metric labels. For IPs, if needed for investigation, store them in security events with separate access control/retention and apply masking or keyed hashing per policy.

### 4.2. Ratio and Baseline Analysis

Absolute error counts naturally rise with traffic. Track error rates over total requests, latency percentiles, distinct clients/sources, and deviations from hourly/daily baselines. For example, a slight increase in `422`s after introducing a new field may indicate older incompatible clients; a sudden spike in `400`s accompanied by malformed headers from many sources may indicate scanning or a parser mismatch.

Breaking down metrics by release/version helps identify regressions. If parser rejections rise immediately after a deployment, check schemas, parser libraries, gateway configuration, and client compatibility before concluding it is an attack.

### 4.3. Do Not Treat Every 4xx as a Security Incident

`400`, `401`, `403`, `404`, `413`, `415`, `422`, and `429` are often valid outcomes of validation, authentication, or policy enforcement. Alerts should rely on patterns such as abnormal rate increases, multiple affected routes, a single source sending multiple parser probes, or requests rejected at the edge still reaching the origin.

Conversely, 4xx responses can be important security signals when they form patterns of enumeration, credential stuffing, probing, or bypass attempts. Combine volume, distinct principals/sources, endpoint sensitivity, and change history.

## 5. XSS Signals from CSP and the Browser

Content Security Policy (CSP) can generate reports when a browser encounters policy violations. These reports are useful for detecting inline scripts, unexpected script sources, `eval`, or unauthorized resource loads. However, a CSP violation does not by itself prove that XSS was successfully exploited.

### 5.1. CSP Violation Reports

A CSP report may include fields such as document URL, blocked URI, violated directive, effective directive, source file, line/column, and disposition. These fields are sent by the browser to the report endpoint and must be treated as untrusted input.

The report endpoint must:

- Accept only the configured content type/report format, such as the Reporting API or legacy `application/csp-report` if still supported.
- Limit body bytes, number of reports per batch, nesting depth, and individual field lengths.
- Parse JSON with a standard parser; reject malformed or oversized payloads.
- Never fetch URLs found in `blocked-uri`, `source-file`, or other fields.
- Never render reports as HTML or concatenate raw fields into logs.
- Redact query strings, fragments, and identifying data in URLs before storage.
- Apply rate limiting and anti-spam controls because a report endpoint can receive requests from any client depending on configuration.

Do not trust a report simply because the payload claims a real browser `userAgent`. Non-browser clients can send spoofed JSON. CSP reports are investigative telemetry, not cryptographic proof of sender identity.

### 5.2. Distinguishing Violations from Successful Exploits

A CSP violation can happen because of:

- Legitimate scripts or resources blocked by policy after a configuration change.
- Browser extensions or client software injecting scripts.
- Legacy inline handlers or `unsafe-eval` calls in the application.
- User-generated content attempting to load resources or run scripts blocked by CSP.
- An actual XSS attempt.

Therefore, classify reports using disposition (`enforce` vs `report-only`), directive, route, release, source category, and frequency. A single violation in `report-only` mode may simply show that the policy is not yet enforced; it does not mean the browser blocked the behavior.

### 5.3. The `securitypolicyviolation` Event

A page can listen to the `securitypolicyviolation` event to aid browser debugging. Event data can still contain URLs/paths and should not be sent raw in bulk to analytics. If sending telemetry, filter fields, cap sizes, and apply appropriate consent and privacy policies.

Client-side events can be forged or blocked before transmission; server-side report endpoints and browser events should not be the sole source for determining incident severity.

## 6. XSS Signals from Sanitizers, Trusted Types, and WAF

Beyond CSP, other defense layers can emit useful signals:

| Source | Signal | Interpretation |
|---|---|---|
| HTML sanitizer | Stripped elements/attributes/URLs | Input did not match policy; not necessarily an exploit |
| Trusted Types | Sink received an untrusted string | A code path bypassed the sanitizer or an injection attempt occurred |
| WAF | XSS rule or suspicious encoding match | Notable request; false positive rate can be high |
| Template/render layer | Unsafe raw HTML sink invoked | Possible regression in code or policy |
| Browser test/DAST | Test payload triggered alert or DOM sink | Verification signal in a test environment, not a production attack |

### 6.1. Recording Sanitizer Events by Category

A sanitizer can emit telemetry when it strips disallowed elements, attributes, or URLs. Record only the action category and policy version, for example:

```json
{
  "event_name": "content.sanitizer.filtered",
  "route_id": "article.comment.create",
  "policy_id": "comment-rich-text-v3",
  "removed_element_count": 1,
  "removed_attribute_count": 2,
  "unsafe_url_count": 1,
  "request_id": "internal-generated-id"
}
```

Do not log input HTML, full output HTML, or dangerous URLs verbatim. Normal user content can contain unsupported markup that gets stripped; escalate alerts only when patterns, volumes, or sources indicate abnormal behavior.

### 6.2. Trusted Types Violations

Trusted Types can expose code paths writing untrusted strings into DOM sinks like `innerHTML`. During rollout, use `report-only` mode to uncover legacy sinks; then fix the code and enforce the policy. Track violations by release, route/component, and policy name, without logging raw DOM content or full stack contexts if they contain sensitive data.

### 6.3. WAF XSS Signals

The WAF can detect payloads containing suspicious encodings or patterns. Do not treat raw rule match counts alone as a measure of defensive success. Record rule ID, route template, action (`blocked`, `logged`, `challenged`), and source classification; do not log the full payload. Correlate with sanitizer/CSP signals to trace sequences belonging to the same request or campaign.

## 7. Correlating Across Signal Sources

A single request can generate multiple events: an edge parser rejection, a WAF match, an application validation error, and a subsequent CSP report. Investigation becomes very difficult if each system uses different IDs or unsynchronized timestamps.

Correlation design:

- Generate an internal request ID at ingress; do not trust raw client-supplied request IDs.
- Propagate the ID across proxies and services per contract and include it in logs/traces.
- For browser CSP reports arriving after the original request, use a separate report event ID; do not assume the original request ID is always present.
- Use release/build ID, route ID, and policy version to correlate with recent changes.
- Synchronize system clocks and keep the report receipt timestamp separate from any client-declared timestamp.
- Correlate using multiple bounded attributes rather than relying solely on IP or user-agent.

Correlation IDs are not credentials and must never contain emails, tokens, or personal data. When a definitive link is missing, mark the relationship as inferred rather than asserting two events came from the same request.

## 8. Alerting: From Metrics to Action

Actionable alerts must describe the signal, threshold, scope, and initial response action. Avoid alerting on every parser rejection; avoid alerting solely on a single CSP report.

### 8.1. Example Detection Rules

| Signal | Suggested Condition | Initial Priority | Investigation |
|---|---|---|---|
| Parser error spike | `MALFORMED_*` rate exceeds baseline on one or more routes | Medium | Check deployments, client versions, source distribution, and edge/origin parsers |
| Framing mismatch | Edge rejected, yet application recorded the same case/request | High | Check proxy chain, connection reuse, and parser desynchronization |
| Concentrated XSS/WAF signals | Multiple rule matches/unsafe URLs on the same route or source in a short window | Medium/High | Inspect raw data in an isolated store if authorized, along with policy and sanitizer outcomes |
| New CSP enforce violations | `script-src`/`object-src` violations rise after a release | Medium | Distinguish regressions, extension noise, and user input |
| CSP report-only noise | Violation reports increase while policy is not yet enforced | Low/Medium | Triage policy rollout; do not treat as a successful exploit |
| Parser-related 5xx | `500`/`502`/`503`/`504` rise alongside parse/serialization exceptions | High | Check dependencies, parser versions, memory/CPU, and recent rollouts |
| Validation spike from one client class | `400`/`422` rise after an API version change | Medium | Check compatibility and client rollout before blocking |

Specific numerical thresholds must be derived from your system's traffic baselines and SLOs. Use time windows, minimum sample counts, and rate ratios to prevent alerts caused by a handful of requests on low-traffic endpoints.

### 8.2. Reducing False Positives and Alert Fatigue

- Group by error code, route, release, and source class.
- Deduplicate repeated events within the same request/report.
- Maintain suppression windows for known rollouts or tagged test traffic.
- Separate `report-only` from `enforce`.
- Use confidence levels; a WAF match is a signal, whereas a parser differential or confirmed unsafe sink warrants higher priority.
- Assign an owner and runbook to every alert.

Do not disable detection entirely due to false positives. Tune rules, enrich context, or refine the event schema so alerts remain actionable.

## 9. Dashboards and Metric Cardinality

Dashboards should quickly answer: which error is rising, on which route, from which release, in which component, and whether users are impacted.

Useful panels:

1. Request volume and 4xx/5xx rates by service/route.
2. Parser rejections by parser/error category/source component.
3. Body/header size distributions and parse latency percentiles.
4. WAF actions and rule categories by route.
5. CSP violations by directive/disposition/release.
6. Sanitizer filtering by policy version and category.
7. Trusted Types violations by release/component.
8. Gateway/upstream errors, timeouts, and connection resets.

Keep metric label cardinality low. Never use raw URLs, queries, request IDs, user IDs, emails, IPs, or blocked URIs as labels. High-cardinality values belong in events/logs with separate access controls and retention, or should be grouped into buckets.

## 10. Triage Workflow for Anomalous XSS or Parser Signals

An initial response workflow can follow these steps:

1. **Identify the source:** parser, WAF, CSP, sanitizer, Trusted Types, or response error.
2. **Assess scope:** route, release, service, environment, timing, and request/report counts.
3. **Correlate events:** use internal request IDs, trace IDs, release IDs, and policy versions where evidence exists.
4. **Evaluate false positives:** frontend changes, browser extensions, report-only rollouts, client compatibility, or internal scanners.
5. **Inspect controls:** parser configs, schemas, sanitizer policies, CSP, output sinks, proxy normalization, and authorization.
6. **Mitigate:** disable unnecessary integrations, roll back releases, tighten allowlists, or block high-confidence patterns through the change process.
7. **Preserve evidence:** save redacted events, configurations, and versions; never paste sensitive payloads into public tickets or chats.
8. **Prevent regression:** reproduce in a lab using synthetic fixtures, add tests, and monitor after deploying the fix.

If raw secrets are discovered in logs or reports, treat it as a disclosure: restrict access, delete or redact per retention procedures, rotate/revoke credentials as needed, and investigate where the data was forwarded.

## 11. Protecting the CSP Report Endpoint

CSP report endpoints typically accept POST requests from browsers and are vulnerable to spam. Treat them as a public input surface with controls equivalent to other API endpoints.

- Accept only configured content types and report formats.
- Limit request body size, report count per batch, and field lengths.
- Parse using a standard JSON parser; validate against a schema after parsing.
- Never dereference or fetch `blocked-uri`, `source-file`, or any URL supplied by a report.
- Redact queries/paths per policy before storing or displaying.
- Rate limit across low-cardinality dimensions; avoid relying solely on single IP addresses.
- Do not require browsers to send session cookies; the endpoint needs no account privileges.
- Do not return details about other reports or internal system state.
- Apply appropriately short retention and restricted access for security/operations teams.

The report endpoint must never reflect the report body in the response or HTML dashboard. When viewing reports, render fields as encoded text; display URLs only after filtering and context-appropriate escaping.

## 12. Structured Event and Metric Examples

A parser rejection can be recorded as follows:

```json
{
  "event_name": "input.parser.rejected",
  "timestamp": "2026-12-12T12:00:00Z",
  "service": "profile-api",
  "environment": "production",
  "request_id": "8b6c4a34-3e30-4a87-b9e8-4b4f0d5e3d11",
  "route_id": "profile.update",
  "source": "application",
  "parser": "json",
  "error_code": "DUPLICATE_KEY",
  "http_status": 400,
  "body_bytes": 812,
  "release": "2026.12.12.3"
}
```

The corresponding metric can increment a counter with bounded labels:

```text
parser_rejections_total{
  service="profile-api",
  route="profile.update",
  parser="json",
  error_code="DUPLICATE_KEY",
  source="application"
}
```

Do not put `request_id` in metric labels. The example JSON event contains only summary metadata; it does not contain raw bodies or rejected field values.

## 13. Testing Monitoring and Auditing

Do not test only that the application returns the right error. Verify that events are emitted with the correct schema, do not leak input, and trigger alerts as expected.

| Test Case | Expected Result |
|---|---|
| Malformed JSON | Parser event emitted with stable error code; raw body not logged |
| Oversized body | Size-limit event/metric emitted; body not buffered fully before rejection |
| Unknown field | Filtered category/field path logged; field value not stored |
| Duplicate header/framing mismatch | Edge and application events can be correlated; alerted per rule |
| CSP enforce violation | Report endpoint safely parses/limits and event records disposition/directive |
| CSP report-only violation | Clearly marked report-only, not flagged as a blocked exploit |
| Sanitizer strips URL/attribute | Policy ID and category logged; raw HTML/URL not logged |
| Trusted Types violation | Event tagged with release/component; sensitive DOM content not logged |
| 4xx spike from client rollout | Dashboard distinguishes validation/auth from server failures |
| 5xx spike from dependency | Alert classifies upstream/gateway and points to owner/runbook |
| Log injection payload | Structured logger preserves record boundaries; no forged lines created |
| Cardinality test | No labels generated from request IDs, raw paths, or user IDs |
| Report spam | Rate limits and body limits protect the CSP endpoint |
| Retention/access | Events retained for configured duration and accessible only to authorized roles |

### 13.1. Automated Redaction Verification

Create fixtures containing synthetic tokens, cookies, emails, passwords, query secrets, CR/LF sequences, and HTML payloads. After running them through the parser, error handler, sanitizer, and CSP report pipeline, scan log/event outputs to confirm none of the sensitive values appear. Use synthetic secrets with dedicated markers for testing; never use real credentials.

### 13.2. End-to-End Alert Verification

In staging, emit a synthetic sequence of events to confirm metrics increment, dashboards display the right categories, alerts are grouped/deduplicated, and runbooks point to the right owners. After testing, purge or expire the test data according to environment retention rules.

## 14. Common Implementation Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Logging raw parser exceptions | Leaks inputs, paths, or sensitive data | Stable error codes and filtered diagnostics |
| Turning every 4xx into a security alert | Alert fatigue, real signals buried | Classify by code, route, baseline, and source |
| Treating every CSP report as successful XSS | False positives and flawed triage | Distinguish enforce/report-only, directives, and context |
| Trusting CSP reports as browser-authenticated | Attackers can send spoofed reports | Treat reports as untrusted input; validate/rate limit |
| Logging blocked URIs/raw HTML | Leaks queries, tokens, or user content | Redact and log categories instead of raw values |
| Using request IDs as metric labels | Cardinality and cost spike sharply | Keep IDs in events/logs/traces only |
| Monitoring only 5xx | Misses parser probing, XSS attempts, and policy violations | Monitor parsers, responses, and browser security signals |
| Omitting release/policy version correlation | Hard to spot post-deploy regressions | Attach build IDs and schema/sanitizer/CSP policy versions |
| Leaving CSP report endpoints unbounded | Spam, resource exhaustion, and log amplification | Enforce body/count limits, rate limits, and retention |
| Rendering reports as HTML in dashboards | Report payloads can cause stored/reflected XSS in dashboards | Render as text, context-encode, and validate URLs |

## 15. Implementation Checklist

- [ ] Distinct event taxonomies exist for parser rejections, response errors, and XSS signals.
- [ ] Event schema includes timestamp, service, environment, internal request ID, route ID, source, error code, and release.
- [ ] Raw bodies, cookies, Authorization headers, passwords, tokens, HTML, and file contents are never logged.
- [ ] Parser errors are classified across HTTP framing, JSON/XML/form/multipart, and schema validation.
- [ ] Response errors keep HTTP status codes and application error codes separate.
- [ ] Dashboards track ratios, baselines, latency, and release changes rather than raw counts alone.
- [ ] CSP report endpoint enforces content-type/schema/body/count limits, rate limits, and redaction.
- [ ] CSP `enforce` is separated from `report-only`; a single report is not treated as proof of a successful exploit.
- [ ] Sanitizer/Trusted Types/WAF signals are logged by category and policy version.
- [ ] Correlation IDs are generated at the trust boundary and contain no PII/secrets.
- [ ] Metric labels maintain low cardinality; no raw URLs, request IDs, or user IDs.
- [ ] Alerts use baseline-driven thresholds, deduplication, owners, and runbooks.
- [ ] Log viewers/dashboards escape content according to HTML/CSV/terminal contexts.
- [ ] Tests cover redaction, log injection, parser mismatches, CSP report spam, and end-to-end alerting.
- [ ] Access control, retention, auditing, and incident handling apply to telemetry.

Monitoring parser errors, response errors, and XSS signals helps operations teams spot anomalous requests, parser/schema regressions, CORS/CSP misconfigurations, or XSS risks before they escalate into major incidents. Design structured events, classify by semantics, correlate via safe internal IDs, and alert against baselines. Treat every report and payload as untrusted input, bounding and redacting before storage; telemetry is only beneficial when it does not become a new data-leakage vector.
