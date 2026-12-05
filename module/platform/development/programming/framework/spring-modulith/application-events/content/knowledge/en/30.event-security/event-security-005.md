# Event Authentication

## What Problem Does Event Authentication Solve?

When an application event leaves a Spring Modulith process to travel through Kafka, RabbitMQ, or an integration system, the consumer needs to know that the message genuinely came from a trusted producer and that its contents are intact. The broker may authenticate the client connection, but that alone does not prove each event inside a message was created by the right module or business system.

**Event authentication** is the process of verifying the publisher's identity and the event's integrity before the consumer accepts it for processing. Depending on the trust level between systems, this can use HMAC, asymmetric digital signatures, or a standardized message authentication mechanism.

For example, a consumer receives `OrderRefunded`. If an application without permission to emit this event can forge a payload, the system risks issuing fraudulent refunds, corrupting read models, or triggering unauthorized business workflows. Event authentication helps detect messages lacking valid signatures, altered after signing, or signed by a producer not permitted to emit that event type.

~~~mermaid
sequenceDiagram
    participant P as Trusted producer
    participant S as Signing component
    participant B as Message broker
    participant V as Consumer verifier
    participant H as Event handler

    P->>S: Event envelope
    S->>S: Canonicalize and sign
    S->>B: Publish signed event
    B->>V: Deliver message
    V->>V: Resolve key and verify signature
    alt Signature valid and producer authorized
        V->>H: Accept verified event
        H->>H: Apply business transaction
    else Invalid or unauthorized
        V-->>B: Reject or quarantine
    end
~~~

Event authentication is one protective layer of the communication contract. It does not replace broker access checks, business authorization, payload validation, or consumer idempotency.

## Distinguishing Authentication, Integrity, and Authorization

These concepts are related yet answer different questions:

| Concept | Question to Answer | How It Is Achieved |
|---|---|---|
| Authentication | Who or which system published the event? | HMAC key identity, digital signature, or authenticated producer identity |
| Integrity | Were event contents modified after signing? | Verifying a MAC or signature over canonicalized data |
| Authorization | Is this producer allowed to publish this event type and tenant? | Policies per producer, event type, tenant, and destination |
| Confidentiality | Can unauthorized parties read the payload? | TLS in transit, encryption at rest, or payload encryption |
| Replay protection | Can an old event be replayed to trigger unauthorized side effects? | Event ID, validity windows, deduplication, and replay policies |

A valid signature proves the message was created by a party holding the corresponding private key and that signed contents were not modified. A signature does not prove the producer is authorized for every business action. The consumer still must verify whether the producer identity may emit `OrderRefunded` or only `OrderPlaced`.

Similarly, TLS protects the connection between client and broker. It does not provide end-to-end message signing after the broker forwards messages across multiple components. If provenance must be verified across multiple hops, event-level authentication or an equivalent message security mechanism is required.

## Identifying Trust Boundaries

Before choosing an algorithm, identify which boundaries the event crosses:

- Internal listeners within the same `ApplicationContext`.
- Spring Modulith externalization adapters.
- Brokers shared across multiple applications.
- Consumers belonging to another bounded context or development team.
- Systems outside the organization.
- Export, archive, replay, or offline data processing flows.

Within the same process, application events are typically published via `ApplicationEventPublisher` and listeners receive them through Spring's internal dispatch mechanism. If the process, classpath, and execution privileges belong to the same trust domain, cryptographically signing every internal event may offer little value.

When an event is externalized to a broker or another system, the trust boundary changes. Messages can be stored, forwarded, replayed, or read by many applications. This is where producer authentication, integrity, authorization, and auditing must be evaluated.

Not every event carries the same risk level. An event updating statistics may use a simpler policy than events involving payments, access permissions, refunds, or personal data changes. Classify by business impact and threat model.

## Choosing HMAC or Digital Signatures?

Two common options are shared-secret authentication and asymmetric digital signatures.

