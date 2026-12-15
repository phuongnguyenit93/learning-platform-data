# Designing KMS Integration

## 1. Case Study Context

An enterprise document management platform serving multiple customers (multi-tenant document service) needs to encrypt documents before storing them in object storage. Each tenant has its own data, the application runs across multiple Java instances, and documents must be read and written continuously. The operations team wants centralized key management, visibility into key usage, and the ability to rotate keys without redeploying the entire application.

The design must integrate a Key Management Service (KMS) to protect encryption keys. KMS holds higher-tier keys that protect data keys; the application uses data keys only briefly to encrypt or decrypt content. This scenario demonstrates how to unify KMS, envelope encryption, Java Cryptography Architecture (JCA), IAM, metadata, auditing, and operational procedures into a cohesive architecture.

### Business Requirements

- Every document is encrypted before storage.
- Data from one tenant must never be decrypted under another tenant's context.
- The service can still open older documents after deploying new application versions or rotating KEKs.
- Operators can identify the key, version, owner, and operation history for a document.
- Key usage permissions follow workload identity and least privilege.
- The system never stores plaintext key material in databases, object storage, source code, or logs.
- During temporary KMS unavailability, the system fails in a controlled manner and never falls back to unapproved standby keys.
- Recoverability, rotation, tenant isolation, and auditing can be tested.

### Design Assumptions

The case study uses a KMS whose APIs provide data key generation, data key decryption/unwrapping, key policy management, and audit event recording. The Java portion illustrates concretely with AWS SDK for Java 2.x and JCA AES-GCM; architectural concepts apply to other KMS providers, though API names, rotation semantics, encryption context, IAM permissions, and failover mechanisms must be verified against the actual provider.

## 2. Asset and Threat Analysis

### Assets to Protect

| Asset | Value | Protection Requirements |
|---|---|---|
| Plaintext documents | Customer business content. | Returned only to authenticated principals authorized for the tenant/document. |
| Data Encryption Key (DEK) | Directly encrypts each document. | Generated randomly; exists in plaintext in memory only for the needed duration. |
| Key Encryption Key (KEK) | KMS key wrapping/unwrapping DEKs. | Non-exportable; policies restrict principals and operations. |
| Wrapped DEK | DEK protected by KMS. | Stored beside ciphertext; unusable without the right KMS key and context. |
| Encryption metadata | Key ID, version, nonce, algorithm, tenant/object context. | Integrity-protected, schema-versioned, contains no secrets. |
| KMS identity and policies | Determines who can use or administer keys. | Least privilege, separating usage from administration. |
| Audit records | Evidence of cryptographic and administrative actions. | No key material logged; protected against tampering and unauthorized access. |

### Primary Threats

1. Attacker obtains a copy of the database or object storage and attempts offline document decryption.
2. A malicious tenant tampers with tenant IDs or object metadata to request decryption of another tenant's data.
3. A compromised application abuses broad KMS permissions to decrypt data in bulk.
4. DEKs leak via heap dumps, logs, exceptions, crash reports, or caches.
5. KEKs are disabled, mistakenly deleted, or lose access permissions, leaving historical data unreadable.
6. Unsynchronized rotation across KMS, metadata, and application renders some documents unreadable.
7. KMS outages or throttling disrupt encryption/decryption operations.
8. Overprivileged operators alter policies, issue grants, or destroy keys.

The design must mitigate risk across multiple layers. KMS protects KEKs and gates DEK unwrapping; the application authenticates users and enforces document-level authorization; AEAD protects ciphertext integrity; audits and monitoring detect anomalous behavior.

## 3. Proposed Architecture

~~~text
                  User / API Client
                         |
                         v
                Authentication + AuthZ
                         |
                         v
                Document Service (Java)
                  |              |
          Encrypt/Decrypt      Metadata
                  |              |
                  v              v
             KMS Client      Database / Object Store
                  |
                  v
             Cloud KMS
          (KEK non-exportable)
                  |
          GenerateDataKey / Decrypt
                  |
                  v
          Wrapped DEK + Plain DEK
                  |
                  v
          JCA AES-256-GCM
                  |
                  v
          Ciphertext + nonce + tag

       KMS Audit / Application Audit / SIEM
                         |
                         v
                  Monitoring & Alert
