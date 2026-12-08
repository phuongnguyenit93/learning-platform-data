# Auditing Valid, Failed, and Rejected Events

Webhooks enable one system to push events to another system's endpoint when business changes occur. For instance, a payment provider notifies of a completed payment, an e-commerce platform sends an order-shipped event, or an identity service invokes a callback when a user finishes verification. Because webhooks cross trust boundaries between systems, the receiver must record which events arrived, whether the origin was valid, whether signatures and timestamps verified, whether the request was accepted or rejected, and at which step any failure occurred.

**Auditing valid, failed, and rejected events** is the structured recording of all webhook/callback processing outcomes to support investigation, reconciliation, and monitoring. Audits must distinguish a valid accepted delivery, a delivery that failed due to infrastructure or business logic errors, and a request rejected for failing security controls. A single HTTP status code cannot describe the full outcome.

In API Security, webhook auditing must preserve integrity, traceability, and data minimization. Record essential evidence such as event ID, delivery ID, endpoint, key ID, verification results, reason codes, and correlation IDs; never log raw secrets, access tokens, full signatures, or intact sensitive payloads. Audit logs themselves must be protected as security assets because they reveal operational activity and business data.

## 1. Why do webhooks need dedicated auditing?

A webhook request traverses several stages before producing a business outcome:

1. Request hits the right endpoint and passes size limits.
2. Receiver reads the raw body and required headers.
3. Receiver verifies signature, key ID, and timestamp.
4. Receiver checks event ID, event type, tenant, and payload structure.
5. Receiver checks idempotency to prevent duplicate processing.
6. Receiver persists the event to durable storage or an inbox.
7. Worker executes business logic and updates state.
8. Receiver or worker records the final outcome and emits downstream events if needed.

Failures at each stage carry different meanings. An invalid signature means the request was rejected because sender origin could not be authenticated. A temporarily unavailable database after a valid signature is a retryable processing failure. A valid event for an already-cancelled order may be a business rejection or require reconciliation. Logging only `webhook failed` leaves operations unable to tell whether to rotate secrets, fix payloads, restore databases, or investigate replays.

Auditing helps:

- Trace an event from initial transmission across multiple delivery attempts.
- Distinguish authentication failures, schema errors, business rejections, and infrastructure failures.
- Prove which requests were accepted, rejected, or handled as duplicates.
- Reconcile events against order, payment, subscription, or resource states.
- Detect replays, waves of invalid signatures, broken key rotations, or endpoint probing.
- Support incident response without storing full sensitive payloads.

## 2. Distinguishing event, delivery attempt, and business processing

A single business event can be transmitted multiple times. Senders retry on timeouts, network errors, or lost responses. Receivers may accept the same event across multiple delivery attempts while applying side effects only once.

Three concepts must be separated:

| Concept | Meaning | Recommended identifier |
| --- | --- | --- |
| Event | Logical business event, e.g., `payment.succeeded` | Stable `event_id` across redeliveries. |
| Delivery attempt | A single transmission of an event to an endpoint | `delivery_id` or `attempt_id`, attempt count, and send timestamp. |
| Business processing | Work performed by the receiver after accepting an event | `processing_id`, resource ID, and processing state. |

For example, event `evt_123` may experience three deliveries: attempt 1 times out, attempt 2 receives `503`, and attempt 3 succeeds. All three require separate audit records showing delivery history, while the receiver must create only one payment transaction for that logical event.

```mermaid
flowchart TD
    A[Sender creates event evt_123] --> B[Delivery attempt 1]
    B --> C{Receiver response?}
    C -->|Timeout| D[Audit: DELIVERY_TIMEOUT]
    D --> E[Sender retries]
    E --> F[Delivery attempt 2]
    F --> G{Receiver response?}
    G -->|503| H[Audit: DELIVERY_TRANSIENT_ERROR]
    H --> I[Sender retries per policy]
    I --> J[Delivery attempt 3]
    J --> K[Verify + persist inbox]
    K --> L[Audit: EVENT_ACCEPTED]
    L --> M[Idempotent business processing]
    M --> N[Audit: PROCESSING_SUCCEEDED]
```

Never use `event_id` and `delivery_id` interchangeably. `event_id` prevents duplicate business processing; `delivery_id` supports investigating individual transmissions and retries.

## 3. Designing a taxonomy for audit outcomes