| Criterion | HMAC | Asymmetric Digital Signature |
|---|---|---|
| Signing key | Shared secret between signer and verifier | Producer holds private key; consumer uses public key |
| Verification | Any party holding the secret can produce a valid MAC | Consumers with the public key can verify but cannot sign |
| Key distribution | Must protect the secret on every verifying consumer | Distributing public keys is easier; private keys require strict protection |
| Best suited for | Small producer/consumer groups in the same administrative domain | Many consumers, multiple organizations, or separated signing/verifying roles |
| Primary risk | A consumer whose secret leaks can impersonate the producer | A leaked producer private key allows forging signatures for that producer |

### HMAC

HMAC combines a secret key with message data to produce a message authentication code. Producer and consumer must share the same secret. HMAC fits when parties belong to a single administrative domain and secret distribution is controllable.

Important limitation: every consumer holding the secret is capable of producing a valid HMAC. Therefore, HMAC proves a message came from a member of the key-holding group, but cannot distinguish which exact member signed if multiple producers share one secret.

If producers must be distinguished, issue separate secrets per producer and map key IDs to producer identities. Do not use a single system-wide secret for all producers when blast radius must be limited if one application is compromised.

### Asymmetric Digital Signatures

With digital signatures, the producer signs with a private key and consumers verify with a public key. Consumers cannot use the public key to forge new signatures. This approach suits scenarios where many consumers verify the same producer without being trusted to impersonate it.

Use Ed25519 or ECDSA/RSA according to standards and libraries approved by your organization. Choose algorithms, key sizes, and signature formats per system security policy; never design custom cryptography.

Private keys should be kept in a KMS, HSM, or controlled secret management system. Never embed private keys in source code, container images, committed config files, or event payloads.

## Designing an Authenticatable Envelope

An event envelope should include enough metadata to identify the origin, event type, schema version, and verification key:

~~~json
{
  "envelopeVersion": 1,
  "eventId": "9f8d8c24-5d75-4a93-8c3b-9d0f7b6b1f12",
  "eventType": "OrderRefunded",
  "schemaVersion": 2,
  "producerId": "payments-service",
  "tenantId": "tenant-42",
  "aggregateId": "order-781",
  "aggregateVersion": 14,
  "occurredAt": "2026-11-25T10:15:30Z",
  "issuedAt": "2026-11-25T10:15:31Z",
  "keyId": "payments-signing-2026-02",
  "algorithm": "HMAC-SHA256",
  "payload": {
    "refundId": "refund-991",
    "amount": "125000.00",
    "currency": "VND"
  },
  "signature": "base64url-signature"
}
~~~

This is an illustrative application-designed envelope, not a default structure provided by Spring Modulith or Kafka.

Key fields:

- `envelopeVersion` identifies the envelope structure.
- `eventId` identifies the event and supports deduplication.
- `eventType` and `schemaVersion` identify the payload contract.
- `producerId` identifies the logical identity of the publisher.
- `tenantId` identifies the tenant scope in multi-tenant applications.
- `aggregateId` and `aggregateVersion` support checking business relationships and ordering.
- `occurredAt` is when the business event occurred.
- `issuedAt` is when the envelope was signed.
- `keyId` selects which key to use for verification.
- `algorithm` specifies an algorithm from the permitted set.
- `payload` contains the business data.
- `signature` is the MAC or signature over the specified data.

Never let consumers trust `producerId`, `tenantId`, or `algorithm` merely because these fields appear in JSON. They are untrusted data until the signature is verified and authorization policies are enforced.

## Signing the Right Data: Canonicalization and Domain Separation

Producer and consumer must verify the exact same byte sequence. If the producer signs serialized JSON, and the consumer parses and re-serializes it with different field ordering, whitespace, or number formatting, both sides can produce different bytes even though the data looks identical.

Two common approaches exist:

1. **Signing raw bytes:** sign the exact payload/envelope bytes before sending and verify against the exact bytes received. No intermediary may alter the content.
2. **Signing a canonical representation:** both producer and consumer canonicalize the envelope using a published rule, then sign/verify the canonicalized output.

For JSON, use a canonicalization standard like RFC 8785 or a binary format with deterministic encoding rules. Never invent ad-hoc canonicalization rules when multiple languages or platforms participate.

