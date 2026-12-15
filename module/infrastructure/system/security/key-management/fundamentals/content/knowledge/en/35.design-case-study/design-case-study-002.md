# Designing Envelope Encryption

**Envelope encryption** is a pattern that encrypts data with a Data Encryption Key (DEK), then uses a Key Encryption Key (KEK) to wrap the DEK. The application stores the ciphertext alongside the encrypted (wrapped) DEK; the KEK is held inside a KMS or HSM and does not need to leave its protection boundary. When reading data, the system asks the KMS/HSM to unwrap the DEK and then uses the DEK to decrypt the ciphertext.

This case study designs envelope encryption for a multi-tenant SaaS platform storing financial documents and contract records. The design must protect data when the database, object storage, or backups are copied; isolate blast radius across tenants; support rotation and disaster recovery; and enable Java applications to encrypt/decrypt without storing raw KEKs in configuration.

Envelope encryption is part of the key management lifecycle in **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**. The design connects symmetric cryptography, AEAD, KMS/HSM, access control, key inventory, rotation, backup/recovery, auditing, and destruction. The goal of this case study is to move from requirements to architecture, data model, workflows, trade-off decisions, and testing.

## 1. Case Study Context

A SaaS platform serves approximately 300 enterprises. Each tenant stores contracts, invoices, reports, and transaction records. The application is written in Java, with data stored in a relational database and object storage. The system runs in a primary region and has a disaster recovery environment in a second region.

Assumed characteristics:

- Each document has `tenantId`, `objectId`, data type, and classification level.
- Typical document sizes range from a few KB to several MB; larger files require chunked processing.
- Workloads run under dedicated service identities; end users authenticate via an identity provider.
- KMS/HSM exposes key operations over API; private/raw KEKs are never downloaded to the application.
- The database stores metadata and wrapped DEKs; object storage stores ciphertext.
- Backups may be replicated to the DR region and archive storage.

This is an illustrative design scenario, not a description of a specific service or vendor. Quotas, APIs, key states, replication, and rotation semantics must be verified against the actual KMS/HSM before deployment.

## 2. Business and Security Requirements

The design must meet the following requirements:

| Area | Requirement |
|---|---|
| Confidentiality | Copies of the database, object storage, and backups do not contain plaintext documents |
| Integrity | Detect tampering of ciphertext, nonces, tags, or metadata |
| Tenant isolation | DEKs/KEKs and authorization context prevent one tenant from opening another tenant's data |
| Key custody | KEKs are protected inside KMS/HSM; applications hold DEKs only briefly |
| Least privilege | Workloads may invoke only necessary operations on keys within their granted scope |
| Rotation | Supports changing KEKs and rewrapping DEKs; has a separate strategy when DEKs must be replaced |
| Availability | KMS outages do not cause data loss; controlled caching/DR policies exist |
| Recovery | Can restore ciphertext, wrapped DEKs, metadata, and access permissions in the DR region |
| Auditability | Traceable who read data, which key was used, which policy allowed it, and the outcome |
| Lifecycle | Has owner, purpose, cryptoperiod, revocation, retention, and destruction processes |

Latency targets, RTO/RPO, retention, and signature validity periods must be approved by business owners, security, and compliance. Do not apply a single arbitrary duration across all tenants or document types.

## 3. Threat Model and Trust Boundaries

Threats to consider:

- Attacker obtains a database dump or object storage copy without KMS access.
- Backups are stolen or a replica is accessed without authorization.
- A workload is compromised and attempts to decrypt data outside its assigned tenant.
- An insider with storage or KMS administration privileges attempts to escalate access.
- Wrapped DEKs, nonces, AAD, or key references are swapped between objects.
- KMS/HSM suffers an outage, policies are altered, or keys are accidentally disabled.
- Rotation creates a new key, yet workloads/backups still depend on the old key.
- An old restore overwrites newer state or reintroduces revoked data into the system.

Envelope encryption protects data at rest when an attacker only obtains ciphertext and wrapped DEKs. It does not protect plaintext while a legitimate application is decrypting it, does not prevent an authorized reader from taking screenshots or downloading files, and cannot save the system if a workload identity has overly broad decrypt permissions.

Trust boundaries span the identity provider, application authorization, workload runtime, KMS/HSM, database, object storage, backup/DR, and audit platform. Each boundary must be protected with dedicated identities, policies, network controls, integrity checks, and logging.

## 4. Choosing the Envelope Encryption Model

The architecture uses two key tiers:

- **DEK:** symmetric key used to encrypt payloads. DEKs are randomly generated by KMS or an approved CSPRNG and scoped to a defined data unit.
- **KEK:** key inside KMS/HSM used to wrap/unwrap DEKs. KEKs have their own policies, owners, purposes, and lifecycles.