Define a stable set of outcomes and reason codes. Outcomes describe the high-level result; reason codes explain why that result occurred. Avoid relying on free-form text messages as primary analytics keys because wording changes across languages and application versions.

### 3.1. Primary outcome categories

| Outcome | Meaning | Example |
| --- | --- | --- |
| `RECEIVED` | Request reached the endpoint and passed basic transport checks | Request has valid method/path and body within size limits. |
| `AUTHENTICATED` | Signature and sender origin verified | Valid HMAC, key ID belongs to registered sender, timestamp within window. |
| `ACCEPTED` | Event accepted and durably recorded by receiver | Inbox record committed; receiver may return `2xx`. |
| `DUPLICATE` | Event was previously received and caused no new side effect | Same `event_id` redelivered after a timeout. |
| `REJECTED` | Request/event rejected due to policy or invalid data | Invalid signature, stale timestamp, disallowed event type, invalid schema. |
| `PROCESSING` | Event received and currently undergoing asynchronous processing | Inbox worker actively processing. |
| `PROCESSED` | Business processing completed | Payment state updated and audit outcome recorded. |
| `PROCESSING_FAILED` | Event accepted but business processing failed | Database/downstream error or unsatisfied business invariant. |
| `DELIVERY_FAILED` | Failed to complete receipt or transmission step | Timeout, connection reset, queue unavailable. |
| `QUARANTINED` | Event held for manual or automated inspection | Valid sender, yet anomalous or unreconcilable event. |

`AUTHENTICATED` is a verification milestone, not necessarily the final outcome. `ACCEPTED` should mean the event was durably persisted per the endpoint contract; never return success merely because the request entered memory. `PROCESSED` is the business outcome that may follow later.

### 3.2. Reason code categories

| Category | Example reason codes | Meaning |
| --- | --- | --- |
| Transport | `METHOD_NOT_ALLOWED`, `BODY_TOO_LARGE`, `CONTENT_TYPE_UNSUPPORTED` | Wrong HTTP method, oversized body, or unsupported media type. |
| Source/authentication | `UNKNOWN_SENDER`, `UNKNOWN_KEY_ID`, `SIGNATURE_MISSING`, `SIGNATURE_INVALID`, `TIMESTAMP_OUT_OF_WINDOW` | Sender origin or signature proof could not be verified. |
| Replay/idempotency | `REPLAY_DETECTED`, `DUPLICATE_EVENT`, `IDEMPOTENCY_CONFLICT` | Replayed event, already processed, or same key with differing payload. |
| Schema/policy | `EVENT_TYPE_NOT_ALLOWED`, `SCHEMA_INVALID`, `TENANT_MISMATCH`, `ENDPOINT_DISABLED` | Event violates contract or allowed scope. |
| Business | `RESOURCE_NOT_FOUND`, `STATE_TRANSITION_INVALID`, `AMOUNT_MISMATCH`, `EVENT_NOT_APPLICABLE` | Authentic sender, yet business rules disallow processing. |
| Infrastructure | `INBOX_UNAVAILABLE`, `DATABASE_TIMEOUT`, `DOWNSTREAM_UNAVAILABLE`, `QUEUE_PUBLISH_FAILED` | Technical failure requiring retries or incident response. |
| Configuration | `SECRET_VERSION_MISMATCH`, `KEY_ROTATION_INCOMPLETE`, `CLOCK_SKEW_EXCEEDED` | Receiver/sender configuration or clock synchronization mismatch. |

Reason codes must be detailed enough for operations without leaking fraud-detection rules or sensitive internals to callers. Return a generic error code in the HTTP response while storing detailed reason codes in internal audits.

## 4. When to record audit events

Do not log only successful events. Rejected requests hold security value by exposing probing, replays, or integration bugs. However, avoid logging overly verbose records for every junk request to prevent log flooding.

Critical audit points:

1. **Ingress:** target endpoint, method, whether sender/client is identified, body size, and receipt time.
2. **Authentication:** selected key ID, algorithm, signature outcome, timestamp, and verified sender identity.
3. **Replay/idempotency:** whether event ID exists, whether payload fingerprint matches, and whether the event was deduplicated or conflicted.
4. **Contract validation:** event type/version, schema, tenant, and required fields.
5. **Authorization/policy:** whether the sender is permitted to emit that event type for this endpoint/tenant.
6. **Durable acceptance:** whether inbox/event record committed; transaction or message reference.
7. **Business processing:** before/after states, business decisions, resource references, and side effects.
8. **Delivery response:** HTTP status, latency, response category, and retry guidance if applicable.
9. **Operational recovery:** retries, dead-lettering, manual replays, quarantine, reprocessing, or reconciliation.

