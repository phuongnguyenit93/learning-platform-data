# Private Key: Private Keys in Cryptographic Systems

In asymmetric cryptography, a **private key** is the secret component of a **key pair** consisting of a private key and a public key. The private key enables a subject to perform operations that someone knowing only the public key cannot perform on their own, such as creating digital signatures, decrypting under a public-key encryption scheme, or participating in establishing a shared secret. The specific operation depends on the **algorithm and usage purpose** of the key pair.

In the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, a private key must be managed throughout the lifecycle **generation → provisioning → storage → usage → rotation → revocation/disablement → destruction**. Keeping the key value secret is a necessary but insufficient condition: a key resting safely inside an HSM can still be abused if an attacker compromises an account authorized to request signing or decryption.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish a private key from a public key, symmetric key, key ID, and digital certificate.
2. Explain how a private key is used for **digital signing**, **decryption**, or **key agreement** depending on the algorithm.
3. Identify *key material*, metadata, and common private key storage formats.
4. Describe how KMS/HSM protects keys, enforces usage permissions, and records audit logs.
5. Apply key lifecycle, rotation, revocation, and destruction principles in real-world systems.

## 2. How Do Private Keys and Public Keys Work Together?

An asymmetric cryptographic algorithm generates a mathematically related key pair:

~~~text
                 Secure key pair generation algorithm
                               |
                      +--------+--------+
                      |                 |
                  Private key        Public key
                  (keep secret)      (can be published)
                      |                 |
                Sign / decrypt /     Verify signature /
                key agreement        encrypt / key agreement
                     (depending on the algorithm used)
~~~

With properly chosen algorithms and key sizes, knowing the public key makes it **computationally infeasible to derive the private key** under current security assumptions. This does not protect against key generation bugs, file leaks, unauthorized memory access, or *side-channel* attacks.

**Not every key pair can be used for every operation:**

| Algorithm / Purpose | What Does the Private Key Do? | What Does the Public Key Do? | Notes |
|---|---|---|---|
| **Ed25519 / EdDSA** | Creates signatures | Verifies signatures | Do not use Ed25519 directly for decryption |
| **ECDSA** (e.g., P-256) | Creates signatures | Verifies signatures | If an ECDSA signing nonce is poorly generated or reused, the private key can be exposed |
| **RSA-OAEP** | Decrypts | Encrypts | Unsuitable for encrypting large amounts of data directly |
| **RSA-PSS** | Creates signatures | Verifies signatures | Hash algorithm and PSS parameters must match accurately |
| **X25519/ECDH** | Combines with peer's public key to compute shared secret | Shared so peer can compute shared secret | Requires a KDF to derive session keys from the agreement output |

**A private key is not an arbitrary password.** It is a mathematical value, seed, or set of valid parameters generated per the algorithm's procedure. A password can be used to encrypt a file containing a private key, but it does not replace a private key.

### 2.1. Private Key, Public Key, and Symmetric Key

| Concept | Key material? | Must Be Kept Secret? | Example |
|---|---|---|---|
| **Private key** | Yes | **Yes** | Ed25519 key of a JWT-issuing service |
| **Public key** | Yes | Usually no, yet source and integrity must be authenticated | Public key for verifying JWTs |
| **Symmetric key / secret key** | Yes | **Yes** | AES-256 key used to encrypt data |
| **Key ID, version, alias** | No; identifying info or metadata | Usually no, yet tampering/swapping must be prevented | **invoice-signing**, version **v3** |
| **Digital certificate** | Structure containing public key and attestation info | Usually public | Server's X.509 certificate |
| **Private key handle** | Not key bytes; a reference to a key | Permission to use reference must be protected | Object ID inside KMS/HSM |

A **symmetric key** such as an AES key is shared for both encryption and decryption; it does not belong to a private/public pair. A **public key** can be distributed widely, yet the recipient must authenticate that it genuinely belongs to the expected subject: if an attacker swaps the public key, the signature check may succeed mathematically while verifying the **attacker's** signature.

## 3. What Operations Does a Private Key Perform?

### 3.1. Digital Signing: Private Key Signs, Public Key Verifies

An invoice-issuing service creates a signature with its private key. The recipient uses a trusted public key to check the signature over the **exact byte sequence that was signed**:

~~~mermaid
sequenceDiagram
    participant S as Signing service
    participant K as KMS/HSM
    participant R as Recipient
    S->>K: Sign(keyId, message/digest)
    Note over K: Uses protected private key
    K-->>S: Signature
    S->>R: Content + signature + keyId
    R->>R: Fetch public key from trusted source
    R->>R: Verify(public key, content, signature)
    R-->>S: Valid or invalid
~~~

A valid signature proves the data was unaltered according to the signature check and that the signature was produced with the ability to use the corresponding private key. **It does not inherently prove identity** if the public key has not been bound to a trusted identity. Digital certificates, PKI, public-key pinning, or an appropriate authenticated key distribution mechanism establish this link. Digital signatures do not automatically guarantee all legal elements of signing intent and non-repudiation if the key has been abused.

Applications that only **verify** do not need the private key. Provisioning the private key to verifiers expands the leakage surface and the risk of signature forgery.

### 3.2. Decryption: Public Key Encrypts, Private Key Decrypts

With the **RSA-OAEP** public-key encryption scheme:

~~~text
Sender:    plaintext -- Encrypt(public key) --> ciphertext
Recipient: ciphertext -- Decrypt(private key) --> plaintext
~~~

Having the public key is insufficient to decrypt ciphertext properly created under RSA-OAEP. Yet the statement "the private key decrypts data" **does not apply to every kind of private key**: an Ed25519 private key is a signing key, not a decryption key.

RSA-OAEP can directly encrypt only data up to a size limited by the key size and hash algorithm. Real-world systems typically use **hybrid/envelope encryption**: using a symmetric DEK to encrypt large payloads with AES-GCM, while a properly designed public-key mechanism encrypts or protects the DEK. Many other KMS systems use a **symmetric KEK**, so one must not equate every KEK with an asymmetric private key.

### 3.3. Key Agreement: Private Key Participates in Establishing a Shared Secret

In **X25519/ECDH**, each side has its own key pair and receives the other side's public key. Each side combines **its own private key** with the **peer's public key** to compute a shared secret; then uses a **KDF** with appropriate context to generate session keys.

~~~mermaid
flowchart TD
    A["Party A: private_A + public_B"] --> S["X25519/ECDH shared secret"]
    B["Party B: private_B + public_A"] --> S
    S --> KDF["KDF and context info"]
    KDF --> AES["Session key for AEAD/AES-GCM"]
~~~

This diagram represents **two independent computations yielding the same result**, not both sides sending their private keys to a central server. Raw ECDH **does not inherently authenticate the peer**: if the peer's public key is swapped, there is a *man-in-the-middle* risk.

In **TLS 1.3**, the private key tied to the server certificate is used primarily for **authentication via signature**, while session protection keys are derived from ephemeral key exchange. One should not say a TLS 1.3 server uses its certificate private key to directly decrypt all HTTPS traffic.

## 4. Key Material, Key Formats, and Key Metadata

### 4.1. How Are Private Keys Stored?

A private key can exist as a byte sequence, a mathematical structure, or an object held inside an HSM/KMS. When saved to files, common formats include:

- **PKCS#8:** a standard structure representing private key information for multiple algorithms; available in unencrypted or encrypted forms.
- **DER:** binary encoding of structures such as ASN.1; does not inherently protect confidentiality.
- **PEM:** text format with headers/footers and Base64 content of binary data. **Base64 is not security encryption**.
- **Key handle / key reference:** an identifier representing a private key object residing inside a device or service; applications can perform sign/decrypt operations without receiving key bytes.

Illustrative structure example, **containing no real key**:

~~~text
-----BEGIN PRIVATE KEY-----
<BASE64_PKCS8_DER_PLACEHOLDER>
-----END PRIVATE KEY-----
~~~

The **BEGIN PRIVATE KEY** header typically describes an unencrypted PKCS#8 private key container at the container layer. The **BEGIN ENCRYPTED PRIVATE KEY** header indicates an encrypted container, though security level still depends on the encryption cipher, key derivation function, and password. A **.pem** or **.key** file is not inherently secure.

### 4.2. How Does Key Material Differ from Metadata?

