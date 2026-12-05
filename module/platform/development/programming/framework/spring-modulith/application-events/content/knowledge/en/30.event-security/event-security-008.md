# Encryption at Rest

Application events can contain customer details, shipping addresses, payment data, or business details. Even when an event exists only briefly in memory, systems frequently persist it to track publications, retry, forward to a broker, handle dead letters, or recover from failures. Encryption at rest protects payloads and related data while sitting in databases, disks, brokers, backups, or archives.

In Spring Modulith, the Event Publication Registry can store publications to track listeners and recover unprocessed events. Consequently, event security must account for persisted publication data as well as other copies of the payload. Disk encryption is an important baseline layer; for sensitive data, additional application-layer encryption and centralized key management may be necessary.

## 1. What Does Encryption at Rest Protect?

Encryption at rest encrypts data while stored on a storage medium. Only when an authorized system reads and decrypts it does the data become usable. The goal is to reduce the ability to read contents if disks, snapshots, backups, or storage media are accessed without authorization.

Distinguish three states:

| State | Examples | Common Controls |
| --- | --- | --- |
| Data in transit | Events crossing HTTP, Kafka, or database connections | TLS and appropriate mutual authentication |
| Data at rest | Event payloads in the publication registry, outbox, broker logs, DLT, or backups | Storage/database encryption or application-layer payload encryption |
| Data in use | Events deserialized and processed in application memory | Access restrictions, runtime hardening, avoiding payload logging, and heap/dump controls |

Encryption at rest does not replace TLS. TLS protects data during transmission; encryption at rest protects data written to storage. A trustworthy event pipeline usually requires both.

## 2. Identifying Every Place Payloads May Be Stored

Before choosing a solution, map the event's lifecycle. A payload can appear in multiple places:

- **Event Publication Registry:** publication metadata and serialized events for recovering incomplete listeners.
- **Outbox or integration tasks:** events/tasks persisted before workers send them to other systems.
- **Message brokers:** Kafka logs, RabbitMQ durable queues, or equivalent storage.
- **Retry topics and dead-letter queues/topics:** copies of messages awaiting retry or investigation.
- **Database replicas, snapshots, and backups:** data copies that can outlive the original record.
- **Logs, traces, and observability tools:** payloads or partial payloads that may accidentally be written to logs, error reports, or tracing attributes.

Do not encrypt only the main table and consider the entire event protected. Verify every copy, including backups, retry/DLT topics, and data exported for investigation.

## 3. Choosing the Appropriate Encryption Layer

Two layers are commonly combined:

| Layer | How It Works | Advantages | Limitations |
| --- | --- | --- | --- |
| Storage/database encryption | The database, volume, or broker encrypts blocks/pages/files when writing to storage | Easy to deploy at infrastructure level; protects against stolen devices or snapshots | Data is usually decrypted transparently while the database or broker is running; parties with valid read access can still read payloads |
| Application-level encryption | The application encrypts payloads or sensitive fields before persistence; only parties with keys can decrypt | Protects data even when records are read via certain storage access paths | More complex key management, serialization, searching, migration, and recovery |

Database TDE, volume encryption, and broker storage encryption are essential baseline layers for appropriate data. If your threat model requires that DBAs, operators, or users with storage read permissions cannot view event contents either, consider application-level encryption before writing data.

Never implement custom cryptographic algorithms. Use standard libraries and managed key services already operated in production, while clearly defining who holds decryption permissions.

## 4. Encrypting Payloads Across the Spring Modulith Lifecycle

In a Spring Modulith application, event objects are typically published in memory. Internal listeners expect normally deserialized objects to execute business logic. Encryption at rest should be applied at persistence or messaging boundaries rather than turning internal events into ciphertext objects that every listener must manually decrypt.

Example boundaries:

~~~mermaid
flowchart TD
    A[Publish application event] --> B[Event Publication Registry]
    B --> C[Serialize event]
    C --> D[Encrypt payload]
    D --> E[(Database / storage)]
    E --> F[Read encrypted publication]
    F --> G[Decrypt payload]
    G --> H[Deserialize event]
    H --> I[Resume listener]
    A --> J[Externalization adapter]
    J --> K[Encrypt integration payload]
    K --> L[(Broker, retry topic, DLT)]
~~~

The Event Publication Registry tracks publications to listeners. When the registry must persist events to recover after restarts, serializers and persistence paths must be evaluated alongside the encryption mechanism. Exact integration depends on your Spring Modulith version and persistence adapter; never assume the framework encrypts payloads automatically or offers a single generic annotation to turn on encryption.

For externalization, encrypt message payloads in the adapter or producer layer matching the integration contract. Only authorized consumers decrypt before deserializing and processing. Even if a broker offers built-in storage encryption, TLS is still needed when producers and consumers connect to the broker.

## 5. Envelope Encryption and Key Management

In production environments, use envelope encryption instead of storing a static AES key in application configuration. Envelope encryption uses two key tiers:

1. **Data Encryption Key (DEK):** the data key used to encrypt event payloads with a symmetric algorithm like AES-GCM.
2. **Key Encryption Key (KEK):** the master key held inside a KMS or HSM, used to encrypt (wrap) the DEK.

The application asks the KMS to generate or issue a DEK. The payload is encrypted using the DEK; the plaintext DEK resides in memory only for as long as needed. The application stores the ciphertext together with the wrapped DEK, key ID, and required metadata. When reading, the application asks the KMS to unwrap the DEK and then decrypts the payload.

~~~mermaid
flowchart LR
    A[Application] -->|Request DEK| B[KMS / HSM]
    B -->|Plain DEK + Wrapped DEK| A
    A -->|AES-GCM with DEK| C[Ciphertext]
    A -->|Store| D[(Encrypted payload + wrapped DEK + key ID)]
    D -->|Read| A
    A -->|Unwrap DEK| B
    B -->|Plain DEK| A
    A -->|Decrypt| E[Event payload]
~~~

Never write plaintext DEKs, KEKs, access tokens, or credentials to databases, logs, source code, or committed config files. KMS invocation permissions should be granted via workload identity or platform authentication with least privilege.

Encrypted record metadata should include at minimum:

| Field | Purpose |
| --- | --- |
| `cipherVersion` | Envelope format version to support future changes |
| `algorithm` | Algorithm and mode used, e.g., `AES-256-GCM` |
| `keyId` | KEK identifier or key version in KMS |
| `wrappedDek` | DEK encrypted by the KEK |
| `nonce` | Nonce/IV required for AEAD decryption |
| `ciphertext` | Encrypted content, typically accompanied by an authentication tag |

Store only non-secret metadata required for decryption. Never store plaintext keys alongside ciphertext.

## 6. Using Authenticated Encryption

When encrypting payloads, guarantee both confidentiality and integrity. AES-GCM is a widely used authenticated encryption with associated data (AEAD) option. It produces ciphertext and an authentication tag; if the ciphertext or authenticated metadata is modified, decryption fails.

Illustrative Java example using an AES key obtained from a secure key provider:

~~~java
import java.security.SecureRandom;
import java.util.Base64;

import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

record EncryptedPayload(
        String keyId,
        String nonce,
        String ciphertext) {
}

final class EventPayloadCrypto {

    private static final String TRANSFORMATION = "AES/GCM/NoPadding";
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;

    private final SecureRandom random = new SecureRandom();