Every record needs a reliable server-side timestamp. In distributed systems, record both `occurred_at` (if provided by the event and treated as untrusted metadata until verified) and `received_at`/`recorded_at` generated by the receiver. Never rely solely on sender-supplied timestamps for audit timing.

## 5. Audit event schema

Audit records should be schema-versioned to evolve cleanly over time. Condensed JSON example:

```json
{
  "audit_id": "aud_01JXYZ8K3M",
  "schema_version": 1,
  "recorded_at": "2026-11-18T13:10:22.450Z",
  "service": "billing-webhook-receiver",
  "endpoint_ref": "payment-provider-primary",
  "sender_ref": "provider-acme",
  "event_id": "evt_123",
  "delivery_id": "dlv_456",
  "attempt": 3,
  "event_type": "payment.succeeded",
  "event_version": "2026-04",
  "key_id": "whsec-v3",
  "signature_result": "VALID",
  "timestamp_result": "VALID",
  "payload_fingerprint": "hmac-sha256:8c1f...",
  "outcome": "ACCEPTED",
  "reason_code": "NONE",
  "http_status": 202,
  "latency_ms": 24,
  "correlation_id": "corr_789"
}
```

Fields can be adapted per system:

| Field | Purpose |
| --- | --- |
| `audit_id` | Unique identifier of the audit record. |
| `schema_version` | Audit schema version. |
| `recorded_at` | Timestamp when the receiver recorded the entry. |
| `service` / `endpoint_ref` | Service and webhook endpoint handling the request. |
| `sender_ref` | Verified sender or `UNKNOWN`. |
| `event_id` / `delivery_id` / `attempt` | Links the logical event to each transmission attempt. |
| `event_type` / `event_version` | Classifies the event contract and schema. |
| `key_id` | Key ID used for verification, never the secret. |
| `signature_result` / `timestamp_result` | Outcomes of authentication and freshness checks. |
| `payload_fingerprint` | Safe fingerprint for matching payloads without storing raw bodies. |
| `outcome` / `reason_code` | Standardized outcome and cause. |
| `http_status` / `latency_ms` | Transport response and processing duration. |
| `correlation_id` | Links logs, traces, inbox entries, and downstream processing. |

Not every field is populated at every stage. For instance, a request with an invalid signature may lack a reliable `sender_ref` or `event_type`. Record `UNKNOWN`/null per schema instead of treating unverified claims as identity. A `delivery_id` read from a header is also caller-supplied unless covered by the signature per contract; it can be stored as an unverified `claimed_delivery_id` alongside a server-generated `audit_id`/`attempt_id` for reliable tracing.

### 5.1. Payload fingerprint

If you need to prove two deliveries carried identical content, you can store a digest of the raw body. However, plain hashes can be brute-forced offline if payloads have low entropy or predictable values. For sensitive or predictable payloads, consider an HMAC fingerprint using a dedicated audit key separate from webhook signing secrets.

Compute fingerprints over the exact raw bytes used for signature verification; never parse JSON and re-serialize beforehand because field ordering, whitespace, or encoding can shift. Never store signing secrets, CSRF secrets, or full signatures inside audit records.

## 6. Auditing signatures and timestamps

Webhooks commonly use HMAC or asymmetric signatures so receivers can verify origin and payload integrity. Audits must capture verification outcomes, key IDs, and configured algorithms, never signing secrets.

For HMAC:

1. Read the raw request body once or via a safe framework caching mechanism.
2. Extract timestamp, signature, and key ID headers per the sender's contract.
3. Select the secret from configured registries for that sender/endpoint; never take secrets from the request.
4. Compute the MAC over the agreed message format, typically including timestamp and raw body.
5. Compare using constant-time comparison.
6. Verify the timestamp falls within the allowed freshness window.
7. Only after verification passes should event metadata be trusted for schema/policy validation.

Audits should record `signature_result=VALID/INVALID/MISSING`, `key_id`, configured algorithm, and reason code. Never log the full signature header since it might be reused within a replay window or assist offline attacks depending on design.

### 6.1. Never record unverified data as fact

