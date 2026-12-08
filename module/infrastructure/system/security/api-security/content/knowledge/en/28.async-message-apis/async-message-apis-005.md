# Encryption, Integrity, and Key Rotation

In async/message API systems, producers send events or commands to a broker, queue, or stream; consumers may process them seconds or hours later, or replay them from storage. Messages may traverse multiple brokers, replicas, connectors, dead-letter queues (DLQs), logs, and analytics systems. TLS protects a connection, but messages can persist long after the connection closes and be read by different consumers at different times.

Therefore, three goals must be distinguished:

- **Confidentiality:** only authorized components can read the message contents.
- **Integrity:** detect if a message was modified or substituted in transit or at rest.
- **Authenticity:** verify that a message was created by a producer or principal holding a valid key.

Encryption protects confidentiality; authenticated encryption such as AES-GCM also verifies integrity and authenticates data using a symmetric key. HMAC or digital signatures can prove a message was created by a party holding the corresponding key. These mechanisms do not by themselves prevent replay, duplicate delivery, or unauthorized business processing by consumers. They must be combined with identity, authorization, event IDs, idempotency, and key lifecycle management.

**Key rotation is part of the message lifecycle:** the system must know which key encrypted or signed older messages, which consumers still need that key, when a key can be retired, and how to respond if a key is compromised.

## 1. Threat Model for Asynchronous Messages

Before choosing algorithms, map where messages travel, who can read/modify/replay them, and which components are allowed to decrypt or verify them.

A typical flow:

```mermaid
flowchart LR
    P[Producer] -->|TLS / mTLS| B[Broker]
    B -->|TLS / mTLS| C1[Consumer A]
    B -->|TLS / mTLS| C2[Consumer B]
    B --> DLQ[Dead-letter queue]
    B --> ARC[Archive / Replay store]
    KMS[KMS / HSM] --> P
    KMS --> C1
    KMS --> C2
```

Common risks include:

- Someone with read access to the broker or backups reads payloads containing personal data, financial details, or secrets.
- A compromised producer emits forged events that are syntactically valid but from the wrong origin.
- A message's header, tenant, event type, amount, or recipient is altered after signing/encryption.
- An attacker replays a valid message to trigger a side effect a second time.
- A consumer authorized to read a topic should not be able to read every sensitive field.
- Keys leak via source code, container images, environment dumps, logs, or configuration files.
- Older consumers can no longer decrypt messages because a key was deleted too early.
- A key compromise allows an attacker to decrypt collected ciphertexts or forge new messages.
- Messages are moved to DLQs, archives, or replay tools where the same protections are not enforced.

### 1.1. Data and Consumer Classification

Not every message requires the same protection level. Classify payloads and list consumers by purpose:

| Data Category | Examples | Protection Approach |
|---|---|---|
| Public or low sensitivity | Public catalog update events | TLS, broker ACLs, integrity per threat model |
| Internal | Job status, operational metadata | TLS/mTLS, topic ACLs, integrity |
| Personal data | Email, address, account information | Restrict consumers, encryption at rest/in transit, potentially message-level encryption |
| Financial or highly sensitive | Payment instructions, account numbers, identity data | Message-level AEAD, dedicated key access, auditing, short retention |
| Authentication secrets | Passwords, API keys, refresh tokens | Avoid putting in events; if required by business logic, use secret references or specialized design |

A consumer authorized to subscribe to a topic is not necessarily authorized to decrypt every field. If different consumer groups have different needs, consider splitting topics, splitting payloads, or encrypting sensitive fields separately.

## 2. TLS, Encryption at Rest, and Message-Level Encryption

These three layers protect different boundaries:

| Mechanism | Protects Against | Does Not Automatically Protect Against |
|---|---|---|
| TLS between producer and broker | Eavesdropping/tampering on the network connection | Broker admins, authorized readers, data persisted in broker/backups |
| TLS/mTLS between broker and consumer | Broker-consumer transport and transport-layer workload identity | Over-privileged consumers or payload exposure after decryption |
| Broker encryption at rest | Unauthorized access to disks, snapshots, or storage per threat model | Broker processes/admins with plaintext read access |
| Message-level encryption | Keeps payload encrypted inside broker, DLQs, or archives | Unencrypted metadata, leaked keys, compromised legitimate consumers |
| Digital signature/HMAC | Detects tampering and verifies origin per key model | Confidentiality, replay, or business authorization |

TLS remains necessary even when message-level encryption is used. TLS protects credentials, metadata, and key exchange; message encryption protects payloads across multiple hops and storage lifetimes.

### 2.1. When Is Message-Level Encryption Needed?

Consider encrypting payloads at the producer before publishing when:

- Broker operators must not be able to read payloads.
- Messages cross multiple systems or trust zones.
- Messages are retained long-term in archives, backups, or DLQs.
- Only specific consumers are permitted to read sensitive fields.
- Policy requires data protection even if the broker or a connector is compromised.

If the broker needs to filter or route by event type, tenant, or partition key, keep minimal metadata in cleartext and encrypt the payload. Cleartext metadata can still reveal activity, tenants, sizes, and timing; minimize or obfuscate it if sensitive.

