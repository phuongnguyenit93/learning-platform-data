# KMS – Key Management Service and Storing, Using Cryptographic Keys Securely

A **KMS (Key Management Service)** is a cryptographic key management service providing one or more capabilities such as **key generation, custody and protection of key material, policy enforcement, cryptographic operations, key state/lifecycle management, and audit logging**. Rather than copying an AES key or private key into each application's source code, config, or database, applications reference a **key object inside KMS** and invoke authorized operations via an authenticated API.

Within the **Key storage** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, KMS is a pivotal component connecting symmetric cryptography, asymmetric cryptography, digital signatures, HSMs, envelope encryption, access control, and auditing. A sound KMS design must support the entire lifecycle—**generation → provisioning/registration → storage → usage → rotation → disabling/revocation → destruction**—while reducing impact when access is lost or a workload is compromised.

> **Core distinction:** **A KMS is neither an encryption algorithm nor a guarantee that an application is secure on its own.** KMS can protect KEKs or private keys, yet the application must still enforce data access authorization, use proper algorithms/nonces/AAD, keep secrets out of logs, and handle key compromise. Capabilities around key material custody, non-exportability, HSM backing, rotation, and backups **depend on the provider, key type, and configuration**.

## 1. The Problem KMS Solves

Suppose Billing Service needs to encrypt millions of invoices. If the app embeds a fixed AES key in its JAR:

- Every deployment holds the same **long-lived secret**.
- Anyone with access to the build artifact or config can attempt to extract the key.
- Separating production, staging, and per-tenant keys is difficult.
- When the key leaks, the secret must be replaced across every instance and millions of ciphertexts assessed.
- There is no central governance point to restrict who uses the key or review activity history.
- Backups and restores easily create **uncontrolled key copies**.

KMS shifts the focus from **"the application owns all key bytes"** to **"the application is permitted to request cryptographic operations or key material under policy."**

For example, Billing Service is permitted only to call KMS APIs to **generate and unwrap DEKs for Billing data**; Payment Service is permitted only to request **digital signatures using an approved signing key**; signature verification services need not hold signing permissions.

### 1.1. Primary Objectives

| Objective | What KMS Can Support | What the Application Must Still Do |
| --- | --- | --- |
| **Key protection** | Hold KEK/private keys within a managed boundary and restrict export. | Never hardcode secrets, limit plaintext DEKs in RAM, avoid log leaks. |
| **Access control** | Authenticate principals, enforce IAM/key policies, scope per operation/key. | Verify user authorization for tenant/object/business actions. |
| **Data encryption** | `Encrypt`/`Decrypt` or `GenerateDataKey` depending on API. | Use AEAD, nonces, and AAD properly; persist ciphertexts and metadata. |
| **Digital signatures** | `Sign` with protected private keys when supported by the product. | Validate signed content, issuance authorization, and verifier trust. |
| **Key rotation** | Create new material/versions and update states or aliases. | Handle legacy ciphertexts, rewrap/re-encrypt, migrate consumers. |
| **Auditing** | Log actor, key ID, operation, and outcome when configured. | Never log plaintext/DEKs; correlate with business events. |
| **Recoverability** | HA, backup/restore, or multi-region options per capability. | Define RPO/RTO, dependency inventory, and restore drills. |

**Knowing a key ID does not confer permission to use the key.** However, if a workload receives overly broad `Decrypt` permission, KMS will execute the permitted operation even when the application's caller should not access that data. Both **KMS IAM** and **application authorization** are required.

## 2. What Components Does a KMS Contain?

A real-world KMS typically includes:

1. **Key objects:** resources representing keys, algorithms, usages, owners, versions, and lifecycle states.
2. **Key material custody:** where cryptographic material is generated and protected, potentially backed by HSMs or other provider mechanisms.
3. **Cryptographic operations:** APIs such as `Encrypt`/`Decrypt`, `Wrap`/`Unwrap`, `Sign`/`Verify`, `GenerateDataKey`, or `GenerateRandom` within supported limits.
4. **Access policies:** who may call which operations, on which keys, and under which conditions.
5. **Lifecycle controls:** activate, disable, rotate, retire, schedule deletion, and govern imported key material.
6. **Audit/monitoring:** operation and policy-change logs, plus anomaly alerting.
7. **Availability/recovery controls:** recovery options, privilege segmentation, deployment regions, and replicas per provider capabilities.

~~~mermaid
flowchart TD
    APP["Billing / Payment / API Service"] --> IDENT["Workload identity"]
    IDENT --> POLICY["IAM, key policy, key usage, and conditions"]
    POLICY --> API["KMS cryptographic API"]
    API --> CUSTODY["Key material protection - HSM or provider mechanism"]
    CUSTODY --> KEY["KEK / Signing key / Root key"]
    API --> DEK["Data key or cryptographic result"]
    API --> AUDIT["Audit logs and monitoring"]
    GOV["Security / Key owner"] --> META["Key registry, versions, and lifecycle"]
    META --> API
    GOV --> POLICY
    DEK --> APP
~~~

This is a **functional diagram**, not a guarantee that every KMS exposes every API in one product. **A KMS manages keys**, whereas an **HSM** is a component type that protects and executes cryptographic operations inside a hardware boundary.

### 2.1. How Does KMS Differ from HSM?

| Aspect | KMS | HSM |
| --- | --- | --- |
| **Nature** | Key governance and API service/layer. | Dedicated hardware device or service protecting keys and executing crypto by design. |
| **Focus** | Key identity, IAM, lifecycle, rotation, auditing, app integration. | Key material boundary, extraction resistance, physical tamper controls per capability. |
| **Deployment** | Managed cloud, on-prem, hybrid; may integrate HSMs. | Dedicated appliances, HSM clusters, or HSM-as-a-service. |
| **Usage permissions** | API/role policies and access conditions. | Slot/partition/session/operator privileges and product-specific quorum mechanisms. |
| **Exportability** | Depends on key type, origin, API, and policy. | Depends on configuration and key type; not all keys are non-exportable by default. |
| **Recovery** | May offer multi-region services, backups, and recovery. | May require secure backups, tokens, recovery domains, or quorums. |

