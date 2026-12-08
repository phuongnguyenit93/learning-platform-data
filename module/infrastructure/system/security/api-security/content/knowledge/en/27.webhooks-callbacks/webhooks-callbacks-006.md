# Queues and Retries Must Not Bypass Verification

Webhooks are commonly delivered over HTTP to a public endpoint, after which the system pushes the event into a queue for asynchronous processing. Queues improve response times, absorb load spikes, and enable retries when dependencies fail temporarily. However, moving a webhook from HTTP into a queue does not make the data trustworthy. If signatures are checked only on one code path, if a worker blindly trusts a self-declared `verified` field on a message, or if retry/DLQ handlers can invoke domain handlers directly, an attacker can bypass initial verification.

The core principle is that **every path reaching a business side effect must carry valid verification evidence bound to the exact payload and sender origin**. Verification may occur before enqueuing or inside the worker, depending on the architecture. Yet queues, retries, dead-letter queues, and redrive operations must never introduce a less-controlled execution path.

In API security, a webhook is a trust boundary: requests arrive from external systems and may be duplicated, out of order, delayed, or forged. A queue is a subsequent trust boundary: messages are stored, forwarded, retried, and potentially replayed by operators. Both boundaries must be designed alongside workflow state and idempotency.

## 1. Understanding the webhook flow and verification points

A typical flow:

~~~mermaid
flowchart TD
    P[Provider sends webhook] --> I[Public webhook ingress]
    I --> L[Limit size and validate headers]
    L --> V[Verify signature and timestamp]
    V -->|Valid| E[Create trusted event envelope]
    V -->|Invalid| R[Reject and audit]
    E --> Q[Durable queue]
    Q --> W[Worker authenticates message source]
    W --> S[Validate envelope and schema]
    S --> D[Deduplicate and check event state]
    D --> H[Apply business transition]
    H --> A[Audit and acknowledge]
    Q --> X[Retry policy]
    X --> Q
    X --> DLQ[Dead-letter queue]
~~~

The flow above shows one option: the ingress verifies signatures before enqueuing. Another architecture may enqueue raw webhooks first and have workers verify before any business logic runs. Both can be safe if trust boundaries are explicitly defined and no side effects happen prior to verification.

### 1.1. Components have distinct responsibilities

| Component | Primary responsibility | Must never assume |
|---|---|---|
| Webhook ingress | Rate/size-limit requests, verify origin/signature, identify provider and endpoint | A request hitting the right URL definitely came from the provider |
| Queue producer | Create message envelopes with clear provenance and metadata | Any unverified payload can be enqueued into a trusted stream |
| Message broker | Protect storage, publish/consume permissions, delivery, and retries | Messages in the queue are always intact or business-valid |
| Worker | Authenticate message source, verify envelope, payload, event state, and execution rights | A message with a `verified` field has actually been verified |
| Retry handler | Retry transient errors per policy and idempotency rules | Prior attempts already verified so state checks can be skipped |
| DLQ/redrive | Quarantine failed messages and replay under strict controls | Operators may edit payloads and replay arbitrarily |

### 1.2. Distinguishing webhook signature verification from internal message authentication

Webhook signatures prove that a payload was created by the holder of the provider's secret/private key under the agreed mechanism. Once ingress verifies this, the system can build an attested internal message. Nevertheless, the worker must still authenticate that the message originated from a trusted producer, verify integrity, and confirm the envelope matches the right provider, endpoint, tenant, and event type.

Two steps guard two distinct trust boundaries:

- **Provider → ingress:** verify signature, timestamp, key, and original content.
- **Ingress → broker → worker:** verify workload identity, broker permissions, integrity, and internal message provenance.

Never use verification at the first boundary as an excuse to skip controls at the second boundary.

## 2. Choosing when to verify: before the queue vs. inside the worker

Two patterns are common. The choice depends on verification cost, load, ability to retain raw bodies, and provider response timeouts.

### 2.1. Verify at ingress then enqueue trusted events

In this pattern, the webhook-receiving endpoint reads the raw body, verifies signature and timestamp, identifies the provider/account, and then creates an internal message.

Advantages:

