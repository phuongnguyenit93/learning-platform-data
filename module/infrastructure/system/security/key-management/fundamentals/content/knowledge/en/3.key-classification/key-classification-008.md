# Verification Key

## 1. What Is a Verification Key?

A **verification key** is a key used to check whether a **digital signature** is valid for a specified message and algorithm. In common asymmetric digital signature schemes, the verification key is the **public key** corresponding to the **signing private key**.

Suppose an invoicing service signs a document with its private key. The invoice-receiving service does not need to know the private key; it uses a trusted verification key to confirm that the signature matches the invoice content and a recognized key pair. If the invoice changes after being signed, signature verification must fail.

This concept belongs to the **Key Classification** chapter in module `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS`. Understanding verification keys connects asymmetric cryptography, digital signatures, key distribution, certificates, KMS/HSM, key lifecycle, rotation, access control, and auditing. A verification key generally **does not need to be kept secret**, yet its **authenticity, integrity, and trust scope must always be verified** before use.

After this lesson, you will be able to:

- Distinguish verification keys from signing keys, encryption keys, authentication secrets, and certificates.
- Explain the `sign` and `verify` workflow along with the limits of signature verification results.
- Select and manage verification keys from a trusted key registry, X.509 certificates, or JWKS.
- Design key transitions when a system rotates signing keys while still needing to verify older signatures.
- Implement Ed25519 verification in Java and identify common mistakes when verifying JWT/JWS.
- Identify governance, auditing, and incident response controls when a verification key is substituted or a signing key is compromised.

## 2. How Does a Verification Key Work?

In an asymmetric digital signature scheme, the process typically has three steps:

1. **Key generation:** generate a key pair consisting of a private key `sk` and a public/verification key `pk` using an approved cryptographic mechanism.
2. **Signing:** the issuer uses `sk` and message `M` to produce a signature `σ`.
3. **Verification:** the recipient uses `pk`, `M`, and `σ` to return true or false.

Expressed generally:

\[
(pk,sk) \leftarrow \operatorname{KeyGen}()
\]

\[
\sigma \leftarrow \operatorname{Sign}(sk,M)
\]

\[
\operatorname{Verify}(pk,M,\sigma) =
\begin{cases}
\text{true} & \text{if the signature is valid}\\
\text{false} & \text{if the signature is invalid}
\end{cases}
\]

In practical designs, signing and verification must also agree on the **algorithm**, message encoding, *domain separation* if used by the scheme, and signature format. Not all signing algorithms require the application to hash the message manually; for example, Ed25519 APIs typically take raw message bytes directly and follow the specification.

```mermaid
sequenceDiagram
    participant S as Signer
    participant H as KMS/HSM or private key store
    participant R as Verifier
    participant T as Trusted verification key source
    S->>H: Request signature on message M
    H-->>S: Signature sigma
    S-->>R: M + sigma + key identifier
    R->>T: Fetch public key for trusted identity
    T-->>R: Verification key pk
    R->>R: Verify(pk, M, sigma)
    R-->>S: Accept or reject per policy
```

The verification path requires no access to the private key. The private key can remain inside a KMS/HSM with material export disabled. The public key can be replicated and distributed more broadly, provided recipients can verify it genuinely belongs to the entity the system intends to trust.

### 2.1. What Does `verify = true` Prove?

A **cryptographically valid** result proves that the signature matches the message, algorithm, and chosen verification key. Under the signature scheme's security assumptions, this provides evidence of **integrity** and that the signature was produced by an entity authorized to use the matching signing private key.

However, `verify == true` **does not automatically prove**:

- That the chosen public key actually belongs to the person or service the application expects.
- That whoever holds the private key is necessarily the legitimate owner; the private key may have been stolen.
- That the signer is **authorized** to perform the business action or issue this type of data.
- That the certificate, token, or permission is still valid at the time of use.
- That the message is fresh, not *replayed*, not expired, or not revoked.
- That the content is business-truthful; a valid signature can still sign false information.

Consequently, real workflows must combine **signature verification**, **identity/trust-chain verification**, **policy checks**, and **business validation**.

## 3. How Does a Verification Key Differ from Other Keys?