Before signature verification passes, `event_id`, `event_type`, `tenant_id`, and `sender` inside the body are merely caller-supplied claims. Normalized values may be logged to aid debugging, but must be tagged `unverified` and never treated as authoritative identities. Never let an unverified payload generate an audit entry impersonating another sender.

Even after signature verification passes, payload claims still require schema validation and authorization. A signature proves only that the payload was signed by the corresponding key and was not altered; it does not prove the sender is authorized for arbitrary actions or that the tenant/resource inside the payload is valid.

## 7. Distinguishing REJECTED from FAILED

This distinction is vital in webhook operations:

- **REJECTED:** the receiver intentionally refused the request/event due to a control or contract violation (e.g., invalid signature, stale timestamp, disallowed event type, or tenant mismatch).
- **FAILED:** the receiver intended to process the event yet hit a technical or transient error (e.g., database timeout, queue unavailable, or unresponsive dependency).
- **BUSINESS_REJECTED:** the sender is authentic and the event verified, yet business rules reject the mutation (e.g., payment amount mismatches order, invalid state transition, or closed resource).
- **DUPLICATE:** the event was already accepted/completed previously. This is normally an expected idempotent outcome rather than a security error.

Do not lump everything into `400` or `500`. Proper classification guides sender retry behavior and tells operations who needs to act.

### 7.1. HTTP responses and retries

HTTP responses must align with the sender's retry contract. A common convention:

| Response | Typical meaning | Typical expected sender behavior |
| --- | --- | --- |
| `2xx` | Receiver accepted and persisted the event per contract | Do not retry this delivery. |
| `400` or `422` | Invalid payload/schema or unprocessable request | Usually do not retry identical payload; integration fix needed. |
| `401` or `403` | Invalid signature, sender identity, or permissions | Do not retry infinitely; fix credentials/policies. |
| `409` | Conflict, e.g., idempotency key paired with a different payload | Investigate conflict; do not mint a new event ID to bypass checks. |
| `429` | Rate limit exceeded or receiver requested throttling | Retry per `Retry-After` if supported by sender. |
| `5xx` | Transient error at receiver or downstream dependency | Sender typically retries with exponential backoff and jitter. |

This is a common convention, not a binding rule across all providers. Always inspect the specific sender's retry semantics. Some senders retry on every non-`2xx` status; others distinguish `4xx` from `5xx`. Never return `500` for invalid signatures if that triggers infinite retries; never return `2xx` before durable persistence unless equivalent recovery exists.

### 7.2. Asynchronous acceptance

If the receiver only verifies and writes the event to a durable inbox/queue, returning `202 Accepted` or `200 OK` per contract is appropriate. Workers then handle business logic. If a worker fails, audit `PROCESSING_FAILED`, retry internally, or route to dead-letter/quarantine; do not force the sender to resend once the receiver has confirmed receipt and assumed processing responsibility.

The critical precondition is that inbox and acceptance audit writes must be durable. Returning `2xx` and crashing before persisting the event prevents retries and drops the event.

## 8. Idempotency and auditing duplicates/replays

Senders may redeliver valid events due to timeouts or missed responses. Receivers must separate legitimate duplicate deliveries from suspicious replays.

### 8.1. Legitimate duplicate events

If the same `event_id` and matching payload fingerprint were previously received, the receiver can return a contract-compliant success response without repeating side effects. Record an audit entry such as `DUPLICATE_EVENT` or `DUPLICATE_DELIVERY` linked to the initial processing run.

### 8.2. Idempotency conflicts

If the same `event_id` arrives with a differing payload fingerprint, it is no longer a normal retry. It could stem from a sender bug, reused event IDs, or spoofing. Reject per policy, record `IDEMPOTENCY_CONFLICT`, retain safe evidence, and alert if it recurs.

### 8.3. Replay with the same signature

Signed timestamps bound the usable window; event IDs / inbox unique constraints stop the same event from generating multiple side effects. Both mechanisms reinforce one another:

- Freshness windows reduce reuse of captured old requests over time.
- Idempotency guarantees accepted events never re-execute during the deduplication retention window.

Do not rely solely on timestamps because attackers can replay within the active window. Do not rely solely on event IDs unless bound to the verified sender and payload.

## 9. Java example auditing verification outcomes

Implement a centralized audit service using consistent schemas and reason codes. The example below illustrates outcome recording; HMAC verification and persistence should use your system's cryptographic libraries and repositories.

