# Log redaction

## Learning objectives

After this lesson, learners can:

- Explain what **log redaction** is and why log data must be treated as a data asset requiring classification, access control, retention, and sharing controls.
- Distinguish **redaction, masking, suppression, hashing, pseudonymization, tokenization, encryption**, and **not collecting/not logging**, especially when data involves passwords, access tokens, identity documents, or personal information.
- Build **activity- and purpose-based logging contracts** using permitted fields (*allowlists*) rather than serializing entire requests, responses, entities, or exceptions.
- Control sensitive data in **HTTP headers, URL/query parameters, cookies, request bodies, SQL/bind values, ORMs, stack traces, MDC, OpenTelemetry, metrics, audits, message brokers, OCR, and AI/RAG**.
- Design **redaction before log emission**, supplemental defenses at formatters/appenders/collectors, and recipient controls at egress without relying on a single regular expression.
- Use **Spring Boot/SLF4J, Python, JSON Schema, simulated configurations, and tests** to minimize log data while keeping sufficient diagnostic information.
- Design **synthetic canary tests, schema tests, negative tests, and real-sink integration tests** to catch regressions when libraries or schemas change.
- Respond to **logs that have already leaked data**: scope containment, stopping the emission source, reviewing permissions and copies, removing per appropriate workflows, revoking secrets when needed, and recording truthful evidence.
- Align log redaction with **data classification, need-to-know, purpose limitation, retention, deletion, and protection of logs/backups/processors/test data** across the entire lifecycle.

This lesson belongs to the **Masking and redaction** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module focuses on data inventory and classification, sensitivity labeling, limiting collection, processing, sharing, and storage; and practicing masking, retention, deletion, and protection of logs, copies, and test data. **Log redaction** addresses a critical risk: data may be well protected in a database yet copied into logs, traces, crash reports, or observability platforms with entirely different recipients and retention periods.

## 1. What is log redaction?

**Log redaction** is removing or replacing unauthorized content in technical or business event records to ensure sensitive fields do not cross logging boundaries and are not exposed when observing, querying, exporting, or sharing logs.

A failure can arise as follows:

```text
HTTP request -> API -> business service -> database
                   |
                   +-> application log -> collector -> SIEM/APM
                                     -> search/index -> export
                                     -> backup/archive -> vendor support
```

Even if the API returns a masked DTO, a debug statement such as `log.info("request={}", request)` can write raw data down that side channel. Operator accounts, log collector services, and monitoring vendors may lack need-to-know for the original data.

### Illustration

**Unsuitable log — using fake data only:**

```text
2026-11-30 INFO  auth.login email=learner@example.test
  password=NOT_A_REAL_PASSWORD accessToken=FAKE_TOKEN_DO_NOT_USE
  sessionCookie=FAKE_SESSION_VALUE

2026-11-30 ERROR verify case=CASE-EXAMPLE-104
  rawOcrText="FAKE_DOCUMENT_CONTENT_FOR_TEST"
  requestBody="<full original document would appear here>"
```

**More appropriate data-reduced log:**

```json
{
  "event": "authentication_attempt",
  "outcome": "DENIED",
  "reasonCode": "INVALID_CREDENTIALS",
  "correlationId": "CORR-EXAMPLE-104",
  "service": "identity-api",
  "durationMs": 38
}
```

```json
{
  "event": "verification_job_failed",
  "outcome": "RETRY_REQUIRED",
  "reasonCode": "OCR_PROVIDER_TIMEOUT",
  "caseRef": "CASE-EXAMPLE-104",
  "correlationId": "CORR-EXAMPLE-105",
  "processorRef": "APPROVED-OCR-PROCESSOR"
}
```

Passwords, tokens, and raw OCR text are gone; retained fields must still be **classified, authorized, and kept for the right duration**. `caseRef` and `correlationId` can still link to an individual if the recipient holds auxiliary data; they are **not automatically anonymous data**.

### Proper scoping for this lesson

- **Not logging raw data when unnecessary** is the preferred design.
- **Redaction** is a safeguard when sensitive information risks traversing a log channel.
- **Sink and lifecycle controls** remain necessary, as redaction does not erase logs emitted earlier.
- **Testing actual output content** matters more than trusting a single regex rule or checkbox in a logging system.

## 2. Why are logs a separate data copy?

Logs are often dismissed as "technical metadata," yet their actual content can include:

- **Direct identifiers:** email, phone number, full name, account, address, ID number, photos, OCR text.
- **Authentication secrets:** passwords, API keys, bearer tokens, session IDs, cookies, refresh tokens, secrets in connection strings.
- **Linkable data:** user ID, tenant ID, device ID, IP, URL, case ID, order ref, correlation ID.
- **Internal data:** table structures, queries, file paths, service addresses, authorization rules, incident details.
- **Files and free-form content:** request/response bodies, attachments, prompts, AI tool responses, stack traces containing input data.
- **Derived data:** linkable fingerprints/hashes, small-group counts, location buckets, search queries.

Logs can be:

1. Written to container filesystems or stdout.
2. Read by a centralized sidecar/agent.
3. Forwarded to a message bus and log collector.
4. Indexed into a search engine or SIEM.
5. Used to build dashboards, alerts, screenshots, and tickets.
6. Exported to CSV, emailed, or shared with vendor support.
7. Stored in archives, snapshots, and backups.

Therefore, **source data retention and log retention are not automatically identical**. You cannot claim "the record was deleted from the database" if raw values persist in logs under a different policy.

## 3. How does log redaction differ from masking, hashing, and encryption?

| Mechanism | Output | Critical limitation |
| --- | --- | --- |
| **Do not log / suppression** | Field or event not emitted | Preferred for passwords, tokens, raw documents, sensitive prompts |
| **Field redaction** | `authorization: [REDACTED]` | Must handle everywhere the field appears, including nested |
| **Masking** | `contact: ***-***-1234` | Remainder can still link; some use cases do not even need last4 |
| **Truncation/generalization** | IP bucket, month instead of exact timestamp | May still relate to an individual or carry inference risk |
| **Hash** | Deterministic digest | Hashing email or token is not anonymous; easily linked/guessed |
| **HMAC/tokenization** | Matchable code via key/mapping | Usually pseudonymization; keys and mappings require protection |
| **Encryption** | Encrypted content | Parties with the key or decrypting collectors still see raw |
| **Log retention** | Logs disposed per schedule | Does not prevent exposure while still retained |
| **Access control** | Only authorized users read logs | Does not reduce log content; admins may still read secrets |
| **Viewer-side redaction** | UI hides fields on display | Raw may still reside in collector, index, export, and backup |

### Why should you NOT log SHA-256 of an email?

An unsalted/unkeyed digest can be guessed using an email list and serves as a stable identifier across systems. Even a keyed HMAC creates linkability within the scope of authorized key users and must be managed as a pseudonymous identifier.

If the task only needs to know whether "login succeeded or failed," **not logging the email or its hash** is the better data-minimization choice. If subject-level correlation is required for an approved purpose, use an **opaque reference** issued within that scope with matching query permissions, TTL, and retention; do not call it anonymous.

### Redaction does not pseudonymize/anonymize all surrounding content

`"[REDACTED]"` in one field does not prevent other fields from identifying the person. For example, an error log with a highly specific location, timestamp, and rare event code can still identify an individual even if the ID number was redacted.

## 4. Priority principle: do not log raw and redact afterward

Consider two designs:

**Design A — leak-prone:**

```text
Request with raw PII/secret
  -> serialize entire request to string
  -> pass string through logger/queue/appender
  -> regex redaction in collector
  -> store and display
```

**Design B — minimization-first:**

```text
Request with raw PII/secret
  -> application selects event by purpose and field allowlist
  -> construct only safe values / reason codes / appropriate references
  -> serialize a minimal structured log event
  -> appender/collector checks again
  -> store and display per permissions/retention
```

