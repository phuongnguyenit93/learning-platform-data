# Telemetry Data Minimization

## 1. Why Does Good Observability Not Require Collecting Everything?

A Spring Boot e-learning platform provides login, course enrollment, assignment submission, grading, and certificate issuance. Operations wants to know which APIs are slow, when errors occur, login failure rates, how many transactions require retries, and which services cause bottlenecks. For "easy debugging", an old configuration sent entire HTTP request/response bodies, headers, URLs, user IDs, emails, IPs, stack traces, and session replays to an external telemetry system.

When a submission fails, logs can capture learner submissions; in the login flow, headers can carry bearer tokens or cookies; in traces, URLs can contain password-reset tokens. A performance dashboard only needs call counts and response latency, yet the system stores per-user identifying data across multiple copies.

This scenario shows: **collecting more telemetry does not mean better observability**. Excess data increases exposure risk, storage/indexing costs, the number of people able to access sensitive data, retention complexity, and re-identification risk. A record kept "just in case" creates governance obligations from the moment it is emitted.

**Telemetry** is data emitted by applications, infrastructure, devices, or collection tools to understand system state, activity, and behavior: logs, metrics, traces, events, health signals, browser monitoring, error reports, and other technical traces. **Telemetry data minimization** means redesigning *purpose, timing, granularity, scope, data fields, frequency, and lifecycle* so the system collects **as little as possible while still sufficient** for operations, security, and defined obligations.

Within the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, **Telemetry data minimization** belongs to the **Collection Data Minimization** chapter. It connects the policy chain **inventory → sensitivity labeling → defining purpose and sharing scope → collection minimization → masking/derived-data controls → retention, deletion, logs, copies, and test data**.

### Learning Objectives

After this lesson, learners can:

1. Distinguish logs, metrics, traces, audits, security events, analytics events, and session replay by purpose.
2. Build a **purpose–field contract**: why a field is needed, who may use it, at what granularity, and how long it is kept.
3. Identify PII, access secrets, business data, and linkable data inside telemetry.
4. Design **source-side allowlists**, restricting payloads, headers, URLs, and high-cardinality attributes.
5. Understand sampling, aggregation, truncation, bucketization, pseudonymization, and their limitations.
6. Retain sufficient signals for operations and security detection without over-collecting.
7. Manage telemetry paths through SDKs/agents, collectors, queues, backends, dashboards, vendors, and backups.
8. Apply privacy-by-design to Spring Boot/Micrometer applications or tracing instrumentation.
9. Define tests, metrics, and incident response workflows when telemetry accidentally captures sensitive data.

## 2. Distinguishing Telemetry Types and Purposes

### 2.1. Do Not Dump Everything into One "Observability Data Lake"

| Type | Questions Typically Answered | Minimal Usually Useful Data | Risk If Over-Collected |
| --- | --- | --- | --- |
| **Metric** | What are throughput, error rate, latency, and resource usage? | Counters, histograms, gauges, and low-cardinality labels | User IDs, dynamic URLs, IPs cause high cardinality, re-identification |
| **Application log** | Why did a processing step fail or change? | Event type, error code, service, appropriate request/correlation ID | Logging request bodies, secrets, PII, or exceptions carrying raw data |
| **Distributed trace** | Which services did a request traverse, and where was it slow? | Trace/span IDs, normalized operation names, duration, status, service | Baggage, attributes, and span events holding user profiles |
| **Security audit** | Who performed a sensitive action, with what outcome, and when? | Actor reference, action, object ref, outcome, trusted source | Exposing personal histories, missing integrity protection, over-retention |
| **Security detection event** | Is there anomalous behavior requiring alerts? | Signal, timestamp, scope, risk level, outcome | Excessive fingerprinting or storing every raw request |
| **Product analytics** | Which workflows did users complete? | Business events and purpose-justified properties | Detailed off-purpose behavioral tracking |
| **RUM/browser telemetry** | Is the browser slow or failing? | Web vitals, route template, coarse device class, safe errors | Full URLs, input fields, DOM, session IDs, IPs |
| **Crash/error report** | Which code failed, at what rate, and with what impact? | Safe exception type, stack location, release, request ref | Local variables, heap dumps, requests/responses, tokens |
| **Session replay** | Reproducing interactive experiences? | Permitted data only, under specific purposes | Recording screens, typed text, others' info, payment details |
| **Infrastructure telemetry** | How are CPU, RAM, queues, network, storage? | Per-node/pool/service metrics, controlled technical IDs | Paths, environment variables, process arguments containing secrets |

All of these can be useful data, yet do not automatically need **the same granularity, the same viewers, or the same retention duration**. For instance, API error rates by service fit operations dashboards; MFA modification details may need a separately protected security audit store.

### 2.2. Telemetry Differs from Business Records

Learning outcomes, certificates, and payment transactions are primary business records. A log `"user completed course"` is only a technical trace or operational event if its purpose is debugging/monitoring. Never use raw logs as the primary store for learning outcomes, and certainly never copy entire learner records into logs "to guarantee we have data".

Conversely, **audit events** needed for accountability may contain reference identifiers and require high integrity protection. Minimization does not mean stripping every identifier from every audit: retain information *truly needed* to detect fraud, reconcile actions, and satisfy applicable obligations.

### 2.3. Three Independent Decisions

Every telemetry line must answer three separate questions:

1. **Must this record be emitted at all?** For example, if aggregate metrics suffice, do not emit a detailed event per page load.
2. **If yes, which fields and granularity are needed?** For example, request route template rather than URLs containing user IDs.
3. **Once collected, who receives it and for how long is it kept?** Metric backends, security SIEMs, third-party APMs, and archives have distinct purposes/retention.

Deleting data only after it has spread across multiple systems cannot replace the first two decisions.

## 3. Collection Minimization Principle: Reduce Before Writing

### 3.1. Priority Chain

For each signal, evaluate in order:

**Do not emit → aggregate instead of detailed records → select exact fields → reduce granularity → process at source → filter in transit → limit destinations → retention/deletion.**

For example, a dashboard needs error rate by route. A counter by `service`, `route_template`, `status_class` may suffice; no need to log `email` and full URLs for every successful request.

### 3.2. Why Collector-Side Filtering Alone Is Insufficient

Suppose the application emits:

```text
HTTP POST /login
Authorization: Bearer <token>
body: {"email":"learner@example.test","password":"<secret>"}
```

The collector later strips `Authorization` and `password`. Yet before reaching the collector, those sensitive values may already have traversed:

- In-process/agent buffers.
- Network links to the collector.
- Sidecars, proxies, or intermediate queues.
- Diagnostic dumps if the agent crashes.
- Other HTTP middleware or crash handler logs.

**Principle:** never write/attach secrets to signals at the emission point. Collector filters are defense-in-depth, not the sole control.

### 3.3. Privacy, Security, and Utility

Not collecting every field is minimization, yet dropping too much information can blind systems to unauthorized access. Determine the **minimum sufficient level for justified purposes**, rather than enforcing a blanket "zero telemetry" rule for all events.

For example:

- Failed-login metrics usually do not need raw emails.
- Brute-force counters may need short-lived keys by account/network stored in a separately protected zone.
- Authentication-factor change audits may need actor/object references and timestamps for investigation.
- Security-monitored queries must hold enough data to detect abuse without storing raw request bodies or credentials.

**Tune to risk, purpose, and actual effectiveness**, without merging security logging into product analytics.

## 4. Telemetry Inventory: Sources, Fields, Recipients, and Copies

### 4.1. Common Data Flow

