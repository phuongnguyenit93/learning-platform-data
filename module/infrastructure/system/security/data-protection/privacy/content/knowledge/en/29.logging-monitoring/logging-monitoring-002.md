# Data that should not be written to logs

> **Chapter:** Logging and Monitoring  
> **Scope:** Privacy protection across the entire personal data lifecycle, from purpose specification and collection minimization to transparent notice, sharing restrictions, retention, data deletion, and privacy impact assessment.

## 1. Why can logs become a source of personal data leaks?

Logs help development and operations teams detect errors, monitor performance, investigate incidents, and identify anomalous access behaviors. However, an uncontrolled logging statement can copy user information from a business system into another system: a log aggregation platform, observability tool, monitoring service, analytics store, or support staff dashboard.

For example, an application may store payment card numbers in a database under a controlled workflow, yet a single `logger.debug(request.body)` line pushes card numbers and verification codes into the logging system, where far more staff have query access. The data now exists in an extra location, is retained longer, is harder to find for deletion, and may be transmitted to another vendor. Encrypting the primary database does not fix a leak in logs.

**Core principle:** *Log the events and metrics needed to understand system behavior; never log sensitive content merely because it happens to be present in a request, response, or application object.*

### Learning objectives

After this lesson, learners will be able to:

- Identify data categories that must never enter operational logs and personal data categories that should only be logged with a valid purpose, limits, and appropriate controls.
- Find data leak paths across HTTP, exceptions, traces, metrics, audit logs, and third-party tools.
- Apply **log field allowlists**, data removal at the source, masking, pseudonymization, and access control.
- Design a balance between monitoring, security, and privacy needs throughout the data lifecycle.
- Propose verification and remediation steps when a system has inadvertently logged sensitive data.

## 2. Classification of data that should not be logged

Risk levels depend on the data type, processing context, purpose, who has log read access, and related obligations. Even so, certain data types must be blocked right at the source.

### 2.1. Secret data used for authentication or access

**Do not write the following values to logs**, even at DEBUG level:

| Data category | Common examples | Why dangerous if leaked into logs? |
| --- | --- | --- |
| Passwords and authentication factors | Passwords, PINs, passphrases, recovery answers, OTP codes, email/SMS verification codes | Can enable attackers to log in or take over accounts. |
| Tokens and session information | Access tokens, refresh tokens, session cookies, bearer tokens, password reset links, magic login links | Can be replayed to hijack sessions or perform actions with another user's privileges. |
| Keys and application secrets | API keys, client secrets, private keys, encryption keys, connection strings with passwords, webhook signing secrets | Can lead to unintended access to data, services, or infrastructure. |
| Sensitive headers | `Authorization`, `Cookie`, `Set-Cookie`, `Proxy-Authorization` | Can directly carry credentials or session information. |
| One-time codes and private links | Reset tokens, privileged invitation tokens, signed URLs containing signatures and expiration | Links can act as temporary authentication credentials. |

Even when logs are encrypted and readable only by operations staff, storing these secrets opens an additional attack path. Prioritize excluding them from events before calling the logging library; scrubbing sensitive strings at the end of the pipeline is only a supplementary defense.

### 2.2. Payment data, government IDs, and high-sensitivity private information

The categories below **should not appear in raw form** in standard application or observability logs:

| Data category | Examples | Appropriate alternative to log |
| --- | --- | --- |
| Payment card data | Full card number (PAN), CVV/CVC, payment PIN, magnetic stripe data or equivalent | `payment_attempted`, `payment_result`, transaction reference ID without PAN; never log CVV/CVC/PIN. |
| Personal financial information | Full account numbers, detailed balances, statements, income details | Event code, error code, business status; add approved financial data only when strictly required. |
| Official identifiers | National ID numbers, passport numbers, driver's licenses, personal identification numbers | `verification_result=passed/failed` and reason code without document values. |
| Health and biometric information | Medical records, diagnoses, lab results, recognition images, fingerprint templates, facial data | Task type code, processing status, error code, and aggregated metrics. |
| Private content | Messages, emails, user documents, call contents, attachments | Timestamp, size, or processing outcome if needed and risk-assessed; avoid storing content. |
| Precise addresses and locations | Home addresses, exact GPS coordinates, travel routes | Broad region or delivery status if sufficient for operations; restrict exact coordinates. |
| Children's data and other sensitive personal information | Children's profiles, family status, protected private attributes | Aggregated metrics, status codes, or controlled reference IDs. |

