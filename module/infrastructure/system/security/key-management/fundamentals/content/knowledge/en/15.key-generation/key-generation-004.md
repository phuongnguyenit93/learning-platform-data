# Key Pair Generation — Creating Public and Private Key Pairs Securely

## 1. What Is a Key Pair and Why Must It Be Generated Properly?

A **key pair** in asymmetric cryptography consists of a **public key** and a **private key** mathematically related according to an algorithm. The public key can be distributed widely through a trusted mechanism; the private key must be protected so only an authorized subject can perform sensitive operations.

For example, a Java system issuing electronic documents needs to sign with a private key and let partners verify with a public key. **Key pair generation** is the step of creating the key material and required parameters. However, creating two objects in Java is only the **first step**: the application must also define purpose, algorithm, strength, randomness source, private key storage location, public key distribution and authentication, usage permissions, rotation, and revocation.

In the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, within the **Key generation** chapter, key pair generation is the initial step in the key lifecycle **generation → provisioning → storage → usage → rotation → revocation → destruction**. If a key is generated weakly, copied without authorization, or used for the wrong purpose, downstream protections such as **KMS/HSM, digital signatures, TLS, envelope encryption, and auditing** cannot automatically fix all consequences.

**Three core principles:**

1. **The private key is a secret:** Never write it into logs, source code, tickets, builds, or messages; when storing or transferring it, use an approved protection mechanism.
2. **Public keys may be shared, yet their source must be authenticated:** Successfully parsing a public key does not prove it belongs to the right recipient or signer.
3. **Generate according to key usage:** A key pair for **Sign/Verify**, one for **Encrypt/Decrypt**, and one for **key agreement** do not share the same interface or security assumptions.

### 1.1. What Do Public and Private Keys Do?

| Task | Private Key Used To | Public Key Used To | What Is Not Automatically Guaranteed |
| --- | --- | --- | --- |
| **Digital signatures** | Sign messages/documents | Verify signatures | Valid verification does not automatically establish signer's business authorization |
| **Asymmetric encryption** | Decrypt secrets encrypted to it | Encrypt or encapsulate secrets for recipient | Public key must belong to true recipient; does not prevent replay by itself |
| **Key agreement** | Combine with peer's public key to compute shared secret | Exchanged with peer in protocol | Plain DH/ECDH does not authenticate the peer |

**There is no universal "encrypt with private key, decrypt with public key" operation across all cryptosystems.** Digital signatures are a distinct primitive with signature verification, not a way to encrypt sensitive data using a private key.

### 1.2. Key Pairs Differ from Symmetric DEKs/KEKs

- **DEKs (Data Encryption Keys)** are typically symmetric keys like AES, used to encrypt large data using AEAD such as AES-GCM.
- **KEKs (Key Encryption Keys)** protect DEKs or subkeys using key wrapping or an appropriate mechanism.
- **Asymmetric key pairs** provide authentication, protect a small secret, or establish a shared secret to derive symmetric keys.

In **hybrid/envelope encryption**, an application can generate a fresh AES DEK, encrypt data with the DEK, and protect the DEK using an appropriate KMS/HSM key or the recipient's public key. **Never use RSA to directly encrypt large files**; and **never treat ECDH as a data encryption function**.

## 2. Selecting the Algorithm Before Generating a Key Pair

An API named **KeyPairGenerator** does not tell you what the key is for. You must pick the primitive based on the goal and your organization's current security standards.

| Algorithm / Family | Typical Purpose | Generated Key Pair | Implementation Notes |
| --- | --- | --- | --- |
| **RSA** | RSA-PSS for signing; RSA-OAEP for protecting small secrets | RSA public modulus/exponent and private key | Use standard padding/parameters; separate key usage if policy requires |
| **ECDSA on P-256/P-384** | Digital signatures | EC public point and private scalar | Requires valid curve; ECDSA signing nonce must be right, prefer vetted providers |
| **Ed25519** | Modern digital signatures | Ed25519 signing key pair | **Not X25519** and not used directly for ECDH |
| **ECDH on P-256/P-384** | Key agreement | EC private key and public point | Requires peer authentication and a KDF |
| **X25519** | Montgomery-style key agreement | Private scalar and X25519 public key | Not Ed25519 signing; reject all-zero shared secrets |
| **X448** | Key agreement | X448 key pair | Different provider/protocol compatibility and strength than X25519 |
| **ML-KEM** | Post-quantum KEM for secret establishment | Encapsulation/public key and decapsulation/private key | Not Diffie-Hellman; requires compatible libraries, standards, and protocols |
| **ML-DSA/SLH-DSA** | Post-quantum digital signatures | Corresponding sign/verify key pair | Do not use as ECDH or RSA-OAEP keys |

**Note on post-quantum algorithms:** Whether a JDK or KMS/HSM supports ML-KEM/ML-DSA **depends on version and provider**. Never write code assuming every Java runtime ships them. Choose standards and protocols aligned with your organization's **crypto agility** policy.

### 2.1. Key Lengths Cannot Be Compared Simply by Byte Count

| Example Configuration | Approximate Classical Security Level | Notes |
| --- | --- | --- |
| **RSA-2048** | Roughly 112 bits | Accepted in some environments for compatibility; assess lifecycle and policy |
| **RSA-3072** | Roughly 128 bits | Illustrative choice for modern RSA systems |
| **P-256 / X25519 / Ed25519** | Roughly 128 bits | Differ in operations and key usage; not equivalent to AES-256 |
| **P-384** | Roughly 192 bits | Different performance/compatibility trade-off than P-256 |

These numbers are **estimates of classical attack resistance**, not guarantees against quantum attacks. **AES-256** has a 256-bit key length, yet a 32-byte X25519 public key does not offer 256-bit security. Nor can multi-thousand-bit RSA keys be compared directly by bit count to shorter elliptic-curve keys.

### 2.2. Do Not Reuse One Key Pair Arbitrarily for Every Purpose

An RSA pair supports related mathematical primitives, yet **using the same private key for both signing and decryption** complicates policy, access control, rotation, and security analysis. Separate key usage by purpose, especially for critical private keys.

**Ed25519 is for signing**, **X25519 is for key agreement**: they are not interchangeable merely because both relate to the Curve25519 family. Never convert formats between private keys for reuse without a separately evaluated protocol.

## 3. Specifying Requirements Before Key Generation

Before calling GenerateKeyPair, create a **key generation request** explicitly describing:

1. **Owner/tenant/environment:** Who owns it, production vs. test, which KMS region, and data scope.
2. **Purpose/allowed operations:** Sign, Verify, Decrypt, DeriveKey, or another operation. Restrict operations per policy.
3. **Algorithm/parameters:** RSA 3072 with suitable public exponent, EC P-256, Ed25519, or X25519; avoid ambiguous provider defaults.
4. **Security level/lifetime:** Strength, validity period, and required data protection lifetime. Document-signing keys require considering long-term verification.
5. **Storage boundary:** Can the private key be exported, or must it be **non-exportable** inside an HSM/KMS? Are controlled backups permitted?
6. **Provisioning/authentication:** Who receives the public key—via certificate/CSR, trusted JWKS, or pinning? Who may use the private key?
7. **Rotation/revocation:** When to rotate, how applications handle key IDs/versions and legacy certs/keys.
8. **Recovery/destruction:** If the private key is lost, what data still needs decryption or which signatures need verification?
9. **Evidence/audit:** How to prove the key was generated from an approved source and used solely within scope?

### 3.1. Example Policy Specification

~~~yaml
# Illustrative sample, not a specific KMS schema.
keyGenerationRequest:
  owner: billing-platform
  environment: production
  purpose: sign-invoice-event
  algorithm: Ed25519
  allowedOperations: [Sign]
  privateKeyLocation: managed-hsm
  exportPrivateKey: false
  publicKeyDistribution: trusted-signer-registry
  keyId: billing-signer-v3
  lifecycle:
    activationRequiresApproval: true
    rotationRunbook: billing-signing-rotation
    revocationOnCompromise: true
  audit:
    recordPrincipalAndKeyId: true
    neverLogPrivateKey: true
~~~

**Non-exportability** must be understood against actual service capabilities; not every provider supports Ed25519 or non-exportable private keys with identical APIs. If an option is unsupported, adapt the design accordingly rather than moving the private key to an unprotected file while keeping an "HSM" label.

## 4. Randomness Source and Entropy

Private keys must never be chosen from predictable values. A vetted **Cryptographically Secure Pseudorandom Number Generator (CSPRNG)** or **DRBG** is critical when generating key pairs.

### 4.1. Why Can a Newly Created Key Be Weak from Birth?

A key pair may have the right size yet fail security if:

- The private key was created using **Math.random**, **java.util.Random**, timestamps, or a short predictable seed.
- The system generates multiple keys from **the same RNG state restored from a snapshot** without proper management.
- The generator/provider is misconfigured or lacks a trustworthy entropy source.
- The private exponent is written to logs, crash dumps, or CI artifacts during generation.
- The key pair is **cloned across tenants/environments** while inventory lists them as independent keys.

**Never seed SecureRandom with system time and treat it as good entropy.** In modern Java, let the provider/OS initialize the RNG per design; environments requiring FIPS/HSM must follow the approved provider's policy and documentation.

### 4.2. A Good CSPRNG Does Not Replace Private Key Controls

Even if KeyPairGenerator produces an unpredictable private key, a debug log printing **private.getEncoded()** still leaks the entire key. Security requires combining **generation, storage, distribution, access control, and auditing**.

### 4.3. Do Tests Need Fixed Keys?

A unit test may use a separately managed **public test fixture** when reproducible test vectors are truly necessary. However:

- Never put test private keys into production; never use demo keys as real keys.
- Never put a weak custom deterministic RNG into production key generation code.
- Better testing verifies **APIs, key usage, generation errors, verification, and rotation**, rather than asserting two runs produce the same private key.
- Never use "a different private key on each test run" as sole proof of entropy. RNG/provider evaluation must follow standards and actual design.

## 5. Workflow for Creating and Activating a Key Pair

A generated key pair **does not automatically become an active key**. Separate the generation, verification, registration, and activation steps:

~~~mermaid
flowchart TD
    REQ["Key pair generation request<br/>owner, purpose, algorithm, environment"] --> REVIEW["Check policy, provider,<br/>KMS/HSM, and approvals"]
    REVIEW --> GEN["CSPRNG / KMS-HSM generates key pair"]
    GEN --> PROTECT["Protect private key;<br/>publish public material only"]
    PROTECT --> TEST["Check structure, self-test,<br/>key ID, and key usage"]
    TEST --> REGISTER["Key inventory + PRE_ACTIVE state<br/>audit metadata"]
    REGISTER --> TRUST["Distribute authenticated public key:<br/>certificate/JWKS/trusted registry"]
    TRUST --> ACT["Approve and set ACTIVE<br/>for right workload/operation"]
    ACT --> MON["Monitor usage, rotation,<br/>revocation, and destruction"]
~~~

### 5.1. Generate, Verify, Publish, Activate

**Generate:** KMS/HSM or provider creates the key pair per the selected algorithm. Private keys **never cross the network** in a non-exportable design.

**Verify:** Confirm algorithm/curve, strength, key usage, ability to execute test Sign/Verify or KeyAgreement, and API validity. Do not test by exporting raw keys out of the HSM if the HSM offers suitable test APIs.

**Publish:** Register the public key via a **trusted channel**, perhaps via a CSR signed into a CA certificate or published into an issuer-managed JWKS/trust registry.

**Activate:** Only authorized workloads may Sign/Derive/Decrypt. Activation can be tied to valid certificates, application rollouts, and cutover timestamps.

**Record:** Key inventory stores **key ID/version, algorithm, environment, owner, state, resource reference, createdAt, and policy**; never store raw private keys or shared secrets.

## 6. Java 17: Generating RSA, EC, Ed25519, and X25519 Key Pairs

Java provides the **Java Cryptography Architecture (JCA)** with **KeyPairGenerator**, **KeyPair**, **PublicKey**, and **PrivateKey**. With supporting providers, applications can generate key pairs in memory. The example uses **Java 17+** to demonstrate key types; check your actual runtime/provider before deploying.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.security.Signature;
import java.security.spec.ECGenParameterSpec;
import java.security.spec.RSAKeyGenParameterSpec;
import java.util.Base64;

public final class GenerateKeyPairsDemo {
    private static final SecureRandom RNG = new SecureRandom();

    private GenerateKeyPairsDemo() {}