In Design A, raw data may already appear in **memory, instrumentation libraries, stdout, buffers, or transport** before the collector redacts it; a second sink might skip the filter. In Design B, the logger layer only sees data constrained at the source.

### Order of defense

1. **Do not collect/record** unnecessary fields in the event.
2. **Allowlist** by event type and use case.
3. **Authorization/logging contract** by classification and purpose.
4. **Supplemental redact/sanitize** before the formatter or at emission points.
5. **Output schema validation** and serialization checks.
6. **Sink isolation, encryption, access control, retention** at collector/storage.
7. **End-to-end pipeline testing, drift monitoring**, and incident processes when failures occur.

Step 4 cannot compensate alone for an application continuously logging raw data.

## 5. Logging rules by processing purpose

Logging is itself a data processing activity. Each event requires a purpose:

| Event | Potential legitimate need | Better fields | Do not log by default |
| --- | --- | --- | --- |
| Login attempt | Detect login failures/abuse | Event code, outcome, reason code, correlation ref | Password, full token, cookie, raw form |
| API error | Diagnose service failures | Endpoint template, error class/code, duration, trace ID | Raw query string, body, Authorization |
| Payment failure | Technical error reconciliation | Approved transaction ref, error category | Card number, CVV, payment secret |
| OCR timeout | Retry/fix integration | Job ref, provider ref, timeout reason | Document image, raw OCR text |
| Access denied | IAM decision evidence | Subject ref, resource ref, policy/version, action | The denied data itself |
| Data export | Egress audit | Recipient ref, contract, field-set version, count bucket | Full CSV/PDF contents |
| Cache miss | Performance measurement | Cache namespace, outcome, duration | Raw cache key containing email/token |
| RAG retrieval | AI observability | Approved chunk/source refs, retrieval outcome | Full text chunks, embeddings, prompts |
| Secret rotation | Confirm workflow | Key reference, rotation outcome | Old/new secret values |
| Retention cleanup | Verify data disposal | Asset ref, policy/version, outcome | The deleted values themselves |

**"Potentially appropriate" is not automatic approval.** Even a reference code can be linkable data; verify whether it is truly needed, who can read it, and for how long.

### Separating operational logs and audit logs

- **Operational logs:** error diagnostics, performance, operations. Usually prefer event codes/trace context and restrict personal values.
- **Security audit:** records decisions/access/actions; requires integrity, restricted permissions, retention, and separate evidence controls.
- **Data processing audit:** records processing activities, purposes, data assets, policies, and outcomes.

Do not treat operational logs as full copies of every request "for audit"; likewise, do not log raw records inside audits to prove a decision if metadata and references suffice.

## 6. Field classification and logging contracts

A field is not declared "loggable" merely because its type is `String` or it misses a regex list.

### Classification by content

| Category | Examples | Policy direction |
| --- | --- | --- |
| **Secret/credential** | Password, refresh token, API key, private key | Never log value; no arbitrary "last4" masking |
| **Restricted identity** | Document image, OCR text, ID number | Never log raw; references only if genuinely needed |
| **Personal/contact** | Email, phone, address, IP, device identifier | Needed fields only; consider masking/aggregation, scope/TTL |
| **Confidential business** | Contract terms, private pricing, proprietary prompts | Restrict logging, avoid raw fields |
| **Linkable identifiers** | User ID, caseRef, traceId | Governed by purpose/need-to-know |
| **Operational metadata** | Error code, service, build, duration | Loggable under valid schema/label |
| **Free text** | Search text, support messages, SQL strings, exception messages | High risk because it can contain arbitrary data |

### Do not infer sensitivity from field names

A `message` field might be `"timeout"` or contain `Authorization: Bearer ...`. A `metadata` field might hold nested JSON with document images. A `fileName` might contain names or ID numbers. Logging contracts should treat **untrusted input values** as fields that must never be serialized freely.

## 7. A multi-layered log redaction pipeline

```mermaid
flowchart TD
  REQ["Request / job / event"] --> CODE["Application business logic"]
  CODE --> CONTRACT["Event allowlist by purpose, label, owner"]
  CONTRACT --> SAFE["Create structured safe event, no raw serialization"]
  SAFE --> FILTER["Supplemental process-side guard/filter"]
  FILTER --> SINK["stdout/file/agent/OTel exporter"]
  SINK --> COLLECT["Collector validation, sink-specific sanitization"]
  COLLECT --> STORE["Central logs/SIEM/APM with ACL and retention"]
  STORE --> SHARE["Dashboards/alerts/exports per need-to-know"]
  STORE --> LIFECYCLE["TTL, deletion/backup reconciliation"]
  CLASS["Inventory + classification + policy registry"] --> CONTRACT
  CLASS --> FILTER
  CLASS --> COLLECT
  BAD["Unknown fields / raw canary"] -. "Block or review" .-> FILTER
  BAD -. "Detect" .-> COLLECT
```

**This is an illustrative architecture**, not a promise that every collector can strip/modify raw bytes after receiving them. If a process-side logger already wrote raw to stdout, a SIEM-only filter may not protect container logs, host logs, or other sinks.

### Defense in depth does not turn filters into the source of truth

- **The application** understands purpose and should decide permitted fields.
- **Formatters/appenders** can detect and mask unexpected patterns, but cannot understand all data structures.
- **Collectors** serve as a final schema check/stripping layer, useful across multiple producers.
- **Viewers** can apply further permissions/masking, yet cannot replace ingestion protection.
- **Access and retention** remain mandatory even when logs hold only linkable metadata.

## 8. Structured logging instead of arbitrary string concatenation

A structured log event makes it possible to inspect which fields exist and enforce an allowlist.

**Anti-pattern:**

```java
// DO NOT use in production when request/entity contains sensitive data.
log.info("Verification request: {}", request);
log.debug("Customer entity = {}", customer);
log.error("Provider failure: " + exception.getMessage());
```

`request.toString()`, entity serialization, and `exception.getMessage()` can leak unexpected data, even when certain fields were excluded from API responses.

**Better approach:**

```json
{
  "schemaVersion": 2,
  "event": "verification_provider_call",
  "service": "verification-api",
  "outcome": "TIMEOUT",
  "reasonCode": "PROVIDER_NOT_RESPONDING",
  "jobRef": "JOB-EXAMPLE-104",
  "providerRef": "APPROVED-OCR-PROVIDER",
  "durationMs": 1200
}
```

### JSON alone is not automatically safe

```json
{
  "event": "debug_customer",
  "payload": {
    "customerEmail": "learner@example.test",
    "identityDocument": "FAKE_DOCUMENT_FOR_TEST",
    "sessionToken": "FAKE_SESSION_VALUE"
  }
}
```

This is still raw data, merely wrapped in JSON braces. The goal is a **per-event allowlisted schema**, not replacing text logs with JSON logs while handing whole objects to a serializer.

### Field design principles

- Use **`event_code` and `reason_code`** from controlled value sets instead of free-form messages.
- `endpoint_template` such as `/cases/{caseId}` instead of full URLs with query strings.
- Use **job/source IDs** when diagnostics require them, with controlled lookup permissions.
- When only performance numbers are needed, use `duration_ms`, `status_class`, and `service_name`.
- Do not add `requestBody`/`headers`/`rawSql`/`prompt`/`allFields` as escape hatches.
- Classify new fields too when schemas evolve, preventing default serialization from emitting them.

## 9. Verifiable logging contract template

A contract shared across producers, collectors, and tests should specify:

- Event type and schema version.
- Processing activity/purpose, data owner, and log owner.
- Allowed fields, types, and per-field constraints.
- Forbidden fields or categories, including nested objects.
- Sensitivity of remaining IDs and which sinks may receive them.
- Maximum event size, length, label cardinality, and retention.
- Correlation and permission to link back to sources.
- Behavior when receiving unknown fields: **reject/drop/log metadata-only**, never forwarding raw payloads into an error sink.
- Version, reviewer, evidence, and change management.