```mermaid
flowchart TD
    A[Plaintext document] --> B[DEK: AES-256]
    B --> C[AEAD encryption: AES-GCM]
    C --> D[Ciphertext + nonce + tag]
    E[KEK in KMS/HSM] --> F[Wrap DEK]
    B --> F
    F --> G[Wrapped DEK]
    D --> H[Encrypted object record]
    G --> H
    I[Key reference + context + format metadata] --> H
```

The application never stores plaintext KEKs. KMS/HSM may provide APIs such as `GenerateDataKey`, `Encrypt`, `Decrypt`, `WrapKey`, or equivalent operations. API names and return shapes vary by provider; logically, the application receives a short-lived plaintext DEK and a wrapped copy of that DEK.

## 5. Key Hierarchy and Tenant Isolation Decisions

For this case study, the default choice is **a dedicated KEK per tenant, per environment, and per region**. Each document has its own DEK. This bounds blast radius and allows disabling/rotating a single tenant key with minimal impact on other tenants.

| Option | Pros | Trade-offs |
|---|---|---|
| Single shared system-wide KEK | Fewer key objects, simpler operations | Large blast radius; tenant isolation relies heavily on application policy and context |
| One KEK per tenant | Separates permissions, rotation, and incidents by tenant | Many key objects; requires automation and quota/cost tracking |
| One KEK per tenant group | Balances key count and isolation | An incident affects the entire group; requires clear risk-based grouping |
| One KEK per object | Strong isolation | Increases key count and management cost; usually unnecessary when using per-object DEKs |

The per-tenant KEK model must be validated against provider quotas, tenant counts, region counts, key creation rates, and policy limits. If scale grows beyond maintaining one KEK per tenant, keys can be grouped by isolation tier or tenant group, provided the risks and compensating controls are documented.

Never share a KEK across development, staging, and production. Never rely on an alias as the sole security identifier; store immutable provider key references and metadata needed to pinpoint the exact key.

## 6. Choosing the Algorithm and AEAD Configuration

Payloads are encrypted with AES-256-GCM in this case study. GCM is an AEAD (Authenticated Encryption with Associated Data) mode providing confidentiality and integrity/authenticity checks over both ciphertext and AAD.

Baseline profile:

| Component | Choice |
|---|---|
| Data cipher | AES-256-GCM |
| DEK | 256-bit random |
| Nonce/IV | 96-bit for the standard GCM profile |
| Authentication tag | 128-bit |
| AAD | Canonicalized tenant ID, object ID, object version, purpose, and format version |
| DEK wrapping | KMS/HSM API using a provider-supported mechanism |
| Key generation | KMS `GenerateDataKey` or an approved CSPRNG |

The nonce does not need to be secret, but it must satisfy uniqueness under the same GCM key. With one DEK per object and a single GCM encryption per DEK, nonce management risk is simplified; nonetheless, nonces must still be generated at the proper length with a CSPRNG, and a DEK must not be reused across multiple encryptions without strict nonce allocation.

For large data or chunked encryption, a distinct nonce must be designed per chunk under the same DEK, binding chunk index and manifest into AAD, and verifying the final manifest. Never reuse a nonce when retrying encryption under the same DEK; if uncertain which nonce was used in a prior attempt, generate a fresh DEK or safely restore nonce state per design.

## 7. KMS Encryption Context and AEAD AAD

Two kinds of context appear in this design:

- **KMS encryption context:** metadata sent alongside wrap/unwrap or generate/decrypt DEK operations to bind the wrapped DEK to a context. KMS may include this context as authenticated data in its internal protection mechanism.
- **AES-GCM AAD:** additional data authenticated together with the ciphertext payload without being encrypted.

These two contexts serve related purposes and do not replace each other. KMS context protects unwrapping the wrapped DEK; AAD protects the binding between payload and application metadata. On decryption, both the exact context and AAD used during encryption must be reconstructed.

In this case study, KMS context and AAD both bind tenant, object version, and purpose, each with its own encoding/versioning:

```json
{
  "tenant_id": "tenant-42",
  "object_id": "doc-9f31",
  "object_version": "1",
  "purpose": "document-encryption",
  "environment": "production",
  "format_version": "1"
}
```

Context is not a place for secrets. Do not put passwords, tokens, customer names, emails, document contents, or PII into context unless necessary. Use stable, non-sensitive IDs and standardized encoding. If the provider logs context into audit trails, those values must be treated as potentially visible metadata.

AAD should use versioned canonical encoding, such as length-prefixed fields and fixed UTF-8 encoding. In this case study, AAD also includes `object_version` to bind the ciphertext to the exact data version and help detect rollback. Avoid unescaped delimiter concatenation because two distinct input sets can yield the same string.

## 8. Overall Architecture