These examples do not replace industry-specific regulations applicable to each organization. In payment processing, certain sensitive authentication data categories are also subject to strict specific rules. Coordinate with security, legal, or privacy teams to define exact policies.

### 2.3. Standard personal data also needs restriction

Email, full name, phone number, IP address, user ID, device ID, cookie ID, user agent, order ID, and activity timestamps **can become personal data** when linked to an individual. Therefore, do not assume they are safe simply because they are not passwords.

For each field, ask:

1. Is this field genuinely needed to investigate errors or fulfill a defined audit purpose?
2. Can it be replaced by a random `request_id`, event code, status, or aggregated data?
3. If correlating multiple events is necessary, can a controlled pseudonym be used without exposing direct identifiers?
4. Who has access, how long are logs kept, and is data transferred to third parties?

For example, to determine the count of failed login requests, operations teams usually only need the total failure count, error codes, and timestamps. An anti-fraud system might need additional device or IP signals, but that requires a clear purpose, separate access controls, and an appropriate retention period; do not turn that need into a rationale for logging every field.

## 3. Where sensitive data accidentally enters logs

Log leaks do not happen solely in `logger.info()`. Any component that observes, records, or forwards events can create additional copies of data.

| Source | Leak scenario | Prevention method |
| --- | --- | --- |
| **HTTP request** | Logging raw `body`, `headers`, `query`, or full URL | Log only method, route template, status, duration, request ID; exclude parameters with personal values. |
| **HTTP response** | Logging response body containing account details, addresses, or tokens | Log status, result category, and error code; disable body capture by default. |
| **Exception/error** | Error messages containing SQL, form data, secrets in URLs or parameters | Stable error codes, controlled error types; filter messages and stacks before forwarding centrally. |
| **Database/query log** | SQL statements with literals or parameters containing PII | Use query templates, execution duration, row counts; limit or disable bind-parameter logging. |
| **Proxy/API gateway/CDN** | Logging full URLs, cookies, authorization headers, or IPs | Configure safe log fields at every layer; do not assume application-level filtering is enough. |
| **Queue/event consumer** | Logging entire messages on retry or dead-letter | Event ID, message type, retry count, outcome; control payloads in dead-letter queues. |
| **Tracing/APM** | Span attributes, baggage, request capture, or breadcrumbs containing user data | Allowlist span attributes; disable automatic capture of sensitive bodies/headers. |
| **Metrics** | Attaching email/user ID/token as labels; data exported to monitoring systems | Use only bounded-cardinality labels without user identifiers. |
| **Crash reports and mobile SDKs** | Automatically capturing form inputs, screenshots, breadcrumbs, device details | Configure SDK data blocking, filter before sending, and restrict dashboard access. |
| **Frontend/browser** | `console.log(formData)` or putting tokens in URLs | Do not log session/user data to console; strip debug code before release. |
| **Debug, support, and ops scripts** | Copy-pasting output, JSON dumps, or CSVs into tickets and chats | Use reference IDs, synthetic data, or sanitized diagnostic bundles. |

### 3.1. URLs and query strings can carry secrets

Unsafe examples:

```text
GET /reset-password?email=mai@example.test&token=abc123-sample
GET /search?keyword=dia-chi-nha-rieng
```

If web servers, reverse proxies, CDNs, tracing agents, or analytics systems log full URLs, tokens and private search keywords can spread across many places. **Prefer placing credentials in locations designed for authentication**, and avoid putting sensitive information in query strings; additionally, log route templates such as `/reset-password` or `/search` instead of URLs with parameter values. Certain flows mandate tokens in links; in those cases, special configuration is needed so logging layers do not store token values.

### 3.2. Exceptions can leak data unintentionally