### 2.2. Do Not Blindly Encrypt the Entire Message

Encrypting the entire message can prevent the broker from reading routing keys, schema versions, or event types. Before choosing, identify which fields the broker must inspect and which fields must remain confidential. Avoid placing emails, full names, account numbers, or tokens into headers or partition keys merely because the body is encrypted.

An envelope typically keeps required metadata such as `kid`, algorithm profile, event type/version, message ID, and wrapped data key, while the payload is encrypted. Metadata must be minimal, contain no secrets, and be bound to the ciphertext via additional authenticated data (AAD) or a signature.

## 3. Choosing the Right Cryptographic Primitives

Never invent encryption algorithms or protocols. Use standard libraries and reviewed profiles.

### 3.1. Authenticated Encryption (AEAD)

AEAD simultaneously encrypts plaintext and authenticates both ciphertext and additional authenticated data. A common choice is AES-GCM with a 128-bit tag and 96-bit nonce. ChaCha20-Poly1305 is also a widely used AEAD where well-supported by the environment.

AEAD provides:

- Confidentiality of the plaintext.
- Integrity of the ciphertext and AAD.
- Confirmation that the message was not modified if tag verification succeeds.

AEAD does not uniquely prove a specific producer if multiple producers share the same symmetric key. Any party holding the key can produce a valid ciphertext and tag. If individual producer attribution is required across multiple consumers, consider digital signatures or per-producer keys.

### 3.2. HMAC

HMAC (e.g., HMAC-SHA-256) produces a message authentication code using a shared secret. Consumers can verify that the message was created by a party holding the same key and has not been altered.

HMAC fits cases where authorized parties share trust in a secret. However, any party holding the key can generate a valid MAC; a consumer cannot prove to a third party that only a specific producer created the message. With many independent consumers, sharing the same HMAC key widens forgery risk if one consumer is compromised.

### 3.3. Digital Signatures

Digital signatures use a private key to sign and a public key to verify. The producer holds the private signing key; consumers only need the public key. This works well when multiple consumers must verify origin without being able to forge signatures.

Algorithm choices may include Ed25519 or RSA-PSS according to policy and supported libraries. ECDSA is also widely used, though implementations must safely manage signing nonces. Choose algorithms based on standards, compatibility, and organizational cryptographic guidelines.

A signature proves data was signed by a key; it does not itself prove an operator or end user approved the business action. Bind keys to producer identities, tenants, topics, and publish permissions in a trusted registry.

### 3.4. Distinguishing Integrity, Authenticity, and Authorization

| Control | Question Answered |
|---|---|
| AEAD/HMAC/signature | Was the data modified? Did a valid key produce it? |
| Producer identity | Which producer/service owns this key? |
| Topic ACL / publish authorization | Is that producer allowed to send this event type to this topic? |
| Consumer authorization | Is the consumer allowed to receive and decrypt this data class? |
| Business validation | Is the event valid against current business state? |
| Idempotency/replay protection | Has the event already been processed or expired? |

A validly signed message can still be an unauthorized command, a replayed old event, or invalid business data. Consumers must enforce all applicable checks.

## 4. Envelope Encryption and Data Key Management

In messaging systems with long-lived storage or multiple consumers, envelope encryption separates the key that encrypts data from the key that protects keys:

- **DEK (Data Encryption Key):** the key that encrypts the actual payload.
- **KEK (Key Encryption Key):** a key in KMS/HSM used to wrap/unwrap DEKs.
- **Wrapped DEK:** a DEK encrypted with a KEK and stored inside the message envelope.

Encryption flow:

1. Producer requests a DEK from KMS or generates one via an approved mechanism.
2. Producer receives the plaintext DEK and wrapped DEK.
3. Producer uses the DEK with AEAD to encrypt the payload and AAD.
4. Producer clears/releases the plaintext DEK from scope as thoroughly as possible.
5. Message carries ciphertext, nonce, tag (if stored separately), wrapped DEK, key version, and minimal metadata.

Decryption flow:

1. Consumer validates the message envelope and checks that metadata and algorithm profile are allowed.
2. Consumer resolves the KEK version from a key reference permitted by the trust registry.
3. Consumer calls KMS to unwrap the DEK using its workload identity and decrypt permissions.
4. Consumer verifies the AEAD tag and AAD before using any plaintext.
5. Consumer parses and validates the payload after cryptographic verification succeeds.

### 4.1. Message Envelope Example

```json
{
  "envelopeVersion": 1,
  "eventType": "PaymentAuthorized",
  "schemaVersion": 2,
  "messageId": "evt-01J...",
  "producerId": "payments-service",
  "tenantRef": "tenant-17",
  "encryption": {
    "algorithm": "A256GCM",
    "keyEncryptionAlgorithm": "KMS-ENVELOPE",
    "kekRef": "payments-data-key-v4",
    "wrappedDek": "base64...",
    "nonce": "base64...",
    "tagLength": 128
  },
  "ciphertext": "base64...",
  "signature": {
    "algorithm": "Ed25519",
    "kid": "payments-producer-sign-v3",
    "value": "base64..."
  }
}
```

