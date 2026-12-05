# Message Integrity

Application events help Spring Modulith modules exchange information through business contracts. When an event is processed within the same application context, listeners typically reside inside the same process trust boundary. When an event is externalized via Kafka, RabbitMQ, or another transport, the message crosses a broker, network, and potentially reaches consumers operated by another team. At that boundary, the system must verify whether the message was modified or forged during transit and delivery.

Message integrity ensures that a message's content and critical metadata cannot be altered without detection. Message authentication mechanisms also let consumers verify that the message was created by a party holding a valid key or signing key. In Spring Modulith, distinguish publishing application events, tracking publications via the Event Publication Registry, and protecting payloads during externalization: the registry tracks processing lifecycles, whereas signatures or message authentication codes protect integrity at integration boundaries.

## Objectives

After this lesson, you can:

- Distinguish integrity, sender authenticity, and message confidentiality.
- Identify trust boundaries when application events are externalized.
- Design a signed or MAC-protected envelope covering both payload and routing metadata.
- Choose HMAC or digital signatures suited to your publisher and consumer model.
- Verify signatures before passing messages into business processing.
- Manage keys, rotate keys, prevent replay, and prevent duplicate processing.
- Integrate message protection with broker adapters, the Event Publication Registry, and error policies.
- Test tampered, forged, replayed, or invalid-key messages.

## 1. What Problem Does Message Integrity Solve?

A message can pass through many components: producer, externalization adapter, broker exchange/topic, queue, consumer adapter, and listener. Along the journey, payload or metadata can be altered due to misconfiguration, transformation bugs, operator mistakes, or deliberate actions by an untrusted party.

For example, a `PaymentAuthorized` event originally had an amount of 1,000,000 VND, yet the payload arriving at the consumer carries 10,000,000 VND. In another case, the payload is unchanged while `tenantId`, `eventType`, or routing target is altered, causing the message to be processed under the wrong context or destination. If a consumer merely parses JSON and invokes a listener, it has no proof that the message remains intact as created by the publisher.

| Property | Question Answered | Common Mechanism |
|---|---|---|
| Integrity | Were the contents modified? | HMAC or digital signatures |
| Authenticity | Was the message created by a trusted publisher? | Trust-domain HMAC or digital signatures |
| Confidentiality | Can intermediaries read the contents? | TLS or payload encryption |
| Replay protection | Can an old valid message be resent to repeat effects? | Event ID, deduplication, timestamp/expiry, and processing state |
| Authorization | Is this publisher allowed to emit this event type? | Broker ACLs, identities, and consumer policies |

A valid signature does not by itself prove the business operation is permitted. The consumer still must check permissions, aggregate state, tenant, and business rules. Similarly, TLS protects the transport channel between two connected endpoints, but does not replace end-to-end signatures when a message traverses multiple brokers, bridges, queues, or intermediaries.

## 2. Identifying Boundaries to Protect

Within the same application context, a producer calls `ApplicationEventPublisher` to emit an event object to internal listeners. If modules belong to the same process and trust domain, signing every internal object rarely delivers commensurate value. Focus protection where events leave the process or cross a boundary that is no longer fully trusted.

A typical externalization flow:

```mermaid
flowchart LR
    A[Business module] --> B[ApplicationEventPublisher]
    B --> C[Event externalization]
    C --> D[Map to integration payload]
    D --> E[Serializer and signer]
    E --> F[Broker adapter]
    F --> G[(Kafka / RabbitMQ)]
    G --> H[Consumer adapter]
    H --> I[Verify signature/MAC]
    I --> J[Validate schema and authorization]
    J --> K[Application listener]
```

The producer should sign after constructing the final integration payload and before sending it to the broker. The consumer verifies at ingress, before passing the payload to business listeners. If a gateway or broker bridge modifies the payload, that component must be explicitly part of the trust design; never silently alter signed contents.

Explicitly identify the fields that require protection:

- Payload contents, including amounts, aggregate identifiers, and business data.
- Event type and schema version.
- Event ID and occurrence timestamp.
- Tenant or security context, if present.
- Target, topic, or routing key if they affect consumer handling or message semantics.
- Content type and encoding if consumers rely on them for decoding.