The signed data must cover every field affecting how the consumer processes the event: event ID, event type, schema version, producer, tenant, aggregate metadata, timestamps, and payload. Omitting `tenantId` from the signed portion would allow an intermediary to swap tenants while keeping the signature valid.

Do not include the `signature` field itself in the signed data. Instead, build a canonical envelope excluding `signature`, while including `keyId`, the selected algorithm, and `envelopeVersion`. That binds the signature to the exact key and context.

Use domain separation to prevent signatures from being reused in another protocol. For instance, prepend a fixed prefix such as `EVENT-ENVELOPE-V1` with a delimiter before the canonical bytes. The prefix must be a protocol constant, not data chosen by the message.

Never allow messages to specify an arbitrary algorithm. Consumers must enforce an allowlist of supported algorithms and reject weak, unknown, or disallowed algorithms. This prevents downgrade and confusion attacks.

## Java Example for Creating and Verifying HMAC

The following snippet illustrates MAC generation over canonicalized bytes. Envelope serialization, fetching secrets from a key store, and key ID management belong to the application's integration layer.

~~~java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class EventMac {

    private EventMac() {}

    public static byte[] sign(byte[] secret, byte[] canonicalBytes)
            throws GeneralSecurityException {

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));

        return mac.doFinal(canonicalBytes);
    }

    public static String encode(byte[] signature) {
        return Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(signature);
    }

    public static boolean verify(
            byte[] secret,
            byte[] canonicalBytes,
            String encodedSignature) throws GeneralSecurityException {

        final byte[] supplied;

        try {
            supplied = Base64.getUrlDecoder().decode(encodedSignature);
        } catch (IllegalArgumentException invalidEncoding) {
            return false;
        }

        byte[] expected = sign(secret, canonicalBytes);

        return MessageDigest.isEqual(expected, supplied);
    }
}
~~~

Principles illustrated in the example:

- The algorithm is fixed to `HmacSHA256` per application policy.
- MAC comparison uses `MessageDigest.isEqual` rather than ordinary string comparison.
- URL-safe Base64 is merely a representation of signature bytes, not a security mechanism.
- `canonicalBytes` must be generated using the exact same rules on both producer and consumer.
- `secret` must be retrieved from a secure key store and never logged.
- `keyId` must map to the corresponding secret and an authorized producer identity.

Never fabricate secrets from predictable strings or hardcode them into the application. Generate keys with sufficient randomness via a KMS or organization-approved key management tool.

## Signing with Ed25519

When asymmetric signatures are needed, the Java Cryptography Architecture provides the `Signature` API. The example below illustrates signing with a private key and verifying with a trusted public key:

~~~java
import java.security.GeneralSecurityException;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.Signature;

public final class EventSignature {

    private EventSignature() {}

    public static byte[] sign(
            PrivateKey privateKey,
            byte[] canonicalBytes) throws GeneralSecurityException {

        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(privateKey);
        signer.update(canonicalBytes);

        return signer.sign();
    }

    public static boolean verify(
            PublicKey publicKey,
            byte[] canonicalBytes,
            byte[] signatureBytes) throws GeneralSecurityException {

        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(publicKey);
        verifier.update(canonicalBytes);

        return verifier.verify(signatureBytes);
    }
}
~~~

The private key resides only on the producer or an authorized signing service. Consumers only need the public key distributed over a trusted channel. Never extract a public key from the message itself and trust it immediately; an attacker could forge both the key and the signature.

In production, manage key formats, certificate or public key registries, validity periods, revocation, and algorithm transitions. This snippet illustrates the JCA API, not a complete key management system.

## Consumer Verification Workflow

Consumers should execute verification in a controlled sequence before invoking business handlers:

1. Enforce message size limits and basic framing checks.
2. Parse minimal metadata to obtain envelope version, key ID, and algorithm; treat all values as untrusted.
3. Verify the algorithm is in the allowlist and the envelope version is supported.
4. Look up the key in the key registry by key ID and validity state.
5. Resolve the producer identity bound to that key.
6. Construct canonical bytes from the envelope according to exact rules, excluding the `signature` field.
7. Verify the MAC or signature.
8. Check whether the producer is authorized to emit this event type, tenant, and destination.
9. Validate timestamps, event ID, schema, and anti-replay conditions.
10. Only then perform deep deserialization, business validation, and dispatch to the handler.