**"HSM-backed" does not automatically mean every operation runs inside an HSM, every key is non-exportable, or the whole service holds the same certification level.** When compliance applies, verify the **exact validation scope, configuration, and key/operation types**, not merely the product label.

### 2.2. A KMS Is Not a Secret Manager

A **secret manager** typically stores and delivers data-like secrets (API tokens, passwords, connection strings, certificate bundles). A **KMS** focuses on **cryptographic key material and key management operations/policies**. A system may use KMS to encrypt secrets stored inside a secret manager, yet the two should not be conflated.

For example: to store a **database password**, use a secret manager with proper read/rotation policies. To use a **release-signing private key that stays inside a protected boundary**, pick a KMS/HSM supporting policy-controlled `Sign`. To encrypt millions of records, typically use **envelope encryption** rather than sending every large payload directly to a KMS API.

## 3. Common KMS Key Types and APIs

| Key Type | Purpose | Illustrative APIs / Capabilities |
| --- | --- | --- |
| **Symmetric KEK** | Protect DEKs, or encrypt small payloads via API. | `GenerateKey`, `Encrypt`, `Decrypt`, `Wrap`/`Unwrap`, `Rotate`. |
| **DEK** | Encrypt data with AES-GCM inside the application. | `GenerateDataKey` returning temporary DEK and wrapped DEK if supported. |
| **Asymmetric signing key** | Digital signatures with Ed25519/ECDSA/RSA-PSS. | `Sign`, `GetPublicKey`, or `Verify` depending on product. |
| **Asymmetric encryption key** | Protect secrets/key transport via permitted mechanisms. | `Encrypt`/`Decrypt` such as RSA-OAEP when supported. |
| **MAC key** | Create/verify HMAC per key usage. | `GenerateMac`/`VerifyMac` or equivalent if provider supports. |
| **Imported/BYOK key** | Organization brings externally generated key material. | `ImportKeyMaterial`/`WrapForImport` via supported workflow. |
| **Root/master/recovery key** | High-tier protection or system recovery. | Usually special mechanisms/privileges; not intended for direct application use. |

Never assume **one key object supports every operation**. An Ed25519 signing key **is not an X25519 key-agreement key**; an AES `WRAP` key is not automatically valid for signing JWTs; a key permitted for `Encrypt` is not automatically permitted for `Decrypt`.

### 3.1. Key Generation Differs from Key Usage

**`GenerateKey`** typically creates key material and an object with identity/metadata. **`GenerateDataKey`** in envelope encryption can generate a **fresh random DEK** for application use while returning an encrypted copy protected by the KEK.

KMS responses must be validated against the API contract: key ID, algorithm, status, key length, encryption context, and permissions. **Never hardcode a DEK** or generate one using non-cryptographic `Random` and ask KMS to wrap it.

**CSPRNG/KMS/HSM entropy** underpins key generation. Yet proper key generation still requires **provisioning, storage, usage, and rotation** within the right boundaries.

## 4. Envelope Encryption – Common KMS Pattern for Large Data

**Envelope encryption** separates the data key **DEK (Data Encryption Key)** from the wrapping key **KEK (Key Encryption Key)**:

- **DEK:** AES-GCM key encrypting business data; may exist briefly in plaintext inside application RAM by design.
- **KEK:** KMS-managed key protecting DEKs; ideally the application **never receives the plaintext KEK**.
- **Wrapped DEK:** the encrypted or wrapped DEK, stored alongside encrypted data.
- **Metadata:** key reference, version/format, nonce/tag, and encryption context needed for decryption.

~~~mermaid
sequenceDiagram
    participant A as Billing Service
    participant K as KMS
    participant D as Database
    A->>K: GenerateDataKey(KEK ref, encryption context)
    K-->>A: Temporary plaintext DEK + wrapped DEK
    Note over A: Generate nonce, AES-GCM encrypt with AAD
    A->>D: Ciphertext + nonce/tag + wrapped DEK + metadata
    Note over A: Limit plaintext DEK lifetime in RAM
    A->>D: Read authorized record
    D-->>A: Ciphertext and metadata
    A->>K: DecryptDataKey(wrapped DEK, context)
    K-->>A: Temporary plaintext DEK when policy permits
    Note over A: AES-GCM verify tag before using plaintext
~~~

**Why is this useful?** Applications can efficiently run AEAD locally where data is processed, while KMS protects only DEKs. Cost, payload size, and KMS API quotas no longer scale with every byte of bulk data.

**In return**, plaintext DEKs can exist briefly in application memory. If an attacker compromises the workload at that moment, they can steal the DEK or plaintext despite a non-exportable KEK. KMS **reduces the KEK exposure surface**, without eliminating all endpoint risks.

### 4.1. What Are AAD and Encryption Context?

**Additional Authenticated Data (AAD)** in AES-GCM is data **authenticated alongside ciphertext without being encrypted**. For example, AAD can bind **`tenantId`, `invoiceId`, `purpose`, and `schemaVersion`** to the ciphertext.

**Encryption context** in certain KMS offerings is a map or contextual data cryptographically bound by the provider to wrap/unwrap operations. Its format and semantics **depend on the product**; it is generally not secret and may appear in audit logs.

The two layers should **work together**, without assuming they are the same API:

| Layer | Binding Example | Effect |
| --- | --- | --- |
| **Application authorization** | User X may read only invoice-123 of tenant A. | Decides **who is allowed to access data** before calling KMS. |
| **KMS context/policy** | `purpose=billing-invoice, tenant=A, object=invoice-123`. | Constrains or binds DEK/KEK operations per provider capability. |
| **AEAD AAD** | schema, tenant, object, purpose, key reference. | Detects metadata tampering that alters ciphertext meaning. |
| **Database ACL** | Query returns only tenant A records. | Blocks out-of-scope data access at the storage layer. |

**A successful KMS Decrypt does not prove a request is business-authorized.** If an app takes an unverified `tenantId` from a request body and passes it as encryption context, an overly broad IAM policy can still permit operations for an unauthorized tenant.

### 4.2. What Must Be Stored with Ciphertext?

~~~yaml
envelopeFormat: "billing-envelope-v1"
dataAlgorithm: "AES-256-GCM"
tenantRef: "tenant-A"
objectRef: "invoice-123"
keyRef: "kms://prod/billing/invoice-kek"
keyVersionRef: "provider-or-application-version-if-available"
nonce: "<base64-96-bit-nonce>"
ciphertextWithTag: "<base64-ciphertext-and-tag>"
wrappedDek: "<base64-kms-encrypted-data-key>"
~~~

This is an **illustrative schema**, not real data or a universal KMS format. Critical fields must be integrity-protected, with well-defined encoding, key versioning, and AAD reconstruction rules. Some KMS providers embed key references/versions inside the wrapped key blob without exposing material versions; applications must follow the **provider's contract**.

**Never store the plaintext DEK in the same record.** To remain recoverable later, retain sufficient **wrapped DEK, KEK recovery path, nonce/tag, context, and metadata**—never ciphertext alone.

## 5. Storing Keys in KMS: Key Material, Metadata, and Custody

A KMS typically distinguishes:

1. **Key identity:** ID, name, ARN/resource URI, and aliases.
2. **Key material:** protected secret bytes or key-usage implementation, depending on type.
3. **Key metadata:** algorithm, usage, origin, version, status, owner, tags, and timestamps.
4. **Policy:** which principals may call APIs and create/edit/delete keys.
5. **Auditing:** operation history, configuration changes, approvals, and caller sources.

**Never treat a current alias as an immutable key material version.** An alias like `billing-current` can shift from an old key to a new one. To decrypt historical ciphertexts, retain **exact key references/versions** or rely on provider-guaranteed historical decryption semantics.

### 5.1. What Does Non-Exportable Mean?

A **non-exportable** key is one whose management mechanism **forbids extracting plaintext material through defined APIs**. Exact semantics depend on the product and policy.

- **Prevents apps from retrieving KEK/private key bytes** via normal APIs.
- **Does not stop authorized apps from calling `Sign`/`Decrypt`/`Unwrap`** on that key.
- **Does not mean no internal backup exists**: providers/HSMs may provide secure backup/recovery without exposing raw keys to apps.
- **Does not automatically provide forward secrecy** or instantaneous destruction of all copies.
- **Does not stop attackers holding valid credentials**: IAM, conditions, network policies, approval workflows, and auditing remain critical.

**Do not confuse non-exportability with guaranteed recoverability.** Some products cannot recover a key object past deletion windows; some imported-material keys require users to keep an external source. Verify specifics before finalizing a DR plan.

### 5.2. BYOK and Importing Key Material

**Bring Your Own Key (BYOK)** allows organizations to generate/hold key material under an approved workflow and import it into a managed environment. Some providers support **wrapping keys for import**, expiration on imported material, or specialized policies.

Risks to control:

- Are the key-generation source and RNG/entropy quality trustworthy?
- Is material transferred using **provider-supported key wrapping/import**, never plaintext files or tickets?
- Who is permitted to import, activate, delete, and replace material?
- Do copies still exist at the generation site, and who governs them?
- Does rotation happen automatically like KMS-generated keys, or must new material be imported manually?
- If imported material is deleted or expires, what recovery workflow exists?
- Is there any risk of importing the same key into multiple environments and mixing usages or tenants?

**Importing key material does not retroactively improve its security.** If a key leaked before import, KMS cannot make historical ciphertexts or signatures under that key safe again.

## 6. KMS Permissions: Who Can Do What with Which Key?

In a well-secured system, **key usage permissions** are separated from **key administration permissions**.

| Illustrative Role | Needed Permissions | Should Not Have by Default |
| --- | --- | --- |
| **Billing writer** | `GenerateDataKey` with Billing KEK, scoped by environment/context. | Payment `Sign`, `ExportKey`, `DeleteKey`, policy changes. |
| **Billing reader** | Bounded `DecryptDataKey` or `Unwrap`. | Decrypt across all tenants, `Rotate`/`Destroy`. |
| **Payment signer** | `Sign` with approved signing keys. | Read private keys, use arbitrary signing keys, modify trust. |
| **Signature verifier** | `GetPublicKey`/`Verify` on trusted public keys. | `Sign` with private keys. |
| **Key administrator** | Create key objects, manage state/policy within scope. | Read customer plaintext or hold blanket `Decrypt` permissions. |
| **Security approver** | Approve rotation, revocation, backup/restore, or destruction per policy. | Execute every operation unilaterally without operators. |
| **Auditor** | View metadata and filtered logs. | Extract secrets or invoke `Sign`/`Decrypt`. |

Permissions like `Encrypt`, `Decrypt`, `Sign`, `Verify`, `GenerateDataKey`, and `ScheduleKeyDeletion` are **common illustrative names**, not guaranteed 1-to-1 matches across providers.

### 6.1. Workload Identity and Least Privilege

