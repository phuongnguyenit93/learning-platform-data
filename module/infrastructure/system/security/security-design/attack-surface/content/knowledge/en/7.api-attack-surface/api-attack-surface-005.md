# Webhook endpoint: identifying and protecting event receivers

A webhook is a mechanism in which one system sends an HTTP request to another system's endpoint when an event occurs. For example, a payment gateway sends a notification when a transaction completes, a source code management platform sends an event when a new commit is pushed, or a shipping service reports order status. With webhooks, systems can exchange events in near real time without the receiver continuously polling the sender.

A **webhook endpoint** is the HTTP endpoint that receives those notifications. Because the endpoint is typically exposed so that a vendor or external system can invoke it, it becomes part of the API attack surface. A request arriving at the endpoint can trigger state changes, create transactions, update accounts, execute workflows, or ingest data into internal systems. If the application trusts every incoming request, verifies signatures incorrectly, handles duplicates unsafely, or uses event data to call arbitrary addresses, the webhook can become an entry point for event spoofing, request replay, overload, or unauthorized access.

In the `SECURITY_SECURITY_DESIGN_ATTACK_SURFACE` module, webhooks must be inventoried alongside APIs, identities, data flows, trust boundaries, and dependent services. The goal is to know which endpoints receive events, who is authorized to send them, which events are accepted, where data goes, and how to verify that actions are executed exactly once according to business logic.

## 1. How does a webhook endpoint work?

A typical webhook flow comprises these components:

1. **Event producer:** the system originating the event, such as a payment service or SaaS platform.
2. **Webhook delivery service:** the sender-side component that builds the HTTP request, attaches metadata/signatures, and performs retries when needed.
3. **Webhook endpoint:** the receiver's HTTP route, typically exposed over HTTPS.
4. **Verification layer:** verifies the sender source, signature, timestamp, format, and validity of the event.
5. **Processing layer:** records the event, enqueues it, and executes business logic.
6. **Observability:** logs, metrics, alerts, and processing history to track delivery.

Illustrative example request:

```http
POST /webhooks/payment-provider HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Provider-Event-Id: evt_01JEXAMPLE
X-Provider-Timestamp: 1790000000
X-Provider-Signature: v1=REDACTED_SIGNATURE

{"type":"payment.succeeded","data":{"payment_id":"pay_example","amount":250000}}
```

The header names and body structure in the example are purely illustrative. Each provider may specify different header names, signature generation methods, signed payload strings, timestamp formats, algorithm versions, and retry behaviors. You must implement according to the sender's official documentation; never assume a universal format across all webhooks.

Webhooks typically use HTTP POST, though the method, headers, content type, and payload structure depend on the product. Requests may arrive multiple times due to retries, arrive out of order, and arrive later than the actual event. Receivers must be designed for these characteristics.

## 2. Why is a webhook a critical exposure point?

A webhook endpoint sits on the boundary between an external domain and internal applications. Requests can carry data from providers, customers, partners, or other services; that data flows through gateways, applications, and downstream processing components.

Common risks include:

- **Event spoofing:** an actor sends a fabricated request shaped like a legitimate event to trigger unauthorized actions.
- **Replay:** a valid request is captured and re-sent to repeat a transaction or action.
- **Duplicate processing:** a provider retries the same event, yet the receiver creates multiple orders, refunds, or jobs.
- **Out-of-order delivery:** an older update event arrives after a newer event and overwrites current state.
- **Input data abuse:** oversized payloads, invalid schemas, anomalous data, or parser flaw exploitation.
- **Cross-tenant privilege escalation:** an event for one customer or account modifies data belonging to another tenant.
- **Denial of service:** high request volumes, heavy payloads, or retry storms exhaust resources.
- **Secret leakage:** webhook signing secrets, sensitive payloads, or authentication headers appear in logs and tickets.
- **Integration-flow SSRF:** the application receives an event and fetches a URL controlled by the payload or configurator without restricting destinations.