### Illustrative YAML

```yaml
logging_contract:
  id: VERIFY-PROVIDER-LOG-V1
  status: DRAFT_FOR_REVIEW
  owner_role: verification-platform-owner
  processing_activity_ref: ACT-VERIFY-CASE
  purpose_ref: diagnose_provider_call
  classification_ref: SECURITY-LOG-METADATA

  event:
    name: verification_provider_call
    schema_version: 1
    allowed_fields:
      event: {type: enum}
      outcome: {type: enum}
      reasonCode: {type: enum}
      jobRef: {type: opaque_reference}
      providerRef: {type: approved_provider_reference}
      durationMs: {type: nonnegative_integer}
      correlationId: {type: restricted_reference}
    unknown_fields: reject_without_raw_logging

  forbidden_categories:
    - authentication_secrets
    - raw_identity_documents
    - raw_ocr_text
    - request_response_bodies
    - full_sql_bind_parameters
    - ai_prompt_or_tool_payload
    - arbitrary_exception_message

  sinks:
    allowed:
      - approved_application_log_collector
    raw_payload_logging: forbidden
    export_requires_separate_authorization: true

  lifecycle:
    retention_policy_ref: VERIFY-LOG-RETENTION
    audit_policy_ref: LOGGING-POLICY-CHANGE-AUDIT
    backup_copy_review_required: true

  governance:
    policy_version: 1
    reviewer_role: data-governance
    approval_ref: null
    contract_test_ref: null
```

This is a **non-binding simulated sample**: `DRAFT_FOR_REVIEW` and `approval_ref: null` indicate it requires owner/reviewer sign-off and technical enforcement before production. No log engine understands this YAML automatically unless integrated.

## 10. JSON Schema for events without unexpected fields

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "VerificationProviderLog",
  "type": "object",
  "additionalProperties": false,
  "required": ["event", "outcome", "reasonCode", "durationMs"],
  "properties": {
    "event": {
      "const": "verification_provider_call"
    },
    "outcome": {
      "enum": ["SUCCESS", "TIMEOUT", "ERROR"]
    },
    "reasonCode": {
      "enum": ["OK", "PROVIDER_NOT_RESPONDING", "PROVIDER_ERROR"]
    },
    "jobRef": {
      "type": "string",
      "maxLength": 64
    },
    "providerRef": {
      "enum": ["APPROVED-OCR-PROVIDER", "APPROVED-FALLBACK"]
    },
    "durationMs": {
      "type": "integer",
      "minimum": 0
    },
    "correlationId": {
      "type": "string",
      "maxLength": 64
    }
  }
}
```

**Limitations:** `additionalProperties: false` only works if validation actually runs in the right place; the schema does not verify that `jobRef` or `correlationId` contains no PII. Server-generated safe IDs, character/length limits, log escaping, and retention are still required. In practice, allowed fields may need stricter constraints per system contract.

### A dangerous bug when validators fail

Never log:

```text
Validation failed. Rejected log payload was:
<all rejected fields and raw values>
```

That pushes the very rejected data into error logs. Log only **event type, schema version, approved field names, or error codes**, never raw values. Even user-controlled field names must be sanitized and length-limited.

## 11. Spring Boot/SLF4J: logging via safe events

In Java/Spring Boot, the key point is **never passing PII-containing requests/entities to the logger**, even when an appender has a redaction regex.

### Metadata record example

```java
package example.logging;

public record SafeProviderLogEvent(
    String eventCode,
    String outcomeCode,
    String reasonCode,
    String jobRef,
    long durationMs
) {}
```

Service example:

```java
package example.logging;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class VerificationLog {
    private static final Logger log =
        LoggerFactory.getLogger(VerificationLog.class);

    // Accept only controlled codes, never raw user input.
    public static void providerTimeout(String safeJobRef, long durationMs) {
        log.warn(
            "event={} outcome={} reasonCode={} jobRef={} durationMs={}",
            "verification_provider_call",
            "TIMEOUT",
            "PROVIDER_NOT_RESPONDING",
            safeJobRef,
            durationMs
        );
    }

    private VerificationLog() {}
}
```

**Condition:** `safeJobRef` must be service-generated/contract-compliant, not forwarded straight from a request parameter, filename, or email. Naming a parameter `safeJobRef` **does not guarantee safety by itself**. The code uses SLF4J parameterized logging to avoid string concatenation, but **does not automatically redact** values; passing a secret as a `{}` argument still logs the secret.

### Anti-pattern: logging objects directly

```java
// Anti-pattern: Java record/entity toString() may include all fields.
log.info("case={}", caseEntity);

// Anti-pattern: JSON dump of request.
log.debug("request={}", objectMapper.writeValueAsString(request));

// Anti-pattern: raw response from OCR or provider.
log.error("Provider response={}", providerResponse);

// Anti-pattern: throwable message may embed request URL/token.
log.error("Operation failed", throwableFromUntrustedLibrary);
```

Do not assume a logger masks sensitive fields merely because they have hide annotations in another serializer. Annotations like `@JsonIgnore` do not govern `toString()`, exceptions, or third-party logging libraries.

### For exceptions, use error codes instead of raw messages

Example:

```java
try {
    invokeProvider();
} catch (ProviderTimeoutException ex) {
    log.warn(
        "event={} outcome={} reasonCode={}",
        "verification_provider_call",
        "RETRY_REQUIRED",
        "PROVIDER_NOT_RESPONDING"
    );
    // Real exception is handled in a trusted error flow;
    // do not print raw message/cause if they can contain body/token.
}
```

Do not mechanically ban all stack traces: diagnostics are sometimes necessary. Instead, build **error classification and safe exception handling**; inspect class names, stack frames, messages/causes, suppressed exceptions, and library behavior. Log stack traces only after proving **contents hold no sensitive data** or via restricted, controlled flows.

## 12. Logback/appender regex is a secondary defense, not the primary solution

Some applications use pattern formatters or appender filters to replace strings shaped like secrets/PII. This helps catch accidental leaks, yet has major limitations:

- Usually processes only the **formatted message**, not reliably MDC, structured arguments, throwables, markers, nested JSON, or binary attachments.
- Can miss encoded/escaped/multiline values.
- Pattern-based regexes suffer **false negatives** (unmatched secrets) and **false positives**.
- Another appender or direct exporter may bypass the filter.
- Data may already enter process buffers/agents before filtering.
- Redaction overhead can raise latency/CPU or fail on complex patterns.
- Temporary debug/diagnostic configs can bypass the main path.

### Pseudoconfiguration example

```yaml
log_redaction_defense_in_depth:
  application_policy:
    structured_events_only: true
    raw_request_response_logging: false
    secret_values_never_logged: true
  formatter:
    supplemental_patterns:
      - "authorization_header"
      - "known_api_key_prefix"
      - "approved_personal_data_patterns"
    cover_message_and_context: required_by_test
  collector:
    unknown_fields: drop_or_quarantine_without_raw_dump
    allowlist_schema_validation: true
    on_violation: block_and_emit_metadata_alert
  audit:
    log_raw_redaction_input: false
```

This is an **architectural illustration**, not copy-paste syntax for Logback or OTel Collector. Evaluate the exact framework versions and deployed pipeline.

### Do not test regexes on production secrets

Use **synthetic canaries** with distinctive fake strings to verify pipelines. Never put live access tokens, user passwords, or real documents into unit tests, logs, or tickets to prove a feature works.

## 13. Python: building allowlisted events instead of full-string regex redaction

One way to reduce risk is constructing events solely from **contract-normalized values**.

```python
from dataclasses import dataclass
from enum import Enum
from typing import Any

