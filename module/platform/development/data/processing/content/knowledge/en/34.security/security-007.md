# Encrypting Data in Transit and Stored Data When Needed

A pipeline may read customer information from an API, normalize records with the Java Stream API, join with an orders table, aggregate revenue, and write results to a database or object storage. Data passes through many components: sources, networks, process memory, queues, temporary areas, checkpoints, and destination storage. When sensitive information is present, every transmission or storage point can introduce a data exposure risk.

**Encryption in transit** helps protect data while moving between components. **Encryption at rest** helps limit unauthorized reading of data from backups, storage media, or unauthorized storage-layer access points. However, encryption does not replace access control, authentication, authorization, transformation correctness checks, or data lifecycle management.

In the **DATA_PROCESSING** module—where learners design pipelines for normalization, filtering, transformation, grouping, joining, and aggregation with Java Collections and the Stream API, while exploring batch, streaming, distributed processing, and result verification—the task is to **choose the right boundaries to protect** and integrate encryption without distorting business results.

This lesson belongs to the **Security** chapter and focuses on **encrypting when needed based on sensitivity, risk, and data contracts**. "When needed" is a reasoned decision: avoid storing or transmitting sensitive data unnecessarily, and never invent a cryptographic algorithm instead of using trusted libraries, protocols, and key management services.

## 1. Starting from the Data and Threat Model

Before picking algorithms, understand **which data needs protection, who is permitted to read it, and where it travels**.

Example of an order-processing pipeline:

| Data Category | Examples | Risk if Exposed or Tampered With | Protection Direction |
| --- | --- | --- | --- |
| Public information | Public product category codes. | Usually lower, though tampering risks remain. | TLS for connections, write permissions, and integrity checks; standard system storage encryption. |
| Personal information | Full name, address, email, phone number. | Privacy violation, out-of-purpose access. | TLS, least-privilege access, storage encryption; consider field encryption when risk scope requires it. |
| Transaction information | Prices, revenue, contracts, customer identifiers. | Business intelligence leaks, altered reports. | TLS, authorization, storage encryption, operation auditing, and result reconciliation. |
| Access secrets | Service passwords, API tokens, private keys, encryption keys. | Can lead to compromise of multiple components. | Secret manager/KMS/HSM, least privilege, rotation; exclude from sample data and logs. |
| Test data or logs | Error records, dead-letter queues, stack traces. | Accidental copying of sensitive data to less protected places. | Mask/redact, limit retention, encrypt, and enforce permissions matching the source data. |

A minimal threat model must answer:

1. **Which assets need protection?** Raw payloads, aggregated results, identifiers, encryption keys, or connection details?
2. **Who has legitimate access?** Ingest services, normalization workers, analytics teams, operators, or target applications?
3. **Where are the trust boundaries?** Internet, internal networks, Kubernetes namespaces, brokers, storage accounts, operator machines.
4. **What are the primary threats?** Eavesdropping, endpoint spoofing, backup access, reading snapshots/volumes, overly broad DB privileges, or data leaks in logs.
5. **What guarantees are needed?** Confidentiality, integrity, origin authentication, traceability, and recoverability.
6. **What requirements have been agreed upon?** Data classification, organizational policy, retention periods, customer terms, legal or regulatory obligations.

**Do not try to solve every risk with encryption alone.** If an application decrypts data and then returns all of it to an unauthorized account, TLS and disk encryption cannot prevent data leakage through the application itself.

## 2. Encryption in Transit: TLS Protects Connections

**TLS (Transport Layer Security)** is a protocol protecting the transport channel between two endpoints. When properly configured with certificate validation, TLS provides confidentiality, integrity, and connection authentication.

A pipeline can have several independent connections:

```mermaid
flowchart LR
    API[Source API] -->|HTTPS/TLS| I[Ingest service]
    I -->|TLS| K[(Message broker)]
    K -->|TLS| P[Processing workers]
    P -->|TLS| DB[(Database)]
    P -->|HTTPS/TLS| O[(Object storage)]
```

**Every arrow is a boundary to evaluate.** If HTTPS terminates at a load balancer and payloads continue over plain internal HTTP, encryption on the first hop **does not protect** the second hop. Trust levels and policies for each network segment must be explicitly defined.

### What Does TLS Provide?

- **Content confidentiality:** passive network observers cannot easily read application payloads inside the encrypted channel.
- **Integrity in transit:** TLS record authentication detects data modified on the wire.
- **Endpoint authentication:** clients verify the server's certificate and hostname identity; depending on configuration, servers may also authenticate clients.
- **Session management:** the handshake establishes session keys protecting the data stream.

TLS does not solve everything: a legitimate but compromised endpoint can still read plaintext; network metadata, IP addresses, or connection patterns may remain observable; TLS does not by itself authorize a user to run `UPDATE` or export data.

### Checking TLS Configuration Across the Pipeline

