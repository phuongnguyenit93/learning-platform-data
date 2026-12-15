# Mask PII in logs

## Learning objectives

After completing this lesson, learners will be able to:

- Explain **PII (Personally Identifiable Information)** and directly/indirectly identifiable data; understand why **logs, traces, metrics, crash dumps, and audit events** are also data assets with their own classification, purpose, permissions, and retention.
- Distinguish between **not logging in the first place (data minimization), omission, redaction, masking, tokenization, pseudonymization, keyed fingerprinting, and anonymization**, along with the residual risk of each approach.
- Design a **logging contract with an allowlist**, selecting events, fields, data types, precision, reason codes, correlation IDs, retention periods, and recipients instead of logging whole objects/requests.
- Identify PII and secret leak paths through HTTP headers, query/path parameters, bodies, SQL bind variables, ORMs, stack traces, exception messages, MDC, trace attributes, baggage, metric labels, APMs, message brokers, SDKs, proxies, collectors, and CI logs.
- Place **control points as early as possible** in the application, adding redaction at formatters/collectors/exporters as defense in depth; never mistake an end-of-pipeline regex for a guarantee that all PII is gone.
- Plan around **data inventory, classification, purpose, actor, subject, tenant, action, source version, destination, backup, and retention** within the data protection module.
- Write examples in **Java/Spring Boot, SLF4J, Python, JSON Schema, YAML policy, and OpenTelemetry-style pipelines** to log safe metadata without recording raw payloads or tokens.
- Design **verifiable audit events** without creating additional raw copies of data that needs to be deleted; distinguish operational/debug logs from security audits/evidence.
- Test using **synthetic canaries, contract tests, negative tests, and cross-sink searches**, handling false positives/false negatives and schema drift.
- Respond properly when logs already contain PII: containment, tracing copies, restricting access, rotating secrets when needed, retention/hold review, cleanup, and scoped reporting.

This lesson belongs to the **Logging and telemetry** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module focuses on data classification and minimization from inventory, sensitivity labeling, purpose, and sharing scope to masking, collection restriction, retention, deletion, and protecting logs, copies, and test data across the entire lifecycle. **Masking PII in logs** is not just replacing a few digits with asterisks; it is designing a collect–transform–store–transfer–read–expire chain so telemetry **adequately supports operations** without becoming **a second customer record store**.

## 1. Why are logs a data leak surface?

In an application, logs typically pass through many places:

1. A developer writes `log.debug("request={}", request)`.
2. Frameworks/HTTP clients log URLs, headers, and bodies during debugging.
3. The application runtime logs stack traces and exception messages.
4. The container sends stdout/stderr to a logging agent.
5. The agent collects, parses, enriches metadata, and buffers on disk.
6. The collector forwards to a log platform, APM/SIEM, SaaS, or data lake.
7. Indexing/search/alerts/tickets/dashboards continue creating copies.
8. Log storage maintains snapshots, replicas, cold archives, and backups.
9. Incident exports or CSV downloads create copies on viewers' devices.
10. Retention engines clean up each system under different mechanisms.

**A single write of a raw email, ID document, or token at step 1 can create many copies that are hard to recall later.** While business databases have field-level access and row-level policies, log stores are often accessible to many operational teams and feature powerful search/export tools.

### Incident example

An identity verification app only needs to report why OCR failed. A developer logs:

```text
ERROR OCR failed; request={
  "caseRef":"CASE-DEMO-104",
  "name":"Nguyen Van A",
  "email":"demo.user@example.test",
  "identityDocumentImage":"<BASE64_DOCUMENT_PLACEHOLDER>"
}
```

The example data is synthetic. In production, however, if real requests are dumped, the entire document image can appear in the console, collector, alerts, and backups.

A more useful operational event:

```json
{
  "event": "ocr_processing_failed",
  "caseRef": "CASE-DEMO-104",
  "jobRef": "JOB-DEMO-104",
  "failureStage": "PROVIDER_RESPONSE",
  "reasonCode": "OCR_TIMEOUT",
  "retryable": true,
  "durationMs": 1240
}
```

Even though `caseRef` is an opaque ID, it can still be linked to a subject; it requires scope, permissions, purpose, and retention, and must not be assumed anonymous.

## 2. PII and sensitive data in telemetry

**PII** is information that can identify or be linked to an individual directly or indirectly, depending on context and applicable regulations.

| Category | Example data | Why review in logs? |
| --- | --- | --- |
| Direct identifiers | Name, email, phone number, ID number | Can identify a person |
| Indirect identifiers | IP, device ID, account ref, location, session ID | Can link across datasets/granularity |
| Financial data | Account number, payment info, transactions | Exposes transactions/owners |
| Verification data | Document images, OCR text, face image, signature | Very hard to recall once logged |
| Behavioral data | URL, search history, appointments, actions | Can reflect personal activities |
| Health/other sensitive data | Diagnoses, notes, personal attributes | Risk increases by context |
| Linkable variables | Customer ID, stable hash, order ID, tenant-case refs | Joined to re-identify |
| Free text | Ticket content, user comments, AI prompts | May contain any PII |
| Files/metadata | Filename, EXIF, request path, object key | May embed name/email/ID |
| Secrets (not necessarily PII) | Password, API key, session cookie, bearer token, private key | Can grant access to data |

**PII masking and secret redaction have overlapping but non-identical goals.** A token that is not personal data in every context still **must not be logged** because it enables authentication. For secrets, prioritize **complete omission or full redaction**, not last-four masking as used for phone numbers.

### Classification at the source

Use a label scheme such as `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` per organizational policy, adding data categories and purposes when needed. Labels must propagate to derived copies: trace attributes, log events, log archives, alerts, test data, and provider copies. Do not downgrade classification merely because data was converted from JSON to text.

## 3. “Mask” vs. “Redact” vs. “Do not log”

| Technique | Example | Characteristics |
| --- | --- | --- |
| **Omit** | No `email` field in the event | Safest and least data if field is unnecessary |
| **Full redact** | `email: "[REDACTED]"` | Shows field existed without exposing value |
| **Partial mask** | `phone: "***-***-12"` | Still exposes part of value; use only with purpose |
| **Tokenize** | `subjectRef: "SUBJ-7QK"` | Value can be looked up back in a vault |
| **Pseudonymize** | Replace identity with linkable ID | Still carries re-identification capability |
| **Keyed fingerprint** | HMAC under controlled key/namespace | Supports correlation when truly needed; still has linkage risk |
| **Aggregate** | `affectedRecordsCount: 12` | Reduces granularity; still evaluate small groups |
| **Generalize** | `ipRegion: "region-1"` | Reduces precision; inference still possible |
| **Anonymize** | Transformation meeting context-specific anonymity criteria | Not automatically achieved by masking/hashing |
| **Encrypt** | Encrypt logs at rest/in transit | Authorized decryptors still see raw; does not replace minimization |

### Priority rule

**Do not log -> log metadata/aggregates -> full redaction -> scoped tokenization -> partial masking only if truly needed and approved.**

Do not write an “anonymize email” function that merely replaces `j***@domain.com`; the domain remains, allowing guessing and linkage. Even `[REDACTED]` in output does not prove the raw value never passed through the logger/queue/collector beforehand.

## 4. Log purpose must be defined upfront

Common purposes:

- **Operations:** detect timeouts, retries, dependency errors, latency.
- **Security:** monitor login failures, denied actions, privilege changes.
- **Audit:** prove who performed which action within which scope and its outcome.
- **Resilience:** analyze backlogs, storage, job states, and restores.
- **Product quality:** assess error frequencies by type.
- **Grounded investigation:** restricted evidence set with dedicated owner and retention.

A practical question: **“To know whether the service timed out, why do we need to log full name, email, and document images?”** If there is no task-tied answer, drop those fields.

### Necessity matrix

| Purpose | Useful metadata | Usually unnecessary data |
| --- | --- | --- |
| OCR timeout | jobRef, providerCode, duration, retry, stage | OCR text, images, ID numbers |
| Authorization deny | actorRef, action, tenantRef, policyVersion, reasonCode | Full user profile, password |
| API validation | endpoint template, allowlisted fieldName, errorCode | Rejected request body, field values |
| Payment callback failure | paymentRef, eventCode, provider status | PAN, full bank account, cardholder data |
| Search error | indexRef, query type, latency, count | Raw search query if containing PII |
| AI tool failure | toolName, callRef, token count, errorCode | Full prompt, tool input/output |
| Deletion job | assetRef, targetRef, scope, revision, state | Raw data being deleted |
| Performance metrics | latency, endpoint route template, status class | User ID/email as metric label |

**When purpose changes, the logging contract must be reviewed**; never repurpose raw traces for analytics or AI training.

## 5. End-to-end log/telemetry chain

```mermaid
flowchart TD
  REQ["HTTP / queue / event / user input"] --> APP["App + framework + SDK"]
  APP --> SAFE["Data minimization: typed structured event"]
  SAFE --> LOG["Logger / formatter / stdout"]
  LOG --> AG["Agent / sidecar / node buffer"]
  AG --> COL["Collector: schema, redaction, filtering"]
  COL --> BUS["Transport / retry / DLQ / vendor exporter"]
  BUS --> HOT["Log index / SIEM / APM"]
  HOT --> AL["Alerts, tickets, search, dashboards"]
  HOT --> COLD["Cold archive, snapshot, backups"]
  AL --> EXP["Exports / downloaded evidence"]
  APP -. "Traces, exceptions, MDC" .-> AG
  APP -. "Metrics, profiling, crash dumps" .-> COL
  COLD --> LIFE["Retention, deletion, restore controls"]
  EXP --> LIFE
```

A logger can bypass standard collectors and send straight to a remote APM. An SDK can emit its own diagnostic logs. A host can keep local rotating files before shipping. **No single filtering point guarantees coverage across all sinks.**

### Responsibility boundaries

| Layer | Responsibility |
| --- | --- |
| Application owner | Avoid generating raw logs, choose typed events |
| Framework/SDK owner | Configure logging, exceptions, HTTP capture |
| Collector owner | Defense in depth, schema, redaction, routing |
| Logging platform owner | Index/access/retention/export controls |
| Security/privacy | Risk policy, incidents, exceptions, and evidence |
| SRE | Reliability, buffering, monitoring, backpressure |
| Vendor/processor owner | Contracts, destinations, retention, deletion |
| Data owner | Purpose, classification, field allowances |

## 6. How data enters logs outside `log.info`

Silent sources:

