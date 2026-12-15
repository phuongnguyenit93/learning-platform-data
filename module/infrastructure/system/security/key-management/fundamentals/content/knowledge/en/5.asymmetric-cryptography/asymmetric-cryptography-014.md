# Restricting Private Key Usage in Asymmetric Cryptography Systems

> **Chapter:** Asymmetric Cryptography  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS

A **private key** in asymmetric cryptography is secret material bound to a corresponding public key. Depending on the algorithm, a private key can **create digital signatures**, **decrypt or unwrap data**, or **participate in establishing a shared secret**. Having the capability to perform an operation does not mean a system should allow using the private key **for every operation, every piece of data, at every time, and by every principal**.

**Restricting private key usage** is the set of constraints on **cryptographic purpose, access permissions, data scope, key custody location, time limits, rate/frequency, business conditions, and revocation methods**. Properly designing these restrictions minimizes key leakage, sign/decrypt permission abuse, and cascading blast radius when a workload is compromised. It is a core key-management decision spanning the lifecycle **generate → provision → store → use → rotate → revoke → destroy**.

After this lesson, you will be able to:

- Distinguish private keys used for **digital signing**, **decryption/unwrapping**, and **key agreement**; avoid assigning wrong operations to algorithms.
- Define restrictions by **algorithm**, **key usage**, **IAM/KMS/HSM policy**, **cryptoperiod**, and **business policy**.
- Understand why `Sign` or `Decrypt` permissions remain dangerous even when a key is **non-exportable**.
- Design access control and auditing for private keys used in TLS, JWTs, electronic invoices, or data-unwrapping keys.
- Establish workflows for rotation, permission revocation, and handling **private key compromise** while preserving verification/decryption of valid data.

## 1. What Can a Private Key Do, and What Can It Not Do?

Not every asymmetric algorithm uses a private key in the same way. **The algorithm name and creation purpose** dictate valid operations; public/private keys are not two interchangeable passwords.

| Algorithm / Key Type | Typical Private-Key Operation | Role of Public Key | Constraints to Remember |
|---|---|---|---|
| **RSA-PSS** | Create RSA-PSS signature | Verify signature | Use proper signing scheme and parameters; never use as an encryption algorithm |
| **RSA-OAEP** | Decrypt or unwrap small data encrypted with public key | Encrypt/wrap small data, e.g., DEK | Never encrypt large data directly with RSA; use hybrid/envelope encryption |
| **ECDSA** | Create ECDSA signature | Verify signature | Never use ECDSA to decrypt or do ECDH; protect per-signature randomness/secret |
| **Ed25519 (EdDSA)** | Create Ed25519 signature | Verify signature | Not X25519; never arbitrarily repurpose Ed25519 keys for key agreement |
| **ECDH/X25519** | Compute shared secret with peer's public key | Participate in key agreement | Has no "digital signature" or "RSA-like ciphertext decryption"; requires KDF and peer authentication |
| **TLS certificate private key** | Typically signs authentication proof in TLS 1.3 | Client verifies signature/certificate | Authentication key differs from ephemeral (EC)DHE session keys; never reuse TLS key to sign business documents |

An RSA private key can structurally fit different operation types, yet **sharing one key pair across multiple purposes increases risk**. Policies should bind each key to one algorithm, one purpose, and one clear set of workloads. Do not confuse "using a private key to decrypt" with "using a private key to create a signature": the two operations require **different schemes/padding and verification rules**. The folk phrasing "encrypting with the private key to sign" is inaccurate and easily leads to broken designs.

### 1.1. Private Keys Require Secrecy; Public Keys Require Authenticity

A public key can be published widely, yet verifiers must know it actually belongs to the **right subject**. Binding a public key to an identity is done via certificates/PKI, properly governed JWKS, authenticated fingerprints, or an appropriate trust mechanism.

If a private key is copied, an attacker can **run operations themselves outside KMS/HSM**. If the private key is non-exportable yet usage permissions are hijacked, an attacker can still **call unauthorized signing or decryption services**. These two incident types require different responses.

## 2. Seven Dimensions of Restricting Private Key Usage

| Restriction Dimension | Design Question | Example Rule |
|---|---|---|
| **Purpose / algorithm** | Was the key created to sign, unwrap, decrypt, or derive secrets? | Invoice signing key only supports Sign, no Decrypt permission |
| **Subject** | Which workload, user, role, or service may use it? | Only `billing-sign-service` has Sign permission on invoice key |
| **Data / context** | Which tenant's or business type's data may be signed or decrypted? | Sign only approved documents belonging to valid tenants |
| **Execution boundary** | Can the private key's raw bytes be exported/read? | Non-exportable key in KMS/HSM; client receives operation output only |
| **Time** | Until when may the key create new signatures? When does trust in the old key end? | Retire old signing key after cutover; keep public key for historical verify |
| **Volume / frequency** | Are quotas and anomaly detection enforced? | Alert on thousands of Sign calls per minute outside expected volume |
| **Lifecycle governance** | Who can create, edit policies, grant, disable, or schedule deletion? | Separate key administration permissions from runtime signing permissions |