If you sign only the payload without signing metadata, an intermediary can keep the payload intact while changing the event type, tenant, or target. The message still carries a valid MAC for the old payload yet can be misinterpreted in a new context. Therefore, sign both the payload and any metadata affecting meaning or routing.

## 3. Distinguishing the Event Publication Registry from Message Integrity

Spring Modulith's Event Publication Registry tracks publications to listeners: which publications were created, which listeners have completed, and which remain incomplete for recovery. The registry supports intra-application processing reliability; it is not a cryptographic mechanism to verify whether a payload was altered while traversing a broker.

| Mechanism | What It Protects or Tracks | Does Not Replace |
|---|---|---|
| Event Publication Registry | Publication and listener states within the application | Signatures, MACs, or TLS |
| Broker publisher confirms | Broker acknowledgment of message receipt per configuration | Content verification when consumers read |
| TLS | Protects the channel between TLS endpoints | End-to-end integrity across all hops or business replay protection |
| HMAC/digital signatures | Detects tampering and authenticates the signing key holder | Authorization, deduplication, and confidentiality |
| Inbox/deduplication | Prevents duplicate processing of the same event | Tamper detection without signature verification |

A publication marked complete by the registry only reflects that the listener/externalizer completed according to configuration semantics. It does not prove external consumers verified the signature, applied business logic, or delivered outcomes to end users. Those stages need their own signals and state.

## 4. Designing a Signed Message Envelope

Do not attach a standalone `signature` header without precisely defining what data the signature covers. Design a stable envelope consisting of metadata, payload, and authentication details.

Illustrative logical structure:

```json
{
  "metadata": {
    "eventType": "orders.payment-authorized",
    "eventId": "2a5a1c7d-1d89-4d9b-bae5-b9f6a4f5a012",
    "schemaVersion": 2,
    "occurredAt": "2026-11-25T10:15:30Z",
    "target": "payments.authorized",
    "tenantId": "tenant-42",
    "keyId": "orders-signing-2026-02"
  },
  "payload": "BASE64_ENCODED_EXACT_PAYLOAD_BYTES",
  "signature": {
    "algorithm": "HMAC-SHA-256",
    "value": "BASE64_ENCODED_MAC"
  }
}
```

The envelope above illustrates the structure, not a mandatory Spring Modulith schema. `keyId` identifies which key to look up; `algorithm` must be constrained by consumer policy rather than blindly trusting whatever value the message supplies. The payload is Base64-encoded to preserve the exact signed bytes. If using a binary format or broker headers, still define the exact same set of protected fields.

The signature should cover at least:

1. Envelope format version or domain separation string.
2. Event type and schema version.
3. Event ID and occurrence timestamp.
4. Target/routing context and tenant, if present.
5. Key ID or key selection information.
6. The exact payload bytes transmitted over the transport.

Do not sign an arbitrary string concatenation like `eventType + eventId + payload`; different inputs can yield the same concatenated string without field delimiters. Use canonical serialization with explicit rules or length-prefixed field encoding. The consumer must verify against the exact byte sequence the producer signed.

## 5. Choosing HMAC or Digital Signatures

HMAC uses a shared secret key between publisher and consumer. The publisher generates a MAC; the consumer uses the same key to verify it. HMAC fits when the number of participants is small, parties share a single trust domain, and secret distribution can be managed securely.

Digital signatures use a private key at the publisher and a public key at the consumer. The publisher signs; the consumer only needs the public key to verify and cannot use that public key to forge valid signatures. This is the right choice when there are many independent consumers or when signing rights must be separated from verification rights.

| Criterion | HMAC-SHA-256 | Ed25519 or Equivalent Asymmetric Signature |
|---|---|---|
| Keys | Shared secret | Private key signs, public key verifies |
| Who can create a valid message? | Any party holding the secret | Only the party holding the private key |
| Key distribution | Must protect the secret on every consumer | Public keys can be distributed more broadly |
| Revocation/rotation | Must replace the secret across involved parties | Rotate key pairs and update trust stores |
| Best fit | Small single trust domain with controlled secrets | Multiple consumers needing verification without signing privileges |