~~~

Components:

- **Document Service:** verifies identity, checks document access permissions, calls KMS, and runs AES-GCM.
- **KMS:** holds non-exportable KEKs, generates DEKs, wraps/unwraps DEKs, and logs operations.
- **Metadata Registry:** stores key ID, wrapped DEK, algorithm, nonce, schema version, tenant/object references, and state.
- **Object Storage:** stores only ciphertext alongside metadata needed for decryption.
- **IAM/Key Policy:** restricts which workloads can call `GenerateDataKey` or `Decrypt` on specific keys.
- **Audit/SIEM:** ingests events from KMS and the application to detect anomalous decrypts, policy changes, or rotation failures.

KMS does not need to receive entire documents. The application encrypts data using DEKs; KMS protects only the DEKs. Thus, traffic sent to KMS stays small and the application can process large files without calling KMS per block, depending on DEK scoping and data format.

## 4. Selecting the Key Model and Tenant Isolation

### Envelope Encryption

The design employs a two-tier key hierarchy:

- KEKs are created and kept inside KMS.
- DEKs are randomly generated per document or defined data scope.
- DEKs encrypt plaintext via AES-256-GCM.
- KMS returns a short-lived plaintext DEK and a wrapped DEK.
- The application persists the wrapped DEK with ciphertext, clearing the plaintext DEK upon completion.

~~~text
                    KMS KEK
                       |
                 Wrap / Unwrap
                       |
                +------+------+
                |             |
          Plaintext DEK   Wrapped DEK
                |             |
                v             v
          AES-256-GCM     Persist with
                |          ciphertext
                v
           Ciphertext
~~~

Benefits of envelope encryption:

- KEKs never leave KMS.
- DEKs can be unique per document, limiting blast radius if one DEK is exposed.
- KMS handles small key material rather than full document contents.
- KEKs can be rotated by rewrapping DEKs while DEKs and ciphertexts remain safe.
- KMS permissions can be scoped by tenant, purpose, and workload.

### One Shared KEK or Per-Tenant KEKs?

| Option | Pros | Trade-offs |
|---|---|---|
| Shared KEK across tenants, bound by encryption context | Fewer key resources, simpler operations, lower management cost. | Requires strict context and authorization controls; policy errors can affect multiple tenants. |
| Dedicated KEK per tenant | Better isolation, easier per-tenant disablement or rotation, narrower blast radius. | More key resources, policies, quotas, and lifecycle overhead. |
| KEK per tenant group or data classification | Balances isolation and cost. | Requires mapping management and avoiding overly broad group keys. |

In this case study, choose dedicated per-tenant KEKs for tenants with high isolation requirements. Smaller tenants may share classification-scoped KEKs if threat models and contracts allow. Never share KEKs between production and non-production.

Encryption context is non-secret metadata bound by KMS to encryption/decryption operations—for instance, tenant ID, purpose, and environment. With AWS KMS symmetric encryption, context is authenticated as additional authenticated data and must match on `Decrypt`. Context does not replace application authorization; if a principal holds broad decrypt permissions and chooses context freely, it could try other contexts. Bind context conditions in key policies/IAM where supported, and derive the tenant from authenticated identity.

Never place PII, document content, emails, or secrets inside encryption context because context can appear in KMS audit logs and telemetry.

## 5. Storage Data Format

Each document is persisted as a schema-versioned envelope:

~~~json
{
  "format_version": 1,
  "tenant_id": "tenant-042",
  "object_id": "doc-9812",
  "algorithm": "AES-256-GCM",
  "nonce": "<base64-encoded-12-byte-nonce>",
  "ciphertext": "<base64-encoded-ciphertext-and-tag>",
  "encrypted_data_key": "<base64-encoded-wrapped-DEK>",
  "kms_key_id": "<stable-key-id-or-arn>",
  "kms_key_version": "<provider-version-if-available>",
  "kms_context": {
    "tenant_id": "tenant-042",
    "purpose": "document-encryption",
    "environment": "production"
  },
  "aad_version": 1
}
~~~

