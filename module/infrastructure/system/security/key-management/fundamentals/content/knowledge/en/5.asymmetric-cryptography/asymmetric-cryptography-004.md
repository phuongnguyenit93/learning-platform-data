# EdDSA

## 1. What Is EdDSA?

**EdDSA (Edwards-curve Digital Signature Algorithm)** is a family of **asymmetric digital signature** algorithms based on Edwards elliptic curves. EdDSA is designed to create and verify signatures using a **key pair**: a *private signing key* and a *public verification key*. Two commonly used variants in RFC 8032 are **Ed25519** and **Ed448**.

- **The signer** uses the private key to sign the exact message or data specified by the protocol.
- **The verifier** uses the corresponding public key to verify the signature.
- A valid signature shows that the data matches the signature and the chosen public key. Determining **whether that key truly belongs to a trusted entity** still requires a separate identity/key management mechanism.

EdDSA **is not a data encryption algorithm**. It does not turn plaintext into ciphertext and is not used to decrypt. When content confidentiality is required, the system still uses an appropriate encryption mechanism such as AES-GCM with DEK/KEK; when integrity and issuing origin verification are needed, an EdDSA signature can serve as an additional layer.

This lesson belongs to the **Asymmetric Cryptography** chapter of module `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS`. EdDSA serves as an example connecting asymmetric cryptography, digital signatures, KMS/HSM, access control, auditing, and the complete key lifecycle from generation, provisioning, storage, usage, and rotation to revocation and destruction.

After this lesson, you will be able to:

1. Distinguish **EdDSA**, **Ed25519**, **Ed448**, **ECDSA**, **HMAC**, and encryption algorithms.
2. Describe the signing/verification flow and the roles of private keys, public keys, key IDs, and key versions.
3. Explain the *deterministic* nature of EdDSA and the limits of that property.
4. Distinguish pure Ed25519 from variants using context or prehash.
5. Write an Ed25519 signing/verification example in **Java 17+** and understand what is still missing for production deployment.
6. Design trusted public-key distribution, JWT/JWS verification, and safe signing-key rotation.
7. Apply EdDSA key management requirements in KMS/HSM, IAM, monitoring, and incident response.

## 2. What Problem Does EdDSA Solve?

Suppose a system distributes software updates to thousands of client machines. Each machine needs to verify that an update package came from a trusted publisher and was not altered after release.

One approach is for the publisher to keep the **private key** in a tightly controlled environment and sign the update. Client machines only need the **public key** to verify. The public key can be distributed widely via a trusted mechanism; clients do not know the private key and therefore cannot forge the publisher's signature.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant K as Signing private key
    participant C as Recipient
    participant R as Trusted public-key registry
    P->>K: Sign(message M)
    K-->>P: Signature S
    P-->>C: M + S + key ID
    C->>R: Look up public key for issuer/key ID
    R-->>C: Public verification key
    C->>C: Verify(public key, M, S)
    C->>C: Check permissions, version, expiry, anti-replay
