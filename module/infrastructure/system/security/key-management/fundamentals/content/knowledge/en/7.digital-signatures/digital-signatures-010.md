# Storing public verification keys — Protecting public keys used to verify digital signatures

## 1. What is a public verification key?

A **public verification key** is the **public key used to verify a digital signature** corresponding to a private signing key. One party creates a signature with the private key, and other parties use the paired public key to check the signature over the **exact signed data**.

Distinctive property: **a public verification key is not a secret**. However, the system must ensure the key has the **right origin, right signer, has not been substituted, and remains permitted for use**. If an attacker replaces the public key inside the verification store with their own key, they can sign forged data with their private key and trick the application into accepting it as coming from the legitimate signer.

For example, a software update platform receives an application package along with the publisher's digital signature. The client holds an authenticated public verification key and installs the package only when the signature is valid under the **trusted publisher key**. If the client downloads an arbitrary public key from the same package source without authenticating the key, an attacker can swap the package, signature, and key together to pass verification.

In the **Digital signatures** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, public key storage is a link in the key lifecycle: **generation, provisioning, storage, usage, rotation, revocation, and destruction**. This content connects asymmetric cryptography, digital signatures, trust models, KMS/HSM, access control, and auditing to design a secure signature verification system.

> **Principle:** Public keys can be shared broadly, yet you must never trust a public key merely because it is readable, validly formatted, or accompanies a signature that verifies successfully. There must be an **independent trust basis** linking that key to the signer's identity and purpose.

## 2. Distinguishing verification keys, signing keys, and other keys

| Component | Role | Primary security requirement |
| --- | --- | --- |
| **Private signing key** | Generates digital signatures | Strict secrecy, restrict `Sign` rights, protect in KMS/HSM when appropriate |
| **Public verification key** | Checks signatures created by corresponding private key | Need not be secret; requires integrity, authenticity, identity binding, and trust status |
| **Public encryption key** | Encrypts/encapsulates secrets for recipient in supported schemes | Must authenticate recipient, yet serves a different role from signature verification keys |
| **DEK** | Encrypts data using symmetric algorithms, e.g., AES-GCM | Must stay secret; typically wrapped at rest |
| **KEK** | Protects or wraps other keys | Control `Wrap`/`Unwrap` permissions, manageable via KMS/HSM |
| **MAC key** | Creates/verifies message authentication codes like HMAC | Shared secret among authorized parties; lacks public-verifiability properties of digital signatures |

When using digital signatures, the conceptual check is:

~~~text
signature = Sign(privateSigningKey, messageBytes, signingParameters)

valid = Verify(
    trustedPublicVerificationKey,
    messageBytes,
    signature,
    verificationParameters
)
~~~

A result of **`valid = true`** has business value only when **`trustedPublicVerificationKey`** is bound to the right signer and permitted for that message type. A valid signature under an arbitrary public key **does not prove** the signer's true identity.

Never call digital signatures "encrypting with the private key": signing and encryption are distinct primitives with separate algorithms, formats, and security goals. A public verification key is used for **`Verify`**, never to decrypt confidential data.

## 3. Security objectives when storing public verification keys

### 3.1. Authenticity

The system must know **whom the key belongs to**, which organization or application is authorized to generate signatures, and through which trusted workflow the key was provisioned.

For example, service A's verification key should bind to **`service-A/production`** rather than merely `"RSA public key"`. Binding an arbitrary key to name A makes every subsequent `Verify` result misleading.

### 3.2. Integrity

Key bytes, key identifiers, and critical metadata must not be modified illegitimately. Protect all of:

- The public key material and its encoding format;
- **Key ID (`kid`), version, algorithm, purpose (`Verify`), signer identity**;
- Validity info, revocation status, acceptance policies, and the path to the key provisioning source.

This is why public keys, though non-secret, **must not be writable by arbitrary accounts** in databases, config stores, or key registries.

### 3.3. Availability and re-verifiability

The system must be able to retrieve the exact public key when checking current signatures and in business scenarios requiring **historical signature verification**. Losing public keys, certificate chains, or version metadata can make signed data hard to verify even though the signature and document still exist.

Depending on policy, retain copies of public keys, certificates, trust chains, revocation statuses, and time evidence for transactions requiring long-term archival.

### 3.4. Access control and auditability

