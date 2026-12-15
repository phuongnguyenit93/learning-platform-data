# Webhook receiver

## Lesson objectives

After this lesson, you will be able to identify the attack surface of a webhook-receiving endpoint; distinguish sender authentication from typical user authentication; implement signature verification over the raw request body, timestamps, and replay protection; manage secrets and key lifecycles; validate events, tenants, and schemas; safely handle retries, duplicate deliveries, and queues; and constrain resources, protect data, and monitor anomalous activity. You will also learn how to test webhooks in an approved environment and investigate when a signing secret or endpoint shows signs of compromise.

## 1. What is a webhook receiver?

A **webhook receiver** is a network endpoint that accepts HTTP messages actively sent by another system when an event occurs. The sending system is usually called the provider or sender; the receiving system is the consumer or receiver. For example, a payment provider sends payment events, source control sends push events, a SaaS platform sends subscription change notifications, or a shipping service sends tracking updates.

Webhooks enable event-driven integrations without constant polling. However, webhook-receiving endpoints are often public or accessible from external networks, and request contents can affect internal data or actions. Consequently, a webhook receiver is an entry point in the application's attack surface.

A webhook flow typically consists of:

- The provider creates an event and serializes the payload.
- The provider signs the request or applies an agreed authentication mechanism.
- The request traverses DNS, the Internet, CDN/WAF, load balancers, or API gateways.
- The receiver rate-limits/constrains the request, verifies the sender, and inspects the payload.
- The application determines the event type, tenant, and processing permissions.
- The event is recorded, deduplicated, and enqueued or processed synchronously.
- Workers execute business logic and emit audit/telemetry records.
- The provider may retry if it does not receive a success response.

```mermaid
flowchart LR
    P[Webhook provider] -->|HTTPS + signature| E[Edge / WAF / API gateway]
    E --> R[Webhook receiver]
    R --> V[Verify sender, timestamp, schema]
    V --> D[Deduplicate and persist]
    D --> Q[Durable queue]
    Q --> W[Worker / business handler]
    W --> A[Audit and monitoring]
    R -->|2xx after durable acceptance| P
```

Webhooks are not an authenticated mechanism by default. HTTPS protects the transport channel and authenticates the server endpoint, but it does not automatically prove the request originated from a legitimate provider. The receiver must verify the sender via signatures, mTLS, tokens, or another explicitly designed mechanism.

## 2. Mapping the webhook attack surface

Each webhook endpoint must be inventoried as an independent entry point. An application may expose multiple receivers for different providers, tenants, event types, or environments; do not collapse them into one shared configuration when trust boundaries differ.

| Field | Information to record |
|---|---|
| Webhook ID | Stable identifier for the integration/endpoint |
| Provider | Sending system and external owner |
| Endpoint | Hostname, path, listener, and environment |
| Exposure | Public, private, partner network, gateway, or VPN |
| Authentication | HMAC, asymmetric signature, mTLS, token, or provider-specific scheme |
| Signing key | Secret/key reference, version, owner, and rotation status |
| Event types | List of events allowed to be received and processed |
| Tenant mapping | How tenant is derived from verified endpoint/key/account |
| Payload schema | Content type, version, size, and validation policy |
| Replay/idempotency | Timestamp tolerance, event ID, and dedupe window |
| Processing path | Sync handler, durable queue, worker, and downstream services |
| Rate/resource limits | Request rate, body size, timeout, concurrency, and quota |
| Data classification | Personal data, payment metadata, or internal info |
| Owner | Team responsible for the endpoint and business integration |
| Evidence/last verified | Inventory source, tests, and review timestamp |

Discovery sources include API gateway routes, ingress/load balancer configs, application routers, provider dashboards, integration registries, DNS, WAF policies, secret managers, queue subscriptions, event handler code, and logs. Also hunt for legacy endpoints that are no longer used yet still accept requests or retain secrets.

## 3. Defining trust boundaries and sender/receiver responsibilities

The provider controls send timing, payload, and some headers; the receiver controls verification, identity mapping, business processing, and responses. The two systems may differ in clocks, retry semantics, schema versions, and synchronization capabilities.

