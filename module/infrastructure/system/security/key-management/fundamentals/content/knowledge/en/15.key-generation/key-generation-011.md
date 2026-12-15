# Post-Generation Key Validation: Verifying Cryptographic Keys Before Putting Them Into Use

## 1. Is a Successfully Created Key Already Safe?

Suppose a Java service asks KMS to generate an **AES-256 key** to protect payment data. The API returns an identifier and success status. Operations immediately pushes the key into production. Only later do they discover:

- The key was generated inside a **test account or region**, not the intended production environment.
- The key has an **exportable** attribute even though policy demands non-exportable key material.
- The key was created for **Encrypt/Decrypt**, whereas the app needed a **KEK for Wrap/Unwrap** with different semantics.
- A group of service accounts was granted **Decrypt** more broadly than business permissions allow.
- The private signing key was generated under the right algorithm, yet the stored public verification key does not match it.
- The key collided with an existing **key ID/alias** in the registry, causing the app to pick an old key.
- An untested backup could later cause permanent failure to recover ciphertexts.

Thus, **successful generation does not mean a key is ready for use**.

**Post-generation key validation** is the sequence of checks verifying that a newly generated key has the **right type, parameters, purpose, management boundary, consistent cryptographic operation, and lifecycle/access-control configuration** before activating it for business workloads.

Key point:

> A passing Encrypt/Decrypt or Sign/Verify test proves only **certain functional properties**; it does not by itself prove **sufficient key entropy, generation inside a properly configured HSM, absence of copies, genuine non-exportability, or safety against every class of attack**.

In the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, this lesson sits in the **Key generation** chapter, connecting key creation to **key inventory, authorization, KMS/HSM, envelope encryption, cryptoperiods, rotation, revocation, destruction, and auditing**.

### Learning Objectives

After this lesson, you can:

1. Distinguish **generation success, structural validation, functional validation, and operational acceptance**.
2. Build a validation checklist for new keys covering **key type, algorithm, size, curve, usage, exportability, state, and purpose**.
3. Understand **entropy/CSPRNG sources, provenance, self-tests, pairwise consistency tests, and health checks**, knowing what cannot be inferred from a single key sample.
4. Properly verify **public/private key pairs** with digital signatures or controlled key agreement.
5. Recognize risks of **invalid public keys, wrong curves, low-order points, key mismatches, and key substitution**.
6. Run test operations for **AES-GCM, HMAC, KEK wrapping, digital signatures, and X25519/ECDH** without sending production data into tests.
7. Verify **non-exportable KMS/HSM** keys using appropriate metadata/attestation/challenges instead of requesting raw key exports.
8. Design **acceptance gates** before transitioning keys to ACTIVE, binding owner/custodian, IAM, key ID/version, and audit evidence.
9. Handle **quarantine, revocation, and regeneration** when validation fails, avoiding questionable keys.
10. Read and apply a **Java 17** example demonstrating validation of symmetric, Ed25519, and X25519 keys.

## 2. Where Does Post-Generation Key Validation Sit in the Key Lifecycle?

Conceptual workflow:

~~~mermaid
flowchart LR
    REQ["Key creation request + approved policy"] --> GEN["Generate/Import inside trusted boundary"]
    GEN --> P["Post-generation validation"]
    P --> DEC{"Passes acceptance gates?"}
    DEC -->|"No"| Q["Quarantine / disable / investigate"]
    Q --> RET["Regenerate or remediate with approval"]
    RET --> GEN
    DEC -->|"Yes"| REG["Register key ID/version, owner, custodian"]
    REG --> IAM["Grant narrow IAM/usage + Activate"]
    IAM --> USE["Use key: Encrypt / Sign / Wrap..."]
    USE --> LIFE["Audit, review, rotate, revoke, destroy"]
~~~

**Separating "generated" from "active"** keeps unverified keys out of application traffic. Some KMSs create keys in an Enabled state immediately; when a system needs an acceptance gate, enforce **permission provisioning / alias routing / key policies** to block production workloads until validation finishes, rather than assuming every provider has a native `PENDING_VALIDATION` state.

### 2.1. Three Validation Layers

| Layer | Question | Examples |
| --- | --- | --- |
| **Structural/parameter validation** | Does the key match format, type, algorithm, size, and attributes? | AES 256-bit, policy-valid RSA public exponent, exact X25519 type, exportability |
| **Cryptographic functional validation** | Does key material / key pair behave consistently in the target algorithm? | AES-GCM encrypt/decrypt and rejecting tampered tags; Ed25519 sign/verify; ECDH two parties deriving matching secret |
| **Operational/governance acceptance** | Are custody location, purpose, IAM, metadata, lifecycle, and evidence right? | KMS key ID/region, key policy, owner/custodian, rotation, audit, recovery |

**One layer cannot replace the other two.** An AES key can be 32 bytes and pass AES-GCM round-trips yet be generated from a **hard-coded password**. An HSM key can be properly generated yet expose `Sign` permissions to unrelated workloads.

### 2.2. Where Must Checks Execute?

- **Inside the cryptographic module/provider:** self-tests, RNG health tests, and pairwise consistency tests per applicable spec/module; applications should not mimic formal certification.
- **At the key creation service:** validate request profiles, tenant, key type, exportability, key usage, and provider responses.
- **At the KMS/HSM control plane:** metadata, state, IAM/key policy, HSM partition, auditing, and attestation if supported.
- **In the Java application:** functional checks using **test messages**, key formatting, and policy gates; never extract unnecessary raw material.
- **In security governance:** owner/custodian, approvals, inventory, recovery, reviews, and incident plans.

## 3. Distinguishing Key Material, Key References, and Evidence

In modern HSMs/KMSs, **keys may be non-exportable**. Applications receive a **key reference** (ID, ARN/resource name, alias, handle) and call operations via API; they never touch raw private keys or KEKs.

| Object | Illustration | How Should It Be Checked? |
| --- | --- | --- |
| **Raw symmetric key** | Secret bytes of AES/HMAC in runtime demo | Check length if accessible; test primitive |
| **Non-exportable private key** | HSM signing key | Key attributes + controlled Sign challenge; Verify with trusted public key |
| **Public key** | DER/X.509 encoded Ed25519/RSA/EC | Parse per algorithm/profile, check trust, constraints |
| **Key pair reference** | Private signing handle + public key material | Pairwise consistency/challenge + key ID mapping |
| **KMS key reference** | ID/alias/version/region/provider | Describe key, key policy, grants, state, and source metadata |
| **Wrapped DEK** | DEK wrapped under KEK | Authorized KMS/context test, verify format/version |
| **Key inventory record** | Owner/custodian/purpose/state/cryptoperiod | Reconcile against actual state |
| **Attestation/evidence** | Signed metadata or provider audit | Verify provenance, chain, freshness, scope |

### 3.1. A Key ID Is Not Proof of the Right Key

If an app accepts client-supplied `keyId` and assumes "having an ID means allowed to use," an attacker can probe key IDs belonging to other tenants or purposes.

Key IDs/aliases must be **resolved from a trusted registry or configuration**; during review, verify the **actual backing key-material version**, especially post-rotation or when aliases repoint.

### 3.2. Public Keys May Be Public, Yet Not Implicitly Trusted

A syntactically valid public key does not prove it belongs to the **right partner identity**. An attacker can generate their own key pair, publish the public key, and make Verify=true pass on their forged signature.

