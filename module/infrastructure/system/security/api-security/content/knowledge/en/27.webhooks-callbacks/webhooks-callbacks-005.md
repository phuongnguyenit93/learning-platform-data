# Idempotency for Redelivered Events

## 1. Why do webhooks require idempotency?

A webhook provider sends an HTTP request to your application's endpoint when an event occurs, such as a successful payment, a shipped order, or a subscription change. Networks can drop connections, responses can get lost, servers can time out after finishing work, or the provider might fail to receive a `2xx` status code. In such cases, the provider typically retries delivering the same event.

Consequently, webhook delivery generally follows **at-least-once** semantics: an event may be delivered one or more times until the provider receives an acknowledgement or exhausts its retry policy. The application must anticipate duplicate deliveries and guarantee that the same event never produces duplicate business side effects.

For example, a provider sends a `payment.succeeded` event for payment `pay-123`. The application records the payment, yet the `200` response is lost in transit. The provider retries the event. If the handler credits a balance or creates a shipment on every received request, the customer could be credited twice or receive duplicate shipping orders.

**Idempotency** is the property where repeatedly processing the same logical operation changes the final outcome no more than once. For webhooks, this is typically implemented using a stable event identity, durable persistence of receipt/processing state, and protection of side effects within the same transaction boundary or an equivalent coordination mechanism.

Never assume webhooks arrive only once, arrive in order, or only retry when the handler has not run. The server may have already succeeded while the response was lost; that is a classic duplicate delivery scenario.

## 2. Distinguishing delivery attempt, event, and business operation

Three concepts must be kept distinct:

| Concept | Meaning | Example |
|---|---|---|
| Event | A logical event emitted by the provider. | `evt_789` representing a completed payment. |
| Delivery attempt | A single HTTP transmission attempt by the provider. | First attempt times out; second attempt receives `200`. |
| Business operation | The business effect executed by the application when handling the event. | Marking an invoice paid and issuing a fulfillment command. |

One event can have multiple delivery attempts, yet should trigger only one corresponding business operation. Conversely, two events with different IDs may describe two separate, valid occurrences even if their payloads look identical.

Do not use a hash of the entire payload as the default idempotency key. Two valid events can share identical payloads—such as two status updates or two transactions for the same amount. Deduplicating by payload hash could cause the application to drop a legitimate event. Always use a provider-issued event ID or a stable logical key defined in the contract.

## 3. Choosing a stable, scoped idempotency key

Prefer provider-supplied event identifiers such as `event_id`, `delivery_id`, or an equivalent ID. The key should be scoped to the provider/account/endpoint to avoid collisions across sources.

A deduplication key might look like:

```text
provider_id + provider_account_id + event_id
```

If the same provider has multiple environments, tenants, or endpoint subscriptions, decide the scope according to provider semantics. Do not include a delivery attempt ID in the deduplication key if each retry receives a new attempt ID; doing so would make every retry look like a brand-new event.

| Key source | Assessment |
|---|---|
| Stable Event ID from provider | Preferred choice when the contract guarantees the ID does not change across retries. |
| Business object ID + event type + version | Useful when the provider lacks an event ID, provided valid distinct transitions on the same object remain distinguishable. |
| Client-generated key inside signed event | Viable if the provider contract clearly defines uniqueness and retry semantics. |
| Timestamp + payload hash | Avoid using alone; timestamps may change, and identical payloads can represent two distinct valid events. |
| Delivery attempt ID | Unsuitable for event identification if each retry generates a new ID. |

If the provider does not supply a stable ID, define a business key grounded in clear data semantics, such as `provider + payment_id + transition_version`. Coordinate with the provider to understand whether events can be replayed, modified, or emitted multiple times for the same object.

## 4. Verifying the signature before trusting the event

Idempotency does not replace authentication. An attacker could send fabricated requests with previously seen or newly invented event IDs. The handler must authenticate the event origin before storing or processing it.

