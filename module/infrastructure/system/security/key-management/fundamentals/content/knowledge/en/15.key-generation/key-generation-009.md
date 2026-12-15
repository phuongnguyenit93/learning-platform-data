# Do Not Hard-Code Keys — Never Embed Cryptographic Keys Directly in Source Code

**Never hard-code keys** means **never placing secret key material (secret keys, private keys, seeds, or secrets capable of regenerating keys) as constants, string literals, or fixed data inside source code, scripts, packaged configuration, or distributed binaries**. Keys must be **generated from an appropriate cryptographic random source, provisioned, and used through a trusted secret/key management mechanism**, with controlled permissions, versions, and lifecycles.

In the **Key generation** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, this rule links directly to the lifecycle **generation → provisioning → storage → usage → rotation → revocation → destruction**. Even an algorithmically sound AES-256 key becomes a critical weakness if a developer copies its 32 bytes into Git, a Docker image, or a mobile app. Conversely, keeping secret constants out of code **is not enough** if KMS permissions are overly broad, secrets are logged, or rotation procedures are missing.

> **Principle:** **Source code and deployment artifacts are not secret key vaults.** Code should know *how to request cryptographic operations*, *which key reference and policy are allowed*; it must never contain *the secret values used to execute the operations*.

## 1. What Is a Hard-Coded Key and Why Is It Dangerous?

A value is **hard-coded** when it is embedded into a program as static data instead of being provisioned through a proper management mechanism at runtime. In cryptography, common examples include:

~~~java
// WRONG: fixed AES key in source code.
private static final byte[] AES_KEY =
        "0123456789abcdef0123456789abcdef".getBytes();

// WRONG: private key or HMAC secret baked into Java config.
private static final String HMAC_SECRET = "same-secret-for-all-nodes";

// WRONG: still a constant key, merely disguised with Base64.
private static final String ENCODED_KEY = "MDEyMzQ1Njc4OWFiY2RlZg==";

// WRONG: pseudorandom source with a known seed generating secrets.
java.util.Random random = new java.util.Random(123456L);
~~~

*The strings above are illustrative dummy values, not real keys.*

**Base64, hex, XOR against a constant, splitting strings and concatenating them, or encryption/obfuscation inside a binary never turns an embedded key into a protected secret.** Anyone able to read source, artifacts, or analyze the binary can usually recover the value or trace where the program uses it.

### 1.1. Specific Risks

| Risk | How It Happens | Consequence |
| --- | --- | --- |
| **Repository leakage** | Key sits in Git commits, pull requests, forks, mirrors, or backups. | Outsiders can decrypt data / forge signatures while the key remains valid. |
| **Artifact leakage** | Secret bundled in JARs, Docker layers, build caches, mobile images. | Anyone holding the artifact can extract the key. |
| **Massive blast radius** | Same key shared across all tenants, instances, or environments. | One leak exposes all data/customers. |
| **Inability to rotate quickly** | Key is compiled statically and requires redeploying all consumers to change. | Compromised key stays accepted over a long transition window. |
| **Lack of provenance** | Unknown who generated the key, entropy source, owner, or activation date. | Hard to assess trustworthiness or investigate incidents. |
| **Key reuse bugs** | One AES/HMAC key reused across multiple purposes. | Blurs security boundaries and widens compromise impact. |
| **No key-usage audit** | App uses a local key instead of KMS Sign/Decrypt. | Unknown which workloads performed critical operations. |
| **Recovery/destruction risks** | Missing key versions, predecessors, or authoritative management store. | Hard to identify dependent data; unreliable crypto-shredding. |

**The flaw is not key length.** A fixed exposed AES-256 key is still a **compromised key**, despite the algorithm's high protection margin. Cryptography cannot keep data confidential once an attacker knows the key.

### 1.2. "Not Pushing to Public Git" Is Still Not Enough

Private Git repositories are accessible to many developers, CI runners, backup systems, code review tools, and third-party integrations. A secret committed even briefly can persist in:

- Git history, tags, branches, forks, or clones on personal laptops.
- CI/CD logs, job artifacts, build caches, and image layers.
- Pull request diffs, comments, indexing engines, and secret-scanning stores.
- Repository backups or service-provider storage.
- Binaries already shipped to customers or older versions still running in production.

Therefore, **deleting the key line in a new commit does not resolve an exposed key**. Treat secret exposure as an incident and **revoke/rotate the key while assessing dependent data**.

## 2. Distinguishing Key Material from Key IDs, Public Keys, and Config

Not every key-related string is a secret.

