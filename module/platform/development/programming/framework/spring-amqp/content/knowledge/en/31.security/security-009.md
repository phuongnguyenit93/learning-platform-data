# Encrypting Sensitive Business Data When End-to-End Protection Is Required

## 1. The Problem: Is TLS Alone Enough to Keep Messages Confidential?

In **Spring AMQP**, producers typically use `RabbitTemplate` to publish data to an **exchange**, the broker routes via **bindings** to a **queue**, and consumers use `@RabbitListener` to receive it. A message may sit in a queue, be dead-lettered to a DLQ, be retried, reside in backups, or be read by operational tooling during investigations.

Suppose a message carries bank account numbers, government IDs, medical records, or payment details. Even if the producer and RabbitMQ connect over **TLS**, data is decrypted where TLS terminates. The broker, management apps, or an intermediate system with payload-read privileges can still access **plaintext** if only TLS is used.

When policy demands that **the broker and intermediate systems cannot read sensitive business data**, apply **application-layer encryption before publishing**. Only consumers granted the decryption key can recover the payload.

~~~text
Trusted Producer                       RabbitMQ                       Trusted Consumer
----------------                       --------                       ----------------
Business payload
      |
      v
Encrypt AES-GCM
      |
      | envelope(ciphertext, nonce, keyId, metadata)
      +---------- TLS ----------> exchange ---> queue/DLQ
                                                     |
                                          broker sees ciphertext
                                                     |
                              <---------- TLS -------+
                              |
                              v
                    Verify AEAD tag + Decrypt
                              |
                              v
                    Validate + business transaction
                              |
                              v
                       Consumer ACK
~~~

Lesson objectives:

1. Distinguish **transport encryption (TLS)**, **encryption at rest**, and **application-layer message encryption**.
2. Define trust boundaries and which fields need protection without breaking exchanges, queues, or bindings.
3. Use an **AEAD** algorithm—specifically **AES-GCM**—with unique nonces, authentication tags, and **AAD**.
4. Design an envelope with version, key ID, nonce, ciphertext, event ID, and non-sensitive routing metadata.
5. Integrate with `RabbitTemplate` and `@RabbitListener`, while protecting retries, DLQs, idempotency, and observability.
6. Plan **KMS/HSM**, key permissions, rotation, recovery, and tests for tampered ciphertexts.

> **Scope:** this is **end-to-end payload encryption between authorized producers and consumers**, not absolute security for every component. If a producer's or consumer's runtime or host is compromised, plaintext and keys can still leak at the endpoint. Furthermore, encryption does not replace source authentication, RabbitMQ authorization, or replay protection.

## 2. Defining the Threat Model and Defense Layers

Before writing code, identify precisely **who needs protection from whom**:

| Threat | TLS to RabbitMQ | Application-layer payload encryption | Additional controls |
| --- | --- | --- | --- |
| Network eavesdropping between client and broker | Protects when TLS is properly configured and verified. | Ciphertext reveals no plaintext. | mTLS/hostname checks, TLS on internal links as needed. |
| Broker operator with payload/backup read access | Does not protect payloads after TLS terminates. | Protects if operators **lack decryption keys**. | Independent KMS/HSM, RBAC, auditing. |
| Compromised DLQ or backup | Does not protect stored data. | Stores ciphertext only if pipeline does not decrypt and re-store plaintext. | Backup encryption, retention, access control. |
| Headers containing email, token, ID number | TLS protects in transit. | **No** if only the body is encrypted. | Keep sensitive data out of headers/routing/logs, or protect separately. |
| Payload tampered or swapped mid-flight | TLS prevents tampering per connection hop. | AEAD tag detects payload/AAD tampering. | Context binding and sender authentication. |
| Replay of an old valid ciphertext | Does not block valid replays. | **AES-GCM does not prevent replay on its own**. | Unique `eventId`, inbox/idempotency, TTL/deadlines. |
| Compromised consumer | Does not solve. | Consumer still holds keys and plaintext. | Least privilege, hardening, rotation, minimizing plaintext lifetime. |
| Wrong routing key or broker drop | Does not solve. | Does not solve. | Publisher confirms/returns, topology, retry/DLQ. |

### 2.1. Three Layers Must Work Together, Not Replace One Another

**Transport encryption (TLS/mTLS)** protects connections such as application → RabbitMQ, RabbitMQ → application, and inter-node links if configured. **At-rest encryption** protects disks and snapshots, yet the broker can still read plaintext whenever apps publish unencrypted payloads. **Application-level encryption** shields message contents from the broker or intermediate actors lacking the key.

Application-layer encryption **does not encrypt AMQP fields outside the body**, such as exchange, routing key, message headers, timestamps, message size, message count, and operational attributes. These can still leak **metadata** even when ciphertext is sound.

**Data minimization** comes before encryption: do not send unnecessary fields. For example, if a consumer only needs an internal `customerId` to look up details itself, sending national IDs and bank account numbers—even encrypted—is rarely ideal.

### 2.2. End-to-End in What Sense?

In our scenario, **producers and consumers are trusted**, while RabbitMQ and queue operators **are not authorized to decrypt**. "End-to-end" means payloads are encrypted before entering the broker and decrypted only after reaching the consumer.

With a **shared symmetric key**, any holder of that key can **forge** valid ciphertext, not just decrypt it. AES-GCM guarantees confidentiality and integrity **against parties without the key**, yet **does not identify a specific producer** when multiple producers share a key. To prevent spoofing across mutually untrusted producers, consider **per-producer/tenant keys**, digital signatures, or a dedicated origin-authentication design.

## 3. Organizing the Message Envelope and Encryption Boundary

Encrypting the entire serialized business object is usually safer against accidentally leaving sensitive fields exposed than cherry-picking individual fields. The broker still needs exchange, routing key, and minimal metadata for routing and management.

An **envelope** might look like:

~~~json
{
  "version": "1",
  "algorithm": "AES-256-GCM",
  "keyId": "customer-a/payload/2026-11",
  "nonceB64": "base64-12-byte-random-nonce",
  "ciphertextB64": "base64-ciphertext-plus-16-byte-auth-tag",
  "eventId": "evt-2026-000129",
  "tenantId": "customer-a",
  "eventType": "payment.authorized"
}
~~~

The Base64 values above are **illustrative placeholders**, not valid decryptable strings. In a real implementation, use Base64 of the 12-byte nonce and the ciphertext bytes with the GCM tag appended by Java `Cipher`.

| Field | Encrypted? | Purpose | Rule |
| --- | --- | --- | --- |
| `version`, `algorithm` | Outside ciphertext | Select envelope version and allowed algorithm. | Authenticated via AAD; never accept arbitrary message-proposed algorithms. |
| `keyId` | Outside ciphertext | Locate key version authorized to decrypt. | Not secret, yet never let callers arbitrarily pick another tenant's key. |
| `nonceB64` | Outside ciphertext | AES-GCM initialization parameter. | 12 bytes, never repeated under the same key; does not need hiding. |
| `ciphertextB64` | Ciphertext | Encrypted business payload plus GCM tag. | Never log or print plaintext when decryption fails. |
| `eventId` | Outside ciphertext | Deduplication, tracing, and reconciliation. | Included in AAD; unique per business operation. |
| `tenantId`, `eventType` | Outside ciphertext | Routing/authorization/limited observability. | Included in AAD; if also sensitive, move inside ciphertext and use opaque aliases. |