class Outcome(str, Enum):
    SUCCESS = "SUCCESS"
    TIMEOUT = "TIMEOUT"
    ERROR = "ERROR"

ALLOWED_REASONS = {
    "OK",
    "PROVIDER_NOT_RESPONDING",
    "PROVIDER_ERROR",
}

@dataclass(frozen=True)
class ProviderLogContext:
    outcome: Outcome
    reason_code: str
    duration_ms: int

def build_safe_provider_event(ctx: ProviderLogContext) -> dict[str, Any]:
    if ctx.reason_code not in ALLOWED_REASONS:
        raise ValueError("Unsupported reason code")
    if ctx.duration_ms < 0:
        raise ValueError("Invalid duration")

    # Does not accept raw request/response, email, token, or OCR text.
    return {
        "event": "verification_provider_call",
        "outcome": ctx.outcome.value,
        "reasonCode": ctx.reason_code,
        "durationMs": ctx.duration_ms,
    }

safe_event = build_safe_provider_event(
    ProviderLogContext(
        outcome=Outcome.TIMEOUT,
        reason_code="PROVIDER_NOT_RESPONDING",
        duration_ms=1200,
    )
)

assert set(safe_event) == {
    "event", "outcome", "reasonCode", "durationMs"
}
```

This code illustrates a **contract for one event type**; it is not a system-wide redaction filter. Adding `actorRef`, `resourceRef`, or `correlationId` requires trusted sources, validation, classification, and separate retention.

### Do not add "fallback log raw" in `except`

```python
# Anti-pattern: validation error dumps the very content meant to be blocked.
try:
    event = validate(raw_event)
except Exception:
    logger.error("Invalid event=%r", raw_event)

# Better approach: log only controlled error codes.
try:
    event = validate(raw_event)
except Exception:
    logger.error(
        "event=logging_contract_rejected reasonCode=SCHEMA_INVALID"
    )
```

`raw_event` in the snippet illustrates the anti-pattern; do not construct or store it in production.

## 14. Log redaction for HTTP: headers, path, query, body

HTTP carries sensitive data in many places beyond the body:

| Location | Examples | Handling |
| --- | --- | --- |
| **Authorization** | Bearer token, Basic credential | Never log raw; log auth mechanism code if needed |
| **Cookie/Set-Cookie** | Session ID, refresh token | Never log raw |
| **API key header** | `X-Api-Key` and variants | Never log raw; cover all secret-bearing header names |
| **URL query** | `?email=...&token=...` | Log route template and approved query metadata, not query string |
| **Path segment** | `/users/learner@example.test` | Log route template `/users/{userRef}` |
| **Request body** | Profile, payment, identity, prompt | Never serialize raw; field allowlist if truly needed |
| **Response body** | PII, token, restricted results | Never dump raw response just because the request failed |
| **Multipart upload** | Image, PDF, filename | Log approved content type/size, not file bytes/sensitive filenames |
| **Proxy forwarding headers** | IP, chain, host | Use/log only after verifying trusted proxy and purpose |
| **Trace headers** | Trace context/baggage | Never attach user email/token to baggage |
| **Error response** | Input echo, validation messages | Never return/log raw rejected values |
| **Content-Disposition** | Filename | Do not print filename if it contains identifiers |

### Anti-pattern

```text
GET /search?email=learner@example.test&access_token=FAKE_NOT_REAL
Authorization: Bearer FAKE_NOT_REAL
Cookie: session=FAKE_SESSION_VALUE
```

### More minimal version

```json
{
  "event": "http_request_finished",
  "method": "GET",
  "route": "/search",
  "statusClass": "4xx",
  "durationMs": 43,
  "correlationId": "CORR-EXAMPLE-107"
}
```

If logging IP is needed for security abuse detection, define the exact purpose, policy, permissions, duration, granularity, and linkability risk. Do not log every IP on every endpoint merely for analytical convenience.

### HTTP access logs of reverse proxies and CDNs

Even when the application redacts properly, web servers/proxies/CDNs may log **raw paths, URL queries, headers, response statuses, and client IPs**. Inspect **every request-receiving layer**, including gateways, ingress, service mesh, WAFs, and collectors. Fixing only a Spring Boot filter does not guarantee nginx/proxies or SaaS CDNs stopped storing query strings.

## 15. SQL, ORM, and bind parameter logging

In SQL, parameterized queries expose fewer literals, yet **bind parameter logging** can still log all original values.

Risk example:

```sql
-- Parameterized SQL pattern; good for injection defense.
SELECT case_id, status
FROM support_cases
WHERE tenant_id = :tenant_id
  AND customer_email = :email;
```

If ORM tracing records:

```text
bind parameter [email] = learner@example.test
```

then the email still enters logs. In addition, comments/query tags containing customer IDs, DB error messages, stack traces, and query plans can also disclose information.

### Controls

- Do not enable broad SQL parameter binding traces in production with sensitive data.
- Use query parameterization for SQL safety, **never treating bind parameters as redaction**.
- Log query fingerprints/operation names, query duration, and row-count buckets when needed.
- Never log raw result rows or JPA entity snapshots.
- Never put sensitive fields like email or ID numbers into query tags/span names.
- Test logging-level and driver/ORM version changes; behavior can vary.
- Restrict access to debug logs and enforce short justified retention.
- For incidents needing verbatim data, use a dedicated security workflow rather than enabling raw logging across a whole tenant.

### Database auditing differs from application SQL debugging

Database auditing may carry separate requirements for investigating access behavior. If statement metadata, actor, asset/action, decision, timestamp, or object refs must be saved, balance evidence with privacy. Do not automatically enable full parameter capture just because auditing is required.

## 16. Exceptions, stack traces, and framework-generated logs

A common leak occurs when libraries construct exceptions embedding **request URLs, filenames, SQL parameters, HTTP response bodies, or raw fields**. Developers do not log secrets directly, yet call `logger.error("failed", ex)` and the runtime records the entire message/cause.

### Sources to inspect

1. `Exception.getMessage()` and nested causes.
2. `toString()` of requests, entities, or DTOs.
3. Validation errors containing `rejectedValue`.
4. HTTP client errors including response bodies.
5. Database constraint violations containing key values.
6. Parser errors including the malformed input snippet.
7. File paths or object keys containing usernames.
8. Stack frames, suppressed exceptions, async contexts.
9. Logging plugins/instrumentation auto-attaching attributes.
10. Error responses returned to clients and then saved by access logs.

### Safe error taxonomy

```yaml
error_event_contract:
  event: api_operation_failed
  allowed:
    - service
    - operation_code
    - error_category
    - reason_code
    - status_class
    - trace_ref
  reason_code_examples:
    - VALIDATION_FAILED
    - ACCESS_DENIED
    - DEPENDENCY_TIMEOUT
    - STORAGE_UNAVAILABLE
  forbidden:
    - exception_message_untrusted
    - raw_request_body
    - rejected_value
    - raw_sql_parameters
    - authorization_header