    static KeyPair createRsa3072() throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("RSA");
        generator.initialize(
                new RSAKeyGenParameterSpec(
                        3072, RSAKeyGenParameterSpec.F4),
                RNG);
        return generator.generateKeyPair();
    }

    static KeyPair createEcP256() throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("EC");
        generator.initialize(
                new ECGenParameterSpec("secp256r1"), RNG);
        return generator.generateKeyPair();
    }

    static KeyPair createEd25519() throws Exception {
        // Ed25519 digital signatures; provider manages proper seed generation.
        return KeyPairGenerator.getInstance("Ed25519")
                .generateKeyPair();
    }

    static KeyPair createX25519() throws Exception {
        // X25519 key agreement; DO NOT use as an Ed25519 signing key.
        return KeyPairGenerator.getInstance("X25519")
                .generateKeyPair();
    }

    static String publicKeyFingerprint(KeyPair pair) throws Exception {
        byte[] spki = pair.getPublic().getEncoded();
        byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(spki);
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(digest);
    }

    static boolean signAndVerify(KeyPair pair, byte[] message)
            throws Exception {
        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(pair.getPrivate());
        signer.update(message);
        byte[] signed = signer.sign();

        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(pair.getPublic());
        verifier.update(message);
        return verifier.verify(signed);
    }

    public static void main(String[] args) throws Exception {
        KeyPair rsa = createRsa3072();
        KeyPair ec = createEcP256();
        KeyPair ed = createEd25519();
        KeyPair x = createX25519();

        System.out.println("RSA: " + rsa.getPublic().getAlgorithm());
        System.out.println("EC: " + ec.getPublic().getAlgorithm());
        System.out.println("Ed25519: " + ed.getPublic().getAlgorithm());
        System.out.println("X25519: " + x.getPublic().getAlgorithm());

        byte[] message = "Invoice number 42"
                .getBytes(StandardCharsets.UTF_8);
        System.out.println("Ed25519 verify: " +
                signAndVerify(ed, message));

        // Fingerprint PUBLIC KEY only. Never log private key/seed.
        System.out.println("Public key fingerprint: " +
                publicKeyFingerprint(ed));
    }
}
~~~

**Illustrative output:** The program generates four key pairs, **Ed25519 Verify returns true**, prints provider-reported algorithm names, and prints a public key fingerprint that varies per run. No private key value is printed.

### 6.1. Explaining Each API

1. **KeyPairGenerator.getInstance("RSA")** selects the provider's RSA key-pair generation service.
2. **RSAKeyGenParameterSpec(3072, F4)** fixes RSA size and the standard public exponent; never leave size to provider defaults.
3. **ECGenParameterSpec("secp256r1")** selects **P-256**; never confuse public-key point byte size with security strength.
4. **Ed25519** creates a signing key pair for digital signatures; on standard Java 17, the platform provider supports it. For FIPS or HSMs, verify the algorithm is permitted.
5. **X25519** creates a key pair for key agreement; **never substitute for Ed25519 in Signature**.
6. **Signature.initSign** takes the Ed25519 private key, **initVerify** takes the public key. Never extract private bytes and sign with a homemade hash.
7. **PublicKey.getEncoded()** typically produces **SubjectPublicKeyInfo (SPKI)** for these JCA key types. This is a **public key transport format**, not a certificate or proof of ownership.
8. **SHA-256 fingerprint** aids comparing public keys under deterministic encoding rules, yet is trustworthy only if the reference value came over a **trusted channel**.

### 6.2. The Example Must Not Be Used as a Production Key-Provisioning System

The snippet illustrates generating private keys **in process memory** to learn the API. In production, if policy mandates a **non-exportable signing key**, generate it **directly inside an HSM/KMS** via appropriate APIs or providers; the application holds only the **key handle/resource ID** and Sign rights, never reading raw private keys into files.

Never use **getPrivate().getEncoded()** to print, store in YAML configs, or send to clients. A `PrivateKey` held inside the JVM can still leak via heap dumps, debugging, permission bugs, or backups if persisted by the app.

### 6.3. Do Not Compare Private Keys by Printing Bytes

To verify successful key generation:

- For **signing keys**, run **Sign/Verify** on test data.
- For **X25519**, run a KeyAgreement round against a second valid test pair.
- Check **algorithm, curve, key usage, public key format, and key ID/version** against policy.
- With KMS/HSM, use **key metadata APIs, test operations, and attestation** if vendor-supported.

**You do not need to export a raw private key to prove a key pair works.** Testing through the proper API is safer and respects boundaries.

## 7. Java 17: Checking an X25519 Key Pair with KeyAgreement

Generating an X25519 key pair only creates public/private material. Understand that the **KeyAgreement** output is an **intermediate shared secret**, neither a ready-to-use AES key nor **peer authentication**.

~~~java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.util.Arrays;
import javax.crypto.KeyAgreement;

public final class X25519KeyPairCheck {
    static byte[] agree(PrivateKey mine, PublicKey theirs)
            throws Exception {
        KeyAgreement ka = KeyAgreement.getInstance("X25519");
        ka.init(mine);
        ka.doPhase(theirs, true);
        byte[] secret = ka.generateSecret();

        // Some providers already reject this special point.
        // An extra check prevents using an all-zero shared secret.
        int nonzero = 0;
        for (byte b : secret) {
            nonzero |= b & 0xff;
        }
        if (nonzero == 0) {
            Arrays.fill(secret, (byte) 0);
            throw new SecurityException("Invalid X25519 shared secret");
        }
        return secret;
    }

    public static void main(String[] args) throws Exception {
        KeyPairGenerator gen = KeyPairGenerator.getInstance("X25519");
        KeyPair alice = gen.generateKeyPair();
        KeyPair bob = gen.generateKeyPair();

        byte[] aSecret = agree(alice.getPrivate(), bob.getPublic());
        byte[] bSecret = agree(bob.getPrivate(), alice.getPublic());

        try {
            System.out.println("Same shared secret: " +
                    MessageDigest.isEqual(aSecret, bSecret));
        } finally {
            Arrays.fill(aSecret, (byte) 0);
            Arrays.fill(bSecret, (byte) 0);
        }
    }
}
~~~

Expected output:

~~~text
Same shared secret: true
~~~

### 7.1. Why Is This Example Not Yet a Secure Protocol?

**Man-in-the-middle risk:** If an attacker swaps Bob's public key for one they generated, Alice still computes a shared secret, yet it is actually shared between Alice and the attacker. Therefore, protocols must authenticate peers with **certificates/signatures/PSKs** or standardized mechanisms.

**Requires a KDF:** Never use a raw X25519 shared secret directly as an AES key. Standard protocols use **HKDF** or a key schedule to derive keys with **domain separation, transcript binding, and direction labels**.

**Requires handling special outputs:** X25519 has special public inputs yielding an all-zero shared secret. Never accept that secret as a session secret; providers may throw an error beforehand.

**Requires AEAD nonces:** If derived session keys are used with AES-GCM or ChaCha20-Poly1305, manage nonces/IVs per algorithm rules. A proper KDF does not fix nonce reuse.

**Requires lifecycle management:** With ephemeral DH, temporary private keys should be short-lived per protocol. **`Arrays.fill`** only clears byte arrays controlled by the app; the JVM/provider may retain other copies, offering no full private-key zeroization guarantee.

When building real systems, prefer **TLS 1.3, HPKE, or an evaluated authenticated key establishment protocol** rather than stitching together KeyPairGenerator, KeyAgreement, SHA-256, and AES into a custom protocol.

## 8. How Are Public Keys Distributed and Authenticated?