- HTTP access logs containing query strings and dynamic URL paths.
- Proxy/load balancer/WAF ingress logging headers, user-agent, referrer.
- Full request/response logging from interceptors, servlet filters, API gateways.
- Exceptions from validation, parsers, ORMs, remote SDKs containing raw values.
- HTTP client debug/wiretap logs from SDKs or retry libraries.
- SQL parameter logging, JDBC/ORM traces.
- Queue consumers dumping full events/DLQ payloads.
- Error trackers automatically capturing breadcrumbs, user context, HTTP bodies.
- OpenTelemetry trace attributes, span events, baggage.
- MDC/ThreadContext holding email/user ID and reused across threads.
- Metric tags/labels capturing request paths with IDs, raw queries, users.
- Profilers, heap dumps, crash/diagnostic bundles.
- Caches/logs of auth tokens, cookies, signed URLs.
- File paths/object keys containing names or IDs.
- CI/test logs, snapshots, artifact uploads.
- Browser/client-side telemetry before reaching the backend.

**Safe business logger calls do not guarantee system-wide telemetry is safe.** Inventory automated emission paths as well.

## 7. HTTP URLs and query strings as common PII sources

Example URL that should not appear raw in access logs:

```text
GET /users/demo.user@example.test/tickets?phone=000-000-0123&token=FAKE_TOKEN
```

Even when bodies are masked, URLs can still pass through:

- Web server access logs.
- Reverse proxy, CDN, and WAF logs.
- Tracing attributes `url.full` or `http.target` depending on instrumentation/version.
- Browser history/referrers.
- HTTP client diagnostic logs.
- Monitoring dashboards and alert descriptions.

### Solutions

1. Design APIs to avoid placing secrets/PII in query strings/paths.
2. Log the **route template**: `/users/{userRef}/tickets`, not the full path with values.
3. Allow only approved query parameter names; do not log values by default.
4. For queries needing metrics, log **count/type/duration**, not raw search text.
5. Do not log full signed URLs because query strings often carry credentials.
6. Check platform, proxy, and client instrumentation separately.
7. For legacy URLs, configure scrubbing **before the logger/agent stores raw if possible**, restrict logs at unmodifiable sources, and plan API improvements.

### Caution with route templates

A route template must also come from a trusted router/mapping, not directly from the client. If a component logs the raw path before the route-mapping library runs, renaming the field afterward **does not erase the already-written record**.

## 8. HTTP headers, cookies, and authentication material

High-risk headers:

| Header/data | Behavior |
| --- | --- |
| `Authorization: Bearer ...` | Omit completely, do not mask last characters |
| `Cookie` / `Set-Cookie` | Omit; session material can grant access |
| API keys / custom auth headers | Omit/deny-by-default |
| `X-Forwarded-For` and remote IP | Log at approved precision; treat IP as linkable |
| `User-Agent` | Can fingerprint devices; limit precision/retention |
| `Referer` | May contain query/PII/tokens; omit or scrub |
| `Traceparent` | Useful for correlation; verify source and prevent untrusted context |
| `Baggage` | Prevent user-supplied PII/secrets from propagating into telemetry |
| `Content-Disposition` | Filename may contain names/IDs |
| Custom subject headers | Resolve/transform on backend, do not log raw |

### Principle

Never call `log.info("headers={}", headers)` on all headers. Use a small allowlist of **verified header names and values** when truly necessary. Proxies can log bodies/headers independently of the app; inspect every receiving point.

## 9. Request/response bodies and payload debugging

Common anti-patterns:

```java
log.debug("Create profile: {}", requestDto);
log.info("External OCR response: {}", responseBody);
log.error("Validation failed for payload {}", rawJson);
```

If an object has a Lombok/generated `toString()`, Jackson serializer, or debugger auto-capture, every field can land in logs even though the developer only logged one object.

### Replace with an event allowlist

```json
{
  "eventType": "profile_create_rejected",
  "requestRef": "REQ-DEMO-104",
  "routeTemplate": "/v1/profiles",
  "failureCategory": "VALIDATION",
  "invalidFieldRefs": ["contact_email"],
  "httpStatus": 400
}
```

`invalidFieldRefs` must come from an approved enum/schema. Do not record `rejectedValue`, `rawBody`, or client/SDK-generated stack messages.

### When a body is genuinely needed during an incident

A rare case may require sample payloads for investigation. This must follow a **restricted evidence workflow** with authorization, scope, justification, expiry, access audit, and heightened protection; never enable raw debug across all traffic. Potential investigative value does not legitimize raw logging by default.

## 10. Exception messages and stack traces are not always harmless

Dangerous examples:

```text
ValidationException:
  Invalid account 'demo.user@example.test'
SQL constraint violation on user_phone='000-000-0123'
HTTP 400 response: {"identityNumber":"SYNTHETIC-ID-123"}
```

Merely calling `log.error("Failed: {}", ex.getMessage())` can write raw values. Stack traces do not always contain full inputs by themselves, but exception messages, nested causes, suppressed exceptions, local context, and error-tracker enrichment can.

### Rules

- Separate **controlled reason codes** from untrusted exception text.
- Use exception mapping at boundaries to emit events of the right category.
- Do not pass `Throwable` to general loggers if the exception class may contain raw values and the pipeline has not been vetted.
- If stacks are needed for debugging, use a separate channel with **review, pre-capture redaction, restricted permissions, and limited retention**, evaluating cause-chain messages as well.
- Never use raw exception messages as metric labels or alert titles.
- Check SDK retry/error handlers, as HTTP errors often include response bodies.
- Do not stuff requests/queries/bodies into custom exceptions just to “make debugging easier”.

### The “redact at alert” fallacy

An alert displaying `[REDACTED]` may still have been generated from a **raw exception in source logs**. Control data at event generation, not just in the final message.

## 11. Structured logging and schema allowlists

**Structured logging** means emitting events with predefined fields instead of free-form text concatenation. However, structured JSON **is not inherently safe**; `{"body": fullRequest}` is still a leak.

### Sample contract

```json
{
  "eventType": "case_access_denied",
  "schemaVersion": 1,
  "requestRef": "REQ-DEMO-108",
  "caseRef": "CASE-DEMO-104",
  "tenantRef": "TENANT-DEMO-A",
  "actorRef": "ACTOR-DEMO-08",
  "action": "read_masked_status",
  "policyRef": "CASE-AUTHZ-V2",
  "reasonCode": "NO_CASE_ASSIGNMENT",
  "outcome": "DENY"
}
```

Actor/tenant/case refs can still be sensitive and must be resolved from trusted sources. Schemas should constrain:

- Field names and field types.
- Allowed values/enums for event/reason codes.
- Maximum string lengths.
- Safe formatting of IDs.
- No arbitrary objects/blobs/stacks/errorText.
- Semantics of `timestamp`, `requestRef`, `sourceRevision`.
- Schema version and owner.
- Access permissions and retention for the event category.

### Do not allow arbitrary key-value maps

A logging API like `logEvent("x", mapOfEverything)` easily gets `email`, `password`, or nested JSON added without review. Use **typed event constructors, sealed classes, allowlisted DTOs**, or fail-safe schema validation.

## 12. Relatively safe fields for operational logs

| Group | Example | Condition |
| --- | --- | --- |
| Event code | `db_timeout`, `ocr_failed` | Controlled enum |
| Service metadata | `serviceName`, `component`, `buildVersion` | Avoid secrets in build metadata |
| Route | `/v1/cases/{caseRef}` | Template, not raw URI |
| Result | `statusClass=5xx` | No raw response |
| Timing | `durationMs=1200` | No attached payload |
| Count | `attempts=2`, `itemCount=10` | Watch small-group disclosure |
| Error code | `PROVIDER_TIMEOUT` | No free-text/raw exception |
| Operation ref | `jobRef=JOB-DEMO-104` | Scoped opaque ref |
| Policy ref | `case-authz-v2` | Has owner and version |
| Target ref | `search-index-1` | Limit topology metadata |
| Tenant ref | `TENANT-DEMO-A` | Restrict read access |
| Correlation | `traceId`, `requestId` | Do not embed user email |
| Schema version | `logSchemaVersion=1` | Helps detect drift |

**“Relatively safe”**: these fields can still link personal behavior or reveal architecture. Do not expose them all on public dashboards simply because they lack full names.

## 13. Correlation IDs should not be user IDs

Logs need to link events belonging to a request/workflow for debugging; however, they do not need a stable ID tied across all products/tenants and time.

### Prefer

- Random or opaque `requestRef` scoped to the request.
- `traceId` for a distributed trace per verified standards/systems.
- `jobRef` for batch/event workflows.
- `assetRef` only when needed and authorized, keeping mappings separate.
- Partitioning and ACLs by tenant so viewers cannot link data across tenants.
- Rotating/expiring mappings once purpose ends.

### Avoid

- Email as request ID.
- ID document number as traceId.
- SHA-256 hash of email treated as anonymous.
- Truncated phone number as session key.
- A public stable user key across all observability vendors.

Even **HMAC with a secret key** remains linkable within the key's scope; manage key/namespace/retention and avoid it when omission suffices and correlation is unnecessary.

## 14. Partial masking and inference risk

Some customer support dashboards may need to display “the last 4 digits” to identify a channel or confirm an action. That **does not automatically permit logging the remaining digits**.

### Considerations

| Method | Exposed data | Risk |
| --- | --- | --- |
| `n***@example.com` | Initial character, domain | Easy to guess in small sets |
| `***-***-1234` | Last 4 digits | Linkable across logs/cases |
| `IP /24 prefix` | Approximate network | Can indicate organization/location |
| `dobYear=1990` | Birth year | Quasi-identifier when combined |
| `phonePresent=true` | Presence/absence | Lower risk but still linkable |
| `contactChannel=EMAIL` | Channel type | Satisfies many use cases without email |
| `contactRef=opaque` | Lookup mapping ID | Mapping permissions and TTL determine risk |

### Masking does not equal anonymization

Masked data can still be tied back to a person via caseRef, IP, time, tenant, or other records. Evaluate the **combination** of fields, not just the starred email in isolation.

## 15. Tokenization, HMAC, and pseudonymization

Sometimes operations must track an entity across multiple events without recording raw identifiers. Options:

1. **Opaque scoped ID:** the server issues an ID per request/case/workflow, with mappings kept in an authorized store.
2. **Tokenization vault:** replace the value with a token; only authorized services can detokenize.
3. **Keyed HMAC:** produces a deterministic fingerprint within an approved scope, not easily reversible without the key, though linkage risk remains.
4. **Aggregation:** store only counts or groupings if identity is unnecessary.
5. **Session-limited correlation:** ID changes per time window/task.

