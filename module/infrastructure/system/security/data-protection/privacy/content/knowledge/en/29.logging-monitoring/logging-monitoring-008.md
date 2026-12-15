# Correlation without leaking data

> **Chapter:** Logging and Monitoring  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY — privacy protection across the entire personal data lifecycle, from purpose specification, collection minimization, transparent notice, and exercising data subject rights to Privacy by Design, sharing governance, retention, data deletion, and privacy impact assessment.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain **correlation** in logging and monitoring: linking events belonging to the same request, transaction, or business flow to troubleshoot errors and investigate security incidents.
2. Distinguish **request ID, trace ID, span ID, event ID, and pseudonymized subject identifiers**, knowing when to use each.
3. Design structured logs traceable across services without directly recording personal data, authentication secrets, or unnecessary business content.
4. Identify where sensitive data leaks into logs, traces, metrics, alert notifications, search systems, and third-party monitoring platforms.
5. Apply **Privacy by Design** to control collection, sharing, access, retention periods, deletion of monitoring data, and privacy impact assessment.
6. Perform testing to confirm correlation continues working after minimizing recorded data.

## 2. What is correlation, and why does it easily cause data leaks?

In a multi-service system, an operation may traverse a gateway, identity service, business service, queue, database, and notification tool. When errors occur, operators must stitch together log lines belonging to **the same execution flow**.

**Correlation** is linking related events, measurements, or spans using correlation identifiers and appropriate technical context. Example:

~~~text
[10:00:01] gateway    trace=ab12... status=202
[10:00:01] identity   trace=ab12... event=auth.request_accepted
[10:00:02] queue      trace=ab12... event=notification.enqueued
[10:00:03] worker     trace=ab12... event=notification.delivery_failed
~~~

From a single trace ID, operations knows notification delivery failed at the worker without putting emails, phone numbers, message contents, or authentication tokens into logs.

**Privacy issues emerge** when teams try to correlate using readily available data such as emails, phone numbers, ID numbers, IPs, URLs containing tokens, or full request bodies. That approach may seem convenient initially, but it creates a secondary data store accessed by many staff and monitoring systems, potentially outliving the business data.

Example of an inappropriate log line:

~~~text
ERROR password_reset email=lan@example.org
token=eyJ...  url=/reset?token=eyJ...  reason=provider_timeout
~~~

It puts identifying details and potentially **secrets used to reset passwords** into the logging system. Even if the business table is well protected, logs become a new leak path.

Lesson goal: **observe system flows using technical identifiers and minimal data**, while governing permissions, retention duration, and access purposes for what must still be recorded.

## 3. Choosing the right correlation identifier

| Identifier | Scope and utility | Appropriate practice | Risk if misused |
|---|---|---|---|
| **Trace ID** | Connects the full journey of an operation across multiple services/spans. | Generate randomly with sufficient length; propagate through permitted services. | If reused long-term or exposed on public channels, may link actions unexpectedly. |
| **Span ID** | Identifies one processing step within a trace, linking parent–child relationships. | Generate per span; attach to trace ID. | Attaching sensitive attributes can disclose data inside the span. |
| **Request ID** | Traces a single request at an API or service boundary. | Use random identifiers; control inheritance from clients. | Using emails, session IDs, or user-supplied strings as request ID leaks secrets or invites spoofing. |
| **Event ID / Message ID** | Links an async message, retry, or business event. | Generate dedicated IDs; record needed relationships during queue processing. | If IDs embed real order numbers or account numbers, they remain identifiable data. |
| **Actor alias** | Connects actions of the same subject within an authorized monitoring scope. | Prefer pseudonymized aliases; limit scope, manage keys and retention. | One identifier stable across all systems increases individual tracking capability. |
| **Business entity ID** | Looks up specific orders, contracts, profiles, or resources. | Log only with clear investigative need and corresponding access controls. | Business IDs may constitute personal data or join keys across systems. |

**No single ID works well for every purpose.** A trace ID usually needs to exist only for the duration of a single request; an actor alias may serve multi-action investigations over time, thus carrying higher linkage risk and requiring clear justification.

### 3.1. Random IDs vs. personally identifying information

A randomly generated trace ID not derived from user data avoids exposing details in the ID value itself. Yet it **does not automatically make logs anonymous**: if a trace is tied to an account, IP address, URL, and specific timestamp, it can still link back to an individual.