```

The cryptographic verification result **is not enough to decide to install the update**: the device must also verify that the version is not downgraded, the key source is trusted, the publisher is authorized, target version metadata is valid, and expiration complies with policy.

### 2.1. Roles of Signing Keys and Verification Keys

| Component | Role | Keep Secret? | Key Controls |
| --- | --- | --- | --- |
| **Signing private key** | Generates EdDSA signatures | **Yes** | Prevent exposure/export; IAM limits signing permission; monitor usage. |
| **Verification public key** | Verifies EdDSA signatures | Usually **no** | Authenticate origin, integrity, and binding to issuer/tenant/purpose. |
| **Key ID / `kid`** | Identifies key for lookup | Usually no | Must only be looked up within a constrained trusted key set. |
| **Key version** | Identifies key pair generation | Usually no | Transition to new keys while preserving verification for old signatures. |
| **Signature** | Output of signing a message | Confidentiality not required | Bound to exact message bytes, algorithm, and context. |

Any arbitrary **public key** can verify a signature created by the sender with its matching private key. Thus, if an application blindly accepts a public key self-declared by the sender, `Verify = true` **does not prove** the document belongs to the expected publisher.

## 3. Conceptual Mechanism of EdDSA

EdDSA belongs to elliptic-curve-based signature schemes and has a structure related to **Schnorr signatures**. EdDSA computes a signature from the private key, message, and hashing/point-operation steps defined in the specific variant.

At the programming interface level:

```text
(keyPair)       = KeyGen(randomness)
signature       = Sign(privateKey, exactMessageBytes)
isValid         = Verify(publicKey, exactMessageBytes, signature)
```

A signature is represented by two mathematical components commonly denoted **R** and **S**, encoded per specification. Ordinary applications should never compute these components or implement elliptic-curve point arithmetic themselves; use reputable cryptographic libraries or supported sign/verify APIs.

### 3.1. What Does *Deterministic* Mean?

In standard Ed25519/Ed448 variants, signing is designed to be **deterministic from the private key and message** (along with the corresponding context/variant). The application does not need to supply a fresh random number for each signature as required by many other signing designs.

Consequences:

- Given the **same private key, same message, same variant, and same context**, the signature generally yields the same byte value per standard.
- Per-signature random nonce bugs are reduced compared to ECDSA implementations that rely on properly generated nonces.
- **A cryptographically secure random source is still required when generating the private key.** Deterministic signing does not make a weak or predictable key secure.
- Determinism also does not eliminate **side-channel** attacks, implementation bugs, or private key leaks via logs, dumps, backups, and overly broad signing permissions.

Do not infer that two identical signatures prove two signings occurred at the same time or represent a single request. If an application needs *replay* protection, it must include **timestamps, transaction nonces/IDs, audience, or protocol-defined binding values** inside the signed message and verify them on the receiving end.

### 3.2. EdDSA Is Not ECDH or X25519

**Ed25519** is for digital signatures. **X25519** is a *key agreement* mechanism over a related group/representation with a different interface and purpose. Similarly, **Ed448** is for signing, while **X448** is for key exchange.

Do not directly reuse an Ed25519 key pair in place of an X25519 key pair just because the names look similar. Converting keys between the two forms in some libraries is a specialized operation with conditions and design risks; ordinary applications should **generate and manage separate keys per purpose**.

## 4. How Do Ed25519 and Ed448 Differ?

| Characteristic | Ed25519 | Ed448 |
| --- | --- | --- |
| Algorithm family | EdDSA | EdDSA |
| Underlying curve | Edwards25519 | Edwards448 |
| Commonly described security level | Approx. **128-bit** | Approx. **224-bit** |
| Private-key seed size per RFC 8032 | **32 bytes** | **57 bytes** |
| Standard encoded public key | **32 bytes** | **57 bytes** |
| Standard encoded signature | **64 bytes** | **114 bytes** |
| Internal hash/derivation structure | Based on **SHA-512** | Based on **SHAKE256** |
| Ecosystem support | Widely supported across libraries and protocols | Verify specific support in SDKs/KMS/HSM |
| Selection | Often suitable when broad support, small signatures, and performance are prioritized | Consider when policy requires higher security margin and platform compatibility exists |

The sizes above refer to **algorithm-level raw key/signature encodings**, not necessarily the size of PEM files, SPKI structures, PKCS#8 containers, or JSON Web Keys. Wrapper formats include metadata and are therefore longer.

Choosing Ed25519 or Ed448 must follow **cryptographic policy, required security level, protocol, operational capability, and actual platform support**. Do not introduce Ed448 into a protocol unsupported by libraries, devices, or verifiers merely for a higher theoretical security level.

### 4.1. EdDSA vs. ECDSA and RSA-PSS

| Criterion | EdDSA | ECDSA | RSA-PSS |
| --- | --- | --- | --- |
| Cryptography type | Elliptic-curve asymmetric signature | Elliptic-curve asymmetric signature | RSA-based asymmetric signature |
| Signature generation | Deterministic per RFC 8032 variants | Requires proper nonce; can use standardized deterministic ECDSA | PSS scheme with configured/mode-specific salt |
| Key/signature format | Dedicated Ed25519/Ed448 format | Must agree on curve and DER or raw encoding | Must agree on hash, MGF, and salt length |
| Cross-compatibility | Cannot use EdDSA public key to verify ECDSA/RSA signatures | Cannot substitute EdDSA keys | Cannot automatically replace with EdDSA |
| Governance | Protect private key, select algorithm, distribute trusted public key | Similar, plus nonce and encoding controls | Similar, plus padding parameter controls |

There is no single "best" algorithm for every product. Protocol support and organizational policy may dictate a choice other than EdDSA, especially when integrating legacy systems or dedicated hardware.

## 5. EdDSA Variants and the Risk of Signing the Wrong Message

Under RFC 8032, an EdDSA family can have different variants regarding **context** and **prehash**. Important names:

| Name | Characteristic | Note |
| --- | --- | --- |
| **Ed25519** | Signs message directly using the pure variant | Common; many APIs named `Ed25519` support this form. |
| **Ed25519ctx** | Variant with a standardized dedicated context | Context must be agreed upon by both signer and verifier. |
| **Ed25519ph** | Variant with algorithm-specified prehash | Not equivalent to manually running SHA-512 and calling pure Ed25519 APIs. |
| **Ed448** | Ed448 form with context handling per spec | Protocol and both sides must agree on context; context may be empty. |
| **Ed448ph** | Ed448 variant with prehash per spec | Do not substitute pure Ed448 over an arbitrarily application-generated hash. |

**Prehash** in Ed25519ph/Ed448ph has its own definition and domain separation handling. If an issuer signs an **Ed25519ph** payload, the recipient must not attempt to verify it using pure `Ed25519` over a hash string hoping they are equivalent.

The concept of **domain separation** ensures that the same data processed across different purposes or protocols cannot be confused. If a protocol does not use a dedicated context variant, the application should still define a **message format with explicit domain/purpose**, such as a prefix and format version, following an approved design process.

### 5.1. Exact Bytes Matter More Than Message Appearance

For digital signatures, the verifier must check the **exact byte sequence that was signed**, not a JSON object that was parsed and arbitrarily re-serialized.

For example:

```json
{"amount":100,"currency":"VND"}
```

and

```json
{ "currency": "VND", "amount": 100 }
```

may carry the same business meaning but have different byte representations. If a protocol intends to sign logical JSON, it must define **canonicalization** or use a fixed serialization format with explicit handling for Unicode, field ordering, numbers, whitespace, and encoding. Likewise, automatically converting CRLF line endings to LF can invalidate a signature.

## 6. Secure EdDSA Signing and Verification Flow

A real-world workflow should combine both cryptographic checks and authorization checks:

```mermaid
flowchart TD
    A["Receive message + signature + metadata"] --> B["Identify expected issuer/tenant and purpose"]
    B --> C["Select TRUSTED public key source"]
    C --> D{"Key ID and status valid?"}
    D -- No --> X["Reject"]
    D -- Yes --> E["Match algorithm, key type, and format"]
    E --> F["Verify EdDSA on exact signed bytes"]
    F --> G{"Signature valid?"}
    G -- No --> X
    G -- Yes --> H["Check expiry, audience, permissions, anti-replay"]
    H --> I{"Meets business policy?"}
    I -- No --> X
    I -- Yes --> J["Accept"]