This is an illustrative structure, not a standard wire format. In some libraries, the tag is appended to the ciphertext; in other designs, it is stored separately. Producers and consumers must agree on one canonical encoding, size limits, and explicit versioning.

Never place plaintext DEKs or KEKs in messages, headers, logs, or schema registries. `kekRef` is strictly an identifier looked up against an allowlist/KMS policy, not an arbitrary message-controlled URL. Encryption/KEK key IDs and signing key IDs should be separate fields; avoid an ambiguous `kid` selecting keys for multiple purposes.

### 4.2. Per-Message DEK vs. Batch DEK

A dedicated DEK per message limits blast radius and simplifies per-key nonce management, but increases KMS calls or wrap/unwrap overhead. Data keys may be cached or derived under a reviewed profile or reused across a batch, provided nonce uniqueness, per-key message/byte limits, and rotation are strictly handled.

Never reuse the same DEK and fixed nonce across different plaintexts. With AES-GCM, nonce reuse under the same key can break both confidentiality and authenticity. When retrying a publish of the exact same generated ciphertext, resend the stored bytes rather than encrypting different plaintext with the same key/nonce pair.

### 4.3. KEK Rotation Differs from DEK Rotation

Rotating only a KEK lets you re-wrap DEKs with the new KEK without decrypting and re-encrypting every payload, if the KMS and format support it. If a DEK or payload algorithm is compromised or deprecated, payloads may need to be decrypted and re-encrypted under a new DEK.

Keep these distinct:

- Rotating a KEK updates protection/control over DEKs.
- Rotating a DEK replaces the key directly protecting payloads.
- Rotating a signing key replaces the key proving message origin.
- Rotating a TLS certificate updates transport channel security.

Performing one type of rotation does not automatically fulfill the others.

## 5. Nonces, AAD, and Message Encoding

### 5.1. Nonces Must Be Unique Under the Same Key

With AES-GCM, a nonce must never repeat under the same key. This is a core cryptographic requirement, not a performance optimization.

Practices:

- Use a 96-bit nonce per standard AES-GCM profiles.
- Generate nonces via a CSPRNG or a managed counter/sequence guaranteeing uniqueness.
- If using counters, ensure no collisions across processes, instances, restarts, failovers, and producers sharing a key.
- If using random nonces, evaluate collision probability for total messages per key and enforce library/standard usage limits.
- Track key usage and rotate before algorithm/profile limits are reached.
- Never reuse a nonce when re-encrypting or retrying with modified plaintext.

Per-message DEKs simplify nonce management, but should not be an excuse to skip nonce controls. Store the nonce in the envelope; nonces do not need to be secret, but must be authenticated alongside the ciphertext.

### 5.2. Additional Authenticated Data (AAD)

AAD is unencrypted metadata authenticated by AEAD. Bind the ciphertext to:

For messages that may be routed to retry topics or DLQs, bind AAD to the event's original logical topic. Consumers must preserve trusted metadata about the original topic to reconstruct AAD during replay; never use the current physical queue name in place of the logical origin topic.

- Topic or logical channel.
- Event type and schema version.
- Message ID.
- Tenant identifier determined by the trust model.
- Producer identity or key context.
- Envelope version.

Canonical AAD example:

```text
aad = encodeLengthPrefixed(
  envelopeVersion,
  logicalOriginTopic,
  eventType,
  schemaVersion,
  messageId,
  tenantRef
)
```

Do not concatenate strings naively like `topic + eventType + id` without unambiguous delimiters or length encoding; two different tuples could produce identical concatenated bytes. Use canonical encoding with a fixed schema or length prefixing.

When decrypting, the consumer must reconstruct the exact AAD from received metadata and trusted subscription/routing context. If an attacker alters `tenantRef`, `topicName`, or `eventType`, tag verification must fail. Never take AAD from an unverified client source different from the verified metadata.

### 5.3. Sign the Exact Bytes, Not an Arbitrarily Re-Serialized Object

For HMAC or digital signatures, producer and consumer must agree on the exact bytes being signed. If the producer signs JSON serialization A while the consumer parses and re-serializes to JSON B, key ordering, whitespace, escaping, or number formatting may differ.

Options:

- Sign raw payload bytes plus selected headers using a canonical signing format.
- Use a standardized, versioned canonical serialization.
- Use a reviewed message-signing standard/profile that explicitly defines covered components.

Do not parse and reconstruct JSON before verification if the signature covers the original raw bytes. Do not allow proxies or middleware to modify signed headers or payloads without re-signing.

## 6. Encryption and Decryption in Java

The example below illustrates AES-GCM using JCA. Real key management should use KMS/HSM or a secret/key management service; never hardcode keys in source code.

### 6.1. Encryption

```java
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import java.security.SecureRandom;

public final class MessageCrypto {
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;
    private static final SecureRandom RNG = new SecureRandom();

    public record Encrypted(byte[] nonce, byte[] ciphertextAndTag) {}

    public static Encrypted encrypt(
            SecretKey dek,
            byte[] plaintext,
            byte[] aad
    ) throws Exception {
        byte[] nonce = new byte[NONCE_BYTES];
        RNG.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
            Cipher.ENCRYPT_MODE,
            dek,
            new GCMParameterSpec(TAG_BITS, nonce)
        );
        cipher.updateAAD(aad);

        byte[] ciphertextAndTag = cipher.doFinal(plaintext);
        return new Encrypted(nonce, ciphertextAndTag);
    }
}
```