### 3.2. Correlation IDs are not authentication secrets

Never use correlation IDs as session cookies, access tokens, OTPs, or proof of authorization. Knowing a trace ID must not grant extra permission to view business data. Support tools may allow looking up a trace, but must **enforce permissions on monitoring records** rather than letting anyone with an ID read every span.

## 4. Reference architecture: flow-based correlation without PII

~~~mermaid
flowchart TD
    A["Client sends request"] --> B["API Gateway: authenticate, authorize"]
    B --> C["Create/validate trace context at trust boundary"]
    C --> D["Service A: structured log using field allowlist"]
    D --> E["Service B: continue trace, own span"]
    E --> F["Queue: propagate permitted trace context"]
    F --> G["Worker: log outcome and safe error code"]
    D --> H["Telemetry collector: filter sensitive info"]
    E --> H
    G --> H
    H --> I["Log/trace store: restrict permissions and retention"]
    I --> J["Minimized dashboards and alerts"]
~~~

This flow has two protective layers:

- **At the source:** Applications emit only permitted fields; avoid placing raw data into messages, HTTP attributes, exceptions, baggage, and queue payloads meant for telemetry.
- **In transit and at destination:** Collectors or pipelines add filtering/validation, access control, encrypted transport, retention limits, and sharing policies. Centralized filtering is a **second safety net**, not a substitute for minimizing data at log creation.

A successful trace path should show **where, when, and what happened**. It normally does not need to record **the person's name, password, or private content**.

## 5. Designing structured logs: fields to include and exclude

### 5.1. Minimal operational event pattern

Example JSON log using synthetic data:

~~~json
{
  "timestamp": "2026-11-30T03:00:02Z",
  "level": "WARN",
  "service": "notification-worker",
  "environment": "production",
  "event_name": "notification.delivery_failed",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "message_id": "c9fd3fb9-5180-452a-91c0-01b70dcab93b",
  "delivery_channel": "email",
  "error_code": "PROVIDER_TIMEOUT",
  "retry_attempt": 2,
  "duration_ms": 1830,
  "outcome": "retry_scheduled"
}
~~~

The example shows which system failed, what type of error occurred, which retry attempt it was, and which trace the event belongs to. It contains neither the recipient email address nor the notification content.

Typically useful field groups:

| Information group | Examples | Limits |
|---|---|---|
| **Timing** | UTC timestamp, latency | Retain only necessary time precision. |
| **Technical source** | Service, environment, app version | Avoid attaching unnecessary internal metadata to public outputs. |
| **Flow relationship** | Trace ID, span ID, request ID, message ID | Never reuse IDs from tokens/cookies or user identifiers. |
| **Event type** | Event name, outcome code, normalized error code | Use predefined codes; never embed bodies/URLs in messages. |
| **Performance** | Duration, retry count, status class | Avoid attaching user or email labels to metrics. |
| **Security** | Auth outcome, action type, denial policy | Log only approved granularity; protect audit stores. |

### 5.2. Data to block or log only under approved exceptions

- Passwords, OTPs, access tokens, refresh tokens, API keys, session cookies, private keys, recovery codes, and password reset links.
- Request or response bodies containing personal info, health data, financial details, HR profiles, or message contents.
- ID numbers, emails, phone numbers, addresses, or full names without an explicit monitoring purpose.
- Query strings, Authorization/Cookie headers, full URLs containing free-form input.
- Error messages or stack traces containing SQL parameters, connection strings, paths with PII, or raw object values.
- IP addresses, user-agents, device IDs, or exact coordinates unless needed for a specific purpose.

IP addresses and user-agents are sometimes needed for abuse prevention or incident investigation. If so, treat them as **data potentially linkable to individuals**, separate security log purposes from performance monitoring, restrict viewers, and shorten retention appropriately. Never claim that all IPs must always be deleted in every case, nor that retaining IPs is harmless.

## 6. Pseudonymizing actors for correlation when strictly needed

Situations arise such as investigating repeated failed logins or detecting abuse spanning multiple requests. A single trace ID cannot connect actions of the same account. When there is an appropriate basis and purpose, the system may add an **actor alias**.

### 6.1. Never hash emails or phone numbers directly

Pattern to avoid:

~~~text
actor = SHA256(email)
~~~

Emails can be guessed from lists or public data. Others can hash candidate values to find matches; furthermore, the same hash becomes a join key across released datasets.