During design, answer:

- Which providers are permitted to send to this endpoint?
- Is the endpoint shared across multiple providers or tenants?
- What evidence verifies the sender?
- Is the authentication proof bound to the body, timestamp, method, path, or key ID?
- Which event types are accepted and which are ignored?
- Where is the tenant derived from, and is it bound to the signing key?
- Can the payload ask the receiver to call external URLs or other services?
- Is the request processed before or after durable persistence?
- How does the provider retry and how does the receiver handle duplicates?
- Who is authorized to create, edit, disable, or rotate the webhook integration?

Do not treat `source`, `tenant_id`, `account_id`, or `event_type` fields inside JSON as proof of identity. Those fields are sender-supplied data; use them only after the request is authenticated and cross-checked against the provisioned integration configuration.

## 4. Protecting the endpoint and transport

Webhook receivers often need to accept Internet traffic, yet exposure can still be limited via edge policies and network controls.

Baseline controls:

- Open HTTPS only; redirect HTTP to HTTPS or reject per design.
- Use valid certificates, modern TLS policies, and managed renewals.
- Expose only required hostnames/paths; never share routes with admin consoles or debug endpoints.
- Place the receiver behind an API gateway, reverse proxy, or WAF when appropriate.
- Restrict source networks to the provider when the provider publishes official, stable, maintained IP ranges.
- Apply rate limits, connection limits, body-size limits, and timeouts.
- Restrict HTTP methods and content types per contract.
- Keep backend receivers off direct public access if the edge is a mandatory control point.
- Log request metadata safely alongside correlation IDs.

An IP allowlist is only a supplementary defense layer. Provider IP ranges can change, be shared across many customers, or traverse CDNs. Source IPs do not replace signature verification. When using an allowlist, pull ranges from official channels, update them controllably, and monitor changes.

### 4.1. Path and endpoint identity

An endpoint path can identify an integration, but an unguessable URL should not serve as the sole authentication mechanism. If a provider requires a token in the URL path, treat that token as a bearer secret: never record it in access logs, analytics, referrers, or error reports; support rotation and revocation.

Avoid putting secrets in query strings because URLs frequently appear in logs, proxies, browser histories, and telemetry. Prefer signature headers or provider-supported authentication mechanisms.

### 4.2. WAF and proxies

A WAF can block anomalous requests and cap sizes or rates, but it does not replace signature verification. A WAF rule can alter bodies, headers, or encodings; the receiver must verify the exact data signed by the provider. If a proxy decompresses or normalizes the body, ensure signature verification still operates on the exact representation defined by the provider contract.

## 5. Verifying the sender via signatures

Many providers use HMAC or asymmetric signatures to authenticate webhooks. Signatures are typically sent in headers alongside timestamps or key identifiers. The receiver computes or verifies the signature against received data and compares it to the supplied value.

### 5.1. HMAC

HMAC uses a shared secret between provider and receiver. The provider computes a MAC over the payload or a canonical string combining timestamp and payload; the receiver recomputes and compares using the same secret.

General flow:

1. Read the raw request body within size limits.
2. Extract the signature header and timestamp/key ID per provider contract.
3. Select the signing secret configured for the integration.
4. Compute the MAC using the provider's exact algorithm and canonicalization.
5. Compare signatures in constant time.
6. Verify timestamp and replay policy.
7. Only after successful verification, parse and process the payload against the schema.

Illustrative HMAC-SHA256 example in Python:

```python
import hashlib
import hmac

def verify_hmac(raw_body: bytes, supplied_signature: str, secret: bytes) -> bool:
    expected = hmac.new(secret, raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, supplied_signature)
```

This is a conceptual example only. Providers may sign timestamps, methods, paths, or other canonical strings instead of raw body alone; header formats, prefixes, encodings, and algorithms must strictly follow provider documentation. Never invent your own canonicalization and assume compatibility.

### 5.2. Using the raw body

A common bug is parsing JSON and re-serializing it before computing the signature. Whitespace, key ordering, Unicode escaping, or number formatting may change, breaking signature verification or creating discrepancies between verified data and processed data.

