# Protecting Data in Transit and at Rest

## 1. Why Dataflows Need Protection in Both States

In **Dataflow Programming**, data moves across sources, operators, network exchanges, brokers, state backends, and sinks. A distributed pipeline may transmit records across multiple processes/hosts while persisting data in buffers, state, checkpoints, databases, object storage, and logs.

Two critical protection states:

- **Data in transit:** data moving over a network or across a communication boundary.
- **Data at rest:** data written to storage, databases, state backends, checkpoints, backups, or logs.

Encrypting a client-to-broker connection leaves other pipeline hops exposed. Encrypting database disks does not automatically protect checkpoints, object storage, logs, or exports. You must examine the entire data path and lifecycle.

```mermaid
flowchart LR
    S["Source"] -->|"TLS"| B["Broker"]
    B -->|"TLS / mTLS"| P["Processing workers"]
    P -->|"TLS"| K["Keyed state / checkpoint"]
    P -->|"TLS"| D["Database / object store"]
    B -. "encrypted storage" .-> BS["Broker disk"]
    K -. "encrypted storage" .-> KS["Checkpoint storage"]
    D -. "encrypted storage" .-> DS["Persistent data"]
```

Security aims to preserve confidentiality, integrity, and source/destination authenticity while limiting who can read, modify, restore, or delete data.

## 2. Threat Model for a Dataflow Pipeline

Before selecting technologies, identify the assets to protect and their corresponding risks.

| Asset | Common threats | Primary controls |
| --- | --- | --- |
| Records in transit | Eavesdropping, tampering, endpoint spoofing. | TLS, certificate validation, mTLS where appropriate. |
| Broker messages | Unauthorized clients reading/writing topics. | TLS, SASL/mTLS, ACLs, and network policies. |
| Operator state | Unauthorized state reads or snapshot tampering. | Encryption at rest, access control, integrity. |
| Checkpoints/savepoints | Data exposure, invalid restore, or replacement. | Storage encryption, IAM, integrity, and retention. |
| Databases/object stores | Over-privileged access or media exposure. | Encryption at rest, least privilege, auditing. |
| Secrets/credentials | Password, token, or private key leakage. | Secret manager, rotation, workload identity. |
| Logs/traces/DLQ | Sensitive payloads written unintentionally. | Data minimization, masking, access control. |
| Backups/replicas | Stale copies lingering past retention. | Backup encryption, lifecycle, and deletion policies. |

### 2.1. Identifying Trust Boundaries

A trust boundary appears whenever data crosses:

- Another process or host.
- Another cluster or network zone.
- Another organization, vendor, or cloud account.
- A broker, database, or API operated by another team.
- A storage account, backup system, or observability platform.

Each boundary requires defining authentication, access permissions, encryption, auditing, and secret management.

### 2.2. Encryption Does Not Replace Authorization

TLS secures the channel and authenticates endpoints per configuration. It does not decide which topics a client may read, which keys it may update, or which tenants it may access. Pair authentication with authorization/ACLs.

### 2.3. Encryption Does Not Protect a Compromised Application

If a process has permission to decrypt data and an attacker compromises that process or credential, data can be read in plaintext. Layer least privilege, isolation, auditing, secret protection, and restrictions on what data each operator can access.

## 3. Data Classification Before Selecting Controls

Not every field needs the same level of protection. Classification determines which fields may be transmitted, stored, logged, or retained.

| Data tier | Examples | Handling guidance |
| --- | --- | --- |
| Public | Public, non-sensitive data. | Protect integrity and availability as required. |
| Internal | Operational metadata, non-secret configuration. | Restrict to internal access. |
| Confidential | Customer data, transactions, business data. | TLS, encryption at rest, least privilege. |
| Restricted/secret | Passwords, private keys, tokens, sensitive identifiers. | Never log; manage via secret/key service; enforce strict access controls. |

### 3.1. Data Minimization

Send only required fields into the stream. If an operator only needs an account token and amount, do not forward full customer profiles across every node.

Minimizing data helps:

- Shrink impact if a topic, log, or checkpoint is exposed.
- Reduce encryption, network, and storage overhead.
- Reduce the number of systems needing access to sensitive data.
- Lower the risk of accidentally logging payloads in exceptions or traces.

### 3.2. Schema-Level Classification

Attach classification labels in schemas or data catalogs, such as `public`, `confidential`, and `restricted`. Operators and sinks can use that metadata to apply masking, encryption, or storage policies.

### 3.3. Do Not Assume Metadata Is Always Harmless