```mermaid
flowchart LR
    BROWSER["Browser / Mobile SDK"] -->|"Selective RUM and analytics"| EDGE["Telemetry ingress"]
    APP["Spring Boot application"] -->|"Logs, metrics, traces"| AGENT["SDK / Agent"]
    AGENT --> COL["Collector / processing"]
    EDGE --> COL
    COL --> MET[("Metric backend")]
    COL --> LOG[("Log backend")]
    COL --> TRACE[("Trace backend")]
    COL --> SEC[("Scoped security audit/SIEM")]
    LOG --> DASH["Dashboard / alert"]
    TRACE --> DASH
    MET --> DASH
    COL --> QUEUE[("Queue / retry / DLQ")]
    QUEUE --> STORE[("Backup / archive if any")]
```

This diagram is illustrative only. A system may send directly from SDKs to vendors, or traverse multiple agents/collectors. All of those **are data flows requiring inventory**, even when the product name contains "monitoring".

### 4.2. Minimal Inventory per Telemetry Stream

| Inventory Field | Question |
| --- | --- |
| `stream_id` and `schema_version` | Which signal, under which data contract? |
| `source_service`, `environment` | Where emitted, prod or test? |
| `signal_type` | Log, metric, trace, event, replay, or crash report? |
| `purpose_id` | SLO observation, error investigation, abuse detection, audit, or product analytics? |
| `data_categories` | Does it contain personal data, credentials, learner content, or any sensitive data? |
| `allowed_fields` | Which fields are emitted and collected? |
| `prohibited_fields` | Passwords, OTPs, tokens, request bodies, and other unneeded data? |
| `collection_frequency` | Every request, sampled, windowed, or risk-triggered? |
| `granularity` | By service/route/status or per individual? |
| `owner`/`steward` | Who is accountable for purpose, labels, and schema? |
| `recipients` | Collectors, backends, vendors, SIEM, dashboards, and which staff? |
| `retention_policy` | When deleted/downsampled, and what exceptions exist? |
| `lineage` | Transformations, copies, indexes/aggregates, and export paths? |
| `review_triggers` | Adding fields, enabling new instrumentation, changing vendors, opening debug? |

Never put **real values** of tokens, personal IPs, or emails into catalogs merely to describe schemas. Inventories record **data categories and handling rules**, not a data dump.

### 4.3. Purpose–Field Matrix

| Purpose | Fields Potentially Sufficient | Usually Unneeded |
| --- | --- | --- |
| Monitor API latency | Service, route template, duration bucket, status class | Email, request body, user ID, query string |
| Monitor business errors | Event type, safe error code, request ref, component | Entire entity, submission contents, auth data |
| Measure queue backlog | Normalized queue name, size, age, consumer group | Message/payload contents, learner ID |
| Investigate password resets | Actor/account reference, action, outcome, request ID, timestamp | New/old passwords, reset tokens, OTPs |
| Track certificate issuance errors | Appropriate workflow ID, rule version, failure code | Document scans in logs |
| Report learner completion counts | Course group, period, counts after small-group checks | Per-session records, email, IP, device |
| RUM experience measurement | Route template, coarse browser family, periodic LCP/CLS/INP | Form text, full DOM, tokens, personal query URLs |
| Diagnose query errors | Query template/operation ID, duration, error class | SQL bind parameters with PII, fully literalized queries |

**Distinguish "potentially sufficient" from "always sufficient":** for rare incidents, a **time-bounded, approved** elevated debug mechanism may be needed. That does not justify enabling high-detail collection for everyone at all times.

## 5. Identifying Sensitive Data in Telemetry

### 5.1. Easily Exposed Categories

| Category | Risk Locations | Consequences |
| --- | --- | --- |
| **Authentication data** | Authorization header, Cookie, Set-Cookie, JWT, reset token, OTP, API key | Account or session takeover |
| **Direct identifiers** | Email, phone, name, ID number, user ID | Links data to an individual |
| **Quasi-identifiers** | IP, device ID, rare user-agent, exact timestamps, personal routes | Correlating multiple traces to identify |
| **Business content** | Submissions, grades, support notes, verification documents | Privacy breach and business confidentiality loss |
| **System secrets** | Database URLs with credentials, service tokens, private keys, env vars | Infrastructure compromise |
| **Behavioral data** | Pages viewed, interaction durations, learning paths | Building off-purpose tracking profiles |
| **Inferred outputs** | Risk segments, scores, behavioral predictions | Privacy and wrongful decision risk |
| **Addresses/paths** | URLs with tokens, file paths with emails, object keys with names | Data exposure via error logs or traces |

A pseudonymized `user_id` or hashed email **can still be personal data** if linkable back to a person. Hashing does not automatically anonymize; directly hashing small-domain values can even be reversed via lookup.

### 5.2. Spots Developers Often Overlook

- `toString()` on requests/DTOs, ORM entities, or exceptions.
- Query strings in HTTP URLs, redirect locations, and referers.
- Tracing baggage headers or custom correlation headers.
- SQL bind variables, message broker keys, event payloads.
- Span names concatenated directly with emails, product IDs, or dynamic URLs.
- HTTP client instrumentation auto-logging headers/bodies when options are turned on.
- Debug dumps, heap dumps, thread dumps, core dumps, health endpoints.
- Custom attributes in browser analytics and session replay.
- Stack traces containing exception messages built from raw input.
- Files uploaded in support tickets attached to telemetry events.

**Do not search only for the string `password`.** Secrets can sit in `authorization`, `credential`, `access_key`, pre-signed URLs, message payloads, or free text without fixed field names.

### 5.3. Log Injection and Integrity Loss

Interpolating raw user input directly into logs allows newline characters or forged text to create fake log lines, misleading investigations or hiding real events. Structured logging and proper escaping protect integrity; **not logging excess input** reduces this risk as well.

For security audit events, evaluate protection against unauthorized modification/deletion and preservation of ordering, timestamps, and event provenance. Minimization must not strip accountability needed for genuine investigations.

## 6. Collection Reduction Strategies per Signal

### 6.1. Metrics: Aggregated Granularity, Low-Cardinality Labels

The primary purpose of many metrics is assessing **aggregate system behavior**, not tracking individuals. Choose stable, bounded dimensions such as:

- `service.name` or component.
- `deployment.environment`.
- Route template, e.g., `/courses/{courseId}/submit` instead of `/courses/C-07/submit`.
- HTTP status classes like `2xx`, `4xx`, `5xx` when sufficient for the purpose.
- Allowlisted exception classes or low-cardinality error codes.
- Region/zone at operationally needed granularity.

Never place `email`, `user_id`, `session_id`, raw URLs, tokens, or request IDs into metric labels. Even HMACs of user IDs scale with user count and remain linkable.

### 6.2. Logs: Schema-Driven Events Instead of Raw Payloads

Avoid:

```java
// Do not do this: may contain passwords, tokens, emails, or submission PII.
log.info("request={} response={}", request, response);
log.error("failed to submit assessment {}", assessmentRequest, exception);
```

Safer example:

```java
log.info(
    "event=assessment_submit_failed route={} errorCode={} requestId={}",
    "/courses/{courseId}/submit",
    safeErrorCode,
    requestId
);
```

`safeErrorCode` must come from a defined code set rather than raw exception messages carrying user input. `requestId` is a correlation reference, not an auth token, and should not encode emails or phone numbers.

### 6.3. Traces: Normalized Span Names and Selected Attributes

A trace serving latency analysis can suffice with:

```text
trace_id: <random trace identifier>
span.name: POST /courses/{courseId}/submit
service.name: learning-api
http.status_code: 503
duration_ms: 218
error.type: DownstreamTimeout
```