```java
public enum WebhookOutcome {
    RECEIVED,
    AUTHENTICATED,
    ACCEPTED,
    DUPLICATE,
    REJECTED,
    PROCESSING,
    PROCESSED,
    PROCESSING_FAILED,
    DELIVERY_FAILED,
    QUARANTINED
}

public record WebhookAuditCommand(
    String endpointRef,
    String senderRef,
    String eventId,
    String deliveryId,
    String keyId,
    String eventType,
    WebhookOutcome outcome,
    String reasonCode,
    int httpStatus,
    String payloadFingerprint,
    String correlationId
) {}

@Service
public class WebhookAuditService {
    private final WebhookAuditRepository repository;
    private final Clock clock;

    public WebhookAuditService(
            WebhookAuditRepository repository,
            Clock clock) {
        this.repository = repository;
        this.clock = clock;
    }

    public void record(WebhookAuditCommand command) {
        WebhookAuditRecord record = new WebhookAuditRecord(
            UUID.randomUUID(),
            clock.instant(),
            command.endpointRef(),
            command.senderRef(),
            command.eventId(),
            command.deliveryId(),
            command.keyId(),
            command.eventType(),
            command.outcome(),
            command.reasonCode(),
            command.httpStatus(),
            command.payloadFingerprint(),
            command.correlationId()
        );

        repository.append(record);
    }
}
```

In production, `repository.append` should write to a store with suitable durability and integrity controls. At acceptance, coordinate inbox and audit writes inside the same database transaction if they share a datastore; if using an event stream, consider a transactional outbox so neither accepted events nor audit records are silently lost independently.

### 9.1. Handler example classifying outcomes

```java
@PostMapping("/webhooks/provider")
ResponseEntity<Void> receive(
        @RequestHeader(value = "X-Provider-Signature", required = false) String signature,
        @RequestHeader(value = "X-Provider-Timestamp", required = false) String timestamp,
        @RequestHeader(value = "X-Provider-Key-Id", required = false) String keyId,
        @RequestBody byte[] rawBody,
        HttpServletRequest request) {

    String attemptId = UUID.randomUUID().toString();
    String claimedDeliveryId = request.getHeader("X-Delivery-Id");
    String correlationId = correlationIds.fromTrustedContext(request);

    VerificationResult verification = verifier.verify(
        rawBody, timestamp, signature, keyId);

    if (!verification.valid()) {
        auditService.record(auditFactory.rejected(
            attemptId, claimedDeliveryId, keyId,
            verification.reasonCode(), correlationId));
        return ResponseEntity.status(401).build();
    }

    VerifiedWebhookEvent event = eventParser.parseAndValidate(rawBody);
    InboxResult inboxResult = inboxService.accept(event);

    if (inboxResult.duplicate()) {
        auditService.record(auditFactory.duplicate(
            event, attemptId, claimedDeliveryId,
            verification.keyId(), correlationId));
        return ResponseEntity.ok().build();
    }

    auditService.record(auditFactory.accepted(
        event, attemptId, claimedDeliveryId,
        verification.keyId(), correlationId));
    return ResponseEntity.accepted().build();
}
```

This is illustrative pseudo-code, not a copy-paste production controller. Read raw bytes properly so signatures compute over original bytes; in Spring MVC, `@RequestBody byte[]` works when message converters and body limits are properly configured. Signature/timestamp/key ID headers must still be required inside the verifier per contract; setting `required = false` on parameter bindings lets the handler audit missing-header rejections instead of letting the framework fail before auditing. The parser constructs `VerifiedWebhookEvent` only after signature and schema checks pass. `deliveryId` in this snippet remains an unverified claim until verified per contract; never treat it as a trusted identity or unique audit key. `InboxResult` must rely on unique constraints and transactions to prevent race conditions. Handle parsing, database, and audit persistence failures explicitly so exceptions never accidentally yield `2xx`.

Additionally, do not hardcode `401` or `403` across all providers; follow agreed status codes and retry semantics. Some providers treat `401` as a configuration error and halt deliveries, while others retry. Detailed reason codes remain internal.

## 10. Audit integrity and storage

Audit logs serve as forensic evidence during incident response and must be protected against unauthorized alteration or deletion.

Measures:

- Write append-only or use datastores supporting immutable/WORM retention where required.
- Separate write privileges from read and administrative privileges; services generally must not be permitted to delete their own history.
- Use transactions/outboxes to prevent committing business events without audits.
- Attach server-side timestamps, unique event IDs, and sequences/versions when missing-record detection is required.
- Synchronize system clocks with trusted sources and monitor clock drift.
- Encrypt data at rest and in transit; apply role-based access controls for investigators and operators.
- Audit all log access, exports, retention changes, and manual reprocessing actions.
- Back up logs and test restoration per policy.
- Enforce clear retention policies; avoid indefinite retention without business or legal justification.

For strong tamper-evidence, use hash chaining or batch signatures/MACs where each record/batch chains the previous digest; however, key management, checkpoints, and independent verification procedures are necessary. Hash chaining alone does not defend against an attacker with full write access to both log data and checkpoints.

## 11. Protecting sensitive data in audits

Webhook payloads often contain emails, addresses, order details, transaction IDs, or payment data. Writing entire bodies to logs increases leakage risk and widens blast radius if log stores are compromised.

Apply these practices:

- Store only tracing metadata: event ID, event type, sender, resource references, and processing outcomes.
- Never store raw signatures, shared secrets, API keys, bearer tokens, cookies, or private keys.
- Never log full card numbers, CVVs, passwords, OTPs, refresh tokens, or authentication credentials.
- Mask/pseudonymize emails, phone numbers, and account references when direct identifiers are unnecessary.
- Use HMAC payload fingerprints for content comparison, keeping the fingerprint HMAC key distinct from webhook signing keys.
- If payloads must be kept for reprocessing, store them in an encrypted inbox/object store with strict access controls and dedicated retention; audit logs hold only reference IDs.
- Keep payloads out of exception messages, tracing spans, and unprotected dead-letter dashboards.

Never place raw payloads in metric labels or alert titles. Detailed audit data belongs in access-controlled stores; metrics should use dimensions with bounded cardinality and low sensitivity.

## 12. Auditing retries, dead-letters, and manual replays

Retries can occur at the sender, receiver, or internal workers. Every retry must stay linked to the original event and record who initiated it, why, and the result.

Operational events to audit:

- `RETRY_SCHEDULED`: retry scheduled, with attempt number and target time.
- `RETRY_STARTED`: attempt began.
- `RETRY_SUCCEEDED` / `RETRY_FAILED`: attempt result.
- `DEAD_LETTERED`: event moved to dead-letter after retry exhaustion or unrecoverable error.
- `QUARANTINED`: event held for review.
- `MANUAL_REPLAY_REQUESTED`: operator requested replay, with actor, ticket/reason, and scope.
- `MANUAL_REPLAY_COMPLETED` / `MANUAL_REPLAY_REJECTED`: replay outcome.
- `RECONCILIATION_COMPLETED`: event reconciled against business state.

Manual replays can cause financial side effects or duplicate notifications. Restrict replays to specially authorized operators; require documenting reason, event ID, payload fingerprint, environment, and an approver when dual control applies. Replays must pass through the same schema, authorization, and idempotency checks as regular traffic. Never edit audit records directly to "clean up" state.

## 13. Monitoring and anomaly detection from audits

Audit events feed security monitoring. Metrics and alerts may include:

- Invalid/missing signature rates by sender, endpoint, and key ID.
- Out-of-window timestamp rates or sudden increases in clock skew.
- Counts of `UNKNOWN_KEY_ID`, key rotation mismatches, or unknown senders.
- Counts of duplicate events, detected replays, and idempotency conflicts.
- Rates of accepted, rejected, quarantined, and processing-failed events.
- Counts of `4xx`, `5xx`, timeouts, and delivery retries per sender/endpoint.
- Latency from `received_at` to `processed_at`.
- Counts of events lingering in inbox/dead-letter queues.
- Counts of manual replays and unusual audit access/export activity.

Examples:

| Signal | Potential investigation |
| --- | --- |
| Sudden spike in invalid signatures after secret rotation | Are sender and receiver aligned on secret version, or are forged requests arriving? |
| Persistent unknown key IDs | Is the sender using an unregistered new key or is an attacker probing key IDs? |
| High duplicate event rate | Is the sender retrying due to response timeouts, slow receiver responses, or replays? |
| `ACCEPTED` rises while `PROCESSED` drops | Are workers, queues, or downstream dependencies failing; is inbox backlog growing? |
| `BUSINESS_REJECTED` spikes | Is the sender emitting stale state events or did a contract change? |
| Abnormal manual replay volume | Is there an active incident, broken operational runbook, or operator privilege abuse? |