Partial envelope parsing before verification may be needed to obtain `keyId` and version. Pre-verification parsing must restrict size, nesting depth, and data types to prevent malicious payloads from exhausting resources. Never perform side effects or invoke module APIs before verification succeeds.

If verification fails, do not forward the message to the business handler. Record a security error with safe metadata and apply your reject or quarantine policy.

## Producer Authentication and Event Authorization

Once the signature is valid, the consumer knows the message was signed by a specific key. The next step is checking producer permissions.

Example policy:

| Producer Identity | Allowed Event Types | Tenant/Scope |
|---|---|---|
| orders-service | OrderPlaced, OrderConfirmed, OrderCancelled | Tenants within Orders scope |
| payments-service | PaymentCaptured, OrderRefunded | Tenants within Payments scope |
| shipping-service | ShipmentCreated, ShipmentDelivered | Tenants within Shipping scope |

Policies can be managed through configuration or an authorization service. Deny unapproved event types, producers, or tenants by default.

Do not check only `eventType`. A valid producer might be authorized to emit `OrderConfirmed` yet unauthorized to emit `OrderRefunded`. Similarly, a producer for tenant A must not be allowed to emit events carrying tenant B.

If a consumer supports multiple schema versions, the policy should define which producers are permitted to emit which versions during transitions. When revoking a producer's permissions, update both the key registry and the authorization policy so new events are no longer accepted.

## Replay Protection and Distinguishing Duplicate Deliveries

A replay attack occurs when an attacker takes a validly signed event and resends it to trigger effects again. However, messaging systems also experience legitimate retries and redeliveries. You cannot block every repeated message simply by rejecting events with older timestamps.

Distinguish between:

- **Duplicate delivery:** the broker or adapter redelivers the same event due to retries, timeouts, or ambiguous acknowledgements.
- **Operational replay:** operators intentionally replay old events to recover a consumer or rebuild projections.
- **Replay attack:** an unauthorized party resends a valid message to trigger illicit effects or bypass time policies.

Appropriate controls:

- Keep `eventId` stable across retries and operational replays.
- Use unique constraints or a per-consumer inbox/processed-event store to prevent duplicate side effects.
- Store a hash of verified contents to detect the same `eventId` arriving with a different payload.
- Apply time windows based on `issuedAt` when a use case has explicit freshness requirements.
- Use nonces or sequences when a protocol strictly requires one-time use alongside a way to handle legitimate retries.
- Check current business state before accepting side-effecting replays.

When a valid event is redelivered, the consumer verifies the signature successfully, detects that `eventId` was already processed, and ignores the duplicate side effect. Legitimate duplicates should not be treated as signature errors.

For events that may sit in a backlog for hours or be replayed days later, an overly short timestamp window breaks legitimate processing. Separate `issuedAt` from `occurredAt` and define freshness policies per event type. `eventId` deduplication must be retained long enough to cover the permitted retry/replay window.

## Key Management and Rotation

Signing keys are critical security assets. Key management processes must cover:

- Generating keys using secure randomness or KMS/HSM.
- Storing secrets/private keys in a secret manager or KMS, never in repositories.
- Assigning unique key IDs; never reuse an ID for different key material.
- Restricting which producers may use each key.
- Distributing public keys over trusted channels.
- Tracking creation, activation, expiration, and revocation timestamps.
- Having rotation procedures that handle messages still sitting in backlogs.
- Having emergency revocation plans if key compromise is suspected.

A typical rotation workflow includes an overlap phase:

1. Generate a new key and distribute the public key or secret to consumers over a secure channel.
2. Consumers accept both the old and new keys during the transition period.
3. Producers begin signing with the new key and writing the new `keyId` into envelopes.
4. Monitor the share of events signed with the old key to track remaining backlog.
5. Stop accepting the old key after the grace period expires or backlog clears per policy.
6. Revoke and delete the old key according to key management procedures.