- Use **workload identity** or platform-issued short-lived credentials; never hardcode cloud access keys in source/images.
- Partition **dev/test/staging/production** as well as tenants or datasets requiring isolation.
- Enforce **least privilege** across resources, operations, callers, key usages, and supported context conditions.
- Restrict permissions to modify policies, delete keys, export/import, and alter trust roots.
- Check **privilege escalation paths**: a principal allowed to edit IAM or key policies can grant itself `Decrypt`/`Sign` later.
- Never allow callers to supply arbitrary `keyId` or `kmsEndpoint` values without server-side allowlist verification.
- Monitor abnormal `Sign`/`Decrypt` usage patterns.

**Authenticating a workload identity is not end-user authorization.** Billing Service may hold valid KMS rights while the user calling its API is forbidden from reading another tenant's invoice. That decision belongs to the application and data store.

### 6.2. Multi-Tenant: Shared KEK or Separate Keys?

Multiple valid architectures exist depending on isolation needs and cost:

| Design | Benefits | Risks / Conditions |
| --- | --- | --- |
| **One shared KEK across tenants** | Fewer key objects, simpler operations. | Large blast radius; demands precise authorization and cryptographic context. |
| **Dedicated KEK per tenant** | Simpler inventory, permission scoping, and tenant blast-radius isolation. | More key objects, policies, and operational overhead/cost. |
| **KEK per data group/application** | Balances key count and blast radius. | Requires clean tenant/dataset mapping and scope-change workflows. |
| **Dedicated DEK per object/partition** | Limits impact if a single DEK leaks. | Increases metadata/wrapped DEKs, KMS calls, and version management. |

**No single configuration fits every system.** Choose based on data classification, threat model, provider APIs, data-deletion obligations, throughput, and tenant-isolation requirements.

## 7. Java 17: Using KMS with Envelope Encryption

The following snippet shows a **Java 17 application** using an externally supplied **KMS adapter**. All **KEK/private signing key** bytes stay outside application code; KMS creates/unwraps **DEKs** and enforces IAM per the adapter contract. The application applies **AES-GCM** to data, binds tenant/object/purpose, and checks authorization prior to decryption.

**Not a specific KMS SDK:** written against interfaces to decouple **application logic** from providers. Production use requires implementing adapters from an official SDK, validating trust/IAM, handling retries/quotas, and integrating key registries and backups/restores.

~~~java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Map;
import java.util.Objects;
import javax.crypto.Cipher;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public final class KmsEnvelopeEncryptionExample {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final int DEK_BYTES = 32;   // AES-256
    private static final int NONCE_BYTES = 12; // 96-bit AES-GCM nonce
    private static final int TAG_BITS = 128;
    private static final String FORMAT = "billing-envelope-v1";

    public interface KmsClient {
        DataKey generateDataKey(
                String kekRef, Map<String, String> context) throws Exception;

        byte[] decryptDataKey(
                String kekRef, byte[] wrappedDek,
                Map<String, String> context) throws Exception;
    }

    public interface AccessPolicy {
        // Authorization based on principal and real object,
        // never trusting arbitrary client-supplied tenant/object IDs.
        void requireAllowed(String principal, String tenant,
                            String objectId, String operation);

        // Key reference obtained from trusted registry/config.
        String activeKekFor(String tenant);

        // Which historical KMS keyRef/version remains permitted for reads?
        boolean allowedForDecrypt(
                String tenant, String kekRef, String version);
    }

    public record DataKey(
            byte[] plaintextDek, byte[] wrappedDek, String version) {}

    public record EncryptedRecord(
            String tenant, String objectId,
            String kekRef, String keyVersion,
            byte[] wrappedDek, byte[] nonce, byte[] ciphertextWithTag) {}

    private final KmsClient kms;
    private final AccessPolicy policy;

    public KmsEnvelopeEncryptionExample(
            KmsClient kms, AccessPolicy policy) {
        this.kms = Objects.requireNonNull(kms);
        this.policy = Objects.requireNonNull(policy);
    }

    private static Map<String, String> kmsContext(
            String tenant, String objectId) {
        // Context is not secret; SDK/provider may log these values.
        return Map.of("purpose", FORMAT,
                      "tenant", tenant, "objectId", objectId);
    }

    private static byte[] aad(String tenant, String objectId,
                              String kekRef, String keyVersion)
            throws Exception {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        DataOutputStream out = new DataOutputStream(bytes);
        // Length prefix: prevents distinct field combinations from colliding.
        for (String field : new String[] {
                FORMAT, tenant, objectId, kekRef, keyVersion }) {
            byte[] value = field.getBytes(StandardCharsets.UTF_8);
            out.writeInt(value.length);
            out.write(value);
        }
        out.flush();
        return bytes.toByteArray();
    }

    public EncryptedRecord encrypt(
            String principal, String tenant, String objectId,
            byte[] plaintext) throws Exception {
        Objects.requireNonNull(plaintext);
        if (tenant == null || tenant.isBlank()
                || objectId == null || objectId.isBlank()) {
            throw new SecurityException("Invalid object identity");
        }
        // Check application authorization before requesting a DEK.
        policy.requireAllowed(principal, tenant, objectId, "ENCRYPT");
        String kekRef = policy.activeKekFor(tenant);
        if (kekRef == null || kekRef.isBlank()) {
            throw new SecurityException("No approved KEK");
        }

        DataKey generated = kms.generateDataKey(
                kekRef, kmsContext(tenant, objectId));
        byte[] dek = generated == null ? null : generated.plaintextDek();
        try {
            if (dek == null || dek.length != DEK_BYTES
                    || generated.wrappedDek() == null
                    || generated.wrappedDek().length == 0
                    || generated.version() == null
                    || generated.version().isBlank()) {
                throw new SecurityException("Invalid KMS data key");
            }

            // Each encryption in this demo receives a fresh DEK from provider.
            byte[] nonce = new byte[NONCE_BYTES];
            RANDOM.nextBytes(nonce);
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.ENCRYPT_MODE,
                    new SecretKeySpec(dek, "AES"),
                    new GCMParameterSpec(TAG_BITS, nonce));
            cipher.updateAAD(aad(
                    tenant, objectId, kekRef, generated.version()));
            byte[] ciphertext = cipher.doFinal(plaintext);

            return new EncryptedRecord(
                    tenant, objectId, kekRef, generated.version(),
                    generated.wrappedDek().clone(), nonce, ciphertext);
        } finally {
            if (dek != null) Arrays.fill(dek, (byte) 0);
        }
    }

    public byte[] decrypt(
            String principal, String trustedTenant,
            String trustedObjectId, EncryptedRecord record)
            throws Exception {
        Objects.requireNonNull(record);
        // Never take trustedTenant from unverified record data.
        policy.requireAllowed(
                principal, trustedTenant, trustedObjectId, "DECRYPT");
        if (!Objects.equals(trustedTenant, record.tenant())
                || !Objects.equals(trustedObjectId, record.objectId())
                || record.kekRef() == null
                || record.keyVersion() == null
                || !policy.allowedForDecrypt(
                        trustedTenant, record.kekRef(), record.keyVersion())
                || record.wrappedDek() == null
                || record.wrappedDek().length == 0
                || record.nonce() == null
                || record.nonce().length != NONCE_BYTES
                || record.ciphertextWithTag() == null
                || record.ciphertextWithTag().length < TAG_BITS / 8) {
            throw new SecurityException("Invalid encrypted record");
        }

        byte[] dek = kms.decryptDataKey(
                record.kekRef(), record.wrappedDek(),
                kmsContext(trustedTenant, trustedObjectId));
        try {
            if (dek == null || dek.length != DEK_BYTES) {
                throw new SecurityException("Invalid unwrapped DEK");
            }
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.DECRYPT_MODE,
                    new SecretKeySpec(dek, "AES"),
                    new GCMParameterSpec(TAG_BITS, record.nonce()));
            cipher.updateAAD(aad(
                    trustedTenant, trustedObjectId,
                    record.kekRef(), record.keyVersion()));
            // doFinal verifies the tag; error => never use/return plaintext.
            return cipher.doFinal(record.ciphertextWithTag());
        } finally {
            if (dek != null) Arrays.fill(dek, (byte) 0);
        }
    }
}
~~~