| Connection Point | Common Protection | What to Verify |
| --- | --- | --- |
| Client → HTTP API | HTTPS/TLS | Valid certificate, matching hostname, redirect policy, timeouts, proxy/load-balancer TLS settings. |
| Worker → PostgreSQL/MySQL or other DB | Driver/DB TLS | Options to **verify CA and hostname**, not merely enabling transport encryption while skipping server verification. |
| Producer/consumer → Kafka | TLS, optionally with SASL or mTLS | Broker/advertised listeners, truststore, client authentication, connections to all involved brokers. |
| Worker → object storage | HTTPS/TLS | Real endpoint, certificate validation, short-lived credentials, bucket/object permissions. |
| Service → service (REST/gRPC) | TLS or mTLS where suitable | Every hop, certificate rotation, service identity, receiver authorization policy. |
| Worker → cache/search/queue | TLS where supported | Never assume internal connections are encrypted by default; check exact product settings. |

For new applications, prefer modern protocols and cipher suites such as **TLS 1.3**, and use **TLS 1.2** with secure configuration when compatibility requires it. Never re-enable deprecated legacy protocols as a quick fix for a connection error.

**Never disable certificate or hostname verification** using trust-all managers, "insecure" modes, or skip-verify flags just to pass tests. Doing so makes clients accept forged servers, nullifying most of TLS's authentication value.

## 3. Server Authentication, mTLS, and Authorization Are Three Separate Tasks

In standard HTTPS, **clients authenticate the server** via its certificate. **Mutual TLS (mTLS)** requires both sides to present certificates to authenticate the connection identity.

Example: Service A needs to send normalized order events to Service B.

```mermaid
sequenceDiagram
    participant A as Worker A
    participant B as Service B
    A->>B: TLS connection, verify server B identity
    B-->>A: Valid server certificate
    Note over A,B: With mTLS, B requests client A certificate
    A->>B: Client A certificate (mTLS)
    B-->>A: Authenticate A connection identity
    A->>B: Send data over encrypted channel
    Note over B: Deciding API, tenant, and dataset permissions is a separate step
```

mTLS fits distributed workloads that need strict per-service identity verification. However, **authenticating a workload does not mean that workload may read every table**. Service B must still enforce authorization: which endpoints, actions, tenants, and data scopes are allowed.

Manage the certificate lifecycle:

- Issue from a trusted PKI/CA binding the exact workload or hostname.
- Store and protect private keys; never commit private keys to Git or public container images.
- Renew/rotate certificates before expiration and test the path when rotation occurs.
- Maintain revocation procedures to block invalidated certificates.
- Monitor handshake failures, certificate expirations, and trust-chain errors without logging secrets.

An mTLS certificate represents a **machine/service identity**; business data still needs user- and function-level authorization constraints where applicable.

## 4. Java 17: Using HTTPS Connections with Default Verification

To call a data-processing API over HTTPS, Java 17 provides `java.net.http.HttpClient`. The snippet below configures timeouts and requires HTTPS **without disabling** default certificate checks:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.time.Duration;

public class SecureHttpClientExample {
    public static HttpRequest buildRequest(String endpoint) {
        URI uri = URI.create(endpoint);
        if (!"https".equalsIgnoreCase(uri.getScheme())) {
            throw new IllegalArgumentException("HTTPS is required");
        }

        return HttpRequest.newBuilder(uri)
                .header("Accept", "application/json")
                .timeout(Duration.ofSeconds(10))
                .GET()
                .build();
    }