```mermaid
flowchart LR
    U[User / API client] --> A[Authentication + tenant authorization]
    A --> S[Java document service]
    S --> P[Key policy resolver]
    P --> K[KMS/HSM]
    S --> E[AEAD encryption/decryption]
    E --> O[Object storage: ciphertext]
    S --> M[Metadata DB: wrapped DEK + context]
    K --> L[Provider audit events]
    S --> L2[Application audit]
    O --> B[Encrypted backup]
    M --> B
```

Encryption and decryption flows run inside the application service's data plane. The key policy resolver maps the authenticated tenant to a KEK reference; clients cannot choose arbitrary key ARNs. KMS/HSM handles DEK protection operations, while Java uses the DEK for AES-GCM. The database holds only wrapped DEKs and metadata; object storage holds only ciphertext.

The control plane manages KEK lifecycles, key policies, tenant mappings, rotation, approvals, and audits. Do not grant runtime workloads permission to create/delete key policies or change KEK owners/purposes.

## 9. Document Encryption Flow

The encryption process is designed with the following steps:

1. The API authenticates the caller and derives the tenant from verified identity.
2. The authorization layer checks whether the caller is allowed to create or update the object in that tenant.
3. The service assigns a stable `objectId` and resolves the KEK reference from the authoritative key inventory.
4. Construct the KMS encryption context from tenant ID, object ID, object version, purpose, environment, and format version.
5. Call KMS/HSM to generate a DEK; receive the plaintext DEK in memory and the wrapped DEK.
6. Generate a 96-bit nonce with a CSPRNG.
7. Canonicalize AAD from the defined immutable fields.
8. Encrypt plaintext with AES-256-GCM; obtain ciphertext and authentication tag.
9. Write object ciphertext and metadata containing wrapped DEK, nonce, key reference, and context/AAD versions.
10. Commit object metadata and upload state consistently; clear in-memory DEK copies to the extent controllable by the application.
11. Emit an audit event with key reference, object reference, operation, principal, and outcome; never log DEKs or plaintext.

If object storage and the database do not share a distributed transaction, use an upload state machine: `PENDING` → `CIPHERTEXT_STORED` → `METADATA_COMMITTED` → `ACTIVE`. A reconciliation job cleans up orphaned objects or missing metadata. Never expose an object as ready to read until both ciphertext and wrapped DEK are fully committed.

## 10. Document Decryption Flow

1. Authenticate the caller and derive the tenant from server-side identity.
2. Verify the caller has permission to read the specific object.
3. Read metadata and ciphertext; confirm tenant/object references match the request.
4. Resolve the KEK reference against inventory and policy rather than blindly trusting the key reference in the record.
5. Reconstruct the exact KMS encryption context from immutable metadata (including object version) and the authenticated tenant.
6. Call KMS/HSM to unwrap the wrapped DEK; reject if context mismatches or key is unauthorized.
7. Reconstruct canonical AAD according to `aadVersion` and verified metadata.
8. Use AES-GCM to verify the tag and decrypt the ciphertext.
9. Release plaintext only after the authentication tag is verified.
10. Clear the DEK from application buffers where controllable and audit the outcome.

Never stream partial plaintext over the network before the GCM tag is verified. With streaming libraries that might emit plaintext prior to `doFinal` tag verification, buffer the data or use a chunked AEAD protocol that authenticates each chunk and a manifest. When decryption fails, return no partial data to the caller.

## 11. Data Model for Ciphertext and Wrapped DEK

A minimal metadata record may contain:

| Field | Meaning |
|---|---|
| `tenant_id` | Tenant owning the object |
| `object_id` | Stable object identifier |
| `object_version` | Encrypted data version |
| `format_version` | Envelope format version |
| `cipher_suite` | For example `AES-256-GCM` |
| `nonce` | GCM nonce, 12 bytes per chosen profile |
| `ciphertext_ref` | Ciphertext location in object storage |
| `wrapped_dek` | DEK wrapped by KMS/HSM |
| `kek_ref` | Immutable reference to KEK/provider key |
| `kms_context_version` | Version of encryption context construction rules |
| `aad_version` | Version of AAD construction rules |
| `tag_length` | Authentication tag length per profile |
| `created_at` | Creation timestamp |
| `rotation_state` | Migration/rewrap status if applicable |

Never store `plaintext_dek`, raw KEKs, or secret tokens in the database. `wrapped_dek` may be stored next to ciphertext; while not secret like a plaintext DEK, its integrity and access still need protection because an attacker could replace, delete, or replay older copies.

### 11.1. SQL Schema Example