| Object | What Is It Used For? | Must It Be Kept Secret? | Who Needs to Use It? |
| --- | --- | --- | --- |
| **Signing private key** | Creates digital signatures | **Yes**; must be strictly protected | Authorized signer or signing service |
| **Verification public key** | Checks digital signatures | Usually **no** | Recipients, verifiers |
| **Public encryption key** | Encrypts data for the private-key holder to decrypt | Usually **no** | Data senders |
| **Private decryption key** | Decrypts data encrypted with the matching public key | **Yes** | Authorized recipient |
| **HMAC key** | Generates and checks MACs using the same shared secret | **Yes** | Parties sharing the secret |
| **KEK** | Wraps or protects data keys (DEKs) | **Yes** | KMS/HSM and authorized services |
| **DEK** | Directly encrypts/decrypts data symmetrically | **Yes** | Authorized data-processing components |

The word *verification* is sometimes used broadly to refer to **MAC/HMAC** checking. In that case, the "verification key" is a **shared secret**, not a public key. This lesson focuses primarily on **asymmetric digital signature verification keys**; identify the exact mechanism in use to avoid applying the wrong policies.

### 3.1. Digital Signatures and HMAC Are Not Equivalent

- With **asymmetric digital signatures**, verifiers hold a public key without holding the ability to sign. This fits scenarios where many parties must verify a single issuer.
- With **HMAC**, any party holding the shared secret to verify a MAC can also generate valid MACs. HMAC suits message authentication among parties sharing a secret, yet provides no separation between signing and verifying privileges like asymmetric signatures.

For example, a software update service can allow millions of devices to verify signatures with an embedded or trusted-channel-distributed public key. You should never ship a single shared HMAC secret to every device if only the vendor should be able to sign: any single device leaking the shared secret compromises the entire system.

### 3.2. Verification Key, Certificate, and Trust Anchor

A **verification key** is the public key material used in the cryptographic operation. An **X.509 certificate** is a data structure containing a public key, subject identity, validity period, intended usage, and the issuing CA's signature.

A **trust anchor** is a key or certificate trusted by the system via configuration/policy. A public key extracted from a certificate is considered trusted only after the system evaluates the certification path and related constraints. If an application loads an arbitrary certificate and uses its public key to verify an attached signature, a passing `verify` still **does not confirm** the sender's identity.

Distinguish clearly:

```text
Verification key: public key bytes + appropriate algorithm/interpretation
Certificate:      public key + subject info + validity + CA signature + extensions
Trust anchor:     key/certificate configured to terminate the trust chain
Key identifier:   label for locating a key (e.g., kid); does not itself prove trust
```

## 4. Common Verification Key Algorithms

| Signature Scheme | Verification Key | Key Considerations |
| --- | --- | --- |
| **RSA-PSS** | RSA public key | Match hash, MGF1, salt length, and approved parameters; do not confuse with RSA encryption. |
| **ECDSA** | Elliptic-curve public key | Match curve, hash, and signature encoding; never mix DER and raw `r || s` indiscriminately. |
| **Ed25519** | Ed25519 public key | Requires library/API supporting Ed25519 and exact public key format; do not treat Ed25519 as ECDSA. |
| **Ed448** | Ed448 public key | Support and suitability depend on ecosystem, libraries, and business requirements. |

Algorithm selection must follow an **approved cryptographic catalog**, interoperability requirements, security strength, environment, and governance capabilities. There is no universal rule that one algorithm is always the sole choice for every system.

Important details:

- **RSA-PSS** differs from RSA PKCS#1 v1.5 signatures in padding and verification configuration; never accept both interchangeably merely because both use an RSA public key.
- **ECDSA** requires signatures in the exact encoding expected by the verifier. For example, JWS `ES256` and certain Java APIs represent signatures differently.
- **Ed25519** and **Ed25519ph** must not be conflated. Never pre-hash content yourself and feed the hash to a pure Ed25519 API if the protocol specifies signing the original message.
- **Algorithm and key purpose** must be governed by trusted configuration/policy; never let sender-controlled metadata automatically enable weak or unintended algorithms.

## 5. How Are Verification Keys Distributed and Trusted?

Because a verification key is a public key, **confidentiality** is typically not the primary security goal. The primary goal is preventing attackers from **substituting** a legitimate public key with one they control.

Suppose an API accepts:

```json
{
  "message": "pay:1000000:account-123",
  "signature": "<signature>",
  "publicKey": "<any-public-key-supplied-by-caller>"
}
```

If the API uses the request's `publicKey` directly for verification and treats `verify == true` as proof the company signed it, an attacker can generate their own key pair, sign any message, and supply their own public key. The cryptographic math succeeds, yet **the trust model is broken**.