| Value | Secret Key Material? | Allowed in Config/Source? | Notes |
| --- | --- | --- | --- |
| **Plaintext AES DEK** | **Yes**. | **Never hard-code.** | Obtain from KMS/trusted source only when needed; minimize RAM lifetime. |
| **KEK / HMAC secret key** | **Yes**. | **Never hard-code.** | Prefer non-exportable KMS/HSM where appropriate; control key-use APIs. |
| **Ed25519/RSA/EC private key** | **Yes**. | **Never hard-code.** | Store inside HSM/KMS/protected keystore per policy. |
| **Seed or recovery phrase generating keys** | **Yes**, if it can reconstruct secrets. | **Never hard-code.** | Can have an even wider blast radius than a single child key. |
| **Password/pepper/PSK** | **Yes** (protection varies by type). | **Never hard-code.** | Weak passwords also need KDF/PAKE; pepper is a secret. |
| **KMS key ID/ARN/reference** | Usually **no**. | Can be managed **configuration**. | A reference is not access permission; still needs IAM and tenant scoping. |
| **Public key for Verify** | **No** regarding secrecy. | Can be distributed/pinned per trust policy. | Must authenticate source, algorithm, issuer, and rotation. |
| **X.509 public certificate** | **No** regarding secrecy. | Can be stored/distributed per purpose. | Never confuse a certificate with a private key. |
| **Password hash salt** | **No**. | Typically stored alongside verifier record. | Should be distinct/properly generated; does not replace a pepper. |
| **AES-GCM nonce/IV** | **No**. | Typically stored alongside ciphertext. | **Never reuse under the same key**; never hardcode a constant nonce for all encryptions. |
| **Wrapped DEK** | **Ciphertext protecting a key**, not plaintext DEK. | Can be stored alongside ciphertext. | Must protect integrity, context, and Unwrap rights; not harmless. |

**A hard-coded key ID in an example is not the same as hard-coding key material.** Still, baking a production key ID into a JAR makes **environment switching and rotation difficult**. Usually keep key references in **environment-managed configuration** and validate them against a server-side allowlist/policy.

**Public keys can be pinned** by design because they are not secret. Yet without a rotation plan for pinned public keys/certificates, pinning a single value can break the service on rotation or revocation. Never use "keys are public" as an excuse to accept public keys supplied by unauthenticated requests.

## 3. Indirect Hard-Coding Forms Easy to Overlook

A developer might remove an `AES_KEY` constant while secrets remain packaged elsewhere:

1. **YAML/properties/JSON in repositories:** fields like `encryption.key`, `jwt.privateKey`, `pepper` holding raw secrets.
2. **Dockerfiles and container images:** `ENV SECRET=...`, build-time `ARG`, or `RUN echo...` leaving traces in image layers/history.
3. **Kubernetes manifests:** ConfigMaps are not secret vaults; Kubernetes Secrets are merely a storage mechanism requiring RBAC, encryption at rest, and access controls per setup. Never commit secret values into manifests.
4. **Infrastructure as Code:** secret variables leaking into state files, plan output, CI logs, or diffs if mismanaged.
5. **Client/mobile/browser apps:** JavaScript frontends, Android APKs, and desktop binaries can usually be reverse-engineered by device owners. Never embed **server-wide private keys, DEKs, or HMAC signing secrets** in clients.
6. **Test fixtures:** sample keys accidentally shared with production; tests packaged into real artifacts.
7. **Database seed scripts:** migrations inserting a static key into configuration tables across all customers.
8. **Obfuscation:** splitting a key into three strings, XOR/Base64 encoding them, and reassembling at runtime.
9. **KMS failure fallback:** keeping a local constant secret so "the service stays up."
10. **Generated code and docs:** pasting real secrets into notebooks, prompts, tickets, screenshots, or internal examples.

**Environment variables do not automatically make secrets safe.** They may serve as a platform-controlled **delivery channel**, yet values can leak via process dumps, logs, environment reads, or debug endpoints. Prefer workload identities and proper secret/key management rather than treating `System.getenv("SECRET")` as a complete solution.

### 3.1. Special Case: Code Running on User Devices

If **every user holds the exact same secret embedded in an app** to authenticate to a server, anyone can extract it and impersonate the app. An API key shipped in a frontend should only be treated as a **public identifier** when service design allows, backed by quotas/domain/rate limits; **never treat it as a server-side secret**.

Locally stored keys serving a single user belong to a different model (e.g., OS secure keystore / hardware-backed keys). There, clearly document **who owns the key, its purpose, export/backup capabilities, and trust boundaries**—never use a single shared constant inside the binary.

## 4. The Right Approach: Generate and Retain Keys Inside a Trusted Boundary

### 4.1. Choosing Suitable Key Generation Sources

- **CSPRNG/DRBG:** use OS/provider-supported cryptographic randomness with adequate entropy; never use `Math.random()`, `java.util.Random`, timestamps, or PIDs.
- **KMS/HSM:** prefer letting the provider generate and retain **private signing keys, KEKs, or root keys** inside an approved boundary when product capabilities fit.
- **KeyGenerator/KeyPairGenerator:** when keys are generated locally per policy, use standard cryptographic APIs with clear storage/provisioning plans afterward.
- **Purpose separation:** never reuse AES key bytes as HMAC secrets; use independent keys or standard KDFs with domain separation where protocols allow.
- **Immediate metadata:** assign algorithm, key length, owner, tenant, purpose, environment, version, cryptoperiod, and lifecycle state at creation.
- **Prevent RNG state cloning:** evaluate forks/VM restores/container snapshots; never bake fixed seeds into images.

### 4.2. Java 17 Example: Creating New Keys Without Embedding Secrets

~~~java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.SecureRandom;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;

