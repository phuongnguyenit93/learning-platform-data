# Webhook Authentication with HMAC or Signatures

A webhook is a mechanism for one system to send event notifications to an endpoint on another system. For example, a payment provider sends `payment.succeeded`, a shipping service sends `shipment.updated`, or a SaaS system invokes a callback when a task completes. Because webhook endpoints typically receive requests over the network from external systems, the receiver must verify the sender's origin and payload integrity before executing business logic.

Two common approaches to webhook authentication are **HMAC with a shared secret** and **asymmetric digital signatures**. With HMAC, the sender and receiver share a secret and compute a message authentication code over the specified data. With asymmetric signatures, the sender signs with a private key and the receiver verifies with a public key. Both approaches detect modified payloads and requests lacking a valid signature; they do not encrypt payloads on their own, do not prevent replay on their own, and do not replace tenant/object-level authorization.

In API Security, a webhook must be handled as an API endpoint with its own trust boundary. The server must verify the signature over the exact data received, check the timestamp/delivery ID, map the key to the right integration, validate the event type and tenant, and only then persist or perform side effects. A JSON payload containing a field such as `source: "trusted-provider"` must never be treated as proof of sender origin.

## 1. Inbound and outbound webhooks

Webhooks operate in two directions with different security responsibilities:

| Flow | Who sends? | Who verifies the signature? | Primary goal |
|---|---|---|---|
| Inbound webhook | Provider/partner calls the system's API | Receiving system | Prove the request came from the configured sender and the payload was not modified |
| Outbound webhook | The system sends events to a subscriber URL | Receiving system on the partner side | Allow the receiver to verify events issued by the system |

Inbound example: A Payment Provider sends a payment event. The Payment API needs to verify the provider's signature before marking an invoice as paid.

Outbound example: The Order Service sends `order.shipped` to a webhook URL registered by a tenant. The Order Service needs to sign the payload with the subscription's dedicated secret so the receiver can verify the origin and content.

Both flows may use the same cryptographic principles, but key lifecycle, retries, URL validation, and endpoint ownership differ. The chosen provider's documentation is always the authoritative source for algorithms, headers, canonical payloads, and key rotation; never replace a provider's protocol with a custom variant.

## 2. How do HMAC and asymmetric signatures differ?

### HMAC with a shared secret

HMAC (Hash-based Message Authentication Code) combines a secret with a cryptographic hash function, commonly SHA-256. Both the sender and receiver possess the secret and can therefore compute and verify the same MAC.

Advantages:

- Easy to implement with good performance.
- Well suited for webhooks between two systems that have an established trust relationship and can exchange secrets securely.
- The receiver does not need to store a private/public key pair.

Limitations:

- Both sender and receiver are capable of generating a valid signature because both hold the secret.
- If the secret is exposed on either side, an attacker can forge webhooks.
- Difficult to scale when many receivers need to verify events without being granted permission to sign events.

HMAC proves that the sender has access to the secret; it does not provide non-repudiation like an asymmetric signature model under appropriate conditions.

### Asymmetric digital signatures

The sender signs with a private key. The receiver only needs the corresponding public key to verify. Common algorithms depending on the protocol include Ed25519, ECDSA, or RSA-PSS.

Advantages:

- The receiver does not hold the private key and cannot create signatures on the sender's behalf.
- A single public key can be distributed to many receivers.
- Well suited when multiple consumers need to verify events issued by a single publisher.

Limitations:

- Managing key pairs, key IDs, rotation, and trust stores is more complex.
- The public key must be verified as coming from a trusted source; never fetch an arbitrary key from a URL supplied by the request.
- Signature verification still does not prevent replay without timestamps, nonces, or deduplication.

| Criterion | HMAC | Asymmetric signature |
|---|---|---|
| Key used to sign | Shared secret | Private key |
| Key used to verify | Same shared secret | Public key |
| Can the receiver generate a valid signature? | Yes | No, if it only holds the public key |
| Key distribution | Secret must be protected on both sides | Distribute public key, protect private key at the sender |
| Best suited for | Bilateral integrations, limited number of receivers | Publisher with many receivers or separation of signing and verification privileges |
| Primary risk | Secret exposed on either side | Private key compromise or forged public key trust |

Choose the algorithm based on the provider's protocol, key management capabilities, and trust model. Never choose a weaker algorithm simply because a library is readily available, and never unilaterally change a partner's algorithm.