**Public keys need not be kept secret**, yet that does not mean accepting any public key received off the network. If an app encrypts a DEK to an attacker-substituted public key, the attacker obtains the secret; if a verifier trusts a fake public key, forged signatures get accepted.

### 8.1. Common Formats

| Public Key Format | Meaning | Things to Remember |
| --- | --- | --- |
| **SPKI / X.509 SubjectPublicKeyInfo** | Algorithm structure and public key bytes | Not itself a certificate or proof of identity |
| **X.509 Certificate** | Public key bound to a subject and signed by a CA | Must verify chain, identity, validity, usage, trust/revocation |
| **JWK/JWKS** | Public key in JSON structure per standard | Must bind issuer, key ID, allowed algorithms, and trusted JWKS source |
| **SSH public key** | Public key in SSH format and ecosystem | Check host/user identity and trust source/method |
| **Fingerprint** | Short hash of public key encoding | Comparison aid only; fingerprint source must be trustworthy |

A public key **parsing cleanly does not mean it was issued by the right party**. Even if a certificate is validly signed, if its identity/Key Usage/Extended Key Usage mismatches, the application must still reject it.

### 8.2. CSRs and Certificate Issuance

A **Certificate Signing Request (CSR)** typically contains the public key and certificate request details, proved by a signature per workflow. A simplified flow:

~~~mermaid
sequenceDiagram
    participant APP as Service / owner
    participant HSM as HSM/KMS
    participant CA as Certificate Authority
    participant PEER as Verifier / peer
    APP->>HSM: Generate private/public signing key pair
    HSM-->>APP: Public key + key ID/handle
    APP->>HSM: Sign CSR/proof-of-possession when API supports
    APP->>CA: CSR + identity request
    CA->>CA: Verify identity and issuance policy
    CA-->>APP: X.509 certificate
    APP->>PEER: Public certificate/chain over protocol channel
    PEER->>PEER: Verify chain, identity, purpose, and revocation
~~~

Not every KMS supports **signing CSRs**, nor does every public key receive an X.509 certificate. With JWT/JWKS, an issuer may serve public keys from a trusted endpoint without a CSR/CA flow.

### 8.3. Trust Sources and Key Substitution

Applications must know **why a public key is trusted**:

- **PKI:** Certificate chains validly to a configured trust anchor; matches hostname/identity and key usage.
- **Pinning/trusted registry:** Public key provisioned via an authenticated workflow with audited changes.
- **JWKS/OIDC:** Trusted endpoint and issuer are preconfigured; never let an unverified JWT specify an arbitrary public-key URL.
- **SSH known_hosts:** Connecting party must know or verify the host public key via an appropriate trust mechanism.

A **fingerprint** transmitted over the very channel under MITM attack **cannot defend against MITM**. You need a trusted reference channel or proper trust protocol.

## 9. Where Are Private Keys Generated and Stored?

This is a more critical **architectural decision** than choosing a Java method call. Where a private key is generated determines **who could ever read the raw key**, how many copies may exist, and what evidence supports investigations.

| Generation / Storage Method | Characteristics | Fit or Caveats |
| --- | --- | --- |
| **Java process memory** | KeyPairGenerator returns PrivateKey/PublicKey to JVM | Convenient for learning or ephemeral keys; manage memory dumps, persistence, and lifecycle |
| **Java KeyStore / PKCS#12** | Stores private keys protected by passwords and file permissions | May fit some environments yet requires protecting files, passwords, backups, and access rights |
| **Secret manager** | Stores/distributes secrets by identity and policy | Check export permissions, versioning, caching, and rotation; not automatically non-exportable |
| **Managed KMS asymmetric key** | Service generates and retains private key, exposing key ID and Sign/Decrypt/Derive APIs if supported | Verify algorithms, operation limits, IAM, regions, and key states |
| **HSM / PKCS#11** | Generates key pairs inside HSM boundary; private key can be non-exportable per config | Manage partitions, PINs/roles, backups, HA, attestation, and audits |
| **Cloud/vault key import** | Imports externally created key material | Use only with clear requirements and secure workflows; keys that existed outside HSM have a wider trust scope |

### 9.1. What Does Non-Exportable Mean?

A **non-exportable private key** is one whose custody mechanism **provides no path to export plaintext secret material within the system's assurance scope**. Rather than retrieving private key bytes, the application uses a **key handle or resource identifier** to ask the HSM/KMS to execute authorized operations.

However:

- A **key object whose getEncoded() returns null** may indicate no export encoding via that API, yet does not by itself prove all device export paths are blocked.
- A **non-exportable HSM key** can still be **abused via Sign/Decrypt/Derive APIs** if an authorized principal is compromised.
- **Backup/replication** may follow vendor-specific managed mechanisms unlike normal API raw-key exports.
- Verify the service's **security contract and key attributes**, not merely a config field name.

### 9.2. Generating in an HSM vs. Importing After Generation

If Java generates a private key and later **imports** it into an HSM, the private key **previously existed in the JVM** and could have entered dumps, snapshots, or artifacts. Enabling non-exportable mode after import does not erase the fact that a **prior copy existed**.

If the goal requires that the **private key never left the HSM**, you must use **generate inside HSM** via an approved mechanism and workflow. When unavailable, re-evaluate your threat model and record material provenance evidence.

### 9.3. Never Assume All KMS Offerings Are Identical

Some KMSs support RSA/ECC asymmetric signing, some support key agreement, and some permit only specific encryption or MAC operations. APIs to create **symmetric DEKs** usually differ from APIs creating **asymmetric key pairs**.

If a provider returns a **public key** plus a **key resource ID** while keeping the **private key non-exportable**, use those exact artifacts. **Never write code forcing a KMS to emit a raw private key** just to fit a JCA-style KeyPair if policy forbids export.

### 9.4. Keys in Files and Password Protection

If an approved architecture uses a keystore:

- Enforce **file permissions, encryption at rest, password management via secret manager**, and appropriate backups.
- Distinguish **keystore password**, private-key protection password, and IAM of the process reading the file.
- Never store keystores or passwords in source repositories/public container images.
- Inspect access paths via backups, snapshots, crash dumps, and operations tooling.
- Never equate a **weakly password-protected PKCS#12 file** with a non-exportable HSM.

**Never store a Base64-encoded private key in YAML/JSON config and call it encrypted.** Base64 is merely encoding.

## 10. Integrating Key Pairs with Key Inventory and Usage Policies

Upon generating a key pair, the system needs a **metadata record** describing key material, owner, and state. Inventory exists for **traceability and orchestration**, and must not contain private keys.