### Why not plain-hash PII?

`SHA256(email)`, `SHA256(phone)`, or document ID checksums come from predictable value domains vulnerable to dictionary attacks; identical hashes also link records across datasets. Hashing does not make data anonymous. Never use hashing to justify collecting a value that is **unnecessary**.

### Requirements when using HMAC

- Store keys in KMS/secret manager; never log keys or place them in public configs.
- Define scope by tenant/purpose and key lifecycle.
- Avoid a single global key across all vendors when unnecessary.
- Never log the raw value before hashing.
- Avoid putting fingerprint outputs into high-cardinality metric labels.
- Rotation changes correlation; plan migration/review accordingly.
- If a key is compromised, assess brute-force/linkage risk and respond.

## 16. Telemetry channels beyond logs: traces and span attributes

**Distributed tracing** can record:

- Span names containing raw URLs.
- HTTP request/response attributes.
- Database statements/parameters.
- Exception messages and stack traces.
- Messaging payloads, topics, keys, queue fields.
- RPC methods and metadata.
- Client/SDK baggage propagated across service boundaries.
- Developer-attached user/tenant tags.
- AI provider/tool spans containing prompts, retrieved chunks, response content.

### Rules for tracing

- Use route templates and methods, statuses/durations.
- Omit headers/bodies/secrets by default.
- Do not set `user.email` or raw queries in attributes.
- Use `db.operation.name` or query templates, not bind values.
- Disable/restrict SDK-specific content capture for prompts/tool calls.
- Restrict baggage because it crosses multiple services and can surface in logs.
- Test both auto-instrumentation and manual spans.
- Check collector/exporter and vendor ingest settings.
- Be able to filter/restrict when library updates change attribute names.

### Do not promise one config covers every version

OpenTelemetry semantic convention names and instrumentation options can change across library versions. Examples in this lesson illustrate **architectural intent**, not official defaults for every SDK/collector. Verify against the actual version in use.

## 17. Metric labels and high-cardinality PII

An anti-pattern:

```text
http_request_duration_seconds{
  route="/users/demo.user@example.test",
  user_id="customer-12345",
  phone="000-000-0123"
} 0.321
```

Besides leaking PII, per-user labels cause **cardinality explosion**, consuming memory/storage and degrading metric backend stability.

### Alternative

```text
http_request_duration_seconds{
  route="/users/{userRef}",
  method="GET",
  status_class="2xx",
  service="account-api"
} 0.321
```

Labels should come from **allowlisted low-cardinality dimensions**, not client input. For per-account analysis use cases, use an access-controlled audit/event store rather than attaching stable identifiers to every time series.

### Cardinality is also a security signal

If the number of metric series spikes unusually after a release, a new dynamic URI/identifier may have leaked into labels. Monitoring churn/cardinality helps detect schema drift, though it does not prove the absence of PII.

## 18. MDC, ThreadContext, and baggage

**Mapped Diagnostic Context (MDC)** helps attach `requestRef`/`traceId` to all logs within an execution flow. However:

- Developers easily put `email` or `documentId` into context.
- Thread pools can reuse threads if context is not cleared properly.
- Async tasks can copy context out of scope or drop correlation.
- Error handlers may log the entire MDC.
- Trace baggage can traverse unintended services/recipients.
- Context generated from HTTP headers cannot be trusted as authoritative identity.

### Design rules

1. Allowlist keys, keeping only `requestRef`, `traceId`, `routeTemplate`, and reviewed refs when needed.
2. Resolve identity from server/authn; do not blindly trust user-supplied baggage.
3. Use scoped/try-finally blocks to clear MDC.
4. For async/reactive systems, use framework-appropriate context propagation; do not assume thread-locals always work.
5. Do not put security metadata into context if downstream exporters lack authorization.
6. Test concurrency, thread reuse, error paths, and delayed callbacks.

Clearing MDC after a request does not delete old copies at the log collector; it is only runtime hygiene.

## 19. Framework/SDK logging and debug switches

Developers are not the only ones generating logs. Debug/wire logging configurations can capture bodies and headers. Areas to inspect:

| Location | Risk point |
| --- | --- |
| HTTP server access logger | Raw URL/query, headers |
| Servlet filter/request wrapper | Cached body, response copy |
| Spring MVC exception resolver | Validation errors, values |
| WebClient/HTTP client wiretap | Full outbound payloads/headers |
| ORM/JDBC debug | SQL bind values, raw where params |
| Messaging SDK | Message keys/values, retries/DLQ |
| Auth library | Tokens, cookies, claims |
| Cloud SDK | Signed URLs and request metadata |
| AI SDK/tracing agent | Prompts, tool results, responses |
| Error tracking SDK | User context, breadcrumbs, attachments |
| APM auto-instrumentation | Span attributes, db statements, http targets |
| Proxy/WAF/CDN | URLs, headers, and request/response capture |

### Configuration change rules

- Check defaults in actual environments and by version.
- Never enable global `TRACE`/wiretap in production just to chase one bug.
- Use a **time-bounded, scoped, approved** workflow when deep diagnostics are genuinely needed.
- Avoid raw capture even in debug mode; collect event codes or synthetic reproducers if possible.
- Review log destinations/vendors, retention, and access before enabling.
- After disabling, reconcile generated copies; never assume raw data disappears on its own.

## 20. Where should redaction sit in the pipeline?

The ideal goal is that **raw PII never enters the telemetry pipeline**. In practice, multiple layers are needed:

```mermaid
flowchart LR
  A["Business data"] --> B["App: event allowlist, omit raw"]
  B --> C["Logger/formatter: controlled schema"]
  C --> D["Agent: filter local buffer"]
  D --> E["Collector: validate/scrub/drop"]
  E --> F["Export gateway: route + contract"]
  F --> G["SIEM / APM / log SaaS"]
  G --> H["Alerts / tickets / backups"]
  P["Policy + classification + purpose"] --> B
  P --> E
  P --> F
  T["Synthetic tests / violation monitor"] -.-> B
  T -.-> E
  T -.-> H
```

### Defense in depth by interception point

| Point | Advantage | Limitation |
| --- | --- | --- |
| Application event builder | Has field/purpose context; drops raw before serialization | Does not cover SDK auto-emitted logs |
| Logger wrapper/appender | Enforces standards on developer logs | Third-party loggers or side-channels may bypass |
| Host/sidecar agent | Sees stdout, file streams | Raw data already hit stdout/local disk/buffer |
| Collector | Filters multiple sources against schema | Misses streams sent directly to external vendors |
| Egress gateway | Restricts destinations and output formats | May not inspect encrypted payloads |
| SIEM/vendor ingest | Blocks/reduces data before indexing as supported | Raw may already have reached provider |
| Dashboard/export | Prevents display/further sharing | Does not delete source raw data |
| Retention/deletion job | Limits long-term persistence | Hard to selectively purge from immutable backups |

**Never use collector redaction to excuse deliberate raw logging by the application.** Raw records may exist in terminals, node buffers, dead-letter queues, or other vendors before filtering runs.

## 21. Regex masking: helpful but insufficient

Regex can detect relatively stable patterns such as emails or phone numbers in known formats. However:

- Phone numbers across countries vary in formatting, prefixes, and spacing.
- Emails can contain Unicode, quoted local parts, mixed casing, encodings, and edge forms.
- Identifiers may be URL-encoded, Base64, JSON-escaped, or split across chunks.
- Scans/images, PDFs, noisy OCR, or audio are not plain text.
- Free text carries indirect PII that matches no regex.
- Patterns can falsely match synthetic IDs, versions, or ticket numbers.
- Multi-line logs or truncated inputs can split a token across lines.
- Redacting **formatted strings** loses field context; causing misses or over-masking.
- Complex regexes can degrade performance or trigger ReDoS on untrusted input.
- Short/low-entropy values lack distinctive patterns.
- Log producers may ship records before collector regex runs.

### Rule

**End-of-pipeline regex is a safety net**, not the source of truth for allowed fields. Prefer structured fields with **schema/category** and only permit safe fields out.

### Two types of detector errors

| Error | Example | Response |
| --- | --- | --- |
| False positive | Synthetic ticket `CASE-100-020` looks like an ID | Review by field/category; do not disable DLP system-wide |
| False negative | Email URL-encoded or embedded in PDF text | Check source context; never assume “no match = safe” |

Rules tuned to reduce false positives must have an **owner, version, test, scope, and rollback**. Never grant `ALLOW_ALL` for an entire service over one blocked fixture.

## 22. Order of parsing, classifying, transforming, and serializing

A safer way to process structured events:

1. **Resolve event type** from controlled enums/call sites.
2. **Select allowed fields** from the policy/schema matching the purpose.
3. **Validate sources and field categories** (PII, secrets, metadata).
4. **Normalize known formats** when needed, avoiding unbounded recursive decoding.
5. **Omit or transform** per field rules before serialization.
6. **Validate types, maxLength, nested depth, and output size**.
7. **Serialize to structured JSON** per schema version.
8. **Apply collector scrubbing/fallback detection** as a secondary layer.
9. **Route** by approved tenant/classification/recipient.
10. **Verify** no raw values appear in stdout, collectors, vendors, alerts, or backups in tests.

### Pitfalls of parsing raw messages to mask later

Example:

```text
Raw: "Failed to read account demo.user@example.test (token=abc...)"
Regex-mask: "Failed to read account [EMAIL] (token=abc...)"
```

The email is masked, but the token remains. If token formats/labels change, detectors may miss them too. Alternative:

```json
{
  "eventType": "account_lookup_failed",
  "reasonCode": "DEPENDENCY_UNAVAILABLE",
  "retryable": true,
  "requestRef": "REQ-DEMO-107"
}
```

**Ideally, never need to re-parse free text containing raw business data.**

## 23. YAML policy for masking PII in logs

The sample below expresses **design intent**, not a directly runnable configuration for Logback, OpenTelemetry Collector, SIEMs, or cloud providers.

