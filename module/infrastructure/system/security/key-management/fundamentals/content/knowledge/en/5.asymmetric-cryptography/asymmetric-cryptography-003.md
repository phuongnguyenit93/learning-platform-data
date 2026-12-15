# Elliptic-Curve Cryptography

In the **Asymmetric Cryptography** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, **elliptic-curve cryptography (ECC)** is a family of public-key cryptographic techniques based on point operations over elliptic curves on finite fields. ECC enables generating **private key/public key** pairs, performing **key agreement** such as ECDH, and creating **digital signatures** such as ECDSA or Ed25519. ECC typically achieves classical security equivalent to RSA using shorter keys, which benefits systems with bandwidth, CPU, or storage constraints.

Learning ECC in the context of **key management** goes beyond memorizing formulas: where is the private key generated and stored, how is the public key authenticated, what purposes is the key allowed to serve, how are key leaks prevented during signing/key exchange, and will rotation, revocation, and destruction workflows disrupt decrypting or verifying existing data? This lesson connects ECC with AES, digital signatures, KMS/HSM, envelope encryption, IAM, and auditing.

## 1. Learning Objectives

After this lesson, you will be able to:

- Intuitively describe elliptic-curve operations and why **computing the public key is easy** while **recovering the private key is hard** under proper cryptographic parameters.
- Distinguish **ECC**, **ECDSA**, **EdDSA/Ed25519**, **ECDH**, **X25519**, **ECIES**, and *hybrid encryption* mechanisms.
- Explain why **plain ECDH does not authenticate identity** and why the shared secret must pass through a **KDF** before becoming a symmetric key.
- Practice Java JCA ECDSA signing/verification and X25519 key agreement at an illustrative level.
- Design an ECC key lifecycle with KMS/HSM: key generation, permissioning, public key distribution, rotation, compromise response, auditing, and safe destruction.

## 2. What Mathematical Idea Is ECC Based On?

### 2.1. Elliptic Curves Over Finite Fields

For a commonly used family of short Weierstrass curves in cryptography, points satisfy:

\[
y^2 \equiv x^3 + ax + b \pmod p
\]

Where `p` is a prime defining the finite field and `a`, `b` are curve parameters satisfying non-singularity conditions. These points together with a **point at infinity** form a group under mathematically defined point addition. Scalar multiplication `dG` means adding the base point `G` to itself `d` times according to the group law; in practice, libraries use algorithms far more efficient than repeated addition.

Not every ECC mechanism uses this exact equation: **X25519** uses Montgomery form, and **Ed25519** uses twisted Edwards form. Always choose standardized algorithms and parameter sets; never invent custom curves for production.

Suppose a system has:

- **Base point** `G`, with appropriate order `n`.
- **Private key** `d`: a validly chosen scalar that must be kept secret.
- **Public key** `Q = dG`: a point that can be distributed publicly.

```text
Generate private key d  ────>  Compute Q = d · G  ────>  Publish Q
      (secret)                  (easy to compute)      (authenticated)

Knowing G and Q ────> Recover d: the Elliptic Curve Discrete Logarithm
                                 Problem (ECDLP), considered hard when
                                 secure parameters are used.
```

Security rests on the **hardness of the ECDLP for the chosen parameter set and attack model**, not because a curve shape looks "hard to guess" or because point coordinates are inherently secret data.

### 2.2. Why Are ECC Key Sizes Typically Small?

At roughly **128-bit** classical security, the ecosystem commonly compares ECC on groups of around 256-bit order with RSA having roughly a 3072-bit modulus. This is the **key length**, not signature size or ciphertext size, and it does not mean ECC performance is faster in every operation or system.