If the old key is compromised, immediate revocation may be required even if messages signed with it remain in the backlog. In that case, deciding whether to accept backlogged events must be based on impact assessment and incident response procedures; never blindly trust messages signed by a revoked key.

Do not log secrets, private keys, or full sensitive signature contexts. `keyId` can be logged for traceability without exposing key material.

## Combining with Kafka and RabbitMQ Security

Event authentication protects messages at the application layer. The broker still needs client authentication and destination authorization.

For Kafka, consider:

- TLS to protect connections and verify certificates when using mTLS.
- SASL/SCRAM or authentication mechanisms supported by the infrastructure.
- ACLs restricting which principals may `WRITE` to topics and `READ` from topics.
- Separating producer principals from consumer principals.
- Restricting permissions to create topics, alter configurations, and administer consumer groups.

For RabbitMQ, consider:

- TLS or mTLS for connections.
- Users/vhosts and configure, write, and read permissions.
- Restricting publish permissions to exchanges and consume permissions from queues.
- Managing bindings and routing topology through infrastructure.
- Rotating credentials and scoping permissions per application.

Broker authentication establishes which client may connect and operate on destinations. Event signatures establish which message was signed by the producer holding the key. Both layers reinforce each other.

Never place broker credentials inside event payloads or headers. Never use event signatures in place of TLS; signatures do not conceal message contents and do not protect all transport metadata.

## Integrating Authentication with Spring Modulith

Spring Modulith provides application events, listeners, the Event Publication Registry, and externalization via appropriate integrations. These mechanisms organize and track event delivery lifecycles; never assume that simply using `@Externalized` or the Event Publication Registry cryptographically signs events.

For internal events within the same `ApplicationContext`, validation and authorization can be applied at module boundaries according to business requirements. For externalized events, the adapter or integration layer must sign before sending and verify before dispatching to trusted consumers.

An integration flow can be organized as follows:

1. A module emits a business event inside a transaction per the published contract.
2. The publication registry tracks the publication as configured.
3. The externalization adapter builds the envelope, attaches producer metadata, and signs the canonical representation.
4. The broker receives the message over an authenticated connection with proper ACLs.
5. The consumer adapter receives the raw message, verifies the signature, and checks authorization.
6. Only then does the consumer dispatch the verified event to the application handler.
7. The handler processes it idempotently within its own business transaction.

Implement a signing component or serializer wrapper on the producer and a verification component on the consumer. If an existing adapter lacks an appropriate extension point, integrate at the messaging gateway or producer/consumer wrapper layer. Keep signing/verification logic at the transport boundary so business handlers do not handle secrets directly.

The Event Publication Registry tracks publication status. A completed publication only indicates the corresponding delivery step was recorded per integration semantics; it does not prove downstream consumers verified or processed the business logic successfully.

## Handling Events with Invalid Signatures

Invalid events can stem from misconfiguration, unsynchronized key rotation, payload tampering, or attack attempts. Distinguish the root causes:

| Scenario | Handling Approach |
|---|---|
| Signature mismatch | Reject or quarantine; do not invoke handler |
| Key ID not found | Check rotation/registry; hold or quarantine per policy |
| Key revoked | Reject per policy and record security audit |
| Disallowed algorithm | Reject immediately |
| Unsupported envelope version | Quarantine for upgrade or migration |
| Producer unauthorized for event type | Reject and record authorization failure |
| Tenant outside producer scope | Reject; investigate potential forgery or mapping bug |
| Event ID already processed, valid signature | Ignore duplicate side effect per idempotency policy |

Do not retry an invalid signature infinitely. Signature failures do not vanish by resending the exact same bytes. If the cause is a temporarily unavailable key registry, retry key lookup with bounded limits. If the payload is invalid or the producer lacks permission, quarantine and investigate.

A DLT or security quarantine topic can hold messages for investigation, provided read access and retention are restricted. Never automatically replay invalid messages after merely editing headers; any correction requires origin verification and authorized re-signing.

## Testing Event Authentication

Tests must prove that valid messages are accepted and tampered or unauthorized messages are rejected.

