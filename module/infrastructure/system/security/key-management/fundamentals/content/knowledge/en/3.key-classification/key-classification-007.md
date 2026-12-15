# Signing Key

Within the **Key Classification** chapter of module **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, a **signing key** is a key used to **create cryptographic signatures** to protect integrity and support origin authentication of messages, documents, or software. In **asymmetric digital signatures**, the signing key is typically the **private key**, while the corresponding public key is used to verify signatures. A signing key differs from an **encryption key** used to keep content confidential.

Managing signing keys is an especially sensitive part of the cryptographic key lifecycle: if a signing key is stolen or abused by a workload holding signing permissions, an attacker can produce content that *appears validly signed*. This lesson connects asymmetric cryptography, digital signatures, KMS/HSM, version management, access control, auditing, rotation, revocation, and destruction to design systems that protect signing keys.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain signing key, verification key, signing key pair, digital signature, and the role of hash algorithms during signing/verification.
- Distinguish **asymmetric digital signatures** from **symmetric MAC/HMAC** and from **encryption**.
- Select and use common algorithm families such as RSA-PSS, ECDSA, and Ed25519 per applicable protocols and policies.
- Explain how to manage signing keys using **KMS/HSM**, IAM, certificates/JWKS, key identifiers, auditing, and signing operation controls.
- Design workflows for rotation, retiring signing capability, revocation, and preserving verification of historical signatures.

## 2. What Is a Signing Key?

With asymmetric digital signatures, the system generates a mathematically linked key pair:

| Component | Role | Management Principle |
| --- | --- | --- |
| **Private signing key** | Creates a signature over a message or a canonical representation of the message. | Keep secret, grant access only to signing principals; prefer storing in KMS/HSM or appropriate secure hardware. |
| **Public verification key** | Checks whether a signature matches the message and private key. | Can be published, but must be authenticated as belonging to a specific identity/issuer and still trusted. |
| **Digital signature** | Cryptographic proof generated from the message and private key. | Must be stored/transmitted with appropriate metadata (algorithm, key ID, context, format) and checked with a trusted public key. |

For example, an authentication token issuer signs login tokens with its private key; an API receiving tokens verifies them with the corresponding public key. The API **does not need the private key** and should accept public keys only from configured trusted issuers.

Signing keys can sign various artifacts: JWTs, software releases, electronic documents, transaction requests, audit events, or inter-service messages. However, **a valid signature does not automatically prove the content is truthful, the action was consented to by the user, or the signer was authorized to perform the action**. Applications must still verify identity, context, and business policy.

### 2.1. What Do Digital Signatures Protect?

Digital signatures are designed to provide:

1. **Integrity:** altering the signed message causes signature verification to fail, within the algorithm's security guarantees.
2. **Key-based origin authentication:** verification demonstrates that the signature matches the private key corresponding to the public key used for checking.
3. **Basis for accountability:** when combined with key-to-identity binding, signing approvals, timestamps, and reliable logs, signatures support event traceability.

"Non-repudiation" is often mentioned in digital signature theory, yet real-world legal proof or attribution also depends on private key controls, certificate issuance procedures, signing timestamps, transaction context, and applicable regulations. A signing key shared by many users or services makes proving who directly requested a specific signature difficult.

Digital signatures **do not encrypt content**. Anyone holding a signed token or document can still read its data unless encrypted separately. When confidentiality is needed, pair with an appropriate encryption mechanism; never treat signing as "encrypting with a private key."

## 3. Distinguishing Signing Keys, Encryption Keys, and HMAC Keys

These are three cryptographic purposes that are frequently confused:

| Key Type | Primary Operation | Who Holds the Secret? | Primary Guarantee |
| --- | --- | --- | --- |
| **Asymmetric signing key** | Private key signs; public key verifies. | Only the signing side holds the private key. | Integrity and origin authentication against a trusted public key. |
| **Encryption key** | Encrypts/decrypts data; can be symmetric or asymmetric. | Depends on the encryption model. | Data confidentiality; modes such as AEAD also provide ciphertext authentication. |
| **MAC/HMAC key** | Same secret key generates and checks message authentication codes. | Both MAC creator and MAC verifier must hold or have access to the shared secret. | Integrity and authentication among key-sharing parties; **cannot distinguish which party created the MAC**. |