Never invent custom cryptographic algorithms or use unkeyed hashes like `SHA-256(payload)` for sender authentication. Plain hashes only detect alterations if the hash itself is protected over a trusted channel; an attacker can alter the payload and recompute a plain hash. Use standard cryptographic libraries and policy-approved algorithms.

## 6. Computing HMAC over Exact Payload Bytes

The following example demonstrates HMAC-SHA-256 with length-prefixed metadata encoding. This prevents ambiguity when concatenating variable-length fields. The payload is signed as serialized bytes, and those exact bytes must be sent via the broker.

```java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Instant;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

record MessageMetadata(
    String eventType,
    String eventId,
    int schemaVersion,
    Instant occurredAt,
    String target,
    String tenantId,
    String keyId,
    String algorithm
) {}

final class MessageIntegrity {

    private MessageIntegrity() {}

    static byte[] sign(
            byte[] secret,
            MessageMetadata metadata,
            byte[] payload) throws GeneralSecurityException, IOException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(signingInput(metadata, payload));
    }

    static boolean verify(
            byte[] secret,
            MessageMetadata metadata,
            byte[] payload,
            byte[] suppliedMac) throws GeneralSecurityException, IOException {
        byte[] expected = sign(secret, metadata, payload);
        return MessageDigest.isEqual(expected, suppliedMac);
    }

    private static byte[] signingInput(
            MessageMetadata metadata, byte[] payload) throws IOException {
        var bytes = new ByteArrayOutputStream();
        try (var out = new DataOutputStream(bytes)) {
            writeString(out, "spring-modulith-message-v1");
            writeString(out, metadata.eventType());
            writeString(out, metadata.eventId());
            out.writeInt(metadata.schemaVersion());
            out.writeLong(metadata.occurredAt().getEpochSecond());
            out.writeInt(metadata.occurredAt().getNano());
            writeString(out, metadata.target());
            writeString(out, metadata.tenantId());
            writeString(out, metadata.keyId());
            writeString(out, metadata.algorithm());
            out.writeInt(payload.length);
            out.write(payload);
        }
        return bytes.toByteArray();
    }

    private static void writeString(DataOutputStream out, String value)
            throws IOException {
        byte[] encoded = value.getBytes(StandardCharsets.UTF_8);
        out.writeInt(encoded.length);
        out.write(encoded);
    }
}
```

In real applications, `secret` must be retrieved from a secret manager or key store by `keyId`—never hardcoded, committed to a repository, or logged. HMAC keys should consist of cryptographically strong random bytes; HMAC-SHA-256 typically uses secrets of at least 256 bits. `MessageDigest.isEqual` is used to compare MACs to avoid naive byte comparisons whose timing varies by the position of the first mismatched byte.

This snippet illustrates the cryptographic core. The serializer must produce `payload` exactly once; the publisher transmits that exact byte array along with the corresponding MAC. If the producer re-serializes the object a second time, differences in property ordering, timestamps, or number formatting can prevent the consumer from verifying it. If signing JSON as a semantic object rather than transport bytes, use a unified canonical JSON standard such as RFC 8785 on both sides.

## 7. Signing Metadata and Controlling Routing

The payload is not the only part affecting message meaning. For instance, the same `{"orderId":"..."}` payload could be shifted to another tenant, event type, or target. If consumers use these fields to select handlers or authorize actions, they must be included in the signing input.

Sign the `target` or logical routing context before the broker adapter translates it into a concrete topic/queue name. If infrastructure alters routing keys inside the broker, decide explicitly whether that is non-contract transport metadata or part of message semantics. If consumers rely on routing keys for tenant partitioning or business routing, protect or verify them at a trusted layer.

Never derive `tenantId` solely from an unverified header. Even after signature verification, the consumer must confirm the publisher is authorized to emit events for that tenant. A signature proves the key holder signed the `tenantId` field; it does not prove that tenant falls under the producer's authority if the producer holds overly broad signing keys.

## 8. Verifying Before Business Processing

Consumers should perform steps in sequence:

1. Receive the envelope with size limits and basic structural checks.
2. Verify the algorithm is in the consumer's allowlist.
3. Look up the key by `keyId`; reject nonexistent or revoked keys.
4. Reconstruct the signing input from metadata and the exact payload bytes received.
5. Verify the HMAC/signature; if invalid, stop before deserializing into domain objects or invoking business listeners.
6. Validate timestamp, schema version, event type, target, and authorization.
7. Check whether the event ID was already processed and apply deduplication.
8. Deserialize the verified payload, then dispatch to the application handler.

Example application-level verification flow:

```java
VerifiedEvent verifyAndDecode(ReceivedEnvelope envelope) {
    requireAllowedAlgorithm(envelope.signature().algorithm());

    var key = keyProvider.findVerificationKey(
        envelope.metadata().keyId()
    ).orElseThrow(UnknownSigningKeyException::new);

    boolean valid = integrityVerifier.verify(
        key,
        envelope.metadata(),
        envelope.payloadBytes(),
        envelope.signatureBytes()
    );

    if (!valid) {
        throw new InvalidMessageSignatureException();
    }

    validateFreshness(envelope.metadata().occurredAt());
    authorizePublisher(envelope.metadata());
    validateSchema(envelope.metadata().eventType(),
                   envelope.metadata().schemaVersion());

    return decoder.decodeVerified(envelope);
}
```

`ReceivedEnvelope`, `keyProvider`, `integrityVerifier`, and the validation functions are application-defined abstractions. The essential rule is that business handlers receive only `VerifiedEvent`; never leave an alternate code path that bypasses verification and invokes listeners directly with untrusted data.

If the envelope uses JSON, an outer parser still has to read certain fields to extract `keyId` and payload bytes. Enforce limits on size, JSON nesting depth, field counts, and encoding before parsing to prevent oversized or malicious structures from exhausting resources. Never perform business deserialization or side effects before signature verification succeeds.

## 9. Replay Protection and Handling Duplicates

A validly signed message can still be replayed. An attacker or a malfunctioning consumer could resend an exact old message to trigger duplicate side effects. A signature proves the message was not altered; it does not prove the message has never been processed before.

Common safeguards:

- Every event carries a unique `eventId`, stable across all redeliveries.
- Consumers record processed event IDs with unique constraints or an inbox table.
- Writing the deduplication record and applying business updates happen in the same transaction when sharing a database.
- Timestamps or `expiresAt` bound the acceptance window when business semantics allow.
- For financially impactful commands, use idempotency keys with external systems and store external references.

Do not rely solely on timestamps for replay protection. Messages can sit in brokers or legitimate retries longer than an expected time window; conversely, an attacker can replay immediately within that window. Durable deduplication by event ID is the primary defense against duplicate business effects. Timestamps help catch excessively stale messages or abnormal clock skew.

If the same event ID arrives with a different payload or metadata, do not treat it as a normal duplicate. This may indicate a producer bug or tampering. Compare stored digests and route conflicting cases to a security incident/quarantine workflow.

## 10. Key Management and Key Rotation

Signing keys are security assets. If an HMAC secret or private key leaks, an attacker can forge messages accepted by consumers. Never store keys in source code, config files committed to Git, container images, or logs.

A key management workflow should include:

- Storing secrets/private keys in an appropriate secret manager, KMS, or HSM.
- Least-privilege permissions: publishers have signing rights; consumers only have verification rights when using asymmetric signatures.
- Each key has a unique `keyId`, status, and validity window.
- Supporting a transition period: publishers sign with the new key while consumers temporarily accept both new and old keys.
- Revoking the old key after valid message retention/retry windows expire.
- Emergency procedures for key compromise: halt signing, revoke keys, update trust stores, and audit issued messages.

With HMAC, every consumer holding the secret can produce a valid MAC. If consumers only need to verify and should not have permission to emit messages, consider digital signatures so only the publisher holds the private key. With multiple producers, issue separate key pairs per producer or trust domain to limit blast radius if one key is compromised.

Never let messages choose arbitrary algorithms. Consumers should configure expected algorithms per producer type or trust domain; `algorithm` in the envelope is only compatibility metadata to verify, not permission to instruct consumers to downgrade to weak algorithms.

## 11. Integrating with Spring Modulith Externalization