Not every webhook endpoint carries the same risk level. An endpoint receiving purely informational events may have lower impact than one capable of modifying payments, account permissions, deployment state, or infrastructure configuration. Evaluate the privileges an event can trigger, not just the HTTP route.

## 3. Inventorying webhook endpoints

An organization often has webhooks from many sources: SaaS providers, payment systems, CRMs, CI/CD platforms, notification services, partners, and internal applications. Endpoints may be created manually in an admin UI, declared in IaC, or registered dynamically via API. Therefore, do not rely on a single list.

### 3.1. Discovery sources

Combine the following sources within organization-managed scope:

| Source | Information to Look For |
|---|---|
| API gateway, ingress, and reverse proxies | Routes, hostnames, methods, backends, request limits, and authentication policies |
| Repositories and application configs | Webhook routes, middleware, handlers, event types, and related config variables |
| IaC and pipelines | Deployed endpoints, secret references, network rules, and environment configs |
| Provider admin dashboards | Registered webhook URLs, event types, delivery statuses, and secret/key IDs |
| Cloud asset inventory | Load balancers, functions, serverless endpoints, queues, and event-receiving services |
| Logs and monitoring systems | Requests to endpoints, response codes, sender sources, event IDs, and verification errors |
| CMDB and integration catalogs | Owners, business purposes, providers, and dependencies |

When discovering an endpoint in source code or logs, verify whether it is still active and in which environments it is deployed. An old URL string in a repository does not itself prove the endpoint is still exposed; conversely, an endpoint created in a provider UI may not appear in source code.

### 3.2. Information fields to store

Each webhook endpoint should have an inventory record containing:

| Field | Content |
|---|---|
| Webhook ID | Unique identifier in the inventory |
| Endpoint | Hostname, route, HTTP method, and environment |
| Event producer | Provider, application, or sending system |
| Owner | Endpoint-owning team and integration point of contact |
| Business purpose | Purpose and triggered business actions |
| Event types | List of accepted event types |
| Authentication | HMAC, asymmetric signature, mTLS, or authentication mechanism used |
| Secret/key reference | Reference to where secrets or public keys are managed; never store secret values |
| Replay protection | Timestamp, event ID, nonce, or anti-replay mechanism |
| Authorization | How tenant, account, object, and business permissions are checked |
| Network exposure | Public/private, gateway, source restrictions, and rate limits |
| Data classification | Data types and sensitivity level in payloads |
| Processing | Queues, workers, idempotency stores, and target systems |
| Retry behavior | Retry policy, timeouts, and error responses |
| Evidence | Provider docs, configuration, redacted logs, and verification date |
| Lifecycle | Active status, review date, expiration, and revocation procedure |

Never store webhook signing secrets, full tokens, or payloads containing sensitive data in the inventory. Use secret manager references, key IDs, hashes, or non-authenticating metadata.

## 4. Verifying requests: signatures, sender source, and integrity

A public webhook endpoint cannot determine whether a request is legitimate merely by inspecting its URL, IP address, or JSON content. It needs a cryptographic authentication mechanism—or equivalent mechanism supported by the provider—along with payload integrity verification.

### 4.1. HMAC signatures

A common pattern is HMAC: sender and receiver share a secret to generate and verify signatures over defined data. The receiver computes the expected signature from the request and compares it to the received signature. Comparison must use an appropriate constant-time function to avoid leaking timing side channels through standard string equality.

Crucially, you must use the exact **raw request body** and canonical string specified by the provider. If a framework parses JSON and re-serializes it, whitespace, field ordering, encoding, or number formatting may change, causing the signature to no longer match the original content. Never verify a signature against a transformed body.

Illustrative logic pattern for a hypothetical protocol signing a timestamp concatenated with a delimiter and raw body using HMAC-SHA256:

```python
import hashlib
import hmac

def verify_signature(raw_body, timestamp_text, received_signature, secret):
    # The signed_message structure must follow the provider's documentation.
    signed_message = timestamp_text.encode("ascii") + b"." + raw_body
    expected = hmac.new(secret, signed_message, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, received_signature)
```