public class GenerateKeyExample {
    public static void main(String[] args) throws Exception {
        SecureRandom random = new SecureRandom();

        // Generate AES-256 via provider, not a constant string key.
        KeyGenerator aesGenerator = KeyGenerator.getInstance("AES");
        aesGenerator.init(256, random);
        SecretKey dataKey = aesGenerator.generateKey();

        // Example signing key pair; never print/store plaintext private key.
        KeyPairGenerator signer = KeyPairGenerator.getInstance("Ed25519");
        KeyPair signingKeyPair = signer.generateKeyPair();

        System.out.println("DEK algorithm: " + dataKey.getAlgorithm());
        System.out.println("Signing algorithm: "
                + signingKeyPair.getPublic().getAlgorithm());
    }
}
~~~

This example only demonstrates **calling key-generation APIs**. It is **not a production key-storage solution**: the AES key and private key still sit in Java process memory, lacking KMS/HSM custody, key registration, versioning, auditing, access controls, or backups. Regenerating a DEK on every startup **cannot decrypt prior ciphertexts** without storing a proper recovery path.

### 4.3. Do Not Encrypt a Hard-Coded Key and Call It Protected

~~~text
WRONG:
  real key --> Base64/XOR/encrypt under another constant --> embed in JAR
  JAR has algorithm + decryption constant --> recover real key

RIGHT DIRECTION:
  workload identity --> KMS/HSM policy --> purpose-matched Key API
  application holds key reference and metadata; never hard-codes secrets
~~~

If the **decryption secret is also inside the artifact**, an attacker reverse-engineers the routine to recover the secret. Encrypting keys inside configuration helps only when the **config-protecting key is managed independently** with controlled access boundaries.

## 5. KMS/HSM and Access Management: Avoiding Hard-Coded Secrets Is Still Not Enough

A common design:

~~~mermaid
flowchart TD
    APP["App authenticated via workload identity"] --> IAM["IAM / KMS policy"]
    IAM --> KMS["KMS/HSM holds KEK or private key"]
    KMS --> SIGN["Sign / Verify / Decrypt / Unwrap per permission"]
    KMS --> GEN["GenerateDataKey: transient plaintext DEK + wrapped DEK"]
    GEN --> ENC["App runs AEAD with transient DEK in RAM"]
    ENC --> DB["Ciphertext + nonce/tag + wrapped DEK + key reference"]
    DB --> DEC["Authorized app reads"]
    DEC --> KMS
    APP --> AUDIT["Audit: actor, key ID, operation, result"]
    KMS --> AUDIT
~~~

**The path above is a conceptual model**, not a universal provider API. A KMS may not return plaintext DEKs or may expose different key operations/semantics. Applications must adopt a model **supported by the provider and approved by security**.

### 5.1. Private Keys Never Leave the HSM

With **Ed25519/ECDSA/RSA-PSS**, you can design **Sign inside KMS/HSM**; the application submits digests or messages per API, receives signatures, and never touches private key bytes. For **RSA decryption** or key agreement, in-HSM execution depends on provider, algorithm, and mode.

**Non-exportable** lowers private-key exfiltration risk from the application, yet if a workload holds unrestricted `Sign` rights, an attacker compromising the workload can forge signatures. Thus you need **key usage policies, business-layer authorization before signing, rate limits, auditing, and anomaly monitoring**.

### 5.2. Workload Identity Instead of Hard-Coded Credentials

Never put static cloud access keys in code to call KMS. Use platform-supported **short-lived service identities** or workload identity metadata paired with scoped IAM:

- Permit only the **exact key ID or key family** for the app, tenant, and environment.
- Permit only required operations, e.g., `GenerateDataKey` and `DecryptDataKey` for Billing.
- Deny arbitrary `ExportKey`, `ScheduleKeyDeletion`, trust-root changes, or policy expansion.
- Record actor, key reference, timestamp, outcome, and request correlation ID.
- Separate **KMS operations privileges**, **rotation/destruction approval privileges**, and **key-usage privileges**.

**A KMS key ID is not a password.** Knowing a key ID grants no permissions when IAM is configured properly, yet key IDs can reveal architecture and should not be dumped recklessly in public.

## 6. Envelope Encryption: Applications Hold Only Transient DEKs

In **envelope encryption**, the DEK encrypts data; the KEK protects the DEK. This is a key pattern avoiding embedding the same fixed AES key across all instances.

~~~mermaid
sequenceDiagram
    participant App as Billing Service
    participant KMS as KMS/HSM
    participant DB as Database
    App->>KMS: GenerateDataKey(approved KEK ref, context)
    KMS-->>App: transient plaintext DEK + wrapped DEK
    Note over App: CSPRNG nonce, AES-GCM + AAD
    App->>DB: Ciphertext, nonce/tag, wrapped DEK, key refs
    Note over App: Clear DEK arrays when no longer needed
    App->>DB: Read authorized record
    DB-->>App: Ciphertext and metadata
    App->>KMS: DecryptDataKey(wrapped DEK, context)
    KMS-->>App: transient plaintext DEK
    Note over App: Verify AEAD tag before using plaintext
~~~

### 6.1. Data to Store Alongside Ciphertext