- Invalid signatures are dropped before consuming queue and worker capacity.
- The broker receives only events that passed origin checks at ingress.
- Providers receive a fast HTTP response right after durable persistence.
- Workers can focus on schema checks, deduplication, and business processing.

Requirements:

- Ingress must verify signatures over exact raw bytes per the provider contract.
- The queue producer must use a trusted service identity permitted to publish only to the designated topic.
- Envelopes must bind the payload hash, provider/account, event ID, and verification metadata.
- Workers must authenticate the producer/message and validate the envelope prior to side effects.
- Clients and unrelated services must never be permitted to publish directly to trusted topics.

Never store and blindly trust a standalone boolean `verified` flag. Evidence must be bound to an immutable payload, provider, key context, timestamp, and policy version used during verification.

### 2.2. Enqueue raw events then verify inside workers

Some systems want immediate webhook responses or must run expensive verification inside workers. Here, ingress can enqueue the raw request into a dedicated queue reserved for untrusted input.

Mandatory requirements:

- This queue must be classified as untrusted input.
- Workers must verify signature and timestamp before invoking any domain handler.
- No consumer, retry hook, or side channel may invoke business logic directly from the raw queue.
- Raw bodies and signature headers must remain unaltered per provider requirements.
- Messages require size and retention limits.
- Queues and workers must be protected against forged or tampered messages.
- Only after verification succeeds should the event transition to a trusted event or verified state.

This model reduces synchronous load on ingress, yet requires care regarding timestamp freshness. Webhook timestamps must be evaluated against original receipt time, not treated as fresh requests when a worker retries minutes later. Workers must rely on a reliably recorded `received-at` timestamp and an initial verification window policy.

### 2.3. Never mix the two patterns arbitrarily

Do not push raw payloads onto a trusted topic hoping workers remember to check a flag. Likewise, do not enqueue verified events while letting an internal endpoint ingest unverified messages lacking provenance. Clearly separate topics, schemas, and states:

- Raw/unverified events.
- Verified internal events.
- Retry events carrying provenance.
- Dead-letter events awaiting investigation.

Publish and consume permissions must differ by tier. Transitioning from unverified to verified must be a controlled, auditable step unreachable by external callers.

## 3. Verifying signatures on the exact payload

Many providers sign the raw HTTP body, optionally alongside a timestamp, event ID, or canonical string per their documentation. If the application parses JSON and re-serializes it before verification, whitespace, field ordering, escape sequences, or encoding can change and invalidate the signature.

Principles:

- Read raw bytes once within size limits.
- Extract signature headers and timestamps using the exact names/formats defined by the provider.
- Use the exact algorithm, canonicalization, and encoding specified in documentation.
- Never parse and re-serialize before verification if the provider signs raw bodies.
- Compare MACs/signatures using an appropriate constant-time function.
- Parse JSON only after verification succeeds when verifying at ingress.
- Never accept weak algorithms or algorithms chosen dynamically by the request.

Generic HMAC-SHA256 example:

~~~java
byte[] expected = hmacSha256(secret, signedPayload);
byte[] supplied = decodeSignature(signatureHeader);

if (!MessageDigest.isEqual(expected, supplied)) {
    throw new InvalidWebhookSignatureException();
}
~~~

This illustrates the principle, not a universal contract across providers. Some providers sign timestamps concatenated with bodies, while others use RSA/ECDSA or distinct signature formats. Implement strictly per official SDKs/specs, validate lengths and encodings, and never assemble `signedPayload` differently from provider rules.

### 3.1. Timestamp verification and replay protection

Valid signatures can be replayed if an attacker captures an older request. If the provider supports timestamps:

- Verify the timestamp falls within an acceptable window around receipt time.
- Keep system clocks synchronized and monitor clock drift.
- Record event IDs or delivery IDs for deduplication.
- Use nonces as well if supported by the protocol.
- Reject signatures missing timestamps when required by contract.
- Never let clients supply `received-at` or verification timestamps.

Timestamps bound request age, yet do not replace idempotency. A valid webhook can be delivered multiple times by the provider within the acceptance window; event IDs and processing state must still prevent duplicate side effects.

