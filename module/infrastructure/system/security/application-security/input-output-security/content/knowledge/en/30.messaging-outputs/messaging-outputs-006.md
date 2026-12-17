# Dead-Letter Queues Must Not Leak Data

A dead-letter queue (DLQ) is where a system routes messages that fail to process successfully after a configured number of retries or after a processing deadline expires. DLQs help operations teams investigate failures and reintroduce messages into the processing pipeline once root causes are resolved. However, failed messages can still contain customer data, credentials, or sensitive business records. Moving a message to a DLQ does not make that data any less sensitive.

A DLQ typically retains messages longer than the main queue, is accessed by additional operators or monitoring tools, and supports viewing, downloading, or replaying messages. Consequently, a DLQ is a data storage and output point that must be protected just like other data-processing systems. The objective is to retain enough information to diagnose and reprocess messages while bounding what data is stored, who can read it, and where that data can appear.

## 1. Why DLQs Can Become Data Leakage Points

A common processing flow looks like this:

```mermaid
flowchart LR
    P[Producer] --> Q[Main queue]
    Q --> C[Consumer]
    C -->|Bounded retries| Q
    C -->|Retries exhausted or unrecoverable error| D[Dead-letter queue]
    D --> O[Operations tools]
    D --> R[Replay pipeline]
```

Messages entering a DLQ may carry full bodies, headers, attributes, and error metadata. These fields can contain:

- Personal data, addresses, phone numbers, order details, or user-submitted content.
- Access tokens, API keys, cookies, temporary passwords, signatures, or authentication headers accidentally attached by producers.
- Internal data such as queries, table names, file paths, system topology, or routing details.
- User-controlled content containing HTML, JavaScript, control characters, or strings crafted to cause rendering errors.
- Stack traces and exception messages that echo portions of payloads or expose implementation details.

Risks emerge at multiple stages: overly broad DLQ read permissions, dashboards rendering raw bodies, logs recording messages on failure, exports sent to support tools, or replay tools keeping indefinite copies. A message copy in a DLQ remains subject to the same security requirements and retention limits as the original data.

## 2. Determining What Data Actually Needs to Be Kept

Before designing a DLQ, identify the purpose of each field. For diagnostics, a stable error code, attempt count, failure timestamp, and a lookup reference ID are usually sufficient. For replay, the system may need the original payload and a subset of routing metadata. These two purposes do not have to share the exact same record displayed to everyone.

Classify at least the following components:

| Component | Question to ask | Appropriate handling |
|---|---|---|
| Message body | Does it contain personal data, secrets, or sensitive business data? | Retain only when needed for replay; encrypt and restrict read access. |
| Headers and attributes | Are there tokens, cookies, signatures, or identifying info? | Use an allowlist; strip credentials and unnecessary fields. |
| Routing metadata | Are topic, partition, offset, schema version, or tenant needed? | Keep only fields needed for operations; protect metadata that reveals internal structure. |
| Error details | Could exceptions embed payloads, queries, or secrets? | Record standardized error codes and categories; never store raw exception strings in general records. |
| Trace and correlation IDs | Can they link data across multiple systems? | Use appropriate reference IDs and restrict lookup access. |

Never assume data in internal queues is trustworthy. Messages can originate from compromised producers, buggy clients, or inputs intentionally crafted to trigger failures. DLQ consumers, admin tools, and message viewers must all treat this content as untrusted data.

## 3. Separating Operational Records from Replayable Payloads

A secure design typically separates operational metadata from the original payload. The DLQ record can hold only a reference handle to a payload stored in a separate, encrypted, access-controlled store. Example:

```json
{
  "dlqVersion": 1,
  "eventId": "evt_01JEXAMPLE",
  "source": {
    "destination": "orders.v2",
    "partition": 3,
    "offset": 1842
  },
  "schemaVersion": "2",
  "failedAt": "2026-12-12T10:30:00Z",
  "attemptCount": 5,
  "failure": {
    "code": "SCHEMA_VALIDATION_FAILED",
    "retryable": false
  },
  "payloadHandle": "ph_7f3a9c"
}
```

In this example, `payloadHandle` is an internal reference handle, not a public URL or bearer capability. The payload retrieval service must authenticate the caller, check authorization on the specific message or tenant, record an audit event, and return data only when permitted. Never generate public download URLs or overly long-lived signed URLs merely for dashboard convenience.