```

**Step 1 — Identify the expected subject.** A payment API needs to know which service is supposed to sign the message, not merely that some arbitrary signature is valid under a sender-supplied public key.

**Step 2 — Look up the key in a trusted source.** Public keys can come from pinned configuration, a key registry, an issuer-bound JWKS, or certificates whose trust chain has been verified. Never let unauthenticated headers arbitrarily expand key sources.

**Step 3 — Lock down allowed schemes.** Accept only Ed25519/Ed448 or the variant approved for that system. Validate key length, encoding, and key type via a trusted cryptographic library.

**Step 4 — Verify exact bytes.** Do not mutate the message prior to verification, and do not "try multiple standards" without strict control just to make a signature pass.

**Step 5 — Check time and business logic.** A valid signature does not automatically prove a token is unexpired, a transaction is not replayed, a request targets the right audience, or the signer holds business authorization.

**Step 6 — Record audit logs and handle errors properly.** Store key ID, issuer, version, request/correlation ID, outcome, and reason at the necessary metadata level; avoid logging private keys, full access tokens, or sensitive data.

### 6.1. Public Keys Are Not Secret, but Must Not Be Taken Arbitrarily

Suppose a client sends:

```json
{
  "message": "approve-transfer-123",
  "signature": "<base64-signature>",
  "publicKey": "<base64-any-key>"
}
```

If the backend immediately trusts this `publicKey`, an attacker can generate their own Ed25519 pair, sign a transfer request themselves, and send the signature along with their public key. `Verify` would return `true` without **ever proving** the request was signed by an authorized entity.

The solution is for the backend to select a **public key already bound to a trusted identity/issuer**, verify its status and permissions, and only then call `Verify`.

### 6.2. Signatures Do Not Replace Anti-Replay

If a transfer request has a valid signature but lacks a transaction ID, timestamp, or verified business nonce, an eavesdropper can resend the exact same packet multiple times. The EdDSA signature remains valid because the content has not changed.

Anti-replay requires explicitly defining which data is inside the signed message, validity windows, a store tracking used request IDs, or idempotency mechanisms. This protection must be enforced at the application layer.

## 7. Java Example: Generating and Verifying Ed25519 Signatures

Java 17+ supports Ed25519 in the **Java Cryptography Architecture (JCA)**. The following example demonstrates **exact signing and verification principles**, using locally generated keys to observe results. This is not yet a production key management system.

```java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.Signature;