Separate permission to **read keys for `Verify`** from permission to **register, replace, mark trusted, revoke, or delete keys**. Log who changed key–identity mappings and when; that is typically a higher-risk event than reading a public key.

Public keys do not require content secrecy like private keys, yet information about tenants, organizations, partner relationships, or infrastructure topology accompanying metadata may still require read access controls per policy.

## 4. Trust origins determine how keys are stored

"Storing a public key" is more than writing a PEM file. You must clarify **why that file is trusted**.

| Trust model | Where does the key come from? | What must be authenticated? |
| --- | --- | --- |
| **Direct provisioning** | Key placed in configuration by administrators or a trusted pipeline | Approval process, fingerprint, provisioning source, edit rights, and version history |
| **Key pinning** | App stores a pre-verified fingerprint or public key | Pin reference comes from an independent trusted source; plan pin updates on rotation |
| **PKI / X.509** | Certificate containing public key, possibly with CA chain | Trust anchor, chain signatures, identity, Key Usage, expiration, and revocation status per policy |
| **Managed JWKS** | JSON Web Key Set published by token issuer | Configured trusted endpoint and issuer, TLS, key ID, algorithm, lifecycle, and JWKS edit rights |
| **Hardware trust anchor** | Public key or key hash burned into hardware / trusted boot region | Trusted boot chain, key update mechanism, and anti-rollback per device architecture |

**No model is secure merely because the format looks clean or the path contains the word `"trusted"`.** Govern key origin at **initial registration (bootstrap trust)** and on every update.

### 4.1. Storing keys directly in configuration or databases

This approach usually fits when there are few signers and trust relationships are stable—e.g., a Java app accepting files signed only by one known provider.

Require an **out-of-band verification step** (via an independent trusted channel) or an approved issuance workflow before saving the key. Upon registration, store signer identity, key ID, version, permitted algorithm, usage purpose, and fingerprint alongside it.

The repository must have restricted write rights, change history, backups, and unauthorized-modification detection. Keeping public keys in Git can be appropriate when the repository, review workflow, and deployment pipeline are protected; **merely committing to Git does not prove the key belongs to the right subject**.

### 4.2. Storing X.509 certificates and trust chains

In PKI, an **X.509 certificate** holds a public key along with identity info, validity period, intended usage, and a CA signature. Applications must validate certificates against a trusted **trust anchor** and applicable policies.

Typical steps include:

1. Initialize a **truststore** holding approved root CAs or trust anchors, distributed and updated securely.
2. Validate relevant certificates and signatures along the CA chain, allowed key lengths/algorithms, CA constraints, validity period, and trust path.
3. Bind **signer identity** to subject/SAN or identifier per application certificate model; never assume a valid certificate grants authority to sign every document type.
4. Check appropriate **Key Usage** (e.g., `digitalSignature`) and **Extended Key Usage** if required by application/policy.
5. Handle **CRL/OCSP** or revocation evidence per policy and online/offline model; never treat "valid CA certificate signature" as sufficient in all cases.

**Self-signed certificates** do not become trustworthy on their own. Trust comes from accepting the trust anchor through an appropriate process.

### 4.3. Publishing keys via JWKS

In OAuth/OIDC or signed JWT systems, an issuer may publish public verification keys via **JWKS (JSON Web Key Set)**. Verifying apps can fetch JWKS from a **configured trusted endpoint** and maintain a cache.

Merely finding a **`kid`** inside a JWKS is insufficient to accept a signature. You must determine the **right issuer**, algorithm policy, matching key type, and token scope, then validate relevant business claims.

Never automatically fetch URLs supplied by an unauthenticated token in fields like **`jku`** or **`x5u`**. Those can be attacker-controlled paths leading to **key substitution**, SSRF, or trust-domain confusion.

## 5. Formats and metadata to store

### 5.1. How do SPKI/DER, PEM, certificates, and JWK differ?

| Format | Typical contents | When to use? |
| --- | --- | --- |
| **SubjectPublicKeyInfo (SPKI) in DER** | ASN.1 structure encoding algorithm and public key | Storing/exchanging public keys; matches **`X509EncodedKeySpec`** in Java |
| **PEM PUBLIC KEY** | Base64-encoded SPKI/DER wrapped in BEGIN/END PUBLIC KEY lines | Config files or text-based public key exchange |
| **X.509 certificate (DER/PEM)** | Certificate holding SPKI, identity, and CA signature | PKI models, certificate chain validation, and identity policies |
| **JWK / JWKS** | JSON representation of public key in RSA, EC, or OKP form; JWKS is a set of JWKs | APIs, signed tokens, OAuth/OIDC integrations |
| **Fingerprint (SHA-256 of SPKI/DER)** | Fixed hash of authenticated SPKI bytes | Pinning/matching exact keys, governance, and substitution detection |