This structure is illustrative. In real systems, metadata may live in a database while ciphertext lives in object storage, linked by object ID or content hash.

Principles:

- Store a stable key ID, not merely an alias that can be repointed to another key.
- Store the wrapped DEK and format version so the application knows how to open older data.
- Nonces must be unique per encryption under the same DEK when using GCM.
- Persist enough information to reconstruct KMS encryption context and AEAD AAD accurately.
- Never store plaintext DEKs or KEKs.
- Validate metadata structure, sizes, and allowlists before calling KMS.
- Never trust the tenant ID inside a record without matching it against the authenticated principal.

In this example, the GCM tag is appended to ciphertext as returned by JCA. If a system stores the tag separately, specify format and length explicitly in the schema.

## 6. Permissions and Key Policies

Separate key usage privileges from key administration:

| Principal | Required Permissions | Should Not Have |
|---|---|---|
| Document service runtime | `GenerateDataKey` and `Decrypt` on KEKs in workload scope. | `CreateKey`, `ScheduleKeyDeletion`, alter key policies, export KEK. |
| KMS/key administrator | Create keys, modify policies, configure rotation, manage lifecycle states. | Automatic access to read business documents or receive unnecessary plaintext DEKs. |
| Security auditor | View metadata and audit events. | `GenerateDataKey`, `Decrypt`, or modify policies. |
| Recovery operator | Perform restores under approval/quorum. | Standing unrestricted access across all keys. |
| CI/CD deployment identity | Deploy service configs and approved key ID references. | Decrypt production data or export key material. |

The document service should hold permissions only on the exact key ARNs or key resources required. Avoid wildcards across all keys in an account. When using per-tenant KEKs, manage tenant-to-key mappings in an audited server-side registry.

In AWS KMS, these illustrative operations correspond to `kms:GenerateDataKey` and `kms:Decrypt`. Encryption context conditions can be enforced in IAM/key policies, though exact syntax and scope must be tested against the actual key type and APIs. Never copy sample policies blindly without verifying principals, accounts, regions, and conditions.

An illustrative logical policy for a dedicated `tenant-042` KEK can constrain both resource and context:

~~~json
{
  "Effect": "Allow",
  "Action": [
    "kms:GenerateDataKey",
    "kms:Decrypt"
  ],
  "Resource": "arn:aws:kms:region:account-id:key/key-id",
  "Condition": {
    "StringEquals": {
      "kms:EncryptionContext:tenant_id": "tenant-042",
      "kms:EncryptionContext:purpose": "document-encryption",
      "kms:EncryptionContext:environment": "production"
    }
  }
}
~~~

This statement is illustrative and belongs inside a complete policy with principals, account boundaries, and administrative controls. If one KEK serves multiple tenants, `tenant_id` cannot be hardcoded like this; design dynamic conditions compatible with IAM/provider capabilities while still enforcing authorization in the application. Caller-supplied encryption context restricts access only when the principal cannot arbitrarily supply a different context to bypass scope.

## 7. Document Encryption Flow

When a user uploads a document:

1. The API authenticates the user and derives the tenant from a trusted identity/session.
2. The authorization layer verifies the user can create/update that document.
3. The document service retrieves the KEK ID from the registry for the tenant and environment.
4. The service builds the encryption context containing tenant ID, purpose, and environment.
5. The service calls KMS `GenerateDataKey` requesting AES-256.
6. KMS returns the plaintext DEK and wrapped DEK.
7. The service generates a fresh nonce, encrypts plaintext with AES-256-GCM, and attaches AAD binding tenant/object/schema.
8. The service persists ciphertext, nonce, wrapped DEK, key ID, and metadata.
9. The service confirms storage succeeded and clears the DEK buffer where controllable.
10. Audits log key ID, tenant reference, operation, request ID, and outcome without logging key material.