## 3. What signatures protect and what they do not protect

A valid signature proves that the signed data was not altered after signing and that the signer had access to the corresponding key. However, a signature does not provide every security property:

- **No encryption:** an observer can still read the payload unless the data is protected by TLS or a separate encryption mechanism.
- **No built-in replay protection:** a valid captured request can be replayed.
- **No automatic tenant scoping:** a valid key must be mapped to a specific integration/tenant and the payload must match that scope.
- **Does not prove business validity of the event:** a provider may sign a valid event, yet local state may have changed or the event may no longer be permitted to apply.
- **No built-in protection against duplicate delivery:** the sender may retry the same event multiple times.
- **Does not replace transport authentication or API authorization:** TLS, workload identity, function/object policies, and auditing are still required by the architecture.

Therefore, a proper workflow does not stop at `verifySignature() == true`. After cryptographic verification, the receiver must also check the timestamp, delivery ID, integration state, event type, tenant, object reference, and business state.

## 4. Signing the exact raw request body

One of the most common mistakes is for the receiver to parse JSON and re-serialize it before computing the HMAC. The same JSON object can be represented by different byte sequences:

```json
{"event":"invoice.paid","amount":1200}
```

```json
{
  "amount": 1200,
  "event": "invoice.paid"
}
```

Both payloads carry the same logical data, but their bytes differ due to field ordering and whitespace. If the sender signs the raw bytes while the receiver signs re-serialized JSON, the digests will not match.

Principles:

- The sender signs the exact bytes transmitted over HTTP.
- The receiver captures the raw body bytes before deserialization.
- Both sides agree on encoding, component ordering, separators, and signature version.
- Do not trim, alter newlines, change charsets, or apply custom canonicalization before verification.
- Gateways, proxies, and middleware must not mutate the body before the verifier unless the protocol explicitly defines canonicalization.
- Limit body size before reading the entire payload into memory.

If a provider specifies signing a canonical string containing a timestamp, method, path, or specific headers, the receiver must construct that exact string according to the provider's documentation. Never assume all webhooks sign only the body.

## 5. Illustrative HMAC format example

A custom-designed protocol might define the following headers:

```http
X-Webhook-Key-Id: whk_2026_02
X-Webhook-Timestamp: 1794992400
X-Webhook-Id: delivery-8f31
X-Webhook-Signature: v1=4f9a...hex-digest...
Content-Type: application/json
```

This example uses the signing string:

```text
v1:{timestamp}:{delivery_id}:{raw_body_bytes}
```

and the MAC:

\[
MAC = HMAC\text{-}SHA256(secret, signed\_payload)
\]

Illustrative sender in Python:

```python
import hashlib
import hmac
import time

timestamp = str(int(time.time()))
delivery_id = "delivery-8f31"
raw_body = b'{"event":"invoice.paid","invoiceId":"inv-123"}'

signed_payload = (
    b"v1:" + timestamp.encode("ascii") + b":"
    + delivery_id.encode("ascii") + b":" + raw_body
)
digest = hmac.new(secret, signed_payload, hashlib.sha256).hexdigest()
signature_header = "v1=" + digest
```

This is only an illustrative protocol to explain the principle. Sender and receiver must agree on the exact version, header names, encoding, algorithm, digest representation, and signed components. When integrating with a provider, use that provider's exact algorithm, headers, and canonical payload.

`Key-Id` is a selector for looking up a registered key; it is not proof of authentication. `Timestamp` bounds the age of the request. `Delivery-Id` identifies the same event across multiple retries. In this example, both the timestamp and delivery ID are included in the signed string. If the delivery ID were only an unsigned header, an attacker could change the ID to bypass deduplication while keeping a valid body. A real protocol must sign the delivery ID or rely on an event ID inside the signed payload. If the same key is used across multiple endpoints or methods, consider including the method, path/endpoint ID, and audience in the canonical payload so signatures cannot be reused on another route; only do so according to the format agreed upon with the sender.

## 6. Verifying HMAC in Java

The example below uses Java 17, HMAC-SHA256, and hexadecimal digest encoding. The secret must be retrieved from a secret manager based on the server-mapped integration/key ID; never take the secret from the payload or URL.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Instant;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

final class WebhookHmacVerifier {
    private static final long TOLERANCE_SECONDS = 300;
    private static final int SHA256_BYTES = 32;