Event IDs, customer keys, source paths, offsets, and trace attributes can reveal relationships or business activity. Assess identifiability and linkability of metadata before sending it to logs or metrics.

## 4. TLS for Protecting Data in Transit

**Transport Layer Security (TLS)** provides encryption, integrity, and server authentication via certificates. TLS 1.3 is preferred when endpoints support it; TLS 1.2 may be needed for compatibility and must use secure cipher suites per current policy.

TLS provides:

- Encryption of payloads and metadata in transit.
- Detection of tampering on the wire.
- Server authentication based on certificate chains and hostnames.
- Mitigation against network eavesdropping and endpoint spoofing.

### 4.1. TLS Is More Than Enabling Encryption

A secure TLS configuration requires:

1. Appropriate trust anchors and valid certificate chains.
2. Server hostname/SAN verification.
3. Supported, non-deprecated protocols and cipher suites.
4. Bounded certificate lifetimes and a rotation workflow.
5. Protected private keys.
6. No silent fallback to plaintext.

### 4.2. Certificate Validation

Clients must verify that server certificates are signed by a trusted CA and that server identity matches the expected hostname. Trusting all certificates or disabling hostname verification defeats endpoint authentication.

Never deploy a trust-all `TrustManager` in production, even "just for debugging." If a test environment uses a private CA, install the test CA into a dedicated truststore.

### 4.3. TLS Termination

TLS may terminate at a load balancer, ingress, or proxy. If traffic continues in plaintext from the proxy to backend services, that internal hop remains a trust boundary to evaluate.

For sensitive data or untrusted network zones, consider end-to-end TLS/mTLS across hops rather than encrypting only from client to the first termination point.

## 5. Mutual TLS and Workload Identity

In standard TLS, the client authenticates the server. **Mutual TLS (mTLS)** requires both client and server to present certificates for bidirectional authentication.

mTLS fits well when:

- Workers call internal brokers, databases, or APIs.
- Service-to-service communication requires workload identity.
- Clusters host multiple tenants or application teams.
- Relying solely on IP allowlists or shared passwords is undesirable.

### 5.1. Server Identity and Client Identity

- The server certificate proves the identity of the endpoint the client connects to.
- The client certificate proves the workload's identity to the server.
- Authorization must still map certificate identity, subject, or SAN to roles/ACLs.

A valid certificate does not mean a client may read every stream. The server must check identity and enforce the corresponding policy.

### 5.2. Certificate Lifecycle

Manage:

- Automated or internal-CA certificate issuance.
- Short lifetimes suited to rotation capabilities.
- Renewal prior to expiration.
- Revocation of compromised certificates.
- Monitoring expiry and handshake errors.
- Rolling out trust bundles during CA changes.

Rotation needs an overlap window so clients and servers transition without disrupting the pipeline.

### 5.3. Workload Identity

When the platform supports workload identity or short-lived credentials, prefer automatic identity issuance per workload over baking long-lived private keys or passwords into images or source code.

## 6. Securing Each Network Hop in a Pipeline

A distributed pipeline may traverse many distinct connections:

| Hop | Controls to verify |
| --- | --- |
| Producer -> broker | TLS, client authentication, topic ACLs. |
| Broker replica/inter-broker | Internal TLS, broker identity, replication authorization. |
| Broker -> consumer | TLS, consumer identity, group/topic ACLs. |
| Worker -> worker/network shuffle | Encryption/authentication per runtime capability and network zone. |
| Worker -> database | TLS, hostname validation, database roles. |
| Worker -> object storage | HTTPS/TLS, workload identity, bucket policies. |
| Control plane -> worker | TLS/mTLS, RPC authorization, and secret protection. |
| Worker -> observability backend | TLS, tenant isolation, and field filtering. |

### 6.1. Broker Security

For Kafka or similar brokers, combine:

- TLS to secure network transport.
- SASL or mTLS to authenticate clients.
- ACLs to restrict topics, consumer groups, and operations.
- Network policies/firewalls to reduce exposed surface.
- Encryption at rest for log segments, indices, and replica storage.

Enabling `SASL_SSL` alone does not replace ACLs. Check producer, consumer, and administrative client permissions alike.

### 6.2. Database Connections

Database clients must verify certificates/hostnames and use per-workload accounts. Avoid sharing an admin account across all operators. When drivers support it, require TLS and reject unencrypted connections.

### 6.3. Object Storage

Use HTTPS endpoints, role/workload identities, and bucket/container policies scoped by prefix. If checkpoints and business outputs share a storage account, separate permissions and prefixes so workers cannot read arbitrary data merely because they hold checkpoint write access.