| Field | Role | Notes |
| --- | --- | --- |
| **Ciphertext + authentication tag** | Encrypted data with integrity check. | Must verify tag on decryption; never ignore failures. |
| **Nonce/IV** | AEAD parameter, e.g., 96-bit AES-GCM nonce. | Must not collide under the same key; nonce itself needs no secrecy. |
| **Wrapped DEK** | DEK protected by the KMS KEK. | Not a plaintext DEK; must bind context and key reference. |
| **KEK/key reference and version** | Locates unwrapping key per provider capability. | Do not rely solely on a `current` alias if historical records need old versions. |
| **Schema/algorithm version** | Specifies how to parse ciphertext, AAD, encoding. | Supports migration and backward compatibility. |
| **Encryption context/AAD** | Binds tenant, object, purpose, and security-relevant fields. | Never accept context from unauthenticated inputs. |

Some KMSs embed key metadata inside the encrypted blob itself. Developers must understand provider mechanics instead of assuming key versions always follow one generic structure.

### 6.2. The "Cache the DEK Forever" Pitfall

If one DEK is reused across millions of records, developers must manage **nonce uniqueness, invocation limits, and cryptoperiods**. Unbounded plaintext DEK caching extends key-material residency in RAM and magnifies compromise blast radius.

If using **data-key caching** via an approved SDK/mechanism, enforce bounds on **time, data volume, encryption count, tenant/purpose**, plus invalidation on rotate/revoke. Never share one DEK across all instances and reset nonce counters to 0 after restarts.

**Rotating the KEK does not change the DEK.** If a DEK was compromised, merely rewrapping the same DEK under a new KEK does not restore confidentiality to old ciphertexts; re-encryption under a fresh DEK may be necessary.

## 7. Java 17: Application Code Using Key References Instead of Hard-Coded Keys

The example below illustrates separation of responsibilities:

- **`KeyProvider`** is an adapter to the platform team's KMS/HSM SDK. It must never be implemented with a hard-coded local secret.
- **`KeyPolicy`** reads workload/tenant identity and selects the active key reference as well as older versions permitted for decryption.
- **`EnvelopeService`** uses a transient DEK for AES-GCM; ciphertexts persist wrapped DEKs and metadata; the code never sees **KEK bytes**.
- Data-access authorization runs **before calling KMS**, rather than relying solely on `DecryptDataKey` succeeding.

**This snippet compiles on Java 17, yet cannot run standalone in production:** it requires a real KMS adapter, trusted `KeyPolicy` and authorization system, persistence, key inventory, and integration tests. Never deploy directly without those pieces.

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

public final class NoHardcodedKeyExample {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final int DEK_BYTES = 32;    // AES-256
    private static final int NONCE_BYTES = 12;  // 96-bit GCM nonce
    private static final int TAG_BITS = 128;

    public interface KeyProvider {
        // Provider generates new DEK and wraps under KEK per keyRef.
        DataKey generateDataKey(String keyRef,
                                Map<String, String> context) throws Exception;

        // Provider unwraps per IAM/context; never exports KEK.
        byte[] unwrapDataKey(String keyRef, byte[] wrappedDek,
                             Map<String, String> context) throws Exception;
    }

    public interface KeyPolicy {
        // Must verify principal is authorized for tenant/object.
        void authorize(String principal, String tenant,
                       String objectId, String operation);

        // Trusted key reference comes from server-side config/registry.
        String activeKeyRef(String tenant);

        // Permits reading under legacy key versions per policy.
        boolean approvedForDecryption(String tenant, String keyRef,
                                      String keyVersion);
    }

    public record DataKey(byte[] plaintextDek, byte[] wrappedDek,
                          String keyVersion) {}

    public record EncryptedObject(
            String tenant,
            String objectId,
            String keyRef,
            String keyVersion,
            byte[] wrappedDek,
            byte[] nonce,
            byte[] ciphertextWithTag) {}

    private final KeyProvider kms;
    private final KeyPolicy policy;

    public NoHardcodedKeyExample(KeyProvider kms, KeyPolicy policy) {
        this.kms = Objects.requireNonNull(kms);
        this.policy = Objects.requireNonNull(policy);
    }

    private static Map<String, String> context(String tenant,
                                                String objectId) {
        return Map.of("purpose", "billing-record-v1",
                "tenant", tenant, "object", objectId);
    }

    private static byte[] aad(String tenant, String objectId)
            throws Exception {
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        DataOutputStream out = new DataOutputStream(buffer);
        for (String value : new String[] {
                "billing-record-v1", tenant, objectId }) {
            byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
            out.writeInt(bytes.length);
            out.write(bytes);
        }
        out.flush();
        return buffer.toByteArray();
    }