**Choose metadata per actual requirements.** If tenant IDs, event names, or key IDs reveal sensitive details, do not expose them in readable form outside. Use opaque identifiers, non-sensitive routing groups, and separately managed mappings.

### 3.1. AAD Binding Metadata

**AAD (Additional Authenticated Data)** is data that is **not encrypted yet authenticated** alongside the ciphertext by AES-GCM. Both encryption and decryption must feed **the exact same AAD bytes**. If any AAD-protected field is altered, the GCM tag fails validation.

For example, AAD includes:

~~~text
version
algorithm
keyId
tenantId
eventId
eventType
~~~

In a system with fixed broker/routing, you can also bind a **logical destination** or **schema version** provided it cannot legitimately change when dead-lettered or retried. **Never bind AAD to a header that the broker modifies on dead-lettering** if a consumer later needs to decrypt that message. AAD must be defined at the application-contract level and stay immutable throughout the ciphertext's lifetime.

**Avoid ambiguous string concatenation** like `tenantId + ":" + eventId` if fields could contain `:`; distinct tuples could produce identical byte sequences. Use a deterministic canonical encoding: strict canonical JSON, canonical CBOR, deterministic protobuf, or **length-prefixed** field framing.

### 3.2. Content Type and Versioning

For example, use a JSON envelope with `contentType = application/vnd.example.secure-event+json`. **Content type does not make payloads safer**; it tells the consumer which message format to expect. Accept only pre-approved versions and algorithms—never guess or fall back to plaintext when decryption fails.

When evolving payload schemas, maintain a **`schemaVersion` inside the ciphertext** or within authenticated metadata to support older consumers. Do not conflate `envelope version` with business payload schema version.

## 4. Choosing the Right Algorithm: AES-GCM Instead of Homemade Crypto

**Authenticated Encryption with Associated Data (AEAD)** provides two properties:

1. **Confidentiality:** plaintext cannot be recovered from ciphertext without the key.
2. **Integrity/authenticity under the key:** detects tampering with ciphertext or AAD within the symmetric-key threat model.

**`AES/GCM/NoPadding`** is widely supported by the Java Cryptography Architecture (JCA). Example parameters for this lesson:

| Parameter | Illustrative value | Rationale |
| --- | --- | --- |
| Algorithm | `AES/GCM/NoPadding` | AEAD combining encryption and authentication. |
| Key size | **256 bits** (32 bytes) | Suitable for strong data protection; managed by KMS/HSM. |
| Nonce/IV | **96 bits** (12 bytes) | Widely recommended length for GCM. |
| Authentication tag | **128 bits** (16 bytes) | Appended by Java to `doFinal` output on encryption. |
| AAD | Canonical bytes of non-sensitive metadata | Binds context to ciphertext. |

**Never reuse a `(AES key, nonce)` pair** to encrypt two different payloads. With AES-GCM, repeating a nonce under the same key can break both confidentiality and integrity. The example uses `SecureRandom` to generate a fresh nonce for **each encryption call**; because random nonces still have collision probability, production must cap invocations per key and rotate according to NIST/OWASP guidance. Never treat a random 96-bit nonce as license to reuse one key indefinitely across all instances.

**Do not:**

- Use `AES/ECB`, custom algorithms, XOR, or "Base64 encoding only".
- Use AES-CBC without an independent integrity verification mechanism.
- Fix IVs to zeros, dates, `orderId`, or counters not guaranteed unique across replicas and restarts.
- Turn a human password into an AES key with `getBytes()`; if password-based encryption is needed, use a proper KDF, though service-to-service messaging should use randomly generated keys and KMS.
- Continue business processing when the GCM tag fails verification.

### 4.1. Difference Between "Re-Encrypting" and "Redelivering"

If the broker **redelivers the same ciphertext message** after a missed ACK, the exact same nonce and ciphertext reappear. That is **retransmitting the same encryption output**, not running encryption again. The real danger is **calling encrypt repeatedly while reusing the same key/nonce**, or using a fixed nonce for distinct payloads.

If a retry must produce fresh ciphertext, always generate a **fresh nonce** (or a new DEK per policy). Even with a fresh nonce, **the business event ID must stay unchanged** so consumers can enforce idempotency; **a nonce is not an event ID**.

## 5. Key Storage, Distribution, and Rotation

Using the right cipher fails to protect data if keys leak in Git, container images, or logs.

### 5.1. Key Management Contract

A key management service for producers and consumers should ensure:

1. AES keys are **randomly generated via a CSPRNG** or inside a KMS/HSM.
2. Producers are authorized to use keys for **encryption** scoped to the right tenant and event type.
3. Consumers are authorized to use keys for **decryption** in scope; decrypt privileges are withheld from brokers/unneeded operators.
4. `keyId` is only a **version/alias identifier**, never the raw key itself.
5. Keys follow a lifecycle: active → decrypt-only → retired → revoked/destroyed once retention and storage contracts expire.
6. Upon suspected key compromise, trigger proper rotation and incident response rather than just renaming `keyId` in the envelope.

**Never hardcode Base64 keys in source code**, commit secrets to repositories, or log keys. In production environments, KMS, Vault, or HSM provides stronger access control, auditing, and rotation than plain config files.

### 5.2. Static Data Keys vs. Envelope Encryption

Two common strategies:

| Strategy | How it works | Trade-offs |
| --- | --- | --- |
| **Long-lived key per tenant/version** | Producer encrypts many messages using a versioned AES key. | Simpler, but requires strict nonce-uniqueness/usage-limit tracking and has a larger blast radius if leaked. |
| **Envelope encryption with per-message or small-batch DEK** | Generate a data encryption key (DEK), encrypt payload with DEK, and wrap DEK with a KMS key encryption key (KEK). | Higher KMS/metadata overhead and lifecycle complexity, but stronger isolation and smaller DEK blast radius. |

With envelope encryption, messages carry `wrappedDekB64` (or `encryptedDataKey`), `kekKeyId`, and the wrapping algorithm per contract. **The KEK never travels inside the message**; only the wrapped DEK accompanies the ciphertext. Only consumers holding KMS `unwrap/decrypt` permission can obtain the DEK.

~~~text
Producer                                KMS / HSM
   |                                        |
   +--> request data key or generate DEK    |
   |<--------- plaintext DEK + wrapped DEK -+
   |
   +--> AES-GCM(payload, DEK, nonce, AAD)
   |
   +--> publish {keyId, wrappedDEK, nonce, ciphertext, metadata}
                             |
                           RabbitMQ
                             |
                          Consumer
                             |
                      KMS unwrap DEK
                             |
                    AES-GCM verify + decrypt