~~~json
{
  "keyId": "billing-sign-prod-v3",
  "keyVersion": 3,
  "algorithm": "Ed25519",
  "type": "asymmetric-signing",
  "purpose": "sign-billing-event",
  "environment": "production",
  "owner": "billing-platform",
  "tenantScope": "billing-domain",
  "privateKeyLocation": "managed-hsm",
  "publicKeySource": "trusted-signer-registry",
  "keyState": "PRE_ACTIVE",
  "allowedOperations": ["Sign"],
  "createdAt": "2026-11-28T00:00:00Z",
  "activationRequiresApproval": true,
  "rotationPolicyId": "billing-signer-rotation",
  "incidentContact": "billing-security-oncall"
}
~~~

**This is an illustrative internal template**, not a standard KMS/HSM schema. The **type** field should reflect true key usage. If a key is used with RSA-PSS, record exact algorithm/padding/parameters; a generic "RSA" label does not capture the full signing profile.

### 10.1. Key ID, Version, Public Key, and Private Key Handle

| Element | Meaning |
| --- | --- |
| **Key ID** | Logical identifier or resource ID tied to key material/version per design |
| **Key version** | Distinguishes material rotations; critical when legacy data/signatures persist |
| **Alias** | Mutable reference name; should not serve as sole proof of key material |
| **Public key bytes/certificate** | Material for Verify/encryption per algorithm; requires trusted source |
| **Private key handle** | Reference to private key material inside HSM/KMS |
| **State/usage policy** | ACTIVE, RETIRED, REVOKED, allowed operations, environment, owner |
| **Audit ID/change reference** | Links to request, approval, rotation, and incidents |

### 10.2. When Is a Public Key Considered Active?

**Do not activate a public verification key** simply because it was generated. Ensure:

1. Right **algorithm/curve, purpose, issuer/owner**.
2. Corresponding private key resides inside the proper managed boundary.
3. Consumers received the public key over a **trusted channel**.
4. Clear activation milestones for producers and verifiers.
5. Policies for key ID/version/certs and validity are updated.

For **planned signing-key rotation**, verifiers may receive the new public key **before** the producer starts signing with the new key. This strategy prevents outages, yet requires trust/activation cutoffs and bounds on accepting old keys.

## 11. Key Pair Lifecycle After Generation

Key generation is a point-in-time action; **key security must be maintained across subsequent operations**.

| Stage | Private Key / Public Key Controls Needed | Example Mistakes |
| --- | --- | --- |
| **Generation** | Proper CSPRNG/HSM, algorithm and strength, key usage | Weak seed, generating small RSA or unapproved curve |
| **Provisioning** | Only public key distributed publicly with authentication; private key via proper handle/permissions | Emailing private keys for "fast deployment" |
| **Storage** | HSM/KMS/keystore per policy, backups, audits, never log raw keys | Committing private keys into Git or container images |
| **Usage** | Sign/Decrypt/Derive matches purpose, IAM, and business authorization | Signing service unnecessarily holding Decrypt or Delete |
| **Rotation** | Generate new pair, new key ID/version, consumer and legacy data compatibility | Swapping public keys before verifiers have a trusted source |
| **Revocation** | Block Sign/Decrypt/Derive; revoke certificates/trust/credentials per design | Disabling HSM key while JWKS cache still trusts old tokens |
| **Destruction** | Confirm zero dependent data/signatures, backups, and retention | Deleting private decryption key while old ciphertexts still need reading |

### 11.1. Signing Key Rotation

Example transitioning from private signing key **v1** to **v2**:

1. Generate **key pair v2** inside the proper custody boundary.
2. Register **public key v2** via authenticated trust registry/certificate/JWKS.
3. Prepare verifiers to accept v2; manage caching and versioning.
4. Switch new Sign operations to v2 after activation milestone.
5. Monitor v1 signatures/tokens still needing verification; planned rotation may allow a transition window.
6. Retire/revoke key v1 per policy and compromise assessment; destroy private v1 once authorized dependencies end.

**Signatures created by private v1 do not automatically become v2 signatures upon rotation.** For long-lived documents, public verification material, certificates, timestamps, and trust evidence may need retention.

### 11.2. Private Decryption Key Rotation

If RSA-OAEP encrypted DEKs to public v1, old data may only be decryptable using **private v1**. Before destroying v1, you must:

- Unwrap DEKs with v1 within an authorized boundary and **rewrap/encapsulate** for public v2 appropriately.
- Record the new envelope key ID/version.
- Test data reads and DR/backups.
- Revoke v1 decryption permissions once obligations end, or retain an approved recovery path if still needed.

**Never simply change the sender's public key and destroy the old private key** while ciphertexts encrypted to v1 still exist.

### 11.3. Ephemeral X25519 and Forward Secrecy

When generating an **ephemeral** X25519 key pair, the goal is single-session/handshake use. In a properly designed **authenticated ephemeral Diffie-Hellman** protocol, subsequent compromise of the long-term private signing key **does not automatically decrypt past sessions from recorded transcripts alone** (forward secrecy).

FS also depends on **handshake authentication, ephemeral private-key protection, session secrets, RNG, and protocol details**. Calling KeyPairGenerator for ephemeral keys does not by itself prove an application achieves FS.

### 11.4. Revocation Does Not Erase Leaked Secrets

If a raw private key leaked externally, **disabling it in KMS/HSM does not revoke copies already taken**. For signing keys, an adversary can forge signatures as long as verifiers still trust that public key. For decryption keys, an adversary can decrypt previously captured ciphertexts. You must handle **trust propagation, rotation, data impact, and incident scope**, not merely toggle a status flag.

## 12. Relationship Between Key Pairs and KMS/HSM, DEK/KEK, Envelope Encryption

Asymmetric key pairs can protect a secret for hybrid encryption; however, not every application needs a key pair for encrypting data at rest.

~~~mermaid
flowchart TD
    USER["Data policy and permissions"] --> DEK["Generate symmetric DEK via KMS/CSPRNG"]
    DEK --> AEAD["Encrypt data with AEAD<br/>AES-GCM + fresh nonce"]
    AEAD --> STORE["Store ciphertext, tag, IV, and metadata"]
    DEK --> WRAP{"How to protect DEK"}
    WRAP --> KMS["KEK in KMS/HSM<br/>authorized key wrapping"]
    WRAP --> PUB["Recipient's authenticated<br/>RSA/HPKE public key"]
    KMS --> STORE
    PUB --> STORE
    STORE --> UNWRAP["Read exact key ID/version<br/>unwrap DEK per permissions"]
    UNWRAP --> CHECK["Verify AAD/tag and authorization"]
~~~

### 12.1. Is Key Pair Generation Necessary to Protect Database Data?

Not necessarily. If an application encrypts data at rest for itself, **symmetric DEK/KEK via KMS** is usually the right model. RSA/EC key pairs help when **the sender lies outside the recipient's trust boundary**, for digital signature authentication, or in key-agreement protocols.