    public static HttpClient newClient() {
        return HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
    }
}
```

This illustrates client configuration; the application still must send requests, handle status codes, bound retries, authenticate API calls, and validate returned payloads. Enforcing the `https` scheme is necessary but not sufficient: in real environments, verify truststores/CAs, hostnames, reverse proxies, and where internal proxies terminate TLS.

For JDBC, Kafka, and other connectors, never copy SSL parameters blindly from one product to another. Options for hostname verification, CA validation, mutual authentication, and truststores **depend on the driver, version, and vendor**. Seeing `ssl` in a connection string does not prove endpoints are properly verified.

### Testing Connections and Safe Error Handling

Test these scenarios in an appropriate test environment:

1. Valid server certificate with matching hostname → connection succeeds.
2. Expired certificate or untrusted CA → client rejects.
3. Hostname mismatch against certificate → client rejects.
4. Service requires mTLS without a valid client certificate → handshake/authentication fails.
5. Certificate rotates → new connections succeed once trust chain updates properly.
6. Mid-stream network failure → bounded retries without accidentally writing duplicate records at the target.

**Never** rely on tests that force clients to accept arbitrary certificates as a precondition for production operation.

## 5. Encryption at Rest: Choosing the Right Protection Layer

Encryption *at rest* can happen at the disk, storage service, database, application, or individual field layer. Each layer mitigates a different set of risks.

| Encryption Layer | Example | Primary Protection Against | Key Limitations |
| --- | --- | --- | --- |
| **Disk/volume encryption** | Encrypting VM volumes, disks, or storage blocks. | Hardware loss, unauthorized access to raw volume copies. | While mounted and the OS/app has read access, data decrypts normally. |
| **Database/storage encryption** | TDE or DB/object-storage provider encryption. | Storage-layer access, snapshots/backups within configuration scope. | Users with valid `SELECT` privileges still see plaintext. |
| **Object-level encryption** | Server-side or client-side object encryption. | Object copies, direct storage-layer access per key model. | Must understand who holds decryption rights and which endpoints return plaintext. |
| **Application/field-level encryption** | Encrypting `customerEmail` before `INSERT`. | Limits DB plaintext visibility from parties lacking app-layer keys. | Harder to search, join, analyze, and rotate keys; apps holding the key still see plaintext. |
| **Backup/checkpoint encryption** | DB backups, Kafka storage, Flink checkpoints, temp spill files. | Files/copies often sitting outside the main data path. | Recovery keys must be managed across all related copies. |

A dataset **may require multiple layers**. For example, the DB enables storage encryption and JDBC uses TLS, while a sensitive national ID field is also encrypted at the application layer because DB operators are not permitted to read its contents.

### Do Not Overlook Temporary Data and Copies

In a data pipeline, "stored data" is not just the final output table:

- Downloaded CSV files, staging areas, disk caches, and temp directories.
- Sort/spill files during large jobs and shuffle data across distributed clusters.
- Checkpoints/savepoints and streaming state snapshots.
- Dead-letter queues, quarantine stores, and error records saved for retries.
- Backups, DB/object-storage snapshots, and disaster-recovery replicas.
- Application logs, tracing attributes, test reports, and diagnostic dumps.

Encrypting a developer laptop disk **does not ensure** objects uploaded to another bucket remain protected. Map the data path and verify policies at every storage location.

## 6. Choosing Protection Levels by Processing Purpose

Suppose an order pipeline processes `orderId`, `customerId`, `email`, `amount`, and `productCategory`.

| Field or Data | Needs Direct Computation? | Suitable Strategy |
| --- | --- | --- |
| `orderId` | Used for joins, deduplication, and lineage. | TLS + storage encryption + authorization. If field-encrypted, plan lookup and idempotency carefully. |
| `customerId` | Used for grouping, joins, and partitioning. | TLS + storage encryption; consider managed stable tokens/pseudonyms to reduce exposure. |
| `email` | Needed only for notifications, rarely in aggregates. | Minimize retention, use field-level encryption, decrypt only in authorized services. |
| `amount` | Needs summing/aggregation before output. | TLS + storage encryption during processing; restrict detail views. Field encryption only if workflow accommodates it. |
| `productCategory` | Used in analytics and statistics. | TLS + at-rest per policy; control permissions and combinations that could still reveal info. |

**Do not assume every field must be application-encrypted.** Proper randomized encryption turns identical plaintexts into different ciphertexts, breaking direct ciphertext joins or group-bys. Conversely, leaving plaintext everywhere merely for "convenience" creates unnecessary risk.

Options depending on goals:

- **Decrypt inside trusted processing boundaries:** workers receive keys only when necessary, process within authorized scope, and re-encrypt or drop sensitive fields at output.
- **Tokenization/pseudonymization:** replace sensitive values with controlled tokens that preserve record linkage when designed appropriately. Stable tokens still expose linkability.
- **Derived fields:** instead of emitting emails, output customer counts or revenue totals after checking permissions and small-group inference risk.
- **Data separation:** analytics tables keep only fields needed for aggregation; PII records live in a more strictly protected store.

**Protecting data does not mean carrying plaintext through every stage and encrypting only at the end.** Minimizing collection and retention reduces risk up front.

## 7. Application Cryptography: Use AEAD and Manage Nonces Properly

When encrypting a field at the application layer, a common choice is **AES-GCM**, a form of *authenticated encryption with associated data (AEAD)*.

Unlike encryption that only hides content, AEAD produces an **authentication tag** to detect tampering with the ciphertext or associated authenticated metadata. A message typically contains:

```text
algorithm/version | keyId | IV/nonce | ciphertext | authentication tag
```

- **Key:** secret key for encryption/decryption, generated and stored via proper key management.
- **IV/nonce:** must **never be reused with the same GCM key**. For Java AES-GCM, a random 96-bit IV is common; high-volume systems must track per-key invocation limits against nonce collision risk and rotate keys accordingly.
- **Ciphertext:** the encrypted payload.
- **Authentication tag:** proof of ciphertext authenticity; Java `Cipher.doFinal` with GCM appends the tag to ciphertext.
- **AAD (additional authenticated data):** metadata **authenticated but not encrypted**, such as tenant ID, field name, or record ID; detects relocating ciphertext into an unauthorized context.
- **Key ID/version:** metadata identifying the key and format for decryption or rotation; the key ID is not the secret key itself.

**Never** assemble custom crypto using AES-ECB, fixed IVs, reusing one IV across records under the same key, or pretending Base64 is encryption. Base64 merely encodes bytes as text and is publicly reversible.

Encryption alone does not prevent **replay** attacks. A valid but old ciphertext can be re-injected into a pipeline; version IDs, checkpoints, update permissions, and idempotency mechanisms handle that at the business layer.

## 8. Java 17 Example: Encrypting and Decrypting with AES-GCM

Self-contained example using `javax.crypto.Cipher`, `SecureRandom`, and `GCMParameterSpec`. The program generates a **temporary demonstration AES key**, encrypts an email field bound to record AAD, and decrypts it back. In production, keys must be provisioned/unwrapped via a key management system and persisted across the data lifecycle; regenerating a random key on restart makes **old data undecryptable**.

```java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Base64;