### 3.2. Key rotation

Providers rotate secrets or signing keys. The system must:

- Retain multiple valid keys during the contract's overlap window.
- Use the key ID or endpoint configuration to select allowed keys.
- Never allow requests to specify arbitrary URLs or secret sources.
- Track the verified key version and validity period.
- Retire old keys after the transition window.
- Maintain an emergency revocation process for compromised secrets.

If a key ID arrives via a header, use it solely to look up within the preconfigured key set for that provider/endpoint. Never use that value to access an arbitrary secret path.

## 4. Creating a trusted event envelope with provenance

Upon successful verification, ingress should construct an internal envelope containing enough context for workers to establish origin and check integrity.

Typical fields needed:

| Field | Purpose |
|---|---|
| provider | Identifies the provider |
| provider_account | Distinguishes merchant/account or webhook endpoint |
| event_id | Provider-issued stable ID used for deduplication |
| event_type | Allowlisted event type |
| payload | Verified content or necessary raw bytes |
| payload_hash | Hash of the exact verified payload |
| signature_key_id | Key version used |
| signature_timestamp | Timestamp signed by the provider, if present |
| verified_at | Timestamp when ingress verified |
| received_at | Timestamp when ingress received the request |
| verification_policy_version | Version of verification rules applied |
| correlation_id | Links logs/traces and operations |
| tenant_mapping | Internal tenant resolved from trusted mapping |

Envelopes must never contain verification secrets. Never put full Authorization headers or signature secrets into queues. Storing raw signatures for forensic evidence is optional if retention and access controls are evaluated; in most cases, key ID, timestamp, payload hash, and attested verification outcomes suffice.

### 4.1. Protecting verified attestation

Workers must not trust a `verified=true` field merely because it sits in JSON. Protect envelope origin and integrity through one or more controls:

- Broker ACLs allowing only the ingress service identity to publish to verified topics.
- TLS/mTLS or workload identity for producers and consumers.
- Dedicated schemas/topics for verified events.
- Internal message signing or MACs when messages cross multiple trust domains.
- Immutable storage or append-only records for verification evidence where required.
- Re-verifying the payload hash prior to processing.

If another service has permission to publish onto the verified topic, it can spoof verified events. Broker permissions must follow least privilege and undergo periodic review.

### 4.2. Immutable payloads

Verification applies strictly to the exact bytes that were signed. If payloads are transformed, enriched, or modified before workers process them, distinguish:

- Signed raw payload.
- Parsed DTO derived from raw payload.
- Internal domain event after mapping.

Retain the raw payload hash for verification. Any internal enrichment must record its source and never overwrite original security-relevant fields such as event ID, account reference, or amount. If payload edits are needed, create a new linked record tied to the original event and audit it.

## 5. Workers must verify before side effects

A worker is a consumer authorized to execute business mutations. Do not treat it as an inherently safe internal process. Workers must authenticate message sources, validate schemas, provenance, tenant mappings, and operation states before processing.

Reference sequence:

1. Authenticate the workload identity or broker principal of the message.
2. Validate topic, schema version, and message size.
3. Verify the producer is authorized to emit this event type.
4. Confirm provider/account/event type match allowed configuration.
5. Verify payload hash matches the attestation.
6. If verifying at the worker, check signature and timestamp prior to parsing/dispatching.
7. Parse into a boundary DTO and validate fields, enums, sizes, and business invariants.
8. Resolve tenant/object from trusted mappings.
9. Check event deduplication, workflow state, and service identity permissions.
10. Execute side effects transactionally and idempotently.
11. Record audit logs and acknowledge the message after commit.

Never grant workers broader permissions than necessary. Workers should only update domain objects and emit events required for their specific duties; never share system-wide administrative credentials across all consumers.

### 5.1. Never treat queues as proof of authorization

A message arriving from an internal queue does not prove a user or tenant is authorized for arbitrary actions. For provider webhooks, authorization reflects the provider's authority over registered accounts/events, mapped into internal tenants and workflows.

Workers must verify:

- Which tenant owns the provider account per system-managed mappings.
- Whether object references match previously created operations.
- Whether the event type is allowed to trigger a transition from the current state.
- Whether the service identity is permitted to execute that transition.
- Whether the tenant/object remains active and unblocked under current policy.

Never rely solely on a tenant ID inside a webhook payload to pick a tenant database. Cross-check provider account/references against verified internal mappings.

## 6. Retries must not skip verification or business checks

A retry re-executes a failed processing attempt. It is not a shortcut to invoke a domain handler directly while bypassing validation, provenance, or idempotency.

Every retry must preserve:

- Event ID and provider/account identity.
- Payload hash or immutable raw payload.
- Verification attestation or sufficient data to re-verify.
- Tenant mapping and correlation ID.
- Operation idempotency key.
- Relevant schema/policy version for the event.

Before applying side effects on each retry, the worker must still check whether the event has already been processed, whether the operation remains valid, whether current state allows the transition, and whether dependencies are in an appropriate state.

### 6.1. Classifying errors before retrying

| Error type | Behavior |
|---|---|
| Invalid signature or out-of-window timestamp at ingress | Reject; do not retry as a transient failure |
| Invalid message provenance or payload hash | Quarantine, alert, and do not dispatch |
| Unsupported schema/enum | Send to DLQ or quarantine for investigation; never retry infinitely |
| Failed business invariant | Reject or route to manual review per business rules |
| Transient database/network timeout | Bounded retries with backoff |
| Dependency 429/5xx | Honor Retry-After, retry budgets, and deadlines |
| Expired worker credentials | Pause consumer, alert, and rotate/restore credentials |
| Event already processed | Acknowledge as known duplicate without repeating side effects |
| Indeterminate state after timeout | Query operation/idempotency status before re-executing |

Do not retry verification errors as if the provider were merely slow. Re-sending the same invalidly signed payload will never make it valid.

### 6.2. Backoff, jitter, and retry budgets

Use exponential backoff with jitter to avoid synchronized worker retries. Cap maximum attempts, total retry duration, and concurrent retrying messages. Honor `Retry-After` headers returned by providers/dependencies. Avoid stacked retries across layers—otherwise a single request can multiply across gateway, service, queue, and HTTP client retries.

A policy must define:

- Which errors are retryable.
- Retry counts and intervals.
- Overall event deadline.
- Retry budgets per provider, tenant, or event type.
- Conditions for routing to a DLQ.
- Operator redrive procedures once issues are resolved.

### 6.3. Never refresh webhook timestamps on retry

Do not alter signed timestamps in payloads or inject new timestamps to make an event look fresh. The timestamp is part of the original evidence. On retry, preserve signed data and verification metadata; retry timestamps are strictly internal metadata.

If a worker re-verifies signatures, separate two questions:

- Does the signature match the payload and key context from initial receipt?
- Did the initial request arrive within the freshness window when ingress received it?

Do not evaluate freshness against the current wall-clock time for a valid event that sat in a queue for a long period. Conversely, never let an old unverified raw webhook enter a worker as a valid new event.

## 7. Idempotency and deduplication

Providers may send the same event multiple times due to timeouts, missed HTTP responses, or scheduled retries. Queues may also redeliver messages if a worker crashes before acknowledging. Consequently, deduplication must be enforced at the storage or transaction layer atomically, never solely in worker memory.

A deduplication key typically combines:

- Provider.
- Provider account or webhook endpoint.
- Provider event ID.

Example unique key in an inbox table:

~~~sql
CREATE TABLE webhook_inbox (
    provider          VARCHAR(80)  NOT NULL,
    provider_account  VARCHAR(120) NOT NULL,
    event_id          VARCHAR(200) NOT NULL,
    payload_hash      CHAR(64)     NOT NULL,
    received_at       TIMESTAMP    NOT NULL,
    status            VARCHAR(24)  NOT NULL,
    processed_at      TIMESTAMP    NULL,
    PRIMARY KEY (provider, provider_account, event_id)
);
~~~

This is an illustrative schema. Choose column lengths, timestamp types, and hash formats suited to your database. If the same event ID reappears with a different payload hash, do not treat it as a normal duplicate; quarantine and alert because it may indicate a provider bug, collision, or tampering.