### 7.1. Security Boundaries in the Code

1. **KEK never leaves KMS** by architectural contract; the code knows only `kekRef`.
2. **Workload identity and IAM** are enforced by the adapter/SDK at KMS; client data cannot grant those permissions.
3. **Application authorization** resides in `AccessPolicy.requireAllowed`, checking principal and object against a trusted source before calling KMS.
4. **Plaintext DEKs appear only briefly** while the app performs AEAD; `Arrays.fill` shrinks one array's retention yet does not guarantee wiping every copy in JVM/provider memory.
5. **Ciphertexts carry wrapped DEK, nonce, and key reference/version** for later reads and rotation.
6. **KMS context and AES-GCM AAD** bind `tenant`, `objectId`, purpose, and version; AAD uses length-prefixed fields to prevent ambiguity.
7. **Fail closed**: wrong key ID, wrong tenant, wrong context, invalid GCM tag, or KMS `AccessDenied` must never be ignored.
8. **AES-GCM nonces** use 96 random bits. This demo assumes the provider creates a **fresh DEK per encrypt**; when reusing a DEK, design nonce budgets and per-key encryption limits.

### 7.2. What the Demo Does Not Solve

- **No `KmsClient` implementation**: APIs, size/context limits, key versioning, and error/retry behavior vary by provider.
- **No `AccessPolicy` implementation**: tenant/object authorization must derive from verified identity/sessions and trusted databases, not caller-supplied arguments.
- **`record` holds mutable `byte[]` references**, not immutable wrappers. Production should clone or use protective boundary structures.
- **No core-dump-resistant memory/delivery**, atomic ciphertext+metadata transactions, bounded caching, quotas, or rate limiting.
- **Does not prove non-exportability/attestation** or KMS backup/DR.
- **No tests** against a real KMS, key rotation, legacy decryption, negative tamper/tenant cases, restore drills, or audit correlation.
- The `version` returned by the adapter is an **abstraction**; not every KMS exposes material version IDs. Adapters must rely on provider-verified and inventory-tracked key references/versions.
- If a provider never returns plaintext DEKs or lacks this operation type, use an **approved equivalent model** instead of exporting keys to compensate.

## 8. Using KMS for Digital Signatures and Authentication

Beyond envelope encryption, KMS can hold **private signing keys** and provide a **`Sign`** API for services needing to authenticate events or release artifacts.

~~~text
Payment Service
   -> verify business rules/authorization before signing
   -> canonicalize event bytes, select approved signing key ref
   -> KMS/HSM Sign(keyRef, message/digest per algorithm API)
   <- signature + key reference
   -> publish event with signature

Ledger Service
   -> fetch public key/certificate from trusted source
   -> check issuer, key usage, audience, tenant, event ID
   -> Verify signature for exact algorithm/bytes
   -> enforce anti-replay and authorization before posting
~~~

**Private keys need not leave KMS/HSM for signing** if the provider supports the algorithm, yet a principal with unauthorized `Sign` access can still forge valid signatures. Restrict **who can sign, what message types can be signed, in which workflows, and who can update trust mappings**.

### 8.1. Public Keys and Certificates

Public keys are not secret and can be distributed via **key registries, PKI, JWKS, or pinning mechanisms** per protocol. However, **a valid signature under an attacker-supplied public key** does not prove Payment Service's identity.

Verifiers must validate **trusted public key source, issuer, purpose, algorithm, key ID, validity period, and revocation status** per policy. A KMS does not replace a PKI or business authorization.

### 8.2. KMS Does Not Solve Key Establishment Alone Either