| Component | Example | Classification | Protection Measures |
|---|---|---|---|
| Private key bytes/seed/scalar | Ed25519 seed, RSA private components | Secret material | Minimize export; encrypt at rest; protect memory; ban logging |
| Public key | Public component of key pair | Public material | Authenticate origin and integrity |
| **keyId, keyVersion** | **billing-signing**, **v4** | Metadata | Select right key/version; prevent unauthorized modification |
| **algorithm, purpose** | **Ed25519**, **SIGN_VERIFY** | Metadata | Check allowlist, correct purpose |
| **owner, tenant, policy** | **billing-service**, **tenant-a** | Governance metadata | IAM, permission partitioning, change management |
| **state, createdAt, rotationDueAt** | ENABLED, timestamps | Lifecycle metadata | Enforce state, rotation schedule, auditing |
| **KMS key reference / HSM handle** | Non-exportable object ID | Reference | Check operation permissions and bind to right tenant |

A Key ID is not a private key. Conversely, a Base64 string containing a private key remains **secret material**, even though it looks like text. Metadata must not be tampered with either: an attacker could alter version, alias, tenant, or policy to point to the wrong key and cause disruption or compromise.

### 4.3. Are Keys Inside KMS/HSM Completely Safe?

A **KMS (Key Management Service)** typically provides APIs for creating, importing, and managing metadata, lifecycle, usage permissions, and auditing per service capabilities. An **HSM (Hardware Security Module)** is a dedicated hardware boundary protecting keys and executing cryptography per device design. A KMS may rely on an HSM, yet the two terms are not synonymous.

A **non-exportable** private key prevents applications from obtaining plaintext key bytes. However, if a compromised principal has **Sign** permission, an attacker can still ask the device to generate valid signatures. Therefore, you must simultaneously:

1. Protect key material from unauthorized export/reading.
2. Restrict **who** can perform **Sign/Decrypt**, with **which key**, in **which tenant/environment**.
3. Separate key policy administration permissions from key usage permissions where possible.
4. Audit caller, operation, key ID/version, timestamp, and outcome; never log keys or sensitive plaintext.

Do not assume every KMS supports every key type, API, or export-prevention mechanism: check the provider's contract and policies.

## 5. Java 17 Example: Using an Ed25519 Private Key for Digital Signing

The following example uses only standard Java libraries: it creates a temporary key pair in memory, signs a document with **PrivateKey**, verifies with **PublicKey**, then modifies the document to verify the signature is no longer valid. This is an educational demo, not a production key management system.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.Signature;
import java.util.Base64;

public final class PrivateKeyDemo {
    private static byte[] sign(byte[] message, PrivateKey privateKey)
            throws Exception {
        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(privateKey);
        signer.update(message);
        return signer.sign();
    }

    private static boolean verify(byte[] message, byte[] signature,
                                  PublicKey trustedPublicKey)
            throws Exception {
        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(trustedPublicKey);
        verifier.update(message);
        return verifier.verify(signature);
    }

    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("Ed25519");
        KeyPair pair = generator.generateKeyPair();

        byte[] document = "invoiceId=123;amount=250000"
                .getBytes(StandardCharsets.UTF_8);
        byte[] signature = sign(document, pair.getPrivate());

        System.out.println("Signature (Base64): "
                + Base64.getEncoder().encodeToString(signature));
        System.out.println("Valid: "
                + verify(document, signature, pair.getPublic())); // true

        byte[] tampered = "invoiceId=123;amount=250001"
                .getBytes(StandardCharsets.UTF_8);
        System.out.println("Tampered valid: "
                + verify(tampered, signature, pair.getPublic())); // false

        // Never export the private key to files or write it to logs.
    }
}
~~~

With JDK 17+, save the code as **PrivateKeyDemo.java** and run:

~~~bash
javac PrivateKeyDemo.java
java PrivateKeyDemo
~~~

Expected output has **Valid: true** and **Tampered valid: false**. The Base64 representation of the signature will change across runs because a new key pair is generated each time. **Base64 of the signature can be published; Base64 of the private key cannot.**

**Lessons from the code snippet:**

1. **PrivateKey** is granted only to the signing operation. Verifiers receive only the **PublicKey** authenticated from a trusted channel.
2. Both sides must use the **exact same byte sequence**. For JSON documents, encoding and canonicalization format must be agreed upon if needed, avoiding mismatches from whitespace, field order, or number representation.
3. Some software providers allow exporting private key bytes; KMS/HSM providers may return a reference object and forbid export. Never invoke key export methods and log the result for testing.
4. In production, you must also protect the signed data, issuer identity policy, and key usage permissions; a valid signature over attacker-chosen data can still cause harm.
5. Ed25519 is **not used** in this example for decryption; asymmetric decryption requires another algorithm/scheme such as RSA-OAEP or a suitable hybrid encryption design.

### 5.1. Signing Flow When the Private Key Resides in KMS/HSM