Specifically, **`X509EncodedKeySpec` does not accept a full X.509 certificate**. The class name `"X509"` is misleading: the data it expects is **SPKI public key encoding**; when given a certificate, parse/validate the certificate first and then extract the public key.

Example PEM structure for a public key (format template only, not a valid key):

~~~text
-----BEGIN PUBLIC KEY-----
<Base64 of SubjectPublicKeyInfo DER>
-----END PUBLIC KEY-----
~~~

For an RSA JWK, the public key typically contains **`kty = RSA`**, **`n`** (modulus), and **`e`** (public exponent). For EC JWK, **`kty = EC`**, **`crv`**, **`x`**, **`y`**; for Ed25519, typically **`kty = OKP`**, **`crv = Ed25519`**, **`x`**. **Never accidentally publish private key components** such as **`d`** or RSA private parameters in JWKS.

Metadata fields like **`alg`**, **`use`**, **`key_ops`**, **`kid`**, **`x5c`** may appear in a JWK. They express intended usage, yet their presence in JSON **does not grant trust** to the key. If using **`x5c`**, validate the certificate and confirm its public key matches the JWK material.

### 5.2. Minimum metadata for a key registry

A verification key record may contain:

| Field | Example | Why needed? |
| --- | --- | --- |
| **keyId / kid** | `signer-prod-2026-02` | Picks the right key within a key set, especially during rotation |
| **owner / signerId** | `service-invoice-prod` | Binds key to entity permitted to sign |
| **purpose** | `verify-invoice` | Prevents keys from other purposes from being accepted |
| **algorithm / parameters** | RSASSA-PSS, SHA-256, MGF1 SHA-256, salt 32 | Avoids taking algorithm from untrusted payloads |
| **publicKeyEncoding** | SPKI DER / PEM / JWK | Parses and validates in the exact format |
| **fingerprint** | SHA-256(SPKI DER) | Consistency verification and change governance |
| **trustSource** | PKI chain / pinned config / trusted JWKS issuer | Proves origin of the key |
| **activatedAt, retiredAt, status** | active / verify-only / revoked | Governs when new signing vs. historical-only verification applies |
| **policyVersion / audit references** | `policy-v4` | Traces provisioning, permission changes, and revocation decisions |

**Key IDs are neither secrets nor proof of trust.** Two systems or two issuers can use the same **`kid`**. Never look up keys in a global store by `kid` alone while ignoring owner, issuer, tenant, and purpose.

### 5.3. How many copies should be stored?

Because public verification keys are not secret, replicating or caching multiple copies **can support availability**. Yet copies still require integrity protection and source authentication: a tampered cache is just as dangerous as a modified primary store.

For signatures needing verification years later, you may need to retain **old public keys, certificates, validation chains, time evidence, and revocation status at signing time** per long-term retention policy, rather than storing only `"currently active"` keys.

## 6. Secure storage and verification architecture

~~~mermaid
flowchart TD
    SRC["Trusted key provisioning source<br/>PKI / admin / issuer JWKS"]
    REG["Public verification key store<br/>keyId + signer + algorithm + status"]
    AUD["Audit log<br/>provision, edit, revoke, access"]
    MSG["Message + signature + keyId"]
    VER["Java verification service"]
    POLICY["Trust policy<br/>issuer, tenant, purpose, version"]
    DEC{"Verify valid<br/>and signer authorized?"}
    OK["Accept and process business logic"]
    REJ["Reject, log appropriate reason"]
    SRC -->|"Authenticated registration / update"| REG
    REG -->|"Controlled changes"| AUD
    MSG --> VER
    REG --> VER
    POLICY --> VER
    VER --> DEC
    DEC -->|"Yes"| OK
    DEC -->|"No"| REJ
~~~

The secure flow should proceed as follows:

1. **Bootstrap trust:** Administrators, a controlled pipeline, or a PKI service authenticate the public verification key source before adding it to the store.
2. **Protect key registration:** Only authorized roles can create/swap/remove keys and alter trust status; critical operations require auditing, approval, and version history.
3. **Select right key:** From the authenticated object and context, narrow down the allowed key set. The message's key ID is only a **hint to select within this set**.
4. **Bind algorithm:** Verify using the securely configured algorithm and parameters for the key; never blindly trust sender-supplied **`alg`** values.
5. **Verify signature:** Check the signature over the **exact bytes** prescribed by the protocol, without altering content after signing or applying different canonicalization from the sender.
6. **Check business authorization:** A valid signature only proves a key in the trusted set signed it; still check whether the signer is authorized to issue that command/document type.
7. **Audit:** Record fingerprint/`keyId`/owner, timestamp, decision, and policy; avoid logging sensitive content.

A system may use **KMS/HSM** to store and operate the private signing key while keeping public verification keys in a controlled configuration store or registry. **Storing public keys in an HSM for secrecy is unnecessary.** An HSM's primary value lies in protecting private keys and `Sign` operations; some systems also expose `Verify` via HSM, yet you still must solve the public key's trust origin.

## 7. Java practice: storing SPKI public keys and verifying RSA-PSS

The example below illustrates how a Java application:

- Reads an **SPKI/DER** public verification key provisioned via a trusted channel.
- Compares its **SHA-256 fingerprint** against an independently protected expected value.
- Parses the RSA key and verifies an **RSASSA-PSS/SHA-256** signature with policy-fixed PSS parameters.

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.GeneralSecurityException;
import java.security.KeyFactory;
import java.security.MessageDigest;
import java.security.PublicKey;
import java.security.Signature;
import java.security.spec.MGF1ParameterSpec;
import java.security.spec.PSSParameterSpec;
import java.security.spec.X509EncodedKeySpec;

public final class TrustedSignatureVerifier {
    private static final PSSParameterSpec PSS_SHA256 =
            new PSSParameterSpec(
                    "SHA-256",
                    "MGF1",
                    MGF1ParameterSpec.SHA256,
                    32, // Salt length 32 bytes.
                    1   // Trailer field.
            );

    private TrustedSignatureVerifier() {}

    public static PublicKey loadPinnedRsaPublicKey(
            Path spkiDerPath,
            byte[] expectedSha256OfSpki
    ) throws Exception {
        if (expectedSha256OfSpki == null ||
                expectedSha256OfSpki.length != 32) {
            throw new IllegalArgumentException(
                    "Expected SHA-256 fingerprint must be 32 bytes");
        }

        byte[] spkiDer = Files.readAllBytes(spkiDerPath);
        if (spkiDer.length == 0 || spkiDer.length > 16_384) {
            throw new SecurityException("Invalid SPKI file length");
        }

        byte[] actualHash = MessageDigest.getInstance("SHA-256")
                .digest(spkiDer);
        if (!MessageDigest.isEqual(actualHash, expectedSha256OfSpki)) {
            throw new SecurityException("Public key fingerprint mismatch");
        }

        // X509EncodedKeySpec expects SubjectPublicKeyInfo DER,
        // not a full X.509 certificate.
        X509EncodedKeySpec keySpec = new X509EncodedKeySpec(spkiDer);
        return KeyFactory.getInstance("RSA").generatePublic(keySpec);
    }

    public static boolean verifyRsaPss(
            PublicKey trustedPublicKey,
            byte[] message,
            byte[] signatureBytes
    ) throws GeneralSecurityException {
        Signature verifier = Signature.getInstance("RSASSA-PSS");
        verifier.initVerify(trustedPublicKey);
        verifier.setParameter(PSS_SHA256);
        verifier.update(message);
        return verifier.verify(signatureBytes);
    }
}
~~~

Conceptual usage flow:

~~~text
expectedFingerprint = read from authenticated deployment config
trustedKey = loadPinnedRsaPublicKey(
    path to SPKI DER,
    expectedFingerprint
)

message = exact payload bytes specified by protocol
signatureBytes = signature decoded from transport format

if verifyRsaPss(trustedKey, message, signatureBytes)
   and signer is authorized to perform this action
   and version/keyId/status are valid:
    process message
else:
    reject
~~~

**Significance of the fingerprint check:** If an attacker modifies only the **SPKI DER file** without being able to alter the independently provisioned **`expectedFingerprint`**, the system catches the discrepancy. If both the file and fingerprint sit in the same unprotected store and an attacker can modify both, the comparison **provides no basis for trust**. Signer identity verification still must originate from proper provisioning or PKI.