### 5.1. Ways to Implement a Verification Key Source

| Approach | Suitable Cases | Management Requirements |
| --- | --- | --- |
| **Pin public key** in trusted config/releases | Systems with few signers, devices, stable configs | Protect update channel; plan rotation and key rollover. |
| **Trusted key registry** | Multiple versions, services, tenants, or issuers | Bind keys to identity, algorithm, purpose, state, and admin permissions. |
| **X.509 certificates + PKI** | TLS, document signing, organizations with certificate hierarchies | Validate certificate path, expiry, subject/SAN names, key usage, and revocation per policy. |
| **JWKS** | JWT/JWS systems, OpenID Connect, or multi-verifier architectures | Fetch keys from an endpoint published by a trusted issuer; manage caching, key rollover, and `kid`. |
| **KMS/HSM Metadata API** | Systems using key management services for signing | Authenticate API calls, validate source and key-to-purpose mapping. |

**TLS protects the transport channel**, yet an arbitrary HTTPS endpoint does not automatically become a trusted key source. The list of issuers, trust anchors, JWKS URLs, pinned public keys, or key registries must be configured by authorized administrators and updated through controlled workflows.

### 5.2. Authenticity and Integrity of Public Keys

Verification keys can be stored in a database or config file, provided you:

1. Protect **write/update permissions** using IAM and approval workflows.
2. Bind keys to **issuer/tenant**, purpose, algorithm, and validity windows.
3. Record **versions** or fingerprints for traceability.
4. Ensure keys are loaded from trusted sources without unauthorized replacement.
5. Coordinate synchronized rotation between signers and verifiers.

A fingerprint is meaningful only if the reference fingerprint itself came from a **trusted source**. Hashing an attacker-supplied public key still validates only the attacker's key.

## 6. Secure Signature Verification Workflow

General verification flow for a signed message or artifact:

```mermaid
flowchart TD
    A["Receive message + signature + metadata"] --> B["Identify expected issuer and artifact type"]
    B --> C["Select trusted key registry/PKI/JWKS"]
    C --> D{"Found matching verification key?"}
    D -- No --> X["Reject"]
    D -- Yes --> E{"Key still allowed for verification?"}
    E -- No --> X
    E -- Yes --> F["Check matching algorithm and format"]
    F --> G["Verify signature over exact signed bytes"]
    G --> H{"Signature valid?"}
    H -- No --> X
    H -- Yes --> I["Check expiry, audience, permissions, anti-replay..."]
    I --> J{"Meets application policy?"}
    J -- No --> X
    J -- Yes --> K["Accept"]
```

Key steps:

**Step 1 — Determine who is authorized to sign.** For example, purchase orders should only be accepted if signed by `orders-issuer-prod`, not just any public key that mathematically verifies a signature.

**Step 2 — Select a trusted key source.** Retrieve the public key from a key registry, configured issuer JWKS, or validated certificate chain. `kid` metadata merely selects a key within this trusted set.

**Step 3 — Match key purpose and algorithm.** A key used for TLS is not automatically approved for transaction signing. Enforce exact alignment of algorithm, structure, and signature encoding with the protocol.

**Step 4 — Verify the exact bytes that were signed.** For JSON messages, differences in whitespace, field ordering, accents, Unicode normalization, or serialization alter bytes. The protocol must define canonicalization or signing input construction clearly; never reconstruct content differently.

**Step 5 — Check context.** A valid signature does not replace checking `issuer`, `audience`, `expiration`, tenant, operation permissions, transaction ID, or replay protection.

**Step 6 — Log results and handle errors safely.** Distinguish format errors, unknown keys, disallowed keys, invalid signatures, and policy-failing claims. When returning external errors, avoid leaking sensitive details; log audit metadata without logging private keys or secret payloads.

### 6.1. Verifying a Signature Is Not Verifying the Caller

A document validly signed by organization A's key proves the signature corresponds to A's key per the trusted source, assuming A's private key is controlled. It **does not automatically confirm** that the caller submitting the document belongs to A, that this submission is authorized, or that the data remains current.

In transactional APIs, you may need to authenticate the caller via TLS/mTLS/OAuth or another mechanism while also verifying the payload signature for integrity and origin. The two checks mitigate different threats.