### 6.2. Use HMAC with a protected key and clear scope

One implementation option computes an HMAC over a **canonicalized stable internal identifier**, using a secret key stored in a key management system. Never use raw user data as the key.

~~~ts
import { createHmac } from "node:crypto";

function buildActorAlias(
  internalActorId: string,
  purposeScope: string,
  secretKey: Buffer
): string {
  if (!internalActorId || !purposeScope || secretKey.length < 32) {
    throw new Error("Invalid actor alias configuration");
  }

  const digest = createHmac("sha256", secretKey)
    .update("log-actor-alias:v1", "utf8")
    .update("\u0000")
    .update(purposeScope, "utf8")
    .update("\u0000")
    .update(internalActorId, "utf8")
    .digest("hex");

  return "v1:" + digest;
}

// Execute only inside authorized components.
// Never write secretKey or internalActorId to logs.
~~~

Here:

- **purposeScope** isolates linkage domains, such as abuse prevention versus performance observability. Using different scopes yields different aliases for the same actor, limiting off-purpose correlation.
- **The secret key** must be protected, access-controlled, scheduled for rotation, and absent from source code, public configs, or logs. Key management must fit the deployment model.
- **Version** supports policy migration. Key rotation can alter aliases; if cross-period investigation is needed, design a controlled transition process.
- **Input** is a canonicalized internal ID to avoid mismatches from email changes, casing, whitespace, or phone formatting.
- **Stability** should last only as long as the purpose requires. Do not share one global alias across analytics, marketing, support, and security investigations without justification.

HMAC reduces reverse-guessing when the key is protected, yet **does not turn logs into anonymous data**. Anyone holding the key, linkage tables, or cross-reference privileges with business systems can still tie the alias to an individual. Retaining an alias long-term also enables tracking a subject within that scope.

### 6.3. When should actor alias be omitted?

If you only need to investigate latency or an error in a single request, trace IDs and error codes suffice. When tracking the same account's behavior across requests is unnecessary, omit actor aliases altogether to minimize collected data.

## 7. Propagating trace context safely across services

In the tracing ecosystem, W3C Trace Context describes propagating traces across systems, commonly using HTTP headers such as **traceparent** and **tracestate**. Trace IDs and span IDs are technical correlation keys; these values should never be derived from emails, phone numbers, or account details.

### 7.1. Distinguish trace context from baggage

**Baggage** in observability systems can carry key–value pairs across services to enrich context. Because this data travels across multiple hops and may reach partners or unintended components, avoid putting emails, access tokens, customer addresses, or sensitive personal data into baggage.

Example:

~~~text
Better:
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01

Inappropriate:
baggage: user_email=lan@example.org,session_token=eyJ...
~~~

**Tracestate** is also not a safe place to store PII or secrets. Span attributes and telemetry resources must be controlled as well, not just header contents.

### 7.2. Trust boundaries

Never blindly trust every trace context arriving from the Internet:

1. Distinguish requests coming from trusted internal systems versus external clients.
2. Validate header syntax, length, and format per chosen standards and libraries.
3. Enforce policies on starting new traces versus continuing incoming ones at external organizational boundaries; balance cross-boundary traceability against tracking, spoofing, and ID-collision risks.
4. Restrict metadata propagated to partners; forward only strictly necessary attributes.
5. Never use a client-supplied trace ID as proof of authorization or as a data access key.

Where a partner processes data under contract, define who owns the trace, which attributes may be exchanged, retention limits, and which trace portions the partner may access.

### 7.3. Asynchronous flows and retries

In queues, message ID, trace context, and business attributes serve distinct roles. Message ID identifies a message; trace ID enables flow observability, while **retry_attempt** clarifies retry behavior. If a job runs long after the initial request finishes, systems can use span links or equivalent relationships to preserve proper trails depending on observability tooling.

Never stuff entire business payloads into trace attributes just to debug retries. For dead-letter queues, payloads may need retention for recovery; govern permissions, retention, and storage like business data rather than dumping them to logs by default.

## 8. Implementing a logger with a field allowlist

**Principle:** Applications emit **approved event names and attributes**, rather than concatenating free-form strings or dumping full objects.

### 8.1. TypeScript example: typed events

~~~ts
type Outcome = "success" | "failure" | "retry";