Do not put `learner_email`, bearer tokens, or full submission text into span attributes or events. If correlation to business records is needed, use a protected reference in a separate system with appropriate permissions and retention; **never attach user IDs to every span by default**.

### 6.4. Product Analytics: Purpose-Specific Events

Do not turn product analytics into an event stream carrying every account and browser attribute.

Instead of:

```json
{
  "event": "lesson_opened",
  "email": "learner@example.test",
  "phone": "0900000001",
  "fullUrl": "/courses/C-07/lesson/5?token=example-secret",
  "deviceFingerprint": "unique-device-string",
  "entireUserProfile": {"...": "full profile"}
}
```

A pattern aligned with measuring lesson opens could be:

```json
{
  "event": "lesson_opened",
  "eventSchemaVersion": 2,
  "courseCategory": "programming",
  "lessonType": "video",
  "timeBucket": "2026-11-30T07:00Z"
}
```

If cohort retention measurement is genuinely needed, design a purpose-scoped linkage mechanism with separate permissions, retention, and risk assessment. Do not add a persistent device identifier simply because the analytics tool supports it.

## 7. Metric Cardinality: Technical Cost Is Also a Minimization Signal

### 7.1. What Is Cardinality?

In time-series metrics, each combination of label values can create a new series. If a metric has:

- `method`: 3 values,
- `status_class`: 5 values,
- `user_id`: 100,000 values,

the theoretical combinations can reach **3 × 5 × 100,000 = 1,500,000 series**, before counting other dimensions. This is illustrative; actual series count depends on observed combinations.

Replacing `user_id` with `route_template` having 20 stable values drops theoretical combinations to **3 × 5 × 20 = 300**. The result is less personal data, lower cost, and lighter system load, while still tracking latency/errors per API.

### 7.2. Rules for Metric Labels

| Tag/Label | Recommended? | Rationale |
| --- | --- | --- |
| `service` | Usually appropriate | Few values; locates incident source |
| `route_template` | Usually appropriate | Controlled API granularity |
| `status_class` | Appropriate if sufficient | Reduces cardinality vs unbounded error strings |
| `region` | Depends on business need | Useful for infrastructure-scoped incidents |
| `tenant_id` | Not by default | Potentially many values; links customer/org |
| `user_id` or email | Avoid | Very high cardinality, privacy risk |
| `session_id` | Avoid | Unsuitable for aggregate metrics; identifies sessions |
| `http.url` | Avoid raw | Queries/paths hold PII/tokens; unbounded values |
| `exception.message` | Avoid | Free text holds inputs and spawns infinite series |
| `trace_id` | Never as metric label | Use controlled trace-linking mechanisms if genuinely needed |

### 7.3. Histograms and Time Granularity

For latency, per-route histograms are usually more useful than listing one million user-linked request timings. Pick buckets and resolution aligned with SLOs and incident detection. Per-minute/hour aggregates may suffice for trend reports; no need to retain raw events indefinitely.

**Do not use aggregation to mask counting errors:** if tail latency analysis is needed, select histograms with adequate resolution; a single overall mean can hide very slow requests.

## 8. Logging via Event Contracts

### 8.1. Contract for an Event

Example submission-failure event:

```yaml
telemetry_event:
  event_type: assessment_submission_failed
  schema_version: 2
  purpose: technical_error_diagnosis
  owner: learning-platform-operations
  classification: INTERNAL
  allowed_fields:
    - event_type
    - schema_version
    - timestamp
    - service
    - route_template
    - request_id
    - error_code
    - outcome
  prohibited_fields:
    - password
    - authorization_header
    - cookie
    - learner_email
    - submission_body
    - full_request_url
    - stack_local_variables
  recipients:
    - approved_log_backend
  retention_policy_ref: operational-error-telemetry
  review_triggers:
    - schema_change
    - new_export
    - logging_configuration_change
```

The `INTERNAL` label is illustrative; if event contents or linkability increase sensitivity, evaluate and assign an appropriate label. An event schema is a **contract**, yet technical enforcement is needed to prevent out-of-list fields from being emitted.

### 8.2. Allowlists Are Better Than Blocklists Alone

**Allowlists** explicitly define permitted fields. **Blocklists/redaction** catch additional unexpected sensitive patterns. Relying only on blocking `password` and `token` lets a new `secret_value` field or free-form log message slip through.

Key practices:

1. Assign schema versions and owners to each event family.
2. Use enums/error codes instead of raw exception text wherever possible.
3. Never serialize whole entities via `toString()` or generic JSON.
4. Bound message size, string lengths, and cardinality.
5. Test with payloads containing mock credentials/PII before production.
6. Set the default for unknown fields to **do not collect**, or route to review if business logic needs them.

A log backend supporting auto-masking does not absolve the application from avoiding excess emission.

### 8.3. Sampling and Log Levels

Do not log details of every successful request at `INFO` when metrics measure it adequately. Use:

- Metrics/aggregates for routine operations.
- Structured logs for anomalies or key state transitions.
- Dedicated audits for defined sensitive operations.
- Debug logging with explicit scope, duration, owner, and separate read permissions.

When elevating log levels from `INFO` to `DEBUG`, verify whether HTTP libraries, ORMs, auth modules, and SDKs auto-log raw headers, SQL parameters, or payloads. **Turning on debug to troubleshoot does not grant authority to collect PII or secrets.**

## 9. Distributed Tracing and Unintended Leak Paths

### 9.1. Trace Context Is Not a Carrier for Learner Identities

Trace context links spans across services; trace IDs and parent span IDs propagate to stitch request paths. **Baggage** or custom headers can carry extra attributes across many services, making them especially hazardous if holding emails, detailed roles, tokens, or user profiles.

Propagate only necessary and approved attributes. Never use trace baggage as a sync channel for full user profiles. If a downstream service needs identity for authorization, use designed authn/authz mechanisms—never trust identity fields in trace context to grant access.

### 9.2. Span Names and Attributes

| Avoid | Prefer Considering |
| --- | --- |
| `GET /learners/L-101/grades?email=x@y` | `GET /learners/{learnerId}/grades` |
| `Auth user learner@example.test` | `Auth verify credentials` |
| `SELECT ... WHERE email='learner@...'` | `db.operation=SELECT`, controlled query template/ID |
| `exception.message=Invalid token abc...` | `error.type=InvalidCredential`, safe error code |
| `request.body={full submission}` | `request.content_type=application/pdf` if truly needed |

Not every "nameless" attribute is harmless: a trace ID linkable to detailed logs can bridge back to personal data. Restrict access permissions, retention, and correlation scope.

### 9.3. Exemplars and Trace–Metric Links

Some metric systems support exemplars or links from histograms to traces. This aids tail-latency diagnosis, yet never put user IDs or tokens into exemplar labels. If traces may hold sensitive details, metric dashboards must ensure opening a trace respects **viewer permissions and trace backend policies**.

### 9.4. Pre-Collection and Post-Collection Sampling

**Head sampling** decides early whether to collect a trace; it reduces emitted/ingested volume, though it cannot predict which requests will fail or run slowly.

**Tail sampling** decides after observing a trace's outcome, useful for prioritizing slow or error traces. However, data may already have been instrumented, transmitted, and buffered temporarily in collectors before being dropped; **backend tail sampling is not source-side minimization**.

Combine SDK attribute restriction, sensible head sampling, and tail sampling where needed. Never claim "1% sampling" protects privacy if 100% of traces previously carried sensitive payloads to a processing point.

## 10. Browser Telemetry, RUM, and Session Replay

### 10.1. Collecting Web Vitals Without Collecting Personal Text