| Example Parameter/Group | Approx. Classical Security Level | Common Applications |
| --- | --- | --- |
| **NIST P-256 (secp256r1)** | 128-bit | ECDSA, ECDH; broad compatibility in TLS, PKI, and enterprise platforms. |
| **NIST P-384** | 192-bit | Signing and key exchange needing higher security margin when supported by protocols/infrastructure. |
| **NIST P-521** | Approx. 256-bit | Some systems with high security requirements; platform compatibility varies. |
| **Curve25519/X25519** | Approx. 128-bit | Key exchange/agreement, modern protocols. |
| **Ed25519** | Approx. 128-bit | EdDSA digital signatures, e.g., service identity, artifacts, and signed data. |

The security levels listed here are **estimates against classical attacks**, assuming proper algorithm, key generation, and implementation. Both current ECC and RSA **are not resistant to sufficiently large-scale quantum computers**; in the long term, a post-quantum cryptography roadmap should be considered based on data sensitivity and required secrecy lifetimes.

## 3. ECC Is a Technology Family, Not a Single Operation

| Term | Function | Key Material | What to Remember |
| --- | --- | --- | --- |
| **ECC** | General name for elliptic-curve-based cryptography. | Private/public key pair and domain parameters. | Not the specific name of an encryption algorithm. |
| **ECDSA** | Create/verify **digital signatures**. | Private signing key and public verification key on the matching curve. | Per-signature nonce is critical. |
| **EdDSA / Ed25519** | Digital signature over Edwards curve per Ed25519 algorithm. | Ed25519 private/public signing key. | Not ECDH or data encryption. |
| **ECDH** | Two parties agree on a **shared secret** from one's private key and the other's public key. | Each party's key-agreement key pair. | Does not authenticate peer by itself; requires KDF and authentication. |
| **X25519** | Diffie–Hellman key agreement function using Montgomery form on Curve25519. | X25519 private scalar and public key. | Must not be used as an Ed25519 signing key just because of similar naming. |
| **ECIES / HPKE** | **Hybrid encryption** family/mechanism: key exchange or encapsulation, key derivation, then symmetric data encryption. | Recipient asymmetric key, ephemeral key, derived symmetric keys. | The name "ECIES" alone does not specify a format; choose a complete, vetted protocol. |
| **AES-GCM** | Symmetric authenticated encryption (AEAD) protecting payloads. | Secret AES key. | Not ECC, but commonly paired with ECC mechanisms for hybrid encryption. |

**Key purpose separation:** a key pair used for signing is not automatically a key pair for key exchange. This is especially critical for **Ed25519** (signing) and **X25519** (key exchange): both relate to Curve25519, but their algorithms and key representations differ. Do not manually convert or reuse private keys between the two purposes for implementation convenience.

## 4. Digital Signatures with ECDSA and Ed25519

### 4.1. How an ECDSA Signature Is Formed

Given private key `d`, public key `Q = dG`, and a message representative derived from a protocol-specified hash function, ECDSA uses a **per-signature secret nonce `k`** to compute the signature pair `(r, s)`. The recipient uses `Q`, the message, and the signature to verify.

```mermaid
flowchart LR
    M["Message to sign"] --> DIG["Hash per algorithm contract"]
    DIG --> S["ECDSA Sign"]
    D["Private key d"] --> S
    K["Secret nonce k per signature"] --> S
    S --> SIG["Signature r,s"]
    SIG --> V["ECDSA Verify"]
    M --> V
    Q["Trusted public key Q"] --> V
    V --> R{"Valid?"}
    R -->|"Yes"| C["Check identity, purpose, validity"]
    R -->|"No"| E["Reject"]
```

**Critical risk:** if ECDSA reuses `k` for two different messages under the same private key, or if `k` is weak/predictable, the private key can be recovered. Always use vetted libraries and CSPRNGs, or a supported standardized deterministic nonce procedure; never roll your own signing algorithm or fix `k`.

**Ed25519** is an EdDSA signature family designed differently from ECDSA and typically signs via a deterministic procedure. This eliminates a class of nonce-selection mistakes, but **does not allow exposing the private key** and does not eliminate library bugs, signing API abuse, side channels, or poor key management.

### 4.2. Java 17: ECDSA P-256 Signing and Verification

