# Developer responsibility – The developer's duties in cryptographic key management

**Developer responsibility** in cryptographic key management is the set of decisions and actions a software engineer must take so an application **creates, receives, uses, protects, replaces, and retires keys safely**. Developers typically do not operate HSM hardware directly, grant root KMS permissions, or approve organization-wide key destruction; however, **application code, integration configurations, and business workflows** determine whether keys are misused, leaked in logs, suffer nonce reuse, or cross tenant boundaries.

This lesson belongs to the **Roles and responsibilities** chapter of **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**. Developer duties must align with the lifecycle **generate → provision → store → use → rotate → revoke → destroy**, connecting symmetric cryptography, asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing.

> **Principle:** **KMS/HSM protects keys and enforces part of the policy; the developer is responsible for proper integration and protecting the usage context.** Having KMS does not automatically make an application secure if the application authorizes the wrong tenant, trusts forged public keys, reuses AES-GCM nonces, or logs DEKs.

## 1. Responsibility boundaries: what do developers do and with whom do they coordinate?

Key management is a **shared responsibility with clear boundaries**. When every team assumes another team handles the keys, vulnerabilities appear in the seam between application and infrastructure.

| Role | Typical responsibilities | Where developers must coordinate |
| --- | --- | --- |
| **Developer / application owner** | Identify data to protect; select library/API usage; bind keys to tenant, purpose, and object; handle errors; never log secrets; implement migrations and tests. | Provide cryptographic requirements, app changes, legacy data read tests. |
| **Security / cryptography architect** | Define approved algorithms, key lengths, cryptoperiods, threat models, exceptions, and review criteria. | Design reviews, protocol standardization, risk acceptance. |
| **KMS/HSM / platform team** | Operate key management service, availability, IAM, backup/recovery, monitoring, key rotation capability. | Supply key references, API permissions, key usage policies, and key replacement. |
| **IAM / identity team** | Workload identities, tokens/certificates, grants, principal lifecycles. | Use environment-specific workload identities; never embed static credentials. |
| **SRE / operations** | Deploy configs, metrics, runbooks, incident response, DR, and rollbacks. | Coordinate canaries, alerts, timeouts, caching, recovery drills. |
| **Data / business owner** | Data classification, retention, tenant scope, and business permissions. | Confirm who may decrypt, retention duration, and crypto-erasure needs. |
| **Auditor / compliance** | Verify evidence and policy enforcement. | Supply non-sensitive metadata logs; verify traceability and changes. |

**Developers cannot unilaterally decide** whether a KEK must be destroyed immediately, whether a root key may be exported, or whether a certificate carries legal standing. However, developers must know **who the owner is, how to request approval, and what the application must change** once authorized owners decide.

### 1.1. Distinguishing responsibility, accountability, and ownership

- **Responsibility – execution:** writing code, configuring integrations, testing, and operating specific steps.
- **Accountability – final decision owner:** approving or owning final outcomes per organizational structure.
- **Ownership – asset/key steward:** defining purpose, scope, retention, and incident contacts.

A task may involve many **contributors**, yet critical decisions—such as promoting a production signing key or destroying a predecessor KEK—need **one clear accountable authority**.

## 2. Developers start from security requirements and threat modeling

Before adding `Cipher.getInstance(...)` or calling KMS, the developer must identify **what is being protected and against which threats**.

Minimum checklist of questions:

1. **Which data needs confidentiality?** Passwords, PII, payment details, API secrets, financial data, or other records?
2. **Which properties are required?** Confidentiality, integrity, authentication, replay resistance, non-repudiation, or availability?
3. **Who is permitted to use the key?** Which workload, tenant, or user; are **Decrypt/Sign/Unwrap** separated?
4. **Where does the key live?** Non-exportable KMS/HSM, secret manager, ephemeral memory, or application config?
5. **How many copies exist?** Databases, caches, queues, backups, logs, tracing, CI artifacts?
6. **How will keys rotate?** Are key IDs, versions, predecessors, legacy reads, and migrations supported?
7. **What happens if a key is lost or exposed?** Loss of data readability, forged signatures, cross-tenant reads?
8. **How long must protection last?** Minutes, years, or long-term verifiable signatures?

The answers dictate the **key management model**—rather than copying a snippet online and forcing one key pattern everywhere.

### 2.1. Distinguishing encryption, digital signatures, MAC, and password hashing

| Problem | Suitable primitive/protocol | Common developer mistakes to avoid |
| --- | --- | --- |
| Confidentiality & integrity of stored data | AEAD such as **AES-GCM** with DEK/KEK and proper nonces. | Using AES/ECB, reusing GCM nonces, skipping tag checks, sharing fixed keys. |
| Source authentication of an event/release | **Digital signatures** (Ed25519, ECDSA, RSA-PSS) per protocol. | Skipping public-key origin checks, verifying signature without business authorization. |
| Message authentication between secret-sharing parties | **HMAC/KMAC** with dedicated key usage. | Using plain hash instead of MAC, or sharing secrets across purposes. |
| Storing user passwords | **Argon2id/scrypt/bcrypt/PBKDF2** with salt and proper work factor. | Using plain SHA-256(password); treating password hashes as AES keys. |
| Service-to-service session key establishment | **TLS 1.3/mTLS** or vetted AKE protocols. | Hand-rolling X25519 + AES-GCM without peer authentication. |
| Purpose-specific key derivation from suitable material | **Standard HKDF/KDF** with domain separation. | Concatenating secret strings or using HKDF directly as offline-resistant password hashing. |