```

Some stack traces contain no raw data and aid diagnostics; **evaluate by exception source and emission path**. Never promise a formatter filter handles every cause and structured attribute. Safe technical error logs can be separated by contract, while raw-data evidence (if genuinely necessary) lives in a restricted zone with separate approval and retention.

## 17. MDC, trace context, and OpenTelemetry

**MDC (Mapped Diagnostic Context)** and similar contexts automatically inject fields into every log line. If it holds `userEmail`, `rawJwt`, or `customerName`, thousands of log lines in a single request can duplicate that value even when individual logger calls only write `"done"`.

### Context principles

- Include only necessary **trace IDs, correlation refs, service, environment, and operation codes**.
- Never include tokens, passwords, session cookies, raw URLs, or full user profiles.
- If `actorRef`/`tenantRef` is needed, check purpose, permissions, and linkability risk.
- Clear MDC/context per proper lifecycle to prevent **context leakage across requests/threads** or async tasks.
- Test what framework instrumentation auto-adds to context.

### OpenTelemetry and distributed tracing

An observability system can record:

- Span names.
- Span attributes, events, and status descriptions.
- Links, baggage, and resource attributes.
- HTTP request/response metadata and network details.
- SQL statements, DB operations, and bind values depending on instrumentation/config.
- Exception events and stack traces.
- Exemplars linking metrics to traces.

**Application-logger redaction does not automatically apply to trace exporters, metrics exporters, or APM agents.** Policies are needed at **instrumentation, SDK processors, exporters, and collectors**, tailored to the deployed pipeline.

```mermaid
flowchart LR
  APP["Application"] --> L["App structured logs"]
  APP --> T["Tracing spans/events/baggage"]
  APP --> M["Metrics labels/exemplars"]
  L --> LP["Log allowlist / redaction"]
  T --> TP["Trace attribute controls"]
  M --> MP["Metric label controls"]
  LP --> COL["Collector + schema/scope checks"]
  TP --> COL
  MP --> COL
  COL --> APM["APM/SIEM/backend per permissions, retention"]