Some documentation or APIs call an HMAC key a "signing secret," such as a "webhook signing secret." This phrasing is common **yet does not turn HMAC into an asymmetric digital signature**. Whenever recipients must be able to verify **without having the ability to forge new signatures**, asymmetric signatures are a better fit.

Key types should have **separate purposes and permissions**. Never use a signing private key as an AES key; never feed a data-encrypting DEK into an HMAC for another protocol just because it is a "secret"; never misuse a signing key pair for decryption unless the algorithm and protocol are explicitly designed for it.

## 4. How Are Signatures Created and Verified?

Conceptual flow:

```mermaid
flowchart TD
    A["Message to sign"] --> B["Select algorithm and canonical byte representation"]
    B --> C["Authorized signing service"]
    C --> D["Private signing key in KMS/HSM or keystore"]
    D --> E["Create signature"]
    E --> F["Message + signature + metadata"]
    F --> G["Recipient retrieves trusted public key"]
    G --> H["Verify signature over exact signed bytes"]
    H --> I{"Signature valid?"}
    I -->|"No"| J["Reject"]
    I -->|"Yes"| K["Verify permissions, context, expiry, business rules"]
    K --> L{"All checks pass?"}
    L -->|"Yes"| M["Accept"]
    L -->|"No"| J
```

Internally, many signature algorithms compute a cryptographic hash of the message as part of their design. However, **never pre-hash manually and then pass that to a message-signing API** unless required by the API contract; some APIs sign the full message, while others expect a precomputed digest. Picking *message* vs. *digest* mode incorrectly causes verification failures or protocol violations.

For structured data, both sides must agree on **the exact bytes being signed**. Two JSON payloads with identical meaning but differing whitespace or field order yield different signatures if raw byte strings are signed directly. Protocols may define their own signing input construction (such as JWS), or require data *canonicalization* and consistent character encoding prior to signing.

Another risk is **cross-protocol misuse**: reusing the same signing key across two message types allows a valid signature in one context to be reinterpreted in another. Mitigate this by separating keys by purpose and embedding *domain separation* (such as protocol version, message type, service identity) into the signed bytes in a consistent format.

## 5. Common Signing Key Algorithms

| Algorithm Family | Key Pair and Signing Method | Strengths and Notes |
| --- | --- | --- |
| **RSA-PSS** | RSA private key signs, RSA public key verifies with PSS padding and hash. | Used in many enterprise systems; choose key length and PSS parameters per policy/protocol, ensuring signing and verification configs match. |
| **RSA PKCS#1 v1.5 signature** | E.g., RS256 in JWS uses RSA PKCS#1 v1.5 with SHA-256. | Common for legacy interoperability; not equivalent to RSA-PSS and never silently interchangeable in tokens. |
| **ECDSA** | Elliptic-curve private key signs, public key verifies; e.g., P-256 with SHA-256. | Relatively compact keys and signatures; per-signature ECDSA nonce generation must be secure, never reused or leaked. |
| **Ed25519 (EdDSA)** | Signature algorithm over Edwards25519 curve. | Clean interface, compact signatures, deterministic signing design; still requires standard libraries, key lifecycle, and access controls. |

No algorithm automatically solves authorization or private-key protection. Selection depends on protocol standards, security level, KMS/HSM capabilities, verifier ecosystem, compliance, and software lifecycle.

**Special note on ECDSA:** if the per-signature nonce repeats or is predictable, the private key can potentially be recovered. Use vetted implementations, appropriate RNGs, or standardized deterministic signing; never implement ECDSA yourself. For Ed25519, never assume the same key material can be reused for X25519 or key exchange; separate purposes and transformations must be evaluated independently.

### 5.1. Java JCA Example: Signing and Verifying with Ed25519

The following Java 17 example demonstrates only the core principle: generating an ephemeral key pair in memory, signing a UTF-8 string, and verifying it. In production, private keys must be managed through a keystore, KMS/HSM, or equivalent mechanism rather than generating a fresh long-term key on each run.