~~~

If a **brand-new DEK is used per message**, per-DEK nonce limits are trivial to manage—though valid nonces and tag checks remain mandatory. **Rotating a KEK** can allow **rewrapping** DEKs without touching plaintext/ciphertext; **rotating a DEK** requires decrypting and re-encrypting data. The system must ensure messages in DLQs, backups, and older retries remain decryptable throughout their valid retention window.

### 5.3. Rotating Keys Without Breaking Consumers

Sample rollout procedure:

1. Deploy consumers able to decrypt **K1 and K2**; grant K2 permissions for the target tenant.
2. Switch producers to encrypt with **K2**, setting `keyId=K2` in the envelope.
3. Keep K1 in decrypt-only mode while queued messages, retries/DLQs, backups, and old events remain valid.
4. Measure messages still referencing K1; retire/revoke K1 only after old data drains or a re-encrypt/rewrap plan runs.
5. Audit all key grants, rotations, usages, and revocations; prepare recovery runbooks in case KMS is temporarily unavailable.

Never strip decrypt access for an old key while the DLQ still holds unprocessed messages or queues contain old ciphertexts. **Loss of decryption capability is a business outage** even when RabbitMQ and TLS connections are completely healthy.

## 6. Java Example: AES-GCM Encryption with AAD

Example using **Java 17+**, JCA, and AES keys supplied via an abstraction. The Java classes below illustrate an **embeddable application contract** with no hardcoded keys or fake KMS implementation. To run end-to-end, provide a `TenantKeyResolver` bean backed by an appropriate secret/KMS store.

### 6.1. Envelope DTO

~~~java
// ProtectedEnvelope.java
public record ProtectedEnvelope(
        String version,
        String algorithm,
        String keyId,
        String nonceB64,
        String ciphertextB64,
        String eventId,
        String tenantId,
        String eventType) {
}
~~~

`ciphertextB64` holds ciphertext bytes **plus the 16-byte GCM authentication tag**, exactly as returned by JCA `Cipher.doFinal()`. Never strip or drop the tag when storing messages.

### 6.2. Key Resolver: Scoping Keys by Tenant

~~~java
// TenantKeyResolver.java
import javax.crypto.SecretKey;

public interface TenantKeyResolver {

    record EncryptionKey(String keyId, SecretKey key) {
    }

    // Active key used to encrypt NEW events for the tenant.
    EncryptionKey activeForEncryption(String tenantId);

    // Returns only a key the consumer IS AUTHORIZED to decrypt for this tenant.
    SecretKey forDecryption(String tenantId, String keyId);
}
~~~

**Do not implement `forDecryption` as a global map of all customers' keys looked up blindly by `keyId`.** Verify producer/consumer identity, allowed tenant scope, and encrypt/decrypt intent; one tenant must never craft an envelope pointing to another tenant's key.

### 6.3. JCA Crypto Service

~~~java
// AesGcmEnvelopeCrypto.java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.util.Base64;
import java.util.Objects;

import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class AesGcmEnvelopeCrypto {
    private static final String VERSION = "1";
    private static final String ALG = "AES-256-GCM";
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;
    private static final SecureRandom RANDOM = new SecureRandom();

    private final TenantKeyResolver keys;

    public AesGcmEnvelopeCrypto(TenantKeyResolver keys) {
        this.keys = Objects.requireNonNull(keys);
    }

    public ProtectedEnvelope encrypt(byte[] plaintext,
                                     String tenantId,
                                     String eventId,
                                     String eventType)
            throws GeneralSecurityException {

        requireText(tenantId);
        requireText(eventId);
        requireText(eventType);

        TenantKeyResolver.EncryptionKey selected =
                keys.activeForEncryption(tenantId);
        requireText(selected.keyId());

        byte[] nonce = new byte[NONCE_BYTES];
        RANDOM.nextBytes(nonce); // FRESH nonce for EACH encryption

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, selected.key(),
                new GCMParameterSpec(TAG_BITS, nonce));

        cipher.updateAAD(aad(VERSION, ALG, selected.keyId(),
                tenantId, eventId, eventType));
        byte[] ciphertextWithTag = cipher.doFinal(plaintext);

        return new ProtectedEnvelope(
                VERSION, ALG, selected.keyId(),
                Base64.getEncoder().encodeToString(nonce),
                Base64.getEncoder().encodeToString(ciphertextWithTag),
                eventId, tenantId, eventType);
    }

    public byte[] decrypt(ProtectedEnvelope envelope,
                          String expectedTenant)
            throws GeneralSecurityException {

        Objects.requireNonNull(envelope);
        // expectedTenant comes from the consumer's trusted context;
        // DO NOT blindly trust caller-supplied tenantId inside the payload.
        if (!Objects.equals(expectedTenant, envelope.tenantId())) {
            throw new GeneralSecurityException("Tenant mismatch");
        }
        if (!VERSION.equals(envelope.version())
                || !ALG.equals(envelope.algorithm())) {
            throw new GeneralSecurityException("Unsupported envelope");
        }
        requireText(envelope.keyId());
        requireText(envelope.eventId());
        requireText(envelope.eventType());

        // Production: bound field / Base64 lengths BEFORE decoding.
        byte[] nonce = Base64.getDecoder().decode(envelope.nonceB64());
        byte[] ciphertext = Base64.getDecoder()
                .decode(envelope.ciphertextB64());

        if (nonce.length != NONCE_BYTES
                || ciphertext.length < TAG_BITS / 8) {
            throw new GeneralSecurityException("Invalid encrypted payload");
        }

        // Resolver must verify both tenantId and keyId.
        SecretKey key = keys.forDecryption(expectedTenant, envelope.keyId());

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, key,
                new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(aad(
                envelope.version(), envelope.algorithm(), envelope.keyId(),
                envelope.tenantId(), envelope.eventId(), envelope.eventType()));

        // If ciphertext or AAD was modified, JCA throws AEADBadTagException.
        return cipher.doFinal(ciphertext);
    }

    private static void requireText(String s) {
        if (s == null || s.isBlank()) {
            throw new IllegalArgumentException("Missing envelope field");
        }
    }

    private static byte[] aad(String... fields) {
        // Canonical length-prefixed encoding (4 bytes + UTF-8).
        // DOES NOT depend on JSON property ordering or ad-hoc delimiters.
        try {
            ByteArrayOutputStream buffer = new ByteArrayOutputStream();
            DataOutputStream out = new DataOutputStream(buffer);
            for (String field : fields) {
                byte[] bytes = field.getBytes(StandardCharsets.UTF_8);
                out.writeInt(bytes.length);
                out.write(bytes);
            }
            out.flush();
            return buffer.toByteArray();
        } catch (IOException impossibleForMemoryBuffer) {
            throw new IllegalStateException("AAD encoding failure",
                    impossibleForMemoryBuffer);
        }
    }
}
~~~

**What this example gets right:**