KMS can manage asymmetric private keys or PSKs, yet a TLS 1.3/mTLS connection still requires a **sound authentication, key-exchange, and key-schedule protocol**, not merely generating a key pair. **Unauthenticated X25519/ECDH** does not prevent MITM; public keys must be bound to identities via an evaluated protocol.

## 9. Lifecycle of a Key Object in KMS

Each KMS defines its own enums and states. A conceptual model:

~~~mermaid
flowchart LR
    CREATED["CREATED / IMPORT_PENDING"] --> ENABLED["ENABLED / ACTIVE"]
    ENABLED --> ROTATING["ROTATION: new key version/successor"]
    ROTATING --> RETIRED["RETIRED old key/version"]
    ENABLED --> DISABLED["DISABLED / REVOKED per policy"]
    RETIRED --> DELETE["PENDING_DELETION"]
    DISABLED --> DELETE
    DELETE --> DESTROYED["DESTROYED"]
~~~

In practice, states such as **reactivation, suspension, deletion cancellation, or imported-material states** may exist. Do not assume all transitions are allowed or share identical semantics across providers.

| Stage | What KMS / Owner Typically Does | What the Application Must Watch |
| --- | --- | --- |
| **Creation** | Generate or import material; create key identity and policy. | Never use keys before passing owner/usage/origin checks. |
| **Provisioning/Registration** | Bind IAM/key usage, aliases, provenance, tags, key registry. | Use trusted key references; separate tenants/envs. |
| **Storage** | Protect KEKs/private keys; configure backups/recovery. | Never export secrets outside policy; avoid long-lived caches. |
| **Usage** | Execute `Sign`/`Decrypt`/`Wrap` per IAM and state. | Verify data authorization, context, AAD, nonces, and outputs. |
| **Rotation** | Create new material version or successor key object. | Support legacy read/`Verify`/`Unwrap` and migration. |
| **Disabling/Revocation** | Block operations or revoke trust within scope. | Stop using suspected keys; flush caches/rotate sessions. |
| **Destruction** | Destroy key material per workflow with evidence. | Reconcile ciphertexts, wrapped DEKs, backups, and retention. |

**An `ENABLED` state does not mean IAM permits every operation**; a key can be active while callers are denied `Decrypt`. Conversely, **disabling a key does not destroy key material**; incident handling and audits must distinguish them.

## 10. Rotation: Changing KEKs, DEKs, and Signing Keys

### 10.1. Rotating KEKs

A KMS may support **automatic rotation inside one key object** or require **creating a new key object**. Some providers decrypt older ciphertexts transparently by retaining historical material generations; others require storing explicit key objects/references.

**Do not merely update an alias and assume all DEKs are re-wrapped.** If the goal is eliminating reliance on an old KEK, **rewrap wrapped DEKs** or execute a migration plan per supported APIs, reconciling archives and backups too.

### 10.2. Rotating DEKs

If **DEK v1** encrypted data, **DEK v2** is new material. Changing DEKs for existing data generally requires **decrypting and re-encrypting/migrating** under policy and permissions. Rewrapping **the same DEK v1** under KEK v4 does not change the key protecting that data.

**Crucially:** if DEK v1 leaked, rotating the KEK does not make older ciphertexts confidential again. Assess affected data/backups and re-encrypt under a fresh DEK.

### 10.3. Rotating Signing Keys

When Payment Service transitions from **S1** to **S2**:

1. Generate S2 with approved algorithm and key usage.
2. Register S2's public key/certificate at the trusted trust source.
3. Verify verifiers can already validate S2.
4. Switch **new `Sign` operations** to S2.
5. Retain S1 for **historical `Verify`** if policy allows, without letting S1 sign new messages.
6. If S1 is suspected compromised, update trust/revocation and audit signatures within the affected window.

**Trusting S2 does not automatically make every S1 signature valid.** Verifiers must enforce key versions and time-validity policies, not just key IDs.

## 11. Key Inventory, Backup/DR, and Crypto-Shredding

Even a strong KMS can cause **permanent data loss** if keys are deleted before checking dependencies. Key inventory should link:

~~~text
KEK / KMS key version
   |-- WRAPS --> DEK-A --> ENCRYPTS --> invoice-2026
   |                          |-- STORED_IN --> archive/snapshot
   |-- WRAPS --> DEK-B --> ENCRYPTS --> ledger-archive
   |                          |-- STORED_IN --> backup-region-2
   |-- USED_BY --> Billing Service read/write
~~~

For signing keys, inventory also tracks **consumer trust, certificates, release artifacts, and signed events**.

### 11.1. What Exactly Must Be Backed Up?

- **Key material recoverability** via provider-native recovery or HSM secure backups when required.
- **Key references/versions, alias history, states, and policies**.
- **Wrapped DEKs, ciphertexts, nonces/tags, AAD contexts, and metadata schemas**.
- **Truststores, public certificates, revocation history, and audit records**.
- **Dependency mappings and backup catalogs** identifying which data still relies on old keys.

**Not every private key can or should be exported for backup.** Some HSMs use proprietary secure backup workflows; cloud KMS providers enforce varying deletion/recovery constraints. **Test restores**, rather than trusting a "backup completed" dashboard.

### 11.2. RPO/RTO and Failure Domains

**RPO** measures tolerable state loss; **RTO** measures recovery time targets. For key storage, also account for **new key versions used right before an outage**: a database holding ciphertext under DEK v27 paired with metadata/recovery backups stuck at v26 may become undecryptable.

Multi-region replication improves availability yet **is not a backup against accidental deletion or ransomware**, because deletions or compromises can replicate too. DR design must assess **failure domains, admin privileges, independent recovery paths, and tests on real encrypted data**.

### 11.3. Is Crypto-Shredding Truly Complete?

**Crypto-shredding** intentionally renders encrypted data undecryptable by destroying the required keys. It cannot be declared complete merely because:

- A KMS alias was deleted.
- Inventory updated `status=DESTROYED`.
- A workload's permissions were disabled.
- One backup was deleted while copies of the key remain in another HSM, escrow, or region.

Account for **all key material copies and recovery paths** within the destruction scope, as well as any previously exported plaintext/DEKs and external data copies. If a provider cannot destroy an individual material version, scope keys upfront to satisfy policy.

## 12. Auditing and Observability with KMS

KMS is a natural point to log cryptographic activity, yet KMS logs must be **correlated with application context**.

| Event | Useful Metadata | Never Log |
| --- | --- | --- |
| **KeyCreated/Imported** | actor, key ID, type, usage, origin, policy version. | Raw keys/seeds/import secrets. |
| **PolicyChanged** | actor, old/new policy refs, approvals, timestamp. | Credentials or recovery shares. |
| **GenerateDataKey** | workload, KEK ref, purpose, request ID, outcome. | Plaintext DEK. |
| **Decrypt/Unwrap** | actor/workload, key ID, outcome, reason code, filtered context. | Plaintext DEK/KEK, data plaintext. |
| **Sign** | signing key ref, workflow/actor, approved digest ref, outcome. | Private key or unnecessary sensitive content. |
| **Rotate/Disable/Revoke** | old/new refs, reason, approval, policy revision. | Secrets or recovery material. |
| **ScheduledDeletion/Destroyed** | key ref, verified dependencies, actor, time, evidence. | Any remaining usable key material copy. |

**Encryption context may be logged in audit trails** by some KMS providers. Never place **passwords, tokens, sensitive PII, or plaintext DEKs** into context just for debugging. Use structured identifiers, apply data classification, and restrict log access.

### 12.1. Alerts Worth Configuring

- Sudden spike in `Decrypt`/`Sign` calls from unusual principals.
- Rising `AccessDenied` API errors after IAM, policy, or deployment changes.
- Requests targeting keys across environments/tenants or outside approved deployment windows.
- Workloads attempting `Encrypt`/`Unwrap` on a `DISABLED` key.
- `RETIRED` signing keys still receiving `Sign` calls.
- Unusual key policy, trust root, alias, or scheduled-deletion modifications.
- KMS throttling/latency spikes and rising AES-GCM decryption failure rates.

During incidents, do not examine KMS logs alone: an IAM-authorized `Decrypt` violating **tenant authorization** may show up only in application audits. Use correlation IDs and separate KMS usage permissions from audit administration.

## 13. Practical Scenario: Billing, Payment, and Ledger

A payment platform consists of three services:

- **Billing Service** uses KMS to generate and unwrap DEKs, encrypting invoices with AES-GCM.
- **Payment Service** uses KMS/HSM to sign payment events with an approved Ed25519/ECDSA signing key.
- **Ledger Service** verifies signatures using public keys from a trusted key registry/JWKS/PKI.

### 13.1. Data Encryption Flow

1. Billing authenticates the caller and checks permissions on **invoice-123 of tenant A**.
2. Billing picks the **approved Billing KEK** from a trusted registry/config.
3. KMS checks workload identity, key policy, and context, then issues a **temporary DEK + wrapped DEK**.
4. Billing generates a nonce, runs AES-GCM with AAD binding tenant/object/purpose, and stores ciphertext/tag with wrapped DEK/key reference.
5. On read, Billing re-checks authorization before requesting KMS to unwrap the DEK.
6. After KMS returns the DEK, Billing verifies the AES-GCM tag before returning plaintext.

**Mistake to avoid:** letting any user decrypt any invoice under a shared KEK simply because Billing's principal is authorized for that KEK. **Tenant isolation is a shared responsibility across application, data store, and KMS policy.**

### 13.2. Digital Signing Flow

1. Payment canonicalizes the event (issuer, event ID, tenant, amount, currency, timestamp/purpose).
2. Payment validates business rules and calls `Sign` per approved key reference/usage policy.
3. Ledger fetches the public key from a trusted source, verifies the signature, and checks **issuer, audience, event ID, tenant, permissions, and anti-replay**.
4. When S2 replaces S1, Payment and Ledger coordinate cutover on schedule, accepting or rejecting legacy signatures per trust policy.

**A valid signature alone does not prove a transaction is permitted.** If Ledger skips event IDs and idempotency checks, an old valid event can be replayed.

### 13.3. Hypothetical Incident: Loss of KMS Permissions

After an IAM change, Billing encounters widespread `AccessDenied` errors unwrapping DEKs. Proper response steps:

1. Distinguish policy/credential failures from lost key material.
2. Inspect actor, key ID, context, and IAM modifications in audit logs.
3. Restore **least-privilege** permissions to authorized workloads via approved change control or bounded break-glass access if truly urgent.
4. Never export a plaintext KEK or fall back to a hardcoded AES key.
5. Test decryption with authorized test data; verify no cross-tenant permissions were opened.
6. Document the incident, fix tests/IaC, and monitor errors post-remediation.

If KMS **genuinely loses recoverability of key material**, arbitrary alias edits will not fix it. Assess **provider recovery paths and dependent DEKs/ciphertexts**.

## 14. Common Mistakes When Deploying KMS