### 7.1. Committing side effects and inbox state consistently

Never mark an event processed before side effects commit. If a worker records `processed` and crashes before updating a payment, retries get skipped and transactions hang. If it updates a payment and crashes before marking `processed`, retries can repeat side effects.

The standard solution uses a database transaction encompassing:

1. Inserting/claiming the inbox event with a unique key.
2. Checking operation state.
3. Applying the domain transition.
4. Writing outbox events if further messaging is needed.
5. Marking the inbox event processed.
6. Committing all internal mutations together.

For side effects against external providers, a database transaction cannot cover HTTP calls. Use provider-side idempotency keys, operation state machines, and reconciliation to handle indeterminate outcomes.

### 7.2. Event IDs do not replace business idempotency

Two distinct event IDs can describe the same operation or state. Conversely, the same event can be redelivered. Beyond deduplicating by event ID, domain handlers must inspect operation IDs, payment references, and current transitions to prevent duplicate business effects.

## 8. Ordering and out-of-order events

Queues can preserve ordering within a partition or message group, yet not all brokers and topologies guarantee global ordering. Providers can also deliver newer events ahead of older ones.

Examples:

- `payment.succeeded` arrives before `payment.processing`.
- `subscription.cancelled` arrives before an older `subscription.updated`.
- `account.disabled` arrives after an earlier-created event that was delayed in transit.

Never rely solely on queue arrival time for business ordering. Instead:

- Use provider sequence/version numbers when available.
- Validate transitions against a state machine.
- Compare event creation times or versions per contract, accounting for clock skew.
- Persist late-arriving events for audit rather than regressing current state.
- For events requiring the latest truth, query the provider via an authenticated API before deciding.
- Never allow older events to overwrite newer state.

### 8.1. State machine for events

For instance, a payment might move through `CREATED`, `PENDING`, `AUTHORIZED`, `CAPTURED`, `FAILED`, and `REFUNDED`. Events may only trigger valid transitions. A `FAILED` event arriving after `CAPTURED` should not automatically revert the payment to `FAILED` unless permitted by contract. Conflicting cases should route to reconciliation or manual review.

## 9. Dead-letter queues and safe redrives

A DLQ isolates messages that fail after retry exhaustion or hit permanent errors. DLQs hold external data that may contain PII, transaction references, signature metadata, or malicious payloads. Never grant broad read access or permit arbitrary editing and replay.

DLQ controls:

- Dedicated topic/queue with minimal ACLs.
- Encryption in transit and at rest.
- Bounded retention and deletion policies.
- Redaction in dashboards and logs.
- Raw payload visibility restricted strictly to approved teams.
- Auditing for every inspect, export, retry, or redrive action.
- Alerts on sudden DLQ spikes or new failing event types.
- Never blindly auto-redrive an entire DLQ the instant a dependency recovers.

### 9.1. Redrive is not re-enqueuing arbitrary payloads

Before redriving:

1. Identify the root cause and fix the dependency or policy.
2. Verify message provenance and payload hash.
3. Preserve original provider, account, event ID, and verification attestation.
4. Confirm the event was not already processed via another path.
5. Confirm the operation and state machine still permit the transition.
6. Check whether policy requires signature re-verification on redrive.
7. Execute in small batches with rate limits.
8. Audit actor, reason, ticket, count, and outcome.

Never edit payloads just to force validation to pass and redrive under the original event's name. If business data corrections are needed, issue a separate correction operation with its own actor, approval, and audit trail.

### 9.2. Distinguishing automatic retries from manual replays

Automatic retries handle transient errors under predefined policies. Manual replay is an operational action capable of causing financial side effects or data mutations. Replays require dedicated permissions, step-up authentication/approvals where appropriate, and must display event ID, tenant, action, payload hash, and current state prior to execution.

## 10. Queue security and producer/consumer permissions

The broker is a critical security boundary. If an untrusted workload can publish to a verified webhook topic, all ingress controls are rendered useless.

Enforce:

- Workload-to-broker authentication using appropriate identities.
- Per-topic and per-action ACLs: publish, consume, inspect, purge, redrive.
- Producers may publish only to assigned topics.
- Consumers may consume only required topics.
- Separate permissions for DLQs and retry topics.
- No shared broker credentials across all services.
- TLS/mTLS and encryption at rest per broker capabilities.
- Credential rotation and revocation upon workload compromise.
- Limits on message size, retention, partitions, and consumer concurrency.
- Monitoring of ACL changes and broker administrative privileges.

If the broker supports message-level encryption or signing, consider them when messages traverse multiple administrative domains or when provenance must hold independently of broker ACLs. Do not roll custom crypto envelopes without proper key management and design.

### 10.1. Separating topics by trust level

One way to organize topics:

| Topic | Content | Allowed producer | Allowed consumer |
|---|---|---|---|
| webhook.raw | Unverified raw requests | Webhook ingress | Verification workers |
| webhook.verified | Verified events with provenance | Verification service | Domain workers |
| webhook.retry | Events awaiting policy-based retry | Workers / retry scheduler | Designated consumers |
| webhook.dlq | Failed events needing investigation | Broker / dead-letter handler | Approved operators/services |

Topic names are examples only. What matters is enforcing trust levels via schemas, ACLs, monitoring, and operational procedures—not merely naming conventions.

## 11. Tenant isolation and provider mappings

A webhook endpoint may serve multiple merchants or tenants. Payloads can include provider account IDs, customer IDs, or object references. Never rely solely on a tenant ID inside the body to access internal data.

Mapping workflow:

1. Identify the endpoint, credentials, or key set that received the webhook.
2. Verify the signature against the corresponding provider account.
3. Extract the provider account/reference from the verified payload.
4. Look up the internal mapping managed via admin workflows.
5. Confirm the mapping is active and belongs to the right provider.
6. Confirm object references reside within the mapped tenant.
7. Attach trusted tenant context to the internal envelope.

If the tenant cannot be resolved or mappings conflict, quarantine the event for investigation. Never brute-force iterate across tenants until a matching object is found.

## 12. Resource limits and preventing message poisoning

Attackers can send floods of invalid webhooks, massive payloads, or parser-exhausting structures. If ingress blindly enqueues every request, queues can fill up before workers ever verify them.

Ingress limits:

- Request body bytes and header sizes.
- Header counts and signature header lengths.
- Request timeouts and connection limits.
- Rate limits per verified provider endpoint/IP at the proxy.
- Supported `Content-Type` and encodings.
- Decompression limits and parser depth bounds.

If verifying signatures prior to queuing, invalidly signed payloads never reach worker queues. If raw inputs must be enqueued, use a raw queue with dedicated quotas, short retention, and isolated worker capacity; never let raw traffic starve business queues.

### 12.1. Queue backpressure

Monitor queue depth, oldest message age, consumer lag, retry rates, and DLQ counts. Cap worker concurrency so workers do not open excessive database or provider connections. When queues fill, ingress must return a contract-appropriate status so providers retry controllably; never return `2xx` if the event was not durably persisted.

### 12.2. Poison messages

A poison message consistently crashes processing—for example, invalid schemas, parser crashes, or impossible state transitions. Never let poison messages retry infinitely and tie up workers. Enforce a max delivery count, quarantine, and alert. Never disable validation to push a message through; fix the root cause or issue an audited correction event.

## 13. Java processing sequence example

The examples below illustrate responsibility boundaries, not a complete SDK for a specific provider.

### 13.1. Ingress verifying before enqueuing

~~~java
public ResponseEntity<Void> receive(
        byte[] rawBody,
        HttpHeaders headers) {

    if (rawBody.length > MAX_WEBHOOK_BYTES) {
        return ResponseEntity.status(413).build();
    }

    ProviderConfig config = providerRegistry.resolveConfiguredEndpoint(
        headers, requestPath());

    VerificationResult verification =
        verifier.verify(config, rawBody, headers);

    if (!verification.valid()) {
        audit.invalidWebhook(config.provider(), verification.reason());
        return ResponseEntity.status(401).build();
    }

    VerifiedWebhookEnvelope envelope =
        envelopeFactory.create(config, rawBody, verification);

    queuePublisher.publishVerified(envelope);
    return ResponseEntity.accepted().build();
}
~~~