A user-experience dashboard may need only:

- Normalized route names like `/courses/{courseId}/lesson`.
- Performance metrics grouped by cohort and timestamp.
- Browser family/major version when genuinely aiding bug reproduction.
- Resource load results and normalized error classes.
- Coarse device groups, if justified.

There is no need by default to capture full URLs, referrers, query strings, form values, text areas, DOM snapshots, or individual activity histories. Distinct notice, consent, processing basis, or opt-out rules may apply by jurisdiction and design; never assume uniform rules everywhere.

### 10.2. Session Replay Is High-Risk Collection

Session replay can record interactions, clicks, scrolls, forms, images, or DOM. Data may include:

- Emails, phone numbers, addresses, assignment submissions.
- Payment details, identifiers, or support specifics.
- Account pages displaying data about multiple individuals.
- Sensitive server-rendered content not typed by the user.

**Never enable full-screen capture across all sessions by default.** Evaluate whether replay is truly necessary or whether error events, web vitals, aggregated UI actions, and state logs suffice.

If replay is needed for a specific purpose, design:

1. Strict page/user-segment scoping.
2. Masking and blocking capture of sensitive fields/DOM **before transmission**.
3. Inspection of backend-rendered content too, not just input fields.
4. Viewing permissions, audits, retention, and receiving vendor controls.
5. Regression tests after every UI change so new fields are not exposed.
6. A quick kill-switch when out-of-scope capture is detected.

Masking by specific field names can miss newly added elements; adopt conservative defaults and allowlist permitted regions where feasible.

### 10.3. Client-Side Error Reporting

Browser exceptions can attach:

- Full URLs with query tokens.
- DOM or state holding profiles.
- Local/session storage snapshots.
- Headers and network requests/responses.
- Browser environment attributes enabling fingerprinting.

Send only error class, release, sanitized stack location, route template, and request/correlation reference when sufficient. Inspect SDK "capture context", breadcrumbs, and network instrumentation in actual configuration.

## 11. Security Telemetry: Keep Needed Signals, Avoid Over-Surveillance

### 11.1. Do Not Erase Essential Security Evidence

To detect brute-force attacks, a system may need short-term failure counts per account or network. For admin permission changes, audit actor, target, action, outcome, and timestamp. Minimizing by stripping all linkability can blind systems to account takeovers or misconduct investigations.

Right approach:

- Define the threat model and minimum data sufficient for detection.
- Partition security telemetry separately from product dashboards.
- Collect exact identifiers **only where genuinely needed**, never broadcasting into metrics/traces.
- Apply TTLs, access limits, review conditions, and audits.
- Identify data kept longer for justified obligations rather than making exceptions for all events.

### 11.2. Temporary Rate-Limit Keys and Pseudonymous Identifiers

In some rate-limiting schemes, keys tied to account, IP, or device within a window may be needed. Short-lived IDs or **HMAC with a separately managed key** can limit raw value exposure in certain systems, while recognizing:

- HMAC/pseudonymization **does not automatically make data anonymous**.
- HMAC keys are secrets needing permissions, rotation, and change procedures.
- Key stability affects linkability over time.
- Design must not prevent authorized investigation of security events within proper scope.
- Outputs can still have high cardinality if each person maps to a distinct value.

Never push hashed user IDs into all metric labels just to claim privacy protection.

### 11.3. Separating Security Audits from Operational Logs

Example MFA change event may require:

```json
{
  "eventType": "authentication_factor_changed",
  "actorRef": "account-ref-protected",
  "action": "MFA_FACTOR_REMOVED",
  "outcome": "SUCCESS",
  "requestId": "req-817",
  "eventTime": "2026-11-30T07:20:00Z"
}
```

Never put TOTP seeds, recovery codes, tokens, or passwords into audits. If operational logs do not need `actorRef`, they can keep only `eventType`, outcome, and request reference to correlate when authorized. **Controlled traceability is better than duplicating raw identifiers across every stream.**

## 12. Filtering Architecture from Source to Backend

### 12.1. Defense Layers

```mermaid
flowchart TD
    APP["Application / Browser SDK"] -->|"Emit allowlisted fields"| AGENT["Local agent / SDK processor"]
    AGENT -->|"Block out-of-schema secrets/PII"| COL["Collector / gateway"]
    COL -->|"Route by purpose, policy"| ROUTE{"Signal type / classification"}
    ROUTE --> MET[("Metrics: aggregate / low cardinality")]
    ROUTE --> OPS[("Operational logs/traces")]
    ROUTE --> SEC[("Protected security audit")]
    OPS --> RET["Retention + RBAC + audit"]
    MET --> RET
    SEC --> RET
    COL --> DEAD[("Retry / DLQ needing protection")]
```

**Layer 1 — Instrumentation:** emit minimal fields; never capture raw bodies/headers/URLs containing personal data.

**Layer 2 — SDK/agent:** limit attributes, validate schemas, strip sensitive data if supported by the SDK before sending.

**Layer 3 — Collector/gateway:** allowlist, transform, sample, and route by purpose/label; verify configs do not leak data in debug mode.

**Layer 4 — Backend:** read authorization, index selection, retention, data partitioning, export restrictions, and access monitoring.

**Layer 5 — Copies:** retry queues, DLQs, file buffers, archives, snapshots, data lakes, dashboard downloads, vendor support, and tests require separate governance.

### 12.2. Collectors Are Not Where Purpose Is Invented from Scratch

Applications and data owners must know purposes before instrumenting. Without field and recipient contracts, pushing everything to a collector and "letting it auto-detect PII" creates reliance on imperfect detection.

**Design pattern:** each stream has `purpose_id` and `schema_version`; collectors accept/forward only fields registered for that signal type, logging violations at metadata level instead of storing raw payloads for investigation.

### 12.3. Gateway Policy Pseudocode

```text
function processTelemetry(signal, streamContract):
    if streamContract is missing:
        return DROP_OR_QUARANTINE_WITHOUT_RAW_PAYLOAD

    if signal.source not authorized for streamContract:
        return DENY

    if signal.schemaVersion not supported:
        return REVIEW_SCHEMA_CHANGE

    sanitized = selectAllowlistedAttributes(signal, streamContract)
    sanitized = enforceMaxAttributeLength(sanitized)
    sanitized = removeProhibitedSecrets(sanitized)
    sanitized = normalizeRoutesAndErrorCodes(sanitized)

    if containsUnexpectedSensitiveValue(sanitized):
        alertWithSafeMetadata(signal.streamId, signal.eventId)
        return QUARANTINE_OR_DROP_BY_POLICY

    if exceedsBudget(sanitized, streamContract):
        return AGGREGATE_SAMPLE_OR_DROP_BY_PURPOSE

    return routeToApprovedRecipients(sanitized, streamContract)
```

Real implementations must decide explicitly **whether quarantine may store raw payloads**. For secrets, the safer approach is stripping from the stream and recording only alert metadata; a quarantine store holding raw payloads can become a major breach target. Any evidence-retention workflow requires authority, boundaries, and retention limits.

## 13. Sampling, Aggregation, and Collection Budgets

### 13.1. What Does Sampling Solve?

For an API handling many similar requests, sampling lowers the number of traces/logs or events stored and analyzed. However:

- Random 1% sampling can miss rare errors or security events.
- Head sampling does not know outcomes beforehand.
- Tail sampling may still collect/transmit data before dropping.
- Sampled records can still contain PII/secrets.
- Sampling rates can skew results if non-uniform across routes/user groups.

**Sampling is a volume-reduction technique, not a method to strip sensitive data from individual records.**