import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class AesGcmFieldCrypto {
    private static final int IV_BYTES = 12;      // 96-bit nonce
    private static final int TAG_BITS = 128;
    private static final int TAG_BYTES = TAG_BITS / 8;
    private static final byte FORMAT_VERSION = 1;
    private static final SecureRandom RANDOM = new SecureRandom();

    private AesGcmFieldCrypto() {}

    public static String encrypt(
            SecretKey key, String plaintext, byte[] aad)
            throws GeneralSecurityException {

        byte[] iv = new byte[IV_BYTES];
        RANDOM.nextBytes(iv);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
                Cipher.ENCRYPT_MODE, key,
                new GCMParameterSpec(TAG_BITS, iv));
        cipher.updateAAD(aad);

        // doFinal returns ciphertext followed by the authentication tag.
        byte[] encrypted = cipher.doFinal(
                plaintext.getBytes(StandardCharsets.UTF_8));

        byte[] frame = ByteBuffer
                .allocate(1 + IV_BYTES + encrypted.length)
                .put(FORMAT_VERSION)
                .put(iv)
                .put(encrypted)
                .array();

        return Base64.getEncoder().encodeToString(frame);
    }

    public static String decrypt(
            SecretKey key, String encoded, byte[] aad)
            throws GeneralSecurityException {

        final byte[] frame;
        try {
            frame = Base64.getDecoder().decode(encoded);
        } catch (IllegalArgumentException ex) {
            throw new GeneralSecurityException("Invalid encoding", ex);
        }

        if (frame.length < 1 + IV_BYTES + TAG_BYTES) {
            throw new GeneralSecurityException("Encrypted value too short");
        }

        ByteBuffer buffer = ByteBuffer.wrap(frame);
        if (buffer.get() != FORMAT_VERSION) {
            throw new GeneralSecurityException("Unsupported format");
        }

        byte[] iv = new byte[IV_BYTES];
        buffer.get(iv);

        byte[] ciphertextAndTag = new byte[buffer.remaining()];
        buffer.get(ciphertextAndTag);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
                Cipher.DECRYPT_MODE, key,
                new GCMParameterSpec(TAG_BITS, iv));
        cipher.updateAAD(aad);

        byte[] plaintext = cipher.doFinal(ciphertextAndTag);
        return new String(plaintext, StandardCharsets.UTF_8);
    }

    public static void main(String[] args)
            throws GeneralSecurityException {

        // Demo only: production retrieves keys via KMS/secret manager.
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256);
        SecretKey demoKey = generator.generateKey();

        // Context must match consistently between encryption and decryption.
        byte[] aad = "tenant-42|orders|O-100|email"
                .getBytes(StandardCharsets.UTF_8);

        String encrypted = encrypt(demoKey, "a@example.test", aad);
        String decrypted = decrypt(demoKey, encrypted, aad);

        System.out.println(
                "Round-trip OK: " + "a@example.test".equals(decrypted));
        // Never log email, ciphertext, or key material in production.
    }
}
```

**Scope of this example:**

- The frame stores only **version (1 byte), IV (12 bytes), ciphertext, and tag**, Base64-encoded. Real systems must also store **key ID**, schema version, and AAD rules to locate the right decryption key.
- The AAD uses a fixed-delimiter string for illustration. If metadata comes from arbitrary inputs, use an **unambiguous canonical format** (such as length-prefixing or deterministic serialization) and source tenant/record identifiers from trusted origins.
- GCM requires a **unique IV per encryption under the same key**. Random 96-bit IVs fit demos and moderate volumes; very high-volume systems must enforce per-key invocation limits and nonce/key-rotation policies.
- Java `String` does not allow guaranteed erasure of sensitive data from memory. Where stricter secret-handling policies apply, design data types and memory lifecycles accordingly.
- `byte[]` arrays can be zeroed after use where feasible, though zeroing arrays still does not guarantee no copies remain in the heap, logs, or internal buffers.
- Java's GCM `Cipher` throws an authentication error on wrong key, IV, AAD, or tampered ciphertext. Never return detailed decryption failure reasons to external callers that leak internal info.
- The demo key is **not persisted** and vanishes when the program exits; this is strictly unsuitable for data persisted across runs.

### Why Bind AAD to Context?

Suppose an attacker with DB write access swaps order O-100's encrypted email into order O-200's email column. If AAD binds stable identifiers `tenant + dataset + recordId + fieldName`, decryption detects that the ciphertext does not belong to O-200, provided the application **computes AAD from trusted context**.

AAD is **not encrypted**, so never place confidential data into AAD or accompanying metadata without valid justification. If an ID field changes during normalization or migration, plan a versioning and re-encryption strategy.

## 9. Testing Encryption: Success, Wrong Key, Wrong AAD, and Tampered Data

Security tests for encryption must verify both accurate round-trips and **rejection** of invalid inputs.

JUnit 5 example assuming `AesGcmFieldCrypto` is in the same package:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.util.Base64;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import org.junit.jupiter.api.Test;

class AesGcmFieldCryptoTest {
    static SecretKey newKey() throws GeneralSecurityException {
        KeyGenerator kg = KeyGenerator.getInstance("AES");
        kg.init(256);
        return kg.generateKey();
    }

    static byte[] aad(String context) {
        return context.getBytes(StandardCharsets.UTF_8);
    }

    @Test
    void decryptsWithCorrectKeyAndContext() throws Exception {
        SecretKey key = newKey();
        byte[] context = aad("tenant-42|orders|O-100|email");

        String encrypted = AesGcmFieldCrypto.encrypt(
                key, "a@example.test", context);

        assertEquals("a@example.test",
                AesGcmFieldCrypto.decrypt(key, encrypted, context));
    }

    @Test
    void rejectsWrongContextAndWrongKey() throws Exception {
        SecretKey key = newKey();
        String encrypted = AesGcmFieldCrypto.encrypt(
                key, "a@example.test", aad("record-A"));

        assertThrows(GeneralSecurityException.class,
                () -> AesGcmFieldCrypto.decrypt(
                        key, encrypted, aad("record-B")));

        SecretKey anotherKey = newKey();
        assertThrows(GeneralSecurityException.class,
                () -> AesGcmFieldCrypto.decrypt(
                        anotherKey, encrypted, aad("record-A")));
    }

    @Test
    void detectsTamperedCiphertext() throws Exception {
        SecretKey key = newKey();
        byte[] context = aad("record-A");
        byte[] frame = Base64.getDecoder().decode(
                AesGcmFieldCrypto.encrypt(
                        key, "a@example.test", context));

        // Flip last byte belonging to ciphertext/tag without changing IV.
        frame[frame.length - 1] ^= 0x01;
        String modified = Base64.getEncoder().encodeToString(frame);

        assertThrows(GeneralSecurityException.class,
                () -> AesGcmFieldCrypto.decrypt(key, modified, context));
    }
}
```