**Implementation notes:**

- This example verifies an **RSA** key configured for **RSASSA-PSS/SHA-256**; ECDSA or Ed25519 require their respective appropriate APIs, formats, and policies.
- PSS parameters, algorithm, and key length must match the actual key pair, library, and agreed protocol. Setting an algorithm alone is insufficient without a signer-acceptance policy.
- Never load a public key from data **accompanying the signature** without authenticating its source. Avoid fetching new keys from URLs specified by untrusted messages.
- For X.509 certificates, **validate the certificate chain and identity binding** via PKI before extracting the public key. Calling **`certificate.getPublicKey()`** on a self-supplied certificate **does not make the key trustworthy**.
- For JSON/XML data, both sides must agree on canonicalization or verify exact **raw bytes** per protocol; valid signatures fail if the recipient alters the representation.

### 7.1. Choosing a public key store in Java

| Storage option | Advantages | Controls needed |
| --- | --- | --- |
| SPKI PEM/DER files in app config | Simple, easy to deploy with few signers | File write rights, trusted checksum/fingerprint, release and rotation |
| Java truststore (PKCS#12 or JKS) | Suits trust anchors/certificates managed in Java ecosystem | Store write rights, trust anchor distribution, certificate updates, and PKI checks |
| Key registry via database | Manages many signers, key IDs/versions, centralized audit | Write rights, state, tenant isolation, protection against record edits or rollback |
| JWKS cache | Convenient for verifying multi-key JWT/OIDC with rotation | Fixed issuer/endpoint, refresh, TTL, unknown-key handling, and anti-key-confusion |

Never assume a truststore containing public-key certificates also holds private keys. A **truststore** primarily stores trusted components for `Verify`; a **keystore** may contain private keys for `Sign` and requires stronger secrecy protection.

## 8. JWKS and JWT: checking keys in multi-service systems

With signed JWTs, a proper verification flow normally looks like:

~~~mermaid
sequenceDiagram
    participant API as Java API
    participant Config as Trusted issuer config
    participant JWKS as Allowed JWKS endpoint
    participant Cache as Source-verified key cache
    API->>Config: Fetch issuer, alg, and JWKS URL per policy
    API->>Cache: Look up key by issuer + kid + kty + alg
    alt Key missing or refresh needed
        API->>JWKS: Fetch from configured endpoint over TLS
        JWKS-->>API: JWK list
        API->>Cache: Parse, check limits, and update under control
    end
    Cache-->>API: Candidate public key
    Note over API: Verify signature and claims iss, aud, exp, nbf,...
    API->>API: Check subject permissions / scope / tenant
~~~

### 8.1. Rules to enforce

1. **Trust by issuer:** Accept tokens only from issuers configured or discovered through a trusted process; keys from another issuer must never verify this token.
2. **Trust by algorithm:** Permitted algorithms must come from server policy. Never let the JWT header dictate **`none`**, switch from asymmetric to HMAC, or alter key decoding uncontrollably.
3. **`kid` is a label, not an entitlement:** Look up keys by **issuer + `kid` + key type + purpose**, not `kid` alone. Handle duplicate `kid`s or conflicting data per policy.
4. **Fixed JWKS URLs:** Never grab a JWKS address from untrusted token **`jku`/`x5u`** fields and fetch it blindly. If such references are truly supported, enforce strict allowlists and validation by design.
5. **Validate claims:** A valid signature is just one step. For JWTs, normally check **`iss`, `aud`, `exp`, `nbf`** plus time constraints, nonce/token type, scope, or tenant per context.
6. **Prevent cross-context reuse:** Do not share one trusted key set across all tokens while ignoring purpose: ID tokens, access tokens, password-reset tokens, and login events carry distinct policies.
7. **Caching and source limits:** Define TTLs, timeouts, JWKS size limits, key count limits, refresh behavior on unknown `kid`, and source error handling. Rate-limit refreshes so fake tokens cannot trigger resource-exhaustion attacks.

When a JWKS endpoint is temporarily unreachable, a system may keep using source-verified **last-known-good keys** within approved cache/policy bounds. Never trust a brand-new key automatically, disable signature checks, or accept arbitrary algorithms just to preserve availability.

## 9. Rotation, revocation, and retaining old verification keys

### 9.1. Separating private signing key and public verification key lifecycles

In a digital signature key pair, the **private key** may transition to no longer creating new signatures while the **corresponding public key remains needed** to verify previously issued signatures. Yet how far old signatures remain acceptable after key revocation depends on **signing time, revocation reason, time evidence, and business/PKI policy**.

| State | Private signing key | Public verification key |
| --- | --- | --- |
| **Active** | Permitted to `Sign` per policy | Verified for applicable purpose and timeframe |
| **Retiring** | Stopped new signing after cutover | May still be needed to check messages in transition window |
| **Verify-only / historical** | No longer used to `Sign` | Retained to verify historical signatures if policy permits |
| **Revoked / compromised** | Must block signing rights and run incident response | Record reason, impact window, and apply rules for affected signatures |
| **Destroyed / retired metadata** | Private key deleted per policy | Public key or certificate/evidence may still be retained for long-term audits |

### 9.2. Phased rotation workflow

Suppose a document-issuing service currently signs with **private key v1** and wants to transition to **v2**:

1. Generate a new key pair using a trusted mechanism; private key v2 is protected, typically in KMS/HSM. Define algorithm, key ID, and `Verify` policy.
2. Publish **public key v2** via an authenticated source (registry, certificate, or JWKS); record fingerprint, owner, scope, and activation time.
3. Distribute/refresh verifier caches and test the entire flow before switching signing to v2.
4. At cutover, stop creating new signatures with v1 and begin signing with v2.
5. Verifiers accept v1/v2 only per specified key ID, signature type, timing, and state. Monitor verification error rates and un-updated consumers.
6. Retain public key v1 or related evidence if old documents need checking; retire v1 from new transactions on schedule.
7. Disable/destroy private key v1 when retention/recovery obligations permit; log all changes thoroughly and re-verify results.

**Public keys need no secrecy upon "destruction,"** yet deleting them from all stores can destroy the ability to prove historical signatures. Before deleting, check retention policies and audit obligations.

### 9.3. When a signing key is suspected of compromise

If **private signing key v1 leaks**, adversaries can forge signatures with v1. Merely publishing public key v2 **does not invalidate forged signatures already created** and does not eliminate remaining copies of private key v1.

Incident response typically includes: revoking or blocking v1, issuing/switching to a new key, updating verifiers, inspecting signatures within the impact window, investigating the leak source and audit records, and executing compromised certificate/key handling per policy.

For older signatures with legal value or multi-year auditability, examine **signing-time evidence and certificate status at signing time**, rather than simplistically concluding that revoking today invalidates or validates all historical signatures.

## 10. Common risks when storing public verification keys

| Situation | Risk | Prevention |
| --- | --- | --- |
| Storing keys in a database writable by any service | Adversary swaps signer's key to verify forged signatures | Restrict write permissions, approvals, audits, and source checks |
| Fetching public key from a path specified by an unauthenticated message | Key substitution, SSRF, or trust-domain redirection | Fixed/allowlisted endpoints and source verification |
| Verifying signature with message-attached public key without trust anchor | Impostor creates own key pair and self-signs | Verify identity/key fingerprint via trusted source |
| Selecting only by `kid` while ignoring issuer/tenant | One issuer/tenant's key might verify another's data | Bind issuer + key ID + algorithm + purpose |
| Trusting token-declared `alg` | Algorithm confusion, weak configurations | Use server-configured algorithm allowlists |
| Extracting public key from self-signed cert and accepting immediately | Anyone can generate a self-signed certificate | Build trust chain from an approved trust anchor |
| Ignoring expiration/revocation status | Trusts keys or certificates past permitted lifetime | Validity/revocation policy, point-in-time checks |
| Deleting old public keys immediately upon rotation | Old documents cannot be verified | Retain keys, certificates, and needed evidence per retention |
| Caching JWKS too long or without partitioning | Accepts revoked keys, mixes issuers | TTL, invalidation, refresh, and per-issuer partitioning |
| Treating a valid signature as full business authorization | A signer can sign messages outside permitted scope | Check signer–resource–action permissions after `Verify` |
| Failing to bind signed bytes | Serialization changes cause failures or content mismatch | Explicit canonicalization/raw bytes and protocol format |
| Not logging key registry modifications | Hard to detect key swapping and trace incidents | Audit registration, edits, revocations, permissions, and fingerprints |

## 11. Design scenario: verifying software update package signatures

A company operates a **release distribution service** using a private signing key kept in an HSM. Clients download update packages alongside signatures and use a stored public verification key to decide whether to install.

**Design requirements:**

1. Client applications come pre-installed with a **trust anchor or public key fingerprint** via a trusted release process, protected from unauthorized modification.
2. Update packages carry **version, product, release channel, content hash, and key ID**; all install-deciding info must sit inside signed content or be securely bound.
3. Clients check signatures using the public key belonging to the **authorized publisher for that product**, rather than checking whether any key verifies it.
4. Defend against **rollback**: an older update with a valid signature still must not install if it falls below the minimum security version. Check version numbers or rollback floors using trusted state.
5. When rotating signer key v1 → v2, clients need a mechanism to **receive and authenticate the new key info** before v1 is distrusted. Policy-signed transition bundles and key-revocation recovery paths may be needed.
6. Log `keyId`, fingerprint, package version, `Verify` outcome, and policy; clients do not store any private key.

**Scenario analysis:**

| Check | What happens if skipped? |
| --- | --- |
| Public key from trusted source | Attacker swaps package, signature, and public key simultaneously |
| Signature covers version/product/channel | Valid package can be transplanted to another channel, product, or context |
| Rollback check | Vulnerable older version with valid signature can be reinstalled |
| Key versioning and rotation plan | Old clients fail to verify updates signed with the new key |
| Revocation policy and audit logs | Unknown which clients still trust a compromised key |

This also applies to invoice issuance, report signing, JWT verification, asymmetrically signed webhooks, and internal software: **public keys must be stored with origin evidence and usage policies**, because mathematical signature validity is only part of the trust decision.

## 12. Design checklist for storing public verification keys

1. **Identity:** Which signer, tenant, and environment does the public key belong to, and which content types may it sign?
2. **Bootstrap trust:** Through which trusted channel or certificate does the application initially obtain the public key?
3. **Format:** SPKI DER, PEM, X.509 certificate, or JWK/JWKS? Does the parser enforce input bounds and accept the exact structure?
4. **Metadata:** Are key ID, algorithm/parameters, fingerprint, source, purpose, owner, version, status, and timestamps properly recorded?
5. **Integrity:** Who can register or modify signer–key mappings? Are reviews, audits, and tamper detection active?
6. **`Verify` policy:** Does the verifier use only allowlisted algorithms/key types, authenticate issuer/identity, and check exact signed bytes?
7. **PKI:** If using certificates, are trust anchor, chain, Key Usage, validity, identity, and revocation status checked as required?
8. **JWKS:** Are issuer/endpoint configs locked down and cache/refresh bounded, avoiding URLs dictated by unauthenticated tokens?
9. **Business rights:** After `Verify` succeeds, do you check whether the signer is authorized to issue that message or document?
10. **Rotation:** Do you have a plan for publishing new keys, overlap windows, old-key historical verification, and distrust cutoffs?
11. **Recovery:** Are key records, certificate chains, and time evidence backed up for signatures needing long-term verification?
12. **Incidents:** If the private key leaks or the registry is tampered with, can you revoke, investigate, refresh caches/clients, and handle affected signatures?

## 13. Key takeaways

- **Public verification keys can be public, yet their origin must be authenticated and protected against substitution.** Key-store security centers on **authenticity, integrity, availability, and change control**.
- **Public keys and private signing keys require different protection levels:** private keys must remain secret with restricted `Sign` rights; public keys must be distributed with the right identity and purpose for `Verify`.
- **PEM, SPKI/DER, X.509, and JWKS are different representation/provisioning formats.** A properly formatted key is not necessarily trusted.
- **Key IDs or fingerprints are meaningful only when bound to a trusted source.** Verifying a signature under an adversary-supplied key does not prove message origin.
- **KMS/HSM, authorization, auditing, and key lifecycles** enable controlled key generation, distribution, storage, usage, rotation, revocation, and destruction.
- **Always account for historical signatures:** Once a private signing key stops operating, its public verification key and related evidence may still need retention per policy.

Before every decision to accept a signature, answer three questions: **"Where did this verification key come from?", "What content types is it trusted to verify?", and "Is it still valid under policy and at the relevant time?"** Answering all three turns `Verify` from a mathematical check into a grounded security decision.