### 13.2. Purpose-Based Strategies

| Signal | Potentially Suitable Option | Note |
| --- | --- | --- |
| SLO metrics | Continuous counter/histogram aggregation | No identity-level labels needed |
| Routine success traces | Head sampling or per-route caps | Control attributes before sampling |
| Error/slow traces | Error-priority or tail sampling where appropriate | Affects data-in-transit and buffers |
| Detailed debug logs | Enabled per approved service/route/window | Never collect secrets; auto-expire |
| Mandatory security audits | Collect needed events per separate policy | Do not arbitrarily sample critical events |
| High-volume product events | Aggregated counts or representative samples | Assess statistical error and purpose |
| Session replay | Restricted by default; evaluated purposes only | Mask before capture; tight viewers/retention |

### 13.3. Aggregation and Accuracy

For learning reports, "quarterly completions per course" can be generated from the database via an authorized query rather than logging full per-learner analytics events and aggregating later.

However, when counting **unique individuals**, define deduplication rules; never replace an exact calculation with arbitrary sampling and report it as official figures. For small groups, assess inference risks from counts and publication permissions.

### 13.4. Budgets as Technical Guardrails

An organization can define budgets for:

- Permitted event types per service.
- Max fields and string lengths per event.
- Max attributes/span and distinct values per metric.
- Trace counts per window by route/service.
- RUM volume per page type and replay viewer count.
- Debug logging duration before reverting automatically to a safe baseline.

Thresholds must reflect real traffic and purpose; no universal budget fits every system. The goal is **catching data spills into telemetry before they become entrenched**.

## 14. Spring Boot Practice Model: Minimal Logs and Metrics

### 14.1. Structured Error Codes Instead of Logging DTOs

A learner assignment-submission endpoint should separate technical status from submission content. Illustrative code example:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class SubmissionTelemetry {
    private static final Logger log =
            LoggerFactory.getLogger(SubmissionTelemetry.class);

    public void recordFailure(String safeRequestId, String errorCode) {
        // Accept errorCode only from internal allowlist, never raw exception messages.
        log.warn(
            "event=assessment_submission_failed route={} requestId={} errorCode={}",
            "/courses/{courseId}/submit",
            safeRequestId,
            errorCode
        );
    }
}
```

This illustrates **limiting logged fields**, not all input validation. `safeRequestId` must be generated/validated appropriately without credentials or personal info; `errorCode` is a defined enum or code. If logging libraries still print stack traces/raw requests at another layer, this measure alone is insufficient.

### 14.2. Micrometer Metrics with Bounded Tags

In a Spring Boot app with Micrometer, increment counters by outcome and normalized route:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;

public final class SubmissionMetrics {
    private final MeterRegistry registry;

    public SubmissionMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordSubmit(String outcome) {
        String safeOutcome = switch (outcome) {
            case "success" -> "success";
            case "validation_error" -> "validation_error";
            case "dependency_error" -> "dependency_error";
            default -> "other";
        };

        Counter.builder("learning.assessment.submit.total")
                .description("Assessment submissions by bounded outcome")
                .tag("route", "/courses/{courseId}/submit")
                .tag("outcome", safeOutcome)
                .register(registry)
                .increment();
    }
}
```

This uses modern Java switch expression syntax; adjust if the project targets another Java version. Metrics never take `learnerId`, email, session ID, or request ID as tags. For high-scale apps, pre-register/cache meters to reduce overhead; check library configuration and actual series generated.

### 14.3. Do Not Capture Request Bodies in HTTP Logging

```text
Bad:
  event = login_request
  body = {"email": "...", "password": "..."}
  headers = {"Authorization": "Bearer ..."}

Better:
  event = authentication_attempt
  route = POST /auth/login
  method = password
  outcome = denied
  reason_code = invalid_credentials
  request_ref = req-123
```

If per-account rate limiting is needed, manage anti-abuse lock data in a separately protected store/logic with appropriate retention and scope. Never log raw passwords, MFA codes, or bearer tokens in error logs for troubleshooting.

### 14.4. SQL and Query Observability

Features like "show SQL with parameters" or logging ORM bind values can expose emails, tokens, support contents, and learner data. Measure query latency, operation names, tables/actions, or normalized statement templates at an appropriate level. Avoid logging raw bind parameters in production.

Disabling parameters in SQL logs must accompany checking logging in drivers, connection pools, APM agents, and database audits—never just a single application flag.

## 15. Sample Telemetry Contract and Data Governance

### 15.1. Illustrative Purpose-Based Configuration

```yaml
telemetry_collection_policy:
  policy_id: OBSERVABILITY-MINIMIZATION-V1
  owner: platform-observability
  default_unknown_field: DROP
  streams:
    - stream_id: http_request_metrics
      purpose_id: service_reliability_slo
      signal: metrics
      allowed_dimensions:
        - service
        - route_template
        - http_status_class
        - environment
      prohibited_dimensions:
        - user_id
        - email
        - session_id
        - full_url
        - authorization_header
      aggregation: request_counter_and_latency_histogram
      retention_policy_ref: metrics-slo-lifecycle

    - stream_id: submission_error_log
      purpose_id: technical_error_diagnosis
      signal: logs
      allowed_fields:
        - timestamp
        - event_type
        - request_id
        - service
        - route_template
        - error_code
      prohibited_fields:
        - request_body
        - learner_email
        - submission_content
        - token
      recipient: approved_operational_logging
      retention_policy_ref: operational-log-lifecycle

    - stream_id: factor_change_audit
      purpose_id: security_accountability
      signal: security_audit
      allowed_fields:
        - timestamp
        - actor_ref
        - account_ref
        - action
        - outcome
        - request_id
      prohibited_fields:
        - otp
        - totp_secret
        - password
        - recovery_code
      recipient: protected_security_audit
      retention_policy_ref: security-audit-lifecycle
  review_triggers:
    - new_attribute
    - sdk_configuration_changed
    - new_vendor_or_destination
    - debug_mode_enabled
    - incident_or_sensitive_data_detection
```

This is a **conceptual policy example**, not ready-to-run config for Micrometer, OpenTelemetry Collector, or an APM vendor. Every `allowed_*` rule must be implemented in SDKs, apps, pipelines, or collectors via real mechanisms; a YAML file alone blocks nothing without enforcement points.

### 15.2. Control Record for a Stream

```json
{
  "streamId": "submission_error_log",
  "schemaVersion": 2,
  "purposeId": "technical_error_diagnosis",
  "classification": "INTERNAL",
  "dataCategories": ["technical_error_metadata"],
  "source": "learning-api",
  "recipient": "approved_operational_logging",
  "retentionPolicyRef": "operational-log-lifecycle",
  "lastPolicyReview": "2026-11-30",
  "status": "ENFORCED",
  "evidenceRef": "telemetry-schema-review-18"
}
```

These values are illustrative and do not reflect a real system's config. Recording `ENFORCED` requires real evidence such as tests, pipeline checks, and actual ACLs, not just a self-asserted flag.

### 15.3. Responsibility Matrix

| Role | Decisions and Controls |
| --- | --- |
| Product/data owner | Analytics collection purposes and user data scope |
| Platform/SRE | SLOs, metrics, traces/logs needed for operations; budgets |
| Security | Security audits, detection, integrity protection, and access |
| Privacy/legal as scoped | Personal data processing conditions, contracts/jurisdictions, and subject rights |
| Engineering | Implement SDK instrumentation and schema allowlists |
| Data governance | Taxonomy, inventory, retention, and ownership |
| Vendor management | Recipients, subprocessors, usage rights, storage/retention/deletion |
| Reviewer/auditor | Verify active configurations and evidence |