This example uses the **Java Cryptography Architecture (JCA)** to generate a P-256 key pair in memory and sign a UTF-8 message. It illustrates algorithm behavior; in production, long-term signing keys should be managed by a keystore or KMS/HSM mechanism with appropriate access controls and lifecycle.

```java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.Signature;
import java.security.spec.ECGenParameterSpec;

public class EcdsaP256Demo {
    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("EC");
        generator.initialize(new ECGenParameterSpec("secp256r1"));
        KeyPair keyPair = generator.generateKeyPair();

        byte[] payload = "orderId=42;amount=1000"
                .getBytes(StandardCharsets.UTF_8);

        Signature signer = Signature.getInstance("SHA256withECDSA");
        signer.initSign(keyPair.getPrivate());
        signer.update(payload);
        byte[] signature = signer.sign();

        Signature verifier = Signature.getInstance("SHA256withECDSA");
        verifier.initVerify(keyPair.getPublic());
        verifier.update(payload);
        System.out.println("Signature valid: " + verifier.verify(signature));

        byte[] tampered = "orderId=42;amount=9000"
                .getBytes(StandardCharsets.UTF_8);
        verifier.initVerify(keyPair.getPublic());
        verifier.update(tampered);
        System.out.println("After tampering: " + verifier.verify(signature));
    }
}
```

With a JCA provider supporting P-256/ECDSA, the two output lines are expected to be `true` then `false`. In JCA, `SHA256withECDSA` handles hashing the message internally; **do not manually SHA-256 the message first and feed the digest** into this API. If a protocol requires signing a **pre-hashed digest**, use a provider-supported mechanism and follow the exact signature formatting.

**Format compatibility:** `Signature.sign()` for ECDSA in standard JCA commonly returns an **ASN.1 DER** signature containing `r, s`. Conversely, **JWS ES256** specifies a 64-byte `R || S` signature (two 32-byte fixed-length big-endian integers). Never take raw DER bytes and drop them straight into a JWS signature field; use a standard JOSE library or convert properly with length and range validation.

### 4.3. Signature Verification ≠ Transaction Meaning Verification

A valid signature only proves that the **corresponding signing key material** was used to create the signature over the verified bytes, under secure algorithm conditions. A transaction with a valid signature can still be rejected if the requester lacks permission, the token is expired, the message is replayed, or the public key is not bound to the right organization.

In JWT/JWS systems, the verifier must also bind `kid` to a trusted configured issuer/JWKS, validate allowed algorithms, and check `iss`, `aud`, `exp`, and `nbf` claims. **Never load a public key from a URL or file specified by `kid` in untrusted input**, and never trust a self-declared header algorithm without server-side policy enforcement.

## 5. Key Agreement with ECDH and X25519

### 5.1. How Do Two Parties Compute the Same Shared Secret?

Suppose Alice has private key `a`, public key `A=aG`; Bob has `b`, `B=bG`. If they exchange public keys properly, Alice computes `aB` while Bob computes `bA`, yielding the same group point:

\[
aB = a(bG) = abG = b(aG) = bA
\]

This mechanism allows two parties to agree on a **shared secret** without transmitting private keys over the network. However, public keys can be swapped by an attacker in transit. **Plain ECDH does not authenticate identity**, making it vulnerable to **man-in-the-middle (MITM)** attacks without signatures, certificates, pinned/authenticated public keys, or another authentication protocol.

```mermaid
sequenceDiagram
    participant A as Alice
    participant B as Bob
    Note over A: Generate ephemeral private a, public A
    Note over B: Generate ephemeral private b, public B
    A->>B: Public A + protocol info
    B->>A: Public B + protocol info
    Note over A,B: Authenticate public key origin / transcript
    A->>A: ECDH(a, B) -> shared secret Z
    B->>B: ECDH(b, A) -> same Z
    A->>A: HKDF(Z, context) -> session keys
    B->>B: HKDF(Z, context) -> same session keys
    Note over A,B: Encrypt data using AEAD, e.g. AES-GCM
```