Endpoints and provider configurations must resolve from managed routes/configs; never let arbitrary headers pick secrets or provider URLs. Return `202` only after the broker confirms durable persistence per durability requirements. Production code must add exception mapping, timeouts, auditing, and exact contract status codes.

### 13.2. Worker verifying provenance and idempotency

~~~java
public void handle(VerifiedWebhookEnvelope envelope) {
    messageAuthenticator.verifyProducer(envelope);
    envelopeValidator.validate(envelope);
    payloadHashVerifier.verify(envelope);

    WebhookEvent event = parser.parse(envelope.rawPayload());
    businessValidator.validate(envelope, event);

    transactionTemplate.executeWithoutResult(tx -> {
        if (inboxRepository.exists(
                envelope.provider(),
                envelope.providerAccount(),
                envelope.eventId())) {
            return;
        }

        tenantResolver.verifyMapping(envelope, event);
        domainHandler.apply(envelope, event);
        inboxRepository.markProcessed(envelope);
        outboxRepository.appendEvents(envelope, event);
    });
}
~~~

This is pseudocode illustrating step order. Event claiming must rely on unique constraints and atomic race-condition handling; checking `exists` followed by a separate insert can let two workers execute concurrently. In real implementations, use insert-if-absent/unique constraints or appropriate locks. Never acknowledge messages prior to successful transaction commit.

### 13.3. Retries never call handlers bypassing guards

Retry schedulers should replay the original envelope with fresh delivery metadata, or instruct workers to reprocess the same event ID. Never create an internal route that invokes domain handlers directly while skipping message authentication, envelope validation, deduplication, and state checks.

## 14. Monitoring and auditing

Metrics to monitor:

- Webhooks received, valid/invalid signatures, and rejected timestamps.
- Events accepted, verified, queued, and processing latency.
- Queue depth, oldest message age, and consumer lag.
- Retry counts by provider/event type/reason.
- Duplicate events and payload hash mismatches.
- DLQ counts, redrive counts, and redrive success/failure rates.
- Schema validation and business invariant failures.
- Provider account/tenant mapping failures.
- Broker authentication and ACL denials.
- Idempotency conflicts and long-pending operations.

Audit events should record provider, provider account reference, event ID, payload hash, verification result/reason, key ID, policy version, `received-at`, `verified-at`, worker identity, tenant mapping, operation ID, and processing outcome. Never record secrets, tokens, raw signature secrets, or full sensitive payloads.

Logs require correlation IDs linking ingress, broker, worker, retries, and domain events. On redrive, preserve the original event ID and assign a separate redrive operation ID. This distinguishes a provider redelivery from an operator-initiated replay.

## 15. Testing queues, retries, and verification

Tests must prove every execution path preserves verification and avoids duplicate side effects.

| Test group | Scenario | Expected outcome |
|---|---|---|
| Signature | Invalid signature, missing header, or invalid key | No domain side effects |
| Raw bytes | JSON parsed/re-serialized before verification | Verification rejects altered bytes |
| Timestamp | Timestamp too old or too far in the future | Rejected per policy |
| Replay | Resending an already-processed event ID | No repeated side effects |
| Queue source | Unauthorized principal publishes to verified topic | Broker rejects publish |
| Envelope integrity | Payload modified while keeping old attestation/hash | Worker rejects and quarantines |
| Worker path | Invoking worker handler with unverified event | Domain handler not dispatched |
| Retry | Retrying message after timeout | Event ID, hash, and provenance preserved |
| Timestamp on retry | Valid event sits in queue for a long time | Not treated as a new webhook; freshness anchored to ingress time |
| Idempotency race | Two workers process the same event concurrently | Only one transaction applies side effects |
| Ordering | Older event arrives after newer event | State machine does not regress |
| DLQ/redrive | Redriving processed event or altered payload | No side effects; audited clearly |
| Tenant mapping | Provider account maps to a different tenant | Does not write to wrong tenant |
| Resource limits | Large bodies, huge headers, queue floods | Bounded with backpressure |
| Poison messages | Schema consistently fails | Routed to DLQ after threshold; no infinite retries |
| Broker outage | Queue cannot persist durably | Ingress never returns fake success |
| Logging | Payload contains PII/tokens | Logs redacted; secrets never exposed |