When using KMS/HSM, applications can pass a **key reference** and data to sign per the API contract without holding the private key:

~~~text
signInvoice(invoice, keyRef):
    1. Authenticate calling workload / tenant.
    2. Check keyRef, key version, purpose=SIGN, and permitted state.
    3. Check caller's Sign permission; canonicalize bytes to sign.
    4. Call KMS/HSM Sign(keyRef, message or digest).
    5. Return signature and key reference to verifier.
    6. Record audit: caller, keyRef, action, timestamp, result.

verifyInvoice(invoice, signature, keyRef):
    1. Retrieve corresponding public key from trusted source.
    2. Check algorithm, trust permissions, verification context.
    3. Verify(publicKey, signed bytes, signature).
~~~

This is **pseudocode**, not the function signature of any specific KMS service. Some signing APIs take a message, others take a pre-hashed digest; follow the API to avoid double-hashing or signing the wrong data.

## 6. Private Key Lifecycle

~~~mermaid
flowchart TD
    A["Generate or import key material"] --> B["Attach key ID, version, owner, purpose"]
    B --> C["Store in protected keystore"]
    C --> D["Activate, authorize Sign/Decrypt"]
    D --> E["Use with auditing"]
    E --> F["Create new key/version on rotation"]
    F --> G["Stop using old key for new operations"]
    G --> H["Wait for dependencies to end, destroy per process"]
~~~

| Phase | What to Do | Mistakes to Avoid |
|---|---|---|
| **Generation** | Use a CSPRNG and vetted cryptographic library; select algorithm and key size per policy | Generating keys from timestamps or insecure `Random` |
| **Registration/Provisioning** | Attach key ID, version, owner, tenant, purpose, specific permissions | Copying one private key across multiple services |
| **Storage** | Prefer protected keystores, restrict export; backup per policy | Committing PEMs to Git, putting keys in container images or CI logs |
| **Usage** | Check principal, state, key purpose; audit operations | Allowing clients to arbitrarily choose key ID or algorithm |
| **Rotation** | Generate new pair, publish new public key, shift new tasks to new version | Thinking changing an alias updates old signatures/ciphertexts |
| **Revocation/Disablement** | Stop or restrict operations, update public key trust systems if needed | Only deleting an alias without blocking signing operations |
| **Destruction** | Check data, historical signatures, backups, and recovery requirements | Destroying a decryption private key while dependent ciphertexts remain |

### 6.1. Rotation of Signing Keys Differs from Rotation of Decryption Keys

**Signing keys:** when transitioning from **sign-v2** to **sign-v3**, old documents still carry **v2** signatures and may need public key **v2** to verify. Destroying private key v2 does not delete public key v2. However, if private key v2 is suspected of compromise, whether old signatures can continue to be trusted depends on signing time, certificate policy, evidence, and incident response processes.

**Decryption keys:** when switching senders to public key **decrypt-v3**, old ciphertexts still need the corresponding private key **decrypt-v2**. Before destroying v2, data must be decrypted/re-encrypted or undergo a proper key-layer transition. Premature destruction can lead to **loss of data recoverability**.

### 6.2. Disabling a Private Key Differs from Certificate Revocation

- **Disable key in KMS/HSM:** blocks or restricts calling operations with the private key in that system.
- **Certificate revocation:** revokes the certificate's trust status in PKI, typically via CRL/OCSP or equivalent verification policies.
- **Stopping public key publication in JWKS:** can affect unexpired JWTs, yet does not automatically purge public key copies cached by verifiers.

If a private key is suspected of compromise, you must **investigate the incident, halt risky usage permissions, replace the key, update trust systems, and evaluate affected data/signatures**. Merely generating a new key pair while leaving the old key active cannot eliminate the compromise's consequences.

## 7. Common Threats and Protection Measures