Never assume that because SRE manages collectors, all data an SDK can emit should be collected, or that because security wants audits, all business payloads must go to SIEM.

## 16. Retention, Access, and Telemetry Lifecycle

### 16.1. Different Durations by Signal

| Stream | Lifecycle Needs | Questions |
| --- | --- | --- |
| High-resolution metrics | Immediate troubleshooting, periodic SLOs | Can data roll up and expire high-res series earlier? |
| Debug logs | Scoped incident diagnosis | Can activation window and TTL be tightly bounded? |
| Application error logs | Identify bugs, compare releases | Are raw messages needed or just error classes and references? |
| Distributed traces | Latency, dependency investigation | How long needed for incident analysis? |
| RUM and product analytics | Experience measurement, funnels | Individual events needed or grouped metrics? |
| Security audits | Trace critical actions | Do retention obligations and integrity controls differ from ops logs? |
| Incidents/evidence | Case-specific investigations | Scope, approval, retention reason, and review milestone? |

Do not apply one TTL to all streams. Do not specify fixed durations without assessing purpose, rules, and investigation needs; many systems have hot/cold tiers, archives, snapshots, and vendor copies.

### 16.2. Roll-Up Instead of Indefinite Raw Retention

For metrics, keep high-resolution data for the window needed to diagnose, then roll up to hourly/daily figures if sufficient. When properly designed, keeping **aggregates** reduces long-term data and cost.

However, verify:

- Does aggregation preserve needed SLO/tail latency signals?
- Are small groups created that pose identification risks?
- Are raw copies still lingering in warehouses or backups?
- Do dashboards expose detailed data to broader audiences?

### 16.3. Log Access Is Also a Separate Decision

Availability dashboard viewers do not necessarily need search access to per-account MFA audit logs. Separate:

- General service metric dashboards.
- Operational logs for assigned SRE/engineering teams.
- Traces scoped to investigation needs.
- Security audits for authorized personnel, with access auditing.
- Incident evidence scoped to approved tickets/conditions.

Classification labels and category tags must control **who searches, exports, downloads, and shares telemetry**, not just who ingests it.

### 16.4. Deletion and Copies

When a valid deletion request arrives or retention expires:

1. Identify affected streams, subjects, timeframes, and linkable references.
2. Check specific obligations/exceptions such as security audits or retained incident records.
3. Locate data across agent buffers, collectors, queues/DLQs, backends, indexes, dashboard exports, archives, and vendors.
4. Execute deletion, de-identification, or expiration per capability and policy at each store.
5. Check derived data such as aggregations, correlation tables, and training/test sets if any.
6. Assess snapshots/backups incapable of single-record deletion and restore workflows.
7. Record evidence and handled limits; never promise "immediately erased everywhere" without verification.

**Minimizing data at collection is cheaper and more effective** than hunting for a sensitive string across many systems with mismatched retention.

## 17. Telemetry from Vendors and Third Parties

### 17.1. SDKs Can Collect More Than Explicit App Configuration

When integrating APM, error trackers, session replay, or analytics SaaS, evaluate:

- What does the SDK capture by default, when does it send, and to which endpoints?
- Does it send request/response headers, query strings, DOM, or breadcrumbs?
- Does it generate persistent user or device identifiers?
- Is data stored across regions or transferred to subprocessors?
- Does the vendor use data to improve services/train models unless restricted?
- Are deletion APIs, retention settings, access limits, access logs, and contract terms in place?
- Which features must be disabled in production, test, admin portals, and password screens?

Do not treat an SDK's "anonymous" marketing claim as sufficient proof. Inspect emitted payloads and contracts using authorized test data; hashed IDs can still be linkable.

### 17.2. Do Not Open Egress "Just in Case for Debugging"

For backends inside controlled networks, route minimized metrics/logs through internal collectors first before deciding egress routes. Without valid demand/conditions, do not let every agent send raw telemetry directly to external endpoints.

This builds **clear collection boundaries** and tracks where data goes. Still, internal collectors require permissions, retention, and safeguards; internal hosting does not automatically make data safe.

### 17.3. Controlling Exports from Telemetry Backends

A dashboard button `Download all events` can create personal data copies even when raw bodies were excluded. Enforce policies by label, export permission, purpose, and recipients, with auditing and export TTLs. Users allowed to view aggregate figures should not automatically download raw event lists.

## 18. End-to-End Scenario: Spring Boot Learning Platform

### 18.1. State Before Minimization

System components:

- `auth-service`: login, MFA, password reset.
- `course-service`: display lessons and progress.
- `assessment-service`: submit assignments and grade.
- `certificate-service`: issue certificates.
- `web-client`: RUM and analytics.
- Observability stack: agents, collectors, metric/log/trace backends, and a security detection service.

After an incident, the team enabled:

| Source | Excess Configuration | Issue |
| --- | --- | --- |
| Auth HTTP logs | Logs all login headers/bodies | Tokens, cookies, passwords/OTPs exposed |
| Traces | Span name includes learner email | PII duplicated across services |
| API metrics | `learner_id` tag | High cardinality, easy linkage |
| Assessment errors | Serializes full submission DTO | Exposes assignment content in logs |
| Web analytics | Sends full URLs and form values | PII, query tokens, off-purpose tracking |
| Session replay | Enabled on all pages including profile | Records personal data and user content |
| Warehouse | Copies raw logs to build dashboards | New copy, broad permissions, unclear retention |
| Support tickets | Attaches production logs and screenshots | Copies outside main telemetry lifecycle |

### 18.2. Redesigning by Purpose

| Goal | Necessary Collection | Exclude |
| --- | --- | --- |
| API SLOs | Normalized route, method, status class, latency histogram | Email, user ID, raw URL, body |
| Submission failure rate | Event type, error code, request ref, service | Assignment text and contact info |
| Brute-force detection | Scoped counters, outcome, time window | Passwords and OTPs; logging all form inputs |
| Investigate MFA changes | Audit actor/account refs, action, outcome, time | TOTP seeds, recovery codes |
| RUM page speed | Route template, web vitals, browser family if needed | Full DOM, form values, query tokens |
| Completion count reports | Defined aggregates with small-group checks | Detailed individual events lacking purpose |
| Rare incident investigation | Scoped debug, request ref, safe error details | Unapproved raw payloads, indefinite logging |

### 18.3. Measurable Change Targets

The project team can define:

1. **0 authentication secrets** in permitted telemetry (a control and testing target, not claiming perfection).
2. Metrics carry no user/session identifiers or dynamic URLs.
3. Every stream has purpose, owner, schema, recipients, and retention.
4. Reduce series count and volume via normalized routes/aggregation while meeting SLOs.
5. All RUM/replay features have per-page collection, masking, and review configs.
6. Stop using raw logs in BI warehouses merely to compute aggregate counts.
7. Temporary debug has auto-expiry schedules and activation audits.
8. Tests verify emission points/collectors/vendors, not just application logger calls.

### 18.4. Incident A — Token Leaked via Exception Message

An HTTP client receives an error from an SSO provider. The exception message contains a raw URL with a query token, auto-logged by the logger, and forwarded to APM.

**Response:**

1. Halt further emission and filter error messages at source/agent per runbook.
2. Identify credential type, lifetime, and affected scope; revoke/rotate as needed.
3. Inspect logs/APM, queues, snapshots, and exports controlled by the organization; execute retention/deletion or restrict access.
4. Fix error handling: log error type and request ref, never raw URL.
5. Add regression tests for token-bearing queries, Authorization headers, and input-carrying exceptions.
6. Retain investigation evidence with proper permissions and duration; never paste tokens into tickets.