public class EdDsaDemo {
    public static void main(String[] args) throws Exception {
        // Demo: generate key in-process.
        // Production: manage signing keys in a suitable KMS/HSM when possible.
        KeyPairGenerator generator = KeyPairGenerator.getInstance("Ed25519");
        KeyPair pair = generator.generateKeyPair();

        byte[] message = "invoice:INV-2026-001:amount=500000"
                .getBytes(StandardCharsets.UTF_8);

        // Sign with PRIVATE KEY.
        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(pair.getPrivate());
        signer.update(message);
        byte[] signature = signer.sign();

        // Verify with PUBLIC KEY.
        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(pair.getPublic());
        verifier.update(message);
        boolean valid = verifier.verify(signature);
        System.out.println("Original valid: " + valid); // true

        // Modifying content must cause verification to fail.
        byte[] modified = "invoice:INV-2026-001:amount=900000"
                .getBytes(StandardCharsets.UTF_8);

        verifier.initVerify(pair.getPublic());
        verifier.update(modified);
        boolean modifiedValid = verifier.verify(signature);
        System.out.println("Modified valid: " + modifiedValid); // false

        // Signature from key A must not verify with public key B.
        KeyPair other = generator.generateKeyPair();
        verifier.initVerify(other.getPublic());
        verifier.update(message);
        boolean wrongKeyValid = verifier.verify(signature);
        System.out.println("Wrong key valid: " + wrongKeyValid); // false

        if (!valid || modifiedValid || wrongKeyValid) {
            throw new IllegalStateException("Signature test failed");
        }
    }
}
```

**Why is this code meaningful?**

- `getPrivate()` is used only for **signing**; `getPublic()` is used only for **verifying**.
- `Signature.getInstance("Ed25519")` selects the Ed25519 signature scheme. Never pass `SHA256withECDSA` or another cipher algorithm name.
- Signer and verifier must agree on the **exact** bytes of `message`.
- A signature must be rejected if either the message or the public key is wrong.
- JCA's key generator uses cryptographic mechanisms supplied by the provider; in production, follow provider selection, entropy management, and key storage policies.

### 7.1. Loading a Public Key from a Trusted Source

Typically, a verifier does not possess the signer's `KeyPair`. It only receives a public key provisioned and stored in a trusted source. A common format is **SubjectPublicKeyInfo (SPKI) DER**, which may appear inside a `BEGIN PUBLIC KEY` PEM block.

Once DER bytes are obtained from a controlled registry:

```java
import java.security.KeyFactory;
import java.security.PublicKey;
import java.security.spec.X509EncodedKeySpec;

// trustedSpkiDerBytes was loaded via a controlled source.
PublicKey trustedKey = KeyFactory.getInstance("Ed25519")
        .generatePublic(new X509EncodedKeySpec(trustedSpkiDerBytes));