| Situation | Consequence | Protection Measure |
|---|---|---|
| Private key PEM/PKCS#8 file placed in source code, tickets, or CI logs | Anyone with read access can copy the key | Secret scanning; never commit; replace key if exposed; clean history |
| **Sign** permission granted to too many service accounts | Forged signing possible without extracting key bytes | Least privilege, workload identity, tenant separation, auditing, anomaly alerts |
| Encrypted key file with passphrase stored in the same directory | Both key and password can be stolen | Separate secret management locations, consider KMS/HSM |
| Key material appears in heap dumps, traces, backups | Key leaks via monitoring/storage systems | Restrict dumps, protect backups, control access, never log secrets |
| Weak random source or flawed ECDSA nonce implementation | Key can be predicted/recovered | Use CSPRNG and vetted cryptographic libraries |
| JWT verifier trusts algorithm or public key URL supplied by the token | Verifies signatures with untrusted keys/algorithms | Allowlist algorithms, pin issuer/JWKS, validate iss/aud/exp |
| Multiple tenants share one private key and overly broad permissions | One incident affects multiple tenants | Separate keys/permissions by tenant, application, and purpose per risk |
| Key destroyed before handling dependent ciphertexts | Cannot decrypt historical data | Restore, re-encrypt/re-wrap plan, test before destruction |

Two control questions must be answered separately: **Who can obtain the private key bytes?** and **Who can make the private key perform an operation?** An HSM can reduce the risk of the first question, yet it does not automatically address a compromised account holding Sign permission in the second question.

## 8. Design Scenario: JWT with a Private Key in KMS

Suppose **Auth Service** issues JWTs, **API Gateway** verifies tokens, and **KMS** holds the signing private key:

1. **Key creation:** register an asymmetric signing key pair, attach key ID **auth-signing**, version **v3**, owner **auth-service**; grant Sign permission only to the appropriate workload.
2. **Token signing:** Auth Service builds header/payload per JWS standard, sends exact bytes to sign to KMS, receives signature. Header **kid=v3** is only a reference helping verifiers select the public key.
3. **Verification:** Gateway retrieves the public key from the issuer's **trusted** source, checks signature and conditions **iss**, **aud**, **exp**, **nbf** per policy. Never trust arbitrary key URLs/algorithms suggested by the token.
4. **Rotation:** publish public key **v4** via trusted channel, switch new tokens to private key **v4**, maintain v3 verification capability based on token lifetime, caches, and policy.
5. **Incident response:** if private key v3 is suspected of compromise, stop v3 signing permissions, issue a new key, decide how to block active tokens, and inspect signing operation logs.

Gateway **does not need the private key**. Conversely, Auth Service does not need key administration/deletion permissions if its only duty is signing. Separation of roles creates easily auditable control boundaries.

## 9. Self-Check and Checklist

Before putting a private key into use, verify:

1. **Purpose:** is the key for signing, decryption, or key exchange? Is mixing purposes disallowed?
2. **Algorithm:** do the algorithm, key size, and parameters meet current security requirements?
3. **Origin:** how was the key generated/imported? Are entropy and libraries trustworthy?
4. **Storage:** where is the material? Is it exportable? Who has permission to read files, dumps, and backups?
5. **Access:** who is allowed to Sign/Decrypt? Are tenant, environment, key state, and policy checked?
6. **Metadata:** are ID/version/owner/algorithm/state attached properly and protected against unauthorized modification?
7. **Public-key trust:** do verifiers authenticate the identity bound to the public key?
8. **Rotation:** are old data/signatures still handled properly when versions change?
9. **Revocation/destruction:** are incidents, backups, retention periods, and data dependencies evaluated before destruction?
10. **Audit:** can you log who used the key, when, what they did, and the result, without logging secret material?

### Self-Assessment Questions

**Question 1.** Does a service that only checks invoice signatures need the private key?

**Answer:** **No.** That service needs a trusted public key and the corresponding verification rules.

**Question 2.** A private key inside an HSM cannot be exported. Can IAM and auditing be skipped?

**Answer:** **No.** Someone with Sign/Decrypt permissions can still abuse the key without obtaining the raw key.

**Question 3.** Signing key has been rotated from v2 to v3. Can distribution of public key v2 be stopped immediately?

**Answer:** **Depends on policy.** If tokens or documents signed with v2 still need verification, appropriate verification capability must be kept. If key v2 was compromised, a separate decision is needed on trusting old signatures/tokens.

**Question 4.** An RSA private key used to decrypt old ciphertexts was destroyed, while the public key remains. Can ciphertexts be recovered with only the public key?

**Answer:** **No.** An RSA-OAEP public key is for encryption; the corresponding private key is needed for decryption. Therefore, dependent data must be planned for before destruction.

**Core takeaway:** **A private key is secret key material that creates cryptographic capability**; **key ID, version, purpose, policy, state, and audit** are the controls governing that capability. Managing private keys securely requires simultaneously protecting key secrecy, authenticating public keys, restricting usage permissions, and governing the lifecycle.