JCA typically returns ciphertext with the authentication tag appended by `doFinal`; the envelope format must specify how to split or store the tag if separated. A random 96-bit nonce is a common illustration, though at very high throughput you must calculate collision probability and cap invocations per key; per-message DEKs or guaranteed-unique nonce allocation under a reviewed profile may be used.

### 6.2. Decryption and Tag Verification

```java
public static byte[] decrypt(
        SecretKey dek,
        byte[] nonce,
        byte[] ciphertextAndTag,
        byte[] aad
) throws Exception {
    if (nonce == null || nonce.length != 12) {
        throw new SecurityException("Invalid nonce length");
    }

    Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
    cipher.init(
        Cipher.DECRYPT_MODE,
        dek,
        new GCMParameterSpec(128, nonce)
    );
    cipher.updateAAD(aad);

    // AEADBadTagException or authentication errors must reject the message.
    return cipher.doFinal(ciphertextAndTag);
}
```

Never consume plaintext before `doFinal` completes successfully. Never catch a tag error and continue parsing partial data. When a tag fails, treat the message as untrusted, route it to quarantine/DLQ per policy, and emit an appropriate alert.

### 6.3. Production Code Considerations

- Verify `kid`, algorithm profile, and key purpose against a trusted registry before calling KMS.
- Bound envelope, nonce, wrapped key, and ciphertext sizes before allocating large buffers.
- Use key lengths matching the AES profile; never arbitrarily truncate or hash keys.
- Never share `Cipher` instances unsafely across threads or messages.
- Never log plaintext, keys, wrapped keys containing secrets, or data-bearing exception dumps.
- Distinguish transient KMS errors from permanent cryptographic errors such as bad tags or unknown keys.
- Maintain fixed test vectors to verify interoperability between producers and consumers.

## 7. HMAC and Digital Signatures for Messages

AEAD authenticates ciphertext for parties holding the encryption key. When a producer signature independent of encryption is needed, add a signature over the message envelope or canonical bytes.

### 7.1. HMAC Example in Java

```java
import javax.crypto.Mac;
import javax.crypto.SecretKey;
import java.security.MessageDigest;

static byte[] hmacSha256(SecretKey key, byte[] message) throws Exception {
    Mac mac = Mac.getInstance("HmacSHA256");
    mac.init(key);
    return mac.doFinal(message);
}

static boolean verifyHmac(
        SecretKey key,
        byte[] message,
        byte[] receivedMac
) throws Exception {
    byte[] expected = hmacSha256(key, message);
    return MessageDigest.isEqual(expected, receivedMac);
}
```

`MessageDigest.isEqual` provides constant-time comparison in the Java API; avoid `Arrays.equals` for MAC or secret comparisons where timing leakage is a concern. In multi-consumer systems, consider per-producer keys or asymmetric signatures so one consumer cannot forge messages from a producer.

### 7.2. Signing the Envelope

A signature can cover a canonical representation including:

```text
signatureInput = encodeWithFixedSchema(
  envelopeVersion,
  producerId,
  signingKeyId,
  topic,
  eventType,
  schemaVersion,
  messageId,
  createdAt,
  payloadDigest
)
```

The producer signs `signatureInput` with its private key; consumers retrieve the public key from a trust registry and verify it. If the payload is encrypted, `payloadDigest` can be the digest of the ciphertext or envelope bytes. Precisely define signed byte ranges, encoding order, and handling of mutable headers.

Do not trust a self-declared `producerId` solely because it appears in the signature input. After verifying the signature, the consumer must map the key ID to a producer identity and verify that producer is authorized to publish that event type/topic.

### 7.3. Combining Encryption and Signatures

If both confidentiality and proof of producer origin are needed, specify whether the signature covers plaintext or ciphertext and define processing order. For example, signing ciphertext/envelope lets consumers verify the producer before calling KMS to decrypt; signing plaintext requires decrypting before verifying. Each approach has distinct semantics and metadata exposure.

Never combine `sign-then-encrypt` or `encrypt-then-sign` via ad-hoc byte concatenation. Use a reviewed standard/profile (such as JWE/JWS structures or an appropriate cryptographic container) defining canonical bytes, key purposes, algorithm allowlists, AAD, signature coverage, and error handling. For most message APIs, AEAD already suffices to detect tampering among DEK holders; add signatures only when the threat model requires verifying the producer independently of consumers.

### 7.4. Signatures Do Not Prevent Replay

A validly signed message can still be replayed multiple times. Consumers must check `messageId`/event ID, timestamps, expiry, sequence numbers, or business idempotency. A signature proves origin and integrity; it does not prove the message has not already been processed.

## 8. Consumer Processing Order

Consumers should never deserialize and execute business commands before completing cryptographic verification. A reference pipeline:

```mermaid
flowchart TD
    A[Receive envelope] --> B[Limit size and parse outer framing]
    B --> C[Validate version, kid and algorithm allowlist]
    C --> D[Resolve trusted key / unwrap DEK]
    D --> E[Verify AEAD tag and AAD]
    E --> F[Verify producer signature if required]
    F --> G[Parse authenticated payload]
    G --> H[Validate event schema and producer authorization]
    H --> I[Check expiry, replay and idempotency]
    I --> J[Validate business state]
    J --> K[Commit side effect and inbox atomically]
    K --> L[Acknowledge message]
```

Exact step order depends on the protocol. For instance, a signature over ciphertext can be verified before calling KMS unwrap to reject forged ciphertexts early; the AEAD tag must still be verified before using plaintext. Regardless of order, never parse or execute cryptographically unverified payloads.

### 8.1. Checking Keys and Algorithms Before Decryption

- Accept only supported envelope versions.
- `kid` must exist in the trust registry for the matching issuer/producer/topic.
- Algorithm must be in the allowlist and match the key's type and purpose.
- Reject message-selected `alg` values that violate policy.
- Do not try multiple keys or algorithms in a fallback loop.
- Classify unknown keys or algorithms clearly: it may be a message arriving slightly ahead of key propagation, or a forged message. Retry only within a bounded window if there is evidence of an active rotation.

### 8.2. Parse After Verification

After AEAD/signature verification succeeds, parse the payload according to its schema version. Still validate data types, sizes, enums, nesting depth, tenant, producer permissions, and business invariants. A validly signed message can still contain bad data from a producer bug or a compromised producer.

## 9. Replay, Duplicate Delivery, and Idempotency

Message brokers typically provide at-least-once delivery; a message may be redelivered after a consumer crash, ack timeout, or network failure. Encryption and signatures do not eliminate duplicate delivery.

Recommended fields:

- Unique `messageId` or `eventId` stable across retries.
- Signed/authenticated `createdAt` or issued-at timestamp.
- `expiresAt` or TTL if the message has a business validity window.
- `producerId`, `eventType`, `schemaVersion`.
- Business/idempotency key appropriate for the side effect.

Consumers can use an inbox table with a unique constraint on `(producer_id, message_id)` or an equivalent key. Record the processed message and side effect in the same transaction whenever possible. When downstream calls sit outside the transaction, use provider idempotency keys and reconciliation.

Never rely on timestamps alone to prevent replay; a valid message within the time window can be replayed repeatedly. Never generate a new message ID on retry for the same logical event.

## 10. Key Lifecycle and Key Access Control

Keys need an explicit lifecycle covering creation, distribution, active use, rotation, revocation, and destruction.

| State | Purpose | Rules |
|---|---|---|
| `PREPARED` | Key created but not yet active for writing | Distribute public key/reference and grant purpose-scoped access prior to activation |
| `ACTIVE_WRITE` | Key permitted for its assigned write purpose (encrypt or sign) | Usable only by authorized producers/services |
| `ACTIVE_READ` | Key permitted for its assigned read purpose (decrypt or verify) | Consumers granted only the keys/topics/tenants they require |
| `READ_ONLY` | Retired from new messages; only decrypts or verifies existing data | Retained until backlogs, archives, and replay windows no longer depend on it |
| `REVOKED` | Key no longer trusted or compromised | Reject usage per incident policy; assess affected data |
| `DESTROYED` | Key material destroyed per policy | Data relying solely on this key becomes unrecoverable |

A key may have distinct states per purpose. Signing keys, encryption keys, KEKs, and TLS keys should never be shared simply to reduce key count.

### 10.1. Least Privilege for KMS

Separate permissions:

- Producers can generate/obtain DEKs or encrypt using designated keys; they have no key administration permissions.
- Consumers can decrypt only the keys/topics/tenants they require.
- Key administrators manage policies and rotation, without default access to read business payloads.
- Auditors can inspect metadata and logs, without permission to export key material.
- CI/CD deploys only required references and policies, never receiving plaintext master keys.

Use workload identities/roles rather than static keys in source code or shared environments. Scope keys by environment, tenant, topic, and purpose. Audit all create, encrypt/decrypt, grant/revoke, rotate, and destroy operations.

### 10.2. Protecting Keys In-Process

Never log keys or place them into exception messages, heap dumps, debug endpoints, or support bundles. Minimize how long plaintext keys remain in memory, avoid unbounded caching, and restrict access to the host and process. In Java, complete erasure of every copy cannot always be guaranteed due to GC/JIT; rely on KMS/HSM and minimize exposure rather than claiming absolute zeroization.

### 10.3. Never Put Keys in Messages or Schema Registries

Messages should carry only key references, key versions, or wrapped DEKs. Never send plaintext symmetric keys, private keys, or passwords to the broker. Schema registries store schemas and metadata; never turn them into secret stores.

## 11. Routine Rotation Procedures

Routine rotation requires an overlap window so producers and consumers transition without breaking reads of messages already sitting in queues.

### 11.1. Symmetric Encryption / KEK Rotation