A typical webhook workflow:

1. Receive raw HTTP body and signature headers.
2. Verify the signature according to the provider's exact algorithm, secret/public key, timestamp, and format.
3. Check the timestamp/replay window accounting for allowed clock skew.
4. Parse the envelope and validate required fields, provider account, event ID, and event type.
5. Verify that the event belongs to the integration/tenant served by this endpoint.
6. Durably record the event using the idempotency key.
7. Return `2xx` only after the event is durably persisted or synchronously processed per design.

With HMAC signatures, the signature must typically be computed over the exact raw bytes and timestamp/headers specified by the provider's contract. Never parse JSON and re-serialize it before verification if the provider signs raw bodies; changing whitespace, field order, or encoding breaks the signature. Use constant-time comparison when implementing verification yourself, or prefer vetted official SDKs.

Timestamp signatures bound how long old requests can be replayed, yet they do not replace event deduplication. A valid delivery can be retried later by the provider with a fresh timestamp and signature while carrying the same event ID. Thus, both replay-window validation and durable idempotency records are required.

Never log webhook secrets, full signatures, or sensitive raw payloads. Support secret/key rotation per the provider contract, allowing both old and new keys within a bounded transition window.

## 5. Persisting received events with a unique constraint

Deduplication must execute atomically in a shared datastore accessible to all instances. An in-memory map or local cache is insufficient: two instances can receive the same event concurrently, and a restart wipes state.

Example inbox table in PostgreSQL:

```sql
CREATE TABLE webhook_inbox (
    id                  BIGSERIAL PRIMARY KEY,
    provider_id         VARCHAR(80) NOT NULL,
    provider_account_id VARCHAR(120) NOT NULL,
    event_id            VARCHAR(200) NOT NULL,
    event_type          VARCHAR(120) NOT NULL,
    payload             JSONB NOT NULL,
    payload_sha256      CHAR(64) NOT NULL,
    status              VARCHAR(20) NOT NULL,
    received_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    processed_at        TIMESTAMPTZ,
    attempts            INTEGER NOT NULL DEFAULT 0,
    last_error_code     VARCHAR(80),
    CONSTRAINT uq_webhook_event
        UNIQUE (provider_id, provider_account_id, event_id)
);
```

A unique constraint is the decisive defense against race conditions. Never perform a `SELECT` to check if an event exists followed by a separate `INSERT`; two concurrent requests can both observe "not found" and both run processing. Use a unique index/constraint and an atomic insert.

Example insert that avoids failing the transaction on duplicates:

```sql
INSERT INTO webhook_inbox (
    provider_id,
    provider_account_id,
    event_id,
    event_type,
    payload,
    payload_sha256,
    status
)
VALUES (
    :provider_id,
    :provider_account_id,
    :event_id,
    :event_type,
    CAST(:payload AS jsonb),
    :payload_sha256,
    'RECEIVED'
)
ON CONFLICT (provider_id, provider_account_id, event_id)
DO NOTHING
RETURNING id;
```

If the insert returns a row, a new event has been recorded. If no row is returned, the key already exists and this is a duplicate under the chosen scope. Read the existing record to inspect its status and payload fingerprint.

If the same event ID arrives with a different payload hash, do not silently treat it as a normal duplicate. It may indicate a provider bug, misconfigured key scope, event ID reuse, or spoofing attempt. Raise a security/operational alert, preserve safe evidence, and handle per contract. Never put sensitive raw payloads into alerts.

## 6. Two processing strategies: synchronous vs. asynchronous inbox

### Synchronous processing in a single transaction

Suitable when the work is short, affects only the same database, and finishes within a reasonable request timeout.

1. Verify the signature.
2. Start a database transaction.
3. Insert the event ID into the inbox table with a unique constraint.
4. If an already-completed duplicate is encountered, return success without repeating side effects.
5. If new, update domain state and mark the event processed in the same transaction.
6. Commit; return `2xx` only after commit.