### 15.1. End-to-end tests

An end-to-end test should:

1. Construct a fixture payload matching the provider contract.
2. Sign the payload with a test key.
3. Submit through public ingress.
4. Verify the event is enqueued with the expected envelope.
5. Run the worker and verify domain transitions.
6. Resend the same event and verify no second side effect occurs.
7. Induce a transient worker failure and verify retry behavior.
8. Tamper with payload/hash to attempt bypass and confirm rejection.
9. Route a message to the DLQ and perform an authorized redrive.
10. Verify audit trails from ingress to final outcome.

Tests must use mock keys and synthetic data; never use production secrets or webhooks.

## 16. Common mistakes

- **Verifying only at ingress and trusting all internal messages:** other producers or brokers could forge verified messages.
- **Verifying on only one worker path:** retries, redrives, or secondary consumers might invoke handlers directly.
- **Trusting `verified=true` blindly:** lacks binding to producer identity and payload hash.
- **Parsing then re-serializing before verification:** signature no longer checks the exact bytes.
- **Refreshing timestamps on retry:** makes stale events look like fresh requests.
- **Retrying signature failures:** wastes resources and increases load without fixing invalid requests.
- **Lacking durable deduplication:** worker crashes create duplicate side effects.
- **Marking processed before commit:** events are lost if workers crash mid-flight.
- **Non-atomic exists-then-insert:** two workers process the same event simultaneously.
- **Allowing payload edits in DLQs:** breaks signature proof and provenance.
- **Overly permissive queue ACLs:** untrusted services publish to trusted topics.
- **Trusting tenant IDs in webhooks:** writes data into another tenant's scope.
- **Ignoring ordering:** older events overwrite newer states.
- **Infinite retries:** poison messages choke queues and workers.
- **Returning 2xx before durable enqueue:** provider stops retrying even though the event was lost.
- **Logging raw payloads/signatures:** leaks PII, tokens, or transaction data.

## 17. Pre-release checklist

- [ ] Verification placement (ingress or worker) clearly chosen; every path to side effects passes verification.
- [ ] Raw/unverified and verified events isolated by topic, schema, and ACL.
- [ ] Signatures verified over exact raw bytes per provider contract.
- [ ] Timestamp freshness and replay protection enforced at initial receipt time.
- [ ] Key rotation supports overlap windows, key ID allowlists, and revocation procedures.
- [ ] Trusted envelopes carry provider/account/event ID, payload hash, `received-at`, `verified-at`, and policy version.
- [ ] Workers authenticate producers, broker principals, and message provenance.
- [ ] A `verified` flag is never trusted without origin and integrity proof.
- [ ] Workers validate schema, event type, tenant mapping, object references, and state transitions.
- [ ] Retries preserve payloads, event IDs, hashes, and verification provenance.
- [ ] Retries apply only to transient failures with backoff, jitter, budgets, and deadlines.
- [ ] Idempotency/deduplication uses unique constraints or atomic operations.
- [ ] Side effects, inbox state, and outbox events commit consistently.
- [ ] Ordering/versioning and late arrivals are enforced via state machines.
- [ ] DLQs enforce ACLs, encryption, retention, auditing, and approved redrives.
- [ ] Broker producer/consumer/admin permissions follow least privilege.
- [ ] Tenants resolve from trusted provider mappings, not solely payload fields.
- [ ] Request size, headers, parsers, queue depth, and worker concurrency are bounded.
- [ ] Ingress returns success only after durable persistence per contract.
- [ ] Metrics track signature failures, retries, duplicates, DLQs, lag, and mapping failures.
- [ ] Tests cover signatures, replays, tampering, races, retries, ordering, DLQs, and broker ACLs.

Queues and retries improve webhook resilience, yet never relax verification requirements. When a system preserves provenance from raw requests to trusted events, validates messages inside workers, maintains idempotency across all deliveries, and governs DLQs/redrives as sensitive operations, asynchronous processing will never become a bypass around verification.