You also need a **trust source**: certificate/PKI, preconfigured JWKS endpoint, integrity-protected registry, reliably distributed fingerprint, or pinning where appropriate.

## 4. First Check: Does the Key Generation Request Match Profile?

An early validation layer confirms the **key creation request** matches policy before waiting to inspect outputs afterward.

### 4.1. Fields Required in Requests/Profiles

- **Key type:** symmetric, asymmetric signing, asymmetric key agreement, MAC, KEK, root.
- **Algorithm/primitive:** AES, HMAC-SHA256, Ed25519, X25519, RSA-PSS, curve profile...
- **Key size/parameters:** bit length, curve, exponent, allowed mode/profile.
- **Purpose/key usage:** Encrypt/Decrypt, Sign/Verify, Wrap/Unwrap, Derive.
- **Environment/tenant/data class:** production, staging, partner, data scope.
- **Origin:** generated in KMS/HSM, imported material, on-device generation.
- **Exportability:** exportable, wrap-only, or non-exportable policy.
- **Lifecycle:** activation date, cryptoperiod, rotation schedule, revocation policy.
- **Ownership:** key owner, custodian, service principal, approval record.
- **Recovery:** backup, replication, escrow/quorum, or intentionally ephemeral.
- **Auditing:** key ID/version, creation request ID, creator/approver, and policy version.

### 4.2. Example Policy Profile

~~~yaml
policyProfileId: billing-dek-generation-v2
environment: production
purpose: invoice-content-encryption
keyClass: DEK
algorithm: AES
keyLengthBits: 256
usage:
  - ENCRYPT
  - DECRYPT
materialOrigin: APPROVED_CSPRNG_OR_KMS
keyStorageModel: ENVELOPE_WITH_APPROVED_KEK
requireUniqueNoncePerKey: true
aadSchemaVersion: invoice-aad-v1
ownerRole: billing-platform
custodianRole: crypto-operations
requireKeyIdAndVersion: true
requireCreationAuditEvidence: true
requireFunctionalSanityTest: true
activationRequires:
  - approved-policy-mapping
  - key-reference-confirmation
  - key-usage-authorization
  - audit-evidence
~~~

This is a **hypothetical policy template**; not a real KMS command or a rule that every DEK shares the same generation method or size. Both **AES-128** and **AES-256** are valid depending on threat model and profile.

### 4.3. Never Trust a Response While Ignoring Context

If a creation request targeted a **production release service** signing key, reconcile the response against:

~~~text
expected:
    algorithm = Ed25519
    purpose = release-signature
    environment = production
    storage = approved HSM partition
    exportability = non-exportable
    signer principal scope = release pipeline only

observed:
    algorithm, key reference, provider, partition,
    attributes, allowed operations, owner/approval
~~~

A `SUCCESS` response whose algorithm/usage/exportability mismatches `expected` is a **validation failure**, not a "warning to handle later."

## 5. Key Generation Source and Entropy: What Can Be Verified?

### 5.1. CSPRNG and Entropy Are Provenance Requirements, Not "Looking Random"

A **Cryptographically Secure Pseudo-Random Number Generator (CSPRNG)** produces secret material or seeds under an approved design.

Required properties:

- Seeds/key material come from an **appropriate entropy source**, never timestamps, usernames, or predictable values.
- RNG/DRBG is properly used and aligns with suitable module config/validation.
- Never use `java.util.Random` to create secret keys.
- Never hardcode `SecureRandom` seeds to fixed strings in production.
- Never "lengthen" weak secrets via `SHA-256(secret)` pretending entropy grew.
- Account for environment, snapshot/VM cloning, and RNG init errors per threat model.

**No statistical check on a single 256-bit key can prove it holds 256 bits of entropy.** Complex-looking characters can still come deterministically from a hardcoded seed.

### 5.2. How to Check RNG Post-Generation?

| Method | What Value Does It Have? | What Does It Fail to Prove? |
| --- | --- | --- |
| Check **key generation source** and provider | Confirms creation path used approved CSPRNG/HSM | Does not prove every provider implementation is flawless |
| Check version, config, FIPS validation if required | Clarifies evaluated module/algorithm/operating-mode scope | Does not mean every app calling the module is secure |
| Module-designed RNG health tests | Detects certain entropy/DRBG faults | Not absolute proof against backdoors/seed compromise |
| Pairwise consistency tests | Catches mismatched key pairs and broken ops | Does not measure entropy or guarantee no copies exist |
| Check duplicate keys in registry/issuance stream | Can spot rare bugs or duplicate imports | Cannot prove randomness when no duplicates appear |
| Encrypt/Sign functional test | Confirms primitive executes on a usage path | Does not prove strong seeds |

When an HSM/KMS manages key generation and self-tests inside an evaluated boundary, applications **must not demand exporting raw keys** to plot histograms or run randomness tests. Verify **configuration, provenance, and vendor evidence** within required scope.

### 5.3. Known-Answer Tests Are Not for Checking Random Keys

A **Known-Answer Test (KAT)** uses **known** inputs/keys/test vectors to verify an implementation outputs expected results. That tests the **algorithm/provider**.

A **Pairwise Consistency Test (PCT)** checks that a private/public key pair performs matching operations consistently, e.g., **signing with private and Verifying with public**, or **key agreement yielding identical secrets for both sides** per protocol.

Do not conflate:

- KAT: fixed test vectors with predetermined answers.
- PCT: consistency check on a newly generated key pair.
- RNG health test: verifying RNG operating conditions per design.
- Key validation: checking attributes and readiness before key use.
- Security audit: holistic evaluation of threat model/IAM/provenance/lifecycle.

An HSM may execute internal tests per applicable standards; **do not try to recreate certification** using a couple of app-level test snippets.

## 6. Structural Validation by Key Type

### 6.1. Symmetric AES/DEK

Common requirements:

- Exact **key algorithm/type** AES.
- Key length matches policy allowlist, typically 128/192/256 bits for AES; reject arbitrary lengths.
- Secret **generated by CSPRNG/KMS**, never raw passwords.
- Exact **usage** and key state; never use a DEK as signing key/KEK unless policy permits.
- If raw keys may appear in the JVM, lifetimes must be short without logs/dumps.
- For **AES-GCM**, valid key length alone is insufficient: **nonce uniqueness, AAD, tag handling, and usage limits** must be designed from day one.

**Note:** `SecretKey.getEncoded()` may return `null` for non-exportable keys. That is **not a defect** when policy requires keys to stay inside the HSM. Check attributes via the provider rather than treating non-exportability as invalid.

### 6.2. HMAC/MAC Keys

- Secret carries adequate entropy per profile and appropriate length.
- Bound to `HmacSHA256` or approved MAC algorithm.
- Purpose separated from AES/KEK/root keys.
- Verify whether the API runs **`GenerateMac/VerifyMac`** inside HSM or distributes raw HMAC secrets to verifiers.
- Functional check can use a **test message** to compute a MAC and verify it along an authorized path.
- If `VerifyMac` runs inside the HSM, never export the HMAC key just to compute tags in the app.

A valid MAC does not prove message **freshness**; add anti-replay where use cases demand.

### 6.3. KEK and Wrapping Keys

A KEK must carry the right **wrapping algorithm/key class** and storage boundary. Questions:

- Is this a **KEK** or a DEK? Is the KEK wrongly encrypting millions of records directly?
- Does Wrap/Unwrap provide proper **integrity checking**?
- Does it use approved AES-KW/KWP, AEAD wrapping, or KMS APIs?
- Do wrapped DEKs retain `key ID/version, encryption context, purpose`?
- Is the KEK non-exportable when policy requires?
- Can it **recover/rotate** without losing the ability to unwrap historical DEKs?