### 6.2. X.509 Certificates: Signature Verification Is Only Part of the Job

If the verification key comes from a certificate, the system may need to verify:

- The certification path terminates at a trusted trust anchor.
- Signatures on all certificates in the chain and CA/basic constraints.
- Certificate validity periods against policy and evaluation time.
- Subject identity or hostname matching protocol purpose.
- `KeyUsage` / `ExtendedKeyUsage` where applicable to the protocol and certificate.
- CRL, OCSP, or other revocation mechanisms when required by policy.
- Appropriate signature format and purpose, including timestamping evidence for long-lived signatures.

Never assume "certificate not expired" suffices for every signature type. Conversely, never blindly apply a generic TLS check set to every document signature format; each protocol standard dictates its mandatory checks.

## 7. Verification Keys in JWT/JWS

A JWS-signed JWT typically carries a header such as:

```json
{
  "alg": "RS256",
  "typ": "JWT",
  "kid": "issuer-signing-v3"
}
```

`kid` is a **key identifier** helping the verifier select a verification key. It is not proof of identity and is **untrusted until the signature passes verification**. The JWS header may only guide **lookup within an already-allowed key set and algorithms**, never expand the list of trusted sources or conditions.

Secure JWT workflow:

1. Determine the **expected issuer** from configuration or protocol context; never trust an arbitrary URL from the token.
2. Select the exact **JWKS endpoint** or key registry bound to that trusted issuer.
3. Permit only the algorithms configured for that issuer; reject `alg=none` or any algorithm outside the allowlist.
4. Look up `kid` within the trusted key set; never pass it directly into file paths, SQL queries, or URLs.
5. Verify the signature per the JWS specification, including signing input and signature format.
6. Validate `iss`, `aud`, `exp`, `nbf`, token type, scope/role, tenant, and required application conditions.
7. Maintain a JWKS caching and rollover policy so valid legacy tokens continue verifying during transition windows.

### 7.1. Algorithm Substitution Attack Example

Suppose a system uses an RSA public key to verify `RS256` tokens, yet misconfigures its library to allow switching to HMAC merely because the token header declares another algorithm. In a flawed verifier design, an attacker can exploit **key-type misuse across algorithms** to forge tokens that the system accepts.

The critical defense is **binding issuer → allowed algorithms → matching key type**, configuring the verification library strictly, and testing tokens carrying unapproved algorithms. Never let the token itself dictate which security mechanism the verifier uses.

### 7.2. Public Keys in JWKS Do Not Grant Implicit Trust

A JWKS may publish multiple public keys (e.g., `v2`, `v3`) to support rotation. However, **the JWKS must belong to a trusted issuer** and be fetched via an approved channel/configuration. Never honor `jku`, `x5u`, or arbitrary key-loading locations inside tokens as trust sources, as that can enable unintended endpoint requests or public key substitution.

If a token bears a non-existent `kid`, the verifier must follow a clear policy: optionally refresh the key cache from the trusted source under rate limits, then reject if still absent. Avoid brute-forcing every key indefinitely or letting a missing `kid` bypass signature checks.

## 8. Signing Key Rotation and Verification Key Lifecycle

A verification key is usually tied to a specific version of an asymmetric signing key. When private key `sign-v1` is replaced by `sign-v2`, verifiers need public key `verify-v2`, while potentially still needing `verify-v1` to verify previously signed artifacts.

```mermaid
flowchart LR
    P1["Private signing key v1"] -->|Signs before rotation| A["Artifacts signed with v1"]
    P2["Private signing key v2"] -->|Signs new artifacts| B["Artifacts signed with v2"]
    A --> V1["Public verification key v1"]
    B --> V2["Public verification key v2"]
    R["Trusted verifier"] --> V1
    R --> V2
```

Conceptual state table:

| Version State | Private Key: Allowed to Sign New? | Public Key: Allowed to Verify? | Notes |
| --- | --- | --- | --- |
| **PREPARED** | Not yet | Can be pre-distributed for readiness | Lets verifiers fetch the new key before the signer switches versions. |
| **ACTIVE** | Yes | Yes | Period for generating new signatures with the corresponding private key. |
| **VERIFY_ONLY** | No | Yes | Old signing key stops signing new artifacts, yet prior signatures/tokens remain valid. |
| **REVOKED / DISTRUSTED** | No | Rejected per policy | If the private key leaked, evaluate the scope of affected signatures. |
| **RETIRED** | No | No longer used in active flows | Long-term verification evidence may be archived per retention obligations. |