```

### Baggage easily spreads out of scope

Trace baggage can propagate via HTTP headers to other services. Never put emails, tokens, customer names, or sensitive data into baggage assuming internal-only use. A context field shared across boundaries can become an **unapproved data transfer**.

## 18. Metrics labels and high-cardinality identifiers

Metrics are viewed as aggregated data, yet labels/attributes can contain personal information or secrets:

```text
BAD: http_requests_total{user_email="learner@example.test"}
BAD: job_errors_total{document_number="FAKE-ID-123"}
BAD: api_latency_ms{access_token="FAKE_TOKEN"}
```

Beyond privacy, high-cardinality labels inflate memory/storage/cost and can destabilize monitoring systems.

Replace with approved dimensions:

```text
http_requests_total{route="/cases/{id}",status_class="4xx"}
job_errors_total{operation="ocr_verify",reason="DEPENDENCY_TIMEOUT"}
api_latency_ms{service="support-api",operation="read_status"}
```

If actor-level investigation is needed, use **audit/trace metadata** with separate permissions and retention rather than putting identifiers into metrics labels open to all operations staff.

## 19. Log injection, encoding, and nested payloads

Redaction must also address **how data is represented**, not just verbatim content.

### Typical issues

- **Multiline:** attackers inject newline characters into user-agent/fields to forge log entries.
- **Escaping/encoding:** percent-encoded, base64, JSON escapes, or HTML entities evade regex patterns.
- **Unicode normalization:** homoglyphs or differing byte lengths cause misses.
- **Nested JSON/XML:** sensitive fields sit deep inside objects, arrays, or maps.
- **Binary/attachments:** decoders or error handlers convert bytes to strings.
- **Truncation:** strings cut mid-way prevent rules from matching while still exposing sensitive fragments.
- **Field aliases:** `auth`, `authorization`, `tokenValue`, `x-api-key`, `credential` may share meaning.
- **Vendor-specific messages:** SDKs vary in format and cannot be assumed pre-sanitized.
- **Log forging:** free-form fields attempt to fake `INFO` lines or falsify metadata.

### Do not solve by "decoding everything then running regex"

Unconditionally decoding every input can waste resources, introduce ambiguity, corrupt data, or create new vulnerabilities. **Source allowlist design** reduces risk most cleanly. Collector-side redaction is a secondary layer requiring size limits, timeouts, type/schema handling, and no dumping of rejected payloads.

### Output encoding

If logs include permitted free text, **escape control characters and bound lengths** per sink format to avoid forged lines or malformed JSON. However, output encoding **does not strip PII/secrets**; those are two distinct controls.

## 20. OCR, documents, and files in logs

In file-ingestion pipelines, logs may contain data missed by simple PII rules:

- Filenames like `customer-name-identity.pdf`.
- Full paths or object keys containing IDs.
- Document OCR text logged on parser failure.
- Thumbnails/base64 inside exception context.
- PDF metadata: author, annotations, embedded files, revisions.
- Image EXIF, QR codes, location data.
- File headers/byte dumps sent to bug reports.
- Document content hashes allowing copy matching or file identification.
- Snippets like "first 50 chars of OCR" can still hold ID numbers.

### Design direction

```json
{
  "event": "ocr_parse_failed",
  "jobRef": "JOB-EXAMPLE-208",
  "fileType": "application/pdf",
  "pageCountBucket": "1-5",
  "reasonCode": "UNSUPPORTED_DOCUMENT_LAYOUT",
  "providerRef": "APPROVED-OCR-PROVIDER"
}
```

Never send raw pages, images, PII-bearing filenames, or OCR text into logs just for debugging. If inspecting a specific document is required, access the **source or restricted evidence** through an authorized, time-bound workflow rather than keeping copies in a log collector.

## 21. AI/LLM/RAG: prompts and tool payloads are also log data

An AI application might enable traces capturing:

- System/developer/user prompts.
- Retrieved RAG chunks.
- Tool inputs/outputs and function arguments.
- Model responses and chain/tool execution metadata.
- File/image/audio attachments.
- Token usage/cost/latency.
- Prompt caches or evaluation samples.
- Provider errors echoing request bodies.

**Do not treat "the model finished using it" as permission to store inputs/outputs in observability.** Prompts can contain identity documents, customer information, application secrets, or third-party content.

### Safer event

```json
{
  "event": "ai_tool_invocation",
  "toolCode": "READ_CASE_STATUS",
  "resultCode": "SUCCESS",
  "sourceRef": "CASE-EXAMPLE-104",
  "policyDecision": "ALLOW",
  "modelProviderRef": "APPROVED-PROVIDER",
  "durationMs": 310,
  "inputTokenCount": 45,
  "outputTokenCount": 18
}
```

Even `sourceRef` and token counts may enable inference in some contexts, requiring appropriate permissions and retention.

### Principles for AI logging

1. Minimize data **before the prompt**: retrieval enforces ACL/tenant/purpose; only needed chunks/fields.
2. Do not dump prompts, chunks, embeddings, or full tool results by default.
3. Evaluate **provider logging, retention, and training/eval** as separate purposes and recipients.
4. Block raw input from surfacing in SDK/client error handling.
5. Use event codes, tool codes, model/provider references, and minimal operational metrics.
6. Protect agent and tool traces with API-grade authz; models never inherit permissions beyond the user.
7. Review log copies in experiment/evaluation datasets, dashboards, and vendor support.
8. When sources are deleted or upgraded in label, do not only reindex RAG—also check trace/log copies via lineage and retention.

### Frequent repeat mistake

To investigate hallucinations, a developer enables `log.debug("prompt={}, response={}", prompt, response)` in production. This can **inadvertently build a sensitive data lake**. Prefer synthetic replay or approved access to scoped sources/traces for the specific purpose.

## 22. Third-party SDKs, SaaS, and telemetry exports

Some logs originate from libraries/frameworks outside application-written logger calls:

- HTTP clients and cloud SDKs.
- ORMs/drivers and connection pools.
- Security/authentication middleware.
- Distributed tracing/APM agents.
- Crash reporters, performance profilers, session replay.
- Proxies/CDNs/WAFs, ingress, service mesh.
- Queue/CDC connectors and integration frameworks.
- AI provider clients and tool orchestration.
- Database/query audit layers.

### Control checklist

1. Which components auto-capture requests/bodies/headers/parameters?
2. What are default and per-environment debug/trace settings?
3. To which sinks, regions, or vendors are logs sent?
4. Do collectors/exporters carry tenant/actor/purpose metadata?
5. Are logs sampled and stored raw on low-frequency errors?
6. Do version/config updates alter auto-captured fields?
7. Does the vendor have subprocessors, support access, retention, and export controls?
8. Can raw value capture be disabled to retain metadata only?
9. When raw data leakage is found, is there a copy-handling and reporting workflow?

**Never assume a single "disable body logging" setting governs every library.** Integration-test **actual logs/traces/metrics received at the sink**, not merely application source code.

### Processor/observability vendors are also recipients

A log collector or APM SaaS may act as a processor with its own operational access, processing regions, retention, backups, and support access. Sharing logs with vendors requires **recipient review, contracts, and data minimization** like any other data flow.

## 23. Log retention, storage, and access control

Even logs free of raw secrets can contain linkable identifiers, IPs, source refs, event timings, actions, and personal activity trails.

A retention schedule should be split by purpose:

| Log type | Potential need | Key rule |
| --- | --- | --- |
| Debug ephemeral | Short-term technical troubleshooting | Avoid raw, short TTL, narrow permissions |
| Application operations | Service health, latency, errors | Event codes and minimal metrics |
| Access logs | Security/access diagnosis | IP/actor/path evaluated separately |
| Security audit | Trace critical decisions and activities | Integrity, need-to-know, justified retention |
| Data sharing audit | Who sent what to whom per contract | Metadata, not raw shared payloads |
| Deletion audit | Proof of scoped deletion | Asset/policy/outcome, not deleted values |
| AI/ML observability | Latency/tokens/tool outcomes | Do not store prompts, responses, chunks by default |
| Incident evidence | Justified incident investigation | Approval, scope, retention, exception review |

There is no fixed day count valid for every log type. **Retention must follow purpose, obligations, risk, and actual copies**, rather than picking the longest duration simply because storage is cheap.

### Access partitioning

- Routine operations roles do not automatically view raw identities or payloads.
- Audits require separate permissions and integrity protections.
- Exporting logs to CSV/tickets/email requires **action and recipient approval**.
- Search queries in log backends can leak information via filters/counts; require permissions and monitoring.
- Dashboards/alerts need field selection; do not attach raw events to notifications.
- Backups and restores of log collectors must respect current deletion/ACL/retention states.

### Viewer-side redaction is not enough

If the viewer masks emails while the backend still stores raw, an export API or admin account can retrieve unmasked data. The goal is **not ingesting raw** and enforcing schemas/filters before storage whenever possible, rather than relying only on UI role masking.

## 24. A log redaction failure is discovered after storage: how to respond?

Suppose an audit discovers that access tokens or raw OCR text were written to the log collector over a period of time.

### Reference procedure

1. **Determine scope:** which services, loggers, fields, timeframe, sinks, search indexes, alerts, exports, collectors, and backups?
2. **Stop further emission:** fix producer/SDK/collector and verify with synthetic canaries.
3. **Restrict access:** tighten log/search/export permissions and vendor access paths within incident scope.
4. **Classify exposed data:** active secrets, PII, document data, linkable IDs, which tenants' assets?
5. **For credentials:** evaluate revoking/rotating tokens, API keys, or sessions as appropriate; redacting afterward does not make exposed secrets safe again.
6. **Handle stored records:** apply backend purge/reindex/retention functions via authorized workflows; do not improperly alter/delete audits.
7. **Check copies:** alerts/emails, CSV exports, dashboard caches, archives, replicas, backups, processors/SaaS.
8. **Verify scope:** what is purged, what is pending, or what can only remain restricted until backup rotation completes?
9. **Coordinate security/privacy/legal as needed:** evaluate handling and notification obligations by actual scope.
10. **Update tests and policies:** leak sources, schemas, SDK configs, sample data, controls, reviews, and monitoring.

### Do not "silently edit" evidence logs

Some audit/security logs require integrity protection for reconciliation and investigation. When raw data is found, an **authorized quarantine/restriction and handling decision** may be required—never silently delete and claim no incident occurred. Log redaction and audit integrity must be designed together.

### Do not promise all copies are gone after deleting only an index

Deleting a document from a search index may not immediately remove physical segments, backups, archives, replicas, or already-downloaded CSVs. Distinguish **delete requested, index inaccessible, primary purge verified, downstream pending, and completed with scope**.

## 25. Testing log redaction across emission paths

Test suites must include **synthetic/canary data**, real logging configurations, and both error and hidden paths.

### Test matrix

| Scenario | Expectation |
| --- | --- |
| Login success/failure with fake password canary | No password/token/cookie in any sink |
| Auth middleware auto-logging `Authorization` | Stripped at source or blocked before ingest |
| Response containing fake refresh token | Absent from response body logs |
| URL query containing email/token canary | Only route template/approved metadata |
| Filename with fake name/ID number | Raw filename/path not logged |
| Spring Boot `log.info("{}", request)` in new path | Static review/test catches it, blocked from release |
| JPA/ORM bind logging enabled in test | Sensitive SQL parameters absent from sinks |
| Exception message containing canary | Safe error taxonomy blocks raw content |
| Nested cause/suppressed exception with raw value | Full stack trace/formatter test catches it |
| Validation `rejectedValue` containing canary | `rejectedValue` not written to error log |
| MDC containing email canary | Context allowlist strips that field |
| MDC not cleared between requests | Async/thread-reuse test catches leakage |
| OTel span attribute with raw URL/query | Attribute processor/instrumentation controls it |
| OTel baggage containing session canary | Secret not propagated across service boundary |
| Metrics labels containing email | Contract/cardinality test detects it |
| HTTP gateway access log recording query | Gateway config/integration test blocks it |
| Collector drops raw field yet error log dumps payload | Rejected data not dumped, metadata only |
| Unknown nested JSON field with new name | Schema rejects or strips per policy |
| Structured log with nested object array | Does not auto-serialize inner raw PII |
| User input containing newline/ANSI controls | Output escaping prevents log forging |
| Base64/URL-encoded canary | Supported capture paths tested; do not rely on full-string regex alone |
| PDF/OCR parser error generating raw snippet | Snippet/content not logged |
| RAG trace logging full chunks or prompts | Not sent to APM/log collector by default |
| AI tool output containing personal data | Only approved metadata emitted |
| Debug level changed in production-like test | Libraries generate no raw logs |
| Webhook retry/DLQ saving raw body | No log store outside contract/TTL |
| Collector with two exporters | Both sinks verified with no gaps |
| Export/dashboard alert attaching raw logs | Recipient/action review and field limits |
| Source asset label upgraded | Log contract and permissions/retention re-evaluated |
| Expired data in primary logs | Lifecycle enforced per policy |
| Backup restore reintroducing logs with raw canary | Reconciled/quarantined before serving |
| Processor vendor still holds raw logs | Marked review/reconciliation, not reported complete |
| Log message with stable email hash | Treated as linkable identifier, not anonymous |
| Same-pattern synthetic data | False-positive check; do not widen allowlist excessively |

### Testing across 4 boundaries

1. **Application boundary:** event objects contain no fields outside the allowlist before serialization.
2. **Telemetry boundary:** formatters/appenders/OTel SDK and stdout/files contain no canary data.
3. **Collector boundary:** parsing, schemas, retry/dead-letter queues, and all exporters.
4. **Storage/view boundary:** indexes, search, dashboards, alerts, exports, and backups with real permissions/retention.

**Testing only a `redact()` function is insufficient** if frameworks, ORMs, or SDKs write raw values via another path. Send canaries **end-to-end** in a safe environment.

## 26. Guide to building synthetic canary tests

Use test strings that are **not real credentials and belong to no real person**, distinctive enough to detect across formats.

Example:

```json
{
  "email": "canary-user@example.test",
  "password": "FAKE_PASSWORD_CANARY_7X9",
  "session": "FAKE_SESSION_CANARY_7X9",
  "documentText": "SYNTHETIC_IDENTITY_CANARY_7X9",
  "caseRef": "CASE-TEST-007"
}
```

After executing requests, the test suite searches log sinks or test captures for the canaries—**never searching production logs containing real data**.

### Pseudocode assertions

```text
GIVEN request containing synthetic password, session, documentText
WHEN API executes both success and exception flows
THEN application logs, gateway logs, tracing exporters,
     collectors, alerts, and export fixtures
     contain none of the raw canaries