Distinguish **GenerateDataKey** (creates symmetric key material) from **GenerateKeyPair/CreateAsymmetricKey** (creates public/private pairs) per provider APIs. Never mechanically apply raw DEK management workflows to non-exportable private signing keys.

### 12.2. Public-Key Encryption Must Pick the Right Primitive

- **RSA-OAEP:** Can encrypt a small secret like a DEK under an authenticated RSA public key; plaintext size is bounded by modulus and OAEP hash. Never use textbook RSA or PKCS#1 v1.5 encryption in new designs when policy forbids it.
- **ECDH/HPKE:** Typically establishes a shared secret, applies a KDF, and uses AEAD per spec. There is no generic "EC public key.encrypt(file)" operation.
- **Post-quantum KEM:** Uses encapsulate/decapsulate mechanisms distinct from DH; choose matching protocols and key usage.
- **AES-GCM:** Encrypts payloads with nonce/IV and authentication tag; never reuse nonces under the same DEK.

### 12.3. KMS/HSM Does Not Replace the Authorization Layer

A private key protected inside an HSM can still be abused through the **Sign API** if the workload identity is compromised. KMS Unwrap/Decrypt permissions do not prove a user is authorized to read another tenant's records.

Simultaneously enforce controls over **principal, environment, tenant, purpose, key state, data, and usage location**. Audit records should capture key ID, operation, caller, timestamp, and outcome—never private keys or plaintext.

## 13. Practical Scenario: Generating a Key Pair for a Java Invoice-Signing Service

An e-commerce platform operates:

- **Billing Service** running on Java, emitting invoice events to partners.
- **Signing Service** holding a private key in an HSM to sign invoice payloads.
- **Verification Gateway** and partners verifying signatures with an authenticated public key.
- Separate **KMS** wrapping DEKs that encrypt invoice data at rest; **DEKs/KEKs are distinct from the private signing key**.
- **Security** governing cryptographic standards and incidents; **Application owner** managing key inventory, compatibility, and retention.

### 13.1. Pre-Implementation Decisions

1. **Choose signing algorithm:** e.g., **Ed25519** if HSM, SDK, and verifiers all support it and policy permits. If the ecosystem uses RSA-PSS/ECDSA, pick an approved profile rather than switching arbitrarily.
2. **Choose key boundary:** Generate the private signing key inside the HSM; do not send raw private keys to Billing Service.
3. **Define purpose:** Only Signing Service may call **Sign** on authorization-checked message types; no Export or Destroy permissions.
4. **Design public key trust:** Protected registry or certificates identifying issuer, key ID/version, and activation milestone.
5. **Design signed input:** Canonical bytes, serialization, version, tenant, invoice ID, purpose, and mutable fields must be clearly specified. A signature over bytes excluding a critical business field cannot authenticate that field.
6. **Set rotation policy:** When to replace signing keys, v1/v2 consumption, cache invalidation, and historical signatures.
7. **Set incident plan:** If the Sign principal is compromised, revoke access, investigate issued signatures, provision a new signer, and stop verifiers from trusting the old key per policy.

### 13.2. Key Creation and Issuance Preparation Flow

~~~mermaid
sequenceDiagram
    participant AO as Application owner
    participant SEC as Security / Key custodian
    participant HSM as HSM
    participant REG as Trusted public-key registry
    participant APP as Billing / Signing Service
    participant V as Verifier
    AO->>SEC: Key request: purpose, algorithm, prod, version
    SEC->>HSM: Generate key pair per policy
    HSM-->>SEC: Key handle + public key + metadata
    SEC->>REG: Register public key, key ID, and trust context
    AO->>APP: Roll out new key reference
    V->>REG: Fetch trusted public key + version
    REG-->>V: Authenticated key metadata
    AO->>APP: Activate Sign after verifiers are ready
    APP->>HSM: Sign canonical invoice bytes by key ID
    HSM-->>APP: Digital signature
    APP->>V: Invoice, signature, key ID/version
    V->>V: Select trusted key, check authz + Verify
~~~

### 13.3. Points to Verify in the Architecture

| Question | Desired Secure Outcome |
| --- | --- |
| Does Billing Service hold private key bytes? | **No**, in a non-exportable HSM design; only required Sign permissions |
| Who can add a public key to the registry? | Only identity-verified, approval-controlled, audited workflows |
| Should Verifier trust a public key self-declared in the invoice? | **No**; fetch from configured trusted source, verify issuer/key ID |
| Does a valid signature prove the invoice price is valid? | Only if the exact right bytes were signed and business validation/authorization also passed |
| What if signing key v1 is compromised? | Block Sign, update trust, audit v1 signatures, don't just create key v2 |
| What if the private key is lost in an HSM failure? | Approved HA/backup/recovery mechanism; no uncontrolled secret raw key files |
| Does generating a new signer lose invoice data? | No if encryption at rest uses separate DEKs/KEKs; historical verification must be accounted for |

### 13.4. When Can Self-Generated Key Pairs in Java Be Used?

**Ephemeral X25519 keys** in a suitable protocol can be generated in process memory with short lifetimes. **Demo/test key pairs** can use JCA at runtime. For **long-lived production private signing keys**, organizations generally evaluate generating and retaining keys inside a KMS/HSM or strongly protected keystore.

Protection levels **depend not just on the key-generation call**, but on sensitivity, lifetime, permissions, trust boundaries, and the consequences of private key compromise.

## 14. Required Tests Before Taking a Key Pair to Production

Testing should cover **cryptographic functionality**, **usage policy**, and **operational resilience**.

### 14.1. Functional Tests

| Test Case | Expected Outcome |
| --- | --- |
| Generate key pair per allowed algorithm/curve | API succeeds, key metadata accurate, private key protected |
| Sign with private Ed25519 and Verify with public Ed25519 | Verification succeeds for exact message |
| Flip one byte of message or signature | Verification fails |
| Verify with a different public key | Verification fails |
| Two parties generate valid X25519 key pairs | Raw shared secrets match and are non-all-zero |
| Swap second party's public key in key agreement | Session must not be treated as authenticated just because KeyAgreement ran |
| Generate RSA with approved parameters | Matches modulus length, exponent, and algorithm config |
| Export SPKI public key, re-import from trust source | Verify/metadata results match; source still requires authentication |
| Request algorithm unsupported by provider | Clear error, **no fallback** to weak algorithm |

### 14.2. Policy and Lifecycle Tests

