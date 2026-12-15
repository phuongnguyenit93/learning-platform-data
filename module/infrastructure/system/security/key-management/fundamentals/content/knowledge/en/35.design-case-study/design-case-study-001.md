# Designing Encryption for a Database

A database typically holds many types of data with varying value and sensitivity: identity information, customer profiles, payment data, integration tokens, and transaction history. Simply enabling a database's encryption feature does not necessarily protect data in every scenario. If the application or a legitimate database account is abused, data may still be read in plaintext. If a backup is copied outside, disk-level encryption may not be enough to protect that copy. If a key is lost, ciphertext can become unrecoverable data.

This lesson builds a database encryption design for a multi-tenant service platform. The design combines storage-layer encryption, application-level encryption of sensitive fields, envelope encryption, key management via KMS/HSM, access control, rotation, backup/recovery, and auditing. The focus is on creating an architecture that can operate over the long term, even as data grows, keys change, or incidents occur.

## 1. Context and Design Requirements

Suppose a customer management platform stores information such as:

- Full name, email, and phone number.
- Customer identifier and verification information.
- Payment account details permitted to be stored under business scope.
- Address and certain sensitive profile attributes.
- Transaction history and processing status.

The database runs on cloud infrastructure with multiple tenants sharing a service cluster. The application accesses the database through a connection pool; backups are replicated to another region; analytics and search systems receive data through CDC or processing pipelines.

The design needs to satisfy these requirements:

| Requirement | Objective |
|---|---|
| Data-at-rest protection | Ciphertext and backups do not disclose plaintext when copied without authorization |
| Blast-radius containment | Compromise of a single key does not affect all tenants or the entire database |
| Tenant isolation | Permissions of one tenant cannot be used to decrypt another tenant's data |
| Key management | Has owner, purpose, version, cryptoperiod, rotation, and destruction policy |
| Queryability | Searchable fields have a dedicated design that avoids leaking too much information |
| Performance | Avoid calling KMS for every small operation when reasonable envelope encryption can be used |
| Recoverability | Can restore the database and decrypt data from backups in a DR environment |
| Auditing | Know which principal used which key, for what operation, and at what time |
| Safe operations | Have procedures for handling key compromise, KMS outages, and data migration |

No single encryption mechanism satisfies every requirement. Data must be classified, the threat model defined, and protection layers selected for each boundary.

## 2. Threat Model: Who and What to Defend Against?

Before choosing algorithms, identify the assets and adversaries the design must address.

| Threat | Adversary Capability | Protection Layer and Limitations |
|---|---|---|
| Lost disk or snapshot | Direct reading of storage media | Disk/volume encryption and TDE help protect data on storage media |
| Leaked backup | Possesses a database copy or backup object | Backup encryption, envelope encryption, and recovery key controls |
| Stolen database dump | Reads schema, ciphertext, and metadata | Application-level field encryption keeps plaintext out of the database |
| Abused DBA or DB account | Queries data using database privileges | Field encryption reduces plaintext readability; audit and SoD control operations |
| SQL injection | Sends queries through the application | Parameterized queries, authorization, and field encryption; risk remains if the application can decrypt |
| Application runtime compromise | Reads memory, calls KMS, or obtains plaintext after decryption | Workload identity, least privilege, isolation, monitoring, and minimizing plaintext lifetime |
| Leaked KMS credentials | Invokes unintended key operations | IAM restricts key/operation/context, short-lived credentials, alerts, and revocation |
| Compromised single DEK | Decrypts data encrypted under that DEK | Small DEK scope, per-record/per-object, and re-encryption procedures |
| Compromised KEK | Unwraps DEKs protected by the KEK | KEK in KMS/HSM, strict policies, rotation/rewrap, and scope assessment |
| Insider privilege abuse | Accesses legitimate data for improper purposes | JIT, MFA, approval, SoD, audit, and access review |
| Leakage via logs/CDC/cache | Plaintext copied to secondary systems | Data minimization, redaction, encryption, and separate access controls |

A design must state its limitations clearly. Application-level encryption protects a database dump when an attacker only has a copy of the ciphertext. It does not by itself protect plaintext if the running application is compromised and can invoke decrypt. Similarly, TDE helps protect database files and backups according to the platform's mechanism, but it does not prevent a valid SQL query from reading data in plaintext.

## 3. Choosing the Right Encryption Layers

Multiple layers can be deployed simultaneously because each layer protects a different boundary.

| Layer | Where Is Encryption Applied? | Protects Well Against | Does Not Fully Solve |
|---|---|---|---|
| TLS | Between client, service, database, and KMS | Eavesdropping or tampering in transit | Plaintext access at endpoints |
| Disk/volume encryption | Disk or volume | Lost storage media, unauthorized block access when locked | Legitimate DB accounts querying data |
| Database TDE | Database files, logs, and product-supported scope | Copied database files or backups | DBAs or applications with read privileges |
| Column/field encryption | Specific sensitive columns or fields | Database dumps, some cases where DBAs only read ciphertext | Compromised application/KMS with decryption privileges |
| Application-level envelope encryption | Application encrypts with a DEK; KMS protects the DEK | Leaked ciphertext and backups without KMS access | Compromised application runtime or decrypt principal |
| Tokenization | Replaces data with a reference token | Reduces direct storage of sensitive data | Compromised token vault or token-mapping flow |

A practical configuration may use TLS for all connections, TDE for database volumes, and application-level encryption for the most sensitive fields. Backups must be protected separately along their transit paths and storage locations.

### When Is TDE Alone Sufficient?