When the provider signs the raw body, verify against the exact byte sequence received before any JSON parser transforms the content. Middleware must not alter the body prior to verification. Once the signature validates, parse that exact raw body and pass the validated object to handlers.

### 5.3. Constant-time comparison

Never use ordinary string equality when a constant-time MAC/signature comparison function is available in the library. Constant-time comparison mitigates timing side-channel leaks. Validate signature format and length prior to comparing, while avoiding differentiated responses that leak partial secret details.

### 5.4. Asymmetric signatures

Some systems sign with a private key and verify with a public key. The receiver needs only the sender's public key; the private key stays with the provider. Verify key ID, algorithm, key validity, rotation, and the public key distribution source. Never accept weak algorithms or algorithms arbitrarily chosen by the request unless permitted by policy.

## 6. Timestamps and anti-replay protection

A validly signed request can still be captured and replayed. Replays can trigger repeated execution of actions if the receiver lacks anti-duplication defenses.

Controls:

- Provider signs the timestamp alongside the payload when supported by the protocol.
- Receiver rejects requests whose timestamps fall outside an allowed window.
- Synchronize server clocks with trusted sources and monitor clock drift.
- Store processed event IDs or delivery IDs for an appropriate duration.
- Use unique constraints or atomic deduplication to avoid races between concurrent requests.
- Combine with business-layer idempotency for operations causing side effects.

A timestamp window only narrows replay across older timeframes; it does not prevent duplicates within the window or legitimate provider retries. Event IDs and idempotent handlers remain necessary.

Never use a timestamp from an unverified payload for security decisions. Evaluate timestamps only after verifying the signature covering that field.

## 7. Secrets, key IDs, and rotation

An HMAC secret is a credential capable of forging requests. If compromised, an attacker can sign spoofed payloads until the key is revoked or replaced.

Management principles:

- Generate sufficiently strong secrets using a secure random generator.
- Store secrets in a secret manager/vault; never in source code, database logs, or unprotected dashboards.
- Restrict secret read access to required receiver/service identities.
- Use separate secrets per provider, integration, tenant, or environment where appropriate.
- Include key IDs/versions to support rotation without trial-and-error across every secret.
- Maintain short overlap windows when providers support two active keys concurrently.
- Revoke old keys after the transition window and verify no valid traffic still relies on them.
- Audit secret access, modification, and exports.
- Never send secrets over email/chat or record them in tickets.

During rotation, synchronize provider and receiver in the order supported by the protocol. Avoid periods where the receiver accepts both old and new keys indefinitely. When compromise is suspected, prioritize revoking the old key, issuing a new key over a secure channel, and auditing anomalous events within the affected window.

## 8. Event validation, schemas, and business authorization

A valid signature proves the request was generated by a holder of the corresponding key per the protocol; it does not automatically prove every event type or action in the payload is authorized.

After authenticating the sender, the receiver must:

- Check `event_type` against a registered allowlist.
- Validate schema and version; reject malformed or unsupported structures.
- Constrain string lengths, item counts, object depth, and nested data size.
- Verify event references belong to the configured provider account/integration.
- Map integration/key ID to tenant using server-side configuration.
- Check integration status: active, suspended, or revoked.
- Enforce business rules before mutating data.
- Never trust self-asserted roles, tenant IDs, or permissions in payloads.

For example, a `subscription.updated` webhook may update subscription state, but it must not be permitted to alter the billing owner or tenant admin rights merely because the payload includes those fields. Events must be processed strictly per defined contracts and privileges.

### 8.1. Schema versioning

Providers may add fields, change types, or send different event versions. Receivers should define supported schema versions, compatibility rules, and handling for unrecognized events. Never silently ignore critical fields that alter business meaning; never deserialize arbitrary objects into classes with side effects.

### 8.2. Content type and encoding

Accept only contract-allowed content types, typically JSON or another specified format. Verify charset/encoding and reject ambiguous or invalid bodies. Never automatically parse XML, multipart, or file uploads if the webhook does not require them.