**Never roll your own crypto primitives.** Developers should use organization-approved libraries/providers and verify **API contracts, error handling, data formats, key usage, and compatibility**.

## 3. Developer responsibilities across key lifecycle phases

| Phase | What developers must do | Collaborating parties | Risk if skipped |
| --- | --- | --- | --- |
| **Generate** | Invoke standard key-gen APIs; use proper **CSPRNG**; specify purpose, algorithm, key size, and scope. | Security, KMS/HSM team. | Weak keys, predictable seeds, or wrong-purpose keys. |
| **Provision/register** | Use **key references** from trusted sources; attach owner/tenant/environment; never hardcode key material. | IAM, platform, key registry. | App grabs wrong key or trusts forged public key. |
| **Store** | Keep private/secret keys out of source, images, plaintext configs, logs; limit DEK lifetime in RAM. | Platform, secret manager, KMS. | Secrets leak via Git, dumps, backups, or observability. |
| **Use** | Pick right API, nonce, AAD, key usage; check authorization before Decrypt/Sign; fail closed on errors. | Security, data owner. | Undetected tampering; privilege escalation; cross-tenant leaks. |
| **Rotate** | Support key ID/version, old-version read compatibility, migration/rewrap/re-encrypt, canary, controlled rollback. | KMS, SRE, data owner. | Unreadable data; new signatures rejected by consumers. |
| **Revoke/disable** | Stop calling exposed keys; invalidate caches/sessions; update trust and key mappings; surface clear errors. | Security response, IAM, platform. | Compromised keys continue to be used or trusted. |
| **Destroy** | Inventory app-managed ciphertexts/backups and dependencies; confirm migration before deletion. | Owner, security, KMS, operations. | Permanent data loss or claiming destruction while copies remain. |

**Developers must never delete all old keys as soon as a new deployment succeeds.** For example, an older DEK version may still be required to decrypt archives; a retired signing private key may not be needed to verify old signatures, yet **its public key and historical trust evidence** must still be retained per policy.

## 4. Designing proper key boundaries: DEK, KEK, and key references

In **envelope encryption**, developers typically never see the **KEK (Key Encryption Key)**. KMS/HSM holds or operates the KEK, while the application uses a **DEK (Data Encryption Key)** to encrypt data and stores the **wrapped DEK**.

~~~mermaid
flowchart TD
    REQ["App authenticates workload + checks tenant permissions"] --> KMS["KMS GenerateDataKey by KEK ID/context"]
    KMS --> DEK["Ephemeral plaintext DEK in app memory"]
    KMS --> WRAPPED["Wrapped DEK + key reference"]
    REQ --> DATA["Authorized plaintext"]
    DEK --> GCM["AES-GCM: nonce + AAD + data"]
    DATA --> GCM
    GCM --> STORE["Ciphertext + tag + nonce + wrapped DEK + key ID"]
    WRAPPED --> STORE
    STORE --> READ["Read authorized record"]
    READ --> UNWRAP["KMS Decrypt/Unwrap with matching context"]
    UNWRAP --> GCM_READ["AES-GCM verify tag and decrypt"]
~~~

**Critical authorization point:** Developers must verify **whether the user/workload is authorized on the target data object before calling KMS**, rather than treating a successful KMS Decrypt call as proof of access rights.

### 4.1. Metadata that must accompany ciphertext

- **Algorithm and format version**, e.g., envelope-v1/AES-GCM.
- **Nonce/IV** and authentication tag matching the AEAD format.
- **Wrapped DEK** plus **KEK key reference**, when required by the API/provider.
- **Key material version** or provider-supported pointer to the exact key generation.
- **Encryption context / AAD** binding **tenant, object, purpose**, and critical fields.
- **Integrity-protected metadata** so attackers cannot swap tenant/key references unnoticed by verifiers.

Some KMS providers embed key references or material versions inside their encrypted blob; developers must follow provider conventions rather than **assuming every KMS decrypts using identical aliases or version IDs**.

### 4.2. Distinguishing KMS controls from business controls

| Layer | Question checked | Example |
| --- | --- | --- |
| **KMS/IAM** | Which workload can call GenerateDataKey, Encrypt, Decrypt, Sign, Unwrap on this key ID? | billing-prod can Decrypt billing KEK; analytics-dev cannot. |
| **Encryption context/AAD** | Which tenant, object, and purpose is the data bound to? | tenant=A, object=invoice-123. |
| **Application authorization** | Is the current caller permitted to read invoice-123 of tenant A? | User X belongs only to tenant A. |
| **Database/object ACL** | Which object ciphertexts may be fetched? | Query filters by tenant and ownership. |
| **Audit** | Who was allowed/denied, which key ID ran, what happened? | Never log plaintext or DEKs. |

**KMS only sees the authorized workload and the context passed to it under policy.** If a developer blindly forwards an attacker-supplied `tenantId`, KMS will happily operate on **the wrong parameters**. Context must be bound to **authenticated identities and verified database objects**.

## 5. Secure key management in source code and pipelines

### 5.1. Never store key material in code or deployment configs

Avoid these anti-patterns:

~~~java
// WRONG: hardcoded key in source code shared across deployments.
byte[] aesKey = "1234567890abcdef1234567890abcdef".getBytes();