1. Create a new KEK/DEK version in KMS with a distinct identifier.
2. Grant decrypt permissions to consumers that will read new messages; verify access via workload identity.
3. Deploy consumers capable of reading both old and new key versions.
4. Verify KMS/key registry propagation before switching producers.
5. Switch producers to encrypt/wrap DEKs using the new version.
6. Monitor message ratios by `kid`/key version and decryption errors.
7. Keep the old key in decrypt-only mode for valid backlogs, retries, DLQs, archives, and replays.
8. Re-wrap DEKs or re-encrypt long-lived stored data if required by policy.
9. Once no valid data depends on the old key and retention permits, revoke and destroy it per procedure.

### 11.2. Signing Key Rotation

For asymmetric signatures:

1. Generate a new key pair; private key stays in KMS/HSM, public key is distributed via an internal trust registry/JWKS.
2. Consumers receive the new public key before the producer begins signing with it.
3. Producer switches to signing with the new private key and writes the new `kid` into envelopes.
4. Consumers temporarily accept both old and new keys.
5. Wait for older messages to age out of retention/replay windows, or define archive verification rules.
6. Retire the old public key once no valid messages need verification with it.

If consumers must verify archived messages years later, old public keys may need to outlive private keys. Public keys are not secret, but require trusted metadata and key history for auditing.

### 11.3. TLS Certificate Rotation

TLS certificates rotate under PKI/workload identity policies. With mTLS, ensure peer trust bundles receive the new certificate before the old certificate expires or is revoked. This is transport rotation and does not replace message encryption or signing key rotation.

## 12. Emergency Rotation on Key Compromise

If a key is compromised, prioritize halting continued usage and assessing impact. Never leave a compromised key active merely to avoid errors on older consumers.

### 12.1. If an Encryption Key or KEK Is Compromised

- Stop producers from using the compromised key; create a new key and restrict decrypt permissions.
- Revoke associated KMS grants, sessions, or workload credentials.
- Identify ciphertexts, wrapped DEKs, backups, DLQs, and archives that may be exposed.
- If an attacker obtained both ciphertext and the corresponding key/KEK, assume confidentiality of that data was breached.
- Re-encrypt stored data under a new key to protect future storage; this does not restore confidentiality to ciphertexts already exfiltrated.
- Inspect KMS, broker, and consumer access logs to determine scope.

### 12.2. If a Signing or HMAC Key Is Compromised

- Stop signing new messages with the compromised key.
- Revoke the key from the trust registry and distribute the replacement key.
- Determine the time window during which messages could have been forged.
- Do not blindly trust messages validly signed by the compromised key during that window; cross-check producer logs, event sources, and business state.
- If an HMAC key was shared across consumers, evaluate every key-holding party since any could forge MACs.
- Reprocess or quarantine at-risk messages per the incident plan; do not execute side effects automatically.

### 12.3. Do Not Delete Keys Before Mapping Dependencies

An emergency revocation may require rejecting even legitimate messages to protect the system. Still, assess the impact on backlogs and recovery. Key material may be held in isolated, approval-gated storage strictly for investigation or recovery, without allowing it back into normal processing paths.

## 13. Backlogs, Retries, DLQs, and Archives During Rotation

Asynchronous messages can outlive access tokens or service releases. Rotation must account for every location where messages are retained:

- Active queues/topics and replicas.
- Retry topics or delayed queues.
- DLQs and quarantine stores.
- Event archives, object storage, backups, and snapshots.
- Local consumer buffers or in-flight batches.
- Exports used for replay or disaster recovery.

Consumers must know which key versions remain authorized for reading and until when. Never delete an old key simply because producers switched to a new key; backlogs may still hold messages encrypted under the old key.

### 13.1. Re-Wrap vs. Re-Encrypt

If messages use envelope encryption and the DEK is not compromised, you can re-wrap only the DEK with the new KEK while leaving payload ciphertext untouched. This lowers cost and avoids parsing/re-serializing payloads.

If a DEK is compromised or the payload encryption algorithm/profile must change, decrypt and re-encrypt using a new DEK. When doing so, preserve the message ID and business identity, create a new envelope/version, and audit the link between old and new versions. Never create two logical events that cause consumers to execute side effects twice.

### 13.2. DLQs Are Not a Place to Bypass Controls

DLQs may hold undecryptable messages, bad tags, or schema errors. Restrict who can read DLQs; maintain encryption and proper retention; never dump plaintext into dashboards or logs. Replay tooling must verify keys/policies and replay protections before returning messages to topics.

Messages with bad AEAD tags or invalid signatures must not be retried indefinitely like network errors. Classify cryptographic failures as permanent or requiring quarantine; retry with limits only for transient KMS/network errors.

## 14. Multi-Tenancy and Multiple Consumers

In multi-tenant systems, a single key shared across all tenants increases blast radius. Depending on requirements, use per-tenant keys or a key hierarchy:

```text
Root / platform KEK (KMS/HSM)
    |
    +-- Tenant KEK A --> wrapped DEK for tenant A messages
    |
    +-- Tenant KEK B --> wrapped DEK for tenant B messages
    |
    +-- Tenant KEK C --> wrapped DEK for tenant C messages
```