    EncryptedPayload encrypt(
            byte[] plaintext,
            SecretKey dataKey,
            String keyId,
            byte[] associatedData) throws Exception {

        byte[] nonce = new byte[NONCE_BYTES];
        random.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance(TRANSFORMATION);
        cipher.init(
                Cipher.ENCRYPT_MODE,
                dataKey,
                new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(associatedData);

        byte[] ciphertext = cipher.doFinal(plaintext);

        return new EncryptedPayload(
                keyId,
                Base64.getEncoder().encodeToString(nonce),
                Base64.getEncoder().encodeToString(ciphertext));
    }

    byte[] decrypt(
            EncryptedPayload encrypted,
            SecretKey dataKey,
            byte[] associatedData) throws Exception {

        byte[] nonce = Base64.getDecoder().decode(encrypted.nonce());
        byte[] ciphertext = Base64.getDecoder().decode(encrypted.ciphertext());

        Cipher cipher = Cipher.getInstance(TRANSFORMATION);
        cipher.init(
                Cipher.DECRYPT_MODE,
                dataKey,
                new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(associatedData);

        return cipher.doFinal(ciphertext);
    }
}
~~~

This example illustrates only payload encryption/decryption; `SecretKey` must be provisioned securely, `keyId` must map to the right key version, and the DEK must be wrapped by KMS before storage. `associatedData` (AAD) can carry event type, schema version, tenant ID, or publication ID in a canonical format. AAD is not encrypted but is authenticated, so modifying metadata causes decryption to fail.

With AES-GCM, never reuse the same nonce with the same key. A random 96-bit nonce is common; for very high-volume systems, select a nonce strategy and DEK lifecycle that guarantees uniqueness. Using a dedicated DEK per event or per record limits nonce space exposure. Never truncate authentication tags or ignore verification failures during decryption.

## 7. Encrypting the Full Payload or Only Sensitive Fields?

Choose the scope based on query requirements and access control:

- **Full-payload encryption:** suitable when consumers need all contents and databases do not query individual fields. This reduces leaks via queries/logs but makes content-based searching harder.
- **Sensitive-field encryption:** suitable when querying non-sensitive metadata such as event type, event ID, publication status, or creation timestamp is still needed. Fields like addresses, account numbers, or personal details are encrypted individually.
- **Tokenization:** replacing sensitive data with tokens pointing to a protected vault. Useful when multiple events need to reference the same data without carrying raw values.

Never put sensitive data into events if listeners do not need it. Data minimization shrinks the data requiring encryption and reduces blast radius if a payload leaks. Unencrypted metadata must still be reviewed because event type, tenant ID, timestamps, and message sizes can reveal business information.

## 8. Key Rotation and Data Lifecycle

Keys must be rotated per security policy and whenever compromise is suspected. Storage design must allow reading data encrypted under older key versions during migration.

A rotation workflow typically includes:

1. Creating a new key version in KMS and allowing workloads to encrypt new data with the new key.
2. Retaining decrypt permissions on old key versions as long as older data still exists.
3. Re-wrapping DEKs with the new KEK if only changing the DEK-wrapping key; full payload decryption and re-encryption is unnecessary in this case.
4. When changing DEKs or algorithms, reading payloads under the old key, verifying, decrypting, and re-encrypting under the new key.
5. Checking the share of records still using old key versions and verifying readability before revoking old keys.
6. Revoking old key versions only after confirming no publications, messages, backups, or archives still require them for decryption.

Retention and key lifecycles must be designed together. Deleting keys too early leaves unprocessed events or backups undecryptable, breaking recovery. Conversely, keeping keys indefinitely weakens data deletion policies.

For individual or tenant data deletion requests, crypto-shredding can be considered: deleting dedicated data keys after confirming all retained copies are handled per policy. Understand the consequence: remaining data becomes permanently undecryptable, even for later investigations or restores.

## 9. Retries, Replay, and Dead Letters When Payloads Are Encrypted

Listeners may need to re-read publications after restarts; consumers may retry messages or replay a DLT. Every recovery path must still have decryption permissions and compatible key versions.

- Never change key IDs or AAD in ways that render older ciphertext undecryptable.
- Retain old key versions for the maximum lifetime that publications, retry topics, DLTs, and backups can exist.
- Verify decryption before deserializing and processing events; authentication tag failures must be treated as security/integrity errors, never ignored.
- When moving messages to retry topics or DLTs, ensure encryption metadata and wrapped DEKs are preserved or re-encrypted properly.
- If the KMS is temporarily unavailable, classify it as a bounded-retry infrastructure error; never mark a publication complete when the payload cannot yet be recovered.

The Event Publication Registry tracks event delivery state to listeners, not a key vault or long-term event store. Preserve decryption capability for as long as the registry may recover incomplete publications. For long-term history, archives must retain encryption metadata and dedicated key retention rules.

## 10. Protecting Backups, Logs, and Operational Environments

Encrypting the primary database does not automatically protect every copy. Confirm that:

- Backups, snapshots, and replicas are encrypted with managed keys and separate access controls.
- Broker logs, retry topics, and DLTs have encryption at rest, ACLs, and appropriate retention.
- Logs record only event ID, event type, correlation ID, and processing status; never plaintext payloads, DEKs, or credentials.
- APM, tracing, error tracking, and dead-letter tooling do not automatically capture sensitive bodies or headers.
- Decryption permissions are scoped to workloads/consumers that need to process the corresponding event types.
- Backup restore workflows are tested together with KMS access and older key versions.

Never send decrypted payloads into operational dashboards merely for convenience. If operators need to investigate, provide tooling with auditing, role-based permissions, access justification, and role-appropriate masking.

## 11. Testing Encryption at Rest

Tests should verify both security and recoverability:

1. Payloads written to storage do not appear as plaintext where encryption is required.
2. Consumers with read access and valid keys can decrypt payloads and deserialize the exact event.
3. Modifying ciphertext, nonce, wrapped DEK, or AAD causes authentication/decryption to fail.
4. Missing key IDs or unreachable KMS endpoints are handled as explicit errors, not silently skipped events.
5. Older events remain decryptable across key rotations and retries/replays.
6. Backup restores succeed when workloads hold required KMS permissions and older key versions.
7. Logs, traces, and DLT metadata do not expose plaintext or secrets.
8. Large payloads stay within database/broker size limits after adding nonce, tag, and wrapped DEK overhead.

Tests should not merely invoke a standalone AES helper. Test the actual registry serializer/persistence adapter and actual producer/consumer converters used by the application to confirm encryption truly sits on the write path and decryption on the read path.

## 12. Mistakes to Avoid

- Confusing TLS in transit with encryption at rest.
- Assuming volume encryption protects against everyone with read access to a running database.
- Encrypting only the publication table while forgetting outboxes, brokers, retry topics, DLTs, or backups.
- Inventing custom algorithms or using unauthenticated AES modes.
- Reusing nonces with the same AES-GCM key.
- Storing plaintext keys or DEKs alongside ciphertext.
- Revoking old keys while pending events or backups still require decryption.
- Writing plaintext payloads into logs, traces, or dead-letter tools.
- Treating the Event Publication Registry as an indefinite business history archive.
- Marking publications complete when decryption fails or work was not handed off.

## Conclusion

Encryption at rest protects event payloads in publication registries, outboxes, brokers, retry/DLT topics, and backups. With Spring Modulith, identify persistence and externalization boundaries accurately to encrypt before writing and decrypt before deserializing, while preserving publication recoverability. Combining storage encryption with envelope encryption, AES-GCM, KMS/HSM, key rotation, retention, data minimization, and restore testing protects data while keeping retries and replays operational when needed.
