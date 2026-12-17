# Non-Leaking Logging and Monitoring Flows

Logs, metrics, traces, and security events help operations teams understand how requests traverse the system, spot parser errors, investigate incidents, and track the effectiveness of security controls. Yet telemetry is often shipped to multiple systems, retained longer than business data, and accessed by many people or tools. If raw requests, headers, exceptions, or rejected payloads are recorded verbatim, observability pipelines themselves can leak tokens, passwords, personal data, XSS payloads, or sensitive files.

**Non-leaking logging and monitoring flows** mean designing telemetry pipelines so data is minimized and classified right at the source, redacted prior to serialization or forwarding, restricted to fields with clear operational purpose, and protected across collectors, storage, dashboards, and exports. Never rely on a filter at the end of the pipeline to rescue sensitive data already written in multiple places.

The core principle is to record *events and control outcomes*, not copy full inputs. For example, logging `JSON_DUPLICATE_KEY` and body byte count is more useful than logging raw JSON containing a password. Logging `UNSAFE_URL_SCHEME` is more useful than logging a full URL containing a query token. When deep investigation is required, use a separate evidence workflow with approval, restricted access, and clear retention bounds.

## 1. Identify What Data Can Leak

Untrusted input shows up in more places than just request bodies. Before designing logging, inventory data sources and all systems receiving telemetry.

| Source | Risky data examples | Risk if logged |
|---|---|---|
| HTTP headers | `Authorization`, `Cookie`, `Set-Cookie`, API keys, custom tokens | Session hijacking, API access, credential exposure |
| URLs | Query tokens, emails, search terms, identifiers in paths | Leakage via access logs, proxy logs, referrers, and analytics |
| Request bodies | Passwords, payment info, user content, file metadata | PII, secrets, or malicious payload exposure |
| Parser/validator errors | Exceptions containing raw values, offsets, input fragments | Echoing sensitive input or log injection |
| File uploads | Filenames, EXIF, document metadata, file contents | Exposing personal info, malware samples, or private content |
| Authentication context | Session IDs, access tokens, refresh tokens, credential claims | Account takeover or identity disclosure |
| Trace context/baggage | User IDs, tenants, emails, or arbitrary metadata | Propagating data across many services and vendors |
| Browser security reports | `blocked-uri`, `document-uri`, `source-file`, query strings | Spoofed reports, dashboard XSS, URL leakage |
| Application exceptions | SQL, filesystem paths, stack traces, object dumps | Exposing internal architecture and input values |
| Monitoring labels | Raw paths, user IDs, request IDs, IPs | High cardinality and creating copies of sensitive data |

### 1.1. Classify Before Recording

Every field must be placed into a category:

- **Public/operational:** route template, HTTP method, status code, parser type, release ID.
- **Internal metadata:** service name, policy version, dependency name, error category.
- **Personal data:** email, phone, IP, user/tenant identifier, or data linkable to an individual.
- **Secret/authentication data:** passwords, cookies, session IDs, access/refresh tokens, API keys, private keys.
- **User content:** comments, search text, HTML, JSON bodies, filenames, or file contents.
- **Security evidence:** data preserved for investigation that may contain sensitive content.

Classification must consider semantics and linkability. A random request ID is not a password, yet a stable ID used to track a person across systems can become a pseudonymous identifier. A URL without an obvious token may still hold an email or health info in its query string.

### 1.2. Establish a Purpose for Every Field

Before adding a field to a log event, answer three questions:

1. Which failure detection, SLO measurement, or investigation scenario does this field serve?
2. Can it be replaced by an enum, category, length, count, route ID, or controlled hash?
3. Who needs access, for how long, and which vendors may receive this field?

If a field's purpose and audience cannot be stated, do not record it by default. "Might be useful later" is not a sufficient justification for copying raw input into telemetry.

## 2. Designing a Safe Telemetry Pipeline