These tests verify the semantics of the demo crypto class, **not** production key management, TLS, transport, or backup recovery.

Add integration tests for:

- Reading records encrypted before/after application restarts using the proper key ID and key.
- Key rotation workflows where old records remain decryptable during transition windows.
- Preventing cross-tenant/cross-field ciphertext substitution.
- Ensuring plaintext never leaks into logs, DLQs, or error messages when decryption fails.
- Ensuring services fail closed or follow explicit error policies when KMS is unreachable, never returning plaintext or skipping verification.
- Ensuring malformed encodings and tampered ciphertexts do not trigger mass crashes or infinite retries.

## 10. Key Management: The Decisive Factor in Data Protection

Strong encryption offers little protection if the key leaks. In real systems, key management is often at least as critical as the cipher itself.

**Core principles:**

1. **Never hardcode keys** in source code, Git-committed configs, container images, docs, or shared test fixtures.
2. **Scope permissions by role:** ingest services may only need encrypt permissions; analytics workers may not need to decrypt PII; notification services decrypt only needed fields.
3. **Distinguish key from key ID:** key ID is metadata; secret keys must never be written into output records.
4. **Use KMS/HSM or proper key management:** provision, scope usage rights, audit, rotate, and govern key lifecycle states.
5. **Plan rotation and revocation:** when keys expire or compromise is suspected, track which data uses which key and how transitional decryption works.
6. **Maintain recovery plans:** losing all copies of a decryption key can render ciphertext **permanently unrecoverable**.
7. **Minimize key residency in memory:** use short-lived caches with proper permissions if performance demands it; avoid copying keys across services.
8. **Isolate environments:** never share production keys or permissions with development and test environments.

### Envelope Encryption

A common pattern for large volumes of records is **envelope encryption**:

- **DEK (data encryption key):** key used to encrypt the actual data.
- **KEK (key encryption key):** key used to protect or wrap DEKs, usually managed by KMS.
- Store ciphertext alongside the **wrapped DEK**, key ID, and required metadata. Never store plaintext DEKs next to ciphertext.
- When an authorized worker must decrypt, it calls KMS to unwrap the DEK or uses an equivalent controlled mechanism. Plaintext data and DEKs must have clear lifecycles.

```mermaid
flowchart TD
    P[Authorized plaintext] --> E[AES-GCM with DEK]
    KMS[KMS managing KEK] -->|Provision / wrap DEK| E
    E --> C[(Ciphertext + wrapped DEK + key ID + metadata)]
    C --> R[Authorized worker]
    R -->|Request DEK unwrap| KMS
    R --> D[Decrypt and process within scope]
```