```java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.Signature;
import java.util.Arrays;

public class SigningKeyDemo {
    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("Ed25519");
        KeyPair keyPair = generator.generateKeyPair();

        byte[] message = "transfer=123;amount=1000".getBytes(StandardCharsets.UTF_8);

        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(keyPair.getPrivate());
        signer.update(message);
        byte[] signature = signer.sign();

        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(keyPair.getPublic());
        verifier.update(message);

        System.out.println("Valid signature: " + verifier.verify(signature));

        // Modifying the message after signing must cause verification to fail.
        byte[] changed = "transfer=123;amount=9000".getBytes(StandardCharsets.UTF_8);
        verifier.initVerify(keyPair.getPublic());
        verifier.update(changed);
        System.out.println("Valid after change: " + verifier.verify(signature));

        // Never log private keys or sensitive bytes.
        Arrays.fill(message, (byte) 0);
        Arrays.fill(changed, (byte) 0);
    }
}
```

Expected output is `true` for the original message and `false` for the modified message. This is a **functional example**, not a complete transaction flow: a production system must canonicalize messages, determine signer authority, prevent replays, validate certificates/trust, track key history, and log audits.

When an application calls **KMS Sign** to create a signature, the KMS may require a message or digest, a key ID, and an allowed signing algorithm. Exact parameters and supported algorithms depend on the provider. Use the KMS/HSM SDK per its documentation; never assume Java `Signature` can always obtain an exportable `PrivateKey` object from a KMS.

## 6. Where to Store Signing Keys: KMS, HSM, and Keystores

### 6.1. Keeping Private Keys in KMS/HSM Where Appropriate

For critical signing keys, architectures typically grant applications **permission to request signing operations**, while private key material remains under KMS/HSM control.

```mermaid
sequenceDiagram
    participant App as Issuing Application
    participant IAM as Policy/IAM
    participant KMS as KMS/HSM
    participant Verify as Verifier
    App->>KMS: Sign(keyId, message or digest, algorithm)
    KMS->>IAM: Check identity and Sign permission
    IAM-->>KMS: Allow or deny
    KMS->>KMS: Sign using managed private key
    KMS-->>App: Signature and API-specific metadata
    App-->>Verify: Message + signature + key ID
    Verify->>Verify: Select public key from trusted source
    Verify->>Verify: Verify signature and check policy
```

Necessary controls include:

- **Non-exportable** where supported by KMS/HSM and required by policy: the private key is generated/stored inside a protected boundary, and APIs disallow downloading key material.
- **Least privilege:** issuing services have `Sign` permission only on necessary keys; policy administrators, rotation operators, and verification services hold separate permissions.
- **Separation of duties:** permissions to create keys, modify policies, sign, disable/delete keys, and recover keys are not granted by default to the same identity.
- **Context constraints:** separate keys by environment, tenant, or purpose; consider pre-`Sign` checks on document type, requester, transaction, and rate limits.
- **Auditing and alerting:** log workload identity, key ID, algorithm, timestamp, request count, outcome, and request ID; alert on signing spikes or anomalous policy edits.

KMS/HSM protects **private key material**, yet cannot independently validate whether content submitted for signing is legitimate. If a workload with signing permissions is compromised, an attacker can invoke the `Sign` API to create valid signatures without ever extracting the private key. Therefore, control **signing inputs, business approval steps, and workload identities**.

### 6.2. Distributing Public Keys and Checking Trust

Public keys can be shared directly, via JWKS, X.509 certificates, or a key registry. What matters is that the verifier knows **why** the key is trusted: pre-configured trusted public keys/fingerprints, verified issuer/certificate and trust chain, or an authenticated distribution mechanism.

**Key ID (`kid`) is a lookup hint, not proof of identity.** Verifiers must never fetch arbitrary URLs or files pointed to by a `kid` inside untrusted input. With JWS/JWT, look up only within a JWKS bound to an allowed issuer and verify algorithm, `iss`, `aud`, `exp`, `nbf`, and business policy. Never let an untrusted header's `alg` field dictate which algorithm or key type is accepted.

## 7. Signing Key Lifecycle

Signing keys must follow **generation, provisioning, storage, usage, rotation, revocation, and destruction**, with one crucial difference from encryption keys: **historical data may still need signature verification long after the private key is retired**.