This is only an example of safe HMAC comparison. Do not copy the `timestamp.body` structure, algorithm, encoding, or signature format to another provider whose documentation specifies otherwise. In production environments, prefer up-to-date official SDKs and inspect how the SDK handles raw bodies, key rotation, and signature versioning.

### 4.2. Asymmetric signatures

Some platforms use asymmetric digital signatures. The sender signs with a private key, and the receiver verifies with a trusted public key or certificate. This avoids sharing a symmetric signing secret, but the receiver must manage key IDs, public key rotation, allowed algorithms, certificate chains, and trust validity windows per the provider's specification.

Never fetch a public key directly from an arbitrary URL supplied in the incoming request and immediately trust it. Key sources must be pinned or verified through the provider's official trust mechanism. If multiple keys are supported during rotation, accept only active key IDs or those within an approved transition window.

### 4.3. Do not use IP allowlists as sole authentication

An IP allowlist can serve as an exposure-reduction layer if the provider publishes stable IP ranges and provides change notifications. However, a source IP does not prove the request content is unmodified, that the event belongs to the right account, or that the request has not been replayed. IP ranges can change, share multi-tenant infrastructure, or traverse proxies.

If using an allowlist:

- Obtain IP ranges from official documentation with an update process.
- Enforce at the appropriate gateway/firewall, avoiding hardcoded stale lists across multiple places.
- Trust proxy headers like `X-Forwarded-For` only when requests arrive from a trusted proxy that strips client-supplied values.
- Still verify signatures and business authorization on every request.

Never rely on a header that clients can forge as evidence of a trusted sender source.

## 5. Replay protection and handling duplicate deliveries

A valid signature proves the request was created by the key holder and matches the signed payload. However, a valid request can still be replayed if captured by an attacker or retried by the system. Therefore, distinguish replay protection from idempotency.

### 5.1. Timestamps and acceptance windows

If the provider signs a timestamp, the receiver must verify the timestamp falls within an allowed time window, accounting for reasonable clock skew. Too wide a window increases how long a stolen request can be replayed; too narrow a window can reject legitimate requests due to latency or clock drift.

Timestamps only bound the age of a request. They do not prevent the same request from being re-sent multiple times within the valid window. Event IDs, nonces, or deduplication mechanisms are also required.

### 5.2. Event IDs and idempotency

Providers usually issue a stable event ID per event. The receiver should persist this ID alongside processing state with a unique constraint in the data store so two workers cannot concurrently process the same event. Recording the event ID and creating the job should be atomic or have equivalent recovery semantics.

Idempotency means reprocessing the same event creates no unintended additional business side effects. For example, receiving `payment.succeeded` again must not credit an account twice or fulfill an order a second time. Store states such as `received`, `processing`, `processed`, or `failed` with timestamps and correlation IDs.

Do not rely solely on transient caches or single-instance memory for deduplication; when an application runs multiple instances or restarts, that state can be lost. Persist state durably for a retention window aligned with retry windows and business requirements.

### 5.3. Out-of-order events

Webhooks can arrive delayed or out of order. If an older `subscription.updated` event arrives after a newer one, the application must not overwrite newer state with stale data. Use sequence numbers, event creation timestamps, object versions, or fetch current state from the provider's official API.

Event creation time alone is not always sufficient to determine absolute ordering; rely on versioning mechanisms or business domain rules. Log skipped stale events for investigation.

## 6. Authentication does not replace business authorization

A valid signature shows the request came from the key holder, but it does not mean every event type or action is permitted. The endpoint must verify the event belongs to the exact integration, tenant, merchant account, project, or object represented by the endpoint configuration.

For example, a SaaS platform sends a valid webhook for tenant A. If the handler blindly trusts `tenant_id` in the payload without reconciling against the integration configuration and internal objects, the event could modify tenant B's data. This is a business-layer authorization flaw despite a valid signature.

Required checks:

- The endpoint or integration ID maps to the correct tenant and provider account.
- The event type is in the allowlist registered for that integration.
- Objects referenced in the payload belong to the corresponding tenant or account.
- Business state permits the requested transition.
- Monetary amounts, units, currencies, account IDs, or resource IDs are reconciled against internal records when needed.
- An event cannot grant additional privileges, change ownership, or perform actions outside integration scope.

Do not treat the payload as the sole source of truth for high-impact decisions if state can be re-verified via the provider's official API. For example, before executing a critical financial action, the application can cross-check transaction ID, amount, currency, and payment status over an authenticated API channel.

## 7. Safe payload processing

Even after verifying signatures and request conditions, continue treating the payload as untrusted external input. A signature proves source and cryptographic integrity, not that the content is business-valid or safe for every downstream component.

Critical controls:

1. Accept only the specified HTTP methods and content types.
2. Bound body size, headers, JSON depth, element counts, and processing time.
3. Validate schema, data types, lengths, enums, and required fields.
4. Handle unknown fields under a compatibility policy; never automatically execute or map arbitrary fields onto internal models.
5. Normalize and validate IDs, URLs, filenames, and strings before use.
6. Never interpolate payload values directly into SQL queries, OS commands, templates, or file paths.
7. Never fetch URLs supplied in payloads without SSRF controls and egress policies.
8. Bound event counts, rates, and concurrent jobs.
9. Never return stack traces, secrets, or internal details in error responses.

### 7.1. Preventing SSRF via event data

Some webhooks contain URLs pointing to resources, images, documents, or follow-up callbacks. If a handler automatically fetches these URLs, an actor could abuse it to make the server call internal addresses, metadata services, or unexposed systems.

If business logic genuinely needs to retrieve a resource from a URL:

- Allow only approved schemes and hostnames.
- Block loopback, private, link-local, multicast, and non-publicly routable ranges per policy.
- Handle DNS resolution and redirects carefully; re-validate destinations after every redirect and defend against DNS rebinding.
- Limit ports, timeouts, download sizes, and content types.
- Execute fetches through an isolated service with minimal network privileges.
- Never send internal credentials or arbitrary authentication headers to external URLs.

If fetching the URL is unnecessary for event handling, keep the URL purely as reference data and do not access it automatically.

## 8. Webhook ingestion and processing architecture

A resilient architecture typically decouples ingestion/verification from heavy business processing:

```mermaid
flowchart LR
    Provider["Event provider"] --> Edge["HTTPS Gateway / WAF"]
    Edge --> Verify["Webhook receiver\nValidate method, size, signature"]
    Verify --> Dedup["Event ID / Idempotency store"]
    Dedup --> Queue["Durable queue"]
    Queue --> Worker["Async worker\nSchema + business authorization"]
    Worker --> App["Application services"]
    Verify --> Logs["Redacted logs and metrics"]
    Worker --> Logs
```

Recommended flow:

1. The gateway accepts HTTPS, enforces request limits, and logs safe metadata.
2. The receiver validates method, content type, size, and verifies the signature against the raw body.
3. The receiver validates timestamp, event ID, and duplicate state.
4. Valid requests are persisted durably or pushed onto a durable queue with necessary metadata.
5. Only after the event is safely persisted does the endpoint return a success response per the provider's contract.
6. Workers validate schemas and business permissions, execute idempotent operations, and update state.
7. Errors are classified and retried with control or routed to a dead-letter queue for investigation.

Do not return `2xx` before the event is durably stored if returning success causes the provider to stop retrying. If the application processes synchronously, set appropriate timeouts and resource limits; do not leave requests hanging while waiting on multiple downstream services.

### 8.1. Retries and response codes

Providers may retry upon timeouts or specific status codes. Exact rules vary by platform. Understand which codes trigger retries, retry intervals, retry caps, and how to inspect failed deliveries.

- Return success once the event is accepted and stored per contract.
- Return a transient error when safe storage fails and you want the provider to retry, if supported by the contract.
- Return a client error when the request is invalid or signature verification fails per provider guidance, avoiding infinite retry loops.
- Do not disclose signature verification details or internal configuration in responses.
- Provide a manual replay workflow from dashboards/queues with access control and idempotency.