Exact state names depend on products and policies; not every KMS/HSM provides a *verify-only* option at the version level. You may need to manage this state in your **key registry** or application verification layer.

### 8.1. Non-Disruptive Rotation Workflow

1. **Prepare new key pair:** generate private key inside KMS/HSM or proper protected boundary, assign new version.
2. **Distribute new public key:** publish the new verification key to the trusted registry/JWKS. You do not have to switch to signing with it immediately.
3. **Verify verifiers:** confirm verifiers have picked up the new key, accept the right algorithm, and still verify old signatures.
4. **Switch signing key:** begin signing new artifacts with the new private key; attach `kid`/version where the protocol uses it.
5. **Maintain overlap window:** both old and new verification keys coexist in the trusted set while valid legacy signatures remain readable.
6. **Retire old private key from signing:** revoke new signing permissions and decommission the old key per policy.
7. **End support for old version:** once old tokens/signatures and retention rules permit, stop accepting the old version in active verification flows while retaining mandatory long-term verification records.

For example, with 15-minute access tokens, rotating the signing key does not have to invalidate all recently issued tokens immediately. Verifiers can keep the old public key for a corresponding safe window, accounting for clock skew, caches, and revocation policies. For signed legal documents needing verification 10 years later, storage of public keys, certificates, timestamps, and revocation proofs must be engineered separately.

### 8.2. When a Private Signing Key Is Compromised

If a private key leaks, retaining the public verification key **causes no additional secret exposure**, since public keys are already public. The core risk is that attackers can **forge signatures** appearing valid under that key.

An incident response plan should:

- Block the compromised private key/identity from creating new signatures.
- Rotate versions and distribute the new verification key over a trusted channel.
- Revoke affected tokens, certificates, or artifacts via appropriate mechanisms.
- Determine when compromise began, review signing logs, and assess whether legitimate older signatures can be distinguished from forged ones.
- Update the registry, caches, key status, and verification systems per policy.
- Retain audit evidence and fulfill incident notification requirements where applicable.

**Rotation cannot guarantee that old signatures remain trustworthy as they were prior to compromise.** Whether to reject all old signatures, preserve signatures with trusted pre-incident timestamps/evidence, or triage by artifact type depends on your trust model and business obligations.

## 9. Java Example: Verifying an Ed25519 Signature

Java exposes the `Signature` API via the Java Cryptography Architecture (JCA). The following example illustrates verifying an Ed25519 signature with a **trusted-source verification key**, using a JDK supporting Ed25519 (e.g., Java 17+). Ed25519 here is illustrative; production systems must follow organizational cryptographic standards and compatibility needs.

### 9.1. Testing the Mechanism with an Ephemeral Key Pair

```java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.Signature;

public class VerificationKeyDemo {
    public static void main(String[] args) throws Exception {
        // Generate key pair locally for illustration only.
        // Real systems should protect the signing private key in a proper KMS/HSM.
        KeyPairGenerator generator = KeyPairGenerator.getInstance("Ed25519");
        KeyPair pair = generator.generateKeyPair();

        byte[] payload = "invoice:2026-001:amount=100".getBytes(
            StandardCharsets.UTF_8
        );

        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(pair.getPrivate());
        signer.update(payload);
        byte[] signature = signer.sign();

        // Verifier uses the corresponding PUBLIC KEY.
        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(pair.getPublic());
        verifier.update(payload);
        System.out.println("Valid: " + verifier.verify(signature)); // true

        // Changing even a single byte must cause verification to fail.
        byte[] changed = "invoice:2026-001:amount=900".getBytes(
            StandardCharsets.UTF_8
        );

        verifier.initVerify(pair.getPublic());
        verifier.update(changed);
        System.out.println("Tampered: " + verifier.verify(signature)); // false
    }
}
```

This tests the correctness of the sign/verify math; **it does not prove identity** because the key pair was generated in the same program. In operations, the verifier must retrieve the public key from a **configured trusted source**, never directly from the signed request itself.

### 9.2. Verifying Against a Trusted Key Registry

Example defining a class that accepts only Ed25519 and key IDs registered in a governed registry:

```java
import java.security.GeneralSecurityException;
import java.security.PublicKey;
import java.security.Signature;
import java.util.Map;

record TrustedVerificationKey(
    PublicKey publicKey,
    boolean enabledForVerification
) {}

public final class TrustedSignatureVerifier {
    private final Map<String, TrustedVerificationKey> registry;

    // Registry must be loaded from trusted configuration or storage.
    public TrustedSignatureVerifier(
        Map<String, TrustedVerificationKey> registry
    ) {
        this.registry = Map.copyOf(registry);
    }

    public boolean verify(
        String keyId,
        byte[] exactSignedBytes,
        byte[] signatureBytes
    ) throws GeneralSecurityException {
        if (keyId == null || exactSignedBytes == null
                || signatureBytes == null) {
            return false;
        }

        TrustedVerificationKey entry = registry.get(keyId);
        if (entry == null || !entry.enabledForVerification()
                || entry.publicKey() == null) {
            return false;
        }

        // Enforce only the algorithm dictated by policy.
        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(entry.publicKey());
        verifier.update(exactSignedBytes);
        return verifier.verify(signatureBytes);
    }
}
```

Real-world requirements to add:

- **Secure registry:** never dynamically insert public keys simply because a client sent a `kid` or public key; the map must hold only keys bound to issuer, purpose, environment, and trust state.
- **Algorithm control:** the example pins Ed25519; if supporting multiple algorithms, track `alg` in registry metadata, validate key types, and enforce an approved allowlist.
- **Bytes and serialization:** for JWT/JWS, signed data follows protocol construction rather than casually parsed and re-serialized JSON. Use vetted JWT/JWS libraries to validate the full contract.
- **Input bounds:** check size limits, signature encoding, payload lengths, error handling, and resource limits per threat model.
- **Policy:** even if `verify()` returns `true`, the business layer must check issuer, audience, timestamps, permission scope, and replay protection.
- **Auditing:** record key ID, operation type, outcome, and correlation ID; never write sensitive data to logs.

### 9.3. How Are Public Keys Stored?

Public keys can be stored in `SubjectPublicKeyInfo` DER format (commonly seen in PEM `BEGIN PUBLIC KEY`) and parsed in Java via `X509EncodedKeySpec`, or represented as JWK when using JWT. The two encodings are not byte-for-byte interchangeable.

Example given **DER bytes from a trusted store**:

```java
import java.security.KeyFactory;
import java.security.PublicKey;
import java.security.spec.X509EncodedKeySpec;

publicKey = KeyFactory.getInstance("Ed25519")
    .generatePublic(new X509EncodedKeySpec(trustedSpkiDerBytes));
```

This snippet illustrates only the **key parsing** step; `trustedSpkiDerBytes` must come through a trusted governance path. Successful parsing does not mean the key's provenance is authenticated or that it is authorized for a given purpose.

## 10. Verification Keys in KMS/HSM and Envelope Encryption

Verification keys relate closely to **signing keys**, yet have a different role from data encryption keys.

### 10.1. KMS/HSM and Digital Signatures

A system may keep the signing private key inside an HSM or KMS. The signing service receives permission only to call `sign` for specific resources and purposes; verifiers only need the securely distributed verification public key. On some platforms, `verify` can be invoked via KMS/HSM, though that is **not mandatory** for public-key signatures: verifying outside KMS with a proper cryptographic library is usually practical.

Recommended architecture:

```mermaid
flowchart LR
    App["Signing service / authorized identity"] -->|"Sign M"| KMS["KMS/HSM: signing private key"]
    KMS -->|"Signature"| App
    App -->|"M + signature + kid"| Consumer["Verification service"]
    Registry["Trusted public key registry"] -->|"Verification key + policy"| Consumer
    Consumer -->|"Verify and check business rules"| Result["Accept / reject"]
```

Even when a private key is **non-exportable**, an attacker compromising an identity with overly broad signing privileges can still call the `sign` API to generate forged signatures. Thus, protect IAM permissions, approval flows, purpose constraints, and signing operation logs.

### 10.2. Envelope Encryption Does Not Use Verification Keys as KEKs

In envelope encryption, a **DEK** encrypts data and a **KEK** wraps the DEK. A verification key **cannot decrypt data** and does not replace a KEK. It may be used to **verify signatures** on metadata, key-distribution configs, or other artifacts, which is an independent function from encryption.

For instance, a software package might be both **encrypted** symmetrically for confidentiality and **digitally signed** with a private signing key for integrity and publisher origin. Recipients process these mechanisms in protocol-defined order, using the proper key for each purpose.