If the transaction rolls back, both the inbox row and domain changes roll back, allowing the provider to retry. If the transaction commits yet the response is lost, the subsequent retry hits the unique constraint and avoids repeating side effects.

### Receiving events for asynchronous processing

Suitable when calling external services, processing files, sending emails, or running long tasks. The HTTP handler only verifies and persists the event into a durable inbox; a worker processes it afterward.

1. Verify signature and envelope.
2. Insert the inbox row and required metadata within a transaction.
3. On successful new insert, commit.
4. After commit, return `2xx` to the provider.
5. A worker claims unprocessed events, executes business operations idempotently, and updates status.
6. Transient errors are retried internally; unrecoverable errors move to dead-letter/manual review.

Never return `2xx` before the event is durably stored. If the process crashes after returning `2xx` but before persisting the event, the provider will stop retrying and the event will be lost. To signal workers reliably, use a transactional outbox or enqueue within the same transaction as the inbox row.

## 7. Processing states and concurrency

An event may transition through states such as:

```text
RECEIVED -> PROCESSING -> PROCESSED
                    \-> RETRY_WAIT -> PROCESSING
                    \-> DEAD_LETTER
```

Meanings:

- `RECEIVED`: event is verified and durably persisted.
- `PROCESSING`: a worker has claimed the event with a lease/lock to prevent concurrent processing by another worker.
- `RETRY_WAIT`: transient error encountered; waiting for next retry time.
- `PROCESSED`: business operation committed successfully.
- `DEAD_LETTER`: retries exhausted or non-retryable error encountered; requires alerting/reconciliation.

With multiple workers, claim events using row locks (`SELECT ... FOR UPDATE SKIP LOCKED`), atomic status transitions, or queue visibility timeouts. Enforce a lease timeout to recover if a worker crashes mid-flight. A worker must transition to `PROCESSED` only after business state and any related outbox records have committed.

If a worker crashes after triggering an external side effect but before writing `PROCESSED`, the event may be claimed again. Consequently, a status lock alone does not guarantee idempotency; domain operations or downstream calls still need idempotency keys or unique constraints.

## 8. Protecting business side effects

Recording an event ID in the inbox only prevents the same event from being ingested multiple times under that key. It does not guarantee every side effect runs once, especially across multiple systems.

### Database updates

If domain updates reside in the same database transaction as the inbox state, commit both together. You can also store `source_event_id` with a unique constraint on the business operation table as an additional domain-level safeguard.

### Sending emails, generating invoices, or publishing messages

Database transactions cannot span SMTP, external HTTP APIs, or external queues under standard ACID semantics. Use the transactional outbox pattern:

1. In the event-processing transaction, update domain state and insert an outbox record with a unique operation ID.
2. Commit the transaction.
3. A dispatcher reads the outbox and delivers to the external system.
4. Mark sent or retry on failure.
5. The consumer/downstream system also deduplicates by operation ID.

An outbox dispatcher can send the same message multiple times if it crashes after downstream receipt but before marking `SENT`. Consumers must be idempotent or support idempotency keys. An outbox guarantees no intent to send is lost once the domain transaction commits; it does not magically deliver across systems exactly once.

### Calling payment or partner APIs

If the downstream API supports `Idempotency-Key`, supply a deterministic key tied to the business operation, such as `refund:{internal_refund_id}`. Never generate a new key on each retry. Persist the mapping between event ID, internal operation ID, and downstream idempotency key for investigation.

If a downstream API lacks idempotency support, design status reconciliation/querying before retrying any side-effecting call. Never assume a timeout means the downstream system did not execute the request.

## 9. Event ordering and late-arriving events

Idempotency handles duplicates; it does not guarantee in-order processing. A provider may emit `subscription.updated` before `subscription.created`, or an older event may arrive after a newer one due to retries and network delays.

When ordering matters:

- Use sequence numbers, object versions, or event timestamps with provider-confirmed semantics.
- Store the aggregate's current version and apply an event only if its version is newer per contract.
- If a gap is detected, fetch current state from the provider via an authenticated API or place the event into a holding queue.
- Never rely solely on timestamps if clock/provider semantics do not guarantee ordering.
- Handle late events via domain rules; older states must never overwrite newer states.

For example, an order at version 12 is already `SHIPPED`. A late version 10 event arrives reporting `PAID`. Do not regress the order back to an earlier state; validate allowed state transitions and versions.

If the provider sends full current state snapshots rather than deltas, you can update to the latest state after verifying versions. The contract must clearly define whether events represent deltas, snapshots, or thin notifications so consumers apply the proper semantics.

## 10. Provider retries and acknowledgements

Providers typically retry on timeouts, network failures, or configured response status codes. Policies differ across providers; read the contract rather than assuming all providers retry on the exact same status codes.

Guidelines:

- Return `2xx` after synchronous processing succeeds or the event is durably persisted to the inbox.
- Return `5xx`/timeout when the event cannot be persisted and you want the provider to retry per contract.
- For already-persisted duplicate events, typically return `2xx` to stop retries without repeating side effects.
- Never return `2xx` merely because the request reached the controller before committing a durable record.
- Keep webhook endpoint timeouts short; offload long-running work to background workers.
- Record delivery attempts and provider request IDs for debugging, but never substitute attempt IDs for event IDs.

Provider retries commonly use exponential backoff, often with jitter and total time/attempt caps. Internal consumers also need backoff, jitter, retry budgets, and circuit breakers to prevent retry storms. Do not retry validation or invalid-signature errors as transient failures; respond appropriately per contract and raise security alerts when needed.

## 11. Retention of idempotency records

Do not purge deduplication records too early. If a provider retries events for up to 7 days while the application purges event IDs after 24 hours, a late retry could execute side effects a second time.

Retention must exceed:

- The provider's maximum retry duration.
- Any window during which the provider permits manual replays/redeliveries.
- Internal processing delays and outage recovery durations.
- Periods required for auditing, reconciliation, or regulatory compliance.

For financial workflows, business operation IDs may need much longer retention than inbox payloads. You can purge sensitive payloads per data retention policies while retaining a tombstone containing provider/account/event ID, outcome, and processing timestamp to sustain deduplication. Protect the inbox table as sensitive data: restrict read privileges, encrypt where needed, and avoid logging full payloads.

## 12. Spring Boot implementation example

The controller example below illustrates the processing order. Signature verification should use SDKs/logic matching the provider's contract; `rawBody` must be the exact received bytes if signatures are computed over the raw body.

```java
@RestController
@RequestMapping("/webhooks/provider-a")
public class ProviderWebhookController {
    private final ProviderSignatureVerifier signatureVerifier;
    private final WebhookInboxService inboxService;

    public ProviderWebhookController(
            ProviderSignatureVerifier signatureVerifier,
            WebhookInboxService inboxService) {
        this.signatureVerifier = signatureVerifier;
        this.inboxService = inboxService;
    }

    @PostMapping
    public ResponseEntity<Void> receive(
            @RequestBody byte[] rawBody,
            @RequestHeader("Provider-Signature") String signature) {

        VerifiedWebhook event = signatureVerifier.verify(rawBody, signature);
        InboxResult result = inboxService.storeIfNew(event);

        // NEW: durably persisted for worker processing.
        // DUPLICATE: event already recorded; do not repeat side effects.
        return ResponseEntity.ok().build();
    }
}
```

Transactional inbox service:

```java
@Service
public class WebhookInboxService {
    private final JdbcTemplate jdbc;

    public WebhookInboxService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public InboxResult storeIfNew(VerifiedWebhook event) {
        int inserted = jdbc.update("""
            INSERT INTO webhook_inbox (
                provider_id, provider_account_id, event_id,
                event_type, payload, payload_sha256, status
            ) VALUES (?, ?, ?, ?, CAST(? AS jsonb), ?, 'RECEIVED')
            ON CONFLICT (provider_id, provider_account_id, event_id)
            DO NOTHING
            """,
            event.providerId(),
            event.accountId(),
            event.eventId(),
            event.eventType(),
            event.rawJson(),
            event.payloadSha256()
        );

        if (inserted == 1) {
            return InboxResult.NEW;
        }

        // Production: read existing fingerprint/status to detect
        // same event ID with differing payload; do not reprocess duplicate.
        return InboxResult.DUPLICATE;
    }
}
```

This is a condensed example for PostgreSQL/JDBC. Construct `VerifiedWebhook` only after verifying signature, timestamp, event schema, and provider/account binding. Never trust self-declared `providerId`/`accountId` fields in the payload unless bound to the authenticated endpoint/credentials. If the insert transaction fails, let exceptions prevent returning `2xx` so the provider can retry.

In production, `storeIfNew` should return distinct states distinguishing `NEW`, `DUPLICATE_SAME_PAYLOAD`, and `DUPLICATE_DIFFERENT_PAYLOAD`. Workers should claim rows atomically, update domain state and outbox records inside a transaction, and then mark `PROCESSED`. Never make HTTP calls or send emails directly inside long-running database transactions.

## 13. Common anti-patterns

| Anti-pattern | Risk | Mitigation |
|---|---|---|
| Assuming provider delivers once | Duplicates cause repeated side effects. | Design for at-least-once delivery and durable deduplication. |
| Deduplicating by payload hash | Two valid events with identical payloads get collapsed. | Use stable event IDs scoped by provider/account. |
| Using delivery attempt ID | Each retry has a new ID so duplicates go undetected. | Use logical event ID per contract. |
| Non-atomic SELECT then INSERT | Concurrent requests both process the event. | Unique constraints and atomic inserts. |
| Storing event IDs in local memory/cache | Restarts or multiple instances lose deduplication state. | Durable shared datastore with sufficient retention. |
| Returning 2xx before durable persistence | Process crash permanently drops events. | Commit inbox/outbox prior to acknowledgement. |
| Marking processed only after HTTP call | Crash after side effect causes repeat calls. | Downstream idempotency keys, outbox, and reconciliation. |
| Trusting event ID without verifying signature | Attacker spoofs events or poisons deduplication keys. | Verify signature/timestamp before accepting events. |
| Treating timestamp replay window as dedupe | Valid retries with fresh timestamps still re-run. | Separate replay protection from event idempotency. |
| Purging dedupe records too early | Late retries re-execute business logic. | Align retention with provider retry/replay windows and audit needs. |
| Handling all failures with infinite retries | Retry storms, queue backlogs, and duplicate side effects. | Classify errors, enforce retry budgets, backoff, and DLQs. |
| Assuming events arrive in order | Older events overwrite newer states. | Enforce versions/sequences and domain transition checks. |

## 14. Testing idempotency and redelivery

Tests must verify both persisted state and downstream side effects. Checking only for a `200` response does not prove an event ran only once.