## 9. Tenant isolation and integration mapping

In SaaS platforms, one receiver may handle events for multiple customers. Accurate tenant identification is a critical security step.

Principles:

- Use server-stored endpoint ID, provider account ID, or signing-key mappings to identify the integration.
- Never rely on `tenant_id` in the body as the sole source of truth.
- Bind provider account, key ID, and tenant in verified configuration.
- Provision per-tenant secrets/keys when supported by the provider and architecture.
- Verify event objects belong to the corresponding account/tenant before updating data.
- Inject tenant context into queue messages from server-side mappings rather than blindly copying payload tenant fields.
- Enforce database constraints or worker authorization to prevent cross-tenant writes.
- Audit creation, modification, disabling, and rotation of integrations.

If a provider shares one signing secret across multiple customers, the receiver needs extra proof binding the account/event to the tenant—such as a registered provider account ID or resource ownership verified via an official API. Never infer tenants solely from emails, display names, or self-asserted fields.

## 10. Idempotency and handling duplicate deliveries

Webhook providers typically follow at-least-once delivery: if no timely response arrives, the provider may resend the event. Receivers must assume duplicates can occur even when prior processing succeeded and the response was lost.

Idempotent design:

- Use provider-stable event IDs/delivery IDs.
- Form unique keys combining provider/integration and event ID.
- Record receipt state within a transaction or atomic operation.
- Execute no side effects before deduplication is secured.
- Handlers must be safe to rerun without duplicating charges, grants, or notifications.
- Track processing, succeeded, failed, and retryable states explicitly.
- Size deduplication record retention to cover provider retry windows and business rules.

Do not merely check an event ID in cache and process afterward; two concurrent requests could both observe the ID missing. Use unique constraints or atomic insert/claim operations so only one request claims event processing.

Idempotency keys must be properly scoped. Two different providers might generate identical event ID strings; include provider or integration ID to avoid collisions.

## 11. Synchronous, asynchronous, and durable queues

Webhook handlers can run business logic inline during the HTTP request or persist events to a queue for worker processing. Asynchronous handling generally reduces timeouts and decouples request intake from heavy workloads.

A safe pattern:

1. Receive request and enforce network/body limits.
2. Verify signature, timestamp, and basic schema.
3. Resolve integration/tenant from server-side configuration.
4. Persist event and dedupe key into durable storage/queue atomically.
5. Return `2xx` after durable acceptance.
6. Workers execute business logic, update state, and perform bounded retries.

Never return `2xx` before durably persisting the event unless an equivalent recovery mechanism exists. If the process crashes after responding but before persisting, the provider will not retry and the event may be lost.

Conversely, avoid holding HTTP requests open for heavy tasks when providers enforce short timeouts. Design response codes and retries per the provider contract. Some providers treat any `2xx` as accepted; others expect specific codes. Never assume identical semantics across providers.

### 11.1. Transactional outbox and inbox

The inbox pattern stores received events alongside processing state and unique keys. The transactional outbox can be used when webhook processing triggers internal events that must publish within the same database transaction. Select patterns preventing committed DB state with failed queue publishing or vice versa.

### 11.2. Dead-letter queues

Events that fail after bounded retries can move to a dead-letter queue (DLQ). DLQs require restricted access, clear retention, and controlled redrive processes. Never replay all failing events automatically without verifying root causes and idempotency.

## 12. Retries, response codes, and ordering

Providers retry on timeouts, network errors, or failure response codes. Receivers must understand each provider's retry policy:

- Retry window and attempt limits.
- Backoff and jitter behavior.
- Whether retries reuse the same event ID or generate new delivery IDs.
- Whether event ordering is guaranteed.
- Whether an API exists to inspect or redeliver events.
- Which response codes count as accepted.

Avoid returning `2xx` for unauthenticated requests or invalid payloads when the provider needs failure signals; equally, never leak internal details in responses. Choose `4xx`/`5xx` per contract and retry policy. If an event is valid and processed asynchronously, the response confirms durable receipt rather than business completion.