GIVEN safe logging contract allowing only
      {event, outcome, reasonCode, durationMs}
WHEN producer adds nested requestPayload
THEN schema validation fails or field is stripped per policy
 AND rejected payload is not written to error logs

GIVEN data source classified RESTRICTED
WHEN user with only read_status invokes debug feature
THEN raw source is not emitted to logs
 AND no bypass path exists via admin/worker

GIVEN logs were exported to vendor before raw value was discovered
WHEN source is fixed and processed per retention
THEN vendor copy remains marked PENDING if unverified
 AND report does not claim ALL_COPIES_DELETED
```

### Avoid concluding "no canary found means absolute safety"

Canary tests only prove **the paths and formats tested**, not that every unseen payload will be blocked. Pair them with schema-first architecture, static checks, dynamic tests, reviews, new error patterns, appropriate fuzzing, and schema/config drift monitoring.

## 27. Performance and reliability of redaction

Log redaction can impact latency, CPU, and memory under high event volumes.

### Technical risks

- Complex regexes or patterns with worst-case runtime can cause **ReDoS** on user-controlled inputs.
- Re-parsing large JSON/XML solely to redact logs can cost more than **not generating raw logs**.
- Async appenders buffer events; sensitive data can sit in memory/buffers before filtering.
- Blocking all logging when a collector fails can hurt operations; fail behavior needs threat-model design.
- A filter throwing an exception may cause the logger to fall back and dump the original event.
- If logs are redacted to uselessness, operators may turn on raw logging to debug, creating a risk loop.

### Striking the right balance

- Log metadata and error codes from the start.
- Use enums/codes instead of user-controlled messages.
- Bound event size and length at the source.
- Test throughput, error handling, and circuit-breaking without logging raw.
- Design an approved **restricted evidence** path when content analysis is genuinely needed.
- Evaluate false positives/false negatives and business impact.
- Do not use sampling as an excuse to skip redaction: rare events can still contain secrets.

**The best performance comes not from the fastest regex, but from not serializing unneeded data in the first place.**

## 28. Migrating from raw logs to minimal contracts

A running system may have hundreds of loggers, middlewares, and dashboards. Avoid turning every log into `"[REDACTED]"` without reviewing legitimate diagnostic tasks.

### Step-by-step process

1. **Inventory:** identify applications, proxies, ORMs, tracing, SDKs, collectors, SIEMs, dashboards, exports, and processors.
2. **Data map:** locate logged assets/fields, labels, and destinations holding copies.
3. **Purpose review:** which team needs which logs, for what investigations, and with what retention and permissions?
4. **Risk prioritization:** secrets, identities, raw bodies, payments/credentials, cross-tenant data, AI prompts.
5. **Design event schemas:** per-activity allowlists, owners, reason codes, and correlation refs.
6. **Change producers:** remove object dumps, strip headers/bodies, fix exceptions and SDK captures.
7. **Add guardrails:** formatter/collector allowlists, appropriate DLP, sink permissions, and retention.
8. **Test with synthetic canaries:** success/error paths, debug levels, library configs, logs/traces/metrics.
9. **Versioned rollout:** support legacy dashboards/alerts via safe aliases where legitimate.
10. **Disable legacy raw paths:** from Logback/drivers to ingress, proxies, and integrations.
11. **Handle historical copies:** legacy raw data in SIEMs, CSVs, alerts, backups, and vendors per policy/incident workflows.
12. **Review continuously:** schemas, service changes, new providers, exception formats, classification, and retention.

### Migration diagram

```mermaid
flowchart LR
  INV["Inventory logs/sinks and classify"] --> CON["Purpose-based event contracts"]
  CON --> SRC["Replace producers with safe structured events"]
  SRC --> GUARD["Guards at app, telemetry, and collector"]
  GUARD --> TEST["Canary + schema + integration tests"]
  TEST --> ROLL["Rollout/observability compatibility"]
  ROLL --> OLD["Disable raw logging paths"]
  OLD --> COPY["Reconcile historical logs, backups, vendors"]
  COPY --> MON["Metrics, reviews, and drift checks"]