**Multi-layered restrictions** are more effective than a promise that "the app will behave." Algorithms can be locked at the KMS service, identities controlled with IAM, request contents validated by business apps, and outcomes audited by key ID. These layers counter distinct threats.

## 3. Restrictions at the Algorithm and Key-Usage Level

### 3.1. Key Usage Is Not a Decorative Label

When generating a key, specify upfront:

- **SIGN/VERIFY:** use private key to sign, public key to verify.
- **ENCRYPT/DECRYPT or WRAP/UNWRAP:** normally public key encrypts/wraps; private key decrypts/unwraps per supported algorithm.
- **KEY_AGREEMENT/DERIVE:** private key participates in ECDH/X25519 to compute a shared secret, then a **KDF** produces symmetric keys.

Some KMS platforms require picking **key spec/usage/algorithm** at creation time and permit only matching operations. HSMs can attach attributes to key objects controlling sign, decrypt, derive, and export capabilities (e.g., via standard interfaces like PKCS#11). **API names, key capabilities, and enforcement depth depend on the vendor/key type**; never assume every KMS supports full RSA, Ed25519, ECDH, and all modes.

### 3.2. X.509 Certificate Key Usage and Extended Key Usage

An X.509 certificate can carry **Key Usage (KU)** extensions like `digitalSignature`, `keyEncipherment`, `keyAgreement`, and **Extended Key Usage (EKU)** such as server authentication or client authentication. These are signals/policies for **certificate verifiers** to assess in which contexts a key is allowed.

Points to distinguish:

- **Certificate KU/EKU** governs certificate semantics and verifier behavior per protocol/policy. It **does not automatically disable calling `Sign` on the private key** in every HSM or library.
- **KMS/HSM key policy** can block a specific API operation, yet cannot verify by itself that a signature is truly for an "approved invoice" without business-layer validation.
- **IAM grants/roles** determine which identity may invoke the API; broader IAM permissions do not make a certificate EKU valid for another purpose.

A proper protection model coordinates **algorithm specification + key object constraints + certificate/trust verification + business policy**.

### 3.3. Avoid Misusing Padding, Hashes, or Key Agreement

RSA used for signatures should follow an accepted **signing scheme** like RSA-PSS where appropriate, while RSA for encryption/unwrapping should follow **RSA-OAEP** with safe configuration. Never use "textbook RSA" or raw mathematical transformations and treat them as valid signatures/encryptions.

ECDSA must manage per-signature values, sometimes called nonce \(k\): repeating or exposing the nonce can expose the private key. Ed25519 has its own signing rules; never convert or reuse Ed25519 material as if it were X25519 to bypass purpose differences.

With **ECDH/X25519**, the shared secret must pass through a protocol-designed **KDF** and peer public keys must be authenticated. Key agreement does not provide message authentication or integrity by itself, nor does it grant permission to decrypt RSA-encrypted data.

## 4. Restricting Key Usage Permissions: Unauthorized Signing Is Possible Even Without Reading the Private Key

Suppose `billing-service` needs to sign invoices. There are two design options:

1. Export the private key into a PEM file for the application to read and sign locally. The process holds the key material; if the host or artifact is compromised, the key can be copied.
2. Keep the private key in a signing-capable KMS/HSM, granting the application identity only **Sign** permission on a specific **key ID**. The API returns the signature without returning the private key.

The second option reduces private-key copies, yet **does not eliminate signing oracle risk**: an attacker compromising a workload with Sign permission can submit arbitrary data to be signed.

```mermaid
flowchart LR
    REQ["Invoice signing request"] --> APP["Business validation service"]
    APP -->|"Approved, valid tenant, valid format"| SIGN["Signing service"]
    SIGN -->|"Sign via key ID and IAM identity"| KMS["KMS/HSM holding private key"]
    KMS -->|"Signature, private key not exported"| SIGN
    SIGN --> OUT["Signature + key ID / certificate"]
    POLICY["IAM, key policy, quotas, audit"] --> KMS
    AUDIT["Audit approvals and digests"] --> APP
```

### 4.1. Why Is IAM Alone Insufficient?

IAM can restrict **who may call Sign on which key**. However, conditions like "this invoice was approved," "amount is within limits," or "this tenant belongs to the active account" require **business-layer authorization** before calling Sign. HSMs normally do not understand invoice schemas or verify approval workflows.

A solid policy may require:

- A dedicated signing service accepting **validated business objects**, not arbitrary digests sent by any client.
- Checking tenant, transaction, approval status, requester permissions, and value limits.
- **Canonical** signed data formatting containing domain/purpose, version, issuer, audience, and anti-replay info as needed.
- Runtime roles restricted strictly to **Sign** with the exact key—never export, edit key policies, or schedule key deletion.
- Auditing both **business approval ID** and **KMS request ID/key ID** (never logging private keys or sensitive data).

### 4.2. Decryption Permission Abuse Attacks

For RSA-OAEP private keys unwrapping DEKs, a workload with **Decrypt** permission can decrypt any accessible ciphertexts/DEKs. If the workload identity is compromised, an attacker can exploit the decrypt API to retrieve plaintext without knowing private key bytes.

Helpful restrictions include: separating keys by tenant/app, restricting access to ciphertexts and wrapped DEKs, checking object permissions prior to decrypting, scoping policies by principal, and monitoring anomalies. KMS decrypt generally only controls the cryptographic operation and **does not prove the caller is authorized to view a specific business record**.

## 5. Restricting Storage Location, Export, and Copying of Private Keys

**Design principle:** the fewer places a private key appears outside a trust boundary, the fewer chances it can be copied. For high-value private keys, prefer **non-exportable** keys inside a KMS/HSM or equivalent key store when platform and business needs allow.

| Custody Form | Benefits | Risks and Limitations |
|---|---|---|
| **Non-exportable KMS/HSM key** | APIs use key without giving raw private key to workloads | Sign/Decrypt permissions can still be abused; cost, latency, and algorithms depend on service |
| **HSM/key store with controlled export** | Can support specialized integrations/backups | Managing export, wrapping, delegation, and copies is more complex |
| **Keystore/PEM on filesystem** | Easy integration with libraries needing local private keys | File permissions, backups, process memory, CI artifacts, and host compromise pose risks |
| **Secrets manager holding private key** | Version management, read ACLs, controlled raw key distribution | Once read, key lives in client memory; cannot stop copying if client is compromised |
| **Private key embedded in source/container image** | No meaningful security benefits | Very hard to rotate/revoke; key spreads across repos, registries, artifacts, and build hosts |

**Non-exportable** means the key system is designed to prevent exporting raw private key material per its interfaces and security guarantees; it does not mean the key is "uncompromisable" under all circumstances. Check key import capabilities, backups, snapshots, or provider options; protections and boundaries vary by product.

In Java, holding a private key in a `PrivateKey` object does not guarantee it is non-exportable, zeroizable, or never existed in plaintext. Some providers hold only a **handle to an HSM key**, while others hold key bytes in JVM memory. Know the characteristics of your key provider and APIs.

## 6. Lifecycle Limits: Cryptoperiod, Rotation, and Retirement

**Cryptoperiod** is the timeframe during which a key is authorized for a specific cryptographic operation. For private keys, distinguish **time allowed to generate new outputs** from **time needed to process legacy outputs**.

| State / Stage | Digital Signing Private Key | Decryption/Unwrapping Private Key |
|---|---|---|
| **Pre-active** | Generate key, register public key/cert, prepare trust | Generate key, configure key ID and permissions, test recovery |
| **Active** | Allow creating new signatures within approved purpose | Allow decrypt/unwrap for in-scope ciphertexts |
| **Rotation/cutover** | Switch issuer to new key; publish new public key/JWKS/cert | Encrypt/wrap new data per plan; still need to open old data |
| **Retired** | Disallow new signing; verifiers may still need old public key for history | May retain controlled legacy decrypt permissions until migration/retention ends |
| **Disabled/revoked** | Block Sign permission and update trust/cert revocation as appropriate | Block decrypt permission when safe; verify impact on stored data |
| **Destroyed** | Private material destroyed per workflow; public keys/evidence may still be needed | If ciphertexts unmigrated/no recovery path, data may be permanently lost |

### 6.1. Certificate Expiration Does Not Equal Private Key Destruction

An expired certificate makes it unacceptable in many verification workflows for **new signatures or sessions**, yet **does not delete private key bytes**, does not prevent an app from continuing to call Sign, and does not dictate all past-signature verification rules. Trust policies, timestamps, certificate status, and historical verification standards are required.

### 6.2. Rotation Does Not Automatically Stop Old Signatures from Being Trusted

Suppose JWTs are signed with a private key having `kid=old-key`. If the issuer switches to `new-key` while verifiers still trust the old public key, tokens signed by the old private key can still be accepted within verification rules. This may be intentional so existing tokens expire gracefully during normal rotation; **when a private key is compromised**, decide to cut trust in the old key and invalidate tokens/sessions per risk level.

Do not delete all old public keys right after routine rotation if valid historical documents or messages still need verification. Conversely, never maintain trust indefinitely when evidence shows a key was compromised.

## 7. Restrictions Related to TLS, Digital Signatures, and Key Agreement

### 7.1. TLS: Authentication Private Key Differs from Ephemeral Session Keys

In **TLS 1.3 with certificate authentication**, the certificate's private key is typically used to create a signature proving identity ownership during the handshake. Session secrets are derived through key agreement and the key schedule, commonly using ephemeral (EC)DHE. The server does not "decrypt all TLS data" with the certificate's private key.

This distinction matters during compromise response: leaking a long-term authentication private key creates **server impersonation** risk, yet does not automatically allow decrypting all past TLS records protected by properly implemented (EC)DHE with forward secrecy. With older handshake protocols/modes—especially legacy RSA key transport—impact scope can differ.

### 7.2. JWT Signing Private Key: Limiting What Is Trusted

A JWT signature only tells you the token was created by whoever controls the corresponding private key **if verified properly**. Verifiers must also check **issuer, audience, expiration, not-before, allowed algorithms, key ID/trust**, as well as business info and revocation status if required.

A private key cannot restrict which claims the issuing application puts inside the payload. Therefore, govern issuer permissions, protect the signing service, validate content prior to signing, and prevent signing abuse.

### 7.3. Key Agreement Private Key

An ECDH/X25519 key is used to **derive a shared secret**; it does not sign, decrypt, or verify signatures by default. Receivers of public shares must authenticate peers per protocol to stop man-in-the-middle attacks. Shared secrets must pass through an appropriate KDF before creating session keys. For ephemeral private keys, retaining material longer than necessary weakens forward secrecy.

## 8. Envelope Encryption and Restrictions on Unwrapping Private Keys

With **envelope encryption**, large data is encrypted using a **symmetric DEK** such as AES-GCM; another protection key (**KEK**) wraps the DEK. The KEK may be a symmetric key in KMS or an asymmetric key pair when supported.

If using **RSA-OAEP** to wrap DEKs:

1. Sender uses the authenticated **public key** to encrypt/wrap a small DEK.
2. System stores **wrapped DEK, data ciphertext, nonce, tag, and metadata**.
3. Recipient receives **RSA-OAEP Decrypt/Unwrap permission with the private key** to recover the DEK.
4. DEK decrypts data symmetrically; plaintext DEKs should stay in memory as briefly as possible.

```mermaid
flowchart LR
    DATA["Data plaintext"] --> AES["AEAD with DEK"]
    DEK["Symmetric DEK"] --> AES
    AES --> C["Ciphertext + nonce + tag"]
    DEK --> RSA["RSA-OAEP Encrypt with public key"]
    PUB["Recipient public key"] --> RSA
    RSA --> W["Wrapped DEK"]
    W --> KMS["KMS/HSM Unwrap via private key and IAM"]
    KMS --> DEC["DEK to decrypt data"]
    C --> DEC
```

**Critical limit:** RSA-OAEP must not be used to encrypt a large file or bulk data directly; max plaintext size depends on modulus length and hash/padding. KMS/HSMs support specific wrapping or decryption algorithms; many platforms instead use **symmetric KEKs** and data-key APIs.

For unwrapping private keys, restrict principals, environments, key IDs, data types, and ciphertext read access; never grant bulk decrypt permission just because one service needs to read one record. If the private key or Decrypt permission is compromised, DEKs protected by that key may be exposed to the extent the attacker holds ciphertexts/wrapped DEKs.

## 9. Role-Based Private Key Access Control and Least Privilege

**Least privilege** means granting only the permissions required for the job and only within the necessary scope. For private keys, constraints must be granular across **identity**, **key ID**, and **operation**.

An ordering system example has these components:

| Component | Required Permissions | Permissions to Avoid |
|---|---|---|
| `invoice-signer` | Sign approved documents using the KMS invoice signing key | Decrypt, export key, edit policy, delete key |
| `jwt-issuer` | Sign tokens with dedicated identity signing key | Sign invoices, use TLS key, edit verifier trust stores |
| `jwt-verifier` | Read trusted public key/JWKS, verify signature | Access private key or Sign permission |
| `orders-reader` | Unwrap DEK scoped to orders after permission checks | Sign tokens, decrypt out-of-scope bulk data |
| `key-rotation-operator` | Create/prepare new keys, coordinate cutovers per workflow | Automatically hold arbitrary document signing or bulk data-read permissions |
| `security-auditor` | View config metadata/usage logs and policy changes | Read key material, mint signatures, or decrypt plaintext |
| `key-admin` | Manage key lifecycle per policy/approvals | Use admin rights unilaterally to sign business documents |

Exact policies vary by cloud, HSM, or library, yet **never share one "admin key" across all operations and workloads**. Machine identities should use **workload identity** or short-lived auth mechanisms, avoiding static secrets to invoke KMS.

### 9.1. Policy Pseudocode Example

This is a **conceptual policy description**, not JSON policy directly applicable to a specific KMS product:

```yaml
key:
  id: "prod/billing/invoice-sign-v3"
  algorithm: "Ed25519"
  purpose: "digital-signature"
  exportable: false

allow:
  - principal: "workload:prod/invoice-signer"
    action: ["Sign"]
    keyId: "prod/billing/invoice-sign-v3"
    environment: "production"

deny:
  - principal: "workload:*"
    action: ["ExportPrivateKey", "Decrypt", "DeleteKey", "UpdateKeyPolicy"]

operations:
  businessAuthorization: "approved-invoice-only"
  audit: "keyId, workloadId, approvalId, result, requestId"
  requirePrivilegedApprovalFor: ["DisableKey", "ScheduleDeletion"]
```

**Note:** Some KMS platforms do not support Ed25519, an `exportable` field, or exact environment conditions as shown in this pseudocode; real implementations must follow actual product capabilities. `businessAuthorization` is a **mandatory check inside the signing service**, not an attribute enforced natively by KMS.

### 9.2. Domain Separation and Binding Signed Content

Never let one key sign arbitrary byte arrays from anywhere hoping verifiers interpret the intent accurately. Prior to signing, canonicalize data and bind **purpose**, **version**, **tenant**, **issuer**, **object type**, and business-protection fields.

Application-layer payload example:

```text
purpose       = "invoice-signature"
version       = "v1"
issuer        = "billing-service"
tenantId      = "tenant-42"
invoiceId     = "INV-2026-0042"
amountMinor   = 750000
currency      = "VND"
approvedRef   = "approval-9812"

bytesToSign = canonicalEncode(purpose, version, issuer,
                              tenantId, invoiceId, amountMinor,
                              currency, approvedRef)
signature = signingService.signAuthorized(bytesToSign)
```

`canonicalEncode` must follow a deterministic format so identical data never produces signatures over differing field orders or encodings. **Domain separation** prevents the same signature from being misinterpreted as another message type; business fields must be checked by the verifier. Signing **does not guarantee freshness**: for transactions facing replay risk, combine transaction IDs, sequences, expirations, or processed state.

## 10. Java 17 Example: Signing with Ed25519 Private Key, Verifying with Public Key

The example below shows separating **the private key for signing only** and **the public key for verification only**. Java 17 supports Ed25519 via JCA. The code generates keys in-process to learn API usage; in real products, high-value private keys can reside inside KMS/HSM, with the application invoking the signing API if the service supports the algorithm.

```java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.Signature;
import java.util.Arrays;

public final class PrivateKeyUsageDemo {
    private static final byte[] MESSAGE =
            ("invoice-signature:v1|tenant=42|invoice=INV-0042" +
             "|amountMinor=750000|currency=VND")
                    .getBytes(StandardCharsets.UTF_8);

    public static void main(String[] args) throws Exception {
        // Demo only. KeyPair generated in JVM has no KMS policy.
        KeyPairGenerator generator =
                KeyPairGenerator.getInstance("Ed25519");
        KeyPair pair = generator.generateKeyPair();

        // Only the signing component holds the private key.
        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(pair.getPrivate());
        signer.update(MESSAGE);
        byte[] signature = signer.sign();

        // The verifying component needs only the trusted public key.
        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(pair.getPublic());
        verifier.update(MESSAGE);
        boolean valid = verifier.verify(signature);

        byte[] changed = Arrays.copyOf(MESSAGE, MESSAGE.length);
        changed[changed.length - 1] ^= 1; // Flip one bit.

        Signature tamperedVerifier = Signature.getInstance("Ed25519");
        tamperedVerifier.initVerify(pair.getPublic());
        tamperedVerifier.update(changed);
        boolean changedAccepted = tamperedVerifier.verify(signature);

        System.out.println("Signature valid: " + valid);
        System.out.println("Tampered message accepted: " + changedAccepted);

        // Never print private key, never serialize key for logging.
        // Ed25519 is for signing/verifying, not as an AES or RSA key.
    }
}
```

Expected output: the signature for `MESSAGE` verifies under the paired public key; flipping a byte in the message causes verification of the old signature to fail.

**Limitations of the example:**

1. The program **has no access control or trust distribution**: anyone with process access can manipulate the private key object within process boundaries. Creating a new key pair on every run is also unsuitable for services needing long-lived valid signatures.
2. Ed25519 is a **signing algorithm**, not a decryption or X25519 key-agreement algorithm; avoid assuming an Ed25519 private key works for all asymmetric operations.
3. The demo data string has a fixed layout. Real applications need **canonical serialization**, business validation, proper anti-replay, key ID/version management, public-key authentication from trusted sources, and expired/revoked key policies.
4. With KMS/HSM, many signing APIs take either **a raw message or a digest** depending on algorithm/provider. Never pre-hash input before sending if the API expects a raw message, and never double-hash when the API already hashes; follow the exact sign/verify contract of the algorithm.
5. Keys created in a JCA provider **do not inherently carry non-exportable guarantees**, zeroization, or auditing like an HSM. The snippet only illustrates separating sign/verify operations and signature integrity.

## 11. Usage Quotas and Anomalous Behavior Detection

A well-protected private key can still be abused if the system allows unlimited API calls. For example, `jwt-issuer` normally mints a few thousand tokens per hour; suddenly receiving millions of signing calls in a short window signals an anomaly requiring investigation.

Common controls:

- **Rate limits/quotas** by workload, key ID, operation type, and environment; also guard against runaway retry loops.
- **Business thresholds** for high-value items: monetary amount, document counts, approvers, and permitted signing hours.
- **Detection baselines** for `Sign`/`Decrypt` counts, grant or policy edits, calling sources, and denied outcomes.
- **Separation of duties:** a signing application must never simultaneously self-approve sensitive actions or edit key permissions.
- **Blocking or step-up review** on anomalous signals, while ensuring overly sensitive alerts do not disrupt critical services.

Vendor API rate limits often merely protect platform capacity; **they do not replace security/business quotas**. Moreover, even the very first unauthorized signature can cause damage, so rate limits without authorization checks are insufficient.

## 12. Auditing Private Keys: Log Operations, Never Key Material

The goal of auditing is to answer:

1. **Who** invoked the operation or modified the policy?
2. **Which key** was used (key ID, version, environment, owner)?
3. **What operation** occurred (Sign, Decrypt, Derive, UpdatePolicy, ScheduleDeletion)?
4. **When**, under which request/transaction/approval?
5. **Outcome**—succeeded or denied, and safe-to-log denial reason?
6. **Which data** may have been affected, correlated with application/data-store logs?

| Logging Location | Should Log | Avoid Logging |
|---|---|---|
| **KMS/HSM** | Key ID, principal, action, timestamp, status, request ID, policy/grant changes | Private keys, plaintext DEKs, data plaintext, and copies of key material |
| **Signing service** | Request ID, transaction ID, business approval ID, key ID, signing outcome | Sensitive customer data or messages/digests unnecessary for investigation |
| **Verifier** | Key ID/`kid`, issuer, allowed algorithm, verification outcome, trust/expiry errors | Secret tokens, private keys, sensitive claim data not needed |
| **Lifecycle governance** | Rotation reason, cutover, approvers, retire/disable/destroy timestamps | Raw key exports or administrative credentials |

Audit logs must be **protected against unauthorized modification/deletion**, have suitable retention, and correlate with business traces. Never log raw JWTs containing valid bearer tokens or full content to be signed just for debugging convenience. Depending on data, even digests and key IDs can become sensitive metadata when correlated with other info.

**Critical limitation:** If a private key was exported and used on another machine, signing/decryption outside KMS **will not appear in KMS logs**. Seeing no unusual `Sign` calls in KMS does not prove an exportable private key is safe.

## 13. When a Private Key or Usage Permission Is Compromised

**Key compromise** can mean leaked key material, a compromised account holding Sign/Decrypt permissions, tampered policies, or substituted trust/public keys. Identify **which incident type occurred**, because revoking API permissions cannot claw back private key bytes already copied.

### 13.1. Response Workflow

```mermaid
flowchart TD
    DETECT["Detect suspected unauthorized private-key usage"] --> EVIDENCE["Preserve audits and identify key ID/version"]
    EVIDENCE --> TYPE{"Was key material leaked or only API permissions abused?"}
    TYPE -->|"Material leaked or unruled out"| CONTAIN["Revoke sessions, strip permissions, stop using suspected key"]
    TYPE -->|"API permissions compromised"| IAM["Revoke IAM/grants/credentials, investigate operations"]
    CONTAIN --> REPLACE["Create new key and switch signer/decryptor/trust"]
    IAM --> SCOPE["Assess affected signatures or data"]
    SCOPE --> REPLACE
    REPLACE --> VERIFY["Verify verifiers, data, and recoverability"]
    VERIFY --> RETIRE["Retire/destroy old key when conditions are met"]
```

**Step 1 — Stop ongoing abuse.** Revoke compromised workload sessions or credentials, remove rogue grants/policies, and isolate involved hosts. If evidence shows the private key leaked, treat its secrecy as **unrecoverable by changing a KMS password**. Prepare key replacement.

**Step 2 — Scope impact.** Cross-reference KMS/HSM, application, data, and verifier logs. Determine how many anomalous signatures occurred, tokens potentially forged, ciphertexts/DEKs potentially decrypted, and systems still trusting the old key. Separate **at-risk** scope from **confirmed exploited** scope.

**Step 3 — Replace the key by purpose.** For signing keys, create a new key/cert, cut over signers, and update verifiers/JWKS/trust. For unwrap/decrypt keys, create a new key and organize DEK rewrapping or data re-encryption if the threat model demands it. Never assume rotating a key deletes already-exfiltrated plaintext or distributed forged signatures.

**Step 4 — Stop trusting the old key when needed.** For JWTs, update verifier whitelists/trust and token/session policies; changing `kid` on the issuer alone may not suffice. For certificates, apply PKI revocation mechanisms and check client behavior, since not all clients update trust immediately. Historical signatures may require authenticated signing timestamps or dedicated review workflows.

**Step 5 — Restore and destroy in order.** Confirm needed data still decrypts, the new signer operates, verifiers updated, and old permissions are revoked. Never permanently destroy a decryption key before migration finishes or retention ends. Then fix root causes around broad permissions, exportability, CI/CD, logging, or shared keys.

### 13.2. Two Incident Types Must Not Be Treated Identically

| Scenario | Immediate Action | What Cannot Be Assumed |
|---|---|---|
| **PEM private key committed to repository** | Revoke/rotate key, address distributed copies, update trust/key ID, and scope impact | Deleting the file in the latest commit restores secrecy; Git history/clones may still hold the key |
| **Workload with KMS Sign permission compromised, key non-exportable** | Revoke sessions, IAM, and grants; investigate Sign calls; replace key/trust if risk requires | Not reading private key bytes means no forged signatures could be made |
| **Unwrap private key accidentally deleted** | Keep incident state, find approved recovery path, inventory dependent data | Generating another private key will decrypt old ciphertexts |
| **Key policy modified without authorization** | Lock down compromised admin path, preserve policy history, review grants/aliases and actions taken | Simply reverting current policy proves no data/signatures were affected |

## 14. Anti-Patterns That Undermine Usage Restrictions

| Anti-Pattern | Why Is It Dangerous? | Alternative Control |
|---|---|---|
| Sharing one private key across TLS, JWT, and invoices | Compromise in one role spills into others; audits cannot isolate | Dedicated keys per purpose and environment |
| Putting PEM private keys into repos, images, or shared env vars | Multiplies copies and read surfaces | Non-exportable KMS/HSM or controlled distribution when unavoidable |
| Every service having `kms:Sign` on every key | One compromised workload can sign arbitrarily | IAM/key policy scoped by key ID, action, principal |
| Trusting cert EKU to restrict every `Signature.sign()` call | KU/EKU does not automatically block software/HSM operations | Enforce usage at verifier, key object/algorithm binding, and signing API |
| Signing service accepting arbitrary user digests without authorization | Turns KMS into a signing oracle | Validate business logic and canonical payload before signing |
| Using public keys taken straight from `kid`/`jku` headers without source validation | Attacker controls trust key selection or algorithm | Whitelist issuers, algorithms, trusted JWKS endpoints/key mappings |
| Retiring old key on issuer while verifiers trust it indefinitely | Forged tokens/signatures from leaked key continue passing | Cutover plan, trust updates, and revocation on compromise |
| Destroying unwrap private key right after rotation | Loses ability to open legacy data | Migrate/rewrap and verify before destruction |
| Logging private keys, raw JWTs, or plaintext DEKs in debug mode | Logs become key/credential leak channels | Log metadata, request IDs, outcomes, and restrict log read access |
| Using an RSA-PSS key to "decrypt" or Ed25519 as X25519 arbitrarily | Wrong purpose, algorithm mismatch, easily breaks security | Pick explicit key spec/algorithm per function |
| Letting one account Sign, edit policies, and delete keys | Hard to prevent or investigate compromise of one identity | Separate runtime, admin, rotation, and audit roles |

## 15. Two Complete Design Scenarios

### 15.1. Multi-Tenant Invoice Signing Service

A platform has `invoice-api`, `approval-service`, and `signing-service`. The goal is ensuring every invoice is signed by the right issuer, exact document version, and following approval workflows.

Sensible design:

1. Select an algorithm and key pair matching signature formatting and ecosystem needs; dedicate the key strictly to **invoice-signing purpose**.
2. Keep the private key in a KMS/HSM or protected signing infrastructure; grant only `signing-service` permission to call Sign on the tenant/scope's key.
3. `invoice-api` authenticates the caller, `approval-service` checks workflow state, and `signing-service` verifies approval before building the bytes to sign.
4. Signed content uses canonical formatting binding tenant, invoice ID, amount, currency, version, and usage purpose to prevent signing data in one context and reinterpreting it in another.
5. Public keys/certificates are distributed via trusted mechanisms; verifiers check signature, validity, certificate policies, and business conditions.
6. During rotation, the system switches versioned signing keys, updates trust, and preserves historical signature verification per legal and policy requirements. If compromise occurs, assess suspicious signatures and cut trust in old keys appropriately.

Point to emphasize: HSM protects the private key; **`signing-service` decides which data is allowed to be signed**. Both layers require auditing.

### 15.2. Service Unwrapping DEKs for User Records

A system stores user records encrypted with AES-GCM using a DEK. The DEK is wrapped with the decryption service's **RSA-OAEP public key**. The matching private key belongs to a KMS/HSM.

Sensible design:

1. Each record holds ciphertext, nonce/tag, wrapped DEK, and key ID/version metadata.
2. The record-reading API verifies the user is authorized to access that exact record/tenant before requesting DEK unwrapping.
3. The decryption workload is only permitted to call **Decrypt/Unwrap** using the matching key ID; it cannot Sign or edit key policies.
4. Plaintext DEKs and record data stay in memory as briefly as possible and never enter logs.
5. When rotating the unwrap private key, the application must preserve unwrapping old DEKs or rewrap/migrate before retiring the key. If DEK/private key leaks, evaluate both wrapped DEKs and ciphertexts an attacker could obtain.

Never equate permission to **use the private key** with permission to **read every record**. Authorization at the data API and key policies must protect requests together.

## 16. Checklist When Implementing Private Key Usage Restrictions

1. **Right algorithm:** Was the private key created for Sign, Decrypt/Unwrap, or KeyAgreement? Was any key accidentally shared across purposes?
2. **Right subject:** Which principal/workload can call the operation? Are roles shared across dev/staging/prod?
3. **Right data:** Does the signing/decrypting service check tenant permissions, approval state, and object authorization before calling KMS?
4. **Right boundary:** Can the private key be non-exportable? If export is required, who can read it and where do copies reside?
5. **Right protocol:** Are RSA-OAEP/RSA-PSS, ECDSA/Ed25519, and ECDH/X25519 used for their exact purposes and parameters? Do verifiers check algorithms and key trust?
6. **Right lifecycle:** Are active/retire/disable/destroy states, cryptoperiods, rotation schedules, and historical verify/decrypt paths in place?
7. **Right admin separation:** Is runtime Sign/Decrypt separated from key policy admin, rotation, and key destruction permissions?
8. **Right auditing:** Are key ID, action, principal, request ID, timestamp, and business approval logged without leaking keys/credentials?
9. **Right monitoring:** Are rate limits and anomaly detection active for Sign/Decrypt spikes, grant changes, and policy edits?
10. **Right incident response:** Are plans ready to rotate keys, update JWKS/certificates/trust, assess affected data/signatures, and migrate prior to destruction?

## 17. Self-Check Questions

**1. When a private key is in KMS and marked non-exportable, can we assume it will never be abused?**  
No. Key material stays hidden, yet an attacker controlling an identity granted `Sign` or `Decrypt` can still invoke unauthorized operations. Protect IAM, key policies, workloads, and business checks.

**2. Why not use a single RSA private key to both sign JWTs and unwrap DEKs?**  
The two purposes have different schemes and access permissions. Sharing a key widens compromise blast radius, complicates audits/rotation, and increases wrong-algorithm risks. Separate keys by purpose and use appropriate padding/algorithms.

**3. Does a certificate with EKU `serverAuth` automatically block signing documents with its private key?**  
No. EKU is interpreted by certificate verifiers per protocol/policy; signing APIs in software or HSMs still require separate policies to block off-purpose signing.

**4. Can an Ed25519 private key be used to decrypt data encrypted with an X25519 public key?**  
Not under standard models. Ed25519 is for signing; X25519 is for key agreement. Never arbitrarily swap key material between the two algorithms.

**5. If a JWT signing private key is rotated while keeping the old public key in JWKS, can forged tokens signed with the old key still be accepted?**  
Potentially yes, if verifiers still trust the old public key and tokens pass other checks. Upon compromise, decide to cut trust/revoke tokens appropriately; routine rotation can use controlled overlap periods.

**6. Does destroying an unwrap private key make already-encrypted data safer?**  
Destroying the key prevents future system usage, yet does not revoke already-leaked key bytes or exfiltrated plaintext. If no key remains to unwrap old DEKs, legitimate data can become undecryptable; plan migration and retention first.

**7. Does a valid digital signature prove an invoice was approved?**  
A signature confirms the message was unaltered and created using the private key matching a trusted public key, under secure algorithm assumptions. Whether the invoice **was approved** is a business condition that must be validated, included in the signed content/evidence, and verified per workflow.

## 18. Key Takeaways

**Restricting private key usage means enforcing controlled cryptographic capability and access permissions**, not merely hiding key bytes. Digital signing private keys, RSA-OAEP decryption private keys, and ECDH key-agreement private keys have **distinct roles, algorithms, lifetimes, and risks**. Certificate Key Usage/EKU, KMS key specs/policies, IAM, and business authorization are mutually reinforcing layers.

To protect keys across the entire lifecycle of **generation, provisioning, storage, usage, rotation, revocation, and destruction**, prioritize **minimizing private-key exportability, letting only the right principal call the right operation, scoping data/context, separating admin roles, auditing, and planning key replacement**. KMS/HSM keeps and executes keys inside a controlled boundary; the application must still decide **who is permitted to sign or decrypt what**. This design reduces both the risk of **key material compromise** and **abuse of a key that was never exported**.