// WRONG: non-cryptographic PRNG.
java.util.Random weakRandom = new java.util.Random(12345);

// WRONG: printing secret to logs.
logger.info("data-key = {}", secretKeyBytes);
~~~

In production:

- Store only **KMS key IDs/ARNs/references, secret references, and non-secret metadata** in approved configs.
- Use short-lived **workload identities** or platform-issued authentication instead of long-lived access keys baked into images.
- Never commit private keys, keystore passwords, or secrets into Git, container layers, shared test fixtures, docs, or pull requests.
- When using a **secret manager**, fetch secrets via authorized APIs, bound caching, and keep secrets out of tracing/logging.
- Distinguish **configuration passwords**, **API tokens**, **signing keys**, and **encryption keys**; never share one secret across purposes.

**Environment variables are not an inherently secure secret store.** Platforms may inject secrets via environment variables as a delivery mechanism, yet secrets can still leak through process dumps, debug endpoints, environment printing on crash, or container inspection permissions. Understand your runtime threat model.

### 5.2. Permissions and environments

Apply **least privilege**:

- Dev, test, and production **must never share** KEKs, private signing keys, or real data without special justification and approval.
- Workloads receive only necessary API permissions: verifiers usually need only public keys/Verify, never Sign.
- Data encryption services must not hold **DeleteKey**, **ScheduleKeyDeletion**, **ExportKey**, or root policy admin rights.
- Separate **Sign/Decrypt/Unwrap** permissions from permissions to **create/approve/destroy** key material where appropriate.
- Never allow user input to arbitrarily select **key ID, algorithm, issuer, certificate URL**, or KMS endpoint.
- Partition scope by tenant and application; restrict cross-account/cross-region access appropriately.

**A non-exportable private key is not immune to misuse:** a compromised workload holding **Sign** can still sign forged payloads. Developers must restrict **conditions under which data may be submitted for signing** and place policy checks at authoritative decision points.

## 6. Proper use of cryptographic APIs under developer responsibility

### 6.1. AES-GCM: nonces, AAD, tags, and key limits

**AES-GCM** provides both encryption and ciphertext authentication. Developers must:

1. Use standard APIs such as `AES/GCM/NoPadding`; never implement GCM manually.
2. **Never reuse the same nonce under the same key.** With random 96-bit nonces, enforce per-key invocation counts and collision budgets; at large scale, use a durable nonce/counter strategy.
3. Supply consistent **AAD** during both encrypt and decrypt, such as domain, tenant, and object ID from authenticated sources.
4. **Never skip the authentication tag** or treat decrypted bytes as trustworthy before tag verification succeeds.
5. Enforce appropriate **key usage/lifetime**; rotation does not replace controlling `(key, nonce)` reuse.
6. Act on decrypted data only after tag verification and business authorization succeed.

**Nonces need not be secret, yet uniqueness per key is mandatory.** A good nonce cannot rescue an application that misuses DEKs/KEKs across invalid purposes.

### 6.2. Digital signatures: validate the public key before Verify

For **Ed25519/ECDSA/RSA-PSS**, developers are responsible for:

- Signing **the exact bytes** of messages and business-meaningful fields using canonical encoding or an unambiguous format.
- Verifying **issuer, audience, purpose, key usage, and key ID** against a trusted registry/JWKS/PKI.
- Never trusting a public key embedded directly in an incoming request without identity verification.
- Never conflating "valid signature" with "signer is authorized for every action"; still check business authorization and replay protection.
- During rotation, distribute the **new public key to verifiers first**, maintain old-key trust windows per policy, and handle compromised keys separately.
- Never log **signing private keys or seeds** in audits.

For release artifacts, **verify digests and signatures/provenance before deployment**; a valid signature from a trusted key does not alone prove the build pipeline itself wasn't compromised.

### 6.3. Password KDFs and key derivation

- **Password hashing:** use Argon2id or another approved algorithm; store salt, algorithm, and work factor to support future upgrades.
- **HKDF:** use on high-entropy key material such as X25519/ECDH shared secrets to derive purpose-specific keys; **never replace slow password hashing** for weak human passwords.
- **Salt:** usually public and properly generated; **pepper** is a secret managed separately if the design employs one.
- **Domain separation:** never share the same key/output arbitrarily across HMAC, AES, and signing.
- **CSPRNG:** use `SecureRandom` or provider/KMS key generation APIs; never seed with `Math.random()`, `Random`, or timestamps.

## 7. Java 17 example: developer integrating envelope encryption at the right boundary

The following example illustrates **application code** protecting invoice data via AES-GCM with **KMS-issued DEKs**. A minimal `KmsKeyClient` interface models two operations:

- **generateDataKey:** KMS creates a new DEK and returns a **temporary plaintext DEK** plus a **wrapped DEK**.
- **decryptDataKey:** KMS checks permissions and context, then unwraps the DEK to decrypt an authorized record.

A real KMS adapter **is omitted here**; developers must use their provider's SDK and never invent mock wrapping. Each **encrypt** call here uses a **fresh DEK**, reducing nonce-reuse risk per DEK, yet nonces and usage limits still must follow policy.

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

public final class DeveloperKeyHandlingExample {
    private static final SecureRandom RNG = new SecureRandom();
    private static final String APPROVED_KEK = "billing-prod-kek";
    private static final int AES_KEY_BYTES = 32;
    private static final int GCM_NONCE_BYTES = 12;
    private static final int GCM_TAG_BITS = 128;