Never build homemade **AES-ECB** DEK wrappers. Never test Wrap/Unwrap using raw **production DEKs** from another system outside approved workflows.

### 6.4. RSA Pairs

For RSA, profile reviews typically verify:

- Key pair matches RSA algorithm and came from a trusted provider.
- **Modulus size** meets current profile minimum; never shrink it for convenience.
- Public exponent fits policy (common choice is **65537**); never rely on this number alone instead of other checks.
- Valid public key/credential encoding; explicit key version and usage.
- If using **RSA-PSS to Sign**, configure hash/MGF/salt parameters per profile.
- If using **RSA-OAEP to encrypt/wrap**, choose appropriate hash/MGF/label and enforce input size bounds.
- Run **private-public PCT** with the intended operation under granted permissions, rather than inferring from modulus bit length alone.

**RSA-PSS is not RSA-OAEP.** Same underlying RSA primitive, yet different purposes and parameters; key usage should be constrained accordingly.

### 6.5. EC/ECDSA and Ed25519 Pairs

- **Curve/key type** matches profile; never assume any EC public point is valid on any curve.
- Parse and validate public keys for **exact format, domain parameters, and point validity** per algorithm rules.
- Do private and public keys genuinely correspond?
- Private signing key is non-exportable when policy requires.
- A **challenge signature** over a test payload verifies the Sign/Verify path.
- Public verification keys bind to **key ID, issuer, purpose, and trust**.

For **Ed25519**, a demo can generate pairs via JCA and test Sign/Verify. That **does not prove the secret seed had enough entropy**. Passing Verify with an untrusted public key also **proves no identity**.

### 6.6. X25519/ECDH Key Agreement

For X25519:

- Key type `X25519` matches agreement purpose; never use as a signing key.
- Provider/protocol must handle **invalid/low-order public inputs** per algorithm spec.
- X25519 handles u-coordinates per its own spec; never blindly apply ECDSA curve validations to X25519.
- **All-zero** shared secrets must be rejected where the protocol requires; never derive traffic keys from them.
- Shared secret is an **input to a KDF/key schedule**, never used directly as an AES key.
- Peer and transcript **authentication** is essential against MITM; ECDH alone lacks it.
- Distinguish **static vs. ephemeral private keys** and actual cryptoperiod/forward secrecy.

For ECDH on Weierstrass curves like P-256, public-point validation and domain parameters follow **different** rules from X25519. Use **analyzed providers/protocols** instead of custom point parsing/validation.

## 7. Functional Validation: What to Test and What Not to Test

Once metadata checks pass, functional tests catch **mismatched key pairs, bad key mappings, provider misconfigurations, or broken operation paths**.

### 7.1. Appropriate Test Matrix

| Key Type / Use Case | Suitable Sanity Test | Pitfalls to Watch |
| --- | --- | --- |
| Local demo AES-GCM DEK | Encrypt test payload, Decrypt with matching AAD, tampered tag must reject | Never reuse nonces against production keys; never log plaintext/keys |
| HMAC-SHA256 | Compute MAC of test message, verify valid tag and ensure tampered message fails | Never send secrets to unauthorized verifiers |
| Ed25519 signing pair | Sign challenge, Verify against public key from trusted ref, tampered message fails | Must hold test Sign permission, audit, never sign fake business payloads |
| RSA-PSS signing pair | Sign/Verify with profile-compliant PSS parameters | Never fall back to PKCS#1 v1.5 if profile forbids it |
| X25519 agreement demo | Two-party agreement yields matching non-zero shared secret | Never use raw shared secret as traffic key |
| KEK Wrap/Unwrap | Wrap/Unwrap a **test DEK** with authorized key ID/context | Never return/export test DEK if policy forbids; audit |
| KMS asymmetric decrypt key | Encrypt under valid public key, Decrypt test ciphertext via KMS when permitted | Use only Decrypt-enabled keys, never swap for Sign |
| Root/HSM master key | HSM self-tests/attestation and key attributes | **Never** demand exporting master keys for app-side self-tests |
| Ephemeral session key | Provider/protocol handshakes and test fixtures | Never persist session secrets long-term "for inspection" |

### 7.2. Negative Testing

Do not test only happy paths. Where scoped and using synthetic data:

- AES-GCM: wrong **AAD**, altered **ciphertext**, or altered **tag** must fail.
- Sign/Verify: altered message or wrong public key must yield Verify=false.
- HMAC: altered message or tag must fail verification.
- KMS: unauthorized workloads must get **AccessDenied**, never falling back to a local key.
- KMS context: mismatched tenant/purpose must fail when policy/provider enforces it.
- Alias/key version: never silently select a wrong key due to ambiguous IDs.
- Lifecycle: **disabled/retired** keys must reject disallowed new operations.

**Never run negative tests by corrupting production ciphertexts or probing out-of-scope key IDs.** Use approved test keys, sandboxes, or test inputs.

### 7.3. Separate "Key Generation Validation" from Protocol Testing

A new X25519 pair may have valid private/public keys yet placing it into a protocol **lacking peer authentication** still allows MITM. An Ed25519 pair may sign validly yet an app omitting `issuer` and `audience` checks still accepts forged business tokens.

Keep two layers distinct:

- **Validate key material/operations**: is the key properly formed and functional?
- **Validate application protocol**: is the key bound to the right identity, message format, replay protection, and authorization?

## 8. Pairwise Consistency Test (PCT) and Public-Key Validation

### 8.1. PCT for Signing Key Pairs

~~~mermaid
sequenceDiagram
    participant G as Key generation service
    participant H as HSM/KMS or JCA provider
    participant V as Independent verifier
    participant I as Key inventory/audit
    G->>H: Generate signing key pair per approved profile
    H-->>G: Key ID + public key + attributes
    G->>G: Create non-sensitive test challenge
    G->>H: Sign(challenge) under test permission
    H-->>G: Signature
    G->>V: Public key from key reference + challenge + signature
    V-->>G: Verify true/false
    G->>I: Log only key ID, algorithm, result, and evidence
    Note over G,H: Never export private key
~~~

If Verify=false, possible causes include:

- Public key does not correspond to the active private key.
- Key alias/version points to the wrong object.
- Algorithm/signature parameters are inconsistent.
- Challenge bytes changed due to encoding/serialization bugs.
- HSM/KMS emitted a signature format different from verifier expectations.
- Public key/trust mapping was tampered with.

**A failed PCT requires investigation and halting key activation.** Never "loop through all public keys" and pick whichever verifies without registry proof of identity.

### 8.2. Public-Key Structural Validation and Trust Are Distinct

An RSA public key having valid DER and modulus does not mean it belongs to **bank.example**. Verify **certificate chain/hostname/pinning/JWKS issuer** per policy.

In key establishment, peer public keys must also pass **curve, subgroup/low-order validation, and protocol checks**. Malformed public keys should be rejected **before** computing shared secrets with your private key.

### 8.3. Never Extract Private Keys to Compare Bytes

In many schemes, public keys derive from private keys, yet comparing them must never force private keys out of an HSM. Rely on **supported PCTs, attested key attributes, or test challenges**. Never print private key PEMs or seeds to debug.

### 8.4. PCT Does Not Replace Entropy Assessment