    void verify(
            byte[] rawBody,
            String timestampHeader,
            String deliveryId,
            String signatureHeader,
            byte[] secret,
            Instant now) {

        if (rawBody == null || rawBody.length > 1_000_000) {
            throw new InvalidWebhookException();
        }

        long timestamp;
        try {
            if (timestampHeader == null
                    || !timestampHeader.matches("[0-9]{1,12}")) {
                throw new NumberFormatException();
            }
            timestamp = Long.parseLong(timestampHeader);
        } catch (NumberFormatException ex) {
            throw new InvalidWebhookException();
        }

        long nowSeconds = now.getEpochSecond();
        if (timestamp < nowSeconds - TOLERANCE_SECONDS
                || timestamp > nowSeconds + TOLERANCE_SECONDS) {
            throw new InvalidWebhookException();
        }

        if (signatureHeader == null
                || !signatureHeader.startsWith("v1=")) {
            throw new InvalidWebhookException();
        }

        if (deliveryId == null
                || !deliveryId.matches("[A-Za-z0-9._-]{1,200}")) {
            throw new InvalidWebhookException();
        }

        byte[] supplied;
        try {
            supplied = HexFormat.of().parseHex(
                    signatureHeader.substring(3));
        } catch (IllegalArgumentException ex) {
            throw new InvalidWebhookException();
        }

        if (supplied.length != SHA256_BYTES) {
            throw new InvalidWebhookException();
        }

        byte[] prefix = ("v1:" + timestampHeader + ":" + deliveryId + ":")
                .getBytes(StandardCharsets.US_ASCII);
        byte[] signedPayload = new byte[prefix.length + rawBody.length];
        System.arraycopy(prefix, 0, signedPayload, 0, prefix.length);
        System.arraycopy(rawBody, 0, signedPayload, prefix.length,
                rawBody.length);

        byte[] expected = calculateHmac(secret, signedPayload);
        if (!MessageDigest.isEqual(expected, supplied)) {
            throw new InvalidWebhookException();
        }
    }

    private byte[] calculateHmac(byte[] secret, byte[] payload) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(secret, "HmacSHA256"));
            return mac.doFinal(payload);
        } catch (GeneralSecurityException ex) {
            throw new IllegalStateException("HMAC unavailable", ex);
        }
    }
}
```

This is a baseline example and must be adapted to the actual protocol:

- `TOLERANCE_SECONDS` must follow policy/provider requirements and have a configurable upper bound.
- `rawBody` should be size-limited at the gateway/server before being read into memory.
- `Key-Id` must be verified and mapped to the secret of the right integration.
- Timestamp and raw body must be signed using the sender's exact canonical format.
- The secret must have sufficient entropy and be stored in a secret manager.
- After verification, durable delivery deduplication must be performed before any side effect.
- Verification failures should return a generic response; do not disclose key existence or internal details.

The example uses `MessageDigest.isEqual` to compare byte arrays, avoiding standard string comparisons that may short-circuit at different positions. Never log secrets, raw signatures, or sensitive payloads.

## 7. Verifying asymmetric signatures

With digital signatures, the sender creates a signature using its private key over the canonical payload. The receiver retrieves a trusted public key, verifies the signature, and only then processes the event.

Ed25519 example in Java:

```java
import java.security.PublicKey;
import java.security.Signature;