    // In production: adapter authenticates via workload identity;
    // IAM policies constrain keyId and encryption context.
    public interface KmsKeyClient {
        DataKey generateDataKey(
                String keyId, Map<String, String> context) throws Exception;

        byte[] decryptDataKey(
                String keyId, byte[] wrappedDek,
                Map<String, String> context) throws Exception;
    }

    public record DataKey(byte[] plaintextDek, byte[] wrappedDek) {}

    public record EncryptedInvoice(
            String tenantId, String invoiceId, String kekId,
            byte[] wrappedDek, byte[] nonce, byte[] ciphertextWithTag) {}

    private static Map<String, String> context(
            String tenantId, String invoiceId) {
        // Caller must verify tenant/invoice permissions beforehand!
        return Map.of("purpose", "billing-invoice-v1",
                "tenant", tenantId, "invoice", invoiceId);
    }

    private static byte[] aad(String tenantId, String invoiceId)
            throws Exception {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        DataOutputStream out = new DataOutputStream(bytes);
        for (String field : new String[] {
                "billing-invoice-v1", tenantId, invoiceId }) {
            byte[] utf8 = field.getBytes(StandardCharsets.UTF_8);
            out.writeInt(utf8.length);
            out.write(utf8);
        }
        out.flush();
        return bytes.toByteArray();
    }

    public static EncryptedInvoice encrypt(
            KmsKeyClient kms, String tenantId, String invoiceId,
            byte[] plaintext) throws Exception {
        Objects.requireNonNull(kms);
        Objects.requireNonNull(plaintext);
        if (tenantId == null || tenantId.isBlank()
                || invoiceId == null || invoiceId.isBlank()) {
            throw new IllegalArgumentException("Invalid invoice identity");
        }

        // Verify business authorization before calling this method.
        DataKey dataKey = kms.generateDataKey(
                APPROVED_KEK, context(tenantId, invoiceId));
        if (dataKey == null || dataKey.plaintextDek() == null
                || dataKey.plaintextDek().length != AES_KEY_BYTES
                || dataKey.wrappedDek() == null
                || dataKey.wrappedDek().length == 0) {
            throw new SecurityException("Invalid data key from KMS");
        }

        byte[] plaintextDek = dataKey.plaintextDek();
        try {
            byte[] nonce = new byte[GCM_NONCE_BYTES];
            RNG.nextBytes(nonce);

            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.ENCRYPT_MODE,
                    new SecretKeySpec(plaintextDek, "AES"),
                    new GCMParameterSpec(GCM_TAG_BITS, nonce));
            cipher.updateAAD(aad(tenantId, invoiceId));
            byte[] encrypted = cipher.doFinal(plaintext);

            // Persist only after encrypt/doFinal completes successfully.
            // Wrapped DEK and context must stay bound to the right record.
            return new EncryptedInvoice(
                    tenantId, invoiceId, APPROVED_KEK,
                    dataKey.wrappedDek().clone(), nonce, encrypted);
        } finally {
            Arrays.fill(plaintextDek, (byte) 0);
        }
    }

    public static byte[] decrypt(
            KmsKeyClient kms, String authenticatedTenant,
            String expectedInvoiceId, EncryptedInvoice record)
            throws Exception {
        Objects.requireNonNull(kms);
        Objects.requireNonNull(record);

        // Never let DB records swap tenant/keyId arbitrarily.
        // Application authorization must confirm user/workload may
        // read this exact invoice before calling decrypt.
        if (!Objects.equals(authenticatedTenant, record.tenantId())
                || !Objects.equals(expectedInvoiceId, record.invoiceId())
                || !APPROVED_KEK.equals(record.kekId())
                || record.wrappedDek() == null
                || record.wrappedDek().length == 0
                || record.nonce() == null
                || record.nonce().length != GCM_NONCE_BYTES
                || record.ciphertextWithTag() == null
                || record.ciphertextWithTag().length < 16) {
            throw new SecurityException("Untrusted encrypted record");
        }

        byte[] plaintextDek = kms.decryptDataKey(
                APPROVED_KEK, record.wrappedDek(),
                context(authenticatedTenant, expectedInvoiceId));
        if (plaintextDek == null || plaintextDek.length != AES_KEY_BYTES) {
            throw new SecurityException("KMS returned an invalid data key");
        }
        try {
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.DECRYPT_MODE,
                    new SecretKeySpec(plaintextDek, "AES"),
                    new GCMParameterSpec(GCM_TAG_BITS, record.nonce()));
            cipher.updateAAD(aad(authenticatedTenant, expectedInvoiceId));

            // doFinal verifies the authentication tag; errors fail closed.
            return cipher.doFinal(record.ciphertextWithTag());
        } finally {
            Arrays.fill(plaintextDek, (byte) 0);
        }
    }

    private DeveloperKeyHandlingExample() {}
}
~~~

### 7.1. Which parts are the developer's responsibility in the example?