```sql
CREATE TABLE encrypted_object (
    tenant_id              VARCHAR(80)  NOT NULL,
    object_id              VARCHAR(120) NOT NULL,
    object_version         BIGINT       NOT NULL,
    format_version         SMALLINT     NOT NULL,
    cipher_suite           VARCHAR(40)  NOT NULL,
    nonce                  VARBINARY(12) NOT NULL,
    tag_length             SMALLINT     NOT NULL,
    wrapped_dek            BLOB         NOT NULL,
    kek_ref                VARCHAR(500) NOT NULL,
    kms_context_version    SMALLINT     NOT NULL,
    aad_version            SMALLINT     NOT NULL,
    ciphertext_ref         VARCHAR(1000) NOT NULL,
    rotation_state         VARCHAR(32)  NOT NULL,
    created_at             TIMESTAMP    NOT NULL,
    PRIMARY KEY (tenant_id, object_id, object_version)
);
```

This schema is illustrative; `BLOB`, `VARBINARY`, length limits, and transaction behavior vary by database. Metadata and ciphertext object references can be separated from the main table when using object storage. Tenant/object indexes must not enable cross-tenant queries outside the authorization layer.

## 12. Java: KMS/HSM Abstraction

The application should depend on an internal interface rather than calling provider SDKs directly across business layers. An interface can represent DEK generation/decryption:

```java
import java.util.Map;

interface DataKeyService {
    GeneratedDataKey generateDataKey(
            String kekReference,
            Map<String, String> encryptionContext);

    byte[] decryptDataKey(
            String kekReference,
            byte[] wrappedDataKey,
            Map<String, String> encryptionContext);
}

final class GeneratedDataKey implements AutoCloseable {
    private final byte[] plaintextKey;
    private final byte[] wrappedKey;
    private final String kekReference;

    GeneratedDataKey(byte[] plaintextKey, byte[] wrappedKey, String kekReference) {
        this.plaintextKey = plaintextKey.clone();
        this.wrappedKey = wrappedKey.clone();
        this.kekReference = kekReference;
    }

    byte[] copyPlaintextKey() {
        return plaintextKey.clone();
    }

    byte[] copyWrappedKey() {
        return wrappedKey.clone();
    }

    String kekReference() {
        return kekReference;
    }

    @Override
    public void close() {
        java.util.Arrays.fill(plaintextKey, (byte) 0);
    }
}
```

`GeneratedDataKey` retains a copy of the DEK so the application-owned buffer can be overwritten on close. The provider adapter must carefully handle buffers returned from the SDK and wipe temporary copies where possible. The JVM, JIT, provider, or libraries may create additional copies beyond the application's control; zeroization in Java only reduces the lifetime of application-managed buffers.

## 13. Java: AES-GCM Encryption with a DEK

The following snippet illustrates payload encryption. `CanonicalContext.encodeAad` must be a versioned, length-prefixed canonical implementation with stable encoding; never substitute `Map.toString()` or non-deterministic JSON serialization.

```java
import javax.crypto.Cipher;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Map;

record EncryptedEnvelope(
        byte[] ciphertextAndTag,
        byte[] nonce,
        byte[] wrappedDek,
        String kekReference,
        int aadVersion) {

    EncryptedEnvelope {
        ciphertextAndTag = ciphertextAndTag.clone();
        nonce = nonce.clone();
        wrappedDek = wrappedDek.clone();
    }

    public byte[] ciphertextAndTag() {
        return ciphertextAndTag.clone();
    }

    public byte[] nonce() {
        return nonce.clone();
    }

    public byte[] wrappedDek() {
        return wrappedDek.clone();
    }
}

final class EnvelopeEncryptor {
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;
    private static final int AAD_VERSION = 1;

    private final DataKeyService dataKeyService;
    private final SecureRandom random = new SecureRandom();

    EnvelopeEncryptor(DataKeyService dataKeyService) {
        this.dataKeyService = dataKeyService;
    }

    EncryptedEnvelope encrypt(
            byte[] plaintext,
            String kekReference,
            Map<String, String> kmsContext,
            byte[] canonicalAad) throws GeneralSecurityException {

        try (GeneratedDataKey generated = dataKeyService.generateDataKey(
                kekReference, kmsContext)) {
            byte[] dek = generated.copyPlaintextKey();
            try {
                byte[] nonce = new byte[NONCE_BYTES];
                random.nextBytes(nonce);

                Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
                cipher.init(Cipher.ENCRYPT_MODE,
                        new SecretKeySpec(dek, "AES"),
                        new GCMParameterSpec(TAG_BITS, nonce));
                cipher.updateAAD(canonicalAad);
                byte[] ciphertextAndTag = cipher.doFinal(plaintext);

                return new EncryptedEnvelope(
                        ciphertextAndTag,
                        nonce,
                        generated.copyWrappedKey(),
                        generated.kekReference(),
                        AAD_VERSION);
            } finally {
                Arrays.fill(dek, (byte) 0);
            }
        }
    }
}
```