If replay requirements force keeping the raw payload, store payloads in the DLQ with protections equivalent to sensitive data stores. When using a separate payload store, ensure references and payloads share the same lifecycle: upon expiration or deletion, both metadata and payload must be handled consistently. Never leave orphaned objects behind simply because the queue message's TTL expired.

Key principles when constructing DLQ envelopes:

- Copy only explicitly allowed headers. Strip `Authorization`, `Cookie`, `Set-Cookie`, API keys, and fields containing signatures or credentials.
- Prefer fixed error codes such as `SCHEMA_VALIDATION_FAILED` over arbitrary exception messages.
- Never embed bodies, tokens, or personal data in queue names, object keys, export filenames, or metric labels.
- Include tenant ID, user ID, trace ID, or correlation ID only when workflows genuinely require them; treat them as potentially sensitive metadata with corresponding access controls.
- Never use unkeyed hashes to mask small-domain data such as phone numbers or guessable identifiers. If correlation is needed, consider HMAC with a separately managed key.

## 4. Redaction, Sanitization, and Output Encoding Have Different Roles

When operators need to inspect messages, build a safe view rather than rendering raw payloads by default. Use an allowlist to show only event IDs, business types, error codes, and approved fields. Sensitive fields should be hidden or masked; inputs with control characters must be cleaned to prevent log forging or UI corruption.

These three operations solve three different problems:

1. **Redaction or masking** removes or masks sensitive values from views, logs, and exports. It reduces data exposure; it does not make the underlying payload safe and does not replace access control.
2. **Sanitization** produces a representation suitable for a specific purpose, such as stripping control characters from error message fields or permitting only a subset of fields for display. Do not mutate the raw payload in ways that break data required for replay.
3. **Output encoding** transforms data into a safe form for the specific output context. A string safe inside JSON is not necessarily safe when inserted into HTML or JavaScript.

Apply encoding according to where DLQ data is emitted:

| Output context | Handling |
|---|---|
| HTML dashboard | Use auto-escaping templates or safe DOM APIs; never assign messages to `innerHTML`. |
| JavaScript | Avoid interpolating messages directly into script code; pass data via safe serialization and appropriate data APIs. |
| JSON API | Use the framework's JSON serializer; never concatenate strings to construct JSON. Serialization only protects JSON structure, not sensitive data exposure. |
| URL | Never put payloads or secrets in query strings. Use reference handles and encode individual URL components when needed. |
| Shell or operational commands | Never concatenate message contents into command strings. Use APIs passing separate argument lists and allowlisted commands. |
| Log | Use structured logging with allowlisted fields; strip CR/LF and control characters from displayed data. Never log raw bodies or exceptions that may embed bodies. |

For example, logs should record the event and error code rather than the payload:

```python
logger.warning(
    "message_moved_to_dlq",
    extra={
        "event_id": event_id,
        "source_destination": source_destination,
        "failure_code": failure_code,
        "attempt_count": attempt_count,
    },
)
```

Avoid patterns like `logger.error("failed message: %s", message)` or logging `str(exception)` by default. Exceptions can embed input data, queries, or credentials. When deep diagnostics are needed, send filtered details to a logging system with restricted access and proper retention.

## 5. Restricting Read, Write, Delete, and Replay Permissions

DLQ permissions should be segregated by role. Producers only need permission to publish to their streams; consumers only need to read their assigned queues; admin services need specific permissions to view metadata, fetch payloads, delete, or replay. Never grant broad broker admin permissions to everyone in support roles.

Required controls:

- Use dedicated service identities per application and environment. Avoid sharing credentials across producers, consumers, and operational tools.
- Enforce ACLs or IAM at both the queue/topic level and the payload store level. Permission to read metadata must not automatically grant permission to download raw payloads.
- Separate `read`, `inspect`, `export`, `delete`, and `replay` permissions where supported by the platform. Grant only what each role requires.
- Enforce tenant boundaries during reads, searches, exports, and replays. Never let an operator or consumer access another tenant's payload merely by swapping a reference handle.
- Protect dashboards with strong authentication, short-lived sessions, and auditing. Restrict bulk exports; record who viewed or downloaded sensitive payloads.
- Encrypt data in transit and at rest. Manage keys separately for sensitive storage zones, restrict key usage, and maintain key rotation and revocation procedures.