1. **Selecting standard APIs:** JCA `AES/GCM/NoPadding`, 96-bit nonce, 128-bit tag, without writing custom encryption algorithms.
2. **Separating KEK and DEK:** the app handles ephemeral plaintext DEKs in RAM and **never exports the KEK** from KMS.
3. **Using configured key references:** `APPROVED_KEK` is an identifier, **not key bytes**. Production should load this reference from protected config tied to environment/tenant.
4. **Context binding:** the same tenant/invoice/purpose feed both KMS context and AEAD AAD; AAD encoding uses **length prefixes** to avoid ambiguous string concatenation.
5. **Distrusting unvalidated records:** the code rejects unauthorized key IDs, tenant/object mismatches, and malformed fields.
6. **Enforcing authorization beforehand:** invoice read authorization must be verified via trusted identity sources; this helper **does not perform full authorization itself**.
7. **Failing closed:** on KMS or authentication tag errors, the code throws immediately without returning unauthenticated data.
8. **Reducing DEK lifetime:** zeroes the temporary DEK array in `finally`. While this **does not guarantee zeroization of all JVM/provider internal copies**, it avoids lingering references.

### 7.2. What is still missing before production use

This example is only an **application fragment**, not a complete system. Add:

- **Real KMS adapter:** workload authentication, timeouts, bounded retries, response/key ID verification, IAM/encryption context policies, and provider auditing.
- **Schema and versioning:** ciphertext format, algorithm IDs, key versions/predecessors, migration across KEKs and DEKs; the sample pins one KEK to demonstrate the trust boundary.
- **Stronger validation:** limits on input length, wrapped key size, concurrent records, and rate limits to mitigate DoS and KMS cost spikes.
- **Authorized data queries:** never accept a caller-supplied `invoiceId` without confirming it belongs to the authenticated tenant.
- **Multi-encryption workloads:** this example generates a fresh DEK per record; other architectures need nonce uniqueness, DEK caching, and per-key encryption limits.
- **Minimizing secret copies:** records/arrays may be mutable; production should use immutable types or defensive copies at API boundaries.
- **Atomic persistence:** never store ciphertext without also persisting its wrapped DEK, nonce, and metadata.
- **Incident handling and DR:** restore drills, backup dependencies, Decrypt rights on old versions, and key usage monitoring.
- **Integration tests:** mocked adapters in unit tests do not replace real IAM/policy verification in authorized environments.

**Special note:** For KMS services supporting **encryption context**, how context binds into DEK generation/unwrapping depends on the provider API; do not assume every KMS supports key-value maps or validates context identically.

## 8. Developers must design for rotation from day one

One of the most important responsibilities is **never coupling the system to an immutable key ID**.

### 8.1. KEK and DEK rotation

| Scenario | What developers must support | What must never be done |
| --- | --- | --- |
| **Changing KEK** | Data stores wrapped DEKs and enough references to unwrap with valid keys/versions; supports rewrap. | Swap alias and immediately delete old KEK while backups depend on it. |
| **Changing DEK** | Generate new DEK material, migrate/re-encrypt ciphertexts, or enforce multi-version policy. | Merely bump a DB version column while keeping old ciphertext and claiming rotation. |
| **Changing signing key** | Publish new public key to consumers before signing; support bounded old-version verification. | Trust arbitrary public keys via caller-supplied `kid`. |
| **Changing TLS identity** | Update certificates, trust chains, hostname/service identities, and client compatibility. | Disable certificate verification to "avoid rollout errors." |
| **Revoking exposed key** | Halt new operations, assess affected data/signatures/sessions, update trust and caches. | Merely rotate an alias without handling the compromised key or legacy data. |

### 8.2. Sample rollout sequence

~~~mermaid
flowchart TD
    P["Security/owner approves rotation"] --> CREATE["Platform/KMS creates new key version"]
    CREATE --> REGISTER["Registry records owner, purpose, version, predecessor"]
    REGISTER --> READY["Dev verifies read compatibility and consumer readiness"]
    READY --> SWITCH["Enable single-write / signing on new version"]
    SWITCH --> MIGRATE["Rewrap/re-encrypt or retain legacy read per policy"]
    MIGRATE --> VERIFY["Reconcile ciphertexts, backups, trust, and audits"]
    VERIFY --> RETIRE["Retire new-creation permissions on old version"]
    RETIRE --> DESTROY["Destroy only when dependencies clear and approved"]
~~~

Application rollback **does not equal key material rollback**. If the newer release already encrypted records under DEK v2, an older release that only understands v1 cannot read them. Developers must verify **backward/forward compatibility**, lock down schema versions, and use bounded canaries/feature flags.

### 8.3. During a suspected key compromise

When key material or workload credentials show signs of compromise, developers must coordinate to:

1. **Stop the leak:** turn off debug logging, revoke credentials, restrict Sign/Decrypt/Unwrap operations per owner/security decisions.
2. **Contain:** identify affected key IDs/versions, tenants, data or signatures, and instances that used the key.
3. **Cut over to a new key:** use tested deployment and rotation paths; never reuse a suspected compromised key.
4. **Remediate historical data:** re-encrypt if DEKs leaked, update trust if signing keys leaked, revoke affected sessions/tokens.
5. **Reconcile caches/backups:** ensure secret copies and old keys cannot be inadvertently reactivated.
6. **Evidence:** preserve event IDs, actors, key references, policy versions, and outcomes without pasting secrets into tickets.

**There is no magical `rotate()` call that erases past damage.** Swapping a KEK does not restore confidentiality to data encrypted under an already-exposed DEK.

## 9. Responsibilities in error handling and abuse prevention