type SafeOperationalEvent = {
  event_name:
    | "auth.attempt_checked"
    | "order.processed"
    | "notification.delivery_failed";
  trace_id: string;
  span_id?: string;
  outcome: Outcome;
  error_code?: "INVALID_INPUT" | "PROVIDER_TIMEOUT" | "ACCESS_DENIED";
  duration_ms?: number;
  retry_attempt?: number;
};

function recordOperationalEvent(
  event: SafeOperationalEvent,
  emitJson: (value: string) => void
): void {
  // Runtime validation is still required at data ingestion boundaries.
  // TypeScript only reduces errors during development.
  const safe = {
    timestamp: new Date().toISOString(),
    event_name: event.event_name,
    trace_id: event.trace_id,
    span_id: event.span_id,
    outcome: event.outcome,
    error_code: event.error_code,
    duration_ms: event.duration_ms,
    retry_attempt: event.retry_attempt
  };

  emitJson(JSON.stringify(safe));
}

// Example: send only attributes needed to investigate the failure.
recordOperationalEvent(
  {
    event_name: "notification.delivery_failed",
    trace_id: "4bf92f3577b34da6a3ce929d0e0e4736",
    outcome: "retry",
    error_code: "PROVIDER_TIMEOUT",
    retry_attempt: 2
  },
  (json) => process.stdout.write(json + "\n")
);
~~~

This snippet is an **illustrative model**, not a production-complete library. Real implementations must add runtime checks for untrusted data, trace ID format validation, field size limits, secure transport, sampling, and logger error handling.

Avoid these logging patterns:

~~~ts
// Avoid: accidentally logs email, token, content, and new fields.
logger.info("notification failed", { ...requestBody, error });

// Avoid: logs raw URL with query containing recovery token.
logger.error("request failed: " + request.url);

// Better: use route template and approved error code.
logger.warn({
  event_name: "notification.delivery_failed",
  route: "/v1/notifications/:id",
  error_code: "PROVIDER_TIMEOUT",
  trace_id: traceId
});
~~~

Even with an allowlist, inspect fields such as **error message**, **route**, **tenant**, **resource ID**, and **user label**. If values originate from free-form input or can identify a user, a field-name allowlist alone is insufficient.

### 8.2. Do not rely on "regex stripping" as the sole defense

Regexes masking emails, phones, or tokens can miss alternate formats, encoded data, Unicode characters, nested JSON, or tokens inside error sentences. A more reliable strategy is **never passing sensitive values to the logger in the first place**, using detection and supplementary scrubbing filters as a second line of defense.

## 9. Where correlation commonly leaks data

| Surface | Risk example | Control to apply |
|---|---|---|
| **Access logs** | Recording full URLs with IDs, tokens, or search parameters. | Log route template, method, status class, and technical ID; never dump queries. |
| **Application logs** | Logging raw requests/responses, customer objects, form data. | Log structured events with attribute allowlists; separate authorized business investigation. |
| **Trace spans** | Attributes containing emails, SQL parameters, user query strings. | Configure instrumentation, restrict attributes, run automated and collector checks. |
| **Exception monitoring** | Stack traces with failed payloads, cookies, or local variable values. | Disable/block sensitive field capture; verify SDK policies. |
| **Metrics** | Attaching email, phone, or actor ID labels to time series. | Use only low-cardinality approved labels like service, status class, error code. |
| **Alerts/webhooks** | Sending raw log records to email, chat, or alerting vendors. | Alerts include only counts, severity, error code, and controlled lookup links. |
| **Dashboards/search** | Broad user groups searching by email or viewing all tenants. | RBAC/ABAC, tenant partitioning, field masking, access auditing. |
| **Exports/screenshots** | Exporting detailed log CSVs or sharing trace screenshots externally. | Separate export workflow, authorization, purpose review, and expiration. |
| **Telemetry vendors** | Shipping logs containing PII to SaaS monitoring platforms. | Define processor roles, sharing conditions, storage regions, access control, and retention. |
| **Test environments** | Copying real customer data to debug environments. | Use controlled synthetic or fake data; never copy real data arbitrarily. |

### 9.1. High cardinality in metrics is both a technical and privacy problem

A metric like:

~~~text
payment_errors_total{service="checkout",email="lan@example.org"} 1
~~~

both creates excessive time series (high cardinality) and pushes identities into a system with different access boundaries from security logs. Replace with:

~~~text
payment_errors_total{service="checkout",error_code="BANK_TIMEOUT"} 1
~~~