Webhooks can arrive out of order. If `payment.updated` arrives before `payment.created`, or a stale event arrives after a newer one, handlers must check object versions, sequence numbers, `updated_at` timestamps, or current state before overwriting. Never rely solely on HTTP arrival order.

## 13. Untrusted payloads and SSRF

Webhook payloads may contain URLs, hostnames, file references, callback addresses, or resource locators. If receivers automatically fetch these values, webhooks can become SSRF or data exfiltration vectors.

Risk examples:

- Event contains an image URL and the backend fetches it to generate a preview.
- Payload carries a callback URL and workers send requests to it.
- Integration imports content from sender-supplied links.
- Receiver downloads attachments from an unverified URL.

Mitigations:

- Never auto-fetch URLs solely because a payload was signed.
- When fetching is required, enforce destination allowlists and validate scheme/host/IP at connection time.
- Block loopback, private, link-local, metadata, and control-plane destinations unless needed.
- Validate DNS and redirects; disable redirects if unneeded.
- Limit ports, timeouts, redirect counts, response sizes, and content types.
- Enforce egress proxies/network policies independent of application validation.
- Never forward internal credentials to payload URLs.
- Stage downloaded files in isolated storage and scan/parse in restricted workers.

A valid signature proves the payload came from a key-holding sender, yet senders can be compromised or send erroneous data. Senders do not inherently hold authority to make receivers contact arbitrary network addresses.

## 14. Resource limits and DoS protection

Webhook endpoints can be targeted with oversized, high-volume, or resource-exhausting payloads aimed at parsers or workers.

Enforce limits on:

- Request body size and header size.
- Request rate per endpoint, provider, integration, or source network.
- Concurrent connections and worker concurrency.
- Read timeouts, total request timeouts, and queue timeouts.
- Element counts, JSON nesting depth, and field lengths.
- Enqueued event counts and queue capacity.
- Retry counts, backoff, and redrive rates.
- CPU/memory/disk for parsers, file processors, and workers.
- Per-tenant and per-provider quotas.

Rate limits should not rely solely on IP when providers use shared NAT or CDNs. Combine endpoint/integration identity, signature key ID, source network, and global limits. However, never treat an unverified key ID as trusted identity; use it only for configuration lookup or preliminary throttling.

## 15. Safe error handling and responses

Responses must never expose signing secrets, internal algorithms, other tenants' state, database IDs, or stack traces. Detailed errors belong in protected logs tied to correlation IDs.

Principles:

- Return short, consistent response bodies free of sensitive data.
- Never echo raw payloads back in responses.
- Never return hints like "signature partially matches" or key existence details that aid guessing.
- Categorize errors across authentication, validation, rate limiting, persistence, and downstream processing.
- Use correlation IDs to connect HTTP requests with event records and workers.
- Avoid logging raw bodies, signature headers, tokens, or secrets.
- Ensure exceptions never leak connection strings, internal URLs, or stack traces.

For authenticated webhooks with unsupported event types, follow the provider contract: reject, quarantine, or acknowledge and skip with auditing. Never silently handle an unknown event as another valid event type.

## 16. Managing provider integrations and endpoint lifecycles

Integrations need tracked states and owners:

- Pending setup: endpoint/secret verification incomplete.
- Active: authorized to deliver events within configured scope.
- Suspended: paused due to incident or owner request.
- Rotating: transitioning keys under a time-bound process.
- Revoked: no longer accepts requests for the integration.
- Retired: endpoint and credentials revoked; logs/metadata retained per policy.

Onboarding should verify provider account, endpoint ownership, signing mechanism, event types, test deliveries, and secret storage. Offboarding must disable provider delivery, revoke keys, remove obsolete routes or credentials, clear lingering queues/retries per policy, and update the inventory.

If an endpoint is shared across tenants, each integration needs clear mapping and independent disabling capability. Revoking one tenant must not disrupt other tenants' integrations.

## 17. Logging, auditing, and monitoring

Webhook telemetry must capture who sent what, which events arrived, how verification fared, and worker outcomes without storing unnecessary sensitive data.

Useful fields:

- Webhook/integration ID and provider ID.
- Normalized request ID, delivery ID, and event ID.
- Received timestamp and verified timestamp.
- Signature verification outcome and key version/reference; never log raw signatures/secrets.
- Event type/schema version and payload size.
- Tenant mapping reference derived from configuration.
- Source network metadata and edge policy outcome.
- Dedupe outcome, queue message ID, and processing status.
- Worker latency, retry count, and DLQ state.
- Response code and provider delivery reference.

### 17.1. Anomaly alerts

Monitor for:

- Sudden spikes in signature failures.
- Overly stale request timestamps or unusual clock drift.
- Repeated duplicate event IDs or replay patterns.
- Unfamiliar event types or unsupported schema versions.
- Integrations sending off-baseline volumes or at unusual hours.
- Unusual spikes in payload size/field counts.
- Rising queue backlogs, worker failures, or DLQ depth.
- Requests arriving from source networks outside provider baselines.
- Unrecognized key IDs or failed rotations.
- Authenticated events attempting to reach out-of-policy URLs/destinations.

A bad signature is not automatically an attack; it may stem from provider key rotation, proxy body modification, or misconfiguration. Correlate provider status, key history, edge logs, and deployment changes when triaging.

### 17.2. Protecting logs and payload archives

Webhook payloads may include emails, addresses, order metadata, payment references, or personal data. Store only fields needed for operations and auditing. If raw payloads must be retained for investigation, use encrypted storage, short retention, strict access control, and redaction workflows. Never log full payloads by default.

## 18. Webhook incident response

When exposed signing secrets, forged requests, or erroneous event processing are suspected:

1. Identify the integration, provider, endpoint, key version, and relevant timeframe.
2. Suspend the integration or revoke keys per severity and incident runbooks.
3. Issue new keys via approved secret-management channels and synchronize with the provider.
4. Inspect events received during the suspected window: signature results, event IDs, tenants, event types, and side effects.
5. Inspect duplicates/replays, queues, workers, DLQs, and redriven events.
6. Revoke downstream credentials if payloads or workers could have exposed them.
7. Inspect URL fetches, file staging, and egress logs if events triggered outbound calls.
8. Preserve necessary audits and metadata; avoid unnecessarily duplicating raw sensitive payloads.
9. Restore integrations with new keys/policies and harmless test deliveries.
10. Update inventories, detections, owners, and post-incident reviews.

If forged events created side effects such as payments, access grants, or subscription changes, coordinate with business owners to reverse or reconcile transactions. Deleting event records alone is insufficient if underlying business state changed.

## 19. Controlled webhook receiver testing

Testing requires explicit scope: endpoints, provider sandboxes, test signing keys, event types, test tenants, source networks, rates, and schedules. Never send forged payloads to production endpoints or trigger real side effects without explicit approval.

Reference workflow:

1. **Confirm scope:** record endpoint, environment, provider account, integration, test tenant, and owner.
2. **Test transport:** verify HTTPS, certificates, listeners, WAF/gateway, and IPv4/IPv6 exposure.
3. **Test valid signatures:** use test secrets/provider sandboxes and fixture payloads to confirm acceptance.
4. **Test invalid signatures:** use invalid fixtures to verify rejection with zero side effects.
5. **Test raw-body behavior:** confirm middleware does not mutate bodies prior to signature verification.
6. **Test timestamps/replay:** send test events with out-of-window timestamps and approved duplicate scenarios.
7. **Test key rotation:** verify new keys, old keys during overlap, and policy-driven revocation.
8. **Test schema/event authorization:** send unsupported event types/versions and confirm no out-of-scope logic runs.
9. **Test tenant isolation:** use two tenant test integrations to verify payloads cannot override tenant mapping.
10. **Test queue/idempotency:** submit identical events sequentially and concurrently; verify side effects obey intended semantics.
11. **Test resource limits:** test within plan bounds to confirm `413`/`429`/timeouts and queue protections.
12. **Test payload URLs:** use a staging mock destination to verify receivers do not fetch private/metadata addresses or follow out-of-policy redirects.
13. **Test logging:** confirm secrets, signatures, tokens, and sensitive raw payloads are absent from logs.
14. **Retest:** verify remediation, retry behavior, and monitoring post-change.