Cryptographic code must **fail closed** on authentication or policy errors. Developers must distinguish **operational errors** (KMS timeout) from **security failures** (bad tag, bad signature, unauthorized access) without leaking excessive detail to callers.

| Situation | Safe handling |
| --- | --- |
| **AES-GCM tag mismatch** | Reject plaintext; never return unauthenticated decrypted output. |
| **Invalid digital signature** | Reject request; never cycle through random public keys outside the trust store. |
| **KMS AccessDenied** | Deny request; never fall back to a hardcoded/local secret key. |
| **KMS timeout** | Bounded retries with backoff per policy, avoiding uncontrolled request amplification. |
| **Key version not found** | Report actionable/investigable error; never try other tenants' keys. |
| **Encryption context mismatch** | Deny request; reconcile identity and object binding. |
| **Replayed message** | Check event ID, expiry, business nonce, sequence/idempotency. |
| **Debug/exception logs** | Log error code, key ID, and trace ID; never log DEK, plaintext, seed, or token. |
| **Traffic spike** | Apply rate limits, concurrency caps, and KMS cost/latency alerts; never drop protections for throughput. |

### 9.1. Caching and performance

**Never disable encryption for performance.** When KMS calls must be reduced:

- Evaluate SDK/provider-supported **data key caching** or a reviewed cache design.
- Bound **TTL, byte count, encryption count, and tenant/purpose scope** per cached key.
- Enforce nonce uniqueness **across the same DEK** when multiple instances or threads share cached material.
- Implement **cache invalidation** upon revocation/rotation so a compromised key does not remain active.
- Distinguish **caching public keys for Verify** from **caching private/secret keys**: their risk profiles differ sharply.

Never copy a DEK into an unvetted distributed cache merely to shave latency. KMS cost is an operational constraint, not a license to expand secret exposure.

## 10. Testing and code review for cryptographic responsibilities

Developers must turn security requirements into **repeatable test cases**. A unit test asserting "encrypt then decrypt works" proves only the happy path and misses critical flaws.

| Test case | Expected behavior |
| --- | --- |
| One byte flipped in ciphertext | AES-GCM fails with authentication error. |
| Nonce or AAD modified | Decrypt fails; mismatched context rejected. |
| Different tenant reads ciphertext | Authorization rejects **before** KMS Decrypt. |
| Client supplies arbitrary key ID | Blocked outside allowlist/trust policy. |
| KMS returns AccessDenied | Never falls back to a default key. |
| KEK rotated from v1 to v2 | New records use v2; legacy records still read per policy. |
| DEK swapped in wrapped metadata | Decrypt never returns unauthenticated plaintext. |
| New signing key S2 | Consumers receive public key S2 before signer switches. |
| Old signing key revoked | New requests rejected per trust policy. |
| Dev workload credentials call prod KMS | IAM denies access. |
| Password login uses KDF | Work factor/salt stored properly; no passwords/raw keys in logs. |
| Audit log | Captures investigative metadata without leaking DEKs, private keys, or plaintext. |
| DR restore | Metadata/backups and exact key versions recover under current permissions. |
| High concurrency | Bounds KMS/crypto load without exhausting RAM/CPU. |

### 10.1. Pull request review checklist

- **Key purpose:** is one key reused across multiple purposes without an evaluated design?
- **Data format:** are version, algorithm, key reference, and AAD explicit?
- **No weak crypto:** any ECB, custom password hashing, predictable RNG, or flawed custom ECDSA nonces?
- **No secret leaks:** do exceptions, logs, or traces print raw keys, plaintext, or credentials?
- **Trust protection:** are certificates/JWKS/issuers/hostnames verified and tenants bound?
- **KMS policy:** does the service hold overly broad rights? Can local tests accidentally hit production keys?
- **Rotatability:** can legacy records be read, versions swapped, apps rolled back, and keys revoked?
- **Failure handling:** do all authentication/decryption errors fail closed?
- **Testing:** are negative tests, concurrency tests, and authorized KMS integration tests included?
- **Observability:** are errors/latency tracked and audited without exposing secrets?

Standards docs, threat models, and security reviews must be updated whenever **algorithms, SDKs, KMS providers, or protocols** change. Swapping an API method name does not guarantee equivalent security properties.

## 11. Responsibilities in CI/CD and the software supply chain

Developers protect secrets not only at runtime, but across **build, test, and deployment pipelines**:

1. **CI credentials:** use ephemeral runner identities scoped to allowed repositories, branches, and environments for KMS calls.
2. **No production keys in unit tests:** use dedicated test keys, synthetic data, or safe mock adapters.
3. **Protect release signing:** only approved workflows may Sign with release keys; bind commits, artifact digests, and policy approvals.
4. **Dependency reviews:** keep crypto libraries, KMS SDKs, and providers maintained; evaluate API changes.
5. **Secret scanning:** block private keys/credentials from Git, artifacts, images, and logs; upon exposure, **revoke/rotate** rather than merely deleting visible commits.
6. **Environment-specific config:** production must never fall back to an unmanaged local keystore if KMS is unavailable.
7. **IaC/IAM reviews:** infrastructure-as-code permissions must be reviewed alongside application code.
8. **Canary deployments:** watch decrypt failures, signature verification, key version usage, and consumer readiness during rotation.

**Signing an artifact does not prove the build was secure.** Developers must protect source, workflows, and provenance; verifiers must check artifact digests, signer identities, and release policies.