1. Never stores `Cipher` in a singleton bean: each encrypt/decrypt creates a fresh instance, avoiding shared state across threads.
2. Each encrypt call invokes `SecureRandom.nextBytes` for a fresh 12-byte nonce.
3. Calls `updateAAD` **before** `doFinal` on both sides with identical canonical encoding order.
4. Version, algorithm, key ID, event ID, tenant ID, and event type are all authenticated by the AEAD tag.
5. Decryption fetches keys using `expectedTenant` from trusted context rather than trusting `keyId` in the message alone.
6. When the tag is invalid, `doFinal` throws `AEADBadTagException`; never return partial plaintext or try another algorithm.

**Illustrative scope:** the snippet omits envelope byte caps, per-field lengths, and per-key invocation limits; those bounds are mandatory before production to reduce DoS risk and prevent exceeding GCM nonce limits. `Base64.getDecoder().decode` can throw `IllegalArgumentException`; the listener layer should treat malformed-encoding envelopes as invalid format messages.

**256-bit keys:** the `TenantKeyResolver` contract must return an AES `SecretKey` of the required length. With HSM/provider-backed keys, do not assume `key.getEncoded()` allows exporting raw key material; never log or inspect keys by printing raw bytes. Key usage limits must be tracked by the key management system.

## 7. Spring AMQP: Routing Ciphertext Through RabbitMQ

At the RabbitMQ layer, **exchanges, routing keys, queues, and bindings do not change** simply because the body is encrypted. The broker still needs routing metadata outside the ciphertext, without understanding payment details.

~~~java
// ProtectedMessagingTopology.java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ProtectedMessagingTopology {
    public static final String EXCHANGE = "secure.events.x";
    public static final String QUEUE = "secure.payment.q";
    public static final String KEY = "secure.payment";

    @Bean
    Declarables protectedTopology() {
        DirectExchange exchange =
                new DirectExchange(EXCHANGE, true, false);
        Queue queue = QueueBuilder.durable(QUEUE)
                .deadLetterExchange("secure.dead.x")
                .deadLetterRoutingKey("secure.payment.failed")
                .build();
        Binding main = BindingBuilder.bind(queue)
                .to(exchange).with(KEY);

        DirectExchange dead =
                new DirectExchange("secure.dead.x", true, false);
        Queue deadQueue = QueueBuilder.durable("secure.payment.dead.q")
                .build();
        Binding deadBinding = BindingBuilder.bind(deadQueue)
                .to(dead).with("secure.payment.failed");

        return new Declarables(exchange, queue, main,
                dead, deadQueue, deadBinding);
    }
}
~~~

The main queue holds **ciphertext envelopes**. If a consumer rejects without requeuing, the broker can dead-letter **the exact same ciphertext** to `secure.payment.dead.q`. **Never decrypt and push plaintext into a DLQ.** In real systems, govern policies, `RabbitAdmin` permissions, and DLX setup; changing queue arguments on an existing queue may require a migration.

### 7.1. Producer: Encrypting Before `RabbitTemplate.send()`

The example below uses **Spring Boot 3.x / Spring AMQP AMQP 0-9-1**, Java 17, and Jackson 2 (`com.fasterxml.jackson.databind.ObjectMapper`). With Spring Boot 4 (Jackson 3) or starter changes, adjust serializer dependencies/APIs per version. JCA encryption does not depend on Jackson.

~~~java
// PaymentAuthorized.java
import java.math.BigDecimal;

public record PaymentAuthorized(
        String paymentId,
        String bankAccountNumber,
        BigDecimal amount,
        String currency) {
}
~~~

~~~java
// ProtectedPaymentPublisher.java
import java.security.GeneralSecurityException;
import java.util.Objects;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ProtectedPaymentPublisher {
    private final RabbitTemplate rabbitTemplate;
    private final AesGcmEnvelopeCrypto crypto;
    private final ObjectMapper mapper;

    public ProtectedPaymentPublisher(RabbitTemplate rabbitTemplate,
                                     AesGcmEnvelopeCrypto crypto,
                                     ObjectMapper mapper) {
        this.rabbitTemplate = rabbitTemplate;
        this.crypto = crypto;
        this.mapper = mapper;
    }

    public void publish(String eventId,
                        String tenantId,
                        PaymentAuthorized payment)
            throws GeneralSecurityException, JsonProcessingException {

        Objects.requireNonNull(payment);
        byte[] sensitiveJson = mapper.writeValueAsBytes(payment);

        ProtectedEnvelope envelope = crypto.encrypt(
                sensitiveJson, tenantId, eventId, "payment.authorized");

        // Serialize only the envelope here, never business plaintext.
        byte[] messageBody = mapper.writeValueAsBytes(envelope);

        MessageProperties properties = new MessageProperties();
        properties.setContentType(
                "application/vnd.example.secure-event+json");
        properties.setMessageId(eventId);
        properties.setDeliveryMode(MessageDeliveryMode.PERSISTENT);

        rabbitTemplate.send(
                ProtectedMessagingTopology.EXCHANGE,
                ProtectedMessagingTopology.KEY,
                new Message(messageBody, properties));
    }
}
~~~

The producer uses `RabbitTemplate.send` to dispatch the **encrypted message** to RabbitMQ; it never sends `sensitiveJson` directly. `MessageProperties.messageId` is set to `eventId` for correlation/deduplication, yet **consumers must cross-check the outer ID against the authenticated envelope** before trusting it.

**Memory risk:** `sensitiveJson` holds plaintext in RAM. When practical, zero out the byte array after encryption via `Arrays.fill` in a `finally` block, and avoid caching or logging plaintext. However, serialization/JVM internals may create temporary copies that cannot be immediately wiped; never claim zeroing a byte array guarantees absolute secrecy in Java.

### 7.2. Consumer: Reading, Verifying, and Decrypting the Envelope

To prevent auto-converters from mistaking the envelope for a decrypted business DTO, the listener takes a **raw `org.springframework.amqp.core.Message`**:

~~~java
// ProtectedPaymentListener.java
import java.io.IOException;
import java.security.GeneralSecurityException;
import java.util.Arrays;
import java.util.Objects;