```yaml
pii_logging_policy:
  policy_id: LOG-PII-MINIMIZATION-V1
  state: DRAFT_FOR_REVIEW
  owner_role: privacy-and-observability-owner
  service_scope: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
  processing_activity_ref: ACT-APPLICATION-OBSERVABILITY

  objectives:
    - operational_diagnostics
    - approved_security_audit
    - reliability_monitoring

  defaults:
    record_request_body: false
    record_response_body: false
    record_authorization_header: false
    record_cookies: false
    record_raw_query_values: false
    record_database_bind_values: false
    record_ai_prompt_and_tool_payload: false
    record_exception_message_untrusted: false
    allow_arbitrary_key_value_fields: false
    unknown_field_action: DROP_AND_COUNT_METADATA

  classification:
    source_labels_required_for_restricted_assets: true
    direct_identifiers: omit
    secrets: omit
    free_text: omit_by_default
    opaque_ids: allow_only_if_purpose_approved
    masked_values_not_assumed_anonymous: true

  event_contracts:
    - event_type: ocr_processing_failed
      schema_version: 1
      allowed_fields:
        - eventType
        - schemaVersion
        - requestRef
        - jobRef
        - reasonCode
        - retryable
        - durationMs
      forbidden_fields:
        - rawOcrText
        - imageBase64
        - email
        - token
        - requestBody

    - event_type: case_access_denied
      schema_version: 1
      allowed_fields:
        - eventType
        - schemaVersion
        - requestRef
        - tenantRef
        - actorRef
        - policyRef
        - reasonCode
      resource_scope_required: true

  transport:
    require_approved_destinations: true
    forbid_unknown_exporters: true
    enforce_encryption_in_transit: true
    local_agent_buffer_retention_ref: LOG-BUFFER-RETENTION
    collector_schema_validation_required: true
    collector_scrub_as_defense_in_depth: true

  access:
    operational_view: aggregate_and_scoped_metadata
    restricted_evidence_view: approved_case_only
    bulk_export_requires_approval: true
    cross_tenant_query: forbidden

  lifecycle:
    hot_retention_policy_ref: OPERATIONAL-LOG-RETENTION
    cold_retention_policy_ref: LOG-ARCHIVE-RETENTION
    backup_retention_policy_ref: LOG-BACKUP-RETENTION
    deletion_and_hold_review_required: true
    vendor_and_processor_copy_review_required: true

  verification:
    synthetic_canary_tests: required
    direct_sdk_bypass_tests: required
    cross_sink_search: required
    detect_unknown_fields: required
    monitor_schema_drift: required

  governance:
    reviewer_role: privacy-security-sre
    approval_ref: null
    last_test_ref: null
```

### Interpreting key lines

- `unknown_field_action: DROP_AND_COUNT_METADATA` describes desired logic **when an event schema exists**, not an implication that every logging platform understands that key.
- `opaque_ids` can still link to subjects. Log only when truly needed, within valid scope and permissions.
- `collector_scrub_as_defense_in_depth`: this layer does not replace in-app minimization.
- `hot/cold/backup` need separate retention; do not assume deleting a hot index deletes cold archives.
- `approval_ref: null`: the sample policy is not yet approved for production use.

## 24. JSON Schema blocking arbitrary raw fields

Example schema for an OCR failure event:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "OcrFailureLogEventV1",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "eventType",
    "schemaVersion",
    "requestRef",
    "jobRef",
    "reasonCode",
    "retryable"
  ],
  "properties": {
    "eventType": {"const": "ocr_processing_failed"},
    "schemaVersion": {"const": 1},
    "requestRef": {"type": "string", "maxLength": 80},
    "jobRef": {"type": "string", "maxLength": 80},
    "reasonCode": {
      "enum": ["OCR_TIMEOUT", "BAD_PROVIDER_RESPONSE", "RATE_LIMIT"]
    },
    "retryable": {"type": "boolean"},
    "durationMs": {"type": "integer", "minimum": 0}
  }
}
```

### Limitations

- `additionalProperties: false` **only takes effect when the validator actually runs**.
- Clients may intentionally stuff emails or PII into `requestRef` and `jobRef`; use backend-generated IDs or format validation.
- Schemas do not automatically protect logs from other libraries, `println`, SQL debugging, or tracing.
- When validation fails, **do not log the entire rejected event**. Log only `schemaVersion`, trusted `producerRef`, `reasonCode`, and allowlisted field names.
- Schemas do not verify whether the event belongs to an authorized tenant, subject, or purpose; authorization and processing scope checks are needed at the source.
- JSON Schema specifies “allowed fields”, but constructing a safe DTO **before serialization** is usually better than serializing a full entity and filtering afterward.

## 25. Java/Spring Boot: replacing `toString()` with event DTOs

Dangerous example:

```java
// Anti-pattern: may serialize email, phone, image, token.
log.debug("profile request={}", request);
log.info("OCR response={}", providerResponse);
log.error("failed for user={}", userEntity);
```

A record holding strictly operational data:

```java
package example.logging;

public record OcrFailureEvent(
    String eventType,
    int schemaVersion,
    String requestRef,
    String jobRef,
    String reasonCode,
    boolean retryable,
    long durationMs
) {
    public static OcrFailureEvent timeout(
        String requestRef, String jobRef, long durationMs
    ) {
        return new OcrFailureEvent(
            "ocr_processing_failed",
            1,
            requestRef,
            jobRef,
            "OCR_TIMEOUT",
            true,
            durationMs
        );
    }
}
```

In an SLF4J application, specific fields can be logged:

```java
package example.logging;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class OcrJobLogger {
    private static final Logger LOG =
        LoggerFactory.getLogger(OcrJobLogger.class);

    public void recordTimeout(OcrFailureEvent event) {
        // Pass only allowlisted and source-verified fields.
        LOG.warn(
            "event={} schema={} requestRef={} jobRef={} " +
            "reason={} retryable={} durationMs={}",
            event.eventType(),
            event.schemaVersion(),
            event.requestRef(),
            event.jobRef(),
            event.reasonCode(),
            event.retryable(),
            event.durationMs()
        );
    }
}
```

**Limitations:** `requestRef`/`jobRef` in the example must be system-generated or verified values, not arbitrary user-supplied strings. To produce true structured JSON, configure a formatter/provider with a field contract; a text-style parameterized SLF4J statement like the above **does not become JSON automatically**.

### Do not call `log.info("{}", event)` unconditionally

Records auto-generate `toString()`. If a developer later adds `rawOcrText` to the record, logging the whole object will start leaking without a compiler warning. Log **explicit fields** or use a structured event builder with fixed schemas, contract tests, and code reviews.

## 26. Java: exception mapping without leaking raw input

A controller/service may catch provider errors. Never trust exception messages, as SDKs may embed response bodies, URLs, queries, or headers.

```java
package example.logging;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class ProviderFailureObserver {
    private static final Logger LOG =
        LoggerFactory.getLogger(ProviderFailureObserver.class);

    public void onFailure(
        String generatedJobRef,
        long elapsedMs,
        Throwable ignoredRawProviderError
    ) {
        // Do not serialize Throwable/message/cause by default.
        LOG.warn(
            "event=provider_request_failed jobRef={} reasonCode={} elapsedMs={}",
            generatedJobRef,
            "UPSTREAM_ERROR",
            elapsedMs
        );
    }
}
```

### Do not deny investigative needs

During some incidents, a stack trace with controlled content is helpful. The solution is a **restricted channel with scope and TTL**, selecting safe exceptions or reproducing with synthetic data. Avoid writing full `Throwable` objects to all production sinks before knowing whether SDK messages/causes contain raw data.

### Validation errors in Spring

Do not log `BindingResult`/`FieldError.getRejectedValue()`. Extract only the field name from an allowlist and a defined **error code**. For example, `validation_failed field=contact_email rule=FORMAT` is more useful than a raw malformed email.

## 27. Python: typed/allowlisted logging events

Python `logging` can also record PII when using `f-string` interpolation on objects or `exc_info` depending on context. The example below illustrates **field selection and event validation**, not every logging framework.

```python
import json
from typing import Any

ALLOWED_FIELDS = frozenset({
    "eventType",
    "schemaVersion",
    "requestRef",
    "jobRef",
    "reasonCode",
    "retryable",
    "durationMs",
})

ALLOWED_REASON_CODES = {
    "OCR_TIMEOUT",
    "BAD_PROVIDER_RESPONSE",
    "RATE_LIMIT",
}

def safe_event(event: dict[str, Any]) -> str:
    # Fail closed: do not allow new fields into logs automatically.
    extras = set(event) - ALLOWED_FIELDS
    if extras:
        raise ValueError("UNKNOWN_EVENT_FIELDS")

    if event.get("eventType") != "ocr_processing_failed":
        raise ValueError("UNKNOWN_EVENT_TYPE")
    if event.get("schemaVersion") != 1:
        raise ValueError("INVALID_SCHEMA_VERSION")
    if event.get("reasonCode") not in ALLOWED_REASON_CODES:
        raise ValueError("INVALID_REASON_CODE")

    # Simplified example: production must validate refs, types,
    # field lengths, identity ownership, and recipient policy.
    return json.dumps(
        {key: event[key] for key in sorted(event)},
        ensure_ascii=False,
        separators=(",", ":"),
    )

synthetic = {
    "eventType": "ocr_processing_failed",
    "schemaVersion": 1,
    "requestRef": "REQ-DEMO-104",
    "jobRef": "JOB-DEMO-104",
    "reasonCode": "OCR_TIMEOUT",
    "retryable": True,
    "durationMs": 1240,
}

assert "demo.user@example.test" not in safe_event(synthetic)
assert "imageBase64" not in safe_event(synthetic)
```

### Do not log validation errors by dumping input

```python
try:
    safe_event({"eventType": "ocr_processing_failed",
                "rawOcrText": "SYNTHETIC_IDENTITY_CANARY"})
except ValueError as error:
    # Print only a fixed reason code, NOT the entire input event.
    print("log_contract_violation:", str(error))
```

This function is still **not a complete security boundary**: callers might pass PII in `requestRef` or invoke another logger directly. Production requires value validation, interface enforcement, sink checks, and access controls. In Python, also watch `logging.exception(...)`, as it typically attaches tracebacks/exception chains.

## 28. OpenTelemetry Collector: a filtering layer with limits

A collector can perform filtering, attribute removal/transformation, or routing. Use configurations matching the **exact collector/distribution version** and test each logs/traces/metrics pipeline.

### Pseudoconfiguration expressing intent

```yaml
# ILLUSTRATIVE DIAGRAM; NOT A DIRECTLY RUNNABLE OTEL COLLECTOR CONFIG.
telemetry_policy_pipeline:
  receivers:
    - application_structured_events
    - framework_traces
    - approved_metrics

  processors_in_order:
    - authenticate_source_and_tag_owner
    - validate_event_schema
    - drop_disallowed_fields
    - remove_auth_headers_and_cookies
    - sanitize_untrusted_exception_attributes
    - normalize_route_template
    - limit_attribute_lengths_and_cardinality
    - route_by_classification_and_purpose

  exporters:
    - approved_operational_log_sink
    - approved_restricted_audit_sink

  exception_handling:
    unknown_schema: quarantine_metadata_only
    unknown_exporter: deny
    raw_payload_in_error_log: forbidden