## 12. Audit and observability: logging enough to investigate without exposing keys

A useful log event might look like:

~~~json
{
  "eventType": "ENVELOPE_DECRYPT_DENIED",
  "service": "billing-service",
  "environment": "production",
  "tenantRef": "tenant-anonymized-or-authorized-reference",
  "keyRef": "billing-prod-kek",
  "operation": "DecryptDataKey",
  "policyVersion": "billing-crypto-policy-v3",
  "reasonCode": "TENANT_SCOPE_DENIED",
  "requestCorrelationId": "trace-opaque-id",
  "result": "DENIED"
}
~~~

This is an **illustrative event format**, not a literal log requirement. Recording tenant names or key IDs must follow **data classification, retention, and access-control** rules.

Developers should build:

- **Authorized business events:** actor/workload, key ID/version, operation, outcome, timestamp, and authorization decision.
- **Aggregate metrics:** decrypt failure rate, KMS latency/timeouts, error codes, active key versions in use, rotation readiness.
- **Safe tracing:** correlation IDs to trace failures without pushing secrets, plaintext, or tokens into span attributes.
- **Alerts:** spikes in Sign/Decrypt, retired key calls, consumers missing updated public keys, tag errors, or per-tenant anomalies.
- **Log controls:** avoid indefinite retention, minimize PII, and restrict viewer access; audit trails need tamper-resistance.

**Never log:** raw DEKs/KEKs, private keys, session keys, seeds, passwords, full tokens, sensitive plaintext, or config dumps containing credentials. Even hashing a secret and logging the hash warrants caution: it can create correlatable identifiers or enable offline guessing if poorly designed.

### 12.1. Tracing errors without leaking data

External responses to untrusted callers should stay appropriately generic, such as **"unable to verify or decrypt data"**, while internal systems record sanitized **reason codes**. Never return crypto provider stack traces, raw ciphertexts, or sensitive KMS responses to clients.

## 13. Real-world scenario: developer responsibilities in a payment platform

Suppose a platform includes **Order Service**, **Billing Service**, **Payment Service**, and **Ledger Service**.

### 13.1. Billing Service encrypting invoice data

**Requirement:** tenants must never read each other's data; invoice data must remain recoverable after KMS KEK rotation.

Billing Service developers must:

1. Define **owner, tenant, invoice ID, and data classification** with security/data teams.
2. Encrypt with **DEKs** via AES-GCM while KMS manages the KEK; never embed raw keys.
3. Bind tenant/invoice/purpose into **encryption context and AAD**.
4. Verify the caller's invoice authorization before unwrapping the DEK.
5. Persist complete **wrapped DEK, nonce/tag, key ID/version, and schema**.
6. Implement KEK v3 → v4 migration and test reading old ciphertexts, including backups.
7. Audit key ID, workload, operation, and outcome without logging plaintext.
8. Upon suspected DEK exposure, support evaluating **re-encryption with a new DEK**, not merely rewrapping.

### 13.2. Payment Service signs events; Ledger Service verifies

Payment Service developers must:

1. Sign exact **event ID, issuer, audience, tenant, amount, currency, timestamp/purpose** in a canonical format.
2. Call KMS/HSM Sign using a **key reference** and scoped permissions without exporting private keys.
3. Never treat a successful Sign call as proof that business approvals occurred.

Ledger Service developers must:

1. Fetch **public keys S1/S2** from a trust store/JWKS pinned by issuer and algorithm.
2. Verify signatures over **exact bytes** and reject invalid signatures.
3. Check **business signing authority, tenant, and replay/idempotency**.
4. Support the S1 → S2 transition window per policy and handle key revocation.

**Consequence:** if Ledger checks only the signature and skips event IDs, an old legitimate payment event can be replayed and booked twice. That is an **application/protocol flaw**, not a mathematical flaw in Ed25519.

### 13.3. Hypothetical incident

A developer accidentally enables debug logging that writes **wrapped DEKs and invoice records**. Wrapped DEKs are not as sensitive as plaintext DEKs, yet logs may still expose **ciphertexts, context, and PII**, widening the risk surface. If logs contain **plaintext DEKs** or KMS credentials are abused, the impact is far worse.

Once detected, the developer must coordinate to:

- Stop the logging and restrict access to the log store.
- Determine whether logs hold **plaintext secrets, ciphertexts, or metadata** to classify the incident accurately.
- Assess log stores, retention, backups, and who accessed them.
- Execute revocation/rotation/re-encryption as required by security/data owners based on impact.
- Add tests and linters/secret scanning to prevent recurrence.

## 14. Common mistakes and mitigations