If analysis by a specific actor is required, use a separate authorized investigation workflow rather than attaching actors to general metrics.

### 9.2. Correlation can increase individual tracking capability

A stable pseudonym can connect behaviors over time, building a service usage profile. Therefore, restrict person-level correlation **strictly to the needed scope and timeframe**, and never share the same alias across unrelated purposes.

## 10. End-to-end scenario: investigating password reset failures

Suppose a user requests a password reset but receives no email. Operations needs to know at which step it failed, while support staff do not need to see the email, reset link, or token.

### 10.1. Risk-prone logging pattern

~~~text
[identity] POST /reset?email=lan@example.org
[identity] token=reset-token-xyz, user=lan@example.org
[mailer] send to=lan@example.org, link=https://app.example/reset?token=...
[mailer] provider timeout, request_body={...}
~~~

With this pattern, anyone viewing logs sees which account requested a reset and can access the sensitive link. Correlating events by email creates risk far exceeding diagnostic needs.

### 10.2. Trace-based correlation pattern

~~~json
{"timestamp":"2026-11-30T03:00:00Z","service":"gateway","event_name":"password_reset.accepted","trace_id":"4bf92f3577b34da6a3ce929d0e0e4736","outcome":"success"}
{"timestamp":"2026-11-30T03:00:01Z","service":"identity","event_name":"password_reset.job_enqueued","trace_id":"4bf92f3577b34da6a3ce929d0e0e4736","outcome":"success"}
{"timestamp":"2026-11-30T03:00:03Z","service":"mailer","event_name":"notification.delivery_failed","trace_id":"4bf92f3577b34da6a3ce929d0e0e4736","error_code":"PROVIDER_TIMEOUT","outcome":"retry"}
~~~

**Investigation result:** It can be concluded that gateway and identity succeeded while the mailer timed out. Staff permitted to view traces still cannot see recipient emails or tokens. If support workflows genuinely require matching the account owner, use a separate authenticated and authorized lookup flow rather than expanding system-wide log contents.

**Account enumeration note:** In password reset flows, user-facing responses may need to avoid confirming whether an email exists. Telemetry should also avoid leaking account existence via error codes, public dashboards, or misdirected notifications.

## 11. Incident monitoring and alerting without attaching raw data

In monitoring, the goal is usually knowing **whether the system is crossing thresholds**, which differs from reading a detailed record.

Example alert:

~~~text
[WARN] notification-worker
5-minute provider timeout rate: 12.4%
Region: ap-southeast
Error code: PROVIDER_TIMEOUT
Investigate: dashboard link requiring access control
~~~

There is no need to paste emails, phone numbers, notification bodies, customer lists, or request body snippets into notification channels.

A sound workflow:

1. Collect aggregated metrics by service, region, error, and time.
2. Trigger alerts based on tuned thresholds, preferring links to authenticated dashboards.
3. Only authorized personnel open detailed logs/traces, with access recorded.
4. When sharing tickets or incident updates, include error codes, charts, and trace IDs per policy; evaluate whether trace IDs could be abused for internal lookups.
5. Scrub personal data from postmortems and screenshots before publishing to broader audiences.

**Sampling** is also a privacy and operational choice: you do not need to store every detailed trace forever. However, if lowering sampling prevents investigating severe errors, design error-code or outcome-based sampling rather than sampling based on user-identifying info.

## 12. Access control and monitoring data lifecycle

Logs and traces often traverse multiple services and copies. A full-lifecycle privacy policy must cover:

| Stage | Suggested controls |
|---|---|
| **Purpose specification** | Separate operations, fraud detection, security investigation, and product analytics; specify required data per purpose. |
| **Collection** | Minimal by default; classify fields; use technical IDs and scoped aliases only when truly needed. |
| **Transit and ingestion** | Protect connections, validate metadata at trust boundaries, do not propagate baggage containing PII. |
| **Storage** | Encrypt, restrict access accounts, isolate tenants, and separate audit systems from general observability where appropriate. |
| **Usage** | RBAC/ABAC, restrict bulk queries, govern dashboards and exports, audit sensitive accesses. |
| **Sharing** | Vet recipients, processing terms, outbound data transfers, and vendor staff access rights. |
| **Retention** | Set durations per purpose and applicable rules; differentiate retention for metrics, detailed traces, ops logs, and security audits. |
| **Deletion** | Schedule deletion and handle copies, search indexes, export files, and backups appropriately; document valid retention holds. |
| **Data subject rights** | Understand how to locate relevant data, including linkable aliases; design compliant request-handling workflows. |
| **Impact assessment** | Assess risks of behavioral tracking, data scale, duration, access rights, vendors, and cross-log combination risks. |