Two keys generated from a predictable seed will still be completely **consistent** and pass Sign/Verify. PCT only verifies pair correspondence/functionality within the test's scope.

## 9. Checking Keys in KMS/HSM Without Exporting Secrets

### 9.1. Minimum Control-Plane Metadata Verification

| Group | Fields / Conditions to Reconcile |
| --- | --- |
| **Identity** | Provider, account/project, region, partition, key ID, alias, version |
| **Origin** | Generated in approved KMS/HSM or imported under approval |
| **Key type** | Symmetric, HMAC, asymmetric signing/encryption/agreement |
| **Algorithm** | Curve, key size, permitted signing/encryption schemes |
| **Usage** | Allowed operations match purpose; no extraneous Decrypt/Sign |
| **Exportability** | Non-exportable or compliant export policy |
| **State** | Enabled/Active per activation criteria; no unintended pending deletion |
| **Lifecycle** | Activation/cryptoperiod, rotation, revocation, recovery, destruction |
| **IAM/grants** | Workload identity scoped to exact key/action/environment, SoD |
| **Auditing** | Creation event, key attribute changes, test ops, approval evidence |

Key attributes vary across vendors. **Never assume one generic `DescribeKey` call exposes full exportability or material provenance** on every KMS/HSM. When proving compliance, document **provider-specific sources and limits**.

### 9.2. HSM/KMS Attestation (When Platform-Supported)

Some platforms offer **attestation** for keys or hardware. When using it:

1. Verify **attestation identity, certificate chain, and trust root**.
2. Check **freshness/challenge/nonce** if supported.
3. Reconcile **key ID or public key, algorithm, attributes, device/partition**.
4. Confirm the evidence came from the expected **security boundary**.
5. Confirm firmware/module versions/policies meet system requirements.
6. Record evidence reference, timestamp, and verification result without writing raw secrets to audits.

Attestation **depends on provider capabilities** and statement semantics. An HSM certificate or "FIPS" product badge **does not guarantee a specific key and IAM config meets all requirements**.

### 9.3. Assessing Non-Exportable Keys Accurately

**Non-exportable** means key material cannot be exported in forbidden forms via interfaces within assured boundaries. Yet:

- A caller with KMS **Sign** permission can sign unauthorized payloads.
- A caller with **Unwrap** permission can receive plaintext DEKs if the model allows.
- A key admin able to edit policies/grants can expand key access.
- Backup/recovery paths may work differently from normal APIs.
- A compliant HSM still requires IAM, auditing, and business authorization.

**Post-generation validation must check usage and admin permissions**, not just key strength.

### 9.4. Verifying Least Privilege

Prior to production cutover, permission tests can verify:

~~~text
production writer:
  ALLOW Encrypt or GenerateDataKey within required scope
  DENY Sign, Export, ChangeKeyPolicy

production reader:
  ALLOW Decrypt/Unwrap for exact key and context
  DENY Export, Destroy, Sign

security auditor:
  ALLOW read metadata/audits per policy
  DENY Decrypt, Sign, Unwrap

key custodian:
  ALLOW approved governance tasks
  DENY Decrypt/Sign unless separately mandated
~~~

Never test by invoking production keys with **genuinely unauthorized principals** in prod. Use test identities and authorized test key scopes alongside IAM reviews and audits.

## 10. Validating Keys for Envelope Encryption

A system uses a **DEK** to encrypt data and a **KMS KEK** to wrap the DEK.

~~~mermaid
flowchart TD
    P["DEK/KEK creation request"] --> K["KMS creates or supplies key material"]
    K --> M["Validate key metadata, purpose, usage, state"]
    M --> TEST["Controlled functional test"]
    TEST --> DEC{"All gates PASS?"}
    DEC -->|"No"| Q["Quarantine / no production traffic"]
    DEC -->|"Yes"| REG["Record key ID/version + owner/custodian"]
    REG --> DEK["Generate test DEK / Wrap with KEK"]
    DEK --> AEAD["AES-GCM Encrypt test data: nonce + AAD + tag"]
    AEAD --> UN["Authorized Unwrap + Decrypt + verify"]
    UN --> EVD["Audit: metadata + outcome, no raw secret"]
~~~

### 10.1. What Must Be Confirmed?

- **Key ID/KEK version** targets the right environment, never a wrong alias.
- **Key purpose** is wrapping/unwrapping DEKs, without opening Decrypt on unrelated data.
- **DEKs** are strongly generated with traceable identities/versions if needed.
- **Wrapped DEKs** store exact key references and required encryption context.
- **AES-GCM data packages** store nonce, tag, and AAD format/schema version.
- **Unwrap** with wrong context fails when enforced by policy/provider.
- **Decrypt** with wrong tenant/record AAD fails—never "try dropping AAD."
- **Key deletion/rotation** does not break unmigrated historical backups.

### 10.2. KMS Encryption Context Differs from Data AAD

Example:

~~~json
{
  "service": "billing",
  "purpose": "wrap-invoice-dek",
  "environment": "production",
  "tenant": "tenant-A"
}
~~~

Some KMSs pass **encryption context** as AAD when wrapping/encrypting DEKs. Meanwhile, app-encrypted AES-GCM data uses **its own AAD**: tenant ID, invoice ID, schema version.

During validation, verify **both layers within architectural bounds**. Never treat client-declared context as proof the principal is authorized for that tenant.

### 10.3. Testing Recovery Without Introducing New Risks

Good tests use **test DEKs** and harmless payloads rather than real data. To verify backup recovery, run **restore rehearsals in controlled environments** with dedicated permissions and evidence.

A KMS KEK wrapping a test DEK **does not guarantee availability across a region/HSM outage**. Review recovery/backup/replication per provider and cryptoperiod.

## 11. Java 17: Validating AES-GCM, Ed25519, and X25519 Keys

This example compiles and runs on JDK 17 with standard default providers. It illustrates **JVM-generated keys for educational purposes**, performing:

1. Checking AES key algorithm and length from local `KeyGenerator`.
2. Testing **AES-GCM** encrypt/decrypt with AAD, verifying rejection on tampered tags.
3. Testing **Ed25519 key pair** via Sign/Verify and negative test.
4. Testing **X25519 key agreement** across two test ephemeral pairs, verifying matching non-all-zero shared secrets.
5. Printing **PASS results** without printing raw keys/shared secrets.