When emergency incident access is needed, use a time-bound break-glass workflow with justification, expiration, and audit logging. Emergency permissions should never become permanent.

## 6. Setting Retention Limits and Handling Data Deletion

DLQs must not retain messages indefinitely simply because no one has triaged them. Set retention based on investigation needs, remediation timelines, business requirements, and retention obligations. Configure queue TTLs and payload store lifecycle policies; track copies in backups, exports, and log systems as well.

Upon expiration, delete raw payloads and associated metadata per policy. When personal data deletion requests arrive, workflows must account for copies inside DLQs and auxiliary payload stores. If incident evidence or data must be retained for legal requirements, document the justification, scope, approver, and review date.

Never extend retention merely because a replay has not yet run. If a specific message must be kept longer, require an explicit justification and keep access strictly restricted throughout that period.

## 7. Controlled Message Replay

Replaying reintroduces failed messages back into a processing pipeline. It can create duplicate orders, resend notifications, trigger payments, or cause other business side effects. Replay tools must enforce the following controls:

1. Authenticate the user or service requesting the replay and check authorization for the exact message, tenant, and target destination.
2. Display redacted views; fetch the raw payload only when processing is authorized and audited.
3. Validate current schema versions, formats, and validation rules. Never treat a previously accepted message as trustworthy data.
4. Enforce idempotency keys or business-appropriate deduplication; limit replay volume and rate.
5. Allow only preconfigured destinations. Never let users enter arbitrary topic names, URLs, shell commands, or routing parameters.
6. Log the requester, approver (if any), message ID, destination, timestamp, and outcome. Never write sensitive payloads into audit logs.

Never bulk-replay solely based on a generic error string. First identify the root cause, fix the consumer or data, test on a small scope, and observe outcomes. For high-impact actions, require secondary approval per operational policy.

## 8. Monitoring Without Collecting Payloads

DLQ monitoring should focus on operational signals: message counts, growth rate, age of the oldest message, error code groupings, attempt counts, and processing duration. These metrics are typically sufficient to detect stalled consumers, schema errors, or poison message spikes.

Never use bodies, emails, phone numbers, tokens, or personal identifiers as metric labels. Never attach full messages to trace spans. Use controlled event IDs or correlation IDs to link back to access-controlled records. Alert on abnormal DLQ growth, messages nearing expiration, or missing referenced payloads.

## 9. When DLQ Data Exposure Is Detected

If unauthorized reading, downloading, or exporting of messages is discovered, treat it as a data breach incident:

- Immediately restrict access, disable exports or replays that risk further exposure, and preserve audit logs needed for investigation.
- Identify affected queues, tenants, time windows, field types, and potential copies created in logs, dashboards, exports, or backups.
- Revoke or rotate potentially exposed credentials, tokens, and keys; evaluate deleting or re-encrypting remaining copies.
- Execute the organization's incident notification and response procedures based on data classification, impact scope, and applicable obligations.
- Remediate the root cause and re-verify permissions, retention policies, and rendering behavior before re-enabling operational features.

## 10. Pre-Production DLQ Checklist

- [ ] Identified which fields are required for diagnostics versus replay.
- [ ] Authentication headers, cookies, tokens, and secrets are stripped from general DLQ records.
- [ ] Sensitive payloads are encrypted, separately access-controlled, and governed by explicit retention limits.
- [ ] Views, logs, traces, metrics, and exports exclude raw payloads and unfiltered exceptions.
- [ ] Dashboards apply sanitization and context-specific output encoding for HTML, JavaScript, URLs, or JSON.
- [ ] Read, payload-fetch, export, delete, and replay permissions are restricted, audited, and tenant-scoped.
- [ ] Replays enforce schema checks, validation, destination allowlists, idempotency, and rate limits.
- [ ] TTLs, backups, object lifecycles, and data deletion workflows are synchronized.
- [ ] Alerts trigger on abnormal DLQ growth, aging messages, or missing referenced payloads.

A DLQ supports safe operations only when its contents are governed like live application data. Keep metadata minimal to locate and classify failures, protect raw payloads in proportion to their sensitivity, and control every point where messages can be viewed, logged, exported, or replayed.