```

**Successfully parsing a key does not validate the key's origin.** You must check the mapping `issuer → key ID → public key → status`. Never load `trustedSpkiDerBytes` directly from user request input if the goal is to verify a specific issuer's signature.

In JCA, bytes from `PublicKey.getEncoded()` are typically an SPKI structure, not simply the 32-byte raw Ed25519 public key. Applications must perform format conversion via proper libraries and avoid arbitrary byte slicing.

### 7.2. What the Java Demo Must Not Be Mistaken For

The JCA example does not include:

- KMS/HSM, remote signing APIs, key policies, and identity-based access control.
- Persistent key storage/loading across restarts, key rotation, and public-key registries.
- Certificates, trust chains, JWKS, or JWT claims validation.
- Domain separation, JSON canonicalization, or anti-replay.
- Payload size limits, streaming, timeouts, rate limiting, and monitoring.
- Revoking suspected compromised keys and handling already-issued signatures.

Never code EdDSA from mathematical equations to replace vetted cryptographic APIs. Use library providers with security update policies and integration testing.

## 8. EdDSA in JWT/JWS and Key Distribution Systems

A JWT signed under **JWS** has a header declaring the algorithm and key ID. In some JOSE profiles using EdDSA, the header may look like:

```json
{
  "alg": "EdDSA",
  "typ": "JWT",
  "kid": "auth-signing-v3"
}
```

An Ed25519 public key may be published in a matching **JWK** format (the `x` value below is an illustrative placeholder, not a valid usable key):

```json
{
  "kty": "OKP",
  "crv": "Ed25519",
  "kid": "auth-signing-v3",
  "use": "sig",
  "x": "<base64url-encoded-public-key>"
}
```

`kid` is a **lookup label**, not an identity guarantee. `alg` and `kid` in an unverified token are **untrusted data**; they may only be used in ways constrained by a **configured issuer, trusted JWKS source, allowed algorithms, and correct key type**.

The verification flow should:

1. Rely on application configuration to determine the expected issuer/audience.
2. Fetch JWKS from an endpoint belonging to the trusted issuer; cache and refresh via a bounded workflow.
3. Look up `kid` within the keyset matching the issuer, tenant, and purpose.
4. Permit only algorithms approved for the application; never accept `alg=none` or automatically switch to HMAC at a token's request.
5. Use a trusted JWS/JWT library to verify the **exact JWS signing input**, signature format, and key type.
6. After the signature is valid, check `iss`, `aud`, `exp`, `nbf`, token type, scope/role, tenant, and anti-replay policy as needed.

Never manually parse JSON and call `Signature.update()` on a reconstructed string to verify JWS. JWS precisely defines what data is signed; a quality JWT library prevents confusion between logical payload and signing input.

### 8.1. Algorithm Confusion and Key Substitution

Two notable flaws:

- **Algorithm confusion:** the verifier accepts the algorithm self-declared by the token, potentially leading to using the wrong key type or mechanism compared to intended policy.
- **Key substitution:** the verifier trusts a public key or JWKS URL specified by the token/request, rather than the key source bound to the trusted issuer.

Supporting EdDSA does not automatically fix these two flaws. Mitigations include configuring an **algorithm allowlist**, enforcing key type/curve binding, fixed key sources, validating issuer, and allowing unauthenticated metadata to participate only in controlled lookups.

### 8.2. EdDSA in X.509 Certificates

Ed25519/Ed448 public keys and signatures can appear in the X.509 certificate ecosystem, though support levels depend on protocols, libraries, TLS stacks, CAs, and devices in use. A certificate with an Ed25519 public key **does not automatically make the subject trustworthy**.

The application still needs to verify the trust chain, name/subject, validity period, `KeyUsage`/`ExtendedKeyUsage`, revocation status, and protocol-specific requirements. Verifying the signature on a certificate is only one part of trust evaluation.

## 9. EdDSA and Key Management with KMS/HSM

A secure key management system must protect the **private signing key**, but must also govern **who is permitted to invoke signing**, **who can alter trusted public keys**, and **how auditing works**.

A typical architecture:

```mermaid
flowchart LR
    A["Application / signer identity"] -->|"Sign request + metadata"| K["KMS/HSM: private signing key"]
    K -->|"Signature"| A
    A -->|"Message + signature + kid"| V["Verifier"]
    R["Trusted public-key registry / JWKS"] -->|"Public key + version + policy"| V
    V -->|"Verify + business checks"| B["Accept / Reject"]
    L["Audit logs"] --- K
    L --- R