| Test Case | Expected Outcome |
| --- | --- |
| Dev workload calls Sign using production private key | Denied by IAM/KMS/HSM |
| Sign-only workload attempts Export/Destroy | Denied lack of permission |
| One tenant picks another tenant's key ID | Denied by authorization/policy |
| PRE_ACTIVE key receives Sign call | Denied until activated |
| REVOKED key receives Sign/Derive call | Denied; no fallback to old key |
| Export API called on non-exportable private key | Denied per provider contract/key attributes |
| Signer v2 activates before verifier has v2 | Caught in readiness check; prevents verification outage |
| Restore old backup after revoking v1 | Does not resurrect old key policy/trust |
| KMS/HSM outage | Fail closed, alert; never fall back to hardcoded private key |
| Delete private decryption key while old DEKs remain | Destruction preflight blocks or requires migration |

### 14.3. Do Not Assess Entropy Just by Generating 100 Distinct Keys

**Generated key pairs differing across multiple runs** is a useful sanity check, yet **does not prove** the CSPRNG has sufficient entropy or DRBG security in every environment. You must assess **provider, configuration, entropy source, restart behavior, key provenance, and vendor evidence**.

### 14.4. Failure and Secret-Boundary Tests

Test failure scenarios when:

- Key pair generation fails or HSM runs out of key slots.
- PrivateKey handle becomes unreachable after failover.
- Certificate/CSR is rejected or public key uses the wrong algorithm.
- Stale key version is cached in JWKS/truststore.
- Audit service is temporarily unavailable, or caller lacks Sign permission.
- Request attempts to use private key for wrong purpose, wrong environment, or wrong tenant.

Verify **logs/metrics contain no private keys, seeds, session secrets, or passwords**, even when the provider throws exceptions.

## 15. When Key Generation or a Private Key Is Compromised: How to Respond

An incident during **key pair generation** usually has broad impact because every subsequent operation relies on that private key.

### 15.1. Scenarios to Distinguish

| Scenario | Risk | Measures to Consider |
| --- | --- | --- |
| Key pair generated with weak RNG | Private key may be deducible | Stop using key, generate new key with trusted RNG, assess all keys created in window |
| Private key committed to Git | Key material may have been copied | Treat as exposure, block use, replace key, audit history and copies |
| Private key in HSM yet Sign principal compromised | Attacker can sign unauthorized payloads without raw key export | Revoke credentials/grants, block Sign, audit signatures, update trust |
| Trusted public key registry altered | Verifiers may accept attacker's signer | Restore trust source, inspect accepted signatures/tokens |
| RSA private decryption key leaked | Ciphertexts/DEKs encrypted to that public key may be read | Replace key pair, rewrap DEKs, assess copied data |
| Static DH private key leaked | Shared secrets and sessions may be affected per protocol | Block key, replace key, assess historical sessions; never assume FS |
| Ephemeral DH private key leaked in one session | Session secret and data exposed | Isolate session, establish fresh handshake, investigate dumps/logs |

### 15.2. Response Playbook

1. **Identify the key:** Key ID/version, owner, purpose, algorithm, environment, creation time, and corresponding public key.
2. **Contain:** Halt new operations using the suspected key or compromised privilege; revoke principal/grant and preserve evidence.
3. **Scope:** Locate dependent signatures/certificates, ciphertexts, wrapped DEKs, DH sessions, and services.
4. **Generate new key pair:** From a trusted source and boundary; never reuse old seeds or private key copies.
5. **Distribute authenticated new public key:** Sync certificates/JWKS/truststores, key ID/version, and verifiers.
6. **Migrate data and operations:** Rewrap DEKs or re-encrypt per key type and impact; never confuse technical remediation with recovering leaked data.
7. **Verify revocation effectiveness:** Negative tests for old Sign/Decrypt/Derive and new Verify/trust; inspect caches and DR.
8. **Controlled destruction of old material:** After handling retention, backups, and dependencies; retain audit, root cause, and residual risk.

**Revoking a key does not remove copies the adversary already holds.** If they hold the old private signing key, forged signatures remain mathematically valid; only verifiers enforcing **trust/revocation policies** will reject them as required.

## 16. Auditing Key Pair Generation

A system must not merely know "a key pair exists." It must answer **who requested creation, who approved it, which algorithm was used, where the key was generated, and what happened afterward**.

### 16.1. Evidence to Record

| Field | Objective |
| --- | --- |
| **keyId/keyVersion** | Locate exact key and version |
| **owner/environment/tenant/purpose** | Verify scope of responsibility and isolation |
| **algorithm/parameters/provider** | Confirm key satisfies security policy |
| **keyStorageBoundary** | Know whether private key was generated in HSM/KMS or process memory |
| **requestedBy/approvedBy** | Segregation of duties and detecting unauthorized actions |
| **createdAt/activatedAt** | Correlate creation with release cycles and incidents |
| **privateKeyExportPolicy** | Check non-exportable/allowed operations per policy |
| **publicKeyFingerprint** | Aid public key identification with a trusted source |
| **keyState/rotationPolicy** | Support ongoing operational control |
| **requestId/changeId/incidentId** | Link requests, approvals, audits, and incidents |

**Never write raw private keys, seeds, passwords, or raw shared secrets** into audit logs. Collecting evidence must never create a new leakage incident.

### 16.2. Useful Alerts

- Production key pair generated **outside approved KMS/HSM**, or imported from an unknown source.
- Private key export enabled unexpectedly after key activation.
- A Verify-only principal suddenly granted Sign or key-admin rights.
- Algorithm or length fails policy, e.g., RSA smaller than approved minimum.
- Abnormal burst of key pairs generated without a change record.
- Key generated in **test** distributed as a **production signing key**.
- Public key registry/JWKS changed outside workflow.
- Raw secrets, PEM private keys, or keystore passwords appearing in logs or artifacts.
- Old keys still used after revoked/retired milestone, or DR restore resurrecting stale trust.

### 16.3. Fail-Closed Behavior on Generation Failures

If the provider lacks curve support, KMS/HSM cannot generate the key pair, the entropy subsystem fails, or policy rejects the request, the system should **raise an error and halt the sensitive path**. Never automatically:

- Drop to a smaller RSA key size.
- Use a pre-existing test key pair.
- Copy private keys across tenants/environments.
- Switch signing algorithms to an unapproved weak mechanism.
- Skip signature verification or trust-anchor checks to keep running.

Availability must be designed upfront via **provider redundancy, KMS/HSM HA, rotation schedules, and DR**, never by silently lowering security requirements during outages.

## 17. Common Mistakes When Generating Key Pairs