A sound pipeline applies multiple control layers. The first is where the application builds the event; subsequent layers cover serialization, transport, collectors, storage, queries/dashboards, and exports.

```mermaid
flowchart LR
    A[Untrusted request/input] --> B[Parser and application]
    B --> C[Event builder: allowlist fields]
    C --> D[Redaction and size limits]
    D --> E[Structured serializer]
    E --> F[Authenticated telemetry transport]
    F --> G[Collector validation and filtering]
    G --> H[Access-controlled storage]
    H --> I[Dashboard / alert / export]
    I --> J[Context-safe rendering and audit]
```

At every step, forward only necessary data. Redaction at the event builder protects both local logs and all downstream destinations. Collectors should still validate and filter because producers can have bugs or emit from older versions, yet collectors must never be the first line seeing secrets.

### 2.1. Allowlist Event Fields

Construct events from explicitly defined fields rather than serializing full requests, responses, or runtime objects.

```ts
logger.info({
  event_name: 'input.validation.rejected',
  request_id: requestContext.requestId,
  route_id: 'profile.update',
  parser: 'json',
  error_code: 'UNKNOWN_FIELD',
  http_status: 400,
  body_bytes: requestBodyLength,
  release: buildInfo.releaseId
}, 'Request rejected by schema validation');
```

This example logs bounded categories and metadata. Do not attach `req.headers`, `req.body`, `req.cookies`, `error.message`, or whole user objects to events just to "have full context."

### 2.2. Redact Before Serialization and Transport

Redaction should occur when constructing the event, before the serializer converts objects into JSON or text. Filtering only after writing to a file means sensitive data may already exist on local disk, stdout collectors, crash dumps, or other forwarders.

One effective pattern is defining typed log DTOs permitting only safe fields. Do not rely solely on a list of field names like `password`, because secrets can hide under other names (`credential`, `auth`, `tokenValue`) or inside nested objects. Combine field allowlists, schema classification, and redaction rules for special fields.

### 2.3. Every Destination Is a Separate Sink

An application may ship the same event to stdout, files, SIEM, APM, error trackers, data lakes, or vendor analytics. Inspect every destination, including temporary copies, retry queues, dead-letter queues, and backups. Protecting one sink does not protect all others.

Do not push raw input into a message queue intending to "redact it once it reaches the collector." Queues, retries, and dead-letter queues often have long retention and broader access than expected.

## 3. Structured Logging and Log Injection

Structured logging preserves record boundaries and enables per-field analysis. Yet structured loggers only protect serialization within their format; they do not decide which fields are safe to record, redact secrets, or secure every downstream dashboard.

### 3.1. Avoid Concatenating Raw Input into Messages

Never log by interpolating untrusted data into message strings:

```ts
// Unsafe: input may contain CR/LF or misleading content.
logger.info(`request failed: ${externalRequestId} ${rawPath}`);
```

Input with CR/LF, delimiters, or spoofed timestamp/level sequences can forge log entries in text logs. Raw paths can also contain query tokens or PII.

Use separate fields with bounded values instead:

```ts
logger.warn({
  event_name: 'request.rejected',
  request_id: requestContext.requestId,
  route_id: 'document.download',
  error_code: 'INVALID_REQUEST_TARGET'
}, 'Request rejected');
```

### 3.2. JSON Serialization Is Not Redaction

A JSON serializer escapes quotes, backslashes, and control characters per JSON grammar, preventing input inside a string value from injecting extra JSON fields or records. However, the serializer still outputs secrets verbatim if the application passes a password or token in a field. Allowlisting and redaction must happen before serialization.

Once JSON logs reach HTML dashboards, CSV exports, or terminals, each sink brings its own output rules. Dashboards must render content as text and HTML-encode it; CSV exports must defend against formula injection; terminal viewers must handle control characters. Never treat "logs are JSON" as safe everywhere.

### 3.3. Application Controls Field Names and Event Names