Business modules should publish internal events via `ApplicationEventPublisher` and keep event contracts broker-agnostic. When sending externally, externalization selects eligible events, maps them to stable integration payloads, and delivers payloads through broker adapters.

Serialization and signing can be placed in an adapter/decorator at the externalization boundary:

1. Receive the event selected for externalization.
2. Map to an integration DTO; never serialize internal entities or aggregates directly.
3. Serialize the DTO into a byte array exactly once.
4. Build metadata including event type, event ID, schema version, timestamp, target, tenant, and key ID.
5. Compute the MAC/signature over metadata plus payload bytes.
6. Package the envelope and send via Kafka/AMQP/JMS or the configured transport.

The consumer adapter receives the envelope, verifies the signature, checks authorization and deduplication, and only then passes the verified payload to the application handler. Business modules do not need direct dependencies on cryptographic libraries or broker clients.

Spring Modulith does not automatically sign application events simply because they are externalized. If an application requires message integrity, explicitly implement or configure signing/verification at the transport boundary. For custom transports, place this logic in an adapter implementing the externalization SPI supported by your Spring Modulith version; for built-in adapters, use an appropriate extension point or integration wrapper without creating two parallel send paths.

The Event Publication Registry still tracks externalizer publications. Mark a publication complete only after the adapter completes sending according to chosen semantics. Signing successfully in memory does not mean the broker received the message; likewise, broker receipt does not prove downstream consumers verified and processed it successfully.

## 12. TLS, Broker ACLs, and Message Signatures

A message integrity design should combine multiple layers:

| Layer | Control | Goal |
|---|---|---|
| Application | HMAC/digital signature on envelope | Protect end-to-end content and authenticate the signer |
| Transport | TLS/mTLS | Protect data in transit and authenticate connected endpoints |
| Broker | ACLs by exchange/topic/queue/vhost | Restrict who can publish, consume, or bind |
| Consumer | Signature verification, schema validation, authorization | Forward only valid messages to business processing |
| Business | Idempotency, state validation, auditing | Prevent replays and invalid side effects |

Enable TLS/mTLS for producer-broker and consumer-broker connections. Broker ACLs must restrict producers to publishing only to permitted destinations and consumers to reading only required queues. Message signatures add end-to-end proof even when messages are stored, bridged, or forwarded across multiple separate TLS connections.

Signatures do not encrypt payloads. If messages contain sensitive data, encrypt at the transport or payload layer per confidentiality requirements. Also limit data in integration events to what is strictly necessary; never emit tokens, passwords, or unrelated personal information.

## 13. Handling Invalid Messages

Messages with invalid signatures, nonexistent key IDs, or mismatched metadata must be treated as security or contract errors, not routine transient failures. Infinitely retrying a message with a bad signature only repeats the same failure.

| Scenario | Recommended Handling |
|---|---|
| Invalid signature/MAC | Reject and quarantine/DLQ per policy; raise a security alert |
| Unknown or revoked key | Reject; inspect key rotation and trust configuration |
| Disallowed algorithm | Reject; never fall back to weaker algorithms |
| Corrupted payload or unsupported schema | Quarantine, log safe error codes and correlation details |
| Key service temporarily unreachable | Bounded retries allowed since verification cannot yet be completed |
| Valid message with already-processed event ID | Ignore idempotently and record duplicate if needed |
| Valid event from unauthorized publisher | Reject per authorization policy and record security audit |

Never log secrets, full MACs, or sensitive payloads. Logs should capture sufficient investigative context such as event ID, event type, key ID, producer identity, target, verification error, and correlation ID. Storing a payload digest for comparison is acceptable, though a digest does not replace a signature.

## 14. Testing Message Integrity

Tests must demonstrate both valid cases and tampering cases:

| Scenario | Expected Outcome |
|---|---|
| Intact payload and metadata | Verification succeeds, handler is allowed to run |
| Single payload byte modified | MAC/signature invalid, handler does not run |
| Event type or schema version modified | Verification fails |
| Tenant, target, or routing context modified | Verification fails if included in signing input |
| Wrong secret/public key used | Verification fails |
| Unknown or revoked key ID | Message rejected per policy |
| Algorithm swapped in envelope | Never downgrades or picks an algorithm outside the allowlist |
| Replaying the same event ID | Produces no second business effect |
| Same event ID with different payload | Treated as a conflict or security incident |
| Message too old or expired | Rejected per freshness policy |
| Key rotation | Messages signed with new key accepted; old key accepted only during transition |
| Temporary key service failure | Bounded retries without bypassing verification |
| Oversized envelope or malformed structure | Rejected before excessive resource consumption |