**Important limitations:** the demo AES key supports `getEncoded()` because it is local. On non-exportable HSM keys, `getEncoded()` may return `null`; production must substitute **metadata/attestation/KMS operation checks**. The two X25519 pairs in the test only illustrate agreement; they do not authenticate peers or implement TLS.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.security.Signature;
import java.util.Arrays;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyAgreement;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class PostGenerationKeyValidationDemo {
    private static final SecureRandom RNG = new SecureRandom();
    private static final int GCM_NONCE_BYTES = 12;
    private static final int GCM_TAG_BITS = 128;

    private static void require(boolean condition, String problem) {
        if (!condition) {
            throw new IllegalStateException(
                "Key validation failed: " + problem);
        }
    }

    private static void validateLocalAesKey(SecretKey key)
            throws Exception {

        require("AES".equalsIgnoreCase(key.getAlgorithm()),
            "Key must be AES");

        // ONLY for the LOCAL EXPORTABLE KEY in this example.
        // Never call getEncoded() trying to export HSM keys.
        byte[] encoded = key.getEncoded();
        require(encoded != null, "Demo key must be locally encodable");
        try {
            require(encoded.length == 32, "AES-256 requires 32 bytes");
        } finally {
            Arrays.fill(encoded, (byte) 0);
        }

        byte[] nonce = new byte[GCM_NONCE_BYTES];
        RNG.nextBytes(nonce);  // Fresh nonce for this test encryption.

        byte[] aad = "test|tenant-A|record-154"
            .getBytes(StandardCharsets.UTF_8);
        byte[] plaintext = "non-sensitive-demo-data"
            .getBytes(StandardCharsets.UTF_8);

        Cipher enc = Cipher.getInstance("AES/GCM/NoPadding");
        enc.init(Cipher.ENCRYPT_MODE, key,
            new GCMParameterSpec(GCM_TAG_BITS, nonce));
        enc.updateAAD(aad);
        byte[] ciphertextAndTag = enc.doFinal(plaintext);

        Cipher dec = Cipher.getInstance("AES/GCM/NoPadding");
        dec.init(Cipher.DECRYPT_MODE, key,
            new GCMParameterSpec(GCM_TAG_BITS, nonce));
        dec.updateAAD(aad);

        byte[] restored = dec.doFinal(ciphertextAndTag);
        require(MessageDigest.isEqual(plaintext, restored),
            "AES-GCM round trip mismatch");

        // Negative test: flip tag and ensure rejection.
        byte[] modified = ciphertextAndTag.clone();
        modified[modified.length - 1] ^= 1;

        Cipher bad = Cipher.getInstance("AES/GCM/NoPadding");
        bad.init(Cipher.DECRYPT_MODE, key,
            new GCMParameterSpec(GCM_TAG_BITS, nonce));
        bad.updateAAD(aad);

        boolean rejected = false;
        try {
            bad.doFinal(modified);
        } catch (AEADBadTagException expected) {
            rejected = true;
        }
        require(rejected, "GCM must reject modified tag");

        System.out.println("AES-256-GCM: PASS");
    }

    private static void validateEd25519(KeyPair pair)
            throws Exception {

        // Some providers return getAlgorithm() = "EdDSA" for
        // Ed25519; check interfaces + named parameters instead of
        // provider-dependent algorithm string equality.
        require(pair.getPublic()
                    instanceof java.security.interfaces.EdECPublicKey
                && pair.getPrivate()
                    instanceof java.security.interfaces.EdECPrivateKey,
            "Expected EdEC public/private key interfaces");

        var pub = (java.security.interfaces.EdECPublicKey)
            pair.getPublic();
        var priv = (java.security.interfaces.EdECPrivateKey)
            pair.getPrivate();
        require("Ed25519".equals(pub.getParams().getName())
                && "Ed25519".equals(priv.getParams().getName()),
            "Unexpected EdDSA named parameter set");

        byte[] challenge = new byte[32];
        RNG.nextBytes(challenge);

        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(pair.getPrivate());
        signer.update(challenge);
        byte[] signature = signer.sign();

        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(pair.getPublic());
        verifier.update(challenge);
        require(verifier.verify(signature),
            "Sign/Verify pairwise check failed");

        byte[] changed = challenge.clone();
        changed[0] ^= 1;

        Signature wrongMessage = Signature.getInstance("Ed25519");
        wrongMessage.initVerify(pair.getPublic());
        wrongMessage.update(changed);
        require(!wrongMessage.verify(signature),
            "Modified challenge unexpectedly verified");

        System.out.println("Ed25519 pairwise check: PASS");
    }

    private static byte[] agree(
            java.security.PrivateKey ownPrivate,
            java.security.PublicKey peerPublic)
            throws Exception {

        KeyAgreement agreement = KeyAgreement.getInstance("X25519");
        agreement.init(ownPrivate);
        agreement.doPhase(peerPublic, true);
        return agreement.generateSecret();
    }

    private static boolean allZero(byte[] secret) {
        int acc = 0;
        for (byte value : secret) {
            acc |= value & 0xff;
        }
        return acc == 0;
    }

    private static void validateX25519Agreement(
            KeyPair alice, KeyPair bob) throws Exception {

        byte[] aliceSecret = agree(
            alice.getPrivate(), bob.getPublic());
        byte[] bobSecret = agree(
            bob.getPrivate(), alice.getPublic());

        try {
            require(aliceSecret.length == 32,
                "Unexpected X25519 secret size");
            require(!allZero(aliceSecret),
                "Invalid all-zero shared secret");
            require(MessageDigest.isEqual(aliceSecret, bobSecret),
                "X25519 shared secrets do not match");
        } finally {
            Arrays.fill(aliceSecret, (byte) 0);
            Arrays.fill(bobSecret, (byte) 0);
        }

        System.out.println("X25519 key agreement check: PASS");
    }

    public static void main(String[] args) throws Exception {
        KeyGenerator aes = KeyGenerator.getInstance("AES");
        aes.init(256, RNG);
        SecretKey demoAes = aes.generateKey();
        validateLocalAesKey(demoAes);

        KeyPairGenerator signing =
            KeyPairGenerator.getInstance("Ed25519");
        KeyPair demoSigner = signing.generateKeyPair();
        validateEd25519(demoSigner);

        KeyPairGenerator x25519 =
            KeyPairGenerator.getInstance("X25519");
        KeyPair alice = x25519.generateKeyPair();
        KeyPair bob = x25519.generateKeyPair();
        validateX25519Agreement(alice, bob);

        System.out.println(
            "All demo functional checks passed.");
    }
}
~~~

Expected output:

~~~text
AES-256-GCM: PASS
Ed25519 pairwise check: PASS
X25519 key agreement check: PASS
All demo functional checks passed.
~~~

### 11.1. Detailed Explanation of Security Points

1. **Standard JCA/JCE:** code uses `KeyGenerator`, `Cipher`, `Signature`, `KeyAgreement`; never hand-rolling AES/Ed25519/X25519.
2. **AES key length:** checks 32 bytes for the example's AES-256 profile. Adjust expected size for other profiles.
3. **Never assume production keys are exportable:** `getEncoded()` applies solely to the local demo.
4. **GCM nonce:** generates a fresh nonce for this test encryption. Repeating tests against a production key requires a proper nonce strategy and invocation caps, never replaying the same nonce/test vector.
5. **AAD:** applied before `doFinal` on both Encrypt/Decrypt, ensuring identical reference bytes.
6. **Tag verification:** flipping the authentication tag triggers `AEADBadTagException`; never consume plaintext if verification fails.
7. **Ed25519 PCT:** private Sign and public Verify on a challenge, including a negative test with modified message.
8. **X25519 consistency:** both sides derive shared secret; compare outputs and reject all-zero in the demo.
9. **Shared secret handling:** byte arrays cleared best-effort; still, the JVM/provider may hold copies outside caller control.
10. **Non-sensitive test data:** never put production plaintext into tests or logs.
11. **No credential dumps:** prints only PASS, never raw AES keys, Ed25519 private material, or ECDH secrets.
12. **Fail closed:** any failing check throws an exception; never activate production keys from ambiguous outcomes.

### 11.2. What the Demo Does NOT Prove

- **Does not prove RNG/seed entropy**: even flawless Sign/Verify and Encrypt/Decrypt can occur with a weak seed.
- Does not verify **KMS/HSM attestation, module validation, firmware, or hardware boundaries**.
- Does not configure **IAM/KeyPolicy/grants**, owners, custodians, key states, or auditing.
- Does not authenticate **peer identity** in X25519; key agreement tests cannot replace authenticated TLS 1.3.
- Does not derive **HKDF traffic keys** or implement a full key-exchange protocol.
- Does not verify **anti-replay rules**, public key distribution, or trust stores.
- Does not test **multiple instances sharing a DEK** avoiding nonce reuse.
- Does not simulate **key backup/restore/rotation** or alias versioning.
- Does not guarantee **absolute wiping** of raw keys in the JVM.
- Does not verify the provider uses a module certified under a specific standard.