Seemingly harmless statements like `logger.error(error)` or `console.error(error.stack)` can embed request URLs, SQL statements, function arguments, file paths, or responses from third-party services. Do not assume every property of an `Error` object is safe. In production operations, log a controlled error type and reason code along with a correlation ID; if stack traces are required, inspect data sources within error messages and restrict who can view them.

### 3.3. Automatic logs and telemetry must also be inspected

An SDK can collect information without application code explicitly calling `logger`, such as HTTP headers, span attributes, breadcrumbs, screen state, or exception messages. Configuration must be verified **at the telemetry generation point**, collectors, forwarders, and storage destinations. Redaction at one layer does not guarantee other layers are clean; test the actual emitted data using test accounts and synthetic data.

## 4. Distinguishing log types and processing purposes

Not every log type needs the same amount of information:

| Log type | Primary purpose | Fields to prioritize | Fields to restrict |
| --- | --- | --- | --- |
| **Application log** | Diagnose processing errors | Event name, service, request ID, status, duration, error code | Request/response body, email, address, token. |
| **Access log** | Observe traffic and access patterns | Time, method, route template, status, latency, correlation ID | Full URL, cookie, authorization header; IP only with defined purpose. |
| **Security log** | Detect abuse or attacks | Action type, check outcome, reason from fixed catalog, access source when needed | Passwords, OTPs, session tokens, raw form data. |
| **Audit log** | Account for who did what to data and when | Actor reference, action, resource type/reference, outcome, timestamp, valid business basis | Document contents, verbatim modified data, secrets. |
| **Tracing/APM** | Analyze latency and service dependencies | Trace ID, span name, duration, status, service | Payloads, usernames, emails, and tokens in span attributes. |
| **Metrics** | Track trends and alerts | Error rates, latency, event counts by service/route/status | Labels containing PII or unique per-user values. |

**Audit logs should not be mechanically stripped of all identifiers.** To investigate unauthorized access, some systems must record the relevant actor or resource; this must be designed with controlled reference IDs, restricted read access, retention limits, and investigative lookup capability. The goal is to **log the minimum necessary to establish accountability**, without recording the raw personal content accessed.

Example:

```text
AVOID:
2026-11-30 user=mai@example.test viewed record={
  "name":"Mai", "address":"...", "identityNumber":"...", "medicalNote":"..."
}

MAY BE SUITABLE FOR AUDIT:
time=2026-11-30T03:00:00Z
event=personal_data_access
actor_ref=actor-pseudo-7f3e
resource_type=customer_profile
resource_ref=record-ref-48d9
purpose_code=customer_support
outcome=allowed
request_id=req-8db2
```

The reference IDs in the example are merely **illustrative values**, not an automatic anonymization mechanism. If the system can still map them back to real individuals, the logs must still be governed as personal data.

## 5. Privacy by Design for logging systems

Within **SECURITY_DATA_PROTECTION_PRIVACY**, logging should be treated as a distinct data processing activity with its own purpose, data flows, retention limits, and access rights. Privacy design must begin before an incident occurs.

### 5.1. Define purpose before selecting fields

For each log type, the implementation team should document clearly:

- **Operational or audit question:** For example, "Which endpoint is seeing a spike in authentication errors?" rather than "Save full requests just in case."
- **Minimum data fields:** Event code, route template, status, latency, correlation ID; add actor or resource IDs only when strictly necessary.
- **Authorized audience:** On-call engineers, security team, audit group; avoid granting broad read access purely for convenience.
- **Retention period and storage location:** Distinguish short-lived operational logs from audit logs subject to applicable obligations.
- **Transfer points:** Collectors, monitoring vendors, SIEM systems, backups, and data storage regions.

Do not design policies by selecting all available fields from a request object and trying to scrub some out later. An **allowlist** (permitting only approved fields) prevents new data from automatically leaking into logs when developers add sensitive fields to an API.

### 5.2. Minimize data right at the source

Prioritize in the following order of practice:

1. **Do not collect into logs** fields unnecessary for the defined purpose.
2. **Log metadata instead of content:** Event code, processing outcome, timestamp, general size.
3. **Masking or pseudonymization** when diagnostics require linkability without needing raw values.
4. **Protect remaining data:** Access control, encryption in transit/at rest, read auditing, short retention.