Do not declare an attack from a single metric alone. Correlate sender identity, event type, delivery attempts, reason codes, deployment schedules, and dependency health to separate integration bugs from malicious activity.

## 14. Testing event auditing

Tests must verify both audit records and side effects. Checking only for a `401` response does not prove the audit logged the correct reason code or avoided leaking secrets.

| Scenario | Expected audit | Expected side effect |
| --- | --- | --- |
| Valid signature, new event | `AUTHENTICATED`, then `ACCEPTED` | Inbox committed exactly once. |
| Missing/invalid signature | `REJECTED` with `SIGNATURE_MISSING/INVALID` | No inbox record or business change created. |
| Stale timestamp | `REJECTED` with `TIMESTAMP_OUT_OF_WINDOW` | Event not processed. |
| Unknown key ID | `REJECTED` with `UNKNOWN_KEY_ID` | Does not dynamically fetch secrets or accept tokens. |
| Invalid payload schema | `REJECTED` with `SCHEMA_INVALID` after origin check | No business side effects created. |
| Duplicate event, same payload | `DUPLICATE` linked to prior event | No repeated side effects. |
| Duplicate event ID, different payload | `REJECTED` with `IDEMPOTENCY_CONFLICT` | Original event not overwritten. |
| Inbox/database temporary outage | `DELIVERY_FAILED` or `FAILED` with technical reason | Success not returned without durable receipt. |
| Downstream worker failure | `PROCESSING_FAILED` | Event retained for retry/quarantine. |
| Business-invalid event | `BUSINESS_REJECTED` with reason code | No invalid state transition performed. |
| Audit store unavailable | Fails/queues per defined policy | Critical audit records not silently dropped. |
| Manual replay | Records actor, reason, approval, and outcome | Idempotency prevents duplicate side effects. |
| Payload contains secret/PII | Audit holds only safe metadata/fingerprints | No sensitive data in logs/traces. |

### 14.1. Testing inbox and audit consistency

If inbox and audit share a database, test that transactions commit or roll back atomically. If audits flow via an event stream, test the transactional outbox and consumer duplicate tolerance. Simulate process crashes after signature verification, after inbox write, after audit write, and before returning the response. After recovery, event state must be determinable without duplicate side effects.

### 14.2. Testing for log data leakage

Create payload fixtures containing synthetic secret markers like `TEST_SECRET_123`, fake emails, and fake account numbers. Send valid requests, invalid signatures, schema errors, and downstream exceptions; then search application logs, audit stores, traces, and dead-letter views for the markers. Secret markers must never appear intact anywhere disallowed.

## 15. Webhook/callback auditing checklist

- [ ] Versioned audit schema and stable outcome/reason code taxonomy defined.
- [ ] Event ID, delivery ID, attempt ID, and processing ID kept distinct.
- [ ] Ingress, authentication, replay, schema, authorization, durable acceptance, and business processing are logged.
- [ ] Unverified payload fields are tagged untrusted and never used as authoritative identities.
- [ ] Audits record key IDs and signature outcomes without secrets or full signatures.
- [ ] Server-side timestamps recorded; event time, received time, and processed time distinguished.
- [ ] `REJECTED`, `FAILED`, `BUSINESS_REJECTED`, and `DUPLICATE` clearly separated.
- [ ] HTTP responses and retry semantics match the sender's contract.
- [ ] Inbox/idempotency uses unique constraints or atomic mechanisms to block race conditions.
- [ ] Acceptance acknowledged only after durable persistence.
- [ ] Audit store enforces access controls, integrity protection, retention, and backups.
- [ ] Payload fingerprints avoid data leakage; fingerprint HMAC key is separate from webhook secrets.
- [ ] Retries, dead-letters, quarantine, and manual replays have dedicated audits.
- [ ] Dashboards monitor signature failures, replays, duplicates, backlogs, and processing latency.
- [ ] Tests cover crashes/retries, side effects, transaction consistency, and log leakage.

Webhook auditing must accurately reflect every stage from request arrival, origin verification, and event acceptance through business processing. When outcomes and reason codes are standardized, events/deliveries/processing are distinctly identified, audits are durably persisted, and sensitive data is minimized, development teams can troubleshoot integration issues, detect replays, and prove executed actions without turning logs into a new leakage vector.