Output from ECDH/X25519 **should not be used directly as an AES key**. Typically, the protocol uses **HKDF** with salt/context information and purpose-separation labels to derive encryption keys, base nonces, and other subkeys. HKDF does not replace identity verification or guarantee that private keys remain secret.

When using **ephemeral ECDH/ECDHE**, each session uses a temporary key pair and then discards the session private key. If the protocol authenticates properly and old session keys are not stored/exposed, this design can provide **forward secrecy** against future compromise of long-term authentication keys. Forward secrecy does not protect a session if that session's own keys or plaintext were already captured.

### 5.2. Java 17: Two-Party Key Agreement Using X25519

This code uses JCA to generate two X25519 key pairs, run `KeyAgreement` on both sides, and compare the **shared secret**. It only demonstrates matching outputs and **does not authenticate public keys or derive application keys**.

```java
import javax.crypto.KeyAgreement;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.util.Arrays;

public class X25519AgreementDemo {
    private static byte[] sharedSecret(
            KeyPair local, java.security.PublicKey remotePublic) throws Exception {
        KeyAgreement agreement = KeyAgreement.getInstance("X25519");
        agreement.init(local.getPrivate());
        agreement.doPhase(remotePublic, true);
        return agreement.generateSecret();
    }

    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("X25519");
        KeyPair alice = generator.generateKeyPair();
        KeyPair bob = generator.generateKeyPair();

        byte[] aliceSecret = sharedSecret(alice, bob.getPublic());
        byte[] bobSecret = sharedSecret(bob, alice.getPublic());

        System.out.println("Same secret: " +
                MessageDigest.isEqual(aliceSecret, bobSecret));

        // Never use this secret directly as an AES key:
        // Authenticate public key/transcript and apply a KDF per protocol.
        Arrays.fill(aliceSecret, (byte) 0);
        Arrays.fill(bobSecret, (byte) 0);
    }
}
```

Expected output is `Same secret: true`. Production code must handle invalid public key values per algorithm/SDK, especially rejecting an **all-zero shared secret** if the protocol or library does not reject it upfront. Additionally, it must authenticate public key origin, bind the transcript into the KDF, enforce anti-replay, and protect secrets in memory. `Arrays.fill` only clears buffers held by the application; it does not guarantee erasing copies in the heap or provider.

### 5.3. Key Agreement Differs from Data Encryption

For large payloads, ECC usually only creates/encapsulates a **session secret**; the actual data is encrypted by **AES-GCM** or an equivalent AEAD. Distinguish:

- **ECDH/X25519**: both parties compute a shared secret.
- **HKDF**: derives symmetric keys from the shared secret with appropriate context.
- **AES-GCM**: encrypts plaintext and produces an authentication tag.
- **Signatures/certificates**: authenticate identity or transcript to prevent MITM.

**ECIES** is a common name for curve-based hybrid encryption constructions, but many incompatible variants exist. If you need a modern public-key encryption protocol, choose a **fully specified algorithm suite and format** (such as an appropriate HPKE suite) rather than manually stitching ECDH, hashes, and AES together under implicit assumptions. HPKE has modes with varying authentication guarantees; **base mode does not authenticate the sender's identity**.

## 6. ECC in KMS/HSM, Envelope Encryption, and Application Systems

A key management system can use multiple algorithms **with distinct purposes**, rather than treating ECC as a replacement for all AES and KEKs:

```mermaid
flowchart TD
    APP["Application service"] --> SIGN["Signing or verification request"]
    APP --> EXCH["ECDH/X25519 session key exchange"]
    APP --> ENC["Encrypt stored data"]
    SIGN --> SIGKEY["ECC private signing key in KMS/HSM"]
    SIGKEY --> PUB["Trusted public key / certificate / JWKS"]
    EXCH --> KDF["ECDH + HKDF"]
    KDF --> AEAD["Session key -> AES-GCM"]
    ENC --> DEK["AES-GCM DEK"]
    DEK --> KEK["Wrapped DEK under KMS/HSM KEK"]
```