Fixing the logger alone **does not erase data already sent** to earlier stores.

### 18.5. Incident B — Metrics Explode into Millions of Series

A code change attached `user_id` as a tag on latency histograms. Soon the metric backend reported sharp memory and cost spikes.

**Dual root cause:** unbounded cardinality and personally linkable data flooding metrics.

**Remediation:** remove `user_id` from metric tags, replace with `route_template` and `status_class`, review created series/retention, add tests checking allowed label keys and alerting on cardinality budgets. If per-cohort learner analysis is genuinely needed, create a purpose-scoped, permission-restricted analysis rather than turning system-wide metrics into a behavioral store.

### 18.6. Incident C — Session Replay Captures Assignment Submissions

The RUM SDK defaulted to capturing a DOM section containing a text area with learner answers. Although the app team disabled input-value logging in Spring Boot, data still left the browser via another SDK.

**Remediation:** identify pages with sensitive content, halt out-of-scope replay/collection, configure pre-transmission blocking, inspect payloads in a test browser, coordinate with the vendor on stored replays, and assess appropriate obligations/notices. This shows **every telemetry source must be inventoried, not only backend logs**.

### 18.7. Complete Post-Minimization Design

```mermaid
flowchart LR
    WEB["Web UI: bounded vitals"] --> RUM["Approved RUM ingress"]
    AUTH["Auth service"] --> INS["Allowlisted instrumentation"]
    COURSE["Course/Assessment service"] --> INS
    CERT["Certificate service"] --> INS
    INS --> COL["Collector: validate/filter/route"]
    RUM --> COL
    COL --> MET[("Metrics: aggregate")]
    COL --> OPS[("Ops logs/traces: limited")]
    COL --> AUD[("Protected audit: purpose-specific")]
    MET --> DASH["SLO dashboards"]
    OPS --> DEV["Authorized SRE/Engineering"]
    AUD --> SEC["Authorized Security team"]
    COL --> POLICY["Telemetry contracts / monitoring"]
```

Telemetry paths must also be verified along less visible branches such as vendor buffers, DLQs, debug dumps, backups, and export files.

## 19. Testing and Verifying Collection Minimization

### 19.1. Test Matrix

| Test Case | What to Inspect | Expected Outcome |
| --- | --- | --- |
| Login with password, OTP, bearer token | Loggers, HTTP instrumentation, agents, collectors | Never emits secret values |
| Request URL containing email or reset token | Span names, HTTP logs, RUM | Only safe route template/URL |
| Exception containing raw input | Error events, stack traces | Does not copy sensitive input |
| Assignment submission with private text | Request DTOs, error logs, APM | No submission text in telemetry |
| New field added to event | Schema validation | Unreviewed field does not enter pipeline |
| `learner_id` tag added to metric | Metric validation/cardinality budget | Detected/blocked or alerted |
| Tracing baggage carrying email | Propagation and collector | Out-of-policy attributes neither passed nor stored |
| OCR/session replay on profile page | DOM masking and SDK network payloads | Sensitive profile content not transmitted |
| Ticket-scoped debug mode enabled | Expiry, approver, payload | Auto-expires; still never logs secrets |
| Collector unavailable | Buffers/retries/DLQs | No raw secret copies or public fallbacks |
| Metrics sampling/roll-up | SLO fidelity and small groups | Sufficient signal without misleading inference |
| Security audit of MFA change | Integrity, actor/action/outcome, permissions | Required evidence present, zero secrets |
| Vendor dashboard export | Permissions and exported files | Metrics-only viewer cannot download detailed audits |
| Retention expired | Hot indexes, archives, backups, vendors | Handled per policy; actual state verified |
| Old snapshot restored | Permissions, retention, banned fields | Does not reopen access or emit out-of-policy old data |
| Test/training sets for detectors | Source documents/records | Does not copy real credentials or profiles needlessly |

Tests should generate **mock strings** matching secret and PII shapes, never using production passwords or tokens. To verify fields are not recorded, inspect both **source egress payloads and actual sinks** with authorized testing, not just grepping one log call in code.

### 19.2. Negative and Positive Verification

**Negative tests:** confirm what **must never appear** (passwords, bodies, user ID tags, URL queries, sensitive DOM).

**Positive tests:** confirm the system **still observes** what operations need (5xx rates by route, p95/p99 latency, dependency timeouts, scoped failed login counts, MFA change audits).

Running only negative tests and wiping all telemetry blinds operations during incidents. Running only positive tests lets sensitive payload additions slip past undetected.

### 19.3. Allowlist-Based Schema Test Pattern

```text
assert keys(metric.tags)
    subsetOf {"service", "route_template", "status_class", "environment"}

assert keys(assessmentErrorEvent)
    subsetOf {"event_type", "timestamp", "request_id",
              "service", "route_template", "error_code"}

assert not containsSecrets(telemetryPayload)
assert not containsRawRequestBody(telemetryPayload)
assert telemetryContract.hasPurposeAndRetention()
```

This is **test pseudocode**, not claiming a secret scanner catches every secret. Combine code structure, schemas, SDK config inspection, and intentional test payloads.

## 20. Operational Metrics and Change Reviews

### 20.1. Measuring Quantity and Quality

| Metric | What It Measures? | Misinterpretation to Avoid |
| --- | --- | --- |
| Telemetry streams with purpose/owner | Inventory coverage | Having a record does not guarantee policy enforcement |
| Allowlist-compliant field ratio | Schema control | Does not guarantee free-text values inside fields are safe |
| Secret/PII detections in pipeline | Data leak alerts | Zero detections does not prove zero leaks |
| Cardinality/series per metric | Cost and granularity | Fewer series does not always ensure SLO fidelity |
| Bytes/events per request | Collection volume | Fewer bytes does not always mean less sensitive data |
| Error/trace diagnostic coverage | Operational utility | High coverage with raw payloads is not the goal |
| Debug mode duration | Temporary processing limit | Short duration does not waive secret protection |
| Approved session replay count | Sensitive capture scale | Even small numbers need masking and governance |
| Streams with proper retention/ACLs | Governance readiness | Configs must be verified at sinks and copies |
| Vendors/destinations receiving data | Sharing surface | Fewer destinations fail if each receives full payloads |
| Time to remediate logged sensitive data | Response capability | Must cover records emitted prior to fix |

### 20.2. Review Triggers

Changes that must trigger telemetry contract review:

- Adding event types/fields or metric tags.
- Updating SDKs/agents, frameworks, HTTP logging filters, or APM configs.
- Enabling distributed tracing, baggage, session replay, crash capture, or SQL parameter logging.
- Launching features with new personal data, such as ID verification or open-ended answers.
- Routing services through new collectors/vendors/regions.
- Raising log levels or enabling debug for broad requests.
- Changing retention, granting dashboard/export permissions, or reusing data for new purposes.
- Discovering secrets in logs, cardinality spikes, or user reports.

Never alter production collection configuration without recording change provenance, appropriate approvers, tests, and a rollback plan for risky cases.

### 20.3. Balanced Scorecard

A strong solution simultaneously:

1. Reduces collected and propagated personal data and secrets.
2. Preserves enough visibility for SLO monitoring and error diagnostics.
3. Preserves genuinely needed audits and security detections.
4. Keeps cardinality, volume, and cost reasonable.
5. Ensures retention, export permissions, and deletion operate properly.

Never use **"GB reduced"** alone as the sole target; you could cut harmless logs while letting one sensitive token leak into traces.

## 21. Common Misconceptions