This is an illustrative core, not a complete KMS adapter. `record` and compact constructors require Java 16 or later. Production code must clone/validate inputs, verify sizes, construct AAD from authenticated metadata, persist the envelope atomically, and ensure no DEK is reused with a duplicate GCM nonce. `ciphertextAndTag` typically appends the tag to ciphertext per JCA provider conventions; if the storage format separates the tag, specify the exact split/join rules in `formatVersion`. Accessors return defensive copies so callers cannot mutate the envelope's internal arrays.

## 14. Java: Decryption and Tag Verification

```java
import javax.crypto.Cipher;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;
import java.security.GeneralSecurityException;
import java.util.Arrays;
import java.util.Map;

final class EnvelopeDecryptor {
    private final DataKeyService dataKeyService;

    EnvelopeDecryptor(DataKeyService dataKeyService) {
        this.dataKeyService = dataKeyService;
    }

    byte[] decrypt(
            EncryptedEnvelope envelope,
            Map<String, String> kmsContext,
            byte[] canonicalAad) throws GeneralSecurityException {

        byte[] dek = dataKeyService.decryptDataKey(
                envelope.kekReference(), envelope.wrappedDek(), kmsContext);
        try {
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.DECRYPT_MODE,
                    new SecretKeySpec(dek, "AES"),
                    new GCMParameterSpec(128, envelope.nonce()));
            cipher.updateAAD(canonicalAad);
            // doFinal verifies the GCM authentication tag before returning plaintext.
            return cipher.doFinal(envelope.ciphertextAndTag());
        } finally {
            Arrays.fill(dek, (byte) 0);
        }
    }
}
```

If the tag is invalid, `doFinal` throws `AEADBadTagException` (a subtype of `BadPaddingException`). The application must reject the entire object, return no partial plaintext, and never bypass tag checks. KMS failures, context mismatches, disabled keys, and tag mismatches should be categorized for monitoring without revealing details to unauthorized callers.

## 15. Authorization Before Calling KMS

Do not treat KMS decryption capability as the sole business authorization check. Before calling KMS, the application must authenticate the user/service and verify tenant, object ownership, purpose, and action.

Control layers:

- User identity establishes who is making the request.
- Application authorization determines whether that user is allowed to read the object.
- Workload identity identifies which service is calling KMS.
- KMS key policy/IAM restricts the service to the proper KEK and operations.
- KMS encryption context binds the wrapped DEK to tenant/object/purpose.
- AES-GCM AAD binds the ciphertext to object metadata.
- Audits record principal, key reference, operation, and outcome.

Never accept `tenantId`, `kekReference`, or `purpose` from the request body as a source of truth. Derive the tenant from verified identity, read object metadata from controlled database records, and resolve the KEK from the key inventory. If record metadata and the caller's tenant do not match, reject before calling KMS.

## 16. KMS/HSM Policies and Separation of Duties

KEKs should be created inside KMS/HSM under approved policies with a dedicated key purpose such as `tenant-document-kek`. Raw KEKs must not be exportable unless required by architecture and permitted by policy.

| Identity | Appropriate Permissions | Should Not Have by Default |
|---|---|---|
| Document runtime | GenerateDataKey/Decrypt on assigned KEKs | Create/destroy keys, modify key policy, export KEK |
| Rotation worker | ReEncrypt/rewrap or specific planned operations | Account-wide admin privileges |
| Key administrator | Manages metadata, policies, and lifecycle per procedure | Self-approve and self-execute destruction |
| Security approver | Approves rotation, disablement, exceptions, or destruction | Unnecessary access to read business plaintext |
| Auditor | Reads audits and evidence | Call decrypt or modify policies |
| Backup operator | Creates/restores backups within scope | Access to raw DEKs/KEKs outside workflow |

For sensitive operations such as disabling a KEK, scheduling deletion, or modifying cross-tenant policies, enforce dual control or independent approval. Schedulers and runtimes use separate workload identities, short-lived credentials, and narrow scopes.

## 17. KEK Rotation: Rewrapping DEKs

When a KEK must be rotated while DEKs and payloads remain trustworthy, the system can rewrap DEKs. Procedure:

1. Create or activate the new KEK version per policy.
2. Transition the key inventory to allow new wraps with the new KEK.
3. Enumerate wrapped DEKs referencing the old KEK, including objects, backups, replicas, and archives.
4. For each object, use KMS/HSM rewrap or unwrap-rewrap via approved APIs.
5. Update `wrapped_dek` and `kek_ref` atomically using a transaction/CAS.
6. Sample-read objects using the new wrapped DEK and verify the AES-GCM tag.
7. Monitor remaining dependencies; transition the old key to unwrap-only/legacy-read per policy if needed.
8. Retire/disable/destroy the old KEK only when no dependencies remain or an approved historical retention decision exists.