```

Points to distinguish:

- **KMS** provides APIs for key lifecycle, policy, and auditing depending on the provider. Not every KMS supports Ed25519 or Ed448 signing.
- **HSM** provides a hardware protection boundary for supported material and operations; not every HSM supports all EdDSA variants.
- A Java provider may support Ed25519 locally, whereas a private key inside an HSM is typically used via a **dedicated provider or remote sign API** rather than loading the entire plaintext private key into the application.
- Public verification keys can normally be published for verification outside the KMS. Exporting a **public key** is completely different from exporting a **private key**.
- **Non-exportable private keys** reduce direct copying risks, but if a service identity is compromised and retains `Sign` permission, an attacker can ask the KMS/HSM to generate forged signatures.

Before selecting a platform, confirm in practice: whether Ed25519/Ed448 and which variants are supported, signature/public-key formats, permission constraints, key creation/import/export methods, audit logs, key versions/aliases, and fallback or recovery options.

### 9.1. Access Control by Purpose

| Identity/Role | Appropriate Permissions | Should Not Have by Default |
| --- | --- | --- |
| **Signing service** | Request signatures using a specific key and matching purpose | Delete key, grant permissions to itself, export private key. |
| **Verification service** | Read trusted public keys; verify via appropriate library or API | Call `Sign` or modify the key registry directly. |
| **Key administrator** | Create, rotate, disable, schedule deletion, administer key policies per approval | Arbitrarily sign on behalf of services or read business data. |
| **Security owner** | Approve algorithms, purposes, lifetimes, and incident response | Do not possess private-key material by default. |
| **Auditor** | View version history, permission changes, and signing events | Modify or delete logs, use private keys. |

For critical transaction data, signing identities should be scoped by service, environment, purpose, and resource. Content validation/approval workflows can be added before calling `Sign` to prevent anyone with technical permissions from signing arbitrary messages.

## 10. EdDSA Key Lifecycle

EdDSA has a **private key** for new signatures and a **public key** for verifying both current and historical signatures. The two components have different retention requirements.

| Stage | Private Signing Key | Public Verification Key |
| --- | --- | --- |
| **Creation** | Generate in a trusted cryptographic environment with sufficient entropy; never pick predictable seeds | Derive from private key via standard library/API. |
| **Registration** | Assign owner, purpose, environment, key ID/version, policy, and signing permissions | Bind to issuer/tenant, key ID/version, algorithm, trusted source. |
| **Storage** | KMS/HSM or controlled store; prevent unauthorized export/backup | Registry/JWKS/certificate; protect write access and publishing source. |
| **Usage** | Only authorized identities perform `Sign` | Verifiers read trusted key and evaluate policy. |
| **Rotation** | Switch new signing to the new private key | Distribute new public key before cutover; may retain old key for verification. |
| **Suspected compromise** | Revoke signing permission, isolate, investigate, and replace key | Revoke or mark untrusted per impact and policy. |
| **Retention** | Retain old private key only if validly justified, protected, and usage-restricted | May retain long-term to verify historical artifacts/signatures. |
| **Destruction** | Destroy secret material and copies per procedure after ensuring no signing obligations remain | Does not require destruction for secrecy, but must manage trust status and archival evidence. |

**The cryptoperiod for creating new signatures** can be shorter than the time required to verify older signatures. Do not delete the old public key immediately when a new private key activates, as unexpired access tokens or historical documents may still need verification.

### 10.1. Example Key Version States

```mermaid
stateDiagram-v2
    [*] --> Prepared: Create keypair v2
    Prepared --> Signing: Public key distributed, activate private key
    Signing --> VerifyOnly: Switch new signing to v3
    VerifyOnly --> Retired: Valid dependencies ended
    Retired --> [*]: Close active verification support
    Signing --> Compromised: Suspected private key leak
    VerifyOnly --> Compromised: Compromise discovered
    Compromised --> Revoked: Revoke trust per policy
```

These are **conceptual policy states**. A KMS/HSM might not support a `VerifyOnly` state or per-version revocation on a single key object. Applications must implement additional logic in the registry/JWKS and verification systems if required.

### 10.2. Zero-Downtime Signing Key Rotation

A rotation plan typically includes:

1. **Prepare keypair v2** using an approved key generation mechanism; keep the private key in the appropriate KMS/HSM.
2. **Publish verification public key v2** in the registry/JWKS/certificate over a trusted channel.
3. **Verify that verifiers** have received v2 with the right algorithm and `kid`, while still verifying v1 during the transition period.
4. **Switch new signing to v2**, record appropriate version metadata, and monitor signing/verification errors.
5. **Stop using private v1 for new signing operations**, restricting or disabling v1 signing permissions.
6. **Retain public v1** while legacy tokens/signatures remain valid or under long-term verification obligations.
7. **Review and close v1** per policy; confirm backups, caches, public-key clients, audit requirements, and required retained evidence.

For example: a token with a 15-minute lifetime may need a public-key overlap window covering token lifetime, clock skew, and caches; digitally signed documents requiring 10-year evidence retention need a dedicated policy for keeping public keys/certificates and timestamp evidence.

### 10.3. If a Private Key Leaks, Is Rotation Enough?

**No.** Once an attacker has the private key, they can forge signatures with that key outside the KMS for as long as systems still trust the corresponding public key. Even with a non-exportable private key, a compromised identity with `Sign` permission can still create forged signatures via the API.

Response requires:

- Identifying `keyId`/version, suspected exposure window, identities, and consuming systems.
- Revoking `Sign` permissions or disabling the affected key per severity; prioritize rapid isolation while preserving evidence.
- Generating a new private/public key pair from a clean source and distributing it reliably.
- Reviewing all affected tokens, documents, artifacts, and signatures; deciding on revocation/expiration/blocking per policy.
- Recording audit logs, sending relevant notifications, restoring verification systems, and updating runbooks.

You cannot always distinguish a valid pre-incident signature from a forged signature created after key exposure without independent trusted evidence such as controlled logs and timestamps. Therefore, evidence retention responsibilities must be designed upfront.

## 11. How Does EdDSA Connect with Envelope Encryption?

**EdDSA is for signing/verifying**, whereas envelope encryption typically uses a **DEK** to encrypt data and a **KEK** to wrap the DEK.

```mermaid
flowchart TB
    P["Plaintext"] -->|"Encrypt with DEK (e.g. AES-GCM)"| C["Ciphertext + tag"]
    K["KEK in KMS/HSM"] -->|"Wrap DEK"| W["Wrapped DEK"]
    C --> A["Stored artifact"]
    W --> A
    A -->|"Protocol-defined data/metadata to sign"| S["EdDSA Sign with private signing key"]
    S --> SG["Digital signature"]
    SG --> V["Verifier uses public verification key"]