Do not assume all providers treat `4xx` and `5xx` identically. Record actual retry policies in the inventory and runbooks.

## 9. Secret management and integration lifecycle

Webhook secrets are authentication credentials. If a secret leaks, an actor can forge valid requests until it is revoked or replaced. Manage secret lifecycles just like API keys.

- Generate secrets using a cryptographic random generator and use separate secrets per endpoint or integration when possible.
- Store them in a secret manager; never commit them to repositories, images, public manifests, or operational docs.
- Grant secret read access only to the receiver components that need it.
- Never log full secrets or full signatures in logs, metrics, traces, or tickets.
- Maintain a rotation workflow with transition windows and old-secret revocation.
- Track key IDs/versions to know which key an endpoint uses for verification.
- When retiring an integration, unregister the webhook with the provider, revoke secrets, and remove obsolete routes or network rules.

During rotation, simultaneously accepting old and new secrets for a brief window may be necessary if required by the provider. Bound this window, monitor key IDs, and remove the old secret once the sender confirms migration to the new key.

## 10. Protecting endpoints against abuse and denial of service

A public endpoint can receive spoofed requests, oversized payloads, or traffic spikes. Protections must align with provider retry capabilities so legitimate integrations are not disrupted.

- Enforce request body and header limits sized to the largest valid payload.
- Apply rate limits by endpoint, integration, or verified source; do not rely solely on IP if the provider uses shared infrastructure.
- Limit concurrency, processing duration, and queue ingestion rates.
- Use bounded queues with backpressure and dead-letter handling.
- Track invalid signature rates, duplicate requests, malformed payloads, retries, and queue backlogs.
- Use circuit breakers or processing deferral when downstream services degrade.
- Preserve the ability to ingest valid events while workers process slowly.
- Configure alerts for abnormal traffic, source changes, unknown event types, or error spikes.

IP allowlists, WAFs, and bot protection can provide supplementary mitigation, but do not replace signatures, replay protection, and authorization. WAF rules must avoid false-positive blocking of valid payloads or modifying the request body prior to signature verification.

## 11. Logging, monitoring, and investigation

Webhooks require end-to-end traceability from received request to processed event and final business action. Logs must support investigation without becoming a store for secrets or unnecessary personal data.

Record:

- Webhook ID, integration ID, event ID, and correlation ID.
- Receive time, event creation time if present, and processing duration.
- Event type, schema version, and verification status.
- Key ID or secret version reference—never the secret value.
- Anti-replay and idempotency outcomes.
- Response code, retry count, queue status, and worker status.
- Business processing result at a safe metadata level.
- Categorizable error codes without secret payloads.

Avoid logging full bodies, `Authorization` headers, full signatures, cookies, or sensitive personal data. If payloads must be retained for investigation, enforce encryption, access controls, retention limits, and formal access procedures; consider storing redacted versions.

Useful alerts include rising invalid signature rates, out-of-window timestamps, unusual duplicate event IDs, unregistered event types, rising processing failures, sustained queue backlogs, latency threshold breaches, and endpoints still receiving requests after integration revocation.

## 12. Example: payment webhook

An online store registers `POST /webhooks/payment-provider` to receive payment events. When the provider sends `payment.succeeded`, the application must update the order and trigger fulfillment.

A safe processing flow looks like:

1. The gateway accepts the HTTPS request and enforces body size limits.
2. The receiver extracts the raw body along with signature and timestamp headers.
3. The receiver verifies the signature per the provider's SDK/documentation.
4. The receiver checks the timestamp is within the allowed window and confirms the event ID has not been processed.
5. The receiver writes the event to durable storage and marks the event ID via deduplication constraints.
6. The receiver returns a success response only after durable persistence.
7. The worker validates event type, merchant/account, payment ID, order ID, amount, currency, and current state.
8. The worker cross-checks payment status via the provider's API if business rules require additional confirmation.
9. The worker updates the order idempotently and logs a correlation ID for traceability.