```

**Do not copy this YAML block into a production collector file.** For real deployment, select processors/OTTL expressions and semantic attributes supported by the active version, verify processing order, and verify other agents/exporters do not bypass it. In particular, the collector only sees what passes through it; **if raw data already hit stdout/local buffers, collector filtering cannot erase that leak window**.

### Paths to test separately

- Logs generated by the application.
- Logs generated by frameworks/agents.
- Traces and span events.
- Metric resource/attribute labels.
- OTLP retry queues/WAL/persistent storage.
- Telemetry vendor auto-capture.
- Error/failure paths when a collector processor crashes.
- Network egress from SDKs communicating directly with vendors.

## 29. Redaction in formatters/appenders and technical limitations

A Logback formatter can filter field types per configuration. However, if the initial log message is a free-text string `"password=secret"`, a schema allowlist no longer has sufficient context.

### Risks

- Regex replacement on raw text is a fallback, prone to missing formats and hurting performance.
- Maskers may execute after an async queue has already written raw data.
- Stack traces or MDC may be appended by the formatter after the scrub phase.
- One appender may write raw logs to file before a remote appender masks them.
- Fields nested in JSON/lists can confuse simple parsers.
- The sanitizer fails and the appender forwards raw data anyway.
- Differences across debug, warning, and error appenders.
- Bypass via `System.out.println`, native libraries, or sidecars.
- Logging exceptions inside the sanitizer itself containing raw data.

### Fail-safe principle

If an event cannot be guaranteed to meet its contract and classification, **do not forward raw content to regular sinks**. Drop the event, increment counters/metadata-only violation alerts, and trigger a review, depending on priority and audit obligations. For mandatory security audits, design a **schema-controlled, durable** emission path at the source rather than relying on raw fallbacks.

## 30. What should the system do when a sanitizer fails?

No single behavior fits every log type:

| Event | When sanitizer/collector fails | Requirement |
| --- | --- | --- |
| Debug info | Drop instead of dumping raw | Count and monitor |
| App operations | Keep minimal event code if possible | Never log raw payload |
| Access decision/security audit | Durable schema-controlled path or fail per risk policy | Never silently drop critical evidence |
| Incident evidence | Restricted storage with approval and access controls | Do not broadcast widely |
| Metrics | Retain only low-cardinality allowed labels | Never build labels from input |
| Vendor OTLP export | Retry/backoff with bounded buffer and retention | Do not send raw to another DLQ |
| Unknown event schema | Reject/quarantine metadata-only | Do not serialize full event into errors |

### Crucial trade-off

Never claim all logs can be dropped unconditionally: some security events must be retained for detection/investigation. The solution is to **design security events with accurate fields upfront**, not use full raw data to “guarantee auditing”.

If the collector dies, know whether the app falls back to raw files, raw stdout, or direct vendor shipping. Failure-mode tests are just as important as happy-path tests.

## 31. Log pipelines: local buffers, retries, queues, and DLQs

Logs can reside across many layers before reaching search systems:

- stdout/stderr and container runtime logs.
- Rotating files on hosts.
- Filebeat/Fluent Bit/collector local buffers.
- OTLP exporter retry/persistent queues.
- Kafka topics, log ingestion brokers, dead-letter queues.
- HTTP proxy/reverse proxy transient logs.
- Index shards, replicas, and query caches.
- Cold object archives.
- APM vendor ingestion and retention.
- Alert emails, chat bots, issue trackers.
- Backups/snapshots of those very components.

### Key conditions

- If the app never emits raw data, risk across downstream layers drops significantly.
- Once raw logs hit local disk, filtering only at the cloud index is **too late to claim they were never stored**.
- Retry queues/DLQs may retain **pre-redaction payloads** depending on processing order.
- When fixing collector rules, assess whether **old buffered records** still hold raw data.
- Assign TTL/owner/access/retention to transient log buffers.
- Never use untrusted message bodies as partition keys, message keys, or log filenames.
- Replaying old messages into a new sink requires re-evaluating policies so PII does not resurface.
- Schema validation failures must not send full rejected payloads into a broadly accessible “error topic”.

## 32. SIEMs, APMs, alerts, tickets, and dashboards are recipients

When a log platform triggers an alert, data gains a new sharing path.

### How an event can spread

```mermaid
flowchart TD
  APP["Application log"] --> COL["Collector"]
  COL --> SIEM["SIEM/APM"]
  SIEM --> AL["Alert rules"]
  AL --> EMAIL["Email / chat"]
  AL --> ISSUE["Incident ticket"]
  SIEM --> DASH["Search / dashboard"]
  DASH --> CSV["CSV/PDF export"]
  SIEM --> ARCH["Archive / backup"]
  EMAIL --> RECIP["External recipients"]
  ISSUE --> RECIP
  CSV --> RECIP
  ARCH --> REST["Restore/test"]