### 12.1. No single retention period fits all log types

Detailed traces for debugging may require shorter retention than security audit logs. Retention must be grounded in purpose, legal obligations, incident investigation needs, and residual risk; it must be configured, documented, and verified via actual deletion tests. Never set infinite retention simply because storage is cheap.

### 12.2. Binding between pseudonymization and data subject rights

If an alias can be tied back to a person using a key or auxiliary data, corresponding logs may still constitute personal data depending on context. Do not claim data is anonymous merely because HMAC was used. When receiving valid access/deletion/correction requests, the organization must assess obligations, legal exceptions, and scoped lookup capabilities. If a design cannot support traceable deletion, address it at architecture time rather than waiting for requests to arrive.

## 13. Testing correlation and non-leakage

Effective testing must prove **both conditions**: enough information exists to link events, and no out-of-scope leak channels are created.

### 13.1. Acceptance matrix

| Scenario | Expected result |
|---|---|
| Request flows through gateway, service, queue, and worker | Events can be linked via permitted trace/request context, including errors and retries. |
| Request contains synthetic test email, phone, and token | Logs, trace attributes, alerts, and exports contain no raw values or sensitive full URLs. |
| Request fails and framework auto-logs exception | No dumping of bodies, Authorization headers, Cookies, SQL params, or sensitive local variables. |
| Client supplies anomalous trace ID | Middleware validates and handles at trust boundary; ID never grants privileges. |
| Actor alias used across two separate purposes | Does not default to same alias if design requires scope isolation. |
| No user-level correlation required | Telemetry contains no actor alias. |
| Unauthorized user tries to open another tenant's trace | Dashboard/API denies even if they know the trace ID. |
| Alert sent to email/chat | Contains only metrics, error codes, minimal ops info, and access-controlled links. |
| Exporting CSV or sending postmortem | Enforces same filtering, permissions, and leak checks as UI. |
| Retention expires or policy deletion runs | Records, indexes, and copies are handled per documented procedure. |

### 13.2. Testing with synthetic canary strings

In test environments, create **completely fake**, easily recognizable strings to detect leaks; never use real data:

~~~text
TEST_PII_EMAIL_NEVER_LOG@example.invalid
TEST_SECRET_TOKEN_NEVER_LOG_123
TEST_PHONE_NEVER_LOG_0000000000
~~~

Send test requests through the same middleware/logging instrumentation, then search for these synthetic strings across logs, traces, metrics, alert payloads, and exports. If found, trace the emitting source and fix it at telemetry generation. Also test diverse error paths, nested records, Unicode strings, retries, background jobs, and third-party library logs.

Automated detectors (pattern matching or DLP) help catch mistakes yet can miss variants; combine them with **schema/allowlists**, code reviews at log emission points, and scenario-based integration tests.

### 13.3. Assessing investigative utility after data minimization

A system with spotless logs that cannot correlate errors across services still fails its goal. Verify that operators can answer:

- Which service failed first?
- How many retries occurred and at which step?
- Which async events belong to the same flow?
- Can root causes be categorized using error codes, latency, and dependency health without opening personal data?
- When reconciling an account is genuinely necessary, does a separate approved workflow exist?

Those are practical criteria for evaluating correlation quality.

## 14. Common misconceptions

- **"With a trace ID, all logs are safe."** False. Span attributes, error messages, and log payloads can still contain PII or tokens.
- **"Logging emails makes debugging easier, so log them and restrict access later."** False. Purpose must be evaluated and minimized at source; access control is an added layer.
- **"SHA-256(email) is anonymous."** False. Predictable values can be brute-forced; stable hashed IDs still enable linkage.
- **"HMAC makes data anonymous."** False. It reduces identifier exposure when the key is protected, without guaranteeing elimination of all individual linkability.
- **"Baggage is like trace ID, so anything can go in it."** False. Baggage propagates widely; key–value pairs containing PII can reach unexpected systems.
- **"Only error logs need inspection."** False. Access logs, auto-traces, metric labels, debug logs, success logs, and alerts can all carry sensitive data.
- **"Regex masking at the collector is enough."** False. Raw data may have already crossed networks or sat in buffers, agents, or intermediate systems before masking.
- **"Logs are technical data so retention policies and subject rights do not apply."** False. Many logs still contain personal or linkable data.
- **"Anyone with a trace ID can open the trace."** False. Trace ID is not proof of authorization; access controls must still govern observability data.