Rewrapping does not change the plaintext DEK and does not re-encrypt the payload. If the old KEK was compromised in a way that could have exposed DEKs or allowed an attacker to unwrap them, rewrapping may be insufficient; assess the DEKs and consider generating fresh DEKs and re-encrypting the data.

Some KMS providers support rotating backing key material under the same logical key reference; others require creating a new key object and calling a re-encryption API. Never assume a provider exposes an explicit `keyVersion` or automatically rewraps all wrapped DEKs. Document the exact provider semantics in the adapter and inventory.

## 18. DEK Rotation: Re-Encrypting Payloads

When a DEK is compromised, an algorithm is no longer acceptable, or policy mandates replacing DEKs, re-encrypt payloads:

1. Generate a fresh DEK using KMS/HSM.
2. Read the old ciphertext and unwrap the old DEK under policy/incident approval.
3. Verify the tag and decrypt inside a controlled memory boundary.
4. Encrypt plaintext using the new DEK, fresh nonce, and appropriate AAD version.
5. Persist the new ciphertext, new wrapped DEK, and metadata via transaction/CAS.
6. Verify decryption with the new DEK and compare appropriate integrity/business checksums.
7. Update backups, replicas, archives, and object versions.
8. After dependency clearance, retire/revoke the old DEK per policy.

Never delete old ciphertext before the new ciphertext and backups are verified. For concurrently changing data, use version checks or transactions to prevent re-encrypting a stale snapshot and overwriting newer updates.

## 19. Backup and Disaster Recovery

Backups must include both ciphertext and envelope metadata. Backing up object storage without wrapped DEKs, key references, or AAD/KMS context versions leaves data undecryptable.

A backup set must preserve:

- Ciphertext and object version.
- Wrapped DEK along with KEK reference.
- Nonce, tag/format, AAD version, and KMS context version.
- Key inventory mappings and metadata needed to resolve keys.
- Backup manifest, integrity digest, and timestamp.
- Policies/identities/approvals required to perform a restore.

The DR region must be able to unwrap wrapped DEKs. If a separate KEK is used in DR, establish a workflow to rewrap or create a wrapped copy under the DR KEK and test restores. If using multi-region KMS keys, verify provider semantics, replication state, and audit behavior. Never treat copying ciphertext alone as complete DR.

Restore tests must unwrap wrapped DEKs, verify GCM tags, read sample data, and measure RTO/RPO. For disabled keys or KMS outages, runbooks must define who holds break-glass authority, approvals, and how to restore identity/KMS dependencies.

## 20. Chunked Encryption for Large Documents

For large objects, single-shot AES-GCM encryption may exceed memory bounds or library size limits. When chunking is used, each chunk must be individually authenticated and bound to an object manifest.

Chunk design must specify:

- One DEK per object or dedicated DEKs per chunk/batch.
- Unique nonces under the same DEK; nonces may combine a random prefix with a unique per-object counter.
- AAD containing tenant, object ID, object version, chunk index, total chunks, and format version.
- A manifest containing chunk count, ordering, sizes, and required digests/commitments.
- Verifiers that reject missing chunks, duplicate indexes, reordered chunks, truncation, or chunks spliced from another object.
- Releasing plaintext to consumers only after corresponding chunks and the manifest are validated per protocol.

Do not invent custom nonce derivations or ad-hoc streaming AEAD schemes. Use vetted libraries/protocols with well-defined test vectors. If the provider/library does not support safe chunked AEAD, an object can be split into independent segments each with its own DEK, weighing KMS cost and metadata management.

## 21. Caching, Performance, and KMS Availability

Each decryption typically requires a KMS DEK unwrap and an in-application AES-GCM operation. KMS calls introduce latency, quota consumption, and availability dependencies.

Mitigations:

- Use per-object DEKs to bound blast radius; never cache plaintext DEKs indefinitely.
- If DEK caching is allowed, enforce a short TTL, scope by tenant/object/version, and support invalidation on compromise/revocation.
- Never share DEK caches across tenants or processes outside the same trust boundary.
- Rate-limit and bulkhead KMS calls; retry with backoff on transient errors.
- Never retry infinitely or fail-open when KMS cannot verify authorization.
- Use circuit breakers and alerts when KMS latency or denials spike.
- Explicitly define behavior when KMS is unavailable: serve cached decrypted data within TTL or fail closed.

Caching improves availability but reduces immediate revocation effectiveness. For compromise incidents, have mechanisms to purge caches, restart workloads, or revoke sessions to clear retained DEKs. No single TTL fits all data; owners must balance latency, risk, and operational needs.

## 22. Auditing and Monitoring

Audits should capture sufficient metadata for investigation without logging secrets:

- Principal/workload identity and tenant reference.
- Object ID or pseudonymous reference.
- KEK reference and operation (`GenerateDataKey`, `Decrypt`, `ReEncrypt`, etc.).
- KMS encryption context version, policy version, and request ID.
- Outcome, reason code, latency, and timestamp.
- Rotation run ID, approval/change ticket, and provider operation ID.

Never log plaintext DEKs, KEKs, passwords, tokens, or document contents. KMS encryption contexts often appear in audit logs; include only non-secret values. Audit logs must be shipped to an independent system with retention, integrity protection, and access reviews.

Metrics should track `GenerateDataKey`/`Decrypt` counts, decrypt denials, context mismatches, GCM tag failures, KMS latency, throttling, orphaned wrapped DEKs, keys approaching expiration, rotation backlogs, and restore test failures. Alert when a workload spikes in decrypts or accesses multiple tenants outside baseline.

## 23. Key Compromise and Incident Response

Distinguish between types of exposed material:

| Incident | Primary Actions |
|---|---|
| Wrapped DEK exposed with ciphertext | Assess whether attacker has KEK/KMS access; wrapped DEK itself is not plaintext DEK |
| Plaintext DEK exposed | Generate new DEK and re-encrypt affected payloads; inspect plaintext/caches/backups |
| KEK/KMS authorization compromised | Contain identity/policy, investigate all potentially unwrapped DEKs, rotate KEK, and assess re-encryption |
| Workload identity exposed | Revoke credentials/sessions, tighten policies, review decrypted objects/tenants |
| Ciphertext/AAD tampered | GCM tag must fail; investigate tampering source and restore valid copy |
| Backup exposed | Check wrapped DEKs, KEK access, backup identity, and restore/rotation capability |

When compromise is suspected, preserve audits and metadata dependencies before altering state if doing so does not elevate risk. Disabling a KEK may render all tenant data unreadable; containment decisions must weigh blast radius and runbooks. After rotation, verify old credentials/keys are no longer used and all copies requiring remediation are inventoried.

## 24. Architecture Decisions and Trade-Offs

| Decision | Choice in Case Study | Rationale / Trade-off |
|---|---|---|
| Data cipher | AES-256-GCM | AEAD combines confidentiality and integrity; requires proper nonce management |
| DEK scope | One DEK per object version | Bounds blast radius and simplifies nonces; increases wrapped DEK count |
| KEK scope | One KEK per tenant/environment/region | Strong tenant isolation; requires automation and quota planning |
| Key custody | KEK in KMS/HSM | Raw KEK stays out of application; depends on provider availability |
| Context | Versioned KMS context and AES-GCM AAD | Binds DEK/payload to tenant/object; requires stable canonicalization |
| Storage | Ciphertext in object store, wrapped DEK in metadata DB | Easy handling of large objects; metadata must stay consistent |
| Rotation | KEK rotation via rewrap; DEK compromise via re-encrypt | Cuts migration cost when only changing KEK; DEK compromise requires payload processing |
| DR | Wrapped DEK with tested unwrap path in DR region | Improves recoverability; requires key mapping/replication management |
| Caching | Very short plaintext DEK cache or none per risk tier | Reduces exposure; increases KMS latency |

No choice is optimal at every scale. As tenant counts grow sharply, key-per-tenant may hit quotas/costs; sharing KEKs requires accepting a larger blast radius and strengthening authorization/context controls. Decisions must be grounded in threat model, isolation requirements, provider limits, and operational cost.

## 25. Testing the Design

The test plan must cover cryptography, authorization, storage, lifecycle, and failure handling.

| Category | Test Case | Expected Result |
|---|---|---|
| Positive | Encrypt then decrypt with valid tenant/object | Exact plaintext returned |
| Integrity | Modify one byte of ciphertext or tag | GCM verification fails |
| AAD | Change tenant ID/object ID/purpose | Decryption rejected |
| KMS context | Supply different context when unwrapping DEK | KMS rejects |
| Tenant isolation | Tenant A requests tenant B's object/key | Authorization rejects before KMS |
| Key reference | Swap KEK reference for another key | KMS/context or GCM verification fails |
| Metadata | Swap wrapped DEKs between two objects | Context/AAD mismatch and reject |
| Nonce | Reuse nonce under the same DEK | Tests/property checks detect design violation |
| KEK rotation | Rewrap DEK with new KEK | Old ciphertext still decrypts using new wrapped DEK |
| DEK rotation | Re-encrypt with new DEK | New ciphertext readable; old key restricted per policy |
| Backup/DR | Restore ciphertext + metadata + key dependency | Decrypt/verify succeeds in DR |
| KMS outage | KMS timeout or throttling | Bounded retries or fail closed per policy |
| Key disabled | KEK disabled | Operation rejected and audited |
| Authorization | Workload lacks Decrypt permission | KMS/IAM denies |
| Audit | Decryption succeeds/fails | Event emitted without plaintext DEK |
| Race | Concurrent rotation and write | Transaction/CAS loses no updates |
| Rollback | Restore stale metadata or replay object version | Version/manifest policy detects or rejects |