Per-tenant keys strengthen isolation at the cost of more keys, policies, rotations, and operational overhead. An envelope key hierarchy and tenant-scoped KMS policies can help. Consumers must never pick a tenant key solely from a message-declared `tenantId`; verify the tenant in the trust context and AAD.

### 14.1. Fan-Out to Multiple Consumers

When an event goes to multiple consumers with different data permissions, options include:

- Splitting topics/payloads by consumer group or data classification.
- Encrypting the payload with a DEK and wrapping that DEK separately for each authorized consumer group.
- Encrypting only sensitive fields separately so other consumers read only non-sensitive parts.
- Combining broker ACLs and consumer identity with KMS decrypt authorization.

Never share the same symmetric signing key across all consumers if compromising one consumer would let it spoof the producer. Asymmetric signatures allow every consumer to verify via public key without granting signing power.

### 14.2. Routing Metadata Can Still Be Tampered With

Brokers typically route using topics, partition keys, or headers. If metadata is unauthenticated, an attacker could alter routing context or send a message to the wrong consumer. Bind critical metadata into AAD/signatures and enforce topic/producer ACLs. Consumers must verify that a message actually belongs to their subscription and tenant context.

## 15. Error Handling and Failure Policies

Not all decryption failures share the same root cause:

| Error | Classification | Recommended Behavior |
|---|---|---|
| Temporary KMS timeout or throttling | Transient | Retry with backoff/jitter, cap attempts, retain message |
| Unknown `kid` during rotation | Possibly transient or invalid | Bounded key-registry refresh; if still unknown, quarantine/reject |
| Invalid AEAD tag | Integrity/authentication failure | Never use plaintext; quarantine/DLQ and alert |
| Wrong AAD/topic/tenant | Context mismatch or tampering | Reject; investigate producer/routing |
| Invalid signature | Authenticity failure | Do not execute; quarantine and audit |
| Unsupported algorithm/envelope version | Contract/configuration issue | Do not fall back to weak algorithms; hold or DLQ per policy |
| Invalid payload schema after decryption | Producer bug or malicious input | Reject/quarantine; no side effects |
| Key revoked due to compromise | Security incident | Halt processing for affected key and follow incident policy |

Never ack a message before verifying it and persisting results per delivery semantics. At the same time, never let cryptographic failures redeliver forever in a poison-message loop. Use retry budgets, DLQs/quarantine, and alerts.

## 16. Logging, Auditing, and Monitoring

Logs and audits should support investigation without creating new data-leak paths.

Record:

- Message ID, event type, schema version, and topic/partition.
- Verified producer identity, consumer workload identity, and tenant reference.
- Key ID/version and algorithm profile, without key material.
- Encrypt/decrypt/verify outcomes, reason codes, and correlation IDs.
- KMS operation latency, throttling, errors, and key access decisions.
- Rotation state, producer cutover timestamps, consumer adoption, and key retirement.
- DLQ/quarantine counts, retry counts, and backlogs by key version.
- Replay/deduplication decisions and idempotency outcomes.

Never log plaintext payloads, DEKs/KEKs, private keys, HMAC secrets, unnecessary wrapped keys, or full ciphertexts into broadly retained systems. Even ciphertext reveals metadata, size, and frequency; restrict access and retention.

Useful metrics:

- Message encryption, decryption, and verification success and failure rates.
- AEAD tag failures, invalid signature rates, and unknown `kid` rates.
- KMS encrypt/decrypt latency, throttling, and availability.
- Message counts by key version, producer, and topic.
- Backlogs/DLQs still depending on older keys.
- Rotation propagation lag and count of consumers not yet holding the new key.
- Key usage over time with threshold alerts.
- Replay/duplicate detection and message expiry counts.

Avoid unbounded metric label cardinality using message IDs or user IDs. Use appropriate groupings/identifiers and keep fine details in access-controlled logs.

## 17. Testing Encryption, Integrity, and Key Rotation

Testing must cover cryptographic primitives, interoperability, the broker pipeline, and key lifecycle.

### 17.1. Cryptographic Matrix

| Scenario | Expected Result |
|---|---|
| Encrypt/decrypt with valid key and matching AAD | Exact plaintext recovered |
| Flip one byte of ciphertext | AEAD verification fails |
| Modify nonce or tag | Decryption fails |
| Modify tenant/topic/event type in AAD | Decryption/tag verification fails |
| Wrong key used | Decryption fails |
| Unknown `kid` | No fallback to arbitrary keys |
| Non-allowlisted algorithm | Rejected |
| Valid signature | Verification succeeds and producer mapping is valid |
| Modify signed payload/header | Signature verification fails |
| HMAC comparison | Uses constant-time comparison API |
| Nonce allocation across restarts/failovers | No reuse under the same key |
| Oversized or malformed envelope | Rejected prior to large memory allocations |

### 17.2. Rotation Matrix