| Test case | Action | Expected result |
|---|---|---|
| First-time event | Send new event ID with valid signature. | Single inbox record created; event processed through workflow. |
| Sequential duplicate | Resend same provider/account/event ID and payload. | Acknowledgement returned; no duplicate domain updates or side effects. |
| Concurrent duplicate | Send same event across multiple concurrent requests/instances. | Unique constraint creates one record; single logical processing path. |
| Lost response | Handler commits, but client/provider misses response and resends. | Retry detected as duplicate and not reprocessed. |
| Crash before commit | Kill process prior to transaction commit. | No partial state; subsequent provider retry succeeds cleanly. |
| Crash after commit before response | Kill process after commit. | Retry deduplicated; event not lost and side effects not repeated. |
| Crash after downstream success | Downstream executes operation, worker crashes before marking processed. | Retry uses same downstream idempotency key or reconciliation to avoid duplication. |
| Same ID, different payload | Send same event ID with altered payload. | Not silently processed; alert/incident record created. |
| Invalid signature | Alter body/header or use wrong secret. | Rejected before creating any inbox record. |
| Stale signature timestamp | Send signed request outside replay window. | Rejected per policy; no side effects. |
| Out-of-order event | Send older version after newer version. | Domain state does not illegally regress. |
| Retention boundary | Resend event near/at retention limit. | Deduplication still works per defined policy. |
| Poison event | Valid event whose business data fails processing. | Bounded retries then DLQ/manual review; does not block entire queue. |
| Provider/account collision | Two accounts emit identical event ID. | Scoped composite key distinguishes both events properly. |

Assert exact counts of sent emails, created invoices, payment/refund calls, published messages, updated rows, and recorded audit events. Run multi-threaded/multi-instance tests to expose race conditions, and simulate crashes after commit and before acknowledgement.

## 15. Monitoring and incident handling

Track these metrics and audit fields:

- Counts of new events, duplicates, duplicate payload mismatches, and signature-rejected events.
- Delivery attempt rates by provider/account/event type.
- Inbox backlog, oldest event age, processing latency, and retry counts.
- Worker lease timeouts, lock contention, dead-letter counts, and queue lag.
- Downstream idempotency conflicts, timeouts, duplicate operations, and reconciliation mismatches.
- Out-of-order events, version gaps, and stale events.
- Signature key updates, secret rotations, and verification errors.

Logs should include verified provider/account IDs, event ID, event type, status, attempt/correlation ID, received/processed timestamps, and normalized error codes. Never log webhook secrets, access tokens, full signatures, or sensitive payloads. Store payload fingerprints to detect same-ID content mismatches.

When duplicates spike abnormally, inspect provider retry policies, endpoint latency, response delivery, network errors, and transaction failures. If duplicate business processing is discovered, pause affected consumers/side effects if needed, identify impacted business operations, reconcile with providers/downstream systems, and remediate via an audited process. Never delete inbox records to "force a re-run" without evaluating the impact; use controlled replay with explicit operation IDs and statuses.

## 16. Webhook idempotency implementation checklist

- [ ] Provider contract guarantees stable event IDs across redeliveries?
- [ ] Deduplication key uses proper provider/account/endpoint scoping and excludes attempt IDs?
- [ ] Signature, timestamp, and provider identity are verified before trusting payloads?
- [ ] Replay-window protection is kept distinct from event deduplication?
- [ ] Inbox is durably persisted in a shared datastore with a unique constraint?
- [ ] Inserts/deduplication execute atomically to prevent concurrent duplicates?
- [ ] Events are acknowledged only after durable commit or completed synchronous processing?
- [ ] Workers track states, leases/claims, and recover from process crashes?
- [ ] Domain updates and inbox status commit consistently?
- [ ] External side effects use outbox and downstream idempotency/reconciliation?
- [ ] Event ordering/versioning and late arrivals follow domain rules?
- [ ] Retention exceeds retry/replay windows and satisfies audit requirements?
- [ ] Retry budgets, backoff/jitter, dead-letter handling, and manual replay procedures exist?
- [ ] Tests cover sequential/concurrent duplicates, crash windows, signature failures, and side-effect counts?
- [ ] Metrics, alerts, and runbooks cover duplicate spikes, backlogs, mismatches, and reconciliation?

Webhooks must be engineered under the assumption that events can be redelivered. Stable event IDs, signature verification, unique constraints, durable inboxes, transactions, and idempotent downstream operations ensure an event produces the intended business effect once despite multiple delivery attempts. Outboxes, bounded retries, ordering checks, and reconciliation complete end-to-end reliability; never claim exactly-once processing merely because a handler stores event IDs.