Inserting `[REDACTED]` after logs have left the application may be too late if buffers, agents, or vendors already received the raw text. End-of-pipeline filters are useful as a fallback layer, but cannot replace safe log design at the source.

### 5.3. Transparency, sharing, and data subject rights

If logs contain direct or indirect identifiers, the organization must assess transparency obligations regarding purposes, processors, sharing destinations, retention periods, and data subject rights under applicable regulations. Do not treat logs as "out of scope" for privacy policy.

When users request access, correction, or deletion under applicable rights, the process must know which logs can be linked to them, which logs are retained for audit/security obligations, and how copies, backups, or vendors are handled. **Do not promise immediate deletion of all records** when valid retention requirements remain; equally, do not keep logs indefinitely just because deletion is hard to implement.

## 6. Techniques to replace raw data logging

### 6.1. Event codes and request IDs

Fixed event codes such as `authentication_failed` or `order_validation_failed` tell operations teams the error category. A randomly generated `request_id` propagated across services helps link event chains without putting emails, phone numbers, or tokens into logs.

Request IDs must be system-controlled or validated/normalized if accepted from outside; do not allow users to inject sensitive content into this field. For tracing, use system-standard trace IDs/span IDs and avoid attaching PII to span attributes.

### 6.2. Masking and redaction

**Redaction** removes or replaces a value with a marker like `[REDACTED]`. **Masking** reveals only a partial value, such as `***-***-1234` when the use case genuinely requires verifying the last few characters.

Do not assume showing the last four characters is always safe: combined with auxiliary data, it may still identify a person. Specifically for passwords, OTPs, CVVs, refresh tokens, and secret keys, the right approach is **never log any part of the value**.

### 6.3. Keyed pseudonymization

When actions by the same subject must be linked across multiple events, a pseudonym generated via **HMAC with a secret key dedicated to logging** can be used instead of logging raw user IDs. Keys, permissions, and pseudonym lifecycles must be managed; do not automatically assume the result is anonymous.

Conceptual example:

```text
Internal input:     userId = 832741
Dedicated log key:  held in KMS/secret manager
HMAC(userId):       3afc... [illustrative example]
Log:                subject_ref=3afc...
```

Do not use unkeyed hash functions like SHA-256(email) to claim emails are anonymized. The value space of emails, phone numbers, or IDs can be guessed via dictionary lookup. HMAC helps resist guessing as long as the key stays secret, though it does not eliminate linkability, identifiability, or exposure risks across event chains. Keys may need to be separated by environment, purpose, or time period to reduce cross-system data correlation.

### 6.4. Aggregation and metrics instead of per-person data

If the need is to know "how many requests are denied per minute," use a counter with labels like `service`, `route_template`, and `outcome`. Never put email, IP, user ID, order ID, or token in metric labels. Beyond privacy risks, such labels create **high cardinality**, inflating time-series counts and operational costs.

Aggregation must still be evaluated for re-identification risk when groups are very small, especially with sensitive data. Publication thresholds, coarser bucketing, or query restrictions may be needed.

## 7. Code example: allowlist-based logging design

### 7.1. Leak-prone pattern

Suppose a login API receives an email and password:

```ts
// UNSAFE: illustrates a common mistake.
app.post("/login", async (req, res) => {
  logger.info({ request: req }, "Login request");

  try {
    await authenticate(req.body.email, req.body.password);
    res.sendStatus(204);
  } catch (err) {
    logger.error({ err, body: req.body }, "Login failed");
    res.sendStatus(401);
  }
});
```

The `req` object can contain headers, cookies, tokens, and bodies. `req.body` contains plaintext passwords; an error object can contain information returned by libraries or external services. Logging the full request is difficult to control as API schemas evolve.

### 7.2. Logging only intentional fields

The illustrative TypeScript code below restricts the event to specific fields. `requestId` in this example is generated by trusted middleware; `reasonCode` takes values only from an allowlist. Logging must occur only after fields are explicitly defined:

```ts
type LoginOutcome = "success" | "failure";
type LoginReason = "none" | "invalid_credentials" | "locked" | "rate_limited";

type LoginLogEvent = {
  requestId: string;          // Random ID, contains no PII
  outcome: LoginOutcome;
  reasonCode: LoginReason;
  durationMs: number;
};

function logLoginEvent(event: LoginLogEvent): void {
  // Construct a new object per allowlist; do not spread req, body, or error.
  logger.info({
    event: "login_attempt",
    request_id: event.requestId,
    outcome: event.outcome,
    reason_code: event.reasonCode,
    duration_ms: event.durationMs,
  });
}

app.post("/login", async (req, res) => {
  const started = Date.now();
  const requestId = res.locals.requestId; // generated by internal middleware

  try {
    await authenticate(req.body.email, req.body.password);
    logLoginEvent({
      requestId,
      outcome: "success",
      reasonCode: "none",
      durationMs: Date.now() - started,
    });
    res.sendStatus(204);
  } catch (err) {
    // Classify error internally; never copy err.message into logs.
    const reasonCode = classifyLoginFailure(err);
    logLoginEvent({
      requestId,
      outcome: "failure",
      reasonCode,
      durationMs: Date.now() - started,
    });
    res.sendStatus(401);
  }
});
```

This is **illustrative code**, assuming middleware, logger, authentication, and error classification functions are properly implemented. Using enums or union types constrains field values, but in real environments **runtime data validation** is still required, especially when values originate from external requests. Ensure the logging library and automatic middleware do not attach request bodies or raw exceptions at another layer.

### 7.3. Safe log structure for HTTP

A suitable structural pattern for many APIs:

```json
{
  "timestamp": "2026-11-30T03:00:00Z",
  "level": "INFO",
  "service": "checkout-api",
  "event": "http_request_finished",
  "request_id": "req-8db2",
  "method": "POST",
  "route_template": "/orders/{orderId}/confirm",
  "status_code": 200,
  "duration_ms": 83
}
```

Do not use full URLs like `/orders/12345/confirm?token=...` as route labels. In some models, even a resource ID can link to an individual; log it only when needed for the purpose and with corresponding controls. For security or audit events with a defined purpose, a separate schema may permit adding a risk-assessed `actor_ref` or `resource_ref`.

## 8. Protecting remaining logs across the entire pipeline

Even a well-designed system must protect metadata capable of linking to individuals or revealing internal operations.

```mermaid
flowchart LR
    A[Application/API] -->|Allowlisted events| B[Logger / SDK]
    B -->|TLS; supplementary filtering| C[Collector / Agent]
    C --> D[Log Store / SIEM]
    D --> E[Dashboards and alerts]
    D --> F[Retention, deletion, and audit policy]
    G[Access management] -.-> C
    G -.-> D
    G -.-> E
```

Controls to combine:

1. **Role- and purpose-based access control:** Separate permissions to view operational logs, security logs, and audit logs; do not grant broad read access to all staff. Use temporary access grants during incident investigation where appropriate.
2. **Encryption in transit and at rest:** Protect connections between applications, agents, collectors, and log stores; manage keys, backups, and retrieval policies. Encryption does not replace removing sensitive data from logs.
3. **Retention limits:** Define retention by log type and obligations, with automated expiration. Exports, replicas, archives, snapshots, search indexes, and dashboards must be brought under governance.
4. **Vendor sharing governance:** Verify what data SDKs/agents send externally, storage locations, duration, deletion capabilities, access controls, data processing agreements, and collection settings.
5. **Auditing sensitive operations:** Track who read, exported, shared, or modified log retention settings; do not write new secret content into audit logs.
6. **Integrity protection:** For security and audit logs, implement controls restricting unauthorized modification/deletion, time synchronization, and source controls to support trustworthy investigations.
7. **Environment governance:** Production data must not be arbitrarily copied to development or test environments via log exports. When debugging, prefer synthetic data or sanitized fields.

### 8.1. Retention should not be chosen just because storage is cheap

A log store may be able to keep data for years, but that does not mean it should be kept that long. Distinguish operational logs from security or audit logs where policies, contracts, or specific obligations may dictate different durations. Retention periods must be derived from processing purposes, investigative needs, and applicable obligations, documented in policy, and automatically enforced.

### 8.2. Third-party collection is also a processing activity