| Scenario | Expected Result |
|---|---|
| Consumer receives new key before producer | Able to verify/decrypt new messages immediately when producer cuts over |
| Producer uses new key, backlog uses old key | Consumer reads both during overlap window |
| Old key in decrypt-only state | No new messages created with old key |
| Re-wrap DEK | Ciphertext unchanged, DEK protected by new KEK |
| Re-encrypt payload | Decrypted plaintext matches original; message identity preserved |
| Old key retired | Messages still depending on key handled per retention/recovery policy |
| Emergency revoke | Compromised key no longer used to encrypt/sign/verify per policy |
| Consumer lacks new key yet | Not acked as success; bounded retry or quarantine |
| KMS outage | Backoff, circuit breaker, and failure policy behave correctly |

### 17.3. Message Pipeline Matrix

- Republishing a message with identical ciphertext does not repeat side effects.
- Valid message replayed with the same ID is deduplicated.
- Changing message ID while keeping payload does not bypass business idempotency keys.
- Validly signed message from a producer unauthorized for that topic is rejected.
- Consumer lacking permission to decrypt another tenant is denied by KMS.
- DLQ and replay tooling preserve encryption, integrity, and authorization policies.
- Older message schemas remain readable within the retention window.
- Expired or overly stale messages are handled per policy.

### 17.4. Testing Rotation Against Real Backlogs

In staging, create messages with the old key, hold them in queues/DLQs, rotate the key, and switch the producer. Verify updated consumers can process both new messages and the older backlog. Simulate retiring the old key and confirm no active messages remain dependent on it. Test retries, replays, archive restores, and consumer restarts as well.

## 18. Implementation Checklist

- [ ] Threat model, data classification, and authorized payload consumers are defined.
- [ ] TLS/mTLS is used for producer-broker and broker-consumer links.
- [ ] Assessed whether broker encryption at rest satisfies the threat model or message-level encryption is required.
- [ ] Standard AEAD (AES-GCM or ChaCha20-Poly1305) is chosen per approved profile.
- [ ] No custom ciphers, signature formats, or key derivations are invented.
- [ ] DEKs/KEKs are managed by KMS/HSM; no hardcoded or plaintext keys inside messages.
- [ ] Envelope version, `kid`, algorithm allowlist, nonce, AAD, and canonical encoding are specified.
- [ ] Nonce uniqueness under the same key is guaranteed and tested across restarts, failovers, and scale-out.
- [ ] Topic, tenant, event type, schema version, and message ID are bound via AAD/signatures where appropriate.
- [ ] AEAD tags/signatures are verified before parsing and executing payloads.
- [ ] AEAD integrity is distinguished from producer identity and topic authorization.
- [ ] Event IDs, expiry/replay policies, and inbox/idempotency handle duplicate deliveries.
- [ ] Keys are separated by purpose, environment, tenant, or producer when required by the threat model.
- [ ] Lifecycle states, rotation schedules, overlap windows, decrypt-only modes, and retirement criteria exist.
- [ ] Backlogs, retries, DLQs, archives, backups, and replays are accounted for before key retirement.
- [ ] Emergency rotation procedures exist for encryption, signing/HMAC, and TLS keys.
- [ ] Transient KMS errors are distinguished from invalid tags/signatures; retries are bounded and quarantined.
- [ ] Key IDs and reason codes are logged without logging keys or plaintext.
- [ ] Tests cover tampering, wrong keys, AAD mismatches, replays, tenant isolation, and rotation.

## 19. Key Principles to Remember

TLS protects connections; message-level encryption protects payloads across brokers, DLQs, and archives; AEAD provides confidentiality alongside integrity; HMACs/signatures support origin verification under the key model. None of these replace producer authorization, consumer authorization, replay protection, or business validation.

Envelope encryption separates DEKs and KEKs, narrows decrypt permissions, and supports DEK re-wrapping during KEK rotation. With AES-GCM, nonces must remain unique under the same key, and AAD should bind critical metadata such as topic, tenant, event type, schema version, and message ID. Consumers may use plaintext only after tags and signatures are successfully verified.

Rotation must cover producers, consumers, key registries/KMS, backlogs, retries, DLQs, archives, and replays. Deploy consumers able to read new keys before producers cut over; keep old keys decrypt-only while valid messages remain; retire keys only once proven no data still depends on them. When a key is compromised, execute emergency rotation and never leave a compromised key active solely for compatibility.

A practical verification is to publish messages under the old key, hold them in the backlog, switch the producer to the new key, verify consumers read both, then retire the old key and inspect DLQs/archives. Simultaneously test tampering with ciphertext, AAD, signatures, and event replays. If any tampered or unverified message can still trigger a side effect, the integrity layer has not been properly enforced.

## References

- NIST SP 800-57 Part 1 — Recommendation for Key Management.
- NIST SP 800-38D — Recommendation for Block Cipher Modes of Operation: Galois/Counter Mode (GCM) and GMAC.
- NIST SP 800-56C — Recommendation for Key-Derivation Methods in Key-Establishment Schemes.
- RFC 5116 — An Interface and Algorithms for Authenticated Encryption.
- RFC 2104 — HMAC: Keyed-Hashing for Message Authentication.
- RFC 8032 — Edwards-Curve Digital Signature Algorithm (EdDSA).
- RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3.
- OWASP Cryptographic Storage Cheat Sheet — key management, encryption and storage practices.
- OWASP Key Management Cheat Sheet — key lifecycle and operational controls.