**Never turn a demo into "security certification."** It is a hands-on exercise in **functional acceptance tests** and observing the limits of key checking.

## 12. Scaling to Production: Acceptance Workflow for Non-Exportable Keys

For **non-exportable KMS/HSM keys**, the workflow differs from the local demo.

### 12.1. Production Signing Key Example

~~~mermaid
sequenceDiagram
    participant O as Key owner / security approver
    participant S as Key provisioning service
    participant H as Approved KMS/HSM
    participant T as Trusted verifier
    participant I as Key inventory/audit
    O->>S: Approved request + signing profile
    S->>H: CreateKey(algorithm, usage, attributes)
    H-->>S: Key reference + public key + metadata
    S->>S: Verify provider, region, key state, usage, exportability
    S->>H: Sign(test challenge) if policy permits
    H-->>S: Test signature
    S->>T: Verify challenge with bound public key
    T-->>S: PCT result
    S->>I: Record metadata + approvals + test evidence
    S-->>O: Ready for controlled activation
    Note over S,H: Private key never leaves KMS/HSM
~~~

**Do not blindly call Sign on a signing key already serving business workloads** without test authorization or if it risks issuing an out-of-purpose signature. Use a **clearly namespaced challenge** and audit it; for providers with internal self-tests, rely on self-test evidence instead of app-driven signing calls.

### 12.2. Production KEK Example

- Confirm `keyClass=KEK`, algorithm, key state, and allowed **wrap/unwrap**.
- Confirm **non-exportable key** and right provider/location.
- Use a **dedicated test DEK** inside an approved workflow.
- Wrap the test DEK with right context and unwrap it in a test environment.
- Wrong context / missing IAM rights must fail when enforced by policy/provider.
- Never export KEK material; never log test DEKs in audits.
- Activate for production only after verifying inventory, backup/recovery policy, owner/custodian, version, and grants.

### 12.3. Test Outcomes Can Be "Not Applicable"

Not every key meaningfully runs **Sign/Verify** or **Encrypt/Decrypt**:

- An HMAC key is not an Ed25519 signing private key.
- A root key may only allow **`DeriveKey`** inside HSM, with zero raw key visibility.
- Ephemeral TLS keys are protocol/provider-managed, not long-term inventory entries.
- A public verification key has no private key at the verifier for PCT.
- An imported public key needs **validation/trust** rather than "test Encrypt" depending on use case.

Where a test does not apply, record `NOT_APPLICABLE` with justification—**never force out-of-purpose usage just to tick a checklist**.

## 13. Acceptance Gates Before Putting a Key Into Service

Never jump straight from "KMS CreateKey succeeded" to "production apps may use this key." An acceptance process should block unverified keys via six gates:

~~~mermaid
flowchart TD
    A["Key created + reference"] --> P{"Approved algorithm/profile?"}
    P -->|"No"| Q["Quarantine, block production traffic"]
    P -->|"Yes"| O{"Origin, storage, exportability?"}
    O -->|"No"| Q
    O -->|"Yes"| S{"Key type, attributes, usage?"}
    S -->|"No"| Q
    S -->|"Yes"| F{"Appropriate PCT/functional test?"}
    F -->|"No"| Q
    F -->|"Yes"| G{"IAM, owner/custodian, recovery?"}
    G -->|"No"| Q
    G -->|"Yes"| E{"Complete evidence and approvals?"}
    E -->|"No"| Q
    E -->|"Yes"| ACT["Controlled activation + audit"]
    Q --> X["Investigate, regenerate, or retest per policy"]
~~~

| Gate | Primary Checks | Required Evidence |
| --- | --- | --- |
| **Policy/profile** | Key class, algorithm, size, environment, purpose | Approved request and profile version |
| **Provenance** | Approved CSPRNG/KMS/HSM, origin, location, and non-exportability | Provider metadata/attestation if supported |
| **Structure** | Curve, usage, key ID/version/alias, public/private mapping | Key attributes, structural validation |
| **Function** | Test right operation, PCT, and negative tests where appropriate | Functional test record, key reference |
| **Governance** | Least-privilege IAM, owner/custodian, cryptoperiod, backup | Key inventory, IAM snapshot, runbook |
| **Activation** | Approvals, evidence integrity, and routing policy | Change ticket, decision/audit record |

**Workflow states** can include `PENDING_VALIDATION`, `VALIDATING`, `READY_FOR_APPROVAL`, `ACTIVE`, `QUARANTINED`, `REJECTED`. These are **governance-layer states**, not required native KMS states. If a provider creates keys Enabled immediately, enforce **key policies/alias routing/grant workflows** to prevent workloads from consuming unaccepted keys.

**Never auto-pass when evidence is missing.** Record `INSUFFICIENT_EVIDENCE` for unverified sources, `NOT_EVALUATED` if skipped, and `NOT_APPLICABLE` with rationale for irrelevant checks. Ephemeral TLS keys likely should not be backed up; KEKs guarding long-term backups treat recovery as mandatory.

## 14. Registering Key Inventory After Validation

A newly created key must receive operational accountability before use:

~~~yaml
keyId: kms-billing-kek-production-example
keyVersion: v1
environment: production
keyClass: KEK
algorithmProfile: approved-kek-v2
purpose: wrap-invoice-deks
storageRef: "kms://example-account/region/opaque-id"
origin: APPROVED_KMS
nonExportableRequired: true
ownerTeam: billing-platform
custodianTeam: crypto-operations
allowedOperations: [WRAP, UNWRAP]
lifecycleState: PENDING_VALIDATION
cryptoperiodPolicyRef: "policy/key-cryptoperiod"
recoveryPolicyRef: "policy/billing-recovery"
validationEvidenceRef: "evidence://post-generation-check"
activationApprovalRef: "change://key-activation"
~~~

This example holds hypothetical metadata only; **never write raw DEKs/KEKs/private keys, HMAC secrets, passwords, or recovery shares into inventory**.

### 14.1. Key ID Does Not Imply Unique Key Material

- Key IDs/aliases help select keys, yet **never prove material entropy or uniqueness**.
- Aliases can repoint during rotation; guard alias-update permissions and refresh caches.
- Valid public keys must bind both the right private key reference **and** trust identity.
- When importing/replicating keys by design, the same material may intentionally reside across approved security boundaries; document explicit policy.
- Inventory must match actual provider state, not merely user-entered form values.

### 14.2. Owner and Custodian

**Key owner** defines business purpose and risk tolerance; **key custodian** handles custody, rotation/recovery, and evidence. KMS/HSM admins execute authorized changes; security reviewers reconcile independently. For sensitive keys, never let one principal create a key, grant themselves Decrypt, stamp PASS, and delete audit logs.

## 15. Verifying KMS/HSM Permissions Before Activation