| Misconception | Problem | Appropriate Practice |
| --- | --- | --- |
| "Collect everything then redact later is enough." | Secrets traverse SDKs, agents, networks, and buffers | Trim fields at source; collectors are defense-in-depth |
| "Logs stay internal so minimization is unneeded." | Many staff, systems, backups, or vendors may access | Classify logs, purpose, ACLs, retention, and exports |
| "Hashed email is completely anonymous." | Can be guessed or linked via keys | Assess pseudonymization; never auto-downgrade labels |
| "Trace ID grants permission to read everything." | Trace is a reference, not authorization | Role- and purpose-scope traces/logs |
| "Baggage is a convenient place to share user profiles." | Spreads PII across many services | Carry only permitted attributes; never use as auth proof |
| "1% sampling means privacy." | 1% still holds secrets; tail sampling already captured | Strip secrets; limit source and transit |
| "Metrics with user IDs help debugging." | Cardinality and individual tracking explode | Aggregate by route/status; separate authorized correlation |
| "No PII in logs means safe." | May reside in traces, replay, crash, queues, vendors | Inventory all sources and sinks |
| "Debug is an exemption allowing password logging." | Leaked secrets directly enable takeover | Use error codes, references, and approved data only |
| "Without collecting IPs attacks cannot be detected." | Some detections need network signals | Collect minimally in separate TTL/access-scoped security flows |
| "Audits and product analytics share retention." | Different purposes and obligations | Per-signal contracts and retention |
| "Session replay masked inputs so zero PII." | DOM text and rendered data can be sensitive | Configure/test per page; mask before transmit |
| "Metric backends are not personal data." | Tags/series can hold identifiers | Control cardinality and categories |
| "Disabling SDK instrumentation fixes leaked logs." | Earlier data remains in backends/backups/vendors | Incident response and copy handling |
| "Source retention auto-applies to all derived telemetry." | Indexes, queues, and vendors have different lifespans | Manage lifecycle per destination |
| "Fewer logs always mean safer." | May blind abuse/incident detection | Keep purpose-sufficient telemetry; separate security audits |

## 22. Practical Exercise

A Spring Boot application runs a learning platform with three flows: login, assignment submission, and video lesson viewing. Currently:

- Backend HTTP logging logs headers and bodies on all requests.
- Micrometer carries `userId`, `fullPath`, `status` tags.
- Distributed tracing attaches `learnerEmail` to every span and propagates it via baggage.
- Browser SDK captures full URLs, DOM snapshots, and session replay by default.
- Security team uses login logs for brute-force detection.
- Data team copies raw logs to the warehouse to compute course completion rates.
- Support system attaches log files into tickets.

### Requirements

1. Inventory all telemetry sources and sinks, including SDKs, agents, collectors, queues, dashboards, warehouse, vendors, backups, and tickets.
2. Assign `purpose_id` to each stream; identify streams mixing two purposes.
3. Build a purpose–field matrix for SLOs, submission debugging, brute-force detection, and completion reporting.
4. Identify at least ten fields that should not be emitted on existing streams.
5. Replace `fullPath` with `route_template` and explain the benefits.
6. Given 4 methods, 5 status classes, and 50,000 user IDs, calculate theoretical series combinations with all three dimensions; compare with 25 route templates.
7. Design a failed-submission log omitting assignment contents while still identifying error codes.
8. Explain how to retain brute-force signals in security flows without logging passwords, OTPs, or raw bodies.
9. Explain the difference between head sampling and tail sampling regarding when data has already been collected.
10. Propose controls for RUM/session replay on profile pages and assignment-editor pages.
11. Write an allowlist schema for one metric and one log event with source, purpose, owner, and retention.
12. Design a test catching a developer accidentally adding email to trace baggage.
13. Explain how to build the course-completion dashboard from aggregated business data instead of raw logs.
14. Describe incident response when a real token leaked into an APM vendor's logs.
15. Design retention, access rights, export policies, and deletion handling for three stream types.
16. List metrics proving telemetry reduced PII while maintaining observability quality.

### Reference Guidance

For Question 6, `4 × 5 × 50,000 = 1,000,000` theoretical series combinations with `userId`; using 25 route templates yields `4 × 5 × 25 = 500`, assuming other tags unchanged. Do not extrapolate storage size from this without knowing traffic distribution and backend storage details.

A solid solution **reduces personal data emission before entering telemetry**, retains the right metrics/logs/audits to debug and detect attacks, protects ingress and sinks, and enforces retention plus handling of existing copies. "Sampling enabled" or "emails hashed" are incomplete answers.

### Telemetry Data Minimization Implementation Checklist

- [ ] Inventoried logs, metrics, traces, security audits, analytics, RUM, replay, crashes, and debug dumps.
- [ ] Every stream has purpose, owner, schema version, recipients, and retention.
- [ ] Primary business events are separated from operational telemetry.
- [ ] Request/response bodies and sensitive headers are not logged by default.
- [ ] Source-side field allowlists exist and are verified at collectors/backends.
- [ ] Passwords, OTPs, recovery codes, bearer tokens, and signing secrets never enter telemetry.
- [ ] Email, user ID, session ID, raw URL, and request ID are not used as metric labels.
- [ ] Route/span names are normalized; no personal paths/queries.
- [ ] Trace baggage and custom headers are checked for propagation.
- [ ] Error events use safe error codes instead of raw inputs/exception messages where feasible.
- [ ] PII/secrets in SQL bind params, library logs, APM, and crash capture are assessed.
- [ ] Sampling/aggregation match purpose, never substituting for redaction and authorization.
- [ ] Security audits keep needed signals without capturing auth secrets.
- [ ] Browser SDKs do not auto-capture DOM, forms, query strings, or broad replays out of policy.
- [ ] Session replay has pre-transmit capture/masking controls, per-page tests, and strict viewers.
- [ ] Collectors, retry buffers, queues, DLQs, archives, and vendors are inventoried/bounded.
- [ ] Telemetry backends enforce permissions per signal/category, not one global role for all.
- [ ] Debug logging has scope, accountable owner, and auto-expiry.
- [ ] Lifecycles exist for raw events, roll-ups, indexes, archives, backups, and exports.
- [ ] Negative tests block PII/secrets and positive tests confirm sufficient SLO/security evidence.
- [ ] Checks run upon SDK changes, added events/fields, vendor changes, logging toggles, and data leaks.
- [ ] Incident response exists for sensitive data entering telemetry, handling copies, and closing with evidence.

## 23. Key Takeaways

**Telemetry data minimization is right-sized observability design, not wiping out all monitoring signals.** Strong systems define purpose first, pick matching granularity, avoid emitting sensitive info at the source, isolate security audits, and limit storage and access to needed durations. **"Not collecting" is stronger than "collecting then trying to mask", yet sufficient diagnostic capability and security protection must still be verified.**

In `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, the core workflow is **telemetry inventory → purpose–field contract → allowlists and granularity reduction in instrumentation → sensible sampling/aggregation → filtering and classification by recipient → dashboard/export restrictions → retention, deletion, logs, backups, test data, and continuous review**. Measure success by both **sensitive data reduction and operational quality**, rather than just fewer log lines or fewer gigabytes.

**Directional References:** OpenTelemetry concepts on signals, attributes, and context propagation; Micrometer metrics instrumentation; OWASP Logging Cheat Sheet and sensitive data logging protection guides; NIST Privacy Framework on minimization and risk governance; NIST SP 800-53 on audit, access control, and information protection. Events, configurations, Java code, and numbers in this lesson are for educational use; production deployments must verify exact framework/SDK versions, schemas, organizational policies, and applicable obligations.