boolean verifyEd25519(
        PublicKey trustedPublicKey,
        byte[] signedPayload,
        byte[] signatureBytes) {
    try {
        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(trustedPublicKey);
        verifier.update(signedPayload);
        return verifier.verify(signatureBytes);
    } catch (GeneralSecurityException ex) {
        throw new InvalidWebhookException();
    }
}
```

The public key in the example must come from a securely configured trust store or key registry. Never fetch an arbitrary public key URL from the request body/headers to verify with; an attacker can substitute a key they control.

If the provider publishes a JWKS or key rotation endpoint, use the configured hostname/issuer, verify TLS, and cache keys according to official guidance. `kid` only selects a key within an already trusted key set. Never accept an algorithm chosen by the request; the verifier must enforce an allowlist of algorithms and corresponding key types.

For RSA/ECDSA, match the exact padding/curve/hash and signature encoding specified by the provider. For example, RSA-PSS and RSA PKCS#1 v1.5 are different schemes; never interchange them. For ECDSA, pay attention to whether the signature format is DER or raw `r || s` per the contract.

## 8. Preventing replay with timestamps and delivery IDs

An attacker can record a valid webhook and send it again. The signature remains valid because neither the payload nor the signature changed. Two layers are commonly used to mitigate this risk:

1. **Timestamp tolerance:** accept only signatures created within a bounded time window.
2. **Delivery ID/nonce deduplication:** do not reprocess a delivery that has already been accepted.

Example 5-minute tolerance:

\[
|now - timestamp| \leq 300\ seconds
\]

The 5-minute figure is illustrative only. Choose the window based on clock drift, network latency, provider retry schedule, and signature lifetime. Sender and receiver clocks must be synchronized.

The timestamp must be included in the signed content. If the timestamp is merely an unsigned header, an attacker can alter it to extend the replay window. A timestamp alone is also insufficient: an old request can still be replayed within the active tolerance window.

The delivery ID must remain stable across retries of the same event. If the sender generates a new ID for every retry, the receiver will not recognize it as the same event. If the provider includes both `event_id` and `delivery_id`, clearly determine which ID remains stable across retries and use the appropriate field for deduplication.

## 9. Storing delivery IDs atomically

A webhook inbox can be stored with a unique key on integration and delivery ID:

```sql
CREATE TABLE webhook_inbox (
    integration_id UUID NOT NULL,
    delivery_id VARCHAR(200) NOT NULL,
    event_type VARCHAR(120) NOT NULL,
    payload_hash VARCHAR(64) NOT NULL,
    received_at TIMESTAMP NOT NULL,
    processed_at TIMESTAMP NULL,
    processing_status VARCHAR(30) NOT NULL,
    PRIMARY KEY (integration_id, delivery_id)
);
```

Once the signature is valid:

1. Compute a payload hash to detect cases where the same ID carries a different body.
2. Insert the inbox record inside a transaction with a unique constraint.
3. Write the event/outbox command in the same transaction if asynchronous processing is required.
4. Commit before returning a success acknowledgement.
5. If the ID already exists with the same hash, treat it as a duplicate delivery; do not run side effects again.
6. If the ID already exists with a different hash, do not overwrite; quarantine and raise an alert.

Do not use a `SELECT`-then-`INSERT` check without a unique constraint. Two concurrent requests can both see that the ID does not exist yet and both execute the business logic. A unique constraint is the final atomic safeguard.

Retain deduplication records longer than the sender's maximum retry window and the timestamp acceptance window. A cache can improve speed, but it should not be the sole source of truth if it can lose data or evict records prematurely.

## 10. Replay protection, duplicate delivery, and idempotency

These three related concepts are not synonymous:

- **Replay protection:** prevents old requests from being accepted again beyond or within the time window.
- **Duplicate delivery handling:** recognizes when a sender redelivers the same event due to retries or missed acknowledgements.
- **Idempotency:** ensures repeated processing does not create additional side effects or unexpected divergent outcomes.

Webhooks typically have at-least-once semantics. A sender may retry if the receiver times out after persisting the event. A worker may also crash after calling a payment provider but before marking the event as processed. Therefore, idempotency is needed at both the inbox and business/downstream layers.

For example, with `payment.succeeded`, do not only mark the delivery ID as processed. Enforce a unique constraint on the provider transaction ID or business idempotency key so funds are never credited or ledger entries recorded twice.

Never claim exactly-once semantics solely because signatures and delivery IDs are used. Networks, queues, and workers can redeliver messages; the practical goal is at-least-once delivery with idempotent side effects.

## 11. Mapping keys to the right integration and tenant

Each secret/public key must belong to a registered integration or sender. The receiver needs a server-side mapping:

```text
key_id -> provider/integration -> tenant_id -> allowed_event_types
```

Do not select the tenant or secret based on a `tenantId` inside the JSON body. The payload may carry a tenant reference for cross-checking, but the authoritative source must be the verified integration.

After verification:

- Verify that the integration is active and has not been revoked or offboarded.
- Verify that the event type is in the integration's allowlist.
- Verify that the event schema/version is supported.
- Verify that object references belong to the right tenant.
- Verify that the action/event is valid for the current business state.
- Verify that the provider account, merchant, subscription, or customer reference matches the integration.

A key used for `invoice.paid` must not automatically be permitted to emit `tenant.deleted` or `user.role_changed`. Keys can be separated by endpoint or event group to limit blast radius if a secret is compromised.

## 12. Key rotation and revocation

Webhook keys can leak through configurations, logs, support tickets, or partner hosts. A rotation/revocation procedure is required:

1. Generate a new key using a cryptographically secure random generator or generate a key pair in an HSM/KMS.
2. Store the new key in the secret manager/key registry and assign a new `key_id`.
3. Configure the sender to sign with the new key; the receiver may accept both old and new keys during an approved short overlap window.
4. Verify a test delivery using the new key.
5. Revoke the old key after migration completes, or immediately if the key is compromised.
6. Verify that requests using the old key are rejected.
7. Audit the actor, integration, key ID, timestamp, and outcome.

For HMAC, raw secrets must never be stored in source code, public configuration files, or plaintext databases. Store only an appropriate secret reference/hash and retrieve the secret value via a secret manager. For asymmetric signatures, the private key stays solely with the sender; the receiver manages public keys and trust metadata.

Do not try every key in the system when `key_id` does not exist. Key lookup must be scoped to the identified integration/endpoint and must not create an oracle revealing which keys are active.

## 13. Inbound webhooks in Spring: verify before processing

The controller must receive raw body bytes so the verifier operates on the exact content:

```java
@RestController
@RequestMapping("/webhooks")
@RequiredArgsConstructor
class ProviderWebhookController {
    private final WebhookKeyResolver keyResolver;
    private final WebhookHmacVerifier verifier;
    private final WebhookInboxService inboxService;