Prefer provider sandboxes, test secrets, synthetic data, and mock services. Never probe real metadata endpoints, flood traffic, or use production secrets to prove a flaw. When providers lack sandboxes, provision isolated test integrations with explicitly approved side effects.

## 20. Documenting findings and remediation priority

Webhook findings should document the endpoint, provider, integration, authentication scheme, key reference (never the key itself), event type, tenant mapping, processing path, evidence, and owner.

| Finding | Potential impact | Remediation guidance |
|---|---|---|
| HTTPS only, no sender verification | Forged requests | Signature verification or appropriate sender auth |
| Computing HMAC over parsed/re-serialized JSON | Discrepancy between verified and processed content | Verify exact raw bytes per provider contract |
| Non-constant-time signature comparison | Timing side-channel leaks under certain conditions | Use constant-time comparison libraries |
| Missing timestamp/event ID checks | Replays and duplicate side effects | Timestamp windows, atomic dedupe, and idempotency |
| Shared secret across multiple tenants | Single key compromise impacts multiple tenants | Dedicated keys and server-side integration mappings |
| Trusting tenant ID from payload | Cross-tenant data corruption | Map tenants from verified configuration |
| Returning 2xx prior to durable persistence | Event loss on process crash | Durable inbox/queue before acknowledging |
| Long synchronous processing | Timeouts and retry storms | Durable queues, timeouts, and workers |
| Auto-fetching URLs inside payloads | SSRF and data exfiltration | Destination allowlists, DNS/redirect controls, and egress policies |
| Logging raw payloads/signatures/secrets | Data and credential leakage | Redaction, metadata logging, and retention |

Prioritize by sender spoofability, event sensitivity, side effects, affected tenant count, downstream privileges, and detection lag. A webhook modifying payments or permissions demands stronger controls than one merely updating telemetry.

## 21. Example: SaaS payment webhooks

A SaaS platform receives events from a payment provider when payments succeed, fail, or subscriptions change. The receiver maintains per-merchant integrations and processes events via a queue.

Designed flow:

1. Provider sends HTTPS requests to a registered endpoint with contract signatures and timestamps.
2. Edge enforces body size limits, rate limits, and routes exclusively to the receiver path.
3. Receiver reads raw body, verifies HMAC using the configured key version, and validates timestamp.
4. Receiver resolves integration/merchant from server-side key mapping; payload tenant fields are ignored as truth.
5. Schema validator verifies event type, version, and required fields.
6. Inbox store persists event ID under a unique constraint alongside minimal payload needed for processing.
7. Once durably persisted, receiver returns `2xx` per provider contract.
8. Worker cross-checks payment status via the official API if reconciliation is required, then updates subscription state idempotently.
9. Audits log integration, event ID, tenant reference, signature outcome, and business result without secrets.

During review, the team used the provider sandbox to send duplicate events, stale timestamps, and invalid signatures. They confirmed forged events were rejected, duplicates did not double-charge or resend notifications, events processed strictly for the proper tenant, and queues retained events during transient worker outages. They also tested key rotation and confirmed payload URLs were never fetched automatically.

## 22. Tracking webhook receiver changes

The webhook surface evolves when adding providers, tenant integrations, event types, secrets, endpoints, schemas, or workers. Monitor:

- New endpoints/routes or exposure changes.
- Changes to provider accounts, signing keys, key IDs, or auth schemes.
- Newly enabled event types/schema versions.
- Integrations created, suspended, rotated, or revoked.
- Changes to timestamp tolerances, dedupe windows, or idempotency logic.
- Changes to body limits, rate limits, timeouts, and queue configurations.
- Handlers beginning to fetch URLs or open new outbound connections.
- Changes to tenant mappings, database write paths, or downstream permissions.
- Changes to log fields, raw payload retention, or DLQ access.
- Changes to provider retry policies or delivery semantics.