```

A data package can be both **encrypted** to protect confidentiality and **signed** to prove integrity and issuing origin under a trust system. However, you must define **exactly which bytes are signed**: only the ciphertext, or also the algorithm, nonce, key ID, version, AAD, and related metadata? If critical metadata is not authenticated by a signature or AEAD, an attacker could attempt to swap context or alter references.

Do not use Ed25519 keys as DEKs or KEKs for AES; do not treat an EdDSA signature as a substitute for verifying an AEAD tag. The two mechanisms have distinct security objectives and lifecycles, even within the same key management system.

## 12. Real-World Scenario: Releasing Signed Updates

An organization deploys an agent to many client machines. The release system uses Ed25519 private key version `release-v1` to sign update packages, while clients embed trusted public keys or a root trust anchor that can be safely updated.

```text
Publish:
  package.bin
  manifest: packageVersion=2026.11.1, product=agent, size=..., digest=...
  Sign(privateReleaseKey, canonicalManifestBytes) -> signature
  Send: package.bin + manifest + signature + key ID

Client:
  Select publicReleaseKey per trusted issuer/key ID
  Verify(publicReleaseKey, canonicalManifestBytes, signature)
  Compute digest(package.bin) and compare to digest in signed manifest
  Check product, version, anti-rollback/replay, and device policy
  Install only when all checks succeed