This diagram is conceptual; exact APIs and DEK provisioning flows depend on the KMS provider. The goal is avoiding storing a single plaintext decryption key everywhere ciphertext resides.

### Rotation: Changing a Key Does Not Automatically Re-Encrypt Old Data

| Action | What Changes? | What to Watch For |
| --- | --- | --- |
| Create new key version | Subsequent encryptions can use the new key. | Old records may still use the old key. |
| Rewrap DEK | DEKs are re-wrapped under the new KEK when supported. | Avoids re-encrypting the entire payload. |
| Re-encrypt data | Decrypts and re-encrypts ciphertext under a new DEK/key. | I/O/CPU intensive; requires checkpoint, mid-run failure, and consistency controls. |
| Revoke/disable old key | Restricts use of the old key. | Can make old backups/records undecryptable. |

Stored data must therefore include key/format metadata sufficient to pick the right decryption version. Before disabling old keys, verify all data copies and valid recovery plans.

## 11. How Does Encryption Affect Joins, Group-Bys, and Aggregations?

**Field encryption changes how data can be operated on.** Randomized AES-GCM produces different ciphertexts for the same plaintext across encryptions:

```text
customerId = C-123  --encrypt-->  ciphertext A
customerId = C-123  --encrypt-->  ciphertext B

ciphertext A != ciphertext B  (expected with different IVs)
```

Joining on ciphertext will **fail to match** two rows sharing `customerId`. Nor can `amount` be summed directly over AES-GCM ciphertext using ordinary addition.

### Designing Pipelines Around Decryption Boundaries

```mermaid
flowchart LR
    S[(Encrypted source)] --> R[Authorized reader]
    R --> D[Decrypt needed fields]
    D --> V[Normalize and validate]
    V --> J[Join / GroupBy / Aggregate]
    J --> M[Minimize or anonymize output]
    M --> E[Encrypt sensitive fields on write]
    E --> T[(Protected storage)]
```

Not every worker needs every key. A revenue reporting pipeline only needs `amount`, `productCategory`, and a stable pseudonymized ID; it never needs to decrypt customer emails.

| Operation | Conditions for Safety and Correctness | Risk if Misused |
| --- | --- | --- |
| **Normalize/validate** | Identify which fields need plaintext; decrypt only within authorized scope. | Checking length/format on ciphertext instead of plaintext yields wrong results. |
| **Filter** | Filter on non-sensitive metadata or controlled decrypted fields. | Filtering on randomized ciphertext has no business meaning. |
| **Join** | Use normalized keys inside a trusted zone or tokens designed for equality lookup. | Joining on randomized AES-GCM ciphertext misses matching pairs. |
| **Group-by** | Use grouping keys with stable semantics; reduce linkability when unneeded. | Stable tokens can still reveal frequency and cross-record linkage. |
| **Aggregate** | Compute over authorized numeric/business values; emit verified totals. | Standard encryption does not preserve addition or ordering comparisons. |
| **Sort/top-K** | Sort on plaintext/computed values inside authorized workers. | Sorting ciphertext does not preserve original value ordering. |
| **Deduplicate** | Design IDs/idempotency keys per contract, independent of random IVs. | Different ciphertexts for identical values break byte-level dedup. |

Specialized cryptographic techniques exist (e.g., encrypted computation), but they carry performance, complexity, and security-model trade-offs and are not default solutions for the Java Stream API.

### Stable Tokens Have Trade-Offs Too

A token used for joins without decryption reduces plaintext exposure across services. Yet if a token stays stable per user, an observer can still infer **repeated appearances of the same entity**, transaction frequency, or cross-table relationships.

If tokens are derived from sensitive data, analyze dictionary-guessing risks, manage secrets, apply domain separation by purpose/tenant, and plan token rotation. Never treat plain hashes of emails or phone numbers as strong anonymization merely because the raw text is hidden.

## 12. Batch, Streaming, and Distributed Systems: Protecting Intermediate Copies

### Batch Pipelines

A batch flow typically follows `raw → staging → transform → output → archive`. Each step can leave copies on disk.

- Use TLS connections for networked sources and sinks.
- Protect staging directories, volumes, and sort/spill storage when holding sensitive data.
- Limit raw retention after completion per retention policy.
- Apply source-matching encryption and permissions to error outputs and quarantined data.
- Protect backups and snapshots, and test **restoration together with required keys**.
- Never log whole PII-bearing rows when logging exceptions inside `forEach`/`Stream` loops.

### Streaming Pipelines

In streaming, data can persist longer than expected in message brokers, state stores, checkpoints, and replay logs.

- Producer/consumer connections to brokers require TLS and appropriate authentication.
- **TLS to Kafka does not automatically encrypt data on broker disks**; inspect broker storage encryption, log segments, backups, and retention.
- Flink checkpoints, Spark state stores/checkpoints, and snapshots must be treated as **stored data**.
- Retain keyed state long enough for watermarks and allowed lateness, avoiding unbounded retention that amplifies risk.
- Late events, retries, or dead-letter queues create extra sensitive copies; enforce matching access rights and deletion lifecycles.