If ciphertext storage succeeds but metadata persistence fails, the object must not be published as a complete document. Use transactions or staging/commit states to avoid half-written records. Retries must carry an idempotency key to prevent creating duplicate documents or unintended DEKs.

Application-level idempotency does not guarantee that KMS's `GenerateDataKey` API accepts an idempotency token. If a request times out after KMS processed it and the response is lost, a retry may generate a different DEK. Workflows should persist request/correlation IDs, distinguish ambiguous outcomes from definitive failures, and commit only one envelope. Unchosen DEKs/wrapped DEKs from orphaned attempts become orphaned data; never log plaintext DEKs to trace them. Verify provider/API idempotency capabilities before designing retries.

## 8. Document Decryption Flow

When a user reads a document:

1. The API authenticates the user and derives the tenant.
2. The authorization layer verifies read permission on the object before calling KMS.
3. The service loads the envelope and confirms tenant/object mappings.
4. The service validates format version, algorithm, nonce length, wrapped DEK, and key ID against allowlists.
5. The service reconstructs encryption context and AAD from verified metadata.
6. The service calls KMS `Decrypt` to unwrap the DEK.
7. JCA uses the DEK to perform AES-GCM decryption and verify the authentication tag.
8. Plaintext is returned only after tag verification succeeds.
9. Clear DEK buffers per runtime capability and audit the outcome.

Never send plaintext to the caller before verifying the GCM tag. For large data or streaming, use a chunked format authenticating each chunk or a well-specified streaming AEAD protocol; never release unauthenticated plaintext. Define nonces, sequence numbers, AAD, and anti-reordering/anti-truncation rules per chunk.

If KMS returns authorization errors, context mismatches, or key unavailable errors, never try another KEK randomly. Categorize errors internally and audit appropriately; external responses must not leak sensitive details about key IDs or other tenants.

## 9. Java Example: Generating a DEK and Encrypting with AES-GCM

This example uses AWS SDK for Java 2.x and JCA. The AWS SDK KMS dependency must be declared in the application build; the KMS client should be reused and closed on service shutdown.

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Map;
import javax.crypto.Cipher;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

import software.amazon.awssdk.services.kms.KmsClient;
import software.amazon.awssdk.services.kms.model.DataKeySpec;
import software.amazon.awssdk.services.kms.model.GenerateDataKeyRequest;
import software.amazon.awssdk.services.kms.model.GenerateDataKeyResponse;

public final class DocumentEncryption {
    private static final int NONCE_LENGTH = 12;
    private static final int TAG_LENGTH_BITS = 128;
    private static final SecureRandom RANDOM = new SecureRandom();

    private final KmsClient kms;
    private final String kekId;

    public DocumentEncryption(KmsClient kms, String kekId) {
        this.kms = kms;
        this.kekId = kekId;
    }

    public EncryptedDocument encrypt(
            String tenantId,
            String objectId,
            byte[] plaintext) throws Exception {

        Map<String, String> kmsContext = Map.of(
                "tenant_id", tenantId,
                "purpose", "document-encryption",
                "environment", "production");

        GenerateDataKeyRequest request =
                GenerateDataKeyRequest.builder()
                        .keyId(kekId)
                        .keySpec(DataKeySpec.AES_256)
                        .encryptionContext(kmsContext)
                        .build();

        GenerateDataKeyResponse response =
                kms.generateDataKey(request);

        byte[] dataKey = response.plaintext().asByteArray();
        byte[] wrappedDataKey =
                response.ciphertextBlob().asByteArray();

        try {
            byte[] nonce = new byte[NONCE_LENGTH];
            RANDOM.nextBytes(nonce);

            byte[] aad = buildAad(tenantId, objectId, 1);
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            SecretKeySpec key = new SecretKeySpec(dataKey, "AES");
            cipher.init(
                    Cipher.ENCRYPT_MODE,
                    key,
                    new GCMParameterSpec(TAG_LENGTH_BITS, nonce));
            cipher.updateAAD(aad);

            byte[] ciphertextAndTag = cipher.doFinal(plaintext);
            return new EncryptedDocument(
                    nonce, ciphertextAndTag, wrappedDataKey,
                    kekId, kmsContext, 1);
        } finally {
            Arrays.fill(dataKey, (byte) 0);
        }
    }