import javax.crypto.AEADBadTagException;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ProtectedPaymentListener {
    private static final String EXPECTED_TENANT = "finance-tenant-a";
    private static final int MAX_BODY_BYTES = 1_048_576;

    private final AesGcmEnvelopeCrypto crypto;
    private final ObjectMapper mapper;
    private final PaymentApplicationService paymentService;

    public ProtectedPaymentListener(AesGcmEnvelopeCrypto crypto,
                                    ObjectMapper mapper,
                                    PaymentApplicationService paymentService) {
        this.crypto = crypto;
        this.mapper = mapper;
        this.paymentService = paymentService;
    }

    @RabbitListener(queues = ProtectedMessagingTopology.QUEUE)
    public void receive(Message message)
            throws GeneralSecurityException, IOException {

        if (message.getBody().length > MAX_BODY_BYTES) {
            throw new AmqpRejectAndDontRequeueException(
                    "Protected envelope exceeds size limit");
        }
        if (!"application/vnd.example.secure-event+json".equals(
                message.getMessageProperties().getContentType())) {
            throw new AmqpRejectAndDontRequeueException(
                    "Unsupported protected content type");
        }

        ProtectedEnvelope envelope;
        try {
            envelope = mapper.readValue(
                    message.getBody(), ProtectedEnvelope.class);
        } catch (JsonProcessingException ex) {
            throw new AmqpRejectAndDontRequeueException(
                    "Invalid protected envelope", ex);
        }

        if (!Objects.equals(envelope.eventId(),
                message.getMessageProperties().getMessageId())) {
            throw new AmqpRejectAndDontRequeueException(
                    "AMQP message ID does not match authenticated event ID");
        }

        byte[] plaintext;
        try {
            plaintext = crypto.decrypt(envelope, EXPECTED_TENANT);
        } catch (AEADBadTagException | IllegalArgumentException ex) {
            // Tampering/format error: do not retry endlessly.
            throw new AmqpRejectAndDontRequeueException(
                    "Invalid encrypted payload", ex);
        }

        try {
            PaymentAuthorized payment =
                    mapper.readValue(plaintext, PaymentAuthorized.class);
            // Persist inbox(eventId) and business side effects in the same DB tx.
            paymentService.applyOnce(
                    envelope.eventId(), EXPECTED_TENANT, payment);
        } finally {
            Arrays.fill(plaintext, (byte) 0);
        }
    }
}
~~~

`PaymentApplicationService` is an application-implemented business class, not a built-in Spring AMQP API. `EXPECTED_TENANT` merely illustrates a **queue/consumer dedicated to tenant A**. For multiple tenants, derive expected tenant from **trusted routing/identity and consumer policy**; never call `decrypt(envelope, envelope.tenantId())` and think you validated the tenant.

**Error classification is part of both security and reliability:**

- **Bad GCM tag, malformed envelope, unsupported version:** tampered or non-conforming data; never execute business logic. Reject without requeue into a secure DLQ for investigation.
- **KMS outage or key lookup timeout:** **recoverable** infrastructure failure; apply bounded retry/backoff, never treat as tampered payload.
- **Non-existent key ID or unauthorized tenant:** depending on policy, send to quarantine/DLQ and raise a security alert; never brute-force all keys or allow fallback.
- **Business validation failure after decryption:** handle per business contract; never expose plaintext in logs or retries.
- **DB commit succeeds before broker records ACK:** message may redeliver; `applyOnce` must deduplicate by `eventId`.

The listener above shows a concrete `AEADBadTagException` branch. Production code should define distinct exceptions for **unknown key**, **forbidden tenant**, and **KMS temporarily unavailable**, paired with an appropriate retry interceptor/recoverer. An unclassified `GeneralSecurityException` follows the listener container's default error rules; never assume it always enters the DLQ or always retries finitely.

**Note:** `AmqpRejectAndDontRequeueException` only triggers reject-without-requeue under Spring AMQP 0-9-1 container semantics when configured appropriately. Landing in a DLQ still requires valid DLX/queue bindings; otherwise, the broker may drop the delivery. Furthermore, ACK/reject behavior is affected by active transactions, retry advice, and error handlers.

### 7.3. Bean Registration and Serializer Bounds

With a `TenantKeyResolver` bean backed by KMS/HSM or a secret manager:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ProtectedCryptoConfig {

    @Bean
    AesGcmEnvelopeCrypto envelopeCrypto(TenantKeyResolver keys) {
        return new AesGcmEnvelopeCrypto(keys);
    }
}
~~~

Do not write a `@Bean` deriving AES keys from a hardcoded string in a tutorial. For pure JUnit tests, generate keys via `KeyGenerator` and keep them in memory **strictly within test scope**. In production, the key provider is a **security boundary** needing its own identity controls, quotas, auditing, and lifecycle.

When using JSON for envelopes and payloads, bound nesting depth, string length, body size, and deserialized types. Never enable unsafe polymorphic deserialization just to accept dynamic objects. **Jackson parsing JSON does not verify business validity**: after decryption, still validate structure, amounts, currency codes, identifiers, and current state.

In Section 7.2's code, JSON errors **after decryption** should also be classified as invalid business payloads rather than retried indefinitely. For example, with a fixed `PaymentAuthorized` schema:

~~~java
PaymentAuthorized payment;
try {
    payment = mapper.readValue(plaintext, PaymentAuthorized.class);
} catch (JsonProcessingException ex) {
    throw new AmqpRejectAndDontRequeueException(
            "Decrypted business payload violates schema", ex);
}
paymentService.applyOnce(envelope.eventId(), EXPECTED_TENANT, payment);
~~~

This snippet **replaces** the JSON read + service call inside the `try` block of Section 7.2's listener, keeping the `finally` block that zeros the plaintext buffer. Do not run both snippets sequentially.

## 8. Retries, Dead-Lettering, and Idempotency with Encrypted Payloads

**Encryption does not turn RabbitMQ into exactly-once.** Deliveries can repeat if a consumer commits to the DB before ACKing; poison messages can loop infinitely; brokers can dead-letter on reject or TTL expiration.

### 8.1. Why Does Replay Need a Separate Protection Layer?

Suppose an attacker or authorized publisher **resends an exact valid envelope**. The AES-GCM tag remains valid because neither ciphertext, nonce, nor AAD changed. If the consumer only checks the tag and debits an account, the same payment can execute multiple times.

The solution is an **inbox with a unique constraint on business event ID** or business operation ID:

~~~sql
-- PostgreSQL example target business schema.
CREATE TABLE processed_secure_events (
    tenant_id       TEXT NOT NULL,
    event_id        TEXT NOT NULL,
    processed_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, event_id)
);
~~~

Inside the same database transaction as the business effect, perform a conditional insert:

~~~sql
INSERT INTO processed_secure_events(tenant_id, event_id)
VALUES (:tenant_id, :event_id)
ON CONFLICT DO NOTHING;
~~~

Execute the business action only if **a new row was actually inserted**. If the transaction rolls back, both the inbox marker and business update roll back. If the ACK is lost after DB commit, the next redelivery hits the unique constraint and avoids repeating side effects.

**Note:** the `eventId` used for deduplication must be **authenticated by AAD/tag**, scoped to the right tenant, and follow sound ID rules. Never use nonces, delivery tags, or RabbitMQ correlation IDs as default business operation IDs.

### 8.2. DLQs Can Still Leak Information

When rejecting a message due to decryption failure, the broker typically dead-letters a copy of the ciphertext to the DLQ. The DLQ still contains:

- Unencrypted `keyId`, `tenantId`, `eventType`, and `eventId`.
- Message headers, routing key, exchange, and arrival timestamps.
- Ciphertext length, event frequency, and statistical patterns that may leak inferences.

**Never push plaintext into DLQs or logs during failure investigations.** When sharing samples with ops, use the raw envelope with minimal metadata; investigative decryption workflows need separate authorization, full auditing, and protected output handling.