| Role | May Need | Should Not Receive by Default |
| --- | --- | --- |
| Billing writer | Encrypt/GenerateDataKey for authorized tenants | Decrypt all history, Sign, Destroy |
| Billing reader | Decrypt/Unwrap exact key and records | CreateGrant, Export |
| Release signer | Sign with exact signing key/payload profile | Read raw private keys or alter trust |
| Signature verifier | Verify using trusted public key | Private signing key |
| Custodian | Manage key lifecycle per ticket | Decrypt/Sign arbitrary payloads |
| Auditor | Read-only key metadata and audits | Unwrap/Sign/Export |
| Recovery operator | Restore via scoped approval/quorum | Unbounded permanent break-glass access |

Inspect **effective permissions**, not just direct statements: group inheritance, assumed roles, resource policies, grants, IAM conditions, and cross-account paths per platform. Roles holding **`CreateGrant`/`ChangePolicy`** can escalate themselves to Decrypt/Sign, so review them too.

A KMS returning Decrypt success **does not prove a caller is authorized to read another tenant's invoice**. KMS encryption context can bind wrapped DEKs, yet **AES-GCM AAD on data** and **principal–tenant–resource business authorization** must still exist separately.

## 16. When Validation Fails: Quarantine and Remediate Root Causes

~~~mermaid
flowchart TD
    F["Validation FAIL"] --> B["Block activation + preserve evidence"]
    B --> D{"Classify failure"}
    D -->|"Wrong size/curve/exportability"| R["Regenerate if unfixable safely"]
    D -->|"Pairwise/crypto failure"| C["Investigate key mapping, provider, params"]
    D -->|"Weak RNG/provenance"| I["Security incident assessment"]
    D -->|"Overly broad IAM/grants"| G["Constrain grants + retest effective permissions"]
    D -->|"Missing backup/evidence"| E["Recovery test / gather evidence"]
    R --> T["Rerun all required gates"]
    C --> T
    I --> T
    G --> T
    E --> T
    T --> A{"Passed and approved?"}
    A -->|"No"| Q["Remain quarantined"]
    A -->|"Yes"| X["Controlled activation"]
~~~

| Failure Finding | What Might Be Wrong | Appropriate Response |
| --- | --- | --- |
| Wrong AES key length | Bad key profile/request | Do not use; recreate under right profile |
| Signing PCT fails | Public/private mismatch, alias/version, signature params | Quarantine and reconcile source/format |
| X25519 all-zero/invalid input | Bad public key or agreement execution | Reject, inspect provider/protocol |
| Modified GCM tag still returns plaintext | Fail-open or primitive bug | Halt deployment, fix API usage |
| Predictable RNG/seed | Key material at guessing risk | Investigate, regenerate; re-encrypt if key was used |
| Exportable KEK violating policy | Wrong storage/security boundary | Recreate in right boundary; check if material leaked |
| Overly broad KMS Decrypt/Unwrap grant | Potential key-usage compromise | Tighten IAM, audit, retest |
| Alias points to wrong tenant/env | Key substitution/cross-tenant risk | Fix trusted mapping, assess data already written |
| Missing owner/custodian | No lifecycle accountability | Assign before approval |
| Missing recovery/restore evidence | Future data unrecoverability risk | Hold unaccepted until resolved |
| Invalid attestation/evidence | Cannot prove required attributes | Never mark PASS |

**Regeneration** usually fits wrong algorithms/curves, weak seeds, leaked raw keys, or immutable attribute errors like unintended exportability. Yet if a key already encrypted data, never destroy the old key blindly: inspect wrapped DEKs, ciphertexts, backups, signatures, and retention. Rotating a KEK while keeping a **leaked DEK** does not make old data secret again.

## 17. Auditing and Evidence for Key Acceptance

A hypothetical acceptance record:

~~~json
{
  "validationRunId": "post-keygen-example-2026",
  "keyReference": "kms://example/key/opaque-id",
  "profileVersion": "billing-kek-profile-v2",
  "validationTime": "2026-11-28T03:00:00Z",
  "results": {
    "keyTypeAndUsage": "PASS",
    "providerAndOrigin": "PASS",
    "exportability": "PASS",
    "functionalTest": "PASS",
    "pairwiseConsistency": "NOT_APPLICABLE",
    "iamGrants": "PASS",
    "recoveryPlan": "PASS"
  },
  "ownerRole": "billing-platform",
  "custodianRole": "crypto-operations",
  "evidenceRef": "evidence-store://immutable/result",
  "approvalRef": "change/key-activation-example",
  "decision": "READY_FOR_APPROVAL",
  "containsRawKeyMaterial": false
}
~~~

A self-declared `"PASS"` string from any app is insufficient: verify **source, time, scope, integrity, actor, and approval**. Audits should log **key ID/version, publishable key attributes, action, result, policy version, and evidence references**.

**Never log:** raw KEKs/DEKs, private signing keys, MAC keys, recovery shares, ECDH shared secrets, TLS traffic keys, passwords/tokens, or sensitive plaintext. Key IDs and tenant references also merit risk-scaled protection.

KMS/HSM evidence and approval records must resist unauthorized modification/deletion; key administrators should not simultaneously hold permission to purge audit logs.

### 17.1. Validation Does Not End at Activation

Once a key is ACTIVE:

- Monitor changes to key attributes, IAM/grants, aliases/versions, and trust stores.
- Track cryptoperiods, invocation limits, nonce strategies, and rotation.
- Review owners/custodians and service account permissions.
- Detect anomalous Sign/Decrypt/Unwrap/Derive spikes.
- Test backup/restore per retention policy.
- Maintain runbooks for revocation, rekeying, rewrap/re-encrypt, and destruction.
- Investigate if providers/modules or relevant standards change.

**Passing on generation day does not guarantee lifelong security.**

## 18. Scenario A: Signing Key Has Right Algorithm Yet Public Key Mismatches

ReleaseService generates an Ed25519 private signing key inside an HSM and attaches a new alias `release-v4`. However, the registry distributes public key `release-v3` under label v4. Running PCT Sign(challenge) with v4 and Verifying against the published public key returns false.

Actions:

1. **Quarantine** routing production Sign traffic to v4.
2. Inspect key ID/version, alias, and public fingerprint from trusted sources.
3. Verify challenge bytes, signature format, and parameters.
4. Fix the registry via approval—never loop over every public key picking whichever verifies.
5. Re-run PCT, negative tests, and trust-distribution checks.
6. Retain public v3 for historical verification per policy.

With non-exportable KMS keys, **never export the raw private key** to compare. PCT catches mismatches; **trust identity** still needs independent verification.

## 19. Scenario B: AES-256 Key Has Valid Length Yet Weak Seed

A helper creates an AES key via `SHA-256(timestamp + machineId)`. The key is 32 bytes, AES-GCM passes, and modified tags fail. Yet an attacker can reconstruct the key by guessing inputs.

This proves **functional tests do not measure entropy**. Required actions:

- Replace the helper with an approved CSPRNG/KMS/HSM path.
- Scope all services and backups that used the weak key.
- Generate fresh DEKs and re-encrypt data where confidentiality risk warrants.
- Never assume wrapping a weak key under a strong KEK increases DEK entropy.
- Add code review / static checks on key-generation paths.

## 20. Scenario C: Non-Exportable KEK Yet Overly Broad Unwrap

KMS creates a KEK with the right algorithm and non-exportable setting. Wrap/Unwrap functional tests pass. However, role `reporting-worker` can Unwrap DEKs across multiple tenants despite needing no data access.

This is an **operational acceptance failure**. The key is mathematically valid yet over-privileged. Trim grants, check `AssumeRole`/`CreateGrant` paths, run authorized negative IAM tests, inspect usage logs, and enforce business authorization. If the key wasn't abused and remains within boundary, **regeneration may be unnecessary**; decide based on investigation and policy.