TDE may be suitable if the threat model primarily concerns device loss, exposure of database files or backups at the storage layer, and database administrator accounts are tightly controlled. TDE simplifies the application because the database handles encryption/decryption automatically.

If you need to reduce the ability of DBAs, database accounts, or database dumps to read sensitive fields, consider application-level encryption or a column encryption mechanism with an appropriate trust boundary. You must examine specifically where plaintext appears, how keys are managed, and the product's query capabilities.

### When to Use Field-Level Encryption?

Field-level encryption fits fields that have high sensitivity and rarely need direct querying via comparison or sorting. For example, personal national IDs or verification data can be encrypted before writing to the database.

Do not mechanically encrypt every field. Fields used for joins, filters, sorting, aggregation, or uniqueness require dedicated design. Standard randomized encryption causes the same plaintext to produce different ciphertexts, so the database cannot search by the original value using direct comparison.

## 4. Proposed Overall Architecture

The design uses three primary protection layers:

1. TLS for all connections between clients, application, database, and KMS.
2. TDE or disk encryption for database storage and backups according to platform capabilities.
3. Application-level envelope encryption for sensitive fields.

KMS/HSM holds the KEK. The application requests KMS to generate a DEK and receives a plaintext DEK for in-memory use along with an encrypted DEK. The application encrypts the payload with the DEK and stores the ciphertext and encrypted DEK in the database. On read, the application checks access permissions first, asks KMS to unwrap the DEK, verifies the AEAD tag, and only then returns plaintext to an authorized caller.

~~~mermaid
flowchart TD
    U[Authenticated client] -->|HTTPS/TLS| A[Application service]
    A -->|Authorization and tenant check| P[Policy layer]
    A -->|TLS + workload identity| K[KMS/HSM holding KEK]
    K -->|Plaintext DEK + encrypted DEK| A
    A -->|In-memory plaintext DEK| C[AES-GCM encryption]
    C -->|Ciphertext + nonce + metadata| D[(Database)]
    C -->|Encrypted DEK| D
    D -->|Ciphertext + encrypted DEK| A
    A -->|Decrypt DEK with context| K
    K -->|In-memory plaintext DEK| A
    A -->|AEAD verify + decrypt| U
    D -.->|TDE / volume encryption| S[Encrypted storage]
    D -.->|Encrypted backup| B[Backup repository]
~~~

The database only stores ciphertext for sensitive fields and the encrypted DEK. KMS holds the KEK, enforces unwrap permissions, and records audit events. The application is where plaintext appears during processing, so runtime, logs, tracing, crash dumps, and workload permissions must be protected.

## 5. Key Hierarchy: KEK and DEK

Envelope encryption separates the key used to encrypt data from the key used to protect other keys.

- **DEK (Data Encryption Key):** encrypts payloads or data fields.
- **KEK (Key Encryption Key):** wraps and unwraps DEKs.
- **KMS/HSM:** manages KEKs, policies, versions, audits, and cryptographic operations.

For example, a system may use separate KEKs per environment and data domain:

| KEK | Scope | Authorized Principals |
|---|---|---|
| kek-prod-customer-v1 | Production customer profile data | Customer service workload and approved operations group |
| kek-prod-payment-v1 | Production payment data | Payment service workload |
| kek-staging-customer-v1 | Sanitized/reduced-sensitivity staging data | Staging workload |
| kek-backup-prod-v1 | Protects backup packages per dedicated design | Backup/recovery service |

The names above are identifier examples only. In production, use immutable key IDs or ARNs and explicit version metadata. Aliases can be useful for active configuration, but should not be the sole identifier for decrypting historical data if an alias can be repointed to another key.

### Choosing DEK Scope

There are three common options:

| DEK Scope | Pros | Trade-offs |
|---|---|---|
| Per field or per record | Small blast radius, easy per-object isolation and deletion | More DEKs, more encrypted envelopes, and higher KMS cost |
| Per aggregate/customer | Balances isolation and performance | One DEK protects multiple fields of the same customer; rotation must process the whole aggregate |
| Per tenant or large data group | Fewer keys and fewer KMS operations | Large blast radius; a single key compromise affects large amounts of data |

For this example, choose one DEK per customer profile or a small-scoped aggregate. One DEK can encrypt a payload containing the profile's sensitive fields. If stricter isolation is required, a separate DEK can be used per field or object. Data volume and operation counts per DEK must be bounded according to the algorithm and policy.

Do not create a single global DEK across all tenants. That increases the blast radius and makes per-tenant isolation or data erasure more difficult.

### Why Not Store the KEK in the Database?

If the KEK is stored in the same database alongside the encrypted DEKs, an attacker who obtains the database gets both the ciphertext and the means to unwrap it. The KEK must reside within an independent KMS/HSM boundary with policies defining allowed principals and operations. The database stores only the key identifier and encrypted DEK.

## 6. Schema Design for Ciphertext and Metadata

The application must store enough information to decrypt later. Never store ciphertext alone without the nonce, key reference, or AAD version.

A simple model consists of an envelope table and an encrypted data table. The SQL below uses PostgreSQL data types; map them to equivalent types in the target database:

~~~sql
CREATE TABLE customer_key_envelopes (
    tenant_id UUID NOT NULL,
    customer_id UUID NOT NULL,
    encrypted_dek BYTEA NOT NULL,
    kek_key_id TEXT NOT NULL,
    kek_key_version TEXT NOT NULL,
    wrapping_mechanism TEXT NOT NULL,
    key_context_version SMALLINT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_id, customer_id)
);