    @PostMapping(
            path = "/provider",
            consumes = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<Void> receive(
            @RequestHeader("X-Webhook-Key-Id") String keyId,
            @RequestHeader("X-Webhook-Timestamp") String timestamp,
            @RequestHeader("X-Webhook-Id") String deliveryId,
            @RequestHeader("X-Webhook-Signature") String signature,
            @RequestBody byte[] rawBody) {

        WebhookKey key = keyResolver.requireActiveKey(keyId);
        verifier.verify(rawBody, timestamp, deliveryId, signature,
                key.secretBytes(), Instant.now());

        inboxService.acceptOnce(
                key.integrationId(), deliveryId, rawBody);
        return ResponseEntity.accepted().build();
    }
}
```

This is a skeleton example; add imports, exception mapping, and production configuration. `WebhookKeyResolver` must scope the key ID to the endpoint/integration. `acceptOnce` must insert the inbox record with a unique constraint and persist the event/outbox durably within a transaction. Never just `SELECT` then `INSERT`.

Enforce a body size limit at the gateway and server before reading the entire `byte[]`; otherwise, very large payloads can exhaust memory even when the signature is invalid. Rate limits, timeouts, and concurrency limits are also required on the endpoint.

After the event is durably persisted, a worker can parse the JSON, validate the schema, verify tenant/object ownership, and execute business logic. If processing synchronously, every step needs clear transactionality/idempotency and must not cause side effects before signature verification.

## 14. Response handling and acknowledgement

Webhook receivers typically need to respond quickly so the sender does not retry prematurely. The inbox pattern enables acknowledging right after the event is durably stored:

| Case | Recommended behavior |
|---|---|
| Valid signature, new delivery ID, inbox commit succeeds | Return `2xx` |
| Valid signature, delivery ID already exists with matching payload hash | Do not reprocess; return `2xx` per duplicate policy |
| Same delivery ID with different payload hash | Do not overwrite; quarantine/alert and reject per contract |
| Invalid signature or timestamp outside tolerance | Reject; create no inbox record or side effect |
| Database/inbox temporarily unavailable | Return a retryable error such as `5xx`; do not report success before durable storage |
| Unsupported event type | Record per policy; do not execute business logic and avoid infinite retries |

Do not return `2xx` before the event is durably persisted if the system relies on sender retries to guarantee delivery. Conversely, do not keep an HTTP request open while generating long reports or workflows. Returning an acknowledgement after commit and processing asynchronously is generally easier to control.

## 15. Outbound webhooks: sign events before sending

When the system sends webhooks to subscribers, events should be created within the same business transaction using the outbox pattern:

```text
Business transaction:
  update order status = SHIPPED
  insert outbox event order.shipped
  commit

Webhook dispatcher:
  load pending event
  resolve active subscription and key version
  serialize canonical raw payload
  sign payload
  send over HTTPS
  record attempt and result
```

The sender must:

- Generate an event ID that remains stable across retries.
- Sign the exact bytes being transmitted.
- Include the timestamp and signature version per the contract.
- Use a dedicated secret per subscription/tenant or a managed key pair.
- Verify the receiver's TLS certificate and hostname.
- Never send internal tokens, cookies, or service credentials in webhook headers.
- Include only necessary fields; avoid putting excessive sensitive data into the payload.
- Log attempts, status, and latency without logging secrets or sensitive raw payloads.

Timestamps/signatures may be regenerated for each attempt if the protocol requires a fresh timestamp; the event ID must still remain unchanged so the receiver can deduplicate. Retry behavior must match the contract agreed between both parties.

## 16. Protecting callback URLs against SSRF

Outbound webhooks are often sent to URLs configured by tenants or partners. If the server connects to arbitrary URLs, an attacker can abuse the dispatcher to reach localhost, private networks, cloud metadata, or management endpoints.

Required controls:

- Allow only required schemes, typically HTTPS; restrict ports per policy.
- Verify endpoint ownership/registration according to the product's workflow.
- Resolve DNS and block loopback, private, link-local, multicast, and disallowed metadata/infrastructure ranges.
- Mitigate DNS rebinding via an egress proxy or by pinning the validated IP to the actual connection.
- Disable redirects by default; if redirects are required, revalidate scheme, host, IP, and port on every hop.
- Never forward signing secrets or sensitive headers to a different origin.
- Enable TLS hostname verification; never ignore certificate errors.
- Set connect/read timeouts, response body limits, and concurrency/egress budgets.
- Enforce network egress policies so the dispatcher cannot reach the control plane, databases, or management networks.

Do not use `Origin` or CORS to protect outbound callbacks. This is server-to-server traffic; CORS does not stop a dispatcher from connecting to internal addresses.

## 17. Retries, backoff, and resource limits

Webhook delivery often requires retries when a receiver is temporarily unavailable. Unbounded retries can cause request storms and egress costs.

- Retry timeouts, transient network errors, `408`, `429`, and select `5xx` statuses per the contract.
- Do not infinitely retry permanent `4xx` errors such as nonexistent endpoints or unsupported payloads.
- Use exponential backoff with jitter.
- Cap the number of attempts and total retry duration.
- Honor `Retry-After` within policy limits.
- Limit delivery concurrency per subscription and per tenant.
- Enforce queue depth, event age, payload size, and egress budgets.
- Use a circuit breaker or pause the subscription when an endpoint fails persistently.
- Move exhausted events to a failed/dead-letter state for controlled manual replay.

Keep the event ID stable across retries. Never generate a new event ID per attempt because the receiver will be unable to identify the same event. Retries are solely a delivery mechanism; the receiver must still deduplicate and process idempotently.

## 18. Validating events after signature verification

A valid signature does not mean every field in the payload is accurate or that the event is permitted to execute. After verification, the receiver must:

- Validate `Content-Type`, schema version, event type, field lengths, and JSON depth.
- Verify that the event type is in the integration's allowlist.
- Verify that the tenant/object reference matches the verified integration.
- Check current state and event ordering if required by business rules.
- Never trust `ownerId`, `tenantId`, `amount`, or status sent by the sender if the authoritative source resides in another system; reconcile against the authoritative source.
- Verify that the provider account/merchant/customer reference matches the integration.
- Limit array sizes, nested objects, and total payload size to prevent resource abuse.

For example, a `payment.succeeded` event should not automatically mark a payment as settled just because the payload contains `status: "succeeded"`. The system must verify the transaction ID, merchant/account, amount, currency, and provider status per contract. The signature verifies sender origin and integrity; business logic still requires validation.

## 19. Logging, monitoring, and incident response

Webhook security requires telemetry for both inbound verification and outbound delivery. Record:

- Integration ID, tenant reference, endpoint ID, and key ID (never secrets).
- Delivery/event ID, event type, schema version, and correlation ID.
- Signature verification result, timestamp skew, and duplicate/replay outcome.
- Inbox/outbox state, attempt count, response class, and latency.
- Queue age, dead-letter count, endpoint pauses, and retry exhaustion.
- Safe destination references and SSRF policy decisions.

Never log raw secrets, private keys, access tokens, full signatures unless required, raw payloads containing personal data, or unbounded response bodies. If payloads must be stored for asynchronous processing, encrypt the data and restrict read access and retention.

Alert when:

- Signature failures spike unexpectedly.
- Timestamp drift becomes abnormal.
- A duplicate delivery ID appears with a different payload hash.
- A revoked key is still being used.
- An integration sends an event type outside its allowlist.
- Queue/dead-letter depth grows rapidly or retries persist.
- An outbound destination resolves to a forbidden IP or repeatedly redirects.
- A tenant is offboarded yet webhooks are still being received or sent.

If a secret/private key is compromised, revoke or rotate the key, pause the integration if needed, assess events within the affected window, and issue new credentials over a secure channel. Deleting logs that contain a secret does not invalidate the credential; revoke the key first.

## 20. Testing webhook authentication

Testing must cover valid signatures, invalid signatures, replays, concurrency, key lifecycle, and outbound URLs:

| Scenario | Expected outcome to verify |
|---|---|
| Valid raw body and signature | Event is durably persisted once |
| Single byte modified in body | Verification fails; no side effect |
| Timestamp modified while keeping old signature | Verification fails or timestamp is rejected |
| Timestamp too old or too far in the future | Request is rejected |
| Resending same delivery ID and payload | Business logic does not run a second time |
| Same delivery ID with different payload | Not overwritten; quarantined and alerted |
| Two concurrent requests with same ID | Unique constraint creates only one inbox record |
| Malformed signature encoding/length | Safely rejected; no 500 error or secret logged |
| Nonexistent or revoked key ID | Rejected; no fallback to trying all keys |
| Key rotation overlap | New key accepted; old key rejected after cutoff |
| Payload specifies a different tenant than integration | Rejected and audited |
| Event type outside allowlist | Business logic not executed |
| Inbox database unavailable | Success not returned before commit |
| Outbound URL points to localhost/private/link-local | Blocked before connecting |
| DNS returns public IP then flips to private | Connection blocked based on actual resolved destination |
| Redirect to forbidden IP/host | Not followed or blocked upon revalidation |
| Receiver returns `429`/`5xx` | Retried with backoff, attempt limit, and stable event ID |
| Tenant offboarded | Key/grant/subscription revoked and events blocked per lifecycle policy |

Integration tests should go through the real HTTP stack to verify that middleware does not mutate the raw body, headers are parsed properly, body size limits are enforced, and deduplication is atomic. For outbound SSRF, use mock DNS/HTTP test servers simulating address classes and redirects; never test by calling production metadata endpoints.

## 21. Implementation checklist

- [ ] Choose HMAC or asymmetric signatures based on the trust model and provider protocol.
- [ ] Sender and receiver agree on algorithm, signature version, canonical input, and encoding.
- [ ] Sign and verify exact raw body bytes or canonical payload per contract.
- [ ] Enforce body size, timeout, rate, and concurrency limits before processing large payloads.
- [ ] Select keys via registered key IDs; never take keys/secrets from arbitrary request fields or URLs.
- [ ] Compare HMACs in constant time; verify digital signatures with trusted public keys and allowlisted algorithms.
- [ ] Include timestamp in signed data and enforce a bounded tolerance window.
- [ ] Keep delivery ID stable across retries and deduplicate via a durable unique constraint.
- [ ] Make business side effects idempotent; never claim exactly-once based solely on webhook signatures.
- [ ] Scope keys per integration/tenant, store in a secret manager, and support rotation/revocation.
- [ ] Validate integration state, tenant, event type, schema, and business state after verification.
- [ ] Enforce SSRF protection, TLS verification, redirect policies, and egress controls on outbound callbacks.
- [ ] Configure retries with backoff, jitter, attempt limits, deadlines, and dead-letter handling.
- [ ] Keep secrets/private keys/tokens/sensitive raw payloads out of logs; set up metrics and alerts.
- [ ] Include tests for body tampering, stale timestamps, replays, duplicates, concurrency, rotation, and SSRF.

## Conclusion

Webhook authentication must prove sender origin and data integrity before the receiver executes business logic. HMAC suits bilateral scenarios sharing a secret; asymmetric signatures suit scenarios where the sender holds a private key and multiple receivers verify with a public key. Regardless of the choice, the receiver must sign/verify the exact raw body or canonical payload per contract, bound timestamps, deduplicate delivery IDs, and handle side effects idempotently. Keys must be managed per integration with clear rotation and revocation. After verification, tenant, event type, schema, and business state checks are still mandatory; outbound webhooks additionally require SSRF protection and retry budgets. When these layers are implemented and tested together, webhooks become a verifiable, controlled integration channel rather than an endpoint that trusts every incoming payload.