### 6.4. Shuffle and Internal RPC

Never assume the internal network is inherently trusted. When the runtime supports encrypted shuffle/RPC, configure it per cluster security model. Otherwise, place workloads in appropriate network isolation and evaluate the risk at that boundary.

## 7. Configuring TLS for a Java Client

Java 17 can construct an `SSLContext` from a dedicated truststore and pass it to `HttpClient`. HTTPS `HttpClient` validates server identity using endpoint identification by default; never disable hostname verification.

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;
import javax.net.ssl.KeyManagerFactory;
import java.net.http.HttpClient;

public final class TlsClientFactory {
    public static HttpClient create() throws Exception {
        char[] password =
                System.getenv("TRUSTSTORE_PASSWORD").toCharArray();
        Path trustStorePath =
                Path.of(System.getenv("TRUSTSTORE_PATH"));

        KeyStore trustStore = KeyStore.getInstance("PKCS12");
        try {
            try (InputStream input =
                         Files.newInputStream(trustStorePath)) {
                trustStore.load(input, password);
            }
        } finally {
            Arrays.fill(password, '\0');
        }

        TrustManagerFactory trustManagers =
                TrustManagerFactory.getInstance(
                        TrustManagerFactory.getDefaultAlgorithm());
        trustManagers.init(trustStore);

        SSLContext sslContext = SSLContext.getInstance("TLS");
        sslContext.init(
                null,
                trustManagers.getTrustManagers(),
                new SecureRandom());

        return HttpClient.newBuilder()
                .sslContext(sslContext)
                .build();
    }
}
```

### 7.1. Configuring mTLS

For mTLS, the client adds a `KeyManager` backed by a keystore holding the private key and client certificate:

```java
KeyStore clientKeyStore = KeyStore.getInstance("PKCS12");
try (InputStream input = Files.newInputStream(clientKeyStorePath)) {
    clientKeyStore.load(input, keyStorePassword);
}

KeyManagerFactory keyManagers =
        KeyManagerFactory.getInstance(
                KeyManagerFactory.getDefaultAlgorithm());
keyManagers.init(clientKeyStore, privateKeyPassword);

SSLContext sslContext = SSLContext.getInstance("TLS");
sslContext.init(
        keyManagers.getKeyManagers(),
        trustManagers.getTrustManagers(),
        new SecureRandom());
```

This adds client identity to the `SSLContext` from the previous example. The server must still require and validate the client certificate; a client certificate alone does not grant application-layer permissions.

### 7.2. Managing Passwords and Files

`TRUSTSTORE_PASSWORD`, `keyStorePassword`, and `privateKeyPassword` are secrets. Obtain them from a secret manager or platform secret injection mechanism. Never commit them to repositories, Docker images, logs, or command lines visible in process listings.

Truststore/keystore paths are not secrets, yet files containing private keys must have restricted read permissions and a clear rotation lifecycle.

## 8. Encryption at Rest

Encryption at rest protects data if storage media, snapshots, or backups are accessed outside authorized channels. Common layers:

- Disk/volume encryption.
- Database transparent data encryption (TDE).
- Object storage server-side encryption.
- Backup encryption.
- Application-level/field-level encryption.

### 8.1. Storage-Level Encryption

The storage service or platform encrypts blocks/objects before writing to media. This is straightforward to deploy broadly and usually requires minimal application changes.

It protects against stolen disks, leaked snapshots, or direct storage media access. However, applications authorized to read objects/databases still receive plaintext via the API.

### 8.2. Database Encryption

TDE can encrypt data files, log files, and backups depending on the database. Verify exact engine coverage: exports, logical dumps, query results, replicas, or temporary files may require separate controls.

### 8.3. Object Storage Encryption

Choose server-side encryption with provider-managed or customer-managed keys per requirements. Verify policies apply to new objects, multipart uploads, replicas, versions, and backups.

### 8.4. Application-Level Encryption

Encrypting fields before sending to storage limits plaintext visibility by storage operators or roles with broad object access. In return, the application must manage keys, nonces, schemas, query constraints, and rotation.

Not every field should be encrypted at the application layer. Encrypting fields used for joins or filters complicates queries and requires dedicated tokenization or blind-index designs if truly needed.

## 9. Protecting State, Checkpoints, and Savepoints

In dataflow engines, state and checkpoints can contain sensitive data identical to source payloads:

- Keyed state and operator state.
- Source offsets and metadata.
- Window accumulators.
- Pending async requests/results.
- Network/in-flight buffers in certain checkpoint modes.
- Savepoints used for upgrades/migrations.

### 9.1. Checkpoint Storage

When checkpoints are written to object storage or distributed filesystems, enforce:

- TLS for storage connections.
- Encryption at rest for objects/volumes.
- IAM scoped strictly to required jobs/workers.
- Dedicated prefixes/buckets per environment or job.
- Retention and lifecycle policies.
- Auditing on access and restores.

### 9.2. Savepoints Typically Have Longer Lifetimes

Savepoints may be kept for rollbacks or upgrades, so they often outlive active streaming data. Classify them, assign retention, control exports, and restrict who can trigger restores.

### 9.3. State Backends

State backends may use local disk, embedded databases, or remote storage. Inspect local files, incremental state files, compaction outputs, temporary spill, and snapshots. Object storage encryption does not protect local spill sitting on an unencrypted volume.

### 9.4. Restore Is Also a Trust Boundary

Restoring from an untrusted checkpoint/savepoint can inject forged data or malicious state into a job. Restore only from controlled locations, verify write permissions, audit snapshot creators, and protect manifest/object integrity.

## 10. Envelope Encryption and Key Management

A widely used model is **envelope encryption**:

1. Generate a Data Encryption Key (DEK) to encrypt the data.
2. Use a Key Encryption Key (KEK) inside a KMS/HSM to encrypt the DEK.
3. Store ciphertext, nonce/tag, and the encrypted DEK together with key version metadata.
4. When reading, an authorized workload asks the KMS to unwrap the DEK and decrypts the data.

```mermaid
flowchart TB
    P["Plaintext"] --> E["AEAD encrypt with DEK"]
    K["KMS / HSM KEK"] --> W["Wrap DEK"]
    E --> C["Ciphertext + nonce + tag"]
    W --> D["Encrypted DEK"]
    C --> S["Stored object / record"]
    D --> S
    S --> R["Authorized reader"]
    R --> U["KMS unwrap DEK"]
    U --> X["AEAD decrypt"]
    X --> O["Plaintext"]