CREATE TABLE customer_sensitive_fields (
    tenant_id UUID NOT NULL,
    customer_id UUID NOT NULL,
    field_name TEXT NOT NULL,
    ciphertext BYTEA NOT NULL,
    nonce BYTEA NOT NULL,
    algorithm TEXT NOT NULL,
    aad_version SMALLINT NOT NULL,
    schema_version INTEGER NOT NULL,
    row_version BIGINT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_id, customer_id, field_name),
    FOREIGN KEY (tenant_id, customer_id)
        REFERENCES customer_key_envelopes (tenant_id, customer_id)
);
~~~

In this example, `ciphertext` contains both the ciphertext and the authentication tag as returned by AES-GCM APIs. If a product or storage format separates the tag into its own column, store it explicitly and verify it on read.

Meaning of metadata fields:

| Field | Purpose |
|---|---|
| tenant_id, customer_id | Identifies data scope and enforces tenant checks |
| encrypted_dek | DEK wrapped by KMS |
| kek_key_id, kek_key_version | Identifies the key used to unwrap the DEK |
| wrapping_mechanism | Records the mechanism/provider used to protect the DEK |
| nonce | Nonce used for AEAD; must be stored with ciphertext |
| algorithm | Data encryption algorithm |
| aad_version | Version of associated data construction rules |
| schema_version | Payload structure version |
| row_version | Supports optimistic concurrency during updates/rotation |

Key ID, key version, nonce, and AAD are not secrets in the sense of key material, but their integrity must be protected. Improper metadata changes can make data undecryptable or cause the application to apply the wrong context.

Indexes and constraints are needed to prevent pairing one customer's encrypted DEK with another customer's ciphertext. The foreign key in the example is only one layer of protection; the application must still verify tenant and resource ownership on every request.

## 7. Selecting Algorithms and Ciphertext Format

For sensitive data in a database, a common choice is authenticated encryption with associated data (AEAD), such as AES-GCM, when implemented per approved policies and libraries.

AES-GCM provides:

- Encryption to protect confidentiality.
- An authentication tag to detect tampering with ciphertext or AAD.
- Associated data to bind ciphertext to metadata such as tenant, record, and field.

A profile may specify:

| Component | Example Choice |
|---|---|
| Data encryption | AES-256-GCM |
| DEK | 256-bit random from KMS or an approved CSPRNG |
| Nonce | 96-bit, freshly generated for each encryption under the same key |
| Authentication tag | 128-bit |
| AAD | tenant ID, record ID, field name, schema version, AAD version |
| DEK wrapping | Approved KMS/HSM mechanism |
| Encoding | Binary envelope or versioned format with explicit schema |

These values represent an illustrative design profile; verify against your organization's cryptographic policy, libraries, KMS/HSM, and deployment requirements before applying.

### Nonce Must Be Unique Per Key

With AES-GCM, the same nonce must never be reused with the same key. If one DEK is used for multiple fields, each encryption operation must use a fresh nonce. Random nonces have a small collision probability; for DEKs used across many writes or concurrent instances, track encryption counts and data volume, enforce limits per the cryptographic profile, or use a securely designed unique nonce allocation mechanism. DEK rotation must occur before reaching approved usage limits. If safe nonce management cannot be guaranteed, change the DEK scope or use an appropriately designed mechanism.

Do not use a timestamp or record ID as a static nonce. A 96-bit random nonce is a common choice in many designs, but the system must account for encryption counts under the same key and the limits of the chosen profile.

### AAD Binds Data to the Right Context

AAD is not encrypted, but it is authenticated alongside the ciphertext. For example:

- Tenant ID.
- Customer ID.
- Field name.
- Schema version.
- AAD rule version.

If an attacker moves ciphertext from tenant A to tenant B, the application constructs AAD for tenant B; tag verification will fail if the ciphertext was originally created with tenant A's AAD.

AAD must be serialized in a canonical format. Do not concatenate strings arbitrarily because different inputs can produce the same representation without explicit field boundaries. When changing AAD rules, increment `aad_version` and preserve the ability to decrypt older data during migration.

## 8. Write Data Flow

When the application receives a request to update a customer profile, the write flow may proceed as follows:

1. Authenticate the caller and verify permission to modify the specific customer within the tenant.
2. Identify the fields to encrypt and the schema version.
3. Call KMS using workload identity to generate a DEK for the profile scope.
4. Receive the plaintext DEK in memory and the encrypted DEK.
5. Generate a fresh nonce and canonical AAD.
6. Encrypt the payload using AES-GCM.
7. Write the encrypted DEK, ciphertext, nonce, key ID/version, and metadata within the same database transaction.
8. Do not write plaintext or the plaintext DEK to logs, tracing, or message queues.
9. Clear references to the plaintext DEK upon completion.

When KMS creates a DEK but the database transaction fails, an unreferenced encrypted envelope may remain. This is an orphaned envelope; an inventory-based retry or cleanup process is required. Never place a plaintext DEK into a retry queue.

If a profile contains multiple fields encrypted with the same DEK, ensure a distinct nonce for each encryption operation and field-specific AAD. If a transaction fails partway through, avoid a state where only some fields are updated. Use a single transaction for all metadata/ciphertext, or a versioned record state so readers do not mix versions.

## 9. Read and Decryption Flow

The read flow must check authorization before asking KMS to unwrap the DEK.