Never infer that because a package has a valid signature, its ciphertext was produced with a secure algorithm; nor conclude that because data decrypted cleanly, it carries a valid digital signature.

## 11. Verification Key Lifecycle Management Policy

A verification key may be public, yet must still be managed as a **cryptographic asset**. Policy must specify who is authorized to **publish, replace, or revoke trust** in it.

| Stage | Governance Rule | Expected Evidence |
| --- | --- | --- |
| **Generation** | Key pair generated via approved cryptographic mechanism; public key exported/registered from that source | Key ID, algorithm, owner, creation timestamp |
| **Registration** | Verify public key provenance, bind exact issuer/tenant/purpose | Approval ticket, fingerprint, keyset signature if used |
| **Distribution** | Distribute via trusted registry/JWKS/PKI with controlled updates | Publication history, config logs, TLS/trust-chain checks |
| **Usage** | Verify only while key is active/accepted and algorithm matches | Verification logs, error rates, key ID |
| **Rotation** | New public key published before switching new signing; retain old key while valid artifacts exist | Rollover plan, compatibility tests |
| **Trust revocation** | Stop accepting compromised or unapproved keys/issuers | Incident decision, revocation list, config changes |
| **Long-term archival** | Retain public keys and verification evidence if historical documents/signatures need proof | Archived certificates, timestamps, retention records |
| **Retirement** | Remove from active verification when no valid dependent artifacts remain | Legacy token/signature inventory, change approval |

**Revoking a public key** in this context means **revoking trust or verification eligibility**, not erasing a secret. Once published, a public key can technically persist in caches or public mirrors. Policy must govern **trust decisions** at the verifier, never relying on "deleting a public key from the Internet."

### 11.1. Separating Administrator and Verifier Permissions

Separate these privileges:

- **Key owner/security owner:** approves key provenance, algorithm, purpose, validity, and revocation.
- **Signing service identity:** permitted only to call `sign` on the private key for authorized purposes.
- **Verification service identity:** allowed to read the trusted public key set to verify, not to add new issuers/keys independently.
- **Registry administrator:** authorized to publish/change public key status following review workflows.
- **Auditor:** reads change history and reports, not implicitly allowed to alter the key registry.

In multi-tenant architectures, the `tenant → issuer → verification key` mapping must be strictly bound. An identical `kid` string across two different tenants must never let the application verify signatures using an unrelated tenant's key.

### 11.2. Auditing and Monitoring

Logs should capture **timestamp, issuer/tenant, key ID, version, algorithm, artifact type, verification outcome, and correlation ID**, tailored to sensitivity and retention rules. Changes to JWKS sources, trust anchors, algorithm allowlists, or verification key states are critical administrative events.

Useful alerts:

- Unusual spikes in `unknown kid`, `invalid signature`, or `untrusted issuer`.
- Key registry modified out-of-band or by an unexpected identity.
- A verification key past its allowed window still being used.
- Verifiers holding inconsistent cached keysets following rotation.
- Certificates nearing expiration, revoked, or failing trust-chain validation.
- A new public key appearing without an approved signing key change.

Never write private keys, HMAC secrets, sensitive contents, or full secret-bearing tokens to logs merely for troubleshooting convenience.

## 12. Common Mistakes and Consequences

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Using a request-supplied public key as the trust source | Attacker signs with their own key and bypasses verification | Select keys from a pre-established trusted registry/PKI/JWKS |
| Treating `kid` or `alg` in a JWT as binding configuration | Key substitution or algorithm confusion risks | Restrict issuers, keys, and algorithms per policy |
| Checking signature only, skipping `exp`, `aud`, `iss` | Expired tokens or tokens meant for other systems are accepted | Verify all claims and business authorization |
| Deleting old public keys immediately upon private key rotation | Valid legacy tokens or historical signatures fail verification | Publish new key early, maintain overlap window and retention |
| Confusing ECDSA DER vs. raw `r || s` encodings | Valid signatures rejected or protocol mishandled | Standardize encoding per exact protocol specification |
| Modifying JSON/Unicode before verification | Signature fails because bytes no longer match | Verify exact signed bytes per specification |
| Skipping publisher authorization after crypto verification passes | Accepts signatures from key holders lacking business authority | Bind keys to identity/purpose and check authorization |
| Continuing to trust all signatures after private signing key leak | Forged signatures may be accepted | Trigger incident response, rotate, revoke, and assess historical artifacts |
| Updating JWKS only on the signing server | Verifiers hold stale caches and reject newly signed tokens | Coordinate key publication, cache TTL, and cutover |
| Treating any valid certificate as sufficient for all signature types | Ignores purpose, subject identity, and revocation policy | Validate PKI, key usage, and artifact-specific context |