| Stage | Activities | Key Controls |
| --- | --- | --- |
| **Policy setup** | Define signing purpose, algorithm, owner, signer scope, and validity period. | Never share keys across sensitive purposes; define who can sign and approve. |
| **Key generation** | Generate key pair via CSPRNG/approved algorithm or inside KMS/HSM. | Protect private key; register key ID, metadata, export policy. |
| **Activation / provisioning** | Grant workload identity `Sign` permission; publish public key via trusted channel. | Separate signing from admin/delete permissions; bind public key to issuer. |
| **Usage** | Define signed bytes, validate signing content, create signature, log audit. | Check policy and context before signing; protect against replay if protocol requires. |
| **Rotation** | Create new private/public key, route new signing operations to the new key. | Maintain old signature verification as long as needed; update `kid`/certificates/JWKS. |
| **Retire / suspend signing** | Block new signing with the old key, potentially retaining public key for verification. | Confirm signers no longer hold `Sign` on old key; enforce policy cutoffs. |
| **Revocation / incident** | Upon suspected leak or abuse: halt signing, investigate, rotate keys, and notify verifiers. | Identify potentially forged signatures; revoke certificates if PKI-backed, update trust lists. |
| **Archival / destruction** | Remove private key per policy when no longer needed; keep evidence and public keys for verification if needed. | Account for certificates, timestamps, audit records, and long-term evidence. |

### 7.1. Rotation Is Not Renaming a Key

An example of JWT key rotation:

```text
Day 1:
  keyId = "auth-sign-2026-01"
  old private key -> signs new tokens
  old public key  -> verifies tokens

Day 2, start rotation:
  keyId = "auth-sign-2026-06"
  new private key -> signs new tokens
  new public key + old public key -> verify tokens by kid

After old tokens expire and appropriate clock-skew/caching margin passes:
  old public key can be unpublished per policy
  old private key remains prohibited from signing again
```

How long the old public key is retained depends on **token/artifact lifetime, verifier caching, clock skew, and historical lookup requirements**. For legal documents or long-lived signed archives, historical verification needs additional evidence such as certificate status and trusted timestamps; you cannot rely solely on the newest public key.

If a private key is compromised, **do not wait for old tokens to expire before acting**: consider invalidating active sessions, rejecting affected tokens/claims, revoking certificates or updating trust mechanisms, and assessing impact on signed actions. You cannot "recall" already-distributed signatures merely by deleting the private key from a server.

### 7.2. Revoking a Signing Key vs. Destroying a Key

- **Disable/retire:** revokes new signing privileges for the old private key; many systems can still verify previously issued signatures.
- **Certificate revocation:** announces a certificate is no longer trusted via PKI mechanisms (such as CRL/OCSP where used).
- **Key destruction:** removes private key material and controlled copies to stop further signing; can impact signing system recovery if performed prematurely.
- **Historical verification:** requires retaining public keys/certificates, signing-time evidence, and trust-status records through the end of the retention period.

Key ID, version, status, and related certificate details must be recorded to trace which key created a signature and when.

## 8. Real-World Scenario: Signing Software Releases

A Java team builds `application.jar`, creates a release, and signs a **manifest containing artifact hashes** using a production-specific signing key. The deployment pipeline verifies the signature and checks hashes before allowing execution.

```text
Approved build pipeline
    -> produce artifact and canonical manifest
    -> compute SHA-256 of artifact
    -> verify release authorization / approvals
    -> request KMS/HSM to sign manifest
    -> publish (artifact, manifest, signature, keyId)
                                      |
Deploy pipeline                          v
    -> fetch public key from trusted registry
    -> verify manifest signature
    -> check hash of actual artifact
    -> verify policy: publisher, version, environment, anti-rollback
    -> deploy only if all checks pass
```

Distinguish **a valid signature** from **a trustworthy deployable artifact**. A compromised build pipeline can sign a malicious artifact with a legitimate key if build steps, code review, provenance, and release approvals are uncontrolled. Signatures guarantee the artifact/manifest was not modified after signing and identify the signing key, yet do not prove the source code itself is safe.

A clean permission design:

| Component | Necessary Permissions | Permissions to Deny |
| --- | --- | --- |
| Approved release pipeline | Call `Sign` on production key per policy. | Export private key, change key policy, delete key. |
| Deployment host | Read authenticated public key, verify signature and hash. | Call `Sign` or administer private key. |
| KMS operations team | Create/rotate/disable per approval workflow. | Arbitrarily publish artifacts outside the pipeline. |
| Audit team | View metadata, signing events, policy edits, rotations. | Obtain private key or sign on behalf of applications. |