### 8.3. Error Dispatch Matrix

| Failure type | Example | Action |
| --- | --- | --- |
| **Tampering/format** | Invalid Base64, wrong nonce length, invalid AEAD tag. | Do not fall back to other decrypts; quarantine/DLQ, record error code, alert on spikes. |
| **Unauthorized** | Tenant A requests Tenant B's key. | Deny, log security audit, do not try other keys. |
| **Key not yet rolled out** | Producer already uses K2 while consumer lacks K2. | Inspect key rollout; temporarily hold/bounded-retry if deployment lag; don't drop messages rashly. |
| **KMS outage/throttling** | Timeout or rate limit on key lookup. | Retry with backoff/jitter, cap concurrency, circuit breaker; keep messages durable. |
| **Invalid business schema** | Decrypted payload misses required fields. | Reject without requeue or apply verified schema migration. |
| **Transient DB error** | Deadlock/DB unavailable. | Bounded retry; inbox and DB writes must be idempotent. |
| **Legitimate duplicate** | RabbitMQ redelivery after DB commit. | Inbox sees prior completion, ACKs with no new side effect. |

In particular, **never treat every decryption error as "wrong key version, try every old key"**. Brute-forcing key lookups creates cross-tenant risks, leaks key inventory metadata, and amplifies KMS load. Key lookup must use **validated `keyId` and tenant scope** within permitted versions.

### 8.4. When Should Retries Re-Encrypt?

| Scenario | Safe handling |
| --- | --- |
| Broker redelivers same delivery due to missing ACK | Keep envelope/ciphertext intact; decrypt again and check inbox. |
| Producer retries after uncertain publish outcome | Resend **same ciphertext** if durably stored and permitted by policy; or re-encrypt with a **fresh nonce**, keeping the same `eventId`. |
| Old key nearing retirement with messages in DLQ | Decrypt/rewrap or re-encrypt via an audited workflow; never arbitrarily patch ciphertext. |
| AAD metadata must change after routing/DLQ | Never edit authenticated fields in place. Produce a **new envelope** via authorized encryption with the new metadata. |

Avoid storing long-lived plaintext in an outbox solely for retries. If the outbox stores ciphertext, manage **DEKs/KEKs, retention, post-rotation decryptability, and outbox data protection**. If business recovery requires storing plaintext in the outbox, protect the outbox with matching at-rest encryption and access controls; broker-blind encryption alone does not eliminate plaintext storage across the entire pipeline.

## 9. Headers, Routing, and Metadata: Security Goes Beyond the Body

A common design:

~~~text
Exchange: secure.events.x             (public routing alias)
Routing key: secure.payment           (no account numbers or emails)
Header: message schema/encryption     (minimal)
Body: ProtectedEnvelope               (sensitive payload is ciphertext)
~~~

**Never place into exchange names, queue names, routing keys, or headers** values like account numbers, customer names, access tokens, medical details, or street addresses. Those fields appear in the Management UI, traces, broker logs, policies, DLQs, and monitoring tools.

If the broker must route on a sensitive attribute, two design paths exist:

1. **Decouple routing from secrets:** use non-sensitive categories, opaque routing codes, or dedicated queues managed by trusted services.
2. **Move decisions into a trusted consumer:** the broker delivers to a service authorized to decrypt, which then routes/handles internally based on business data. The trade-off is losing broker-level fine-grained filtering and higher processing cost.

**Do not assume hashing sensitive data always suffices for anonymization.** Low-entropy fields such as region codes, diagnoses, or financial tiers can be inferred from hashes or frequency analysis; perform metadata threat modeling and pick appropriate defenses.

### 9.1. AAD Across Exchanges, Queues, and DLQs

If the contract needs to bind destination, place an **immutable logical destination ID** like `payment-processing-v1` inside AAD. Do not use `receivedExchange` or `receivedRoutingKey` read from the message after dead-lettering if they change when the broker moves the message across queues. Operators may need to decrypt DLQ messages without original routing headers.

Likewise, if a producer can publish the same ciphertext to multiple queues, clarify which recipients hold keys. **Encryption does not stop a key-holding consumer from reading a message misrouted to it**; KMS and RabbitMQ permissions remain essential.

### 9.2. Compress Before Encrypting?

Compressing plaintext **before** encryption shrinks large payloads, yet risks **length-based side-channel leaks** when secrets are compressed alongside attacker-controlled input. Evaluate against your threat model (especially when secrets and untrusted input share a compression block). Never blindly enable `gzip + AES` on highly sensitive data just to save bandwidth. After encryption, ciphertext is virtually incompressible.

If compression is still used, record compression version/algorithm inside authenticated envelope fields, bound decompression ratios and sizes to prevent decompression bombs, and never auto-decompress arbitrary untrusted formats.

## 10. TLS, Authentication, and Authorization Remain Mandatory

Even with end-to-end encrypted ciphertext, the broker still requires:

- **TLS with certificate validation** for producers and consumers to protect credentials and metadata from eavesdropping. When strong client identity is required, consider **mTLS**.
- **Dedicated RabbitMQ accounts** per role; never use default `guest` in production. Restrict `configure`/`write`/`read` permissions by exchange, queue, and vhost.
- **Withhold queue read permissions** from services that do not need them; E2E encryption is defense in depth, not a replacement for ACLs.
- **Separate KMS IAM** from RabbitMQ permissions. One account may publish without decrypting; only trusted consumers hold decrypt permissions.
- **Environment isolation** across dev/staging/prod and tenants; never reuse production keys in tests.
- **Never expose keys** through health endpoints, diagnostic dumps, config endpoints, actuators, exceptions, or thread dumps whenever avoidable.

Illustrative Spring Boot 3.x TLS configuration for connecting to RabbitMQ:

~~~yaml
spring:
  rabbitmq:
    host: rabbitmq.internal
    port: 5671
    username: secure-publisher
    password: ${RABBITMQ_PASSWORD}
    ssl:
      enabled: true
      validate-server-certificate: true
      verify-hostname: true
~~~

TLS property support and naming depend on your **Spring Boot generation**; check the reference config metadata for your actual version and configure truststore/keystore or SSL bundles per environment. Never deploy TLS with `ssl.enabled=true` while skipping certificate chain and hostname verification.

**Broker permission note:** publish, consume, and topology declaration rights are distinct. If a service only publishes to an exchange, do not grant permission to delete queues or read every queue in the vhost. If a service only consumes, do not grant broad publish rights unless explicitly required for replies or forwarding.

## 11. Observability Without Leaking Plaintext

On secure send/receive paths, track **metrics** for availability without embedding secrets:

| Metric/signal | Meaning | Cardinality |
| --- | --- | --- |
| `secure_message_encrypt_total{result}` | Encryption successes/failures. | `result` from a finite set. |
| `secure_message_decrypt_total{result}` | Decryption successes, `bad_tag`, `forbidden`, `unknown_key`. | Never put `eventId` in metric labels. |
| `secure_message_key_lookup_latency` | Key/KMS lookup duration. | Bounded key family or tenant group labels. |
| `secure_message_kms_error_total{kind}` | KMS unavailable, throttling, permission denied. | Small, stable `kind` set. |
| `secure_message_dlq_depth` | Protected messages rejected/awaiting review. | Scoped to controlled queues/brokers. |
| `secure_message_business_completion_latency` | End-to-end latency from source event to business completion. | Low-cardinality event type or customer tier. |

A sensible failure log:

~~~json
{
  "severity": "WARN",
  "event": "secure_message.decrypt_rejected",
  "reason": "AEAD_TAG_INVALID",
  "broker": "orders",
  "queue": "secure.payment.q",
  "eventId": "evt-2026-000129",
  "envelopeVersion": "1",
  "keyAlias": "finance-payload",
  "traceId": "trace-example"
}
~~~

**Never log `bankAccountNumber`, `plaintext`, raw `ciphertext`, raw keys, or `wrappedDEK`** in standard application logs. Depending on policy, `eventId` and `keyId` may also be sensitive metadata; limit logging, mask values, or use opaque IDs.

If logging frameworks automatically dump `Message.toString()`, exceptions, or payloads in debug mode, audit **logging interceptors, message converters, and serialization error handlers**. A single plaintext leak in debug logs can negate end-to-end encryption efforts.

For distributed tracing, propagation headers are usually not encrypted alongside the body; **never put account numbers, patient names, or secrets into baggage or span attributes**. Trace IDs are for correlation, not secrets.

### 11.1. Safe Alerting

Alert when:

- `AEAD_TAG_INVALID` spikes abnormally (may indicate deployment bug or tampering).
- `UNKNOWN_KEY` spikes after deployment/rotation.
- `KMS_UNAVAILABLE` drives consumer backlog past SLA deadlines.
- Many messages using a retiring key remain sitting in the DLQ.
- Unexpected ciphertext/plaintext shows up in queues, logs, backups, or traces.
- A producer's encryption count approaches configured key/nonce usage limits.

Alerts must distinguish **security events**, **key configuration bugs**, and **infrastructure outages**. Never auto-retry bad-tag ciphertexts endlessly, and never purge undecryptable messages immediately when a temporary key-distribution lag could be the cause.

## 12. Testing: Do Not Test Only the Round-Trip

A passing encrypt–decrypt test **is not enough to prove security**. Verify tamper resistance, replay defense, authorization, failure modes, and RabbitMQ interactions.

### 12.1. Crypto Unit Test with Test-Only Keys

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

import javax.crypto.AEADBadTagException;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class AesGcmEnvelopeCryptoTest {

    @Test
    void roundTripAndRejectTamperedAad() throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256);
        SecretKey demoKey = generator.generateKey();

        TenantKeyResolver keys = new TenantKeyResolver() {
            @Override
            public EncryptionKey activeForEncryption(String tenantId) {
                if (!"tenant-A".equals(tenantId)) {
                    throw new SecurityException("Tenant not allowed");
                }
                return new EncryptionKey("key-test-1", demoKey);
            }

            @Override
            public SecretKey forDecryption(String tenantId, String keyId) {
                if (!"tenant-A".equals(tenantId)
                        || !"key-test-1".equals(keyId)) {
                    throw new SecurityException("Key not allowed");
                }
                return demoKey;
            }
        };

        AesGcmEnvelopeCrypto crypto = new AesGcmEnvelopeCrypto(keys);
        byte[] plaintext = "SENSITIVE-TEST-DATA"
                .getBytes(StandardCharsets.UTF_8);

        ProtectedEnvelope envelope = crypto.encrypt(
                plaintext, "tenant-A", "evt-001", "payment.authorized");

        assertArrayEquals(plaintext,
                crypto.decrypt(envelope, "tenant-A"));

        // Alter only eventType metadata. AAD no longer matches -> bad tag.
        ProtectedEnvelope tampered = new ProtectedEnvelope(
                envelope.version(), envelope.algorithm(), envelope.keyId(),
                envelope.nonceB64(), envelope.ciphertextB64(),
                envelope.eventId(), envelope.tenantId(), "payment.refunded");

        assertThrows(AEADBadTagException.class,
                () -> crypto.decrypt(tampered, "tenant-A"));
        assertThrows(java.security.GeneralSecurityException.class,
                () -> crypto.decrypt(envelope, "tenant-B"));

        // Test key exists strictly in memory for this test.
        Arrays.fill(plaintext, (byte) 0);
    }
}
~~~

This test verifies that altering AAD metadata causes the GCM tag check to fail. Add tests for **flipping one ciphertext byte**, **wrong nonce**, **changed `keyId`**, **malformed Base64**, **oversized messages**, and **unauthorized keys**. The test above **does not verify** a real KeyResolver/KMS, per-key encryption limits, or replay policies; those need dedicated tests.

### 12.2. Integration Test Matrix

| Scenario | What to verify | Expected result |
| --- | --- | --- |
| Publish valid encrypted message | Exchange–binding–queue, envelope, listener. | Consumer decrypts cleanly and persists business state exactly once. |
| Inspect queue via Management UI | Sees only ciphertext and allowed metadata. | No account numbers or plaintext business JSON visible. |
| Flip one byte of ciphertext in test | AEAD verification. | Rejected without running business service; security error recorded. |
| Modify `tenantId`/`eventId`/`eventType` | AAD integrity and expected tenant. | Decryption fails; changing key/tenant cannot bypass authorization. |
| Inject same valid message twice | Replay and inbox. | Only one business side effect occurs. |
| Producer retries after lost confirm | Stable `eventId` and idempotency. | No duplicate payment/task created. |
| Consumer loses DB before commit | Transactions and ACK/retry. | Message can redeliver without permanent task loss. |
| Temporarily block KMS | Retry/backoff/quarantine. | Not misclassified as forged ciphertext; no infinite hot loop. |
| Rotate from K1 to K2 | Encrypt new with K2, decrypt old with K1. | Older messages in queue/DLQ remain readable until retention ends. |
| Revoke Tenant A decrypt rights to Key B | Key-resolver authorization. | Deny/audit; never try other keys. |
| Route failed message to DLQ | Body and metadata in DLQ. | Zero sensitive plaintext appears. |
| Log at DEBUG and on exceptions | Logger/converter/interceptor. | Zero plaintext, keys, or secrets in logs/traces. |
| Broker out of RAM/disk then recovers | Backpressure, outbox, confirms/returns. | No silent message drops; safe retry after recovery. |

When testing against real RabbitMQ, use a dedicated test environment or Testcontainers—**never real personal data**. Use synthetic data, tokenized values, and fixture-generated test keys. Never store queue dumps containing real keys in test artifacts.

## 13. Practical Exercise

**Scenario:** The Payments service receives a payment outcome from an internal system and must publish `payment.authorized` to the Accounting service. The message includes a bank account number and monetary amount; neither RabbitMQ nor operations staff may read the payload. Accounting must create a single record per event, even if messages are redelivered.