Never let clients choose field names, severity levels, or event names. If an attacker controls `level=error`, `event=admin.login.success`, or dynamic keys in log objects, analysis tools can misinterpret events. Use application-defined enums or constants.

## 4. Redaction for Headers, URLs, and Bodies

Redaction should operate on data structures rather than relying solely on regexes over a finished log string.

### 4.1. HTTP Headers

By default, do not log values of sensitive headers:

- `Authorization` and proxy authentication headers.
- `Cookie` and `Set-Cookie`.
- API keys or custom credential headers.
- CSRF tokens if linkable to a session.
- Headers carrying PII or arbitrary client-supplied data.

If header analysis is needed, log allowlisted header names, presence/absence, or categorized metadata. For instance, log `authorization_present=true` instead of the bearer token. If the scheme is needed, log `Bearer` or `Basic` without the trailing credential.

### 4.2. URLs, Paths, and Queries

Do not log full URLs by default. Use route templates, methods, and statuses:

```text
route_id=account.password_reset
method=POST
status=204
```

If query metadata is needed, log allowlisted parameter names and counts, not values. For sensitive parameters, log `reset_token_present=true` or `query_redacted=true`. Avoid logging fragments or client-supplied URLs into dashboards without encoding.

Paths can also carry sensitive data like emails or account numbers. Route templates reduce leakage and cardinality. When investigating a specific resource, use classified internal identifiers with separate access controls.

### 4.3. Request/Response Bodies

By default, do not log raw request or response bodies. On validation failures, log:

- Parser/schema ID and version.
- Error category and error count.
- Filtered field paths, provided field names are non-sensitive.
- Body byte count and size bucket.
- Route ID, release, and internal request ID.

Never log field values, passwords, tokens, payment data, health data, user-generated HTML, or file contents. For responses, never serialize entire domain objects, which may contain internal fields not authorized for client disclosure.

### 4.4. File Uploads and Content Inspection

File metadata can be sensitive. Filenames can reveal user names or local paths; EXIF can reveal GPS/device metadata; documents can hold authors, revision histories, or embedded content. Log file category, byte count, scanner result code, and quarantine ID instead of filename/path/raw file.

If a file must be preserved as evidence, store it in a separate, non-public quarantine store with checksums, access auditing, encryption, and retention. Never attach raw files directly to log events or general tickets.

## 5. Handling Parser Errors and Exceptions Without Echoing Input

Parser exceptions are convenient for debugging yet often include input fragments, filenames, schema paths, or internal paths. Never forward verbatim `error.message` to clients or widely accessible logs.

### 5.1. Map Exceptions to Stable Error Codes

```ts
type ParseFailureCode =
  | 'MALFORMED_JSON'
  | 'DUPLICATE_KEY'
  | 'BODY_TOO_LARGE'
  | 'UNSUPPORTED_ENCODING'
  | 'SCHEMA_MISMATCH';

function toSafeParseEvent(error: unknown) {
  const code = classifyParserError(error) as ParseFailureCode;
  return {
    event_name: 'input.parser.rejected',
    error_code: code,
    parser: 'json'
  };
}
```

`classifyParserError` must map known error types to an enum and collapse unrecognized failures into a generic category. Never spread or auto-serialize exception objects into events.

### 5.2. Stack Traces in Controlled Locations

Stack traces may be needed for unexpected internal failures. Record them in error monitoring systems with appropriate access restrictions—never return them to clients. Before shipping, inspect exception context so request bodies, environment variables, SQL parameters, or object dumps are excluded. Disable or restrict local variable capture if the APM/error tracker offers it.

Rate-limit or sample repeated errors so one malicious input cannot generate millions of identical stack traces, while keeping aggregate counters so frequency signals are preserved.

### 5.3. Do Not Log Whole Runtime Objects

Never use `JSON.stringify(req)`, `logger.error({ request: req })`, or serialize entire domain entities. Objects can contain circular references, credentials, internal state, ORM metadata, and nested user input. Construct a fresh event DTO with a field allowlist.