If the provider re-sends the same event ID, the receiver recognizes the event already exists and performs no duplicate business action. If events arrive out of order, the worker uses state or versioning to avoid regressing an order from a newer state to an older state.

Review questions for this endpoint:

- Can only the registered provider generate accepted events?
- Are secrets or public keys managed and rotated?
- Could a replayed valid request create duplicate orders or transactions?
- Could an event update an order belonging to another merchant or customer?
- Could a payload trick a worker into calling arbitrary URLs or unsafely processing files?
- When the queue or order system goes down, does the endpoint still persist events and handle retries properly?
- When retiring the integration, are routes, secrets, and webhook registrations fully revoked?

## 13. Controlled webhook testing

Testing must be conducted on authorized endpoints and integrations, preferring staging environments or provider sandbox endpoints. Use test secrets and mock payloads; avoid real payment or personal data when unnecessary.

Cases to verify:

| Test Case | Expected Result |
|---|---|
| Valid signature and valid timestamp | Request is verified and accepted |
| Invalid or missing signature | Request is rejected; no business impact |
| Body modified after signing | Verification fails |
| Timestamp too old or outside future tolerance | Request is rejected per policy |
| Already-received event ID | No duplicate business impact is executed |
| Unregistered event type | No action outside allowlist is executed |
| Mismatched tenant/resource ID | No access or modification to another tenant's data |
| Malformed schema or oversized payload | Controlled rejection without exhausting resources |
| Queue or downstream service temporarily unavailable | Event is not lost; retry/queue handles per design |
| Secret during rotation window | Only authorized key versions are accepted |
| Revoked endpoint | New requests cannot trigger business logic |

Do not attempt to replay real requests or alter production payment states without explicit scope, test data, and approval. Record timestamps, endpoints, test event IDs, outcomes, and redacted evidence.

## 14. Common mistakes

- **Believing an unguessable URL is enough protection:** URLs can leak via logs, configuration history, or third parties.
- **Checking source IP only:** IPs do not prove payload integrity or business authorization of the event.
- **Parsing JSON before verifying the signature on transformed data:** this can check a different byte sequence than what the sender signed.
- **Inventing a custom signature format:** differences in canonicalization, timestamps, or encoding easily introduce verification bugs.
- **Lacking replay protection:** valid requests can be re-sent inside or outside retry windows.
- **Assuming a valid signature means the event is authorized:** tenant, event type, and business state checks are still required.
- **Not handling duplicate deliveries:** retries can create duplicate transactions or actions.
- **Returning success before storing the event:** the provider may stop retrying while the receiver drops the request.
- **Running heavy business logic on the request thread:** prone to timeouts and retry storms.
- **Trusting URLs inside payloads:** can create SSRF if workers fetch resources without destination restrictions.
- **Logging full payloads and secrets:** increases exposure of sensitive data and credentials.
- **Forgetting to revoke old endpoints:** unused routes and secrets may remain callable.

## 15. Self-check

1. Why must public webhook endpoints verify signatures over the raw request body?
2. What does a valid signature prove, and what does it not prove regarding business authorization of an event?
3. How do timestamps and event IDs support anti-replay and duplicate-processing prevention? Do they solve the same problem or different problems?
4. Why should a receiver durably persist an event before returning a success response to the provider?
5. How can a payload containing a URL to fetch create SSRF risk, and what restrictions are needed?
6. Which fields should be recorded in a webhook inventory to track endpoints, owners, secret references, and related business actions?
7. When retiring a provider integration, which components must be revoked to close the exposure completely?

Once you can answer these questions, you can inventory webhook endpoints as API entry points, define trust boundaries between senders and receivers, verify source and integrity, prevent replay and duplicate processing, enforce business authorization, and manage integration lifecycles. This provides the foundation for maintaining an API attack surface that remains observable, testable, and manageable as systems or providers evolve.