**Requirements:**

1. Identify trusted producers/consumers, who can access RabbitMQ and KMS, which fields must be encrypted, and which metadata can remain visible.
2. Declare `secure.events.x`, `secure.payment.q`, and their binding; configure a DLQ so failed messages are not lost silently.
3. Implement `TenantKeyResolver` using an appropriate test KMS/secret store without hardcoding keys in Git; support K1 and K2.
4. Send `PaymentAuthorized` with `ProtectedPaymentPublisher`. Inspect the queue to confirm the body holds only the envelope/ciphertext and no plaintext account number.
5. Use `ProtectedPaymentListener` to verify AAD and decrypt; before writing to the DB, validate tenant/schema and enforce idempotency on `(tenantId, eventId)`.
6. Intentionally tamper with ciphertext, nonce, `eventId`, `eventType`, `keyId`, or `tenantId`. Verify corresponding errors and reject/quarantine behavior with zero side effects executed.
7. Temporarily block the consumer's KMS access; confirm transient errors use bounded retries and resume processing once KMS recovers.
8. Rotate K1 → K2: producer switches to K2 while consumer keeps K1 decryptable for DLQ/retention duration.
9. Replay the exact previously processed envelope; prove the inbox allows only one business side effect.
10. Verify debug logs, traces, metrics, queue/DLQ backups, and dashboards contain no plaintext or keys.

### Self-Check Questions

**Question 1.** A producer connects to RabbitMQ over TLS 1.3; RabbitMQ stores JSON messages containing bank account numbers. Has the goal of preventing the broker from reading payloads been met?

**Answer:** No. TLS protects traffic between endpoints, but the broker terminates TLS and sees plaintext. Encrypt payloads **before** `RabbitTemplate.send`, giving decryption keys only to trusted consumers.

**Question 2.** Is an AES-GCM nonce a secret? Can a nonce be reused after a service restarts?

**Answer:** A nonce does not need to be secret, yet **a `(key, nonce)` pair must never repeat across encryptions**. Use random 96-bit nonces with per-key encryption limits/rotation or a strictly coordinated unique-nonce design; never reset an uncoordinated counter across replicas or restarts.

**Question 3.** The encrypted message and AEAD tag are both valid. Why is idempotency still required?

**Answer:** AES-GCM **does not prevent replay**. Valid ciphertext can be resent or redelivered multiple times; consumers must use authenticated business event IDs to prevent duplicate side effects.

**Question 4.** A producer puts the customer email in the routing key and encrypts the body. Is the email hidden from the broker?

**Answer:** No. Exchanges, routing keys, and headers remain visible to the broker and ops tools. Use non-sensitive aliases/routing groups or move email-based decisions into the trusted consumer.

**Question 5.** After key rotation, older messages in the DLQ fail decryption. Can K1 be deleted since the producer already moved to K2?

**Answer:** You should not. Keep the old key in decrypt-only mode throughout old-data processing windows, or perform audited re-encryption/rewrapping before retiring it. Revoking decrypt access prematurely breaks business recovery.

**Question 6.** KMS is experiencing an outage and the listener cannot fetch a key. Should every exception be treated as a bad tag and rejected without requeue?

**Answer:** No. Distinguish **integrity/authorization failures** from **transient KMS outages**, then apply appropriate retry/backoff, DLQ/quarantine, and alerting.

**Question 7.** Can the same AES key be shared across multiple producers?

**Answer:** Technically yes if nonces and access are tightly managed, yet every key holder can produce valid ciphertext, so individual producers cannot be distinguished. When source isolation or attribution is required, use per-domain/producer keys or proper origin signatures.

## 14. Pre-Production Checklist

- [ ] A **threat model** explicitly states whether brokers/operators may read plaintext and defines end-to-end boundaries.
- [ ] No PII or secrets in routing keys, headers, logs, traces, or metric tags.
- [ ] Uses **AES-GCM or standard AEAD**, randomly generated keys, strong authentication tags, and canonical AAD.
- [ ] Fresh nonce per encryption with per-key **usage limits and rotation**.
- [ ] Uses **KMS/HSM or an appropriate secret manager**, with per-tenant/service decrypt ACLs and auditing.
- [ ] Envelope version, algorithm, key ID, and metadata are **authenticated by AAD**.
- [ ] Oversized inputs, unsupported algorithms, malformed Base64, and invalid schemas are blocked; zero fallback to plaintext.
- [ ] Tampering, missing permissions, missing keys, and KMS outages are **classified separately**.
- [ ] RabbitMQ enforces TLS, server verification, least-privilege user/vhost permissions, and environment isolation.
- [ ] Producer uses **publisher confirms/returns** and persists outgoing work in an outbox if events cannot be lost.
- [ ] Consumer is **idempotent**, with bounded retries and a DLQ/quarantine that never leaks plaintext.
- [ ] Old keys remain able to decrypt legacy data across valid queues, DLQs, backups, and retention windows.
- [ ] Automated tests cover tampered ciphertext/AAD, replay, broker crashes, KMS outages, and key rotation.
- [ ] Alerts and runbooks cover tampering, key compromise, and operational failures.

## 15. Summary

When Spring AMQP transports sensitive business data, **TLS protects the connection yet does not blind RabbitMQ to the message body**. When end-to-end protection against the broker or intermediaries is required, producers must **encrypt payloads before publishing** and consumers decrypt only after receiving using authorized keys. The right pattern is **AEAD (AES-GCM)** with non-repeating nonces, AAD authenticating metadata, versioned/key-tagged envelopes, and **KMS/HSM** key lifecycle governance.

In parallel, exchange–queue–binding topology, RabbitMQ security, **publisher confirms/returns, ACKs, retries, DLQs, idempotency, outboxes, and observability** remain necessary for reliability. **Encryption provides confidentiality and integrity; it does not by itself solve routing, replay, exactly-once delivery, authentication, or final business state.**

### Official References

- [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html) — threat model, AEAD, algorithm choices, key management, envelope encryption.
- [OWASP Key Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Key_Management_Cheat_Sheet.html) — nonce uniqueness, lifecycle and usage limits, rotation/rewrapping.
- [Oracle Java Cryptography Architecture (JCA) Reference Guide](https://docs.oracle.com/en/java/javase/26/security/java-cryptography-architecture-jca-reference-guide.html) — `AES/GCM/NoPadding`, `GCMParameterSpec`, `updateAAD`.
- [Oracle Cipher API](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/javax/crypto/Cipher.html) — AEAD tags and unique nonce/IV requirements.
- [RabbitMQ TLS Support](https://www.rabbitmq.com/docs/ssl) — TLS, certificate verification, mTLS, and connection security.
- [RabbitMQ Access Control](https://www.rabbitmq.com/docs/access-control) — users, vhosts, and `configure`/`write`/`read` permissions.
- [Spring AMQP RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html) — `send`, messages, confirms/returns, and publishing.
- [Spring AMQP Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html) — `@RabbitListener`, listener containers, ACK/error handling.