## 6. Correlation IDs, Trace Context, and Baggage

Request IDs and trace contexts tie events across services, yet they can also be caller-controlled or carry unnecessary data.

### 6.1. Generate Internal IDs at the Trust Boundary

Ingress should generate a random request ID with a fixed format and length. If a client sends `X-Request-ID`, store it in a separate external field after validation only if genuinely needed—never let it overwrite the internal ID. Do not use emails, user IDs, IPs, or detailed timestamps as correlation IDs.

Propagate IDs across proxies/services using a typed request context. Avoid re-reading raw headers at every layer and avoid interpolating IDs into free-form messages. Correlation IDs are for locating events, not credentials or proof of authorization.

### 6.2. Trace Context

Use a maintained OpenTelemetry/W3C propagator library to parse `traceparent` and `tracestate`. A syntactically valid trace ID does not prove the caller is trusted; the trust boundary may continue or start a new trace per policy.

`baggage` can propagate key/value pairs across many services. Never place tokens, emails, account numbers, or personal data into baggage. Allowlist needed keys, bound total bytes/members, and never log entire baggage by default.

### 6.3. Avoid High-Cardinality Metrics

Never use request ID, trace ID, user ID, email, raw URL, or IP as metric labels. Metrics require bounded label sets such as route ID, parser type, error code, status class, and service. Investigation details belong in access-controlled events/logs, not time-series metric labels.

## 7. Monitoring: Measure Signals Instead of Storing Payloads

Good monitoring uses counters, histograms, and categories to observe behavior without copying inputs.

| Metric | Measured data | Suggested safe labels |
|---|---|---|
| `parser_rejections_total` | Requests rejected by parsers | Service, parser, error code, route ID |
| `validation_failures_total` | Schema/domain validation failures | Schema version, rule category, route ID |
| `http_responses_total` | Responses by status | Service, method, route ID, status |
| `request_body_bytes` | Body size distribution | Route ID, content-type category |
| `parse_duration_seconds` | Parse/validation latency | Parser, route, outcome |
| `sanitizer_filtered_total` | Times sanitizer stripped content | Policy ID/version, category |
| `csp_violations_total` | CSP violations by directive/disposition | Policy ID, directive, enforce/report-only |
| `redaction_failures_total` | Redaction/serialization failures | Service, logger, error category |
| `telemetry_dropped_total` | Events dropped due to quota/transport | Destination, reason category |

Never attach raw field values to metrics. For validation error counts, measure total errors and error categories without storing individual rejected values.

### 7.1. Track Rates and Baselines

Absolute event counts typically grow with traffic. Monitor ratios over total requests, latency percentiles, size buckets, release IDs, and source categories. Alert on anomalous deviations from baseline rather than firing on every single invalid input.

For instance, a parser rejection spike after deployment may indicate a new schema incompatible with legacy clients; a simultaneous spike in malformed headers from diverse sources may indicate probing. Rising `redaction_failures_total` warrants high priority because data policies may no longer be enforced.

### 7.2. Controlled Sampling

Sampling reduces trace/log costs without discarding all security signals. Success traces can be sampled at lower rates while maintaining aggregate counters and always recording compact metadata events for critical error categories. Never base sampling decisions on raw input or secrets.

During an active incident investigation, sampling may be temporarily increased for specific services/routes with an owner, expiration time, and volume cap. Never enable full request body capture as a default setting.

## 8. CSP Reports and Security Events Are Untrusted Input

CSP reports, WAF event callbacks, and browser telemetry can originate from clients or external parties. Report payloads must be parsed, validated, bounded, and redacted just like any public request.

Fields such as `document-uri`, `blocked-uri`, `source-file`, and `referrer` can contain paths/queries. Never fetch URLs found in reports; never render reports raw inside HTML dashboards; never treat a report as proof a genuine browser sent it.

Record only filtered attributes:

```json
{
  "event_name": "browser.csp.violation",
  "policy_id": "web-app-csp-v4",
  "directive": "script-src",
  "disposition": "enforce",
  "blocked_resource_category": "external-script",
  "route_id": "account.settings",
  "release": "2026.12.12.2"
}
```

Do not log raw `blocked-uri` or the full report. Use categories for analysis, and retain additional redacted metadata only for an approved investigation purpose.

## 9. Protecting Collectors, Storage, and Dashboards

Strong application-side redaction still requires controls where telemetry is received and stored.

### 9.1. Transport and Collectors

- Authenticate telemetry producers using workload identities/mTLS or suitable mechanisms.
- Encrypt transport and authenticate destinations.
- Permit only registered schemas/event names; reject unknown or oversized fields per policy.
- Bound event size, batch size, queue depth, and retries.
- Segregate tenant/service streams where access permissions differ.
- Prevent public clients from writing directly into internal indices.
- Enforce dead-letter policies that do not retain sensitive payloads indefinitely.

Collectors should validate schemas and check redaction as defense-in-depth. If a prohibited field is detected, drop the event or route to controlled quarantine; never copy the raw event into multiple logs while reporting the error.

### 9.2. Storage, Retention, and Backups

Set retention based on purpose and sensitivity rather than keeping all logs indefinitely. Enforce encryption at rest, access control, access auditing, and backup/replica management. Expire or purge data under the same policy across primary indices, cold storage, exports, and backups wherever feasible.

Logs can still contain sensitive data even after certain fields are redacted. Treat telemetry as a classified data store, not harmless scratch files.

### 9.3. Dashboards and Exports

Dashboards often render content derived from users or browser reports. Render fields as HTML-encoded text; never inject reports into `innerHTML` or raw templates. On CSV exports, neutralize cells that spreadsheets could interpret as formulas. In terminal viewers, handle control characters. When turning event URLs into links, parse and enforce scheme/host allowlists first.

Do not grant every developer read access to every index. Use roles scoped by service/environment, dedicated permissions for security evidence, and audit queries/exports. Exports should log actor, scope, justification, and timestamp.

## 10. Redaction Policies and Drift Control

Redaction should be a versioned, owned policy. Prohibited field lists must be updated whenever APIs add fields or authentication flows change.

### 10.1. Field Classification and Policy Versioning

Policy example:

```yaml
policyId: application-telemetry-v3
default: allowlisted-fields-only
redact:
  headers:
    - authorization
    - cookie
    - set-cookie
  bodyFields:
    - password
    - accessToken
    - refreshToken
    - paymentCard
limits:
  eventBytes: 16384
  stringBytes: 512
  nestedDepth: 5
ownership:
  owner: platform-security
review:
  nextReview: "YYYY-MM-DD"
```

This is an illustrative manifest; adapters must enforce schemas and field paths accurately per event type. `default: allowlisted-fields-only` means fields outside the log schema are not automatically serialized. Do not rely on a single regex to hunt for secrets across arbitrary payloads.

### 10.2. Redaction at Source and Collector

The source must strip sensitive fields before writing or transmitting. Collectors can apply supplementary rules for legacy schemas, unupgraded services, or unanticipated fields. Both layers should share the same policy version or compatible mappings to prevent divergent outcomes.

If redaction fails, never fall back to emitting the raw event. Depending on telemetry type, drop the event, emit a safe metadata-only event, or route to a payload-free quarantine. Increment `redaction_failures_total` to surface failures of the protective layer itself.

### 10.3. Detecting Drift

Periodically compare:

- Event schemas in code against the schema registry.
- Deployed redaction policy versions against approved versions.
- Running services/releases against inventory.
- Actual destinations against the collector allowlist.
- Dashboard/export permissions against role policies.
- Actual retention against approved periods.

New fields must never automatically appear in logs simply because a request object was expanded. Log schemas must be reviewed independently of API response schemas.

## 11. When Detailed Evidence Must Be Retained