When a vendor-operated APM, crash reporting, or SIEM system receives data, the organization needs to know which fields are transmitted, which accounts can view them, and how deletion, collection opt-out, or retention limits are supported. Do not assume an SDK's `default` mode complies with privacy policy. Inspect data sent both during SDK initialization and when exceptions occur.

## 9. Testing: how do you know logs are clean?

A "do not log passwords" rule is only useful when verified across both application flows and related observability layers.

### 9.1. Testing along the data flow

1. **Inventory emission points:** Application logger, HTTP middleware, ORM, database logging, API gateway, reverse proxy, queues, tracing, APM, crash SDKs, frontend console.
2. **Define allowed schema:** Specify event types, fields, data types, permitted values, consumers, and retention periods.
3. **Use synthetic test data:** Send requests containing dedicated test sentinel values, such as `TEST_ONLY_FAKE_PASSWORD_123`. Never use real credentials or PII to test for leaks.
4. **Verify across the entire pipeline:** Search for sentinels in application output, collectors, log stores, tracing, metrics, and relevant dashboards. Note that logs may be shipped asynchronously.
5. **Test error scenarios:** Timeouts, failed authentication, validation errors, database errors, retries, dead-letter queues, exceptions, crashes, and DEBUG code paths.
6. **Integrate checks into releases:** Review new logging points, verify SDK configurations, and run schema tests whenever APIs or libraries change.

### 9.2. Sample verification scenarios

| Scenario | Synthetic input sent | Expected outcome |
| --- | --- | --- |
| Failed login | Fake email and password | `login_attempt` event present with outcome and request ID; no email/password. |
| Password reset | Fake token in link | No token visible in URL logs, traces, analytics, or error reports. |
| Database error | Query containing fake identifier value | Only error type, query template, or query ID; no sensitive bind parameters visible. |
| Profile upload | Sample file with fake sensitive fields | Logs record only operation code, needed size, and outcome; no file content. |
| Payment failure | Test-flow fake card number and fake error code | No PAN/CVV/PIN in logs; only outcome and safe reference. |
| Performance alert | Multiple fake user IDs | No user ID or email appears in metric labels. |

**Testing does not replace design review:** A filter looking only for fields named `password` can miss `pwd`, `passcode`, `credential`, or sensitive fields nested inside JSON. Therefore, source-level allowlists are more effective than relying solely on blocklists of forbidden keywords.

## 10. What to do if sensitive data has been logged?

When discovering that sensitive data was written to logs, you must both stop further emission and assess how far the data has spread. The response process should coordinate operations, security, and privacy teams based on actual severity.

1. **Stop further emission:** Disable the leaking log statement, switch to a safe schema, or update SDK configuration; verify gateways, tracing, and replicas as well.
2. **Scope the exposure:** Identify data types, time range, services, collectors, storage locations, recipients, record counts, accounts with access, and external export potential.
3. **Restrict access:** Limit viewers and preserve the state for investigation if needed; avoid creating extra copies of sensitive data inside incident tickets or coordination chats.
4. **Handle potentially exposed secrets:** If tokens, system passwords, API keys, or cryptographic keys were exposed, consider revoking, rotating, or invalidating them based on credential type and incident scope. Deleting logs does not make an exposed credential safe.
5. **Delete or quarantine data per procedure:** Execute across log stores, exports, long-term archives, caches, and vendors; account for evidence preservation, legal, or safety obligations where applicable.
6. **Assess impact:** Evaluate risk to data subjects, notification or reporting obligations under applicable regulations, and appropriate mitigation measures.
7. **Prevent recurrence:** Update allowlist schemas, collection configs, review processes, access controls, and sentinel tests.

Do not paste full sensitive log lines into incident reports to "provide evidence." Use event codes, reference IDs, field-type descriptions, and a controlled evidence retrieval mechanism when strictly necessary.

## 11. Privacy impact assessment for logging and monitoring

Under Privacy by Design, risks must be evaluated before introducing new logging/monitoring tools or expanding collected data scope. Guiding questions for a privacy impact assessment:

| Question | Example evidence to inspect |
| --- | --- |
| Why is each log type needed? | Purpose catalog, event types, and consumer teams. |
| Can any fields be removed? | Allowlist schema, request/response capture config, and field retention rationale. |
| Do logs build user behavioral profiles? | Linkability of actor ID, IP, time, route, device ID across multiple events. |
| Who can view or export logs? | IAM/RBAC roles, dashboard permissions, access and data export history. |
| Do logs leave to third parties or other regions? | Agent/collector configs, contracts, processing locations, and transferred data. |
| How long is data kept? | Retention by log type, deletion configs, backups, archives, and exports. |
| Can data subject rights be fulfilled? | Method to locate relevant data, processes for access/deletion/restriction per applicable obligations. |
| What are the consequences if logs leak? | Data classification, risk scenarios, blast radius, and response measures. |

**Residual risks** must be explicitly documented. For example, replacing emails with pseudonyms reduces direct identifier exposure, yet logs can still reconstruct access behavior over time. Encrypting the log store protects data at rest, yet staff with dashboard access can still read the collected personal fields.

## 12. Checklist for privacy-safe logging implementation

- [ ] Each log type has a specific purpose; schemas clearly define allowed fields and log levels.
- [ ] Passwords, OTPs, tokens, session cookies, API keys, private keys, secrets, CVV/PIN, or raw authentication values are never logged.
- [ ] Raw requests, responses, headers, bodies, cookies, query strings, user objects, or uncontrolled errors are not logged.
- [ ] URLs are logged as route templates; headers and query parameters are selected via allowlist.
- [ ] Personal information like email, IP, user ID, address, location, and device ID is collected only for an assessed purpose; prefer request IDs or pseudonyms.
- [ ] Metrics and traces do not attach personal data to labels, baggage, or span attributes.
- [ ] Applications, proxies, databases, collectors, APM, crash SDKs, and support systems are consistently audited.
- [ ] Access and export permissions, read auditing, transport protection, and storage security are enforced.
- [ ] Retention, backups, exports, third-party sharing, and deletion procedures are predefined.
- [ ] Sentinel tests with synthetic data cover both success and error execution paths.
- [ ] Procedures exist for handling log leaks, revoking credentials, assessing impact, and preventing recurrence.
- [ ] Logging policies support transparency and data subject rights per applicable obligations.

## 13. Scenario exercise

A medical appointment booking application implements the following logging statements:

```ts
logger.info({ body: req.body }, "appointment request");
logger.debug({ url: req.originalUrl, headers: req.headers }, "incoming");
logger.error({ error: err, patient: patientRecord }, "booking failed");
metrics.increment("booking_failure", { email: req.body.email });
```

Additionally, APM is configured to automatically capture request/response bodies and logs are kept for 18 months by default. The operations team needs to know the count of failed bookings, failure reasons, and response times.

**Prompt:** Identify at least five personal data exposure risks; propose a log schema sufficient for monitoring; list three actions needed for infrastructure and log lifecycle.

**Suggested answer:**

1. `req.body` may contain contact details, visit reasons, or health data. `req.originalUrl` may contain sensitive queries. `req.headers` may contain cookies or authorization tokens. `err` may carry data in error messages. `patientRecord` contains personal profile records. Email in metric labels both links users and increases cardinality. APM automatically capturing bodies creates extra copies. The 18-month retention period must be evaluated against actual purpose.
2. A suitable schema could include `event=appointment_booking_failed`, `request_id`, `service`, `route_template`, `error_code` from a fixed list, `duration_ms`, `timestamp`; a separately controlled actor/resource ID could be added only if an audit purpose genuinely requires it.
3. Disable automatic capture of sensitive bodies/headers in APM and related layers; enforce source-level allowlists with synthetic data testing; set purpose-based retention, control read/export permissions, secure transport and storage, and review vendors and deletion procedures.

## 14. Key takeaways

**Logs are a data stream with their own lifecycle.** Any field recorded may be copied to monitoring systems, analytics stores, backups, and dashboards with broader access than the original system. Therefore, privacy protection requires designing logs from the observability purpose outward: favor event codes, status, duration, and request IDs; strictly exclude authentication secrets and minimize personal content. Allowlists, source filtering, access control, time-bound retention, transparency, and privacy impact assessment must work together across the entire logging and monitoring workflow.