| Scenario | What to Verify |
|---|---|
| Valid signature | Consumer verifies successfully and dispatches event to handler |
| One payload field modified | Signature verification fails |
| Event type or tenant modified | Verification fails because metadata is covered by signature |
| Wrong key ID | Does not pick the wrong key or fall back to a default key |
| Expired/revoked key | Enforces the proper policy |
| Algorithm outside allowlist | Rejected before business processing |
| Malformed signature encoding | Safely rejected without unhandled exceptions |
| Already processed event ID | Verifies signature, then skips duplicate side effect |
| Same event ID, different payload | Records an integrity/security incident |
| Valid retry | Preserves event ID and matching signature for identical canonical content |
| Replay outside allowed window | Rejected or requires an authorized replay workflow |
| Key rotation | Events signed with old/new keys handled per transition window |
| Unauthorized producer | Valid signature still fails authorization |

Share test vectors between producer and consumer to guarantee consistent canonicalization. Test edge cases such as JSON field ordering, Unicode, decimals, nulls, and timestamps so two implementations do not produce different bytes.

Integration tests should confirm that the adapter signs messages properly, the broker preserves required metadata, and the consumer verifies before invoking handlers. Mocking the verifier does not prove the real pipeline enforces verification at the right boundary.

## Observability and Auditing

Security logs should capture enough detail for investigation without leaking secrets:

- Event ID and event type.
- Producer identity and key ID.
- Tenant or destination in an appropriate form.
- Signature verification outcome.
- Authorization outcome.
- Rejection/quarantine reason via error codes.
- Correlation ID and trace ID.
- Receipt timestamp and consumer name.
- Key registry version or policy version if needed.

Do not log secrets, private keys, tokens, sensitive payloads, or full signature bytes unless specifically approved for an investigation. Event ID and key ID are usually enough to correlate related logs.

Metrics should group by producer, event type, consumer, verification outcome, and error code. Avoid using high-cardinality event IDs or tenant IDs as metric labels if doing so causes series explosion.

Monitor:

- Signature verification failure rate.
- Count of events rejected due to unauthorized producers.
- Count of missing or revoked key IDs.
- Count of quarantined events.
- Rate of legitimate duplicates ignored.
- Age of messages in quarantine.
- Key rotation timing and progress.

A spike in signature failures may indicate a rotation or serialization bug, or signal payload tampering or producer compromise. Correlate metrics with audit logs and incident response procedures.

## Workflow for Implementing Event Authentication

When adding authentication to an event contract, proceed in this order:

1. Identify trust boundaries and the event's risk level.
2. Define producer identity, consumers, and publish permissions per event type/tenant.
3. Choose HMAC or digital signatures based on the key governance model.
4. Design a versioned envelope and the list of fields that must be signed.
5. Choose canonicalization or raw-byte signing; publish rules to all producers/consumers.
6. Manage key IDs, secure key storage, rotation, and revocation.
7. Place signing at the producer adapter and verification at the consumer boundary.
8. Verify signatures before side effects, then apply authorization and business validation.
9. Combine event IDs, deduplication, and replay policies to handle legitimate redeliveries.
10. Design rejection/quarantine, audits, metrics, and key-compromise response procedures.
11. Test tampering, algorithm downgrade, key rotation, replay, and cross-implementation interoperability.

Event authentication enables consumers to verify message origin and integrity as events cross process boundaries. When signatures cover all critical metadata, keys are managed securely, producer permissions are verified independently, and consumers process events only after verification succeeds, systems reduce the risk of forged or tampered events causing unauthorized business effects.

## References

- Spring Modulith Reference — Working with Application Events: https://docs.spring.io/spring-modulith/reference/events.html
- Java Security Standard Algorithm Names — HMAC and Signature: https://docs.oracle.com/en/java/javase/21/docs/specs/security/standard-names.html
- RFC 2104 — HMAC: Keyed-Hashing for Message Authentication: https://www.rfc-editor.org/rfc/rfc2104
- RFC 8032 — Edwards-Curve Digital Signature Algorithm (EdDSA): https://www.rfc-editor.org/rfc/rfc8032
- RFC 8785 — JSON Canonicalization Scheme: https://www.rfc-editor.org/rfc/rfc8785