Cases exist where payloads or artifacts must be kept to investigate fraud, malware, or incidents. This is a specialized evidence workflow, not everyday logging.

Before collecting:

1. Define purpose, scope, data to retain, and approval authority.
2. Prefer minimal samples or reproducible synthetic fixtures over raw user data.
3. Store in an isolated, encrypted repository with case-scoped access permissions.
4. Record checksum, source, receipt timestamp, and chain-of-custody metadata.
5. Never render/execute files or HTML; analyze inside appropriate sandboxes.
6. Set explicit retention, legal hold, and deletion criteria.
7. Audit every access, export, or transfer.

Never send raw payloads through tickets, chat, email, or general dashboards. When sharing is needed, produce redacted copies or references to the access-controlled evidence store.

## 12. Testing Logging and Monitoring Flows

Tests must prove sensitive data does not appear anywhere in the pipeline—not just in the logger's first message.

### 12.1. Redaction Test Fixtures

Create synthetic fixtures containing distinct markers for:

- `Authorization: Bearer TEST_SECRET_MARKER`.
- Synthetic cookie/session markers.
- Synthetic passwords and refresh tokens.
- Synthetic emails/phones and query tokens.
- HTML/XSS markers and CR/LF.
- Filenames/paths carrying synthetic info.
- Nested objects containing sensitive keys.

Run fixtures through parsers, validation failures, exception handlers, loggers, queues, collectors, storage, and exports. Scan outputs to confirm sensitive markers never appear in unauthorized destinations. Never use real credentials in tests.

### 12.2. Test Matrix

| Test | Expected outcome |
|---|---|
| Valid request | Event contains only allowlisted metadata |
| JSON/schema parser rejection | Error code/category present; no raw body or fragment |
| Authentication failure | No tokens/cookies logged; only scheme/presence if needed |
| URL containing query secret | Logs use route ID; query value does not appear |
| CR/LF in input | Does not forge log records or inject unexpected lines |
| Nested secret field | Redaction/allowlist prevents field from entering event |
| Exception containing raw value | Mapper does not serialize arbitrary exception messages |
| CSP report with URL/query | Report endpoint bounds and stores redacted categories |
| High-cardinality input | Metrics do not create labels from request ID/raw path/user ID |
| Collector receives non-schema field | Event is rejected/dropped/quarantined per policy |
| Redaction component fails | No fallback to raw event; safe failure metric emitted |
| Dashboard/export | HTML/CSV/terminal render safely |
| Retention expiry | Events and replicas expire per policy |
| Access/export audit | Access to sensitive telemetry is logged |

### 12.3. Post-Deploy End-to-End Verification

Send test requests with synthetic markers through staging, then inspect every destination: application logs, proxy logs, APM, trace backends, SIEM, error trackers, dashboards, retry queues, and exports. Confirm markers appear only in controlled test harnesses and never in shared indices.

Re-test after adding middleware, swapping loggers, upgrading parsers, changing APM agents, modifying collectors, or onboarding new vendors. Changes unrelated to logging can still cause request objects to be serialized more broadly.

## 13. Alerting and Incident Response for Leakage

Signals to alert on include:

- Secret markers or prohibited fields appearing in telemetry scans.
- Spikes in redaction failures or collector schema rejections.
- Event sizes, queue depths, or dropped telemetry exceeding thresholds.
- Services transmitting events to unapproved destinations.
- Unusual access/exports on security evidence indices.
- Metric cardinality growth caused by new labels containing IDs or paths.
- Stored XSS or CSV formula risks detected in dashboards.

When leakage is detected:

1. Identify affected fields, services, releases, destinations, and time window.
2. Stop further leakage: disable field capture or faulty destination per change/incident process.
3. If credentials leaked, revoke/rotate them; never merely delete logs.
4. Restrict access to indices/exports and preserve required audit metadata.
5. Locate copies in queues, backups, cold storage, vendors, and dashboards.
6. Redact/delete per approved retention, privacy, and legal procedures.
7. Notify relevant owners and evaluate disclosure obligations.
8. Fix schemas/policies, add regression tests, and verify after deployment.