    public EncryptedObject encrypt(String principal, String tenant,
                                   String objectId, byte[] plaintext)
            throws Exception {
        Objects.requireNonNull(plaintext);
        if (tenant == null || tenant.isBlank()
                || objectId == null || objectId.isBlank()) {
            throw new SecurityException("Invalid object identity");
        }

        // Business data authorization prior to issuing DEK.
        policy.authorize(principal, tenant, objectId, "ENCRYPT");
        String keyRef = policy.activeKeyRef(tenant);
        if (keyRef == null || keyRef.isBlank()) {
            throw new SecurityException("No approved key reference");
        }

        DataKey dataKey = kms.generateDataKey(
                keyRef, context(tenant, objectId));
        if (dataKey == null || dataKey.plaintextDek() == null
                || dataKey.plaintextDek().length != DEK_BYTES
                || dataKey.wrappedDek() == null
                || dataKey.wrappedDek().length == 0
                || dataKey.keyVersion() == null
                || dataKey.keyVersion().isBlank()) {
            throw new SecurityException("Invalid KMS data key");
        }

        byte[] dek = dataKey.plaintextDek();
        try {
            // One fresh DEK per encrypted object in this demo.
            byte[] nonce = new byte[NONCE_BYTES];
            RANDOM.nextBytes(nonce);

            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.ENCRYPT_MODE,
                    new SecretKeySpec(dek, "AES"),
                    new GCMParameterSpec(TAG_BITS, nonce));
            cipher.updateAAD(aad(tenant, objectId));
            byte[] ciphertext = cipher.doFinal(plaintext);

            // Persist consistently: ciphertext, nonce, wrapped DEK, and version.
            return new EncryptedObject(
                    tenant, objectId, keyRef, dataKey.keyVersion(),
                    dataKey.wrappedDek().clone(), nonce, ciphertext);
        } finally {
            Arrays.fill(dek, (byte) 0);
        }
    }

    public byte[] decrypt(String principal, String tenant,
                          String objectId, EncryptedObject record)
            throws Exception {
        Objects.requireNonNull(record);
        policy.authorize(principal, tenant, objectId, "DECRYPT");

        if (!Objects.equals(tenant, record.tenant())
                || !Objects.equals(objectId, record.objectId())
                || record.keyRef() == null
                || record.keyVersion() == null
                || !policy.approvedForDecryption(
                        tenant, record.keyRef(), record.keyVersion())
                || record.wrappedDek() == null
                || record.wrappedDek().length == 0
                || record.nonce() == null
                || record.nonce().length != NONCE_BYTES
                || record.ciphertextWithTag() == null
                || record.ciphertextWithTag().length < TAG_BITS / 8) {
            throw new SecurityException("Untrusted encrypted record");
        }

        byte[] dek = kms.unwrapDataKey(
                record.keyRef(), record.wrappedDek(),
                context(tenant, objectId));
        if (dek == null || dek.length != DEK_BYTES) {
            throw new SecurityException("Invalid KMS data key");
        }

        try {
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.DECRYPT_MODE,
                    new SecretKeySpec(dek, "AES"),
                    new GCMParameterSpec(TAG_BITS, record.nonce()));
            cipher.updateAAD(aad(tenant, objectId));

            // doFinal verifies tag; failure => never return plaintext.
            return cipher.doFinal(record.ciphertextWithTag());
        } finally {
            Arrays.fill(dek, (byte) 0);
        }
    }
}
~~~

### 7.1. Why Does This Example Avoid Hard-Coding Keys?

1. **No constants holding raw DEKs/KEKs exist**. KMS generates DEKs on demand and manages the KEK.
2. Key references come from a **trusted `KeyPolicy`**, never from arbitrary client requests.
3. Application holds **plaintext DEKs only transiently in memory**, clearing the array when done.
4. **Tenant/object/purpose** flow into both KMS context and AAD with deterministic encoding; values come from authenticated sources.
5. Ciphertexts and wrapped DEKs include **key reference and version**, supporting rotation/restore.
6. **No fallback** to a constant key when KMS fails; exceptions fail closed at the operational layer.
7. API checks permissions beforehand; **KMS IAM still enforces independently** at execution.

### 7.2. Limitations to Address Before Production

- **KMS adapter missing:** must implement SDK calls, workload identity, timeouts, rate limits, auditing, and encryption context per provider contract.
- **`KeyPolicy` is a critical trust path:** fetch owner/tenant/key versions from a protected server-side source, never trusting request bodies or headers.
- **Java records holding `byte[]` are mutable:** production should apply defensive copies, size limits, and schema/version checks.
- **`Arrays.fill` does not prove complete secret erasure:** `SecretKeySpec`, providers, and the JVM may hold memory copies; disable core dumps and minimize plaintext lifetimes.
- **Random nonces still carry collision probability**, though one fresh DEK per object in the demo bounds per-key invocations. When caching/reusing DEKs, enforce strict key/nonce policies and encryption budgets.
- **No backup/recovery pipeline** in the example: destroying old KMS key versions can render ciphertexts unreadable.
- **Logic/policy bugs can still occur** if `authorize` or `approvedForDecryption` is flawed; write negative/integration tests.
- **KMS returning plaintext DEKs to the app** carries trade-offs; for stricter boundaries, consider executing encryption directly inside KMS/HSM where product capabilities and throughput allow.
- Returning `keyVersion` is a **system abstraction**, not a guarantee every provider exposes material versions directly; the adapter must supply a **verifiable reference** per contract.

### 7.3. Configuration Example: Key Reference, Not Secret

~~~properties
# Deployment config example: key reference, containing no raw key bytes.
billing.crypto.kekRef=kms://production/billing/approved-kek
billing.crypto.format=envelope-v1
~~~