## 13. Case Study: Verifying Software Update Packages

Suppose a developer ships `agent-update.bin`. The developer uses an HSM-protected private signing key to generate the file signature; the client application embeds a trusted verification public key inside the software.

```text
Publisher:
  update.bin ──Sign(private-key-v2)──> update.sig
  Publish: update.bin, update.sig, metadata key-version=v2

Receiving device:
  Download file and signature
  Select verification-key-v2 from trusted key store
  Verify(update.bin, update.sig)
  Check version, publisher origin, anti-rollback/anti-replay
  Install only if all conditions pass
```

If an attacker alters `update.bin` without the private key, signature verification fails. If an attacker swaps both the file and the public key in the download payload, the device must still **reject any public key not from the trusted source**. If an attacker replays an older validly signed update containing a known vulnerability, anti-rollback controls must reject it even though `Verify` returns `true`.

When the publisher transitions from `v2` to `v3`, verification key v3 must be distributed via a trusted update channel and compatibility verified before signing new packages. A secure strategy might require v2 to sign a transition message for v3 or rely on a dedicated root trust anchor, though the exact design depends on the update model and governance policy.

### 13.1. Scenario: Signing Private Key Compromise

If private key v2 leaks, devices verifying solely with verification key v2 cannot tell genuine publisher files from forged attacker files signed after the compromise. The publisher must use a still-intact trusted channel to distribute v2 revocation status, verification key v3, and anti-rollback policy. Without a secure mechanism to replace trust anchors or roots of trust, recovering trust can be extremely difficult. This is why **key recovery and key rollover** must be designed from the beginning.

## 14. Recommended Test Matrix for Verification Keys

A single happy-path test checking a valid signature is insufficient. Start with this matrix:

| Category | Test Case | Expected Result |
| --- | --- | --- |
| Happy path | Signature created with matching private key, message, and trusted public key | **Pass** |
| Integrity | Flip one byte in message while keeping signature | **Fail** |
| Key mismatch | Sign with private key A, verify with public key B | **Fail** |
| Unknown key | `kid` absent from trusted registry/JWKS | **Fail** or rate-limited trusted refresh then fail |
| Cross-tenant | Matching `kid` but mismatched issuer/tenant | **Fail** |
| Unsupported algorithm | `alg` not on allowlist | **Fail** |
| Untrusted source | Client sends self-supplied public key to override trusted key set | **Fail** |
| Expiration | Valid JWT signature, expired token | **Fail** |
| Wrong audience | Valid token signature, issued for a different application | **Fail** |
| Replay | Validly signed transaction request with reused nonce/ID | **Fail** per anti-replay policy |
| Rotation overlap | Old valid signature verified by old key, new signature by new key during allowed window | **Pass** |
| Revocation | Signing key revoked/no longer accepted | **Fail** per revocation policy |
| Encoding | Malformed data or signature encoding | **Fail**, no lenient fallback |
| Registry compromise | Unauthorized keyset modification | Change **blocked or detected** and audited |

### 14.1. Production Readiness Checklist

- Do public verification keys originate from **an approved trusted source**?
- Is there an explicit mapping of **issuer/tenant → key ID/version → algorithm → purpose**?
- Are private signing keys protected in KMS/HSM or controlled environments, with least-privilege `sign` access?
- Are exact signed bytes/signature formats, algorithm configs, and standard libraries verified?
- Are business payloads, validity windows, permissions, anti-replay, and PKI requirements checked if certificates are used?
- Are key publication, overlap windows, caching, revocation, and long-term signature verification planned?
- Are modification permissions on the key registry/JWKS protected, admin events logged, and anomalies alerted?
- Is there an incident plan for **private key compromise** and trust-root recovery?

**Key Takeaway:** A **verification key** is the public key used to verify asymmetric digital signatures, while the **signing private key** is the secret creating them. Security lies not in hiding the verification key, but in **ensuring it belongs to the right principal, is permitted for the right purpose, follows a clear lifecycle, and is always checked within the proper business context**.