If the production signing key is compromised, stop using it for new signatures, issue a replacement key and update trust stores, investigate potentially unauthorized signed artifacts, and establish revocation/blocking procedures for malicious versions per the distribution model. Merely creating a new `keyId` while reusing the old private key **does not remediate the incident**.

## 9. Mistakes to Avoid

| Mistake | Risk | Remediation |
| --- | --- | --- |
| Storing private signing keys in Git, `.env` files baked into images, logs, or crash dumps. | Copied and used to forge signatures. | Use KMS/HSM or proper keystores; avoid unnecessary exports, monitor for leaks, and rotate if exposed. |
| Giving applications and admin accounts combined sign, delete, and policy-edit permissions. | Hard to limit blast radius and hard to audit. | Least-privilege IAM, separation of duties, and change approvals. |
| Reusing one private key across JWTs, documents, and release artifacts. | One system's incident compromises multiple protocols. | Separate keys by purpose, environment, or tenant appropriately. |
| Trusting `kid` or `alg` inside tokens without binding issuer/algorithm. | Wrong key selection, forged token acceptance, or algorithm confusion. | Look up trusted JWKS, pin allowed algorithms/issuers, validate claims and signatures. |
| Implementing unsafe ECDSA nonce handling. | Private key can potentially be deduced across multiple signatures. | Use vetted libraries; never write signing math yourself. |
| Signing uncanonicalized JSON while verifiers serialize bytes differently. | Verification failures or verifying the wrong context. | Specify signing input, canonicalization, and encoding clearly. |
| Verifying signature while skipping permissions, expiration, or replay checks. | Stale or out-of-scope requests still get accepted. | Validate claims, nonces/timestamps, audience, business permissions, and state. |
| Deleting the old public key immediately upon rotating private keys. | Valid older tokens or historical documents become unverifiable. | Retain old verification material for the policy-defined window. |
| Calling HMAC an "HMAC signature" and claiming non-repudiation. | Any party holding the shared secret can generate the MAC. | Distinguish symmetric MACs from asymmetric digital signatures. |
| Assuming an HSM private key means the signing API cannot be abused. | Compromised authorized workloads can sign arbitrary data. | Control inputs, business policies, audits, quotas, and alerts. |

## 10. Pre-Deployment Checklist for Signing Keys

1. **Purpose:** What objects does the signing key sign? Are keys separated across JWTs, releases, documents, and environments?
2. **Algorithm:** Are signature algorithm, key length, protocol version, and message/digest handling compatible with verifiers?
3. **Generation and protection:** Where is the private key generated, is it exportable, and is there an appropriate backup/recovery policy?
4. **Permissions:** Who can call `Sign`, who administers keys, and who audits? Are both signing requests and signed payloads controlled?
5. **Identification:** How are key ID, version, and certificates/JWKS distributed and bound to trusted issuers?
6. **Abuse prevention:** Are schema, signing input, audience, domain separation, anti-replay, and business approvals enforced when needed?
7. **Rotation:** Can new signatures move to a new key while older signatures remain verifiable for the required duration?
8. **Incident response:** Can you halt signing, replace keys, revoke certificates/trust, identify affected signatures, and notify verifiers?
9. **Auditing:** Are signing events and permission/key policy changes logged without exposing private keys, secrets, or sensitive content?
10. **Destruction:** Have historical verification dependencies, private key copies, and evidence retention policies been checked before destruction?

## 11. Self-Check Questions

1. Why does a JWT verification API only need a public key, whereas a token-issuing API must protect a private key? What happens if the private key leaks?
2. Both HMAC and asymmetric digital signatures verify integrity; why doesn't HMAC prove on its own which specific party created a message?
3. Why is a valid Ed25519 or RSA-PSS signature alone insufficient to authorize a money transfer?
4. If a system rotates its signing key today, what information do tokens or documents signed yesterday need to remain verifiable?
5. A KMS/HSM prevents exporting the private key, yet a workload with `Sign` permission is compromised. What layers of protection would you design to limit unauthorized signatures?
6. How does certificate revocation differ from private key destruction, and what must a verifier do upon receiving revocation information?

**Remember:** A signing key is a high-power asset because it creates signatures trusted by other systems. Protecting a signing key properly requires controlling **the private key, signing request permissions, signed payloads, public key trust, and the entire lifecycle**; algorithm strength is only one part of a secure design.