A key-reference property must never be editable by end users or pointed outside scope. Even if using an environment variable `BILLING_KEK_REF`, it is purely an **administrative reference**, never a place to load a plaintext raw KEK.

## 8. How to Avoid Hard-Coding Digital Signing Keys

For private signing keys, a strong architecture is **KMS/HSM Sign-as-a-Service** instead of loading a `PrivateKey` from a PEM file bundled inside a JAR:

~~~text
Payment Service
  -> verify event signing authorization and canonicalize payload
  -> KMS/HSM Sign(keyRef, message/digest per API)
  <- signature
  -> publish event + signature + key ID/version

Ledger Service
  -> fetch public key from trusted registry/JWKS/PKI
  -> Verify + check issuer, audience, tenant, event ID, replay
  -> record ledger entry only if all checks pass
~~~

**No need to hold private keys in source code or every container.** Yet a signer authorized to call `Sign` can still be abused; enforce policies on **signable content, caller identity, key usage, rate limits, approvals where needed, and auditing**.

### 8.1. Public Keys Are Non-Secret, Yet Must Be Trusted

An Ed25519 public key in configuration can be a valid **trust anchor** or key pin by architecture. It does not violate "never hard-code secrets." However, if a verifier pulls a public key/JWKS URL from an unverified token, an attacker can generate a rogue key pair and valid signatures under their fake public key.

Verifiers must bind **issuer, domain/service identity, purpose, algorithm, and key ID** to a **securely provisioned trust source**. Rotation must publish S2 before signing with it, and handle S1's trust window per policy.

### 8.2. Why Not Share One HMAC Secret Across All Services?

HMAC/KMAC requires all parties to know the same secret. If a hard-coded secret is copied across ten services, **one compromised service can forge messages impersonating any other service** in the shared scope. Instead:

- Separate keys by **service/tenant/purpose**.
- Use secret manager/KMS/HSM per policy.
- Include **key ID/version** so receivers pick the right valid secret.
- Keep a bounded acceptance window for the old MAC during rotation.
- Never share the same HMAC secret for AES, password pepper, or JWT signing outside an evaluated design.

## 9. Key Rotation Workflow When Hard-Coding Is Discovered

Finding a hard-coded key in a repository is not just "fix one line of code." Assume **unauthorized parties may have already obtained the key** unless evidence proves otherwise.

### 9.1. Response Sequence

1. **Identify the secret:** raw AES key, private key, HMAC secret, PSK, pepper, API token, or merely a key ID/public key? Do not assume every key-like string is a secret.
2. **Scope exposure:** repositories, branches, commits, artifacts, containers, environments, tenants, services, and duration of exposure.
3. **Assess impact:** was the key used for ENCRYPT/DECRYPT, SIGN/VERIFY, MAC, WRAP/UNWRAP, or auth? Which data/signatures depend on it?
4. **Stop ongoing leakage:** stop logging/packaging secrets; lock down affected repos; isolate credentials or key usage per incident commander.
5. **Generate replacement keys from a trusted source:** use proper KMS/HSM or providers with new owner/usage/version and least privilege.
6. **Migrate consumers:** update signers/verifiers, encrypted data, internal services, and PSK systems per migration plan.
7. **Replace material where needed:** if a **DEK** leaked, evaluate re-encryption; if a **private signing key** leaked, investigate forged signatures and update trust/revocation; if a **KEK** leaked, assess wrapped DEKs and unwrap rights.
8. **Revoke legacy keys:** disable/revoke safely, avoiding premature destruction while dependent backups/historical ciphertexts remain.
9. **Purge secret locations:** Git history, CI logs/artifacts, image tags, tickets, and backups **within feasible and valid procedures**; never claim scrubbing replaces rotation.
10. **Monitor and post-mortem:** audit key usage, revocation state, lingering old-version callers, improve secret scanning, and fix design gaps so it does not recur.

**Never paste leaked secret values into tickets or public checks.** Use approved fingerprints/incident IDs and restricted evidence vaults; even hashing a low-entropy key requires care because it can aid offline guessing.

### 9.2. Distinguishing Types of Rotation

| Compromised Key | Is Swapping Key Reference Alone Enough? | Actions to Consider |
| --- | --- | --- |
| **Data-encrypting AES DEK** | **No.** | Generate new DEK, re-encrypt protected data; assess exposed plaintext/backups. |
| **DEK-wrapping KEK** | **Not necessarily.** | Investigate potentially exposed DEKs, rewrap/swap KEK, and re-encrypt if DEKs leaked. |
| **Digital signing private key** | **No.** | Revoke signing rights and trust appropriately, issue new key, inspect historical signatures for forgery. |
| **HMAC secret / PSK** | **No.** | Issue fresh secrets to parties, cut off old acceptance window, invalidate affected sessions/tokens. |
| **Non-secret Key ID** | Material rotation may **not be needed**. | Fix config/permissions or obscure metadata if separate risk exists; verify no secret accompanied it. |
| **Public key / CA certificate** | Not automatically safe just because public. | Verify trust source, integrity, and replacement per PKI/trust policy. |