Keep webhook contracts, schemas, and policies under version control. Review changes touching authentication, event authorization, tenant mapping, and side effects. Require owners, test deliveries, and offboarding plans upfront for new integrations.

Useful metrics:

- Percentage of webhooks with owners, providers, auth schemes, and key rotation dates.
- Percentage of requests with valid signatures.
- Counts of signature failures, replays, and duplicates per integration.
- Percentage of events durably persisted before `2xx` responses.
- Queue lag, processing latency, retry counts, and DLQ volumes.
- Count of integrations sharing keys or holding overdue key rotations.
- Count of unowned or contractless event types/schemas.
- Count of requests blocked due to body/rate/resource policies.
- Count of payload-triggered outbound requests and approved destinations.

## 23. Common misconceptions

- **"HTTPS proves the request came from the provider."** HTTPS authenticates the receiver and encrypts transit; dedicated sender authentication is still required.
- **"An IP allowlist is enough."** IPs can be shared or change; signatures remain necessary.
- **"A valid signature means the payload is safe."** Senders can be compromised and payloads still require schema/business validation.
- **"Parsing JSON and re-serializing for HMAC verification works fine."** Byte sequences can change; verify over the exact representation signed by the provider.
- **"Timestamps prevent all replays."** Duplicates within the time window remain possible; event IDs and idempotency are still needed.
- **"Webhooks always deliver events exactly once."** Many providers retry under at-least-once semantics.
- **"Returning 2xx upon reading the first byte is sufficient."** Events can be lost if not durably stored.
- **"Tenant ID in the payload identifies the customer."** Tenants must be mapped from verified integrations/keys.
- **"Signed payloads make every URL trustworthy."** Senders can be compromised; URLs still need SSRF controls.
- **"Sharing one secret simplifies operations."** It enlarges blast radius and prevents per-tenant/provider revocation.
- **"Logging full bodies makes debugging easier."** Raw payloads may contain personal data and secrets.
- **"Queues automatically solve duplicates."** Queues do not replace atomic deduplication and idempotent business handlers.

## 24. Webhook receiver review checklist

- [ ] Are all providers, endpoints, integrations, event types, and owners inventoried?
- [ ] Do endpoints enforce HTTPS, proper TLS policies, and appropriate exposure?
- [ ] Are senders verified via signatures, mTLS, or approved mechanisms?
- [ ] Are HMACs/signatures verified over exact raw bytes/canonical inputs per provider contract?
- [ ] Do MAC/signature comparisons use constant-time library functions?
- [ ] Are timestamps, clock drift, replay windows, and event ID deduplication enforced?
- [ ] Are secrets/keys stored securely, isolated per integration, and rotatable/revocable?
- [ ] Are event types, schema versions, content types, and payload limits allowlisted?
- [ ] Are tenants mapped from verified server-side configurations?
- [ ] Are business authorization and object ownership checked prior to side effects?
- [ ] Are duplicate deliveries and concurrent requests handled atomically/idempotently?
- [ ] Are events durably persisted prior to acknowledgment per provider contract?
- [ ] Do queues, retries, backoff, DLQs, and redrives have limits and owners?
- [ ] Do URL/file references in payloads enforce SSRF-safe handling and egress policies?
- [ ] Are rate limits, body/header sizes, timeouts, concurrency, and quotas appropriate?
- [ ] Do responses and logs avoid leaking secrets, signatures, raw payloads, and stack traces?
- [ ] Do audits cover key rotation, integration lifecycles, and event processing?
- [ ] Does testing rely on sandboxes, test keys, test tenants, and synthetic data?
- [ ] Were signatures, replays, dedupe, tenant isolation, and queue behavior retested post-remediation?

## Conclusion

Webhook receivers are entry points for external data and events. By verifying senders with signatures over exact representations, blocking replays and duplicates, managing per-integration keys, validating events/schemas/tenants, persisting events durably prior to acknowledgment, handling business logic idempotently, and constraining outbound actions triggered by payloads, teams reduce the risks of forged requests, repeated processing, cross-tenant access, SSRF, and data leaks across integration flows.