```

### 10.1. Why Separate DEK and KEK?

A DEK can scope to a single object, record, or data partition. The KEK inside KMS protects the DEK and enables centralized rotation/revocation without re-encrypting every payload in all scenarios.

### 10.2. Never Store Plaintext Keys Beside Ciphertext

If an attacker obtains both ciphertext and plaintext DEK, encryption offers zero protection. Store only the encrypted DEK and required metadata; unwrap permissions must be enforced by KMS.

### 10.3. KMS and HSM

KMS provides key management APIs, policies, audits, and rotation. HSMs hold key material inside dedicated hardware. Choose according to threat model, compliance, latency, availability, and cost.

### 10.4. Separation of Duties

Separate permissions for:

- Creating/rotating keys.
- Encrypting/decrypting or wrapping/unwrapping.
- Administering KMS policies.
- Reading storage.
- Restoring checkpoints.

Never allow a single service account to both administer keys and hold broad access across all data and backups.

## 11. Encrypting Application Data with AES-GCM

When application-level encryption is needed, use authenticated encryption such as AES-GCM. GCM provides confidentiality and an authentication tag to detect tampering of ciphertext or AAD.

Principles:

- Use random keys with adequate entropy, typically AES-128 or AES-256 per policy.
- Use a 96-bit nonce for GCM as the standard configuration.
- Never reuse the same nonce with the same key.
- Use a 128-bit authentication tag whenever possible.
- Use AAD to authenticate unencrypted metadata such as tenant ID, record ID, or schema version.
- Never invent custom cryptographic algorithms.

### 11.1. Java 17: AES-GCM Encrypt and Decrypt

```java
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class AesGcmRecordCrypto {
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;
    private static final SecureRandom RANDOM = new SecureRandom();

    record EncryptedRecord(byte[] nonce, byte[] ciphertext) {
        EncryptedRecord {
            nonce = nonce.clone();
            ciphertext = ciphertext.clone();
        }

        @Override
        public byte[] nonce() {
            return nonce.clone();
        }

        @Override
        public byte[] ciphertext() {
            return ciphertext.clone();
        }
    }

    static EncryptedRecord encrypt(
            SecretKey dataKey,
            byte[] plaintext,
            byte[] associatedData) throws Exception {
        byte[] nonce = new byte[NONCE_BYTES];
        RANDOM.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
                Cipher.ENCRYPT_MODE,
                dataKey,
                new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(associatedData);

        byte[] ciphertext = cipher.doFinal(plaintext);
        return new EncryptedRecord(nonce, ciphertext);
    }

    static byte[] decrypt(
            SecretKey dataKey,
            EncryptedRecord encrypted,
            byte[] associatedData) throws Exception {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
                Cipher.DECRYPT_MODE,
                dataKey,
                new GCMParameterSpec(TAG_BITS, encrypted.nonce()));
        cipher.updateAAD(associatedData);
        return cipher.doFinal(encrypted.ciphertext());
    }

    public static void main(String[] args) throws Exception {
        // Demo only: production keys must come from a KMS/HSM.
        javax.crypto.KeyGenerator generator =
                javax.crypto.KeyGenerator.getInstance("AES");
        generator.init(256);
        SecretKey key = generator.generateKey();

        byte[] aad = "tenant-7|record-42|schema-v3"
                .getBytes(java.nio.charset.StandardCharsets.UTF_8);
        byte[] plaintext = "sensitive-event"
                .getBytes(java.nio.charset.StandardCharsets.UTF_8);

        EncryptedRecord encrypted = encrypt(key, plaintext, aad);
        byte[] restored = decrypt(key, encrypted, aad);

        if (!Arrays.equals(plaintext, restored)) {
            throw new AssertionError("Decryption mismatch");
        }
        System.out.println("AES-GCM round trip passed");
    }
}
```

### 11.2. Storage Format

Storage must record at minimum:

- Algorithm/version.
- Key ID or key version.
- Nonce.
- Ciphertext with authentication tag.
- AAD fields or enough information to reconstruct AAD.
- Schema/encoding version.

Never store plaintext DEKs. `Cipher.doFinal` in GCM appends the authentication tag to the ciphertext under Java providers; writer and reader must agree on the storage layout.

### 11.3. Nonce Uniqueness

GCM nonces must be unique per key. Random 96-bit nonces suit moderate volumes, whereas high-volume systems must manage collision probabilities and rotate keys within algorithm/provider limits. Deterministic counters/nonce allocators can guarantee uniqueness provided no repeats occur across restarts/restores.

Never reuse a nonce simply because a record ID repeats. Retries must clearly choose between re-encrypting with a fresh nonce or reusing the previously produced ciphertext; never encrypt different plaintexts under the same key and nonce.

### 11.4. Authentication Failures

If the tag or AAD fails verification, decryption must fail. Never return partial plaintext or ignore tag errors. Treat it as an integrity/security failure, log minimal audit metadata, and avoid logging unnecessary ciphertext or secrets.

## 12. Key Rotation and Credential Rotation

Rotation spans two distinct categories:

- **Key rotation:** replacing KEKs/DEKs or key versions used to encrypt data.
- **Credential/certificate rotation:** replacing passwords, tokens, client certificates, or private keys used for authentication.

### 12.1. Rotating KEKs

With envelope encryption, encrypted DEKs can be rewrapped under a new KEK without decrypting and re-encrypting entire payloads, provided KMS supports it and policy permits.

### 12.2. Rotating DEKs

Changing DEKs may require re-encrypting payloads. Storage formats must embed key IDs/versions so readers know which key decrypts each object/record.

### 12.3. Rotation Is Not Immediate Revocation

While an old key remains authorized to decrypt, legacy data remains readable. When revocation is required, evaluate backups, replicas, snapshots, and workloads caching keys. Deleting keys too early can break legitimate recovery.

### 12.4. Zero-Downtime Rotation

A common workflow:

1. Issue the new key/certificate.
2. Allow readers to trust both old and new versions during transition.
3. Switch writers to the new version.
4. Verify new traffic no longer uses the old version.
5. Rewrap/re-encrypt data as required.
6. Revoke the old key/certificate per retention and recovery policy.

## 13. Access Control and Least Privilege

Encryption must pair with access control. Each component should hold only the minimum permissions required for its task.

| Component | Recommended permissions |
| --- | --- |
| Producer | Write only to required topics/streams. |
| Consumer | Read assigned topics and consumer groups. |
| Processing worker | Read inputs, write outputs, access job state/checkpoints. |
| Sink writer | Write to designated tables/buckets/prefixes. |
| KMS client | Encrypt/decrypt or wrap/unwrap designated keys. |
| Operator/administrator | Audited, time-bounded administrative permissions. |

### 13.1. Separating Service Accounts

Never share one credential across producers, consumers, sinks, and admin operators. Separating identities shrinks blast radius and improves auditability.

### 13.2. Tenant Isolation

In multi-tenant pipelines, enforce tenant boundaries across:

- Topics/streams or namespaces.
- Keys/partitions.
- State namespaces.
- Storage prefixes/tables.
- KMS keys or encryption contexts.
- Logs/traces and query access.

Filtering `tenantId` in application code alone is insufficient if storage roles can read the entire bucket.

### 13.3. Auditing

Record who:

- Read/wrote sensitive data.
- Created or rotated keys.
- Decrypted/unwrapped DEKs.
- Exported or restored checkpoints.
- Modified ACLs/policies.
- Deleted backups or altered retention.

Protect audit logs against unauthorized tampering/deletion and set appropriate retention.

## 14. Secrets and Credential Management

Secrets include passwords, API tokens, SASL secrets, database credentials, private keys, and KMS credentials.

Practices:

- Use a secret manager or workload identity.
- Inject secrets at runtime startup.
- Never hardcode in source, committed YAML, or container images.
- Never pass secrets via command-line arguments visible in process listings/logs.
- Never print environment variables to debug logs.
- Restrict secret read access by workload.
- Rotate and revoke upon suspected compromise.
- Prefer short-lived credentials where platforms support them.

### 14.1. Secrets in Checkpoints and Config Snapshots

Never serialize credentials into operator state or checkpoints. State should retain only references/identities; credentials are re-acquired from the secret manager when tasks start or recover.

### 14.2. Secrets in Exceptions and Support Bundles

HTTP clients, database drivers, or connectors can embed URLs, queries, or headers inside exceptions. Redact tokens, passwords, and sensitive values before logging or attaching to support bundles.

## 15. Protecting Logs, Traces, DLQs, and Temporary Data

Secondary systems are often overlooked in encryption designs:

- Application logs and audit logs.
- Distributed traces and span attributes.
- Dead-letter queues (DLQs).
- Retry topics and replay topics.
- Local spill files and temp directories.
- Heap dumps, thread dumps, and crash dumps.
- CSV/Parquet exports and notebook/debug snapshots.

### 15.1. Do Not Log Plaintext by Default

Logging event IDs, operator IDs, error classes, and reason codes usually suffices for operations. If payload samples are needed, mask sensitive fields and restrict access.

### 15.2. DLQs Are Still Production Data

Failed records typically hold full payloads and may outlive the primary stream. Apply encryption, ACLs, retention, and deletion policies matching the source data.

### 15.3. Temporary Files

Inspect spill directories, local RocksDB/state files, temp serialization files, and disk caches. If sensitive data hits local disk, volumes must be encrypted with restricted filesystem permissions.

### 15.4. Trace Attributes

Never put passwords, tokens, emails, or sensitive payloads into span attributes. Sampling is not a security control; unsampled or sampled traces alike remain subject to access and retention policies.

## 16. Retention, Deletion, and Backup Lifecycles

Encryption at rest does not replace retention. Keeping encrypted data forever still creates risk.

A lifecycle policy should cover:

1. Stream/topic retention.
2. State/checkpoint/savepoint retention.
3. Sink/database/object retention.
4. Log/trace/DLQ retention.
5. Backup/replica lifecycles.
6. Deletion requests and completion verification.
7. Key retention and key destruction.

### 16.1. Deleting Data in Distributed Systems

A record can exist across many copies: primary stores, replicas, backups, checkpoints, DLQs, logs, and exports. Deletion workflows must track each copy, expiry timing, and deletion proof.

### 16.2. Crypto-Shredding

Crypto-shredding deletes or disables the key needed to decrypt data. It works only if no plaintext copies, backup keys, or cached keys remain usable. It does not automatically remove metadata, ciphertext, or previously exported plaintext.

### 16.3. Backup Restores

Backups must be encrypted and restore permissions restricted. When restoring old backups, verify key availability, current policies, schema compatibility, and whether data was requested deleted since the backup timestamp.

## 17. Serialization and Schema Security

TLS protects data in transit, yet does not make payloads safe if parsers or deserializers mishandle untrusted inputs.

Required controls:

- Schema validation at ingress.
- Message/field size limits.
- Type and format allowlists.
- Avoiding unsafe native deserialization.
- Versioning and compatibility policies.
- Tenant/authorization checks prior to processing.
- Never trusting unverified producer-declared metadata.

### 17.1. Message Integrity

TLS protects messages over a single connection. When messages are persisted and forwarded across multiple systems, end-to-end message signatures or MACs may be needed depending on the threat model.

### 17.2. Replay Protection

TLS does not stop an authorized client from resending the same message. Use event IDs, business nonces, timestamps/expiry, and idempotency policies to detect replays at the application layer.

### 17.3. Schema Registry

Schema registries require TLS, authentication, and authorization. Registry metadata can reveal topic/table names or internal structures, so restrict read permissions.

## 18. Network Policies and Segmentation

Network segmentation limits lateral movement between components.

Example policies:

- Producers connect only to required broker listeners.
- Workers call only declared sources, sinks, KMS, and observability endpoints.
- Databases reject direct connections from arbitrary subnets.
- Admin endpoints reside in management networks.
- Checkpoint storage accepts connections only from authorized jobs/cluster identities.

Network segmentation does not replace TLS. A compromised workload inside a subnet can still sniff or spoof unprotected traffic.

### 18.1. Egress Control

Restricting outbound traffic prevents compromised workers from exfiltrating data to unexpected endpoints. Enforce destination allowlists, DNS policies, and egress auditing as required.

### 18.2. Private Endpoints

Private endpoints reduce public internet exposure, yet still require authentication, authorization, and TLS. A private network is not proof of server identity.

## 19. Monitoring Security Posture

Useful metrics and audit signals:

| Category | Signals |
| --- | --- |
| TLS | Handshake failures, certificate expiry, negotiated protocols/ciphers. |
| Authentication | Login failures, rejected client certificates, token expirations. |
| Authorization | ACL denials, access denials, unexpected role usage. |
| KMS | Encrypt/decrypt/unwrap counts, denied requests, latency, key versions. |
| Storage | Unencrypted object detection, public access, policy drift. |
| Data handling | DLQ volume, export activity, retention/deletion backlogs. |
| Secrets | Rotation age, secret accesses, unexpected retrievals. |

Never use secrets or raw customer identifiers as metric labels. Alerts should identify component, environment, identity, and error class sufficient for investigation without exposing data.

### 19.1. Certificate Expiry Alerts

Track remaining lifetimes on server and client certificates and alert early enough to rotate smoothly. Sudden handshake failures can halt reads and writes across the entire pipeline.

### 19.2. KMS Availability

If every record hits KMS, KMS latency or outages become a bottleneck. Unwrapped DEKs may be cached within strict safety bounds, limiting TTL, memory exposure, and process privileges.

### 19.3. Detecting Configuration Drift

Periodically audit buckets for public access, storage encryption, ACLs, minimum TLS versions, and secret rotation—not just at initial deployment.

## 20. Security Testing

Test both valid configurations and cases that must be rejected:

| Test | Expected result |
| --- | --- |
| Valid server certificate and matching hostname | TLS handshake succeeds. |
| Untrusted certificate | Connection fails. |
| Hostname mismatches SAN | Connection fails. |
| Missing client certificate when mTLS required | Server rejects connection. |
| Authenticated client lacking ACL | Operation denied. |
| Storage object missing encryption policy | Detected by CI/policy check. |
| Tampered ciphertext/AAD | AEAD decryption fails. |
| KMS identity unauthorized to unwrap | KMS denies request. |
| Expired/rotated secret | Workload fetches new credential per workflow. |
| Restoring from backup | Only authorized identities can restore. |
| Log containing sensitive payload | Privacy test detects and blocks. |

### 20.1. Testing Rotation

Practice certificate/key rotation in staging:

- Writers switch to the new key.
- Readers still decrypt legacy data per policy.
- No plaintext fallback occurs.
- Old certificates are revoked on schedule.
- Necessary backups/savepoints remain restorable.

### 20.2. Testing Failure Modes

Simulate KMS unavailability, expired truststores, broker ACL denials, or storage timeouts. Verify the pipeline fails closed on sensitive operations, never logs secrets, and recovers once dependencies return.

### 20.3. Checking Secondary Paths

Test beyond the main `source -> sink` path. Inspect DLQs, retry topics, checkpoints, savepoints, backups, logs, and support bundles.

## 21. Common Configuration Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Enabling TLS without hostname verification | Risk of connecting to spoofed endpoints. | Enable certificate and hostname validation. |
| Using trust-all certificates | Loses server authentication. | Configure proper truststores/CAs. |
| Encrypting only client-to-broker | Downstream hops may travel plaintext. | Inventory and secure every hop. |
| Treating private networks as sufficient | Compromised internal workloads can still sniff traffic. | Combine TLS/mTLS with segmentation. |
| Sharing one credential across all jobs | Large blast radius, poor auditability. | Separate workload identities and ACLs. |
| Committing keys/passwords in config | Secrets exposed via repos/images. | Secret manager/workload identity. |
| Encrypting only the primary database | Checkpoints, DLQs, backups, or logs remain exposed. | Cover the full storage lifecycle. |
| Sharing unbounded KMS keys | One identity can decrypt across tenants. | Scope key policies and encryption contexts. |
| Reusing AES-GCM nonces | Severely weakens confidentiality and integrity. | Guarantee nonce uniqueness per key. |
| Ignoring authentication tag failures | May accept tampered ciphertext. | Fail closed on authentication failure. |
| Deleting old keys too soon after rotation | Valid backups become unrestorable. | Plan migration/retention before revocation. |
| Logging plaintext or tokens | Data leaks through observability. | Structured logging, masking, and redaction. |
| Leaving DLQs/temp spill unencrypted | Failed data is weaker than primary data. | Apply identical classification and storage policies. |
| Mistaking exactly-once checkpoints for encryption | Checkpoints remain readable without authorization. | Protect confidentiality, integrity, and access separately. |

## 22. End-to-End Data Protection Design Process

### Step 1 — Map Data Flows and Trust Boundaries

List sources, brokers, workers, shuffles, state, checkpoints, sinks, logs, DLQs, and backups. Mark network and storage boundaries.

### Step 2 — Classify Data

Label fields as `public`, `internal`, `confidential`, and `restricted`. Determine which data genuinely needs to traverse each operator.

### Step 3 — Secure Networks

Select TLS/mTLS, truststores, hostname validation, client identities, broker/database ACLs, and network segmentation.

### Step 4 — Secure Storage

Enable encryption for databases, object storage, disks, state backends, checkpoints/savepoints, backups, DLQs, and temporary spill.

### Step 5 — Design Key Management

Select KMS/HSM, envelope encryption, key scopes, key versions, rotation, auditing, and recovery policies.

### Step 6 — Authorize Workloads

Create distinct identities for producers, consumers, processors, sinks, and KMS. Enforce least privilege and tenant isolation.

### Step 7 — Manage Secrets

Inject secrets securely, avoid hardcoding/logging, use short-lived credentials, and define rotation/revocation procedures.

### Step 8 — Manage Data Lifecycles

Set retention for topics, state, checkpoints, savepoints, backups, logs, and DLQs. Define deletion evidence and key destruction policies.

### Step 9 — Test Negative Paths

Test invalid certificates, ACL denials, KMS denials, tampered ciphertext, expired secrets, and unauthorized restores.

### Step 10 — Monitor Continuously

Track certificate expiry, key usage, policy drift, access denials, unencrypted storage, and deletion backlogs.

## 23. Self-Assessment Exercises

**Exercise A — Data in transit.** Why is TLS on `producer -> broker` insufficient for a multi-worker pipeline?

**Hint:** Hops like `broker -> worker`, `worker -> worker`, `worker -> sink`, and control plane links may still be unencrypted or unauthenticated.

**Exercise B — mTLS.** What does mTLS add compared to standard server-authenticated TLS?

**Hint:** The client also presents a certificate so the server authenticates workload identity; authorization/ACLs are still required separately.

**Exercise C — Encryption at rest.** Should checkpoints be encrypted like databases?

**Hint:** Yes, if checkpoints contain sensitive payloads/state; apply storage encryption, IAM, retention, and restore controls.

**Exercise D — Envelope encryption.** What roles do DEKs and KEKs play?

**Hint:** DEKs encrypt data; KEKs inside KMS/HSM protect DEKs.

**Exercise E — AES-GCM.** Why must nonces never be reused with the same key?

**Hint:** Nonce reuse breaks GCM security guarantees and can leak plaintext or allow forgery.

**Exercise F — Key rotation.** Why can old keys not be deleted immediately after writers switch to a new key?

**Hint:** Older data, backups, and savepoints may still require the old key for decryption/restoration.

**Exercise G — Least privilege.** Why should producers and sink writers use different identities?

**Hint:** It limits blast radius and enables role-specific ACLs and auditing.

**Exercise H — Observability.** Why avoid logging tokens or sensitive payloads even if the log backend is encrypted?

**Hint:** Anyone authorized to read logs still sees plaintext; encryption at rest does not replace data minimization and access control.

## 24. Key Takeaways

**Dataflow protection must span every network hop and every location where data is stored or copied.** TLS/mTLS secures transport channels and endpoint identities; encryption at rest secures storage; KMS/envelope encryption manages keys; ACLs, workload identities, and least privilege govern who may read, write, and decrypt.

Do not overlook state, checkpoints, savepoints, DLQs, temporary spill, logs, and backups. Manage nonces, key rotation, certificate lifecycles, retention, and restores as parts of one unified data lifecycle. Finally, test denied paths and continuously monitor configurations to catch unprotected channels or stores.