Beyond unit tests with a fake KMS adapter, run integration tests against a KMS/HSM sandbox to verify encryption context, key policies, response formats, quotas, rotation, and provider semantics. Never use production KEKs or real data in automated tests.

## 26. End-to-End Operational Scenario

A sample lifecycle for a new tenant:

1. Provisioning service validates the tenant request and creates a KEK in KMS from an approved template.
2. Key inventory records key reference, owner, purpose, environment, region, policy version, and rotation due date.
3. Workload identity is granted least-privilege permissions on the tenant's KEK.
4. On document upload, the application authorizes the caller, calls `GenerateDataKey`, encrypts with AES-GCM, and saves the envelope.
5. On download, the application authorizes the object, unwraps the wrapped DEK with matching context, and verifies the GCM tag before returning plaintext.
6. Audit pipeline logs operations and outcomes; monitoring detects anomalous patterns.
7. When due, the rotation scheduler creates a new KEK version, batch-rewraps wrapped DEKs, and verifies the data.
8. Backup/DR is tested with the corresponding key references and wrapped DEKs.
9. When the tenant terminates, data retention/legal holds are checked; only after dependency clearance is the KEK disabled/destroyed per approval workflow.

```mermaid
sequenceDiagram
    participant App as Java service
    participant KMS as KMS/HSM
    participant DB as Metadata DB
    participant Store as Object storage
    App->>KMS: GenerateDataKey(KEK, encryptionContext)
    KMS-->>App: plaintext DEK + wrapped DEK
    App->>App: AES-GCM encrypt(plaintext, AAD, nonce)
    App->>Store: Store ciphertext
    App->>DB: Store wrapped DEK + key ref + context/AAD versions
    App->>DB: Read authorized envelope metadata
    App->>KMS: Decrypt(wrapped DEK, same encryptionContext)
    KMS-->>App: plaintext DEK
    App->>Store: Read ciphertext
    App->>App: AES-GCM verify tag + decrypt with same AAD
    App-->>App: Return plaintext only after tag verification
```

## 27. Production Checklist

Before taking the design to production, confirm:

- [ ] Threat model covers database dumps, backup theft, compromised workloads, insiders, and provider outages.
- [ ] DEK/KEK hierarchy, purpose, owner, and tenant boundaries are defined.
- [ ] KEKs are kept inside KMS/HSM; raw KEKs are absent from application configuration.
- [ ] AES-GCM profile, nonce uniqueness, tag length, and AAD version are fixed.
- [ ] KMS encryption context is reconstructed identically on decryption and omits unnecessary secrets/PII.
- [ ] Tenant/object authorization occurs before calling KMS.
- [ ] Wrapped DEK, key reference, nonce, ciphertext, and metadata are persisted consistently.
- [ ] Java buffer/DEK lifetime is bounded; plaintext is emitted only after tag verification.
- [ ] Workload identities and KMS policies follow least privilege with separation of duties.
- [ ] KEK rotation has a rewrap workflow and dependency inventory.
- [ ] DEK compromise has a dedicated re-encryption workflow.
- [ ] Backup/DR preserves ciphertext, wrapped DEK, context/AAD versions, and key dependencies.
- [ ] KMS outages, throttling, caching, and break-glass access have runbooks.
- [ ] Audits log operation, principal, key reference, context version, and outcome without secrets.
- [ ] Tests cover tenant isolation, tampering, context mismatch, rotation, restore, races, and rollback.
- [ ] Retention, legal hold, revocation, and destruction processes exist for offboarding tenants.
- [ ] Provider quotas, key limits, regional behavior, and API semantics are verified.

## 28. Case Study Conclusion

Envelope encryption design separates data encryption keys from key-wrapping keys. In this case study, each object version has its own DEK for AES-256-GCM encryption; the DEK is wrapped by a tenant-scoped KEK managed inside KMS/HSM. KMS encryption context binds the wrapped DEK to tenant/object/purpose, while AES-GCM AAD binds the ciphertext to application metadata.

The design is secure only when authorization, key policies, inventory, rotation, backup/recovery, and auditing work together. KEK rotation can typically rewrap DEKs; DEK compromise usually requires re-encrypting payloads. Old keys are retired only after data, backups, replicas, and archives have no remaining unresolved dependencies. With negative testing for tenant isolation, AAD/context tampering, provider failures, and restores, envelope encryption becomes an operable, auditable architecture rather than just an AES call in application code.