```

### Telemetry sharing policy

- Every destination/processor must be approved for its purpose.
- Do not attach full raw logs to default alerts.
- Alert templates must use only allowlisted reason codes, counts, and refs.
- Ticket descriptions must not copy request bodies or screenshots containing out-of-scope PII.
- Search index permissions should enforce tenant/project segmentation.
- Bulk exports require separate entitlement and approval from view access.
- Dashboard screenshots may show linkable IDs; govern on a need-to-know basis.
- Log providers and subprocessors must have retention/deletion/backup terms.
- Revoking dashboard permissions does not delete already-downloaded CSVs or sent emails.

**Logs masked before entering a SIEM can still hold sensitive metadata.** DLP and access controls remain necessary at the destination.

## 33. Retention and deletion of masked logs

Masked events **are not automatically eligible for indefinite retention**. Distinguish:

| Asset | Retention considerations |
| --- | --- |
| Application hot logs | Recent error-triage purpose |
| Long-term audit | Audit obligations, least privilege |
| Security incident evidence | Case-specific scope and holds |
| APM traces | Debugging/reliability, typically shorter than raw business history |
| Metrics | Aggregates/label cardinality, disclosure risk |
| Local agent buffers | Temporary TTL, disk cleanup |
| DLQ/retry logs | Failure recovery and privacy controls |
| SIEM cold archive | Storage region, readers, duration |
| Vendor SaaS copies | Contracts and subprocessors |
| Log backups | Retention locks/restore reconciliation |
| Incident tickets/alerts | Metadata/payload copies, permissions, and expiry |

### Deleting hot indexes does not delete all copies

Logs that traveled to email alerts, tickets, cold archives, vendor backups, and test clones must be reviewed per target. Never infer from `DELETE index` that all copies of raw PII are gone.

### Audit logs may have distinct retention bases

Never delete security evidence subject to retention obligations merely to “clean up PII” without review. The solution is to **collect proper audit metadata from the start**, restrict access, set valid retention limits, and handle erroneous raw entries through an authorized workflow.

## 34. Telemetry backup/restore and recontamination

If source logs were scrubbed in hot indexes while old backups still hold raw data, restores can **reintroduce PII**. This mirrors business data risks.

### Restore runbook

1. Identify the backup/snapshot/log archive and its classification.
2. Restore into an isolated environment.
3. Apply current retention/deletion/hold decisions appropriately.
4. Do not open search/alerts/exports/analytics immediately upon restore.
5. Scan for raw canaries/test patterns and known incident scopes under authorization.
6. Reprocess/redact or quarantine content no longer permitted.
7. Apply tenant ACLs, approved recipients, and policy versions.
8. Release only after appropriate verification/evidence.
9. Clean up restore-test clones, local buffers, and artifacts per TTL.

### Do not re-ingest raw DLQs

A replay job might pull raw logs from a dead-letter queue and send them into a new SIEM, **bypassing current sanitizers**. Re-evaluate event schemas and redaction on re-ingest, and do not assume payloads were already scrubbed if pipeline versions changed.

## 35. PII in test and development data

A developer might copy a production profile to reproduce a bug and log to console, causing PII to appear in:

- Terminal history, IDE logs.
- CI pipeline output and test report artifacts.
- Screenshots, support chats, issue trackers.
- Container volumes, local DB snapshots.
- APM staging workspaces.
- Error tracking projects.
- Misconfigured synthetic replay services targeting real recipients.

### Priority order

1. Use synthetic fixtures with appropriate formats/edge cases.
2. Use fake emails with `example.test`, fake tokens, and fake identity placeholders.
3. Build test scenarios for Unicode, malformed JSON, arrays, and nested objects.
4. Never place real secrets or production IDs into snapshots to “test the masker”.
5. If an approved exception requires production-derived data, restrict scope, transformation, access, retention, and vendors.
6. Clean up test-environment artifacts/local logs; never treat “test” as exempt from privacy.
7. Check CI logging and automatic test-result uploads to SaaS.

**Synthetic fixtures containing PII-like strings** are appropriate for testing detectors, provided they clearly do not represent real people; never use real ID document images.

## 36. Logging policy by data category and purpose

A blanket policy to “mask all numbers” often causes false positives, loses useful information, and still leaks unstructured data.

| Category | Typical logging purpose | Reference behavior |
| --- | --- | --- |
| Email/phone | Raw rarely needed | Omit; record channel/opaque ref only |
| Full name, address | Not needed to measure timeouts | Omit |
| Identity documents, OCR | Never log raw by default | Omit and check SDKs |
| Passwords/tokens/cookies/keys | No legitimate debug purpose in general logs | Omit/fully redact |
| IP/device ID | May be needed for security/rate limits | Limit precision, access/retention |
| Customer/case ID | May be needed for correlation | Scoped opaque refs, IAM |
| API route | Needed for aggregation | Route template, no dynamic values |
| Query/search text | May contain sensitive data | Log search type/count, not raw |
| SQL | Needed for performance analysis | Operation/template; no bind values |
| AI prompts/responses | May contain raw user/processor data | No capture by default; restricted workflow |
| Exceptions | Need reason/stage | Code + bounded metadata |
| Amounts/transactions | May be business confidential | Aggregate/categorize by use case |
| Aggregated metrics | Operationally useful | Avoid small-group leakage |
| Audit decisions | Need accountability | Actor/action/resource/policy/outcome within scope |

Define **recipients, purpose, field scope, and retention** per event category, not just a single `mask=true` flag.

## 37. Operational logs vs. security audit logs

| Characteristic | Operational logs | Security/audit evidence |
| --- | --- | --- |
| Purpose | Debugging, reliability, performance | Accountability, investigation, and access control |
| Frequency | Potentially high, noisy | Selected meaningful events |
| Field set | Error code, duration, route, jobRef | Actor/action/resource/tenant/policy/outcome |
| Raw payload | Unnecessary in most cases | Also unnecessary by default |
| Integrity | Needed for debugging | Typically needs higher provenance/tamper evidence |
| Retention | Per operational need | Per distinct purpose/obligation |
| Read permissions | SRE/devs within scope | Security/privacy/audit per authority |
| Deletion review | Expired log records | Evidence/hold obligations may differ |
| False positive risk | Debug events may be dropped | Mandatory events must never be silently dropped |

### Example safe audit log

```json
{
  "eventType": "restricted_document_access_denied",
  "eventRef": "AUDIT-DEMO-103",
  "actorRef": "ACTOR-DEMO-08",
  "resourceRef": "DOC-DEMO-104",
  "tenantRef": "TENANT-DEMO-A",
  "action": "read_document",
  "policyRef": "DOC-ACCESS-V3",
  "reasonCode": "UNASSIGNED_CASE",
  "outcome": "DENY",
  "occurredAt": "2026-11-30T10:35:00+07:00"
}
```

This event supports auditing, though refs remain linkable. **Never log denied document contents** or credentials in audits. Integrity, timing, and retention must still be designed for specific goals.

## 38. Incident response when PII is found in logs

Discovering PII or secrets in telemetry is a **data and access incident**, not merely a formatting bug. The goal is to **stop new writes, contain spread, assess scope, remediate copies, and avoid creating more raw copies during investigation**.

### Recommended runbook

1. **Confirm the leak:** data type, source, log stream, event/schema version, timestamp, classification, and use case.
2. **Scope it:** service/build, request path, SDK/collector config, event count, tenants, recipients, and time window.
3. **Stop new writes:** fix logger/contract, turn off diagnostic mode, or safely disable unapproved exporters.
4. **Restrict access:** log indexes, dashboards, alerts, tickets, local buffers, exports, and vendor copies.
5. **Handle secrets capable of granting access:** coordinate with credential owners to revoke/rotate and assess unauthorized use; never treat post-incident masking as token invalidation.
6. **Find copies:** stdout/files, collector buffers, queues/DLQs, SIEM hot/cold, APMs, emails, ticket attachments, backups, and test datasets.
7. **Preserve valid evidence:** minimal metadata; restricted evidence under approval/hold if needed, without copying raw logs into public channels.
8. **Decide disposition per target:** remove, redact, quarantine, restrict, expire retention, notify processors, backup lifecycle — based on authority.
9. **Verify:** per-target result, method, time/ID, unacknowledged recipients, and unverifiable copies.
10. **Assess notification:** coordinate with security/privacy/legal based on data, contracts, and applicable rules; do not invent default legal deadlines.
11. **Regression test:** synthetic canaries across app/SDK/collector/alert/backup/restore, including error paths.
12. **Postmortem:** root cause, policy drift, ownership, metrics, lessons learned, and inventory updates.

### Do not put PII inside tickets about PII

A ticket stating “discovered email of person X, ID photo Y, bearer token Z” with full screenshots/logs can **expand incident scope**. Regular tickets should contain only incidentRef, serviceRef, dataCategory, severity, bounded time range, and restricted evidenceRef.

### Distinguishable remediation states

| State | Meaning |
| --- | --- |
| `DETECTED` | Signal of leak exists, full scope not yet verified |
| `CONFIRMED` | Class/source verified |
| `NEW_LEAK_STOPPED` | Producer/pipeline no longer emits raw per checks |
| `HOT_INDEX_REMEDIATED` | Hot index handled per policy |
| `DERIVED_COPIES_PENDING` | Alerts/tickets/exports may remain |
| `PROCESSOR_ACK_PENDING` | Vendor has not yet confirmed remediation |
| `BACKUP_CONTROLLED_PENDING_EXPIRY` | Backups remain under approved lifecycle |
| `CLOSED_WITH_SCOPE` | Sufficient evidence per closure criteria, limitations explicit |

**`NEW_LEAK_STOPPED` does not mean old raw logs were deleted**, and `CLOSED_WITH_SCOPE` must not be phrased as all physical copies erased when authorized pending items remain.

## 39. Early detection of leakage and schema drift

Masking endures only with controls as systems evolve.

### What to monitor

- New event types lacking a logging contract.
- New fields appearing after releases.
- Log strings failing JSON parsing or exceeding maxLength.
- Structured events falling back to raw `toString()`.
- Framework auto-instrumentation changing semantic attribute names.
- Debug/wiretap log levels enabled in production.
- New vendor exporters or unapproved destinations.
- Regex detectors matching new data types.
- Synthetic PII/secret canaries appearing in unauthorized sinks.
- Metric cardinality growing due to labels from dynamic values.
- Collector validation failures or quarantine growth.
- Unknown sources/instrumentation libraries emitting logs.
- Incident alerts containing raw PII.
- Local buffers/restore clones past TTL.

### Detection and remediation flow

```mermaid
flowchart TD
  PRODUCE["Release / event producer change"] --> CONTRACT["Schema + classification contract tests"]
  CONTRACT --> SINK["Synthetic pipeline checks at each sink"]
  SINK --> FIND{"Raw/unknown fields present?"}
  FIND -- "Yes" --> BLOCK["Block/quarantine metadata-only + owner triage"]
  BLOCK --> FIX["Fix source, SDK, collector, and contract"]
  FIX --> CONTRACT
  FIND -- "No" --> OBS["Deploy with guardrails and metrics"]
  OBS --> DRIFT{"Schema drift / incident / raw canary?"}
  DRIFT -- "Yes" --> BLOCK
  DRIFT -- "No" --> REVIEW["Periodic access, retention, processor review"]
  REVIEW --> OBS
```

Not every detector match is a real incident; verify context without running broad-access raw log searches. Conversely, **silent detectors** do not guarantee every source, format, and copy is safe.

## 40. Functional testing and negative testing

| Scenario | Expected result |
| --- | --- |
| Emit OCR timeout event from safe DTO | Only enums/references/duration emitted |
| `rawOcrText` added to DTO | Schema/contract test fails, field excluded |
| `requestRef` contains email instead of system ID | Validator rejects/normalizes without leaking raw |
| User enters email in dynamic path | Access log records route template |
| Query string contains token | Full URL/query values not logged |
| `Authorization` header | Token absent across all sinks |
| `Cookie`, `Set-Cookie` | Completely omitted |
| `Referer` contains signed URL | Raw value not logged |
| Exception message contains email | Logs reasonCode, not raw exception |
| Error tracker auto-captures request body | Disabled/scrubbed prior to ingestion |
| ORM SQL bind logging enabled | Test fails, removes raw parameters |
| HTTP client wire logging | Does not capture unapproved bodies/headers |
| AI SDK prompt contains PII | Prompts/tool args stay out of logs/traces |
| Client sets email in trace baggage | Stripped/not propagated downstream |
| MDC from previous request remains on next thread | Test fails, context cleared/scoped properly |
| Metric label contains `userId` | Not exported, cardinality checked |
| Logger prints object `toString()` | Code/contract test catches it |
| Collector receives JSON with unknown field | Drop/quarantine metadata-only |
| Invalid JSON with raw payload | Full rejected input not logged |
| Regex misses encoded email | Source allowlist still prevents raw emission |
| Regex false positive on synthetic ticket | Scoped tuning, not allow-all |
| Collector crashes | App/agent does not fall back raw to another sink |
| Async buffer holds raw before scrub | Test fails on local/queue sink |
| Direct SDK export bypasses collector | Caught by discovery/egress review |
| APM alert copies event into ticket | Only metadata/refs transferred |
| Unauthorized actor attempts search export | Bulk export denied |
| Tenant A SIEM queries B | Authorization blocks, hides existence |
| Hot index deletes raw while cold still has it | Pending reconciliation, not all-cleared |
| Backup restore reimports raw logs | Quarantine + policy/ledger/re-scrub |
| Local log file exceeds TTL | Cleaned up/alerted |
| DLP rule output contains matched value | Test fails, alert holds no raw data |
| Token logged prior to redaction | Secret rotation/revocation review |
| Audit event missing policy version | Contract test fails or triggers review |
| Audit event dumps rejected document | Test fails |
| Producer and collector schemas drift | Versioned compatibility/reject/alert |
| Unmanaged CI runner uploads logs | Test fails; destination/retention reviewed |
| Incident reviewer exports restricted evidence | Scoped/approved only, audited |
| Vendor ACK excludes backups | Status remains pending |
| New release changes HTTP instrumentation | Canary regression catches semantic attrs |

### Test groups

1. **Unit:** event builders, field/category allowlists, bounded refs.
2. **Integration:** Spring/SDK/framework loggers, HTTP/DB/AI clients.
3. **Pipeline:** stdout, node agents, collectors, retries/DLQ, exporters.
4. **Cross-sink:** indexes, APM/SIEM, tickets/emails, cold archives, backups.
5. **Security:** secret omissions, authz, tenant isolation, export controls.
6. **Lifecycle:** retention, deletion, vendors, backup restores.
7. **Failure:** malformed events, collector outages, disk full, duplicates/replays.

A single unit test checking `maskEmail()` **does not prove the entire logging system is safe**.

## 41. Synthetic canary: testing from source to sink

Synthetic data used to probe leak paths:

```json
{
  "caseRef": "CASE-TEST-104",
  "email": "synthetic-log-user@example.test",
  "phone": "000-000-0123",
  "documentText": "SYNTHETIC_PII_CANARY_7V2",
  "token": "FAKE_TOKEN_CANARY_7V2",
  "requestRef": "REQ-TEST-104",
  "classification": "RESTRICTED_TEST"
}
```

**Never use real production emails, tokens, or documents in canaries.** For synthetic phone numbers, ensure the numbering is designated synthetic by the organization and does not route real calls; the sample `000-000-0123` here is not a real contact number.

### Canary procedure

1. Create a test asset labeled `RESTRICTED_TEST` and a test tenant.
2. Send synthetic requests through controlled HTTP/queue/SDK paths.
3. Trigger validation errors, timeouts, exceptions, retries, and queue DLQs.
4. Inspect test log sinks across **stdout, agent buffers, collectors, SIEM, APM, alerts, tickets, archives**.
5. Search for canary strings in raw, escaped, encoded, or relevant truncated forms.
6. Verify no raw values appear in prohibited places; only allowlisted metadata fields exist.
7. Test schema drift with new fields and nested JSON.
8. Test collector outages and replay of pre-policy-change events.
9. Test restoring log archives from old snapshots.
10. Record producer version, policy version, sink coverage, run ID, results, and limitations.

### Sample assertions

```text
GIVEN source OCR exception contains SYNTHETIC_PII_CANARY_7V2
WHEN app writes operational logs and traces
THEN only reasonCode + jobRef + durationMs appear
 AND canary is absent from stdout, agent buffers, and SIEM