1. Authenticate the principal and verify permission to read the customer belonging to the corresponding tenant.
2. Retrieve the ciphertext along with the encrypted DEK and metadata.
3. Validate tenant ID, customer ID, field name, algorithm, AAD version, and key reference.
4. Call KMS decrypt/unwrap with the stored key ID/version and encryption context.
5. Receive the plaintext DEK in memory.
6. Reconstruct the exact canonical AAD from validated data.
7. Use AES-GCM to verify the tag and decrypt.
8. If the tag is invalid, reject the plaintext and log a security event.
9. Return data to the authorized component; do not log plaintext.
10. Minimize the lifetime of the DEK and plaintext in memory.

If the tenant check occurs after decryption, an authorization bug could cause the application to inadvertently decrypt another tenant's data. Therefore, principal, tenant, and resource checks must happen before the decrypt operation.

Authentication tag errors must be handled as integrity or context mismatch failures. Never ignore the tag, attempt unauthenticated decryption, or return partial plaintext. External APIs should avoid leaking internal details that could help an attacker build an oracle.

## 10. Java 17 Example for AES-GCM and Envelope Encryption

The example below illustrates one DEK per customer profile (aggregate). The application creates the envelope once, uses the same DEK to encrypt fields belonging to that profile with a fresh nonce per field, and persists the envelope and ciphertexts in the same transaction. `KmsClient` is an interface representing the provider adapter; an actual implementation must use appropriate workload identity, policies, timeouts, retries, and auditing.

~~~java
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Map;

public final class DatabaseFieldCrypto {
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;
    private static final int DEK_BYTES = 32;
    private static final int AAD_VERSION = 1;

    private final SecureRandom random = new SecureRandom();
    private final KmsClient kms;

    public DatabaseFieldCrypto(KmsClient kms) {
        this.kms = kms;
    }

    public GeneratedEnvelope createCustomerEnvelope(
            String kekId, String tenantId, String customerId
    ) throws Exception {
        Map<String, String> context = context(tenantId, customerId);
        DataKey generated = kms.generateDataKey(kekId, DEK_BYTES, context);
        byte[] plaintextDek = generated.plaintextKey();
        if (plaintextDek == null || plaintextDek.length != DEK_BYTES) {
            destroyDek(plaintextDek);
            throw new SecurityException("Invalid KMS DEK length");
        }
        if (generated.encryptedKey() == null || generated.encryptedKey().length == 0
                || generated.keyId() == null || generated.keyVersion() == null) {
            destroyDek(plaintextDek);
            throw new SecurityException("Incomplete KMS data-key response");
        }

        Envelope envelope = new Envelope(
                generated.encryptedKey(),
                generated.keyId(),
                generated.keyVersion(),
                tenantId,
                customerId,
                "KMS-ENVELOPE",
                1
        );
        return new GeneratedEnvelope(plaintextDek, envelope);
    }

    public byte[] openCustomerEnvelope(
            Envelope envelope,
            String expectedTenantId,
            String expectedCustomerId
    ) throws Exception {
        if (!envelope.tenantId().equals(expectedTenantId)
                || !envelope.customerId().equals(expectedCustomerId)
                || envelope.contextVersion() != 1
                || !"KMS-ENVELOPE".equals(envelope.wrappingMechanism())
                || envelope.encryptedDek() == null
                || envelope.encryptedDek().length == 0
                || envelope.kekId() == null
                || envelope.kekVersion() == null) {
            throw new SecurityException("Envelope context mismatch");
        }
        return kms.decryptDataKey(
                envelope.encryptedDek(),
                envelope.kekId(),
                envelope.kekVersion(),
                context(expectedTenantId, expectedCustomerId)
        );
    }

    public EncryptedField encryptField(
            byte[] dek,
            String tenantId,
            String customerId,
            String fieldName,
            int schemaVersion,
            byte[] plaintext
    ) throws Exception {
        requireDek(dek);
        byte[] nonce = new byte[NONCE_BYTES];
        random.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
                Cipher.ENCRYPT_MODE,
                new SecretKeySpec(dek, "AES"),
                new GCMParameterSpec(TAG_BITS, nonce)
        );
        cipher.updateAAD(aad(
                tenantId, customerId, fieldName,
                schemaVersion, AAD_VERSION
        ));