    private static byte[] buildAad(
            String tenantId, String objectId, int formatVersion) {
        byte[] tenant = tenantId.getBytes(StandardCharsets.UTF_8);
        byte[] object = objectId.getBytes(StandardCharsets.UTF_8);
        return ByteBuffer.allocate(
                        Integer.BYTES + tenant.length
                                + Integer.BYTES + object.length
                                + Integer.BYTES)
                .putInt(tenant.length)
                .put(tenant)
                .putInt(object.length)
                .put(object)
                .putInt(formatVersion)
                .array();
    }

    public record EncryptedDocument(
            byte[] nonce,
            byte[] ciphertextAndTag,
            byte[] wrappedDataKey,
            String keyId,
            Map<String, String> kmsContext,
            int formatVersion) {
    }
}
~~~

This example focuses on the encryption flow. Production code must validate inputs and document sizes, obtain tenant/environment from the security context rather than trusting callers, use versioned canonical AAD serialization with fixed encoding, handle KMS errors, persist metadata/ciphertext transactionally or via staging, and avoid exposing byte arrays beyond needed scope.

Filling `dataKey` clears only the byte array copy extracted by application code. SDK response objects, providers, JIT, or the garbage collector may retain other copies in memory; Java cannot guarantee absolute zeroization. `SecretKeySpec` may also copy key bytes internally. Minimize lifetime and copy count, restrict heap dumps, avoid logging sensitive objects, and consider HSM/provider-backed designs when stricter memory protection is required.

`EncryptedDocument` in the example is a simple record and does not protect byte arrays from caller mutation. Production should use immutable value objects with defensive copies on input and output.

## 10. Java Example: Unwrapping a DEK and Decrypting

When reading a document, the service reconstructs context from the authenticated tenant and validated metadata:

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.Map;
import javax.crypto.Cipher;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

import software.amazon.awssdk.core.SdkBytes;
import software.amazon.awssdk.services.kms.KmsClient;
import software.amazon.awssdk.services.kms.model.DecryptRequest;

public final class DocumentDecryption {
    private static final int TAG_LENGTH_BITS = 128;

    private final KmsClient kms;

    public DocumentDecryption(KmsClient kms) {
        this.kms = kms;
    }

    public byte[] decrypt(
            String tenantId,
            String objectId,
            byte[] nonce,
            byte[] ciphertextAndTag,
            byte[] wrappedDataKey,
            String keyId) throws Exception {

        Map<String, String> kmsContext = Map.of(
                "tenant_id", tenantId,
                "purpose", "document-encryption",
                "environment", "production");

        DecryptRequest request = DecryptRequest.builder()
                .ciphertextBlob(SdkBytes.fromByteArray(wrappedDataKey))
                .keyId(keyId)
                .encryptionContext(kmsContext)
                .build();

        byte[] dataKey = kms.decrypt(request)
                .plaintext()
                .asByteArray();

        try {
            byte[] aad = buildAad(tenantId, objectId, 1);
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(
                    Cipher.DECRYPT_MODE,
                    new SecretKeySpec(dataKey, "AES"),
                    new GCMParameterSpec(TAG_LENGTH_BITS, nonce));
            cipher.updateAAD(aad);

            // doFinal verifies the GCM tag before returning plaintext.
            return cipher.doFinal(ciphertextAndTag);
        } finally {
            Arrays.fill(dataKey, (byte) 0);
        }
    }

    private static byte[] buildAad(
            String tenantId, String objectId, int formatVersion) {
        byte[] tenant = tenantId.getBytes(StandardCharsets.UTF_8);
        byte[] object = objectId.getBytes(StandardCharsets.UTF_8);
        return ByteBuffer.allocate(
                        Integer.BYTES + tenant.length
                                + Integer.BYTES + object.length
                                + Integer.BYTES)
                .putInt(tenant.length)
                .put(tenant)
                .putInt(object.length)
                .put(object)
                .putInt(formatVersion)
                .array();
    }
}
~~~