| Mistake | Consequence | Defense |
| --- | --- | --- |
| Assuming KMS alone suffices without tenant checks | Workloads can decrypt data beyond business rights. | App authorization + IAM + proper context/AAD. |
| Hardcoding KEK/DEK in code while still calling KMS | Secrets leak via source/artifacts anyway. | KMS-managed key material, CSPRNG, workload identity. |
| Granting `Decrypt`, `Sign`, `Delete` to every service | Compromising one workload impacts everything. | Least privilege, separation of duties, policy reviews. |
| Believing non-exportability prevents all misuse | Attackers with `Sign`/`Decrypt` rights abuse the API. | Restrict workflows, key usages, actors/contexts, and audit. |
| Sharing one KEK without tenant constraints | Large blast radius on permission/key compromise. | Scope KEK/DEK partitioning to the threat model. |
| Failing to authenticate the signer's public key | Accepts forged signatures if attacker supplies public key. | Trusted PKI/JWKS/key registry; verify issuer/usage. |
| Storing plaintext DEKs in databases/logs | Defeats envelope encryption benefits. | Store wrapped DEKs only; bound RAM and keep out of logs. |
| Reusing AES-GCM nonces under the same DEK | Breaks AEAD confidentiality/integrity. | Nonce uniqueness and key usage limits. |
| Passing PII/secrets in encryption context | Leaks into audit logs or metadata. | Keep context non-secret; classify and filter fields. |
| Storing only current aliases without key versions | Difficult or impossible to decrypt historical data. | Store provider-appropriate key references/versions and metadata. |
| Treating KEK rotation as equivalent to DEK rotation | Data under compromised DEKs remains at risk. | Distinguish KEK rewrap vs. DEK re-encryption by scenario. |
| Disabling/destroying a KEK while backups depend on it | Data may become unrecoverable. | Dependency inventory and restore drills before destruction. |
| Confusing replication with independent backups | Deletions/compromises can replicate automatically. | Analyze failure domains and recovery strategy. |
| Falling back to a static key on KMS timeouts | Creates an unmonitored control bypass during outages. | Fail closed, bounded HA/retries, and approved DR. |
| Ignoring KMS quotas and latency | Triggers throttling errors and outages. | Bounded caching, backoff, metrics, and capacity planning. |
| Assuming every provider shares identical APIs/versioning | Contract mismatches, migration or decryption failures. | Verify provider docs, SDKs, and actual key states. |
| Giving one person all backup/export/restore rights | Creates a single point for sabotage or root-key theft. | Quorum/dual control where risk warrants, independent audits. |

## 15. Production KMS Architecture Checklist

1. **Scope:** which keys belong in KMS, which need stronger HSM boundaries, and which data requires envelope encryption?
2. **Algorithms/key usage:** are AES-GCM, Ed25519/ECDSA/RSA-PSS, HMAC, RSA-OAEP, etc. supported by both provider and security policy?
3. **Key generation:** are keys generated via proper CSPRNG/DRBG; are origins/BYOK verified?
4. **Identity:** do workloads use short-lived credentials with independent authentication?
5. **IAM:** does each service hold only needed APIs and key IDs; who can modify policies, disable, or delete keys?
6. **Authorization:** do apps check tenant/object access before calling KMS `Decrypt`/`Sign`?
7. **Custody:** are KEKs/private keys non-exportable by design; if not, how are export risks controlled?
8. **Data encryption:** are DEKs generated with full entropy and used with proper AES-GCM nonces/tags/AAD?
9. **Metadata:** do ciphertexts store wrapped DEKs, key references/versions, nonces/tags, schemas, and contexts for recovery?
10. **Key separation:** are DEK, KEK, signing, MAC, and session keys separated by purpose and policy?
11. **Rotation:** can KEKs/signing keys rotate and DEKs rewrap or data re-encrypt cleanly with ready consumers?
12. **Inventory:** are owners, versions/predecessors, dependency graphs, and backup links documented?
13. **Compromise:** are runbooks ready to revoke/disable, assess exposed DEKs, and handle forged signatures?
14. **DR:** is key recovery supported by the provider and tested with old/new key versions on real backups under proper permissions?
15. **Crypto-shredding:** are all key/escrow/replica copies within the destruction scope inventoried?
16. **Auditing:** do logs capture key ID, actor, operation, and outcome without secrets or unnecessary PII?
17. **Performance:** are latency, quotas, bounded retries, idempotency, and key-caching constraints planned?
18. **Operational review:** are owners assigned for policies, rotation, incident response, and destruction approvals?

## 16. Self-Check Questions

1. What is a **KMS**, and how does it differ from an HSM and a secret manager?
2. Why does having a KMS not automatically mean applications enforce proper data authorization?
3. How do **DEKs** and **KEKs** differ in purpose, storage location, and lifetime?
4. In envelope encryption, why do applications typically store a **wrapped DEK** rather than a raw DEK?
5. Why should **tenant, object, and purpose** be bound in AAD/context? Does doing so replace application authorization?
6. Can a key marked **non-exportable** still be abused via `Sign` or `Decrypt`?
7. Are a KMS key ID and a **key material version** necessarily the same thing?
8. When rotating a KEK, have all ciphertexts automatically been re-encrypted under a new DEK?
9. If an old DEK leaked, is merely rewrapping it under a new KEK enough?
10. Why do private signing keys inside KMS still require verifiers to validate public-key sources and issuers?
11. When creating a key via BYOK, how must provenance, material import, expiration, and backup sources be verified?
12. During a KMS outage, should an application fall back to a hardcoded AES key to stay online?
13. Is a **`DISABLED`** key the same as a **`DESTROYED`** key?
14. Why does multi-region replication not guarantee a recoverable backup after accidental deletion?
15. Before destroying a KEK, which **wrapped DEKs, ciphertexts, backups, and consumers** must key inventory identify?
16. What data should and should not appear in KMS audit logs and encryption contexts?

**Key takeaway:** A **KMS** is a system for **managing, protecting, and governing cryptographic key usage**, not merely a vault for secret bytes. Sound design pairs **KMS/HSM custody, DEK/KEK envelope encryption, workload identities, IAM, application data authorization, standard algorithms and nonces/AAD, rotation, revocation, backup/DR, key inventory, and auditing**. The ultimate goal is not merely making keys hard to steal, but ensuring **keys are used by the right principals, on the right data, for the right purpose, and can be safely replaced or destroyed throughout their lifecycle**.