### Distributed Processing

Data moving through workers, shuffles, caches, or intermediate storage spans multiple nodes:

- Check inter-node networking and data-transfer connectors.
- Ensure workers hold decryption rights only for fields they must process.
- Configure permissions on checkpoint storage, object storage, and metadata stores.
- Define how keys are provisioned/restored when workers restart or scale to new nodes.
- If keys become unavailable during recovery, pipelines must fail safely rather than skipping decryption or emitting corrupted data to preserve throughput.
- When keys/credentials change, test active workers, restarting workers, and checkpoint-restored jobs.

**Encryption does not replace lineage.** Knowing which source produced a record, which transformations ran, and where it landed remains necessary; lineage should record required IDs and metadata without copying sensitive plaintext into audit logs.

## 13. Preventing Sensitive Leaks Through Logs, Metrics, and Error Messages

A common mistake is encrypting the database while dumping plaintext into logs:

```java
// Avoid: may contain email, address, and private data.
logger.error("Failed row: " + customerRow, exception);
```

A safer approach logs **diagnostic metadata** and controlled error codes:

```java
// Example assumes configured logger and loggable runId/recordId.
logger.error(
        "Validation failed: runId={}, recordId={}, errorCode={}",
        runId, recordId, "INVALID_CUSTOMER_EMAIL");
```

These snippets are excerpts, not standalone programs. `recordId` may still be sensitive or linkable to individuals, so follow organizational logging policies. When logs must store IDs, prefer an appropriate internal ID and exclude login tokens, keys, raw HTTP headers, or sensitive field values from error messages.

Also check:

- Does `toString()` on records/domain objects leak PII?
- Do database driver exceptions print SQL bind parameter values?
- Does distributed tracing attach request bodies, query strings, or credentials to spans?
- Are DLQs holding full raw events exposed in less-protected environments?
- Do sample CSV files and test reports use real customer data?
- Do metrics using email/customerId labels leak info or explode cardinality?

Keep the rule: **secrets do not belong in logs, tokens do not belong in URL query strings, and sensitive data must not enter public error messages**.

## 14. Performance and Practical Trade-Offs

Encryption carries compute, metadata, and operational overhead. Never skip encryption merely because performance has not been measured yet.

| Cost or Limitation | Symptom | Design Approach |
| --- | --- | --- |
| TLS handshake | Extra round-trips on new connections. | Use connection pools and proper connection reuse. |
| Per-record AES-GCM | Higher CPU, IV/tag overhead, and allocations. | Measure throughput, batch/buffer sensibly, guarantee unique nonces. |
| Per-item KMS calls | Network latency and KMS quota pressure. | Use envelope encryption and scoped short-lived key caching per KMS guidance. |
| Field-level encryption | Cannot join/sort directly on plaintext. | Move decryption to authorized boundaries, minimize fields, or tokenize per design. |
| Querying encrypted data | Poor or meaningless index/search/filter behavior. | Clarify query needs before selecting the encryption layer. |
| Rotating old data | Re-encryption consumes I/O and risks disruption. | Use key versions, phased migration, and per-batch reconciliation. |
| Backup/recovery | Needs both ciphertext and usable keys. | Test backup restores in controlled environments and verify recovery rights. |

The AES-GCM example uses a **12-byte IV** and **16-byte authentication tag**; the frame in Section 8 adds a 1-byte version before Base64 expansion. Across hundreds of millions of tiny records, metadata overhead is significant and must be factored into storage sizing.

**Do not look solely at throughput.** A faster pipeline that cannot restore data during KMS outages or skips tag verification trades away correctness and safety. Benchmarks should cover key retrieval latency, encrypt/decrypt time, retries, CPU, memory, and recovery behavior.

### Encrypt Before or After Compression?

For large data requiring compression, **already-encrypted data rarely compresses well** because it appears nearly random. Compressing plaintext before encryption shrinks size, but you must evaluate information-leakage risks via **ciphertext length** if an attacker can influence part of the plaintext and observe output size. Never mix secrets and attacker-controlled inputs into compression and assume no side channel exists.

## 15. End-to-End Testing: Encryption Must Coexist with Pipeline Correctness

A test checklist should cover every layer:

| Layer | Test Cases | Expected Result |
| --- | --- | --- |
| **Transport** | Valid endpoint, wrong CA/hostname, expired certificate. | Connects only to verified endpoints; no TLS-bypass paths. |
| **Field encryption** | Valid round-trip, wrong AAD/key, modified ciphertext. | Accurate recovery when valid; decryption fails on invalid authentication. |
| **Data processing** | Joins, group-bys, aggregates across encrypted and plaintext fields. | Matches defined baseline semantics; no accidental joins on random ciphertext. |
| **Authorization** | Worker lacks permission to fetch/unwrap key. | Operation denied; never returns plaintext. |
| **Checkpoint/restart** | Stop mid-batch/stream and recover. | Old key versions still decrypt; no lost/duplicated data relative to source–sink guarantees. |
| **Key rotation** | Encrypt new data with new key while reading old data. | Decrypts cleanly via key ID metadata; no unauthorized key downgrades. |
| **Backup restore** | Restore from encrypted backup with proper permissions and keys. | Data recovers accurately; fails safely when keys are absent. |
| **Observability** | Inject read, parse, decrypt, and sink write failures. | Logs keep error codes and required IDs; zero leaked plaintext, tokens, or keys. |
| **Load/latency** | Large batches, concurrent requests, and slow KMS. | Meets SLA via timeouts, backpressure, and bounded retries. |

**How to verify correctness:** on authorized sample data, run the same normalization, filtering, join, and aggregation rules under two semantically identical configurations: a small reference baseline and an encrypted/decrypted pipeline. Compare record counts, monetary sums, unmatched keys, window outputs, and rejected records. If results diverge, never dismiss it as "crypto overhead"—inspect decryption boundaries, AADs, tokens, nulls, and grouping rules.

With real data, never create plaintext copies "for easy testing" outside approved environments. Synthetic or properly de-identified datasets cover most test cases with far lower risk.

## 16. Applied Scenarios

**Scenario A.** A pipeline uses HTTPS from browser to API gateway, then sends customer data from gateway to workers over internal HTTP. Can we conclude data is encrypted end-to-end?

**Answer:** No. HTTPS protects only the hop using TLS. The gateway → worker leg must be evaluated and protected according to your threat model and system connection policy.

**Scenario B.** A customer table has TDE enabled. An application account with `SELECT` privileges has its password leaked. Does TDE stop that account from reading emails?

**Answer:** Typically no. TDE mainly protects at the storage layer; the database decrypts for valid queries. You need least privilege, anomaly detection, secret management, and potentially application-level encryption depending on scope.

**Scenario C.** Two records with `customerId = C-100` are encrypted independently via AES-GCM with different IVs. The program compares ciphertexts to join them and finds no match. Is this a crypto library bug?

**Answer:** No. Randomized ciphertext does not preserve plaintext equality. Design explicit join keys, tokens, or authorized decryption boundaries instead of comparing ciphertext bytes.

**Scenario D.** A worker restarts and generates a new random AES key. Yesterday's records fail to decrypt. How do we fix this?

**Answer:** Never generate ad-hoc ephemeral keys for persisted data. Use key IDs, durable key management, and backup/rotation/restore procedures. If the old key is permanently lost, the ciphertext may be unrecoverable.

**Scenario E.** A pipeline writes full failed events to an unencrypted DLQ while the main table is encrypted. Is the data fully protected?

**Answer:** No. The DLQ is a stored copy potentially holding the exact same sensitive data. Apply matching access permissions, encryption, and retention, and restrict retained fields to what reprocessing truly needs.

**Scenario F.** A service uses mTLS and therefore skips checking tenant permissions when reading data. Is this reasonable?

**Answer:** No. mTLS authenticates the connection identity; business-layer authorization must still verify accounts, tenants, datasets, and permitted actions.

## 17. Checklist for Encryption in DATA_PROCESSING

- Have data categories, assets, authorized readers, trust boundaries, and storage requirements been documented?
- Do all connections carrying sensitive data use TLS with certificate, hostname, and service-identity verification per policy?
- Is any hop decrypted at a proxy and forwarded over an unprotected connection?
- Are databases, object storage, backups, staging, temp/spill files, and checkpoints appropriately protected?
- For application-encrypted fields, is the impact on normalization, filtering, joins, group-bys, sorting, and aggregation explicitly addressed?
- Are trusted crypto libraries, proper AES-GCM/AEAD, unique IVs, and tag verification enforced?
- Are key IDs/format versions, AADs, and DEK/KEK generation and management defined and tested?
- Do workers run with least privilege, secret manager/KMS/HSM integration, and rotate/revoke/restore procedures?
- Do logs, traces, metrics, DLQs, error files, and test fixtures avoid leaking plaintext, keys, and tokens?
- When KMS or TLS fails, does the pipeline stop safely, avoid infinite retries, and keep checkpoints/reconciliation accurate?
- Have wrong-key/AAD decryption, ciphertext tampering, certificate failures, restarts, backup restores, and key rotations been tested?
- Have encryption/decryption cost, TLS connection overhead, decryption rights, and KMS latency been measured against real SLAs?

**Remember:** **TLS** protects transport channels between components; **encryption at rest** protects copies on disk, in databases, in object storage, and in backups within configured scope; **field-level encryption** reduces exposure when the application is designed around it. Effective protection relies on **identity, authorization, key management, controlled decryption boundaries, and the lifecycle of every copy**. In DATA_PROCESSING, build these choices into pipeline design from day one, preserve processing correctness, and prove them through tests and operational evidence.