Do not indiscriminately wipe all logs if they represent required evidence; coordinate with security/privacy/legal owners to balance evidence preservation with exposure reduction.

## 14. Common Implementation Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Log full requests/responses | Leaks secrets, PII, and user content | Event DTO allowlists and data minimization |
| Redact only after writing | Secrets already landed in local logs/queues/forwarders | Redact at source before serialization |
| Redact solely by field name `password` | Misses tokens/credentials under other names | Schema classification, allowlists, and secret scanning |
| Log raw exceptions | Echoes input, SQL, or filesystem paths | Map to error codes; restrict stack trace sinks |
| Concatenate input into text logs | Log forging via CR/LF/delimiters | Structured logging and separate fields |
| Treat JSON serializer as redaction | Secrets are still serialized verbatim | Strip fields before serialization |
| Use raw URLs as metric labels | Leaks query strings and explodes cardinality | Route templates and categories |
| Put PII into trace baggage | Data spreads across services and vendors | Allowlist baggage and enforce size limits |
| Render CSP reports directly in dashboards | Stored XSS in operations tooling | Validate, redact, and render text per context |
| Forget queues/dead-letter/backups | Data persists outside the primary index | Inventory all replicas and retention |
| Enable global body capture for debugging | Creates a new sensitive data store | Sample metadata; use separate approved evidence store |
| Skip export auditing | No visibility into who downloaded telemetry | RBAC, export audits, and access reviews |

## 15. Implementation Checklist

### At the Event Source

- [ ] Define purpose and classification for every field.
- [ ] Use event DTO allowlists; never serialize full requests/responses/entities.
- [ ] Redact headers, cookies, tokens, passwords, URL queries, and user content before serialization.
- [ ] Use route IDs, error codes, and categories instead of raw inputs.
- [ ] Generate internal request IDs; restrict trace baggage and never use PII as IDs.
- [ ] Bound event bytes, string length, nested depth, and error counts.
- [ ] Use structured logging; never concatenate raw input into messages.

### In the Pipeline and Storage

- [ ] Telemetry transport is authenticated and encrypted.
- [ ] Collectors validate schemas, field allowlists, and size limits.
- [ ] Retry/dead-letter queues do not retain raw payloads outside policy.
- [ ] Storage/backups enforce encryption, RBAC, retention, and access audits.
- [ ] Vendors/destinations are approved with explicit data processing scopes.
- [ ] Dashboards/CSV/terminals/exports handle output per context.
- [ ] Metric labels have low cardinality.

### Monitoring, Audit, and Incidents

- [ ] Metrics track parser rejections, validation, redaction failures, and dropped telemetry.
- [ ] Alerts rely on baselines, owners, and runbooks.
- [ ] CSP/WAF/browser reports are treated as untrusted input and redacted before storage.
- [ ] Policies/schemas have versions, owners, and drift detection.
- [ ] Test fixtures cover secrets, PII, CR/LF, nested fields, and exceptions.
- [ ] End-to-end tests verify all destinations after logger/collector changes.
- [ ] Incident procedures cover revoking secrets, locating replicas, redacting/deleting, and auditing leaks.
- [ ] Detailed evidence has a dedicated store, approvals, access logs, and expiration.

## 16. Conclusion

Non-leaking logging and monitoring flows begin with the decision not to collect unnecessary data. Classify fields, build events from allowlists, redact before serialization, use structured logging, and measure using low-cardinality categories and metrics. Then protect collectors, storage, dashboards, exports, queues, and backups with schema validation, authentication, encryption, access control, auditing, and retention.

When deep investigation is needed, use a dedicated evidence workflow instead of enabling raw request capture for everyone. Test with synthetic markers across the entire pipeline and treat redaction failures as security incidents. Telemetry makes systems safer only when it does not become an uncontrolled repository of dangerous inputs and secrets.