### 6.1. ECC Signing Keys

For signing operations like JWT issuance, artifact signing, or document signing:

1. KMS/HSM generates and protects a non-exportable **private signing key** when supported by the platform.
2. The signing workload is granted **`Sign`** permission only on the appropriate key ID/purpose. Permissions like `CreateKey`, `DisableKey`, and `ScheduleDeletion` belong to a separate operational role.
3. The verifier obtains the public key over a trusted channel—either an **X.509 certificate** or **JWKS** bound to the issuer—then checks the signature and business conditions.
4. Logs record workload identity, key ID, algorithm, timestamp, request ID, and outcome; never log private keys or unnecessary sensitive content.

KMS/HSM reduces the risk of **private key material export**, but cannot stop a compromised workload from **calling a valid Sign API to sign malicious data**. Content validation, business approvals, quotas, and monitoring are required.

### 6.2. EC Public Keys and Envelope Encryption

For data at rest, the **DEK is typically a symmetric AES key** generated by the application or received from KMS. A **KEK** managed in KMS/HSM protects the DEK. The KEK may be a symmetric key or a protocol-specific key wrapping mechanism. Do not assume every ECC key in KMS supports `Encrypt`/`Decrypt` or can serve as a KEK wrapping an AES DEK: key capabilities depend on the algorithm, purpose, and provider APIs.

A conceptual **ECC-based hybrid encryption** pattern for a recipient with a public key:

```text
Sender:
  1. Authenticate recipient public key (ECC/X25519) and supported suite.
  2. Generate ephemeral key pair, agree on shared secret with recipient public key.
  3. HKDF(shared secret, protocol context) -> AEAD key and required parameters.
  4. Encrypt content with AEAD; store ephemeral public key + nonce + ciphertext/tag.

Recipient:
  1. Validate format, version, and public key per protocol policy.
  2. Use recipient private key to agree on the same shared secret.
  3. Re-derive keys with KDF and matching context.
  4. AEAD decrypt and verify tag; if verification fails, return no plaintext.
```

This is a conceptual model, **insufficient for rolling your own protocol**: a real design must strictly define public key serialization, invalid point handling, sender authentication when required, nonces, domain separation, KDF/AEAD suite, message limits, and anti-replay. Use a hybrid encryption library implementing a supported standard rather than assembling one from this pseudocode.

## 7. Representation and Distribution of ECC Public Keys

ECC is more than just a "key string." Formats and protocols require knowing the exact key type, curve, and purpose:

| Format/Attribute | Purpose | Caution |
| --- | --- | --- |
| **DER/PEM SubjectPublicKeyInfo (SPKI)** | Packages public key and algorithm identifier; used in many libraries and certificates. | PEM is Base64 representation with headers/footers; does not authenticate the owner. |
| **PKCS#8 private key** | Stores/exchanges private keys with algorithm metadata; supports encrypted format. | Protect via keystore/HSM; never commit private key files to repositories. |
| **X.509 certificate** | Binds a public key to an identity via PKI. | Must validate trust chain, names, validity, purpose, and revocation when applicable. |
| **JWK with `kty=EC`** | Represents ECDSA public key on supported curves via `crv`, `x`, `y`. | Field `d` is the private key; never expose in public JWKS. |
| **JWK with `kty=OKP`** | Represents Ed25519/X25519 keys per `crv`, typically using only `x` for the public key. | Do not confuse `OKP` with `EC` or switch key purpose because both say "25519." |
| **`kid` / key ID** | Selects a candidate key from an already-accepted key set. | Does not prove identity, authorization, or authenticity of the public key. |

When receiving a public key from an external source, the library/protocol must **validate length, encoding, curve parameters, and validity** of the point or input per specification. For certain algorithms/protocols, failing to check curve membership or group order can lead to **invalid-curve** or **small-subgroup** vulnerabilities; specific checks differ among Weierstrass ECDH, X25519, and cofactor-based mechanisms.