| Mistake | Why Dangerous? | Remediation |
| --- | --- | --- |
| Using **Random/Math.random/timestamp** to create private keys | Secret values can be predicted | Use trusted CSPRNG/provider/HSM |
| Leaving RSA key size or EC curve unspecified | Relies on defaults, may violate policy | Specify approved parameters and verify provider |
| Treating a 32-byte public key as 256-bit security | Confuses encoding size with security strength | Compare strength by primitive and standard |
| Using an **Ed25519 key** as an X25519 key-agreement key | Mixes signing and key-exchange primitives | Use separate algorithm-appropriate keys and protocols |
| Using textbook RSA or wrong padding | Leads to cryptographic vulnerabilities | Pick RSA-PSS/RSA-OAEP per purpose and spec |
| Using one key pair for all operations | Expands blast radius and complicates permissions/rotation | Separate key usage and limit allowed operations |
| Generating private key in JVM then calling it HSM-non-exportable after import | Copy already existed in JVM/dumps | Generate directly inside HSM when policy requires |
| Printing **private.getEncoded()** to debug | Exposes raw keys in logs/CI/tickets | Log only key ID, public key fingerprint, and audit metadata |
| Storing Base64 private keys in YAML | Encoding is not encryption | Use KMS/HSM or protected keystores |
| Trusting public keys from requests without authentication | Key substitution/MITM/accepting forged signatures | Certificates/JWKS/trusted registries with identity validation |
| Parsing SPKI and concluding peer is valid | Parsers only validate encoding | Authenticate source, identity, and key usage |
| Using raw DH secret as AES key | Lacks KDF, domain separation, and transcript binding | Use standard key schedules/protocols |
| Treating KeyAgreement success as sufficient MITM defense | Attacker can swap public keys | Authenticated key establishment |
| Failing to reject all-zero X25519 shared secrets | Can produce insecure output | Provider/spec check and reject |
| Omitting key ID/version in metadata | Hard to rotate; Verify/Decrypt picks wrong key | Inventory, versioning, proper key selection |
| Sharing signing keys across test/prod | Non-prod incident spills into prod | Separate material, HSM partitions/roles, and trust |
| Neglecting IAM grants for Sign/Decrypt | HSM can still be abused via APIs | Least privilege, key policies, and audits |
| Rotating signer without updating verifiers | New signatures fail verification | Pre-distribute public keys, monitor caches/acks |
| Destroying private RSA key while encrypted DEKs remain | Data needing retention becomes unreadable | Rewrap/migrate and test restores first |
| Assuming KMS revoke deletes stolen private keys | Attacker still holds off-KMS copy | Replace key, update trust, assess dependent data |
| Restoring DR from snapshots holding old key policies | Revoked keys may be trusted again | Tombstone/state tracking and post-restore reconciliation |
| Testing only the key generation happy path | Misses provider, permission, cache, and migration bugs | Negative, availability, and incident testing |

## 18. Key Pair Generation Review Checklist

Before taking key pair creation and usage to production, verify:

1. **Purpose:** Is the pair for Sign/Verify, Encrypt/Decrypt, or key agreement? Is key usage strictly separated?
2. **Algorithm:** Are RSA-PSS/RSA-OAEP, ECDSA, Ed25519, ECDH, X25519, or KEM chosen per goal and policy?
3. **Strength:** Do RSA modulus, EC curve, and security strength cover the data protection lifetime?
4. **Randomness:** Are private keys generated via suitable CSPRNG/provider/KMS/HSM without weak seeds or bad RNG restores?
5. **Environments:** Are dev/test/prod/DR key material and permissions separated, with exceptions approved?
6. **Generation boundary:** Must the private key be non-exportable and generated **directly inside HSM/KMS**? Can it appear outside that boundary?
7. **Key attributes:** Are key ID, version, algorithm, purpose, owner, state, and allowed operations registered in inventory?
8. **Private key protection:** Are files, memory, dumps, backups, secret managers, and IAM evaluated?
9. **Public key trust:** Do recipients authenticate public keys via PKI/certificates/JWKS/pinning/trusted registries rather than arbitrary inputs?
10. **Self-test:** Are Sign/Verify, KeyAgreement, and format/parameter checks performed without exporting raw private keys?
11. **KDF and protocol:** For DH/ECDH, are authenticated handshakes, KDFs, transcripts, and directional/purpose keys enforced?
12. **Authorization:** Which operations may workloads invoke? Are tenant/resource permissions checked at the application layer?
13. **Rotation:** Are there rotation schedules, public-key rollouts, compatibility plans, key versions, and cache tests?
14. **Revocation:** If a private key leaks or Sign APIs are abused, can you isolate, replace keys, and stop verifiers from trusting old keys?
15. **Dependent data:** Before destroying a private decryption key, are ciphertexts/wrapped DEKs and retention handled?
16. **Backup/DR:** Can recovery work without exposing raw keys into unapproved locations or resurrecting revoked trust?
17. **Auditing:** Are metadata, requester, approvals, API results, key IDs/versions, and incident links recorded without raw keys?
18. **Failure tests:** Have provider outages, unsupported algorithms, wrong public keys, revoked keys, cross-tenant attempts, and snapshot restores been tested?
19. **Crypto agility:** Is there a plan to upgrade algorithms/strengths or adopt post-quantum cryptography if future requirements shift?
20. **Destruction:** Is there evidence of cleared dependencies and confirmed destruction states without confusing scheduled deletion with destroyed?

## 19. Takeaways

- **Key pair generation** produces a mathematically paired **private key** and **public key**; the public key may be distributed **yet its source must be authenticated**, while the private key must be protected.
- **Pick the right primitive before generating:** RSA, ECDSA/Ed25519, and ECDH/X25519 differ in purpose, parameters, and APIs. Never reuse one key type arbitrarily across all operations.
- **CSPRNG, entropy source, provider, and key strength** determine key-material quality from the start. Increasing key size cannot fix a leaked private key or weak RNG.
- **KeyPairGenerator in Java 17** is great for learning; long-lived production keys may require generation **inside KMS/HSM** to prevent private key export.
- **Non-exportable KMS/HSM keys do not waive IAM and auditing:** an attacker compromising a workload can still abuse granted Sign/Decrypt/Derive permissions.
- **Public keys do not authenticate identity by themselves.** Use certificates, trust registries, trusted JWKS issuers, or appropriate standards to block key substitution.
- **Key pairs need a complete lifecycle:** key ID/version, purpose, owner, provisioning, activation, rotation, revocation, destruction, backup/DR, and auditing.
- **Hybrid/envelope encryption** typically uses symmetric DEKs to encrypt data; key pairs authenticate, protect small secrets, or perform key agreement rather than replacing AEAD for large payloads.

To evaluate a secure **key pair generation** process, ask three questions: **"From which source and parameters was this key pair generated, and for which operation?", "Who can use the private key and how do recipients authenticate the public key?", and "If we must replace, revoke, or destroy the key, which signatures, sessions, and ciphertexts will be affected?"** Being able to answer through policies, inventory, KMS/HSM mechanisms, and test results demonstrates that key creation in the system is genuinely secure.