## 15. Practical exercises

### Exercise A — Designing correlation across three services

An order creation request passes through API gateway, order service, and payment worker. The system needs to pinpoint where timeouts occur and retry counts. Design one log event per step, specify needed fields, and explain why **customer name, card number, and shipping address do not need to be logged**.

**Hint:** Shared Trace ID; per-step Span ID; `event_name`, `service`, `error_code`, `retry_attempt`, `duration_ms`; apply appropriate permissions and sampling. Order ID should be added only after investigative purpose and risks are assessed.

### Exercise B — Finding data leak paths

An application adopted structured logging yet still exhibits:

~~~text
GET /search?phone=0912345678
baggage: user_email=lan@example.org
error.message: "Payment failed for card 4111111111111111"
metrics: request_count{user_id="123456"}
~~~

Identify at least four risk sources and propose replacements.

**Reference answer:** Log route templates instead of query URLs; strip email from baggage; normalize `error_code` instead of messages embedding card numbers; remove `user_id` from metric labels. Then inspect data already shipped to collectors, monitoring platforms, alerts, and exports.

### Exercise C — Distinguishing trace ID from actor alias

A product team wants "easy traceability," so they reuse one static customer ID across mobile app logs, payment gateway logs, and ad-tech logs.

Explain why a static cross-system identifier increases user tracking risk. Propose using per-request trace IDs for technical issues, and considering scoped actor aliases only when multi-action investigation is genuinely needed. State requirements for keys, permissions, retention, and processing notices.

## 16. Implementation checklist

- [ ] Every telemetry type has a clear purpose and retention period.
- [ ] Trace/request/message IDs are generated or validated properly; never derived from emails, tokens, or cookies.
- [ ] Logs use field schemas/allowlists and standardized error codes; never dump whole objects.
- [ ] Headers, queries, bodies, exceptions, baggage, span attributes, and metric labels are controlled.
- [ ] Passwords, OTPs, tokens, keys, or sensitive payment data are never logged.
- [ ] Actor aliases are used only when needed, with scoping, key management, and linkability assessment.
- [ ] Traces propagate across services and queues respecting trust boundaries; trace IDs never grant permissions.
- [ ] Collectors provide supplementary leak detection and filtering without replacing source controls.
- [ ] Dashboards, alerts, exporters, and telemetry vendors comply with access and sharing controls.
- [ ] Tests exist using synthetic canary strings and automatic error-logging scenarios.
- [ ] Cross-service error correlation works without querying by personal data.
- [ ] Procedures are defined for retention, deletion, data subject requests, and re-evaluation when new fields are added.

## 17. Key takeaways

**Quality correlation links events needed for investigation while disclosing minimal context.** Trace IDs and span IDs connect a request journey; message IDs serve async flows; actor aliases should be added only when subject-level correlation is needed within controlled boundaries. Privacy safety demands minimizing collection right at the source, inspecting logs/traces/metrics/alerts alike, enforcing access controls, managing sharing and retention limits, and preserving incident-handling effectiveness.

### Guiding references

- **OWASP Cheat Sheet Series — Logging Cheat Sheet:** principles for log content, data to avoid, log protection, and logging verification. https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html
- **W3C Trace Context:** structure and propagation of trace context across distributed components. https://www.w3.org/TR/trace-context/
- **OpenTelemetry — Baggage:** baggage context propagation model and cautions for carrying sensitive data. https://opentelemetry.io/docs/concepts/signals/baggage/
- **NIST SP 800-92 — Guide to Computer Security Log Management:** principles of computer security log management. https://doi.org/10.6028/NIST.SP.800-92
- **Regulation (EU) 2016/679 (GDPR)**, Articles 5, 25, and 32: processing principles, data protection by design, and appropriate security measures. https://eur-lex.europa.eu/eli/reg/2016/679/oj

This document provides technical and practical guidance; specific legal obligations, log retention mandates, and sharing conditions must be cross-checked against regulations applicable to the organization, industry, and jurisdiction where data is processed.