| Developer mistake | Consequence | Mitigation |
| --- | --- | --- |
| "KMS is secure so code doesn't need tenant checks" | Cross-tenant data leaks when workload has broad Decrypt access. | Authorize before KMS and bind context to authenticated identity. |
| Hardcoding raw AES, HMAC, or private keys | Secrets leak via Git/images and are hard to rotate. | KMS/HSM/secret manager and environment-specific key references. |
| Generating keys/tokens from `Random` or timestamps | Predictable values. | Purpose-appropriate SecureRandom/provider/KMS. |
| Using AES-GCM while reusing key + nonce | Can break confidentiality and integrity. | Enforce nonce uniqueness, usage limits, or fresh DEKs. |
| Reusing an AES key across Sign/MAC/Encrypt | Wrong primitive; widens blast radius on leak. | Separate purposes and key usage; pick proper algorithms. |
| Ignoring invalid GCM tags or signatures "to stay up" | Accepts tampered or forged data. | Fail closed with separate retry/operational handling. |
| Fetching public keys/issuers from untrusted URLs in tokens | Accepts attacker-controlled signatures. | Pinned trust store/JWKS and algorithm allowlists. |
| Omitting key ID/version alongside ciphertext | Data becomes unreadable post-rotation. | Versioned metadata, read compatibility, and migration. |
| Switching signing key before verifiers update | Consumers reject valid new signatures. | Publish new public key and verify readiness before switch. |
| Disabling TLS hostname verification to fix errors | Connects to impostor endpoints over encrypted channels. | Fix trust chain/identity instead of disabling checks. |
| Logging DEKs, plaintext, tokens, or sensitive provider payloads | Expands secret exposure. | Filtered structured logging reviewed pre-release. |
| Granting `kms:*` permissions to all services | One compromised workload threatens the whole system. | Least privilege, IAM conditions, environment isolation. |
| Catching crypto exceptions and returning default values | Masks integrity verification failures. | Safe error classification, rejection, or record quarantine. |
| Writing only happy-path encrypt/decrypt tests | Misses tampering, tenant isolation, and rotation bugs. | Negative tests, integration tests, restore, and chaos drills. |
| Rotating only KEK when a DEK is exposed | Old data remains readable. | Analyze scope, replace DEK/re-encrypt as needed. |
| Deleting private keys/KEKs because "no longer used" | Loses historical data or signing/verification capability. | Dependency inventory, retention, approval before deletion. |
| Sharing test/prod keys for simplicity | Tests can expose prod or trigger unintended changes. | Separate keys, environments, and workload identities. |

## 15. Checklist before shipping a feature using cryptography

Before marking a pull request or service ready, developers can verify:

1. **Purpose:** are data assets and required security properties documented in the threat model?
2. **Algorithms:** are only approved primitives/protocols/libraries used, with no custom crypto?
3. **Key ownership:** are owner, tenant, environment, and key usage defined?
4. **Key source:** are keys generated via CSPRNG/KMS without hardcoded secrets or weak seeds?
5. **Custody:** where do private keys/KEKs reside, and are non-exportable or policy-compliant controls enforced?
6. **Authorization:** are caller permissions on target objects checked **before calling Decrypt/Sign**?
7. **Trust:** are public keys/certificates validated by issuer/identity/algorithm?
8. **Nonce/AAD:** does AEAD enforce unique nonces, bind context, and check tags?
9. **Key separation:** do DEKs, KEKs, signing keys, MAC keys, and session keys have distinct purposes?
10. **Metadata:** do ciphertexts/signatures carry required key IDs, versions, schemas, nonces, wrapped DEKs, and context?
11. **Rotation:** can the system switch to new keys while reading/verifying historical data per policy?
12. **Revocation:** can compromised keys be rejected, caches cleared, and trust updated?
13. **Deletion:** are dependency mappings and backups checked before destruction/crypto-shredding?
14. **Failure handling:** do bad signatures, bad GCM tags, and KMS timeouts/AccessDenied fail safely?
15. **Logs/metrics:** does audit metadata support investigation without containing raw secrets, plaintext, or tokens?
16. **CI/CD:** do builds, releases, and IaC avoid key leaks and restrict runner privileges?
17. **Tests:** are appropriate unit, negative, integration, and migration/restore tests present?
18. **Collaboration:** have security, platform, data owners, and SRE reviewed their areas of responsibility?

## 16. Self-check questions

1. Why does having KMS/HSM not automatically ensure application code uses keys safely?
2. How do **developer**, **security architect**, **KMS administrator**, and **data owner** differ in responsibilities?
3. Why must tenant authorization be checked before calling KMS Decrypt?
4. How do DEKs and KEKs differ in purpose and in where they appear in application memory?
5. Why does AES-GCM require **unique nonces per key** even though nonces need not be secret?
6. How does encryption context/AAD prevent record swapping, and why does it not replace authorization?
7. Why do `kid` or public keys carried in a request fail to prove signer identity on their own?
8. When rotating a signing key from S1 to S2, what sequence must signer and verifier developers follow?
9. If a DEK is exposed, is rotating the KEK and rewrapping the same DEK enough to protect old ciphertexts?
10. When caching DEKs to cut KMS costs, what bounds must be enforced?
11. What does a happy-path encrypt/decrypt test prove, and which negative tests are missing?
12. Why can rolling back an application be hard once new data is encrypted with a newer key version?
13. If KMS returns AccessDenied, may the application fall back to a hardcoded default key to continue processing?
14. Which metadata can be logged about Decrypt/Sign operations without leaking key material?
15. Why must developers supply an inventory of ciphertexts/backups before operations destroys a key?
16. Does a valid digital signature guarantee the transaction is authorized and not replayed?

**Key takeaway:** **Developer responsibility** is not managing every key alone, but **designing sound trust boundaries, integrating standard cryptographic APIs, enforcing authorization, safeguarding secrets, managing metadata/nonces/key versions, failing closed on errors, supporting rotation/revocation, and producing audit evidence**. Together with **security, IAM, SRE, KMS/HSM, and data owners**, this responsibility ensures keys stay protected from generation to destruction without leaking secrets, accepting unauthorized operations, or losing recoverability.