The example omits authorization and validation to focus on cryptographic operations. Before calling KMS, the application must verify the user has read access to the object and that the tenant ID from verified identity matches the record's tenant. Never take tenant context from the request body alone. Validate that nonce is 12 bytes, ciphertext contains a full tag, format version is supported, and key ID belongs to the valid registry.

In AES-GCM, if the tag is invalid, `doFinal` throws an authentication exception (typically `AEADBadTagException`). The application must reject the data and return no plaintext. Never catch the exception and proceed with unauthenticated partial plaintext.

## 11. KEK and DEK Rotation

Rotation must distinguish replacing a KEK from replacing a DEK:

### KEK Rotation

When a KEK needs rotation, DEKs and ciphertexts can stay unchanged if DEKs remain uncompromised. Procedure:

1. Create or activate the new KEK version.
2. Verify policies and permissions for using the new version.
3. Rewrap wrapped DEKs via KMS `ReEncrypt` API or an approved unwrap/rewrap workflow.
4. Update key ID/version and wrapped DEK in metadata.
5. Verify the new DEK unwraps and documents decrypt successfully.
6. Retain the old KEK to open backups or unmigrated records.
7. Retire/destroy the old KEK only after reconciliation confirms zero remaining dependencies.

Some KMS providers support internal key material rotation and automatically select the prior backing version when decrypting older ciphertexts. Other systems require explicit rewrapping or migration. Read provider documentation carefully; never assume automatic rotation means every wrapped DEK was re-encrypted under new material.

### DEK Rotation

For scheduled rotation where old DEKs were not exposed, new DEKs can be generated for new data while keeping old DEKs to read older data. If a DEK is compromised, rewrapping the old DEK is insufficient because the attacker already holds the key material; generate fresh DEKs and re-encrypt plaintext/ciphertext under recovery procedures.

### Versioning

Each envelope must store key ID/version and format version. Never overwrite metadata in ways that break mapping for older data. Support reading multiple versions during transitions while writing only with the active version.

## 12. Resilience, Latency, and Caching

KMS is an external dependency with latency, quotas, throttling, and outage risk. The design must address:

- Reuse KMS clients rather than creating a new client per request.
- Explicit timeouts, bounded retries, exponential backoff, and jitter for transient errors.
- Never retry indefinitely on authorization failures, context mismatches, or invalid keys.
- Circuit breakers and bulkheads so a KMS outage does not exhaust the entire application's thread pool.
- Per-tenant/workload rate limiting and quota monitoring.
- Health checks and alerts for KMS errors.
- During KMS unavailability, never silently fall back to unmanaged local keys.

Do not cache plaintext DEKs by default. If performance mandates caching, define a threat model and concrete bounds:

- Short TTL and bounded entry count.
- Cache keys scoped by tenant, object, and key version; never stretch one DEK past its designed scope.
- Never serialize or persist caches to disk.
- Clear buffers on expiry/eviction to the extent the runtime allows.
- Never use a cache to bypass authorization or policy checks.
- Track lifetimes and usage counts; provide cache purging during revocations or incidents.

Caching KMS clients, connections, and public metadata is far less sensitive than caching plaintext DEKs. Never confuse caching wrapped DEKs with caching plaintext DEKs.

### KMS Outages

When KMS is unavailable:

- New writes: return a controlled error or enqueue safely; never write plaintext as a fallback.
- Decrypts: retry within limits, return a transient error, and do not mark documents corrupted prematurely.
- Never create a new KEK to replace an old KEK during an outage; the new key cannot unwrap existing DEKs.
- With multi-region KMS, verify key replication, key identity, policies, and encryption context before failover.
- Record outage duration, request IDs, and error rates.

## 13. Auditing and Monitoring

Audits should record both KMS operations and business operations:

| Event | Fields to Log |
|---|---|
| `GenerateDataKey` | Principal, key ID, tenant reference, purpose, request ID, outcome, latency. |
| `Decrypt`/`Unwrap` | Principal, key ID, context reference, normalized object reference, outcome, and latency. |
| Policy/Grant change | Actor, policy version, added/removed principals, approval, and timestamp. |
| Rotation/`ReEncrypt` | Old/new key ID/version, processed record count, status, and error count. |
| Denied operation | Principal, operation, key ID, safe deny reason, source workload. |
| KMS outage/throttling | Region, API, error class, retry count, and duration. |

Never log plaintext, DEKs, KEKs, private keys, tokens, or document contents. Encryption context is not secret; include only non-sensitive metadata since providers may record context in audit logs.

Alerts should cover:

- A workload decrypting above baseline or reading many tenants over a short span.
- Unusual spikes in `GenerateDataKey`, indicating loops or API abuse.
- Requests with context mismatches or principals outside policy.
- Key policy changes, grant changes, or key disablement/deletion outside change windows.
- KMS throttling, latency, or error rates exceeding thresholds.
- Old key versions still used for encryption after cutover.
- Records missing key ID/version or failing to map to a KMS key.

## 14. Migrating from Static Keys to KMS

If an application currently uses a static AES key in configuration files, do not swap it abruptly and discard the old key. Migrate in stages:

1. Inventory where the old key is stored, which applications use it, and what data was encrypted with it.
2. Provision KEKs in KMS and configure policies and auditing.
3. Roll out the new envelope format for new writes.
4. Add dual-read: read new data via KMS envelopes and legacy data via a controlled legacy decrypt path.
5. Run a migration worker to read legacy data, decrypt with the old key in an approved environment, generate fresh DEKs, re-encrypt, and save envelopes.
6. Use checkpoints/idempotency so migration can retry without corrupting data.
7. Verify record counts, hash/plaintext fixtures, and migration status.
8. Once zero records depend on the old key, revoke access and destroy the old key per retention/approval.
9. Scrub legacy secrets from configs, CI/CD, obsolete backups, and older deployments.

Never destroy the old key based solely on migration worker counts. Reconcile across the entire database, object store, backups, archives, and replicas.

## 15. Testing the Design

| Category | Scenario | Expected Result |
|---|---|---|
| Functional | Encrypt and decrypt a new document. | Exact plaintext recovered. |
| Integrity | Tamper with ciphertext, nonce, tag, or AAD. | AES-GCM authentication fails; no plaintext returned. |
| Tenant isolation | Tenant A requests to read Tenant B's object. | Authorization rejects before calling KMS. |
| KMS context | Alter tenant/purpose in encryption context. | KMS rejects unwrap or policy denies. |
| IAM | Workload lacks `GenerateDataKey`/`Decrypt` permission. | Request denied and audited. |
| Key policy | Runtime attempts `CreateKey` or `ScheduleKeyDeletion`. | Denied. |
| KEK rotation | Rewrap DEK to new KEK. | Old documents still decrypt; updated metadata stays consistent. |
| DEK rotation | Re-encrypt with new DEK. | New ciphertext valid; old version retained per retention. |
| Failure | KMS timeout/throttling. | Bounded retries, controlled errors, no unsafe fallback. |
| Recovery | Restore key or KMS replica per DR plan. | DEK unwraps and test fixture decrypts successfully. |
| Audit | `GenerateDataKey`, `Decrypt`, and policy changes. | Events include required fields without key material. |
| Performance | Concurrent load across multiple tenants. | Latency, quotas, and thread pools stay within targets. |
| Migration | Retry a partially processed migration batch. | Idempotent; no lost or duplicated data. |

Beyond positive tests, test negative deny paths and metadata errors. A design that only proves valid documents decrypt has not proven tenant isolation or properly bounded KMS permissions.

## 16. Implementation Plan

**Phase 1 – Foundation**

- Create KMS keys per environment and tenant model.
- Configure key policies, IAM roles, and auditing.
- Create metadata schemas and registries.
- Finalize envelope format, AAD, and encryption context.