GIVEN request has Authorization: Bearer FAKE_TOKEN_CANARY_7V2
WHEN server/SDK auto-instrumentation runs
THEN token is absent from headers, exceptions, spans, logs, alerts

GIVEN collector receives unknown field 'documentText'
WHEN schema validation fails
THEN raw documentText is not sent to DLQ/alerts
 AND only violation metadata is logged

GIVEN old log from backup contains raw canary
WHEN replaying/reindexing into the new system
THEN search/export is blocked prior to quarantine/reprocessing
 AND cleanup status has evidence

GIVEN tenant A user queries tenant B log refs
WHEN SIEM gateway checks authorization
THEN DENY and do not disclose out-of-scope content or existence
```

### Do not overclaim

Not finding a canary may be due to **insufficient coverage, test generators missing paths, offline sinks, overly short retention, or detectors looking for the wrong encoding**. Mark PASS only for verified paths/versions, and mark UNKNOWN when unobserved.

## 42. Metrics for monitoring masking quality

| Metric | Meaning |
| --- | --- |
| `logging_contract_coverage` | How many event types have schemas/owners? |
| `schema_unknown_field_count` | Producer adding unapproved fields |
| `raw_sensitive_canary_findings` | Which channels detected synthetic raw data? |
| `suspected_pii_detection_events` | Detector matches requiring review |
| `confirmed_pii_log_incidents` | Confirmed incidents |
| `false_positive_review_rate` | Rate of detector false positives |
| `false_negative_findings` | Leaks through paths uncovered by detectors |
| `http_raw_url_attribute_findings` | Incorrect route/URL capture |
| `unapproved_log_exporters` | Unapproved telemetry channels |
| `log_validation_rejections` | Events failing contracts |
| `metadata_only_quarantine_growth` | Unresolved violations |
| `telemetry_local_buffer_overdue` | Local files/queues held past TTL |
| `metric_cardinality_by_label` | Dynamic dimensions, PII risk |
| `raw_content_in_alerts_or_tickets` | Copies outside SIEM |
| `restricted_evidence_access_anomalies` | Out-of-scope evidence reads/exports |
| `log_retention_overdue` | Hot/cold/backups retained past expiry |
| `processor_deletion_ack_pending` | Vendors awaiting confirmation |
| `backup_restore_recontamination` | Previously deleted raw data reappearing after restore |
| `logging_sanitizer_cpu_latency` | Pipeline performance impact |
| `required_audit_event_delivery` | Were mandatory evidences lost on sanitizer failure? |
| `legitimate_debug_resolution_rate` | Can operations still diagnose failures? |

**High redaction counts do not prove safety.** They may indicate the app keeps emitting raw data so the collector must mask heavily. KPIs should reward **reducing raw emission at the source, coverage, and legitimate operational utility**, not producing noisy data for detectors to catch.

## 43. Performance, sampling, and cost

Good telemetry must provide sufficient observability without degrading the application.

### Technical risks

- Overly complex regexes on long logs increase CPU/latency and ReDoS risk.
- Parsing/serializing huge JSON payloads creates memory pressure.
- Formatters generate excessive allocations and GC pressure.
- Post-string-creation redaction still leaves raw data in memory/async buffers.
- Adding high-cardinality labels drives up metric costs.
- Collector backpressure can fill queues, disks, or drop logs.
- Sampling does not ensure PII is excluded from retained events.
- Staging data gets cached during rule evaluation.
- Logging too many events creates noise that obscures critical security signals.

### Appropriate design

1. Omit unnecessary data right when building events; reduce volume at the source.
2. Use typed fields and bounded values instead of re-parsing free text.
3. Enforce size/depth/count limits on event JSON.
4. Use reviewed safe pattern/detector libraries, benchmarked against adversarial inputs.
5. Separate log types by purpose/classification and retention.
6. Define behavior under collector overload: drop debug, retain required schema-controlled audits.
7. Monitor CPU/memory/latency/quarantine/buffer backlogs.
8. Never treat sampling as a masking mechanism; sampled raw data is still raw.
9. Evaluate downstream index/storage/egress costs and permissions.
10. Test performance regressions on Unicode, long strings, nested maps, and multiline exceptions.

## 44. Roles, reviews, and responsibilities

| Role | Responsibility |
| --- | --- |
| **Data owner** | Decide fields needed for purpose, sensitivity labels |
| **Application engineer** | Event allowlists, safe DTOs, exception handling |
| **Platform/observability team** | Logger configs, agents, collectors, exporters, indexes |
| **Security** | Secrets, access controls, DLP detection, incidents |
| **Privacy/governance** | PII minimization, processor/retention reviews |
| **SRE** | Reliability, error recovery, safe debugging |
| **Vendor/processor owner** | Destinations, contracts, retention/ACKs, subprocessors |
| **Audit** | Integrity/evidence requirements and permissions |
| **Developer/tester** | Synthetic fixtures, negative/integration tests |
| **Retention owner** | Hot/cold/backup lifecycles, legal hold scopes |

### Change control

A PR adding `log.debug("response={}", response)` is not merely a telemetry verbosity change. If it contains PII, it opens **a new processing activity/copy path**. Therefore, changes to logging schemas, HTTP capture, AI instrumentation, and SIEM exports require review against classification, data flows, and purpose.

## 45. Governance: read access, sharing, and retention

A masked log can still contain `actorRef`, `caseRef`, time, region, and endpoint; combinations can reveal personal behavior.

### Required controls

- Access control by **tenant, project, incident, and purpose**, not merely “developer”.
- Audit accesses to restricted logs and bulk exports.
- Separate masked operational dashboards from restricted incident evidence.
- Do not grant company-wide log viewer permissions to every support agent.
- Alerts/tickets/emails must go to approved recipients.
- Data residency/processor contracts for SaaS SIEM/APM.
- Independent retention for hot, cold, queues, backups, and local buffers.
- Upon source deletion/reclassification, assess whether logs/derived records retain valid purpose and copy obligations.
- Legal holds must have owners/scopes and periodic reviews; never treat them as orders to keep all logs forever.
- Erasure/reduction capabilities in audit history must respect legitimate evidence needs.
- `revoke access` events do not erase already-downloaded exports or forwarded alerts.

**Preserving audit evidence and minimizing PII do not conflict when fields and purposes are designed properly from the start**; problems arise when full raw business payloads are packaged as “audit”.

## 46. Implementation roadmap for log PII controls

### Phase A — Inventory and current-state assessment

1. List services, frameworks, SDKs, APMs, SIEMs, proxies, mobile/frontend telemetry.
2. Map sinks, agents, local buffers, queues, alerts, archives, vendors, and backups.
3. Attach source data categories, classifications, processing purposes, and owners.
4. Locate raw logging in HTTP, exceptions, SQL, AI, logs/traces/metrics.
5. Audit read/export permissions, data residency, retention, and contracts.
6. Identify top-risk events and contracts needing immediate remediation.

### Phase B — Pre-logging data minimization

7. Define the event catalog and allowlisted field schemas.
8. Update applications to log **reason codes, route templates, counts/durations, scoped refs**.
9. Disable unnecessary full body/header/prompt/SQL bind logging.
10. Check exception mapping, MDC/baggage, and metric labels.
11. Standardize SDK/framework configs against actual versions.
12. Design strict fallbacks when events are unknown or sanitizers fail.
13. Maintain audit events under dedicated contracts and permissions.

### Phase C — Defense in depth

14. Apply validation/redaction at loggers/agents/collectors as appropriate.
15. Block unapproved exporters and direct SDK egress.
16. Configure SIEM/APM access, search, bulk exports, and alert templates.
17. Set lifecycles/retention for buffers, logs, cold archives, vendors, and backups.
18. Protect processor contracts and incident evidence.
19. Optimize throughput, sampling, and cardinality without weakening controls.

### Phase D — Testing and operations

20. Run end-to-end synthetic canaries across error paths and distributed sinks.
21. Test collector outages, retries, DLQs, restores, and policy drift.
22. Set up monitoring/alerts for raw findings, unknown fields, and diagnostic modes.
23. Review existing incident copies and rotate secrets if needed.
24. Roll out by service and risk; support developer debugging via compliant channels.
25. Periodically review when adding fields, routes, vendors, AI tools, frameworks, or metric labels.

### Do not rely solely on a “log masker library”

A library only sees logs routed through it; it cannot inspect framework wiretaps, OTel exporters, proxies, local buffers, native crash dumps, or vendor alerts. **Design controls around the actual data flow.**

## 47. Common design mistakes

1. **Regexing only emails**, missing phone numbers, free text, images, secrets.
2. **Serializing full requests then redacting**, leaving raw data in queues/buffers.
3. **Setting `masked=true` and assuming anonymous**.
4. **Partially masking secrets**, exposing usable bearer tokens.
5. **Hashing emails with SHA-256 and calling them anonymous**.
6. **Using stable user IDs as metric labels**, inflating cardinality and risk.
7. **Logging raw URLs** where queries carry emails, tokens, signed URLs.
8. **Logging all headers**, including Authorization and Cookie.
9. **Letting frameworks auto-capture bodies** even when business loggers do not.
10. **Logging every DTO via `toString()`**, leaking data when new fields are added.
11. **Logging exception messages** containing rejected values/responses.
12. **Logging SQLException/ORM bind parameters**, exposing accounts/PII.
13. **AI tracing recording prompts/chunks/tool results**, exceeding purpose.
14. **Putting email in baggage/MDC** and propagating it across services.
15. **Not clearing MDC after thread reuse**, mixing user/request contexts.
16. **Collector redacting while stdout/local disk still hold raw data**.
17. **An SDK exporting directly**, bypassing collector policy.
18. **Treating sampling as redaction**.
19. **Leaving DEBUG log levels across production** indefinitely without expiry.
20. **Assuming regex covers all languages/formats**, missing false negatives.
21. **Disabling detectors due to false positives**, without scoped review.
22. **Overly expensive regexes**, causing collectors to drop security logs.
23. **Schema validation failing and logging the entire rejected JSON**.
24. **Passing unknown fields through**, silently opening the schema.
25. **Using client input as arbitrary eventType/reasonCode**.
26. **Resource IDs containing raw emails treated as opaque**.
27. **Using untrusted trace headers as authenticated actor identity**.
28. **Ignoring HTTP client wire logs**, checking only server logs.
29. **Alerts/tickets attaching full raw logs**, spreading additional copies.
30. **Overly broad SIEM search permissions**, exposing cross-tenant records.
31. **Keeping masked logs forever**, neglecting retention.
32. **Deleting only hot indexes**, forgetting cold archives/backups/vendors.
33. **Restoring old log backups and opening queries**, resurrecting raw data.
34. **Replaying raw DLQs after a new policy**, re-leaking data.
35. **Copying raw incident data into general reports**, widening the incident.
36. **Leaking tokens and only deleting logs**, without evaluating revoke/rotate.
37. **Not governing processors/subprocessors**, losing track of copies.
38. **Not distinguishing operational vs. audit logs**, using one policy for all.
39. **Arbitrarily deleting evidence under hold**, breaking integrity.
40. **Checking canaries only in SIEM indexes**, ignoring local buffers.
41. **Using real people's data to test maskers**, creating self-inflicted risk.
42. **Not testing long/nested/encoded payloads**, missing bypass paths.
43. **Ignoring metric cardinality**, allowing labels with user refs.
44. **Not versioning event contracts**, letting releases add unapproved fields.
45. **Reporting no leaks because detectors are silent**, ignoring coverage gaps.
46. **Placing redaction after external exporters**, after data crossed trust boundaries.
47. **Logging signatures/hashes of low-entropy identities and treating them as non-PII**.
48. **Not restricting bulk log exports**, turning viewers into exfiltrators.
49. **No owner for violations**, leaving alerts open indefinitely.
50. **Claiming all raw logs are deleted while backups/recipients remain pending**.

## 48. Comprehensive exercise: Masking PII on a support and verification platform

A platform includes:

- **A — Customer profile:** name, email, phone, accountRef.
- **B — Support ticket:** user content, tenant, caseRef, assignment.
- **C — Identity image:** restricted ID document image.
- **D — OCR text:** text extracted from C.
- **E — Verification status:** status needed by other workflows.
- **F — API gateway:** access logs, headers, URLs.
- **G — Application service:** SLF4J logs, exceptions, and MDC.
- **H — Tracing/APM:** HTTP/DB spans, AI tool calls, metrics.
- **I — Collector:** log parser, scrubber, retry queue.
- **J — SIEM:** indexes, alerts, dashboards, evidence exports.
- **K — Archive/backup:** cold log storage, snapshots, restores.
- **L — External processors:** OCR/AI vendors, error tracking providers.
- **M — Development/test:** CI logs, staging, and restore clones.
- **N — Governance:** classification, purpose, retention, holds, logging policy.

### Events

1. API `POST /verification` receives image C and OCR D.
2. Developer adds `log.info("request={}", dto)`, causing email and imageBase64 to appear in G.
3. F logs URLs containing `?email=...&token=...`.
4. H captures span attribute `user.email` and raw AI prompts.
5. I filters email via regex, yet raw values remain in node buffers, DLQs, and direct provider exporters.
6. J alerts attach raw log rows into emails sent to a large group.
7. A dashboard uses `userId` as a metric label, spiking cardinality.
8. K stores cold archives and backups of raw logs from before the rule fix.
9. L retains request/response logs under its own retention.
10. M uses a production-derived snapshot to test the masker.
11. After fixing the logger, the team announces “all PII in logs has been deleted”.
12. Source data C/D is deleted per retention, and backup restores risk bringing raw logs back.

### Practice tasks

1. Draw the **data flow A–N**, identifying sources, recipients, classifications, and trust boundaries.
2. Design an **event catalog and schema allowlist** for OCR timeouts, validation failures, authz denials, and deletion jobs.
3. Select **truly needed fields** for each event; list fields to omit/redact.
4. Design Spring Boot logging that never serializes full DTOs, Throwables, or SQL bind values.
5. Propose **HTTP route template logging** to replace raw queries/URLs.
6. Identify trace/span, MDC, and metric labels to change.
7. Choose collector safety nets and state the limits of regex/OTel.
8. Design **log retention across hot/cold/backup/vendor** with owners and legal hold handling.
9. Build an incident response for raw data emitted across G, F, H, I, J, K, L.
10. Write at least **three positive tests, eight negative tests, two restore/processor tests, and one synthetic canary**.
11. Build schema violation metrics and a plan to avoid losing mandatory audit events.
12. Write a verification report that does not claim “all copies deleted” while backups/processors lack evidence.

### Reference solution direction

| Component | Where to fix? | Evidence/Result |
| --- | --- | --- |
| G logs full DTO | App logger/typed events | Only jobRef, reasonCode, duration |
| F raw URL/query | API design + proxy/access log config | Route templates; secrets stay out of URLs/logs |
| H `user.email` + prompt | Instrumentation/span allowlist | No raw emails/prompts/tool payloads |
| I regex misses | App allowlist + collector safety net | Cross-sink canary tests |
| I queue holds raw | Buffer lifecycle/processor order | Remediate existing copies |
| J alert full row | Alert templates/recipients | Metadata-only notifications |
| J metric label user ID | Low-cardinality schema | No stable user labels |
| K cold/backup | Retention/incident review + restore gate | Pending copies documented |
| L provider logs | Contracts, delete notifications, ACKs | Do not treat API receipt as all-copies-erased |
| M production-derived data | Synthetic fixtures/approval & TTL | Never copy raw production arbitrarily |
| N logging governance | Policy/schema/version/owner | Evidence-backed reviews |

**Three positive tests:** OCR timeout has sufficient reasonCode/jobRef/duration for debugging; authz denial has authorized actorRef/tenantRef/policyRef; deletion job records state/target metadata without storing images C/D.

**Eight negative tests:** DTO contains imageBase64; URL query contains token; Cookie header hits proxy; exception message contains rejected phone; SDK HTTP wiretap body; AI prompt in span; MDC leak across threads; raw JSON routed to DLQ; alert full row sent to email; direct processor exporter bypassing collector; backup restore reinserting old logs; CI artifact containing document canary.

**Processor test:** vendor returning only received/accepted must not be recorded as all-copies-purged. **Restore test:** cold snapshot containing raw D must not open for queries/exports before review and policy reconciliation. **Canary test:** `SYNTHETIC_PII_CANARY_7V2` and `FAKE_TOKEN_CANARY_7V2` must not appear in prohibited sinks.

### Sample report

```text
Scope: OCR verification telemetry, source revisions and sinks reviewed.
Policy: LOG-PII-MINIMIZATION-V1 (example).