## 21. Scenario D: Backup Lacks KEK

A system rotated KEK-v1 to v2. Key-v2 generated cleanly and functional tests PASSED. Operations schedules KEK-v1 for deletion while historical backups still hold wrapped DEKs under v1.

**A passing backup checksum does not prove decryptability.** Prior to destroying v1, inventory dependencies, verify key versions/context/AAD/nonce/tags, test valid restores or migrations, get owner approval, and keep evidence.

## 22. Post-Generation Key Acceptance Checklist

1. Does the request match approved policy/profile, purpose, environment, and tenant?
2. Do key class, algorithm, and allowed operations match the use case?
3. Do key size, curve/domain parameters, and key format match the profile?
4. Is generation sourced from trusted CSPRNG/DRBG/KMS/HSM without fixed seeds?
5. Are provider, account, region, partition, and origin verified?
6. Does exportability/non-exportability satisfy policy?
7. Are key ID/version/alias and mappings sourced reliably?
8. Are public keys checked separately for format and trust identity?
9. For RSA, are modulus/exponent and PSS/OAEP usages verified?
10. For X25519/EC, are public-input validations and invalid shared-secret rejections verified?
11. Were PCT or suitable operation tests run without misusing key purpose?
12. Do AES-GCM tests use fresh nonces, exact AAD, and tag verification?
13. Do negative tests modifying tag/AAD/message fail closed?
14. Is a non-repeating nonce strategy enforced across multi-instance usage?
15. Do HMAC/KEK tests avoid exporting secrets against policy?
16. Do test payloads use synthetic data rather than production secrets?
17. Do test logs exclude raw keys, PRKs, or shared secrets?
18. Are key owner/custodian/approver clearly assigned?
19. Do IAM/KMS policies/grants enforce least privilege and SoD?
20. Are Decrypt/Unwrap/Sign/Derive/Export permissions properly segregated?
21. Were effective permissions, indirect paths, and cross-account access reconciled?
22. Are KMS encryption contexts distinguished from AAD and business authorization?
23. Does key inventory record metadata/approval/evidence refs without raw keys?
24. Are lifecycle state and cryptoperiod set prior to activation?
25. Are provider-enabled keys blocked from traffic until acceptance finishes?
26. Are rotation, revocation, emergency disable, and destruction policies ready?
27. Does the recovery plan match key type without needlessly backing up ephemeral keys?
28. Were restores tested with KEK/version/context for long-lived data?
29. Is evidence sourced authoritatively and integrity-verified?
30. Are missing-evidence items explicitly marked rather than auto-passed?
31. Do validation failures trigger quarantine/regenerate/retest runbooks?
32. Are raw keys/DEKs/private keys barred from export "just to inspect" against policy?
33. Are key creation, validation, approval, and activation audited?
34. Are security-sensitive metadata like trust stores/public fingerprints reviewed?
35. Are versions/aliases verified post-rotation?
36. Are remediation plans ready for weak RNG or leaked key material?
37. Is KEK deletion blocked while dependent backups remain?
38. Are KMS/HSM permissions, key states, and usage drift monitored?
39. Is tenant/resource business authorization enforced separately from key IAM?
40. Are the limits of what PCT/functional tests **cannot** prove explicitly documented?

## 23. Self-Check Questions

**Question 1.** Does `CreateKey=SUCCESS` mean the key is safe for production?

**Answer:** No. You must check **key type, algorithm/params, origin, storage, exportability, IAM, usage, owner/custodian, lifecycle, functional consistency, and evidence/approvals**.

**Question 2.** Does a 32-byte AES key passing AES-GCM round-trips prove 256 bits of entropy?

**Answer:** No. The key could come from a predictable seed. Evaluate **CSPRNG/provider/provenance**, rather than inferring entropy from length or functional tests.

**Question 3.** How does PCT differ from KAT?

**Answer:** PCT verifies a **newly generated key pair** is consistent; KAT checks an algorithm/provider against **known test vectors**. Neither proves all security properties.

**Question 4.** Why not call `getEncoded()` to inspect a raw KEK in an HSM?

**Answer:** The key may be non-exportable per policy. Use **metadata/attestation and authorized test operations** rather than breaking protection boundaries.

**Question 5.** Does an Ed25519 signature verifying true against a client-sent public key prove identity?

**Answer:** No. The public key must bind to a **trusted issuer/PKI/JWKS/registry**.

**Question 6.** Why must all-zero X25519 shared secrets be rejected?

**Answer:** It is an invalid state under X25519/protocol handling; never derive traffic keys from it. Authenticated handshakes are still needed.

**Question 7.** Can all AES-GCM test encryptions under one DEK reuse a fixed nonce?

**Answer:** No. **Nonce reuse under the same GCM key** breaks confidentiality and integrity, even on test payloads.

**Question 8.** Why test modifying the authentication tag or AAD?

**Answer:** To confirm Decrypt **fails closed** when authentication fails, never returning unauthenticated plaintext.

**Question 9.** Does a non-exportable KEK guarantee workloads cannot abuse Unwrap/Decrypt?

**Answer:** No. Workloads can call APIs to obtain DEKs/plaintext. You need least-privilege IAM, monitoring, and business authorization.

**Question 10.** PCT between private signer v4 and registered public key v4 fails. Should you try every public key until one verifies?

**Answer:** No. Quarantine and inspect **key reference, alias, format, challenge bytes, and trusted public-key mapping**.

**Question 11.** Does a passing KEK Wrap/Unwrap functional test prove historical backups can restore?

**Answer:** Not yet. Ensure **KEK/version, wrapped DEK, ciphertext, context, AAD/nonce/tag, and recovery permissions**, then run controlled restore drills.

**Question 12.** An unused key was generated with the wrong curve; what should happen?

**Answer:** Do not activate; **regenerate** under the approved profile when attributes cannot be safely corrected, keeping audit records.

**Question 13.** If a DEK from a weak source is wrapped under a strong KEK, does the DEK gain enough entropy?

**Answer:** No. Wrapping adds zero entropy to the DEK. If already used to encrypt data, evaluate rekeying/re-encryption.

**Question 14.** Why avoid backing up ephemeral session keys?

**Answer:** Backups can defeat **ephemeral secret erasure / forward secrecy**; recovery policies must fit key purpose.

**Question 15.** Is a self-reported `"PASS"` JSON without evidence sufficient?

**Answer:** No. Verify source, timestamp, scope, integrity, approvers, and actual operation outputs.

**Question 16.** Does post-generation validation replace access reviews, rotation, or incident response?

**Answer:** No. Key attributes, IAM, aliases, trust, cryptoperiods, and dependencies can change post-activation; continuous monitoring and governance remain required.

## 24. Conclusion

**Post-generation key validation is the gate turning a created key into a key authorized for use within a controlled scope.** A key needs **exact algorithms and attributes, trustworthy generation origin, consistent key-pair/primitive execution, scoped IAM/key usage, key ID/version, owner/custodian, cryptoperiod, recovery, and auditing**.

In Java, JCA/JCE demonstrates **AES-GCM round-trip/tag rejection, Ed25519 pairwise consistency, and X25519 agreement**, yet cannot replace **entropy/provenance assessment, HSM/KMS attestation, trust binding, effective IAM checks, and key-lifecycle design**.

**Successful generation is the starting line; a key is ready only when purpose-matched acceptance criteria are backed by evidence and approved.**