If a key suffered **AES-GCM nonce reuse**, replacing the key later does not restore confidentiality to past ciphertexts. Assess affected data per threat model.

### 9.3. Do Not Destroy Old Keys Before Verifying Dependencies

If an old DEK encrypted historical backups, destroying it causes permanent data loss. Key inventories must track **material versions, predecessors, ciphertexts, wrapped DEKs, backups, retention, and consumers**. Conversely, when performing **crypto-shredding**, verify all in-scope key copies were destroyed before claiming data is unrecoverable.

## 10. CI/CD, Code Review, and Detecting Hard-Coded Keys

**Prevention** starts before secrets enter Git, rather than relying solely on post-deploy alerts.

### 10.1. Recommended Controls

- **Pre-commit/CI secret scanning:** detect PEM private keys, tokens, passwords, and anomalous entropy using key-specific rules.
- **Git history and artifact scanning:** scan history and image/build outputs within authorized scope, not just current PR diffs.
- **Static analysis/policy-as-code:** forbid unsafe RNG APIs in secret paths; flag constant `SecretKeySpec` or secret literals in source.
- **Infrastructure reviews:** block `ENV SECRET=...`, unprotected plaintext IaC state, and broad shared credentials.
- **Environment isolation:** separate key references and IAM principals across test/staging/prod; block dev runners from decrypting prod.
- **Mandatory security review:** require qualified reviewers on changes to KMS key IDs, trust stores, signing keys, and encryption contexts.
- **Dependency management:** use vetted crypto libraries/KMS SDKs; ban unverified copy-pasted "encrypt util" snippets.
- **Observability:** measure KMS latency/errors, key usage, and rotation readiness without logging key material.
- **Response playbooks:** when scanners detect real secrets, auto-notify owners and run rapid rotate/revoke workflows.

### 10.2. Never Trust Scanners Blindly

Scanners miss secrets split into pieces, obfuscated, derived from fixed seeds, or injected at runtime; they also trigger false positives on public keys, key IDs, or dummy test strings.

Combine **code reviews, IAM policy reviews, threat modeling, negative tests, and runtime checks**. Never paste a real secret into an unapproved online tool just to "check if it's a key."

### 10.3. Tests Must Never Use Production Keys

In unit tests, use **freshly generated per-run test keys** or fixed **non-production** test vectors to verify algorithms. When using fixed test vectors, label them **TEST ONLY**, isolate environments, and ensure they can never act as production fallbacks if KMS fails.

**Test reproducibility is no excuse for fixed production secrets.** Inject mock `KeyProvider` dependencies in tests to control outputs without hardcoding keys in deployable code.

## 11. Testing Application Behavior When KMS/Secret Stores Fail

A dangerous pattern:

~~~text
try:
    return KMS.GetKey(...)
catch:
    return BUILT_IN_DEFAULT_KEY   # WRONG
~~~

For sensitive data, **fail closed** is the default: never fall back to a hard-coded local key and never skip verification when KMS times out.

| Scenario | Expected Application Behavior |
| --- | --- |
| **KMS AccessDenied** | Reject operation; no fallback to shared keys. |
| **KMS temporarily unavailable** | Bounded retry with backoff; log error safely, never skip encryption. |
| **Invalid key reference** | Reject; never let callers select out-of-scope keys. |
| **Alias switches version** | New data uses active key; old data remains decryptable per metadata/policy. |
| **Signing private key revoked** | Cannot create new signatures; verifiers receive trust update and handle old signatures per policy. |
| **Bad AES-GCM tag** | Return no plaintext; never ignore failure. |
| **Tenant mismatch** | Authorization denies prior to Decrypt/Unwrap. |
| **DEK cache expired/revoked** | Evict secret from cache where possible; never continue unauthorized use. |
| **Backup holds old key version** | Restore uses exact authorized KMS version/source rather than "trying every key." |
| **Production configured with test key ID** | Detect misconfiguration; fail startup / block sensitive processing. |

Solve high availability through **HA, provider recovery, bounded key caching, DR, and approved error budgets**, never cryptographic backdoors.

## 12. Scenario Walkthrough: Payment, Billing, and Ledger

Suppose a platform has three services:

- **Billing Service:** encrypts invoices with AES-GCM; DEKs generated/wrapped under a KEK in KMS.
- **Payment Service:** signs payment events using an Ed25519 private key in HSM/KMS.
- **Ledger Service:** verifies signatures using public keys S1/S2 from a trusted source.

### 12.1. Flawed Initial Design

~~~text
Billing Service:
  String BILLING_AES_KEY = "...";   // identical across all instances/tenants
  AES-GCM nonce = 12 zero bytes;    // reused under the same key

Payment Service:
  Ed25519 private key in resources/private.pem inside the JAR

Ledger Service:
  reads public key from the event payload, then Verifies signature with that key
~~~

**Three independent flaws:**

1. Billing **exposes/duplicates the DEK** and **reuses nonces**, severely breaking AES-GCM security.
2. Payment **bundles its signing private key** inside the artifact; anyone holding the JAR can extract it and forge signatures.
3. Ledger lacks a **trust anchor**; an attacker can mint their own key pair, sign events, and attach their own public key.