**Phase 2 – Application Integration**

- Build the KMS adapter and JCA AES-GCM layer.
- Enforce authorization prior to KMS operations.
- Roll out encrypt/decrypt for a pilot set of documents.
- Add metrics, tracing, and audit redaction.

**Phase 3 – Validation**

- Test tenant isolation, tampering, context mismatches, and policy denials.
- Exercise KEK/DEK rotation, KMS outages, and recovery.
- Verify latency, quotas, and concurrency.
- Test rollbacks and reconciliation.

**Phase 4 – Production Rollout**

- Canary by tenant or service group.
- Switch new writes to envelope encryption.
- Monitor errors, latency, KMS usage, and audits.
- Expand in waves after passing criteria.

**Phase 5 – Legacy Retirement**

- Migrate historical data.
- Verify zero remaining dependencies on static keys.
- Revoke permissions, scrub legacy secrets, and archive evidence.

## 17. Design Decisions and Rationale

| Decision | Rationale | Conditions to Monitor |
|---|---|---|
| Envelope encryption | KMS protects KEKs; applications process data with DEKs. | In-memory DEK handling and wrapped key metadata. |
| AES-256-GCM | Provides data confidentiality and integrity. | Nonce uniqueness, tag verification, and AAD versioning. |
| Per-document DEK | Limits blast radius and supports per-object migration. | `GenerateDataKey` costs and wrapped DEK counts. |
| Dedicated KEK for sensitive tenants | Isolates permissions and rotation by tenant. | Quotas, inventory, and multi-key lifecycle overhead. |
| Workload identity | Eliminates long-lived administrative secrets in apps. | IAM trust policies and identity lifecycles. |
| No plaintext DEK caching by default | Minimizes key material lifetime. | KMS latency, throughput, and controlled optimization needs. |
| Audits at both KMS and app | Captures both key operation evidence and business context. | Correlation IDs, redaction, and retention. |
| Versioned envelopes | Preserves readability of older data across rotations/migrations. | Maintaining compatible version mappings, key IDs, and schemas. |

## 18. Pre-Production KMS Integration Checklist

- [ ] KMS keys created in the right accounts/projects and regions.
- [ ] KEKs are non-exportable with clear owners and purposes.
- [ ] IAM/key policies constrain principals, key IDs, and operations.
- [ ] Administrative privileges are separated from runtime workloads.
- [ ] Tenant ID comes from authenticated identity, never trusted from request body.
- [ ] Encryption context and AEAD AAD have stable schemas/versions.
- [ ] DEKs are generated via KMS/CSPRNG and remain in plaintext memory only briefly.
- [ ] AES-GCM nonces are never reused under the same DEK.
- [ ] Zero plaintext DEKs/KEKs or private keys in storage or logs.
- [ ] Decryption enforces authorization before calling KMS.
- [ ] Plaintext is returned only after AEAD tag verification.
- [ ] Envelopes record key IDs/versions and support legacy data.
- [ ] Rotation distinguishes KEK rewrapping from re-encrypting on DEK compromise.
- [ ] Retries, timeouts, circuit breakers, and KMS outage plans are in place.
- [ ] Audits log required events without key material.
- [ ] Tests cover tenant isolation, negative authorization, tampering, recovery, and migration.
- [ ] Inventory, alerts, owners, and runbooks cover the key lifecycle.

## 19. Case Study Conclusion

Secure KMS integration begins with clear boundaries of responsibility: KMS protects and manages KEKs, the application uses DEKs only within needed scope, IAM governs which workloads may operate, and metadata plus audits preserve traceability throughout the lifecycle. For a multi-tenant document service, envelope encryption paired with AES-GCM, encryption context, tenant authorization, and versioned metadata forms a scalable, rotatable architecture.

An integration succeeds only when encryption, decryption, rotation, recovery, auditing, and error handling are all tested. Never treat a working KMS API call as finished; prove the right tenant, right key version, right permissions, and verifiable data recoverability under real operational conditions.