```

Some risks and controls:

| Risk | Consequence | Control |
| --- | --- | --- |
| Attacker modifies update package | Digest no longer matches signed manifest | Verify manifest signature and compare downloaded file's digest. |
| Attacker replaces public key | Attacker's signature could be accepted | Pin/trust anchor or authenticated key distribution mechanism. |
| Replaying an old update with a valid signature | Client installs a vulnerable version | Check monotonic version, anti-rollback, and release policy. |
| Release service private key leaks | Can create valid fake update packages | Isolate signing permissions, rotate, revoke, audit, and root-of-trust recovery workflow. |
| Switching to key v2 before clients know it | Clients reject new updates | Publish public key v2 before cutover, overlap phase, verify rollout. |
| Signing only filename, not digest/content | Content can be swapped while keeping same name | Explicitly specify signed message and verify payload digest bytes. |

### 12.1. Applying KMS/HSM to the Release Flow

The private release key should be protected in a signing service, KMS/HSM, or equivalent mechanism per risk assessment. CI/CD should only hold a signing identity with scoped permissions and approval workflows, and must never export the private key to runners by default. Client verifiers only need the trusted public key.

Signing key selection can be scoped by environment (`staging`, `prod`), product, and release permissions. Do not use a production release private key to sign test data without an approved justification and control.

## 13. EdDSA Governance: Policy, Access Control, and Auditing

A key management policy for EdDSA should stipulate:

| Policy | Recommended Enforcement | Evidence |
| --- | --- | --- |
| Private key must not leak | Generate/store in suitable KMS/HSM, restrict export, secret scanning | Key configuration, access audits, secret-scanning results. |
| Sign only authorized business data | IAM `Sign` scoped by service/key/purpose; approval for sensitive operations | Grants, tickets, signing command logs. |
| Reject arbitrary public keys | Trusted registry/JWKS/PKI, whitelist issuer/tenant/alg | Verifier config and key-substitution test cases. |
| Versioning and rotation plan | Key ID/version, primary for new signing, overlap window | Cutover records, verify error rates, legacy token/artifact inventory. |
| Private key compromise response | Revoke signing permission, rotate key, decide signature/artifact revocation | Incident timeline, notification proof, recovery results. |
| Signatures verified in context | Check audience, expiry, data type, anti-replay, and authorization | Negative test cases, verification decision audits. |
| Traceability | Log actor, key ID, action, timestamp, outcome, correlation ID | Centralized logs, dashboards, anomaly alerts. |

Logs should capture **sufficient investigative metadata** such as `timestamp`, `actor`, `keyId`, `version`, `operation`, `outcome`, `requestId`, and `environment`. Avoid logging private seeds, private key bytes, full tokens, secret data, or unnecessary sensitive details.

Metrics to monitor include: anomalous signing request spikes per identity, key policy modifications, verifiers that have not picked up a new public key, rates of `unknown kid` or `invalid signature`, keys exceeding their cryptoperiod, and `Sign` calls from unlisted services.

## 14. Common Mistakes

| Misconception / Mistake | Reality and Remediation |
| --- | --- |
| "EdDSA is an asymmetric encryption algorithm." | EdDSA is a **digital signature** scheme; it does not encrypt/decrypt data. |
| "Ed25519 and X25519 are just two names for the same key." | They serve **signing** and **key exchange** respectively; create separate keys per purpose. |
| "EdDSA is deterministic so it needs no random source." | Private key generation still needs a strong CSPRNG/entropy; signing must be protected against side channels. |
| "Hashing a message with SHA-512 and signing with Ed25519 is Ed25519ph." | Ed25519ph has a distinct prehash/domain separation definition; use the proper API/specification. |
| "A valid signature guarantees the right issuer." | Must obtain the verification key from a **trusted source** and verify issuer authorization. |
| "Having `kid` in a JWT identifies a trusted key." | `kid` only looks up within a controlled keyset; it does not prove identity by itself. |
| "Public keys aren't secret so anyone can change them." | Substituting a public key can cause a verifier to accept forged signatures. |
| "An Ed25519 public key can replace an ECDSA public key." | Algorithms and encodings are incompatible; do not swap arbitrarily. |
| "Once the private key rotates, the old public key can be dropped." | Legacy tokens and signatures may still need verification; retain old keys under controlled retention. |
| "KMS/HSM guarantees nobody can forge a signature." | An identity with overly broad `Sign` permission can still be abused. |
| "Verify a JWT by taking the JSON payload and re-signing to check." | JWS signs the **protocol-formatted signing input**; use a trusted JWT/JWS library. |
| "A valid signature means the message cannot be replayed." | Anti-replay requires nonces/transaction IDs, timestamps, and business state. |

## 15. Pre-Production Self-Check Framework for EdDSA

Review the following questions:

1. **Purpose:** Is EdDSA used to sign tokens, firmware, documents, or business messages? Is AES-GCM/DEK/KEK encryption also needed?
2. **Variant:** Ed25519, Ed25519ctx, Ed25519ph, Ed448, or Ed448ph? Do SDKs on both sides support the exact variant and format?
3. **Key generation:** Was the private key generated from a sufficiently strong random source, under the right environment and owner?
4. **Storage:** Where does the private key reside? Is it exportable? Who has `Sign`, rotate, and disable permissions?
5. **Public source:** How is the public key authenticated and bound to the right issuer/tenant/purpose/version?
6. **Signed bytes:** How does the protocol specify exact messages, encoding, format version, AAD/additional context, and canonicalization?
7. **Verifier:** Does it enforce an algorithm allowlist, check source, key ID, permissions, key state, expiration, and anti-replay?
8. **Rotation:** Can the new public key be distributed before switching to new signing? Can legacy version usage and verifier caches be measured?
9. **Incident:** If the private key leaks or the signing API is abused, can permissions be revoked, keys rotated, forged signatures assessed, and trust restored?
10. **Audit:** Are signing operations, registry updates, permission changes, and anomalous verification events logged without exposing sensitive data?
11. **Compatibility:** Do legacy systems, HSMs, Java SDKs, JWT verifiers, devices, and certificates in use support the algorithm?
12. **Testing:** Have you tested right key, wrong public key, single-byte payload change, unsupported algorithm, unknown `kid`, wrong issuer, expired token, replay, and rollover?

**Key takeaway:** EdDSA is a family of **asymmetric digital signature algorithms**, with Ed25519/Ed448 as two major variants. The private key is used to **sign**, and the public key is used to **verify**. Strong signatures are only meaningful when keys are properly generated and protected, public keys are distributed through trusted sources, verifiers check exact bytes and context, and the organization manages the entire key lifecycle using KMS/HSM, IAM, rotation, and auditing.