### 12.2. Improved Design

1. Billing reads a **controlled KEK reference** from production config; IAM allows only Billing workloads to call exact APIs.
2. Each object is protected by a **high-entropy DEK** via KMS; stores wrapped DEK, nonce/tag, schema, AAD, and key reference/version.
3. Prior to Decrypt, Billing checks caller access rights for the tenant and invoice ID.
4. Payment invokes KMS/HSM `Sign` on canonicalized messages without exporting the private key.
5. Ledger fetches public keys from a **trusted issuer/JWKS/PKI**, verifying signature, audience, tenant, event ID, and anti-replay.
6. When rotating S1 → S2, Ledger receives/trusts S2 before Payment signs with it; S1 follows historical and incident policies.
7. Key inventory tracks owners, versions, predecessors, and dependencies to support rewrap, re-encrypt, and revocation/destruction.
8. Audits record actor, key ID, operation, outcome, and reason codes—**never DEKs, private keys, or plaintext**.

### 12.3. What If a Binary Containing a Private Key Was Already Shipped?

Removing `private.pem` in the next release will not revoke old copies customers already downloaded. Treat the private key as **potentially compromised**, assess issued signature scope, revoke/replace keys, update verifier trust, and monitor suspicious events. Impact depends on what the key signed, which releases held it, and who accessed the binaries.

## 13. Pre-Merge / Pre-Deployment Checklist

1. Are there **zero raw keys, private keys, PSKs, peppers, or secret seeds** in source, test artifacts, Dockerfiles, public IaC state, or shipped binaries?
2. Is key material generated by **CSPRNG/KMS/HSM** matching approved algorithms and protection levels?
3. Does code distinguish **key references/public keys** from **secret key material**?
4. Are workload identities securely provisioned without hard-coding long-lived cloud credentials?
5. Do IAM and KMS policies restrict **resource, operation, environment, principal, and tenant** as tightly as feasible?
6. Are DEKs, KEKs, signing private keys, MAC keys, and session keys separated by purpose?
7. Does AES-GCM enforce **nonce uniqueness**, AAD, tag verification, and appropriate key-usage limits?
8. Do ciphertexts store **wrapped DEKs, key references/versions, nonces/tags, and schemas** needed for restore/rotation?
9. Do signature verifiers load public keys from trusted stores/JWKS/PKI rather than arbitrary requests?
10. Does the app check **data authorization** prior to calling KMS Decrypt/Sign?
11. On KMS failure, does it **fail closed** instead of falling back to a static secret?
12. Are cache/memory lifetimes minimized and plaintext/DEKs/private keys excluded from logs?
13. Are plans ready for **versioned rotation, migration, revocation, backup inventory, and destruction**?
14. Does CI/CD enforce secret scanning, artifact scanning, environment-scoped build permissions, and alert playbooks?
15. Are negative tests covering tampered ciphertexts, wrong tenants, wrong key IDs, invalid signatures, and revoked key versions?
16. Are KMS and app operations audited with actor, key ID, timestamp, and outcome without exposing secrets?
17. Are test keys completely isolated from production?
18. Are key owners and emergency incident/escalation procedures explicitly documented?

## 14. Self-Check Questions

1. Why is a hard-coded AES-256 key insecure if someone obtains the source or binary?
2. Do Base64, hex, or obfuscation turn an embedded secret into a protected secret? Why?
3. How does a **KMS key ID** differ from a **plaintext DEK/KEK**?
4. Does a public key in a trust store violate "never hard-code secrets"? What is needed to trust it?
5. Why is moving an AES key from a Java constant into an environment variable still insufficient?
6. What happens if the same DEK/nonce is reused across multiple instances?
7. What do **`KeyGenerator`** and **`SecureRandom`** provide, and what do they still lack compared to production key management?
8. Why must private signing keys never be packaged inside Android APKs or distributed JARs?
9. When a KMS key is **non-exportable**, who can still abuse `Sign` or `Decrypt` permissions?
10. In envelope encryption, how long should developers generally retain a **plaintext DEK**?
11. When a secret enters Git history, why is committing its deletion insufficient?
12. If a DEK leaked, does rotating the KEK / rewrapping the DEK make old ciphertexts confidential again?
13. How do you rotate signing key S1 → S2 without causing consumers to reject valid new signatures?
14. Why does a **passing secret scanner** not guarantee no hard-coded secrets exist anywhere?
15. If KMS returns `AccessDenied`, may an app use a hard-coded default key to avoid downtime?
16. Before destroying an old key, which dependencies and backups must the key inventory inspect?

**Remember:** **Never hard-coding keys** is a foundational rule of **key generation and key management**: **never embed secrets in source, config, artifacts, or clients**; instead generate and use keys through cryptographic random sources, KMS/HSM, or approved secret management. Applications should carry **key references, policies, metadata, and lifecycle handling**, while key usage permissions stay scoped and audited. When a key leaks, **revoke/rotate material and assess dependent data** rather than merely deleting a line from a repository. Ultimate security demands **proper authorization, proper AEAD/nonces, authenticated signatures, rotation/recovery, and audit evidence** across the entire key lifecycle.