**Never skip validation just because "this is a public key."** Public keys are not secret, yet an attacker-crafted public key can still pose risks when fed into key agreement or trusted as belonging to an organization.

## 8. ECC Key Lifecycle in Real Systems

| Stage | Tasks | Controls to Have |
| --- | --- | --- |
| **Policy definition** | Specify signing vs. key exchange, curve/algorithm, environment, tenant, owner, and cryptoperiod. | Purpose separation; choose supported and vetted parameters. |
| **Key generation** | Generate private key using CSPRNG or inside HSM/KMS; compute matching public key. | Use standard libraries, protect entropy, restrict private key export. |
| **Registration/provisioning** | Assign key ID, version, purpose; grant `Sign`, `DeriveKey`, `Verify` per actual API capability. | Least-privilege IAM, separation of duties; never send private key to verifier. |
| **Public key distribution** | Serve via cert/JWKS/trust store or authenticated channel. | Verify issuer, certificate chain, pinned fingerprint, or trust anchor. |
| **Usage** | Sign exact message bytes or run ECDH with verified public key; derive keys and encrypt with AEAD. | Prevent ECDSA nonce bugs, prevent MITM/replay, protect secrets in memory. |
| **Rotation** | Generate new key pair; move new traffic to new key; handle legacy tokens/objects. | Maintain historical signature verification or policy-governed decryption for legacy ciphertexts. |
| **Suspension/revocation** | Stop signing or key agreement with suspected key; notify verifiers. | Revoke certificates (if using PKI), update JWKS/trust, and assess affected signatures/transactions. |
| **Archival/destruction** | Destroy private key when no longer needed and copies are handled; keep public keys/evidence needed for historical verification. | Inventory backups, key versions, ciphertexts, and retention obligations before deletion. |

### 8.1. Rotation for ECC Signing Keys

Example of a token-issuing service rotating an ECDSA key:

```text
Before: kid=sign-v1 -> sign new tokens with private v1
        JWKS publishes public v1

During transition:
        kid=sign-v2 -> sign new tokens with private v2
        JWKS publishes public v1 + public v2 for the required window

After old token acceptance window and relevant caches expire:
        Stop using private v1 for signing
        May stop publishing public v1 per policy
```

Long-lived document signatures may require preserving **public keys/certificates, signing-time evidence, and certificate status proof** far longer than a token lifetime. Changing the private key does not automatically invalidate old signatures; the issue is whether the key's trustworthiness at the relevant point in time can still be verified.

### 8.2. Rotation for Key-Agreement ECC Keys

For **ephemeral per-session keys** (ephemeral ECDHE), a key lifecycle can be as short as one session. For **long-term hybrid-encryption recipient keys**, changing the private key requires publishing the new public key to senders and **preserving decryption capability for legacy ciphertexts** for as long as the data needs to remain accessible. If the recipient's private key is destroyed too early with no backup/decryption path, ciphertexts sent to the old public key can become permanently undecryptable.

Therefore, when considering key destruction, distinguish:
- **Old signing private key:** can be destroyed while keeping the public verification key to check historical signatures.
- **Old recipient private key:** may still be needed to decrypt old ciphertexts unless data has been migrated/re-encrypted or an appropriate migration plan exists.
- **Ephemeral ECDH private key:** should be discarded after session setup completes; never retain unnecessarily.

### 8.3. Responding to an ECC Private Key Compromise

Changing a key ID or alias **is not rotating key material**. When a signing private key leaks, attackers can forge signatures; when a recipient private key leaks, attackers can decrypt data tied to that key if they have the ciphertexts; when an ephemeral key leaks, the corresponding session may be compromised.

Typical coordinated steps:

1. Restrict access and disable operations with the suspected key appropriate to incident severity.
2. Scope impact using key ID, version, timeframe, services, tenants, ciphertexts, and audit logs.
3. Generate a new key pair; update trust stores/JWKS/certificates or recipient public keys via an authenticated channel.
4. For signing keys: evaluate potentially unauthorized signatures and notification/revocation steps; for decryption keys: evaluate exposed data and re-encryption plans.
5. Verify recovery flows, historical data, and incident logs before destroying old key copies per policy.

A revoked X.509 certificate usually requires status-checking mechanisms like CRL/OCSP if the PKI uses them. Merely deleting a private key on one server **does not automatically notify verifiers** that the public key or certificate is no longer trusted.

## 9. ECC-Specific Risks and Design Mistakes

| Mistake / Risk | Consequence | Prevention |
| --- | --- | --- |
| Choosing unvetted custom curves or domain parameters. | May pick weak group structures, cause library incompatibility, or skip checks. | Use standard curves/algorithms supported by the ecosystem and permitted by policy. |
| Generating private keys from `Random`, timestamps, or predictable seeds. | Private key may be guessed or recovered. | Standard CSPRNG/`KeyPairGenerator`/KMS/HSM; manage entropy. |
| Reusing or generating weak ECDSA `k`. | Can leak the private signing key. | Vetted signature libraries, secure nonces, or standardized deterministic signing. |
| Using ECDH without authenticating the peer's key. | MITM can establish two separate secrets with both parties. | Combine transcript/certificate/signature authentication, or use a vetted protocol. |
| Using the ECDH shared secret directly as an AES key. | Lacks domain separation; depends on secret representation and structure. | Use HKDF with context, labels, and parameters per a defined protocol. |
| Accepting arbitrary invalid public keys/points. | Risks of invalid-curve, small-subgroup, or key-exchange manipulation depending on algorithm. | Use standard APIs with proper validation; check X25519 all-zero output per protocol. |
| Confusing Ed25519 with X25519, or EC JWK with OKP JWK. | Wrong key usage, incompatibility, or breaking key separation. | Separate key types, algorithms, formats, and permissions. |
| Passing DER ECDSA signatures directly as JWS ES256 `R || S` format. | Verification failure or mishandled signed data. | Use dedicated protocol libraries and validated conversion. |
| Trusting unauthenticated `kid` or public keys. | Accepting signatures from an attacker's key. | Bind issuer, JWKS/trust anchor, algorithm, and appropriate claims. |
| Assuming an HSM prevents all forged signatures. | A compromised workload can still make valid `Sign` calls. | Validate signed content, IAM, audit, business approval, and quotas. |
| Destroying the old recipient key immediately after rotation. | Data encrypted to the old public key can no longer be decrypted. | Inventory ciphertexts and plan migration/re-encryption before destruction. |
| Ignoring side channels and non-constant-time implementations. | Risk of leaking private key info via timing or hardware behavior. | Tested libraries/providers, appropriate HSMs, and runtime hardening. |
| Treating current ECC as quantum-resistant. | Long-lived confidential data faces future risks. | Track post-quantum algorithm roadmaps, classify data, and maintain protocol upgradeability. |

## 10. Design Scenario: Transaction API and Key Exchange

A payment platform has three distinct needs:

1. **Signing issued orders:** the business service is authorized to sign a message containing `transactionId`, `amount`, `currency`, `expiresAt`; the ECDSA or Ed25519 signing key is protected by KMS/HSM. The recipient needs a trusted public key and must verify transaction authorization, expiration, and anti-replay nonces.
2. **Protecting the transport channel:** TLS can use **ECDHE/X25519** to agree on session keys and certificates/signatures to authenticate the server; actual messages are protected by session AEAD. Do not use a business-order signing private key as an ECDHE session key.
3. **Encrypting stored data:** transaction records use an **AES-GCM DEK**, and the DEK is wrapped by a **KMS KEK** under envelope encryption. Having an ECDSA signing key **does not** eliminate the need for DEK/KEK and AES-GCM nonce/tag management.

Suggested permission table:

| Principal | Permissions to Grant | Permissions to Avoid |
| --- | --- | --- |
| `transaction-signer` | `Sign` on the specific ECC signing key after transaction passes business checks. | Export private key, modify policy, delete key, sign out-of-purpose documents. |
| `transaction-verifier` | Read trusted public key/JWKS and `Verify`. | `Sign`, `Decrypt`, or private key administration. |
| `records-writer` | Generate DEK/encrypt data via scoped KMS permissions. | Delete KEK, view private signing key. |
| `records-reader` | Unwrap/decrypt within authorized tenant and purpose. | Modify KMS policy, read other tenants' data. |
| Security operations | Create, rotate, disable, and destroy keys per approval workflow. | Arbitrarily issue transactions outside application flow. |
| Auditor | View metadata and events for signing, permission changes, rotations, key errors. | Extract private keys or exercise signing permission. |

Logs should contain **key ID, key version, algorithm, workload identity, outcome, request ID, and timestamp**. Never log private keys, shared secrets, plaintext DEKs, or sensitive plaintext. When monitoring, watch for spikes in signing requests, key agreements from unknown identities, and anomalous policy or certificate/JWKS changes.

## 11. Secure ECC Design Checklist

1. **Choose the right function:** ECDSA/Ed25519 for signing, ECDH/X25519 for key agreement, AEAD for data encryption; do not reuse keys across incompatible purposes.
2. **Algorithms and curves:** from supported sets compliant with protocol standards and policies; never invent curves or write custom point arithmetic.
3. **Private key generation/storage:** CSPRNG or HSM/KMS; prefer non-exportable if platform and requirements allow; avoid Git, logs, and unprotected backups.
4. **Public key authentication:** check encoding, type, curve, issuer/certificate/JWKS/trust anchor; do not trust `kid` as identity proof.
5. **Signing:** standardize message bytes, hash function, signature format, ECDSA nonce rules, and business conditions; separate signing from administration.
6. **ECDH:** authenticate peer/transcript, validate public keys/shared secrets per protocol, pass output through a KDF, and use AEAD; do not treat ECDH as authentication.
7. **Envelope encryption:** know where DEK, KEK, and ECC sit; never assume an ECC signing key is a data-encryption key.
8. **Rotation:** update trusted public keys, preserve historical verification/decryption capability, and base transition windows on actual requirements.
9. **Revocation/destruction:** have runbooks for private key compromise, notifying verifiers, managing certificates, and handling backup/ciphertext dependencies.
10. **Audit and upgrades:** enforce permissions, keep secret-free logs, practice recovery drills, evaluate algorithm agility, and track post-quantum roadmaps.

## 12. Self-Check Questions

1. Why is it easy to compute public key `Q=dG` from private key `d`, yet hard to recover `d` from `Q` on a properly chosen curve?
2. What is the fundamental difference between **ECDSA** and **ECDH**? Should an Ed25519 key pair be used directly for X25519 key agreement?
3. If ECDSA repeats nonce `k` when signing two messages, why can the private key be endangered?
4. Why does two parties computing the same shared secret with X25519 still not prove they are talking to the right partner?
5. With Java's `SHA256withECDSA`, why can manually hashing the message before calling `Signature.update` be wrong? How does a JCA signature differ from the JWS ES256 signature representation?
6. When rotating an ECC key used to sign JWTs, why must the old public key be kept for a period of time? When must certificate status be updated?
7. When an ECC private key used to receive hybrid ciphertexts is destroyed, what can happen to existing ciphertexts?
8. KMS/HSM keeps a private key non-exportable, yet a compromised workload still has `Sign`. What measures help prevent unauthorized signing?

**Key takeaway:** ECC is the mathematical foundation for many **digital signature and key agreement** mechanisms, not an encryption algorithm replacing all symmetric cryptography. System security depends on **appropriate curves/algorithms, private key secrecy, public key authentication, proper purpose selection, protocol-compliant KDF/AEAD, access control, auditing, and key lifecycle management**.