```

**Compatibility** must be explicitly managed: old dashboards may depend on `request.path`, `user_email`, or `raw_exception`. Replace them with `route_template`, `error_code`, and controlled references where sufficient, rather than preserving raw fields indefinitely just because a chart uses them.

## 29. Metrics for a log redaction program

| Metric | Interpretation |
| --- | --- |
| `logging_contract_coverage` | Number of event types/producers with contracts and owners |
| `raw_secret_logging_attempts` | Paths attempting to log credential-shaped values |
| `sensitive_field_schema_violations` | Out-of-allowlist fields at logger/collector |
| `untrusted_exception_message_events` | Uncontrolled exception paths |
| `http_query_raw_capture_findings` | Proxies/gateways logging sensitive query strings |
| `orm_bind_value_capture_findings` | Drivers/ORMs logging out-of-policy parameters |
| `mdc_sensitive_context_findings` | Contexts containing PII/secrets |
| `trace_baggage_policy_violations` | Sensitive baggage/span attributes |
| `metric_high_cardinality_sensitive_labels` | Labels containing linkable IDs/PII |
| `ai_prompt_trace_exposure_findings` | AI traces retaining out-of-contract prompts/chunks |
| `collector_unknown_field_rejections` | Signs of schema drift |
| `raw_log_copy_reconciliation_pending` | Unresolved legacy/vendor log copies |
| `log_expiry_backlog` | Logs past retention |
| `safe_diagnostic_success_rate` | Can ops still resolve incidents using approved metadata? |
| `false_positive_redaction_reports` | Filters over-redacting or disrupting business |
| `restore_reintroduced_sensitive_logs` | Restores re-publishing raw logs |

Do not collect more raw data to measure these metrics. Use **counters, event IDs, schema versions, field categories, policy decisions, and outcomes**. A "redaction count" metric alone can reflect poor log sources rather than a privacy-safe system.

## 30. Common design mistakes

1. **Logging full requests and only running regex at SIEM**; raw already hit stdout and agent buffers.
2. **Hiding fields only in the viewer**, while backends/search/exports still store raw.
3. **Using a single regex for all data types**, missing nested, encoded, JSON, and stack traces.
4. **Logging last4 of passwords**, unnecessarily exposing partial values and setting an unsafe precedent.
5. **Hashing emails and calling them anonymous**, leaving dictionary/linkability risks.
6. **Logging raw access tokens on auth errors**, creating secret leaks on attack-prone paths.
7. **Logging every request/response body for debugging**, including files and AI prompts.
8. **Logging URLs with query-parameter tokens/emails**, forgetting proxy/CDN access logs.
9. **MDC holding user email or raw JWT**, contaminating every log line of a request.
10. **Enabling ORM bind parameter tracing in production** with real data.
11. **Logging `exception.getMessage()` unchecked**, letting libraries echo raw inputs.
12. **Validator rejects and logs the full rejected payload**, defeating redaction.
13. **Assuming `@JsonIgnore` applies to `toString()`/loggers** without testing.
14. **Filtering one appender while another lacks filters**, creating leak paths.
15. **Forgetting OpenTelemetry spans/baggage**, even when application logs are clean.
16. **Putting email/user ID into metrics labels**, both leaking data and spiking cardinality.
17. **Assuming structured JSON logs are safe**, while a `payload` field carries the whole object.
18. **Logging raw SQL results/exceptions/query plans**, exposing sensitive data.
19. **Logging OCR text or PII-bearing filenames on parser errors**, turning logs into document copies.
20. **Storing unbounded prompts/chunks/model outputs** without purpose/provider review.
21. **Overlooking SDK/agent logging**, even though application code logs no raw.
22. **Testing only success paths**, skipping timeouts, retries, exceptions, DLQs, and crashes.
23. **Enabling temporary debug mode without expiration**, then forgetting to turn it off.
24. **Using production secrets in regex tests**, creating new copies in CI logs.
25. **Deleting from the source database without handling old raw logs**, misunderstanding data deletion.
26. **Equating encryption at rest with redaction**, while key holders still read plaintext.
27. **Failing to separate audits from operational logs**, causing audits to store raw payloads.
28. **Allowing unrestricted log exports**, breaking need-to-know for data consumers.
29. **Encrypting secrets then logging them**, as ciphertext can be decrypted or linked and held against purpose.
30. **Not versioning logging contracts**, letting schema changes add fields uncontrolled.
31. **Ignoring unstructured data**, leaving names/IDs in free text.
32. **Lacking a historical purge/copy-review plan**, declaring success solely because new code is clean.
33. **ReDoS-prone regexes**, allowing attackers to craft long log messages that stall the app.
34. **Filter errors falling back to logging raw**, failing open when sanitizers break.
35. **One admin role reading all logs** regardless of classification/tenant/purpose.
36. **Embedding clear PII in correlation IDs**, assuming a "metadata" label makes it safe.
37. **Skipping log-specific retention**, holding logs forever after operational purpose ends.
38. **Attaching raw logs to notifications/alerts**, creating extra email/chat recipients.
39. **Not treating observability vendors as processors**, overlooking regions/backups/subprocessors.
40. **Promising all copies are deleted after deleting one index**, without reconciling backups and exporters.

## 31. Capstone exercise: Log redaction for a support and verification platform

A platform for user support, orders, and account verification manages these assets:

- **A — `customer_profile`:** email, phone number, address, and user ID.
- **B — `support_cases`:** ticket content, tenant, status, and assignee.
- **C — `identity_document`:** ID images/scans in a specialized verification workflow.
- **D — `identity_ocr_text`:** text extracted from C, potentially containing identifying data.
- **E — `verification_status`:** approved business status.
- **F — `auth_credentials`:** sessions, password hashes, refresh tokens, API keys.
- **G — `rag_chunks`:** excerpts from B/D with source ACLs and classifications.
- **H — `support_export`:** CSV/PDF sent to partners under contract.
- **I — `observability`:** application logs, proxy logs, SQL traces, metrics, APM, and crash reports.
- **J — `backups_processors`:** snapshots, log archives, and OCR/APM vendors.

Current state:

1. Controllers call `log.info("request={}", request)`.
2. Security filters log full HTTP headers when login fails.
3. Hibernate/ORM debug logs bind parameters containing emails.
4. Exception handlers log `exception.getMessage()` from the OCR SDK, sometimes with raw responses.
5. MDC holds `userEmail` and `sessionToken` for "easy searching."
6. OpenTelemetry places `http.target` with query strings and full user prompts into span attributes.
7. Metrics include a `user_id` label.
8. The APM vendor automatically saves request bodies on errors.
9. CI tests use some copied production accounts.
10. An audit finds raw OCR text in an old log index and backups.

### Tasks

1. Build a **logging inventory** for I and J: source, purpose, owner, label, currently logged fields, log sinks, recipients, retention, and copy lineage.
2. Design separate **logging contracts** for login attempts, OCR failures, reading case status, exports, and AI tool calls.
3. Identify data that must **not be logged**, fields needing masking/refs, and metadata usable for diagnostics.
4. Write safe Java/SLF4J logging code for OCR timeouts without serializing requests/entities/exception messages.
5. Write JSON Schema/YAML policies for one event and explain when `additionalProperties: false` takes effect.
6. Design controls for **HTTP/proxy, SQL/ORM, MDC, OTel spans/baggage, metric labels, and APM SDKs**.
7. Construct a synthetic canary dataset testing stdout, collectors, traces, metrics, alerts, and exported logs simultaneously.
8. Propose at least three positive tests, six negative tests, two data retention/backup tests, and one processor/vendor test.
9. Write an incident workflow for legacy logs containing D and F: stop emission, permissions, rotate/revoke secrets as appropriate, copy reconciliation, and evidence-backed storage handling.
10. Propose a safe migration for dashboards requiring `userEmail` that cannot keep raw PII indefinitely.

### Solution hints

| Surface | Improvement | Caution |
| --- | --- | --- |
| **Controller** | Emit only safe events/field allowlists | Never log request objects or entities |
| **Security filter** | Event codes, outcomes, reasons only | Passwords/tokens/cookies never logged |
| **SQL/ORM** | Disable raw bind capture; use operation + latency | Parameterization is not redaction |
| **Exception handler** | Safe reason codes; restricted diagnostic path if approved | Messages/causes can hold data |
| **MDC** | Controlled correlation/trace/operation codes | Never put email/token in context |
| **OpenTelemetry** | Sanitized spans/attrs/baggage; collector policy | Clean app logs do not mean clean traces |
| **Metrics** | Route/status class/reason code | Never attach user ID/email to labels |
| **APM/vendor** | Disable body/prompt capture and test real sinks | Retention, subprocessors, and recipient review |
| **CI/test** | Synthetic fixtures, fake credentials | Never use production identities/keys |
| **Historical logs** | Scope/restrict/purge/reconcile per policy | Never claim backup deletion from index deletion alone |

**Three positive tests:** login failure emits event code without leaking password; OCR timeout includes job ref and reason code; export audit includes recipient/contract ref without carrying CSV contents.

**Six negative tests:** request serialization puts D/F into app logs; HTTP headers contain bearer secrets; ORM bind logs expose email; nested exceptions echo OCR text; MDC/OTel baggage contains raw session token; metrics labels contain email; APM auto-captures prompts; collector rejection dumps raw payloads into error logs.

**Lifecycle tests:** source deleted yet old log index retains raw D; backup restore reintroduces old logs into new view without policy reconciliation. **Vendor test:** APM processor holds raw requests in its own logs despite app logger fixes—must record downstream pending state and resolve per contract.

### Self-check questions

- Does a log displaying `[REDACTED]` on a dashboard prove raw does not exist in the backend?
- Does logging an email hash automatically make the value anonymous?
- Is disabling `log.info("{}", request)` enough if proxies/ORMs/APMs still capture raw automatically?
- Does using SQL bind parameters guarantee database query values are not logged?
- Can MDC containing a token expose multiple log lines at once?
- Is a stack trace guaranteed to hold no user data?
- Can metrics leak PII via labels even without request bodies?
- Does successful redaction today automatically clean raw data sitting in yesterday's backups?
- When a real token leaks into logs, is replacing it with `[REDACTED]` going forward sufficient?

**Answers:** Questions 1, 2, 3, 4, 6, 8, and 9 are **no**; questions 5 and 7 are **yes**. Inspect **where data is created, every write/emission path, permissions and recipients, retention, and copies**, not merely what shows up on one dashboard.

## Key takeaway

**Log redaction is more than regex string-masking in the UI.** It is designing information control from event creation: **never log unneeded data, use logging contracts with field allowlists and safe error codes, curate context/attributes, control formatters–appenders–collectors–sinks, enforce permissions, and limit retention**. Commonly missed paths include **HTTP headers and URLs, SQL bind parameters, exceptions, MDC, OpenTelemetry, metrics labels, OCR/AI prompts, webhook retries, crash reporters, and SaaS observability**. Logged data can remain linkable to individuals even when masked/hashed; already-disseminated raw data requires separate handling through incidents, retention, backups, and processor reconciliation. The ultimate goal is **keeping enough signal for operations and accountability without turning logs into duplicates of the sensitive data the system aims to protect**.