        return new EncryptedField(
                cipher.doFinal(plaintext),
                nonce,
                "AES-256-GCM",
                AAD_VERSION,
                schemaVersion
        );
    }

    public byte[] decryptField(
            byte[] dek,
            String expectedTenantId,
            String expectedCustomerId,
            String fieldName,
            EncryptedField value
    ) throws Exception {
        requireDek(dek);
        if (!"AES-256-GCM".equals(value.algorithm())
                || value.aadVersion() != AAD_VERSION
                || value.nonce() == null
                || value.nonce().length != NONCE_BYTES
                || value.ciphertextAndTag() == null
                || value.ciphertextAndTag().length < TAG_BITS / 8) {
            throw new SecurityException("Unsupported encryption profile");
        }

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
                Cipher.DECRYPT_MODE,
                new SecretKeySpec(dek, "AES"),
                new GCMParameterSpec(TAG_BITS, value.nonce())
        );
        cipher.updateAAD(aad(
                expectedTenantId,
                expectedCustomerId,
                fieldName,
                value.schemaVersion(),
                value.aadVersion()
        ));

        try {
            return cipher.doFinal(value.ciphertextAndTag());
        } catch (AEADBadTagException e) {
            throw new SecurityException(
                    "Ciphertext authentication failed", e
            );
        }
    }

    private static void requireDek(byte[] dek) {
        if (dek == null || dek.length != DEK_BYTES) {
            throw new SecurityException("Invalid DEK length");
        }
    }

    public static void destroyDek(byte[] dek) {
        if (dek != null) {
            Arrays.fill(dek, (byte) 0);
        }
    }

    private static Map<String, String> context(
            String tenantId, String customerId) {
        return Map.of(
                "purpose", "customer-database-aggregate",
                "tenant", tenantId,
                "customer", customerId
        );
    }

    private static byte[] aad(
            String tenantId,
            String customerId,
            String fieldName,
            int schemaVersion,
            int aadVersion) {

        try {
            ByteArrayOutputStream bytes = new ByteArrayOutputStream();
            DataOutputStream out = new DataOutputStream(bytes);

            out.writeInt(aadVersion);
            writeText(out, tenantId);
            writeText(out, customerId);
            writeText(out, fieldName);
            out.writeInt(schemaVersion);
            out.flush();

            return bytes.toByteArray();
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    private static void writeText(
            DataOutputStream out, String value) throws IOException {
        byte[] encoded = value.getBytes(StandardCharsets.UTF_8);
        out.writeInt(encoded.length);
        out.write(encoded);
    }

    public interface KmsClient {
        DataKey generateDataKey(
                String kekId, int bytes, Map<String, String> context
        ) throws Exception;

        byte[] decryptDataKey(
                byte[] encryptedKey,
                String kekId,
                String keyVersion,
                Map<String, String> context
        ) throws Exception;
    }

    public record DataKey(
            byte[] plaintextKey,
            byte[] encryptedKey,
            String keyId,
            String keyVersion
    ) {}

    public record GeneratedEnvelope(byte[] plaintextDek, Envelope envelope) {}

    public record Envelope(
            byte[] encryptedDek,
            String kekId,
            String kekVersion,
            String tenantId,
            String customerId,
            String wrappingMechanism,
            int contextVersion
    ) {}

    public record EncryptedField(
            byte[] ciphertextAndTag,
            byte[] nonce,
            String algorithm,
            int aadVersion,
            int schemaVersion
    ) {}
}
~~~

When writing a profile, the application calls `createCustomerEnvelope`, encrypts each field using `plaintextDek` with a fresh nonce, and persists the envelope and all `EncryptedField` entries in the same transaction. After the transaction, the application calls `destroyDek` in a `finally` block. On read, the application calls `openCustomerEnvelope` once, decrypts authorized fields with the same DEK, and calls `destroyDek`. If the write transaction fails, the envelope may become orphaned, but the plaintext DEK must not be placed into a queue or log for retry.

In real applications, DTOs storing ciphertext, nonces, and encrypted DEKs should defensively copy byte arrays. The object holding the plaintext DEK needs clear ownership and a close/destroy API to wipe the exact array it holds; do not return a defensive copy and inadvertently wipe only the copy. Validate DEK, nonce, and ciphertext lengths; verify the key ID/version returned by KMS; and accept only allowlisted algorithms/AAD versions.

Additional considerations for an actual adapter:

- Use workload identity and enforce per-key/operation policies.
- Apply timeouts and bounded retries for KMS; do not blindly retry operations with side effects.
- Never log requests/responses containing plaintext DEKs or plaintext.
- `Arrays.fill` is only best-effort in the JVM; the garbage collector and memory copies prevent absolute zeroization guarantees.
- Test tenant mismatch, invalid AAD, tampered ciphertext, invalid nonce length, and swapped encrypted DEKs.
- Validate schema version and AAD version before calling KMS to avoid creating a decrypt oracle.

## 11. Querying, Indexing, and Searching Encrypted Data

Randomized encryption prevents the database from directly querying plaintext via equality, range, or prefix queries. This consequence must be addressed in data design.

### Separating Display Fields and Search Fields

For example, an email address is encrypted for display to authorized users. If the business requires searching customers by email, a blind index can be created using HMAC with a dedicated key:

- Normalize the email according to business rules.
- Compute the HMAC using a dedicated search key.
- Store the HMAC value in an index column.
- When searching, normalize the input and recompute the HMAC.
- Return results only after authorization checks and necessary data verification.

A blind index exposes equality comparisons and can leak frequency or duplicate relationships. It is not equivalent to randomized encryption and does not hide all statistical information. The search key must be separated from the DEK/KEK, with its own policy and rotation.

Do not reuse the data encryption key as the HMAC key. If multiple query types must be supported, evaluate leakage before choosing searchable encryption or tokenization.

### Queries That Are Difficult to Support

- Range queries on amounts or dates.
- Prefix searches on names/emails.
- Sorting by plaintext values.
- Direct aggregations on encrypted fields.
- Unique constraints on plaintext.

Less sensitive attributes can be kept in plaintext, or you can use tokenization, bounded blind indexes, or offload queries to a dedicated service. Each choice must document what data is exposed through the index and who is allowed to query it.

## 12. Multi-Tenant Isolation

In multi-tenant SaaS, tenant isolation must be enforced across multiple layers:

1. Authenticate the tenant from a trusted identity or session; never trust a client-supplied tenant ID alone.
2. Always scope database queries to the tenant ID.
3. Include tenant ID and record ID in canonical-encoded AAD.
4. Include tenant and purpose in the KMS encryption context if supported by the provider.
5. Restrict workloads via IAM/policies to permitted keys or key families.
6. Keep DEK scope small enough to reduce blast radius.
7. Log tenant context and authenticated principal in audits.

Having a separate KEK per tenant increases isolation, but also increases key count and operational overhead. When multiple tenants share a KEK with separate DEKs, strong policies and AAD are needed to prevent ciphertext swapping; however, a KEK compromise may impact multiple tenants. The choice depends on isolation requirements, tenant count, cost, and manageability.

Do not use AAD as the sole authorization mechanism. AAD protects the binding of ciphertext to context; authorization must still verify that the caller has permission to read the corresponding resource.

## 13. Access Control for the Database and KMS

Privileges for applications, humans, and operational services must be separated.

| Principal | Permitted Access | Restrictions |
|---|---|---|
| Customer API workload | GenerateDataKey/Decrypt for customer-domain KEK | Production environment and required operations only |
| Payment workload | Uses payment-domain keys | No access to customer-domain keys without justification |
| Database service account | Reads/writes ciphertext and metadata | No direct KMS invocation permissions |
| DBA | Schema, backup, and performance administration | No default permission to decrypt plaintext |
| Key operator | Metadata/rotation administration per procedure | JIT, ticket, approval, and audit |
| Security approver | Approves sensitive changes | Does not execute all operations themselves |
| Auditor | Reads logs, policies, and evidence | Cannot modify policies or delete logs |
| Backup/recovery workload | Operations required for restore | Limited to approved recovery scope |

Workloads should use workload identity or short-lived credentials instead of static access keys. Decrypt permissions must be constrained by key, operation, context, and environment. Permissions to modify policies, export key material, and schedule deletion require special controls.

For human actions in production, use JIT/PAM, strong MFA, tickets, and independent approval. Every action must use an individual principal so audits can identify who did what.

## 14. Rotation and Data Migration

Rotation has two scopes that are often confused:

- **KEK rotation:** replaces the key protecting DEKs. Encrypted DEKs can be rewrapped under the new KEK without re-encrypting all ciphertext.
- **DEK rotation:** replaces the key encrypting payloads. Data must be decrypted and re-encrypted with the new DEK.

TDE master keys or database encryption keys follow database-product-specific procedures; do not conflate them with application-layer DEK rotation.

### KEK Rotation

A procedure may include:

1. Create the new KEK and verify its policy.
2. Configure new writes to use the new KEK.
3. Maintain the ability to unwrap old DEKs using the old KEK.
4. Rewrap encrypted DEKs in batches.
5. Write the new key ID/version alongside the encrypted DEK in a transaction.
6. Use optimistic concurrency to avoid overwriting concurrent updates.
7. Test restore and historical data.
8. Retire the old KEK only after a dependency inventory proves no encrypted DEKs still require it.

Some KMS providers support internal rotation and manage key versions automatically. Semantics depend on the provider: the key ID may remain unchanged while the backing key material changes, and old ciphertext remains decryptable via prior versions. Check provider documentation and APIs rather than assuming identical behavior across services.

### DEK Rotation

For DEK rotation, use a dual-read/single-write strategy:

- Readers support decrypting both old and new versions.
- Writers only write new ciphertext using the active DEK.
- A migration job reads records in batches, decrypts, re-encrypts, and updates via compare-and-swap on `row_version`.
- If a record was updated by a new request, the job skips and reloads it.
- Persist migration state so retries are idempotent.
- Destroy the old key only after checking all backups, replicas, archives, and legal holds.

~~~mermaid
flowchart TD
    A[Register new key version] --> B[Writer switches to new DEK]
    B --> C[Reader supports v1 and v2]
    C --> D[Migration worker reads v1 record]
    D --> E[Decrypt with DEK v1]
    E --> F[Encrypt with DEK v2]
    F --> G{row_version still matches?}
    G -->|Yes| H[CAS update ciphertext + envelope]
    G -->|No| I[Reload latest record]
    I --> D
    H --> J[Check remaining v1 record count]
    J --> K{Dependencies remain?}
    K -->|Yes| D
    K -->|No| L[Review backups and approve v1 retirement]
~~~

Do not delete the old key as soon as writers switch to the new key. Unmigrated records and historical backups may still require the old version.

## 15. Backup, Restore, and Disaster Recovery

Database backups are useful only if ciphertext, encrypted DEKs, metadata, and proper KMS access can all be restored together.

A backup package must ensure:

- Ciphertext and nonces are stored completely.
- Encrypted DEKs and key IDs/versions are not separated from records.
- AAD versions and schema versions are preserved.
- Required KEKs remain intact and usable during recovery.
- Recovery workloads have appropriate permissions, without overly broad access.
- Backups are encrypted, integrity-checked, and stored in an independent recovery domain.
- Restore drills are executed in an isolated environment.

A common failure occurs when a database backup succeeds, but the KMS key exists only in an account or region inaccessible during DR. In that case, restored data cannot be decrypted. Build a dependency map and KMS/HSM recovery procedure before an incident happens.

Never copy plaintext DEKs into backups to avoid KMS dependency. If key material must be backed up, follow the protected backup/restore mechanisms of the KMS/HSM with quorum and independent controls.

## 16. Data Deletion and Crypto-Erasure

When a user requests data deletion, distinguish among deleting rows from the database, deleting backup copies per retention, and crypto-erasure by destroying the required key.

If a DEK is dedicated to a single record or aggregate, destroying all copies of the DEK and encrypted DEK can render the corresponding ciphertext undecryptable. In the envelope encryption model used in this lesson, KMS holds the KEK while DEKs are generated and wrapped; therefore, crypto-erasure depends on removing all copies of the encrypted DEK in databases, replicas, backups, and archives, as well as any remaining plaintext DEK copies. If the KEK still exists and an encrypted DEK remains stored somewhere, the data can still be recovered.

A deletion workflow requires:

1. Verify authorization and legal/policy basis for deletion.
2. Check retention, legal holds, and dependencies.
3. Delete or disable data per policy.
4. Handle encrypted DEKs and related copies.
5. Determine when backups expire or are purged.
6. If using crypto-erasure, prove all key recovery paths are controlled.
7. Record audit evidence.

Never destroy a KEK shared across multiple customers just to delete one profile. Key scope must be small enough to support deletion goals without destroying other subjects' data.

## 17. Operations, Monitoring, and Performance

Database encryption introduces CPU overhead, KMS requests, network latency, and operational work. Measure on realistic workloads.

Useful metrics:

| Metric | Meaning |
|---|---|
| KMS request latency | Latency when generating or unwrapping DEKs |
| KMS error/denied rate | Service or policy errors |
| Encrypt/decrypt latency | Processing cost at the application |
| AEAD tag failure count | Integrity issues, metadata mismatches, or tampering |
| Records by key version | Rotation progress and records still depending on old keys |
| Wrapped DEK count by KEK | Dependency scope of a KEK |
| Cache hit/miss | Cache effectiveness and DEK exposure level |
| Restore success rate | Actual recoverability |
| Orphaned envelope count | DEKs created without being linked to a valid record |

### DEK Caching

Caching plaintext DEKs can reduce KMS calls, but increases the duration and scope over which key material resides in memory. If caching is used:

- Scope by workload, tenant, and key version.
- Set a short TTL based on risk assessment.
- Never persist caches to disk.
- Provide invalidation when a key is compromised or access is revoked.
- Never share caches across tenants or services outside the same trust boundary.
- Monitor cache hits, expiries, and invalidations.
- Account for the impact of heap dumps, core dumps, and crash reporting.

Caches must not become long-term DEK storage. If policy prohibits plaintext DEKs from leaving the KMS/HSM, use APIs that perform operations inside the protected boundary instead of client-side envelope encryption.

## 18. Incident Handling and Key Compromise

Response depends on the type of exposed resource:

| Incident | Impact | Primary Actions |
|---|---|---|
| Leaked database dump | Attacker possesses ciphertext and metadata | Identify encrypted fields, audit KMS access, and check for plaintext exposure elsewhere |
| Exposed single plaintext DEK | Data in the corresponding record/aggregate can be decrypted | Isolate record scope, generate new DEK, re-encrypt, and investigate leak source |
| Suspected KEK compromise | Multiple wrapped DEKs may be affected | Disable/contain per provider, rotate KEK, rewrap DEKs, and assess stolen encrypted DEKs |
| Leaked KMS credentials | Attacker can invoke APIs within policy scope | Revoke credentials/sessions, tighten policy, inspect audit events, and assess decrypt/sign calls |
| Plaintext written to logs | Data exposed in logging systems | Restrict access, address retention/copies, delete per policy, and assess notification obligations |
| Tampered AAD or metadata | Tags may fail or data may be bound to wrong context | Fail closed, preserve evidence, and restore trusted metadata |

During a key compromise, rotation alone is insufficient. Determine when the compromise occurred, who could invoke operations, which encrypted DEKs were copied, and where plaintext may have surfaced. If data has already been decrypted and exfiltrated, re-encrypting does not recall copied plaintext.

Do not automatically destroy a KEK upon suspicion if doing so could destroy recoverability or forensic evidence. Coordinate incident response, key owners, and security approvers to select containment, revocation, rotation, and destruction actions commensurate with incident severity.

## 19. Testing the Design

Testing must cover cryptographic correctness, authorization, data integrity, rotation, and recovery.

| Category | Test | Expected Outcome |
|---|---|---|
| Encryption | Encrypt and decrypt a valid payload | Exact original plaintext recovered |
| Nonce | Each encryption generates a fresh nonce | No nonce reuse under the same DEK |
| AEAD integrity | Flip a byte in ciphertext or tag | Decryption fails |
| AAD binding | Supply wrong tenant, record, or field | Decryption fails |
| Key reference | Supply wrong KEK ID/version | DEK cannot be unwrapped |
| Authorization | Tenant A user reads tenant B record | Rejected before calling KMS |
| IAM | Workload calls out-of-policy operation | KMS denies and logs audit event |
| Search index | Change search key or normalization | Controlled migration without leaking plaintext |
| KEK rotation | Rewrap a batch of DEKs | Data ciphertext unchanged; encrypted DEK uses new key |
| DEK rotation | Re-encrypt record v1 to v2 | Data readable, `row_version` not overwritten |
| Concurrent update | User updates during migration | CAS detects conflict and retries safely |
| Backup | Restore database along with key dependencies | Test data decrypts successfully |
| KMS outage | KMS timeout or unavailable | Request handled per policy; no fallback to plaintext |
| Logging | Trigger decryption failure | No DEK, credentials, or plaintext in logs |
| Deletion | Delete record with backups and legal holds | Key not destroyed before dependency clearance |

Negative paths must also be tested. An encryption system proves its protection only when it reliably rejects wrong contexts, wrong tenants, disabled keys, or invalid tags.

## 20. Phased Implementation Plan

A controlled rollout reduces migration risk:

1. **Inventory and classification:** identify sensitive fields, data flows, copies, backups, CDC, analytics, and accessors.
2. **Threat model:** define adversaries, trust boundaries, acceptable leakage levels, and recovery requirements.
3. **Crypto profile:** choose AEAD, DEK scope, KEK hierarchy, AAD schema, nonce strategy, and key versioning.
4. **KMS/IAM:** provision keys per environment and data domain; set up workload identity, policies, auditing, and approvals.
5. **Schema migration:** add ciphertext, nonce, encrypted DEK, key reference, AAD version, and row version columns.
6. **Application integration:** encrypt on write, authorize before decrypt, redact logs, and handle errors.
7. **Backfill:** encrypt existing data in batches with checkpoints, idempotent retries, and CAS.
8. **Dual-read/single-write:** support reading legacy plaintext during a controlled transition while new writers write ciphertext only.
9. **Cutover:** verify encrypted data percentage, stop reading plaintext, and update database privileges.
10. **Rotation/recovery drills:** test KEK rotation, DEK rotation, backup restore, and KMS outages.
11. **Retire:** clean up temporary data, copies, and old keys once criteria are met.
12. **Continuous assurance:** monitor metrics, audits, access reviews, inventories, and periodic tests.

When migrating production data, prepare a rollback plan, verified backups, rate limits, and handling for concurrently updated records.

## 21. Design Decisions to Document as an ADR

An Architecture Decision Record (ADR) helps development, security, and operations teams understand why the design was chosen.

An ADR should record:

- Scope of encrypted data and classification rationale.
- Threat model and accepted limitations.
- Encryption layers: TLS, TDE, field encryption, backup encryption.
- Algorithms, key sizes, nonce, and tag profiles.
- DEK scope and KEK hierarchy.
- Canonical AAD construction and versioning.
- Schema storing encrypted envelopes.
- IAM roles and permitted operations.
- Rotation, rewrap, re-encryption, and rollback mechanisms.
- Backup, recovery, legal hold, and deletion policies.
- Logging, monitoring, evidence, and incident runbooks.
- Approvers, owners, and next review date.

Never record secrets, plaintext DEKs, credentials, or key material in an ADR. Record only key identifiers and necessary metadata.

## 22. Common Mistakes

**Enabling only TDE and assuming data is protected from DBAs.** TDE typically decrypts data for the database engine; accounts with query privileges can still read plaintext.

**Storing the KEK next to the database.** If an attacker steals both the ciphertext and the KEK, envelope encryption loses most of its protection value.

**Using a single DEK across all tenants.** Large blast radius and difficult per-tenant deletion or compromise handling.

**Omitting the nonce or AAD version.** Data may become undecryptable after application changes.

**Reusing nonces with AES-GCM.** This can severely degrade AEAD security.

**Using deterministic encryption for every field to ease searching.** Equality and frequency leakage can reveal information about the data.

**Believing AAD replaces authorization.** AAD binds ciphertext to context; policies must still verify the principal's permissions.

**Decrypting before checking the tenant.** Can create cross-tenant access paths or unwanted oracles.

**Deleting old keys immediately after rotation.** Backups and historical data may still depend on prior versions.

**Never testing restores.** Ciphertext backups are worthless if KMS/KEKs cannot be recovered and DEKs cannot be unwrapped.

**Caching DEKs without bounds.** Key material can linger in heaps, dumps, or untrusted processes.

**Writing plaintext to logs or tracing.** Database protection can be undermined by observability pipelines.

## 23. Pre-Production Checklist

- [ ] Data is classified and has assigned owners.
- [ ] Threat model clearly defines assets, adversaries, and limitations.
- [ ] TLS is enabled for application, database, and KMS connections.
- [ ] TDE/disk encryption is configured and verified per platform.
- [ ] Sensitive fields are encrypted at the appropriate layer.
- [ ] DEKs and KEKs are separated.
- [ ] DEK scope is chosen based on blast radius and performance.
- [ ] KEKs are managed in KMS/HSM.
- [ ] Workloads use short-lived identities and least privilege.
- [ ] Key ID/version and metadata are stored alongside ciphertext.
- [ ] Nonces, tags, and AAD are stored/verified properly.
- [ ] Canonical AAD binds tenant, record, and field.
- [ ] Authorization is enforced before decryption.
- [ ] Search indexes use a dedicated key and leakage is assessed.
- [ ] No plaintext or key material appears in logs, traces, or unprotected backups.
- [ ] KEK rotation and DEK rotation have distinct procedures.
- [ ] Migrations include CAS, checkpoints, idempotent retries, and rollback.
- [ ] Backups retain encrypted DEKs, metadata, and KMS dependencies.
- [ ] Restore drills verify data decryption.
- [ ] Deletion and crypto-erasure account for replicas, archives, backups, and legal holds.
- [ ] Audits log principal, key, operation, context, and outcome.
- [ ] Alerts exist for KMS denials, anomalous decryption, and AEAD tag failures.
- [ ] Incident runbooks cover DEK, KEK, and credential compromises.
- [ ] Negative tests cover wrong tenant, wrong AAD, wrong key version, and ciphertext tampering.
- [ ] ADR, owner, approver, and review schedule are established.

## 24. Conclusion

Designing database encryption must start from data, threat model, and trust boundaries. TLS protects data in transit; TDE and disk encryption protect the storage layer; application-level envelope encryption keeps sensitive fields as ciphertext inside the database. KMS/HSM protects KEKs, while DEKs encrypt payloads with AEAD and AAD binding data to the proper tenant, record, and field.

A sound design must also address querying, multi-tenant isolation, human and workload permissions, rotation, backup/recovery, data deletion, performance, and compromise incidents. Old keys must be retained while data or backups still depend on them; plaintext and key material must be restricted in memory and kept out of logs. Testing tags, context, authorization, migration, and restores is essential to prove the system works correctly.

Database encryption is not simply choosing AES and toggling an option in the database engine. It is designing a protection chain spanning data, keys, identity, policy, application, backups, and operational procedures. When each component has a clear scope, owner, version, and evidence, an organization can protect sensitive data while preserving queryability, recoverability, and key agility across the system lifecycle.