Verified:
- Application operational event now emits only allowlisted metadata.
- HTTP access log test uses route templates.
- Selected trace and metric attributes passed synthetic tests.

Pending / not verified:
- Old local agent buffers and DLQ.
- SIEM historical alert/email copies.
- Cold archive and backup snapshots.
- OCR/error-tracking processor retained copies.
- Test artifacts from prior production-derived snapshot.

Conclusion: NEW_RAW_LOGGING_PREVENTED_WITH_TESTED_SCOPE.
Historical copy reconciliation remains PENDING.
No basis yet for ALL_LOG_COPIES_PURGED.
```

This is an **illustrative report**, not an actual audit result.

## 49. Self-check questions

1. Does masking an email address in a dashboard prove the raw email never hit stdout?
2. Does JSON structured logging automatically prevent a `rawOcrText` field?
3. Can a single email regex detect all personal data and secrets?
4. Does a SHA-256 hash of a phone number automatically make it anonymous?
5. Can raw user IDs/emails be used as metric labels because transport is encrypted?
6. Should a `Bearer` token only have its first four characters masked for debugging?
7. Can an `OCR_TIMEOUT` event with duration/jobRef suffice for operations in many scenarios?
8. Can auto-instrumentation and SDKs emit logs/traces that the business logger never wrote?
9. Can baggage/MDC leak identity across service boundaries?
10. Does collector scrubbing automatically erase raw data already residing in node buffers?
11. On a schema violation, should the entire event be logged for review?
12. Do masked logs still require access controls, retention, and data classification?
13. Does an alert containing a full raw log create new copies/recipients?
14. Does deleting a SIEM index automatically delete cold archives, tickets, and processor logs?
15. Can a backup restore cause previously remediated raw data to reappear?
16. Are synthetic canary tests valuable yet insufficient to prove uninspected paths are leak-free?
17. Can an audit event record a policy decision without storing denied document contents?
18. When a leaked credential is discovered, is log redaction alone sufficient remediation?
19. If a collector outage occurs, must fail-safe behaviors be defined for audits/debugging?
20. Should `ALL_COPIES_DELETED` be declared while vendors and backups remain pending?

**Answers:** Questions 1–6, 10, 11, 14, 18, and 20 are **no**; questions 7–9, 12, 13, 15–17, and 19 are **yes**. Key principle: **reduce data right at the source**, check every sink/copy, and report your exact level of certainty.

## Takeaways

**Masking PII in logs is an end-to-end data minimization and observability design problem**, not just a regex replacing emails with asterisks. Start with **inventory, classification, processing purpose, event schema allowlists, and permissions/retention**, then have applications emit **event codes, durations, route templates, scoped references, and reasonCodes** instead of request/response bodies, raw exceptions, SQL parameters, tokens, OCR text, or AI prompts. Add **formatter/collector/egress filtering** as defense in depth, but never treat them as proof that raw data never appeared in stdout, SDKs, agent buffers, or direct vendor exporters. Inspect **logs, traces, metrics, MDC/baggage, errors, alerts, SIEM/APM, retries/DLQ, cold archives, backups, processors, and test clones**, using **synthetic canaries alongside negative tests** to catch leaks and schema drift. **Masking/pseudonymization is not anonymization by itself; masked logs still require least privilege and justified retention.** Once PII/secrets have leaked, **stop new writes, restrict access, handle each copy, and rotate credentials if needed**, distinguishing `REQUESTED`/`VERIFIED`/`PENDING` and reporting outcomes strictly within scope. The goal is **telemetry sufficient for operations and auditing, without storing or spreading personal data beyond approved purposes and lifespans**.