Unit tests should verify deterministic signing inputs, individual field mutations, and MAC comparisons. Integration tests must send envelopes through a real broker or test container to verify serializers, headers, and adapters do not mutate signed bytes. Consumer tests must prove business listeners are never invoked when verification fails.

## 15. Observability and Auditing

Monitor these metrics:

- Message verification successes/failures by producer, event type, and target.
- Unknown/revoked key counts and key lookup errors.
- Messages quarantined or sent to DLQ due to integrity failures.
- Duplicate event IDs and conflicts sharing an ID with differing payloads.
- Verification latency and KMS/secret manager key lookup latency.
- Key age, rotation timestamps, and revocation timestamps.
- Incomplete externalization publications in the Event Publication Registry.

Logs/audits should record producer identity, key ID, event ID, event type, schema version, target, verified tenant, signature verification result, and correlation ID. Avoid using high-cardinality event IDs or tenant IDs as metric labels if doing so causes time-series explosion; keep specific identifiers in logs and traces.

When integrity failures spike suddenly, check serializer versions, key rotations, adapters, broker bridges, and publish permissions. If key compromise is suspected, revoke the key per procedure, determine the affected message timeframe, and reconcile effects already executed by consumers.

## 16. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Hashing payloads only with unkeyed SHA-256 | Attackers can alter payloads and recompute hashes | Use HMAC or digital signatures |
| Signing only the payload | Tenant, type, or target metadata can be altered | Sign both critical metadata and payload bytes |
| Re-serializing before verification | Formatting differences alter byte sequences or create canonicalization bugs | Verify exact received bytes or use standard canonical format |
| Sharing one HMAC secret across trust domains | One compromised consumer can impersonate other producers | Separate keys or use asymmetric signatures |
| Trusting message-declared algorithms | Enables downgrade or algorithm confusion attacks | Enforce algorithm allowlists via policy |
| Treating a valid signature as authorization | A key-holding publisher can emit events outside its scope | Enforce identity, tenant, and business permissions separately |
| Lacking replay protection | Valid messages are resent to repeat side effects | Durable deduplication by event ID |
| Logging secrets/MACs/payloads | Leaks security assets and sensitive data | Log minimal metadata, never secrets |
| Assuming the Event Publication Registry verifies signatures | Broker-level tampering goes undetected | Separate registry tracking from cryptographic verification |

## 17. Message Protection Workflow

```mermaid
flowchart TD
    A[Module publishes application event] --> B[Select integration event]
    B --> C[Map DTO and serialize exactly once]
    C --> D[Build metadata and target]
    D --> E[HMAC or digital signature]
    E --> F[Externalization adapter sends envelope]
    F --> G[Consumer receives envelope]
    G --> H{Signature valid?}
    H -->|No| I[Reject / quarantine / security audit]
    H -->|Yes| J[Check freshness, schema, and authorization]
    J --> K{Event ID already processed?}
    K -->|Yes| L[Ignore idempotently]
    K -->|No| M[Deserialize and process business logic]
    M --> N[Persist deduplication and result]
```

Message integrity must be implemented at the externalization boundary and consumer ingress. Sign exact payload bytes together with metadata affecting semantics and routing, manage keys per trust domain, verify before business processing, and defend against replays using event IDs and durable deduplication state. Combine signatures with TLS, broker ACLs, authorization, and the Event Publication Registry to protect every stage without conflating their responsibilities.

## References

- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Java Cryptography Architecture — Message Authentication](https://docs.oracle.com/en/java/javase/21/security/java-cryptography-architecture-jca-reference-guide.html)
- [RFC 2104 — HMAC](https://www.rfc-editor.org/rfc/rfc2104)
- [RFC 8785 — JSON Canonicalization Scheme](https://www.rfc-editor.org/rfc/rfc8785)
