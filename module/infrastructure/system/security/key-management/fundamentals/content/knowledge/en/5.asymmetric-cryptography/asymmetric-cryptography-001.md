# Asymmetric Cryptography and Key Pair Management

When a service sends data to a partner with whom it has never shared a secret key, or when a recipient needs to verify that a document was actually signed by the issuing system, symmetric cryptography alone does not completely solve the problems of key distribution and source authentication. **Asymmetric cryptography** uses two mathematically related components, commonly called a **public key** and a **private key**. Depending on the algorithm, the key pair serves **public-key encryption**, **digital signatures**, or **key agreement**.

Within the scope of **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, learning asymmetric cryptography is not just about memorizing the names RSA, ECC, or Ed25519. A system must also know **which key is permitted for which operation**, how to distribute public keys reliably, how to keep private keys secure inside a KMS/HSM, how to record audit logs, and how to handle the key lifecycle from **generation, provisioning, storage, usage, and rotation to revocation and destruction**. A mistake at any step can lead to forged signatures, unauthorized decryption, or inability to recover data.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain public/private key pairs and distinguish asymmetric mechanisms from symmetric encryption.
2. Accurately distinguish **public-key encryption**, **digital signatures**, and **key agreement**; choose algorithms suited to the goal.
3. Design *hybrid encryption* using a DEK protection mechanism and data encryption with AES-GCM.
4. Understand the significance of public key authentication, X.509 certificates, PKI, JWKS, and the risks when a public key is substituted.
5. Demonstrate Ed25519 digital signing and AES key protection with RSA-OAEP in Java 17.
6. Plan key management on a KMS/HSM, access control, rotation, revocation, and secure destruction.

## 2. Principles of Asymmetric Cryptography

An asymmetric algorithm generates or uses a mathematically related **key pair**:

~~~text
                 Secure key pair generation
                         |
                +--------+--------+
                |                 |
           Private key        Public key
          kept secret        can be shared
                |                 |
        Sign / decrypt /      Verify signature /
        key agreement         encrypt / key agreement
              (depending on algorithm and purpose)
~~~

The public key is designed to be publishable. With a secure algorithm, parameters, and implementation, possessing the public key **is not sufficient to compute the private key within the computational capability of the considered attack model**. However, this property does not protect against a private key being leaked from Git, logs, backups, heap dumps, overly broad API permissions, or a compromised device.

**A key pair does not mean every private key can both decrypt and sign.** Ed25519 is used for signing/verifying; X25519 is used for key agreement; RSA has separate encryption and signing schemes. The design must bind each key to a specific algorithm and **purpose**.

### 2.1. Comparison with Symmetric Cryptography

| Criterion | Symmetric Cryptography | Asymmetric Cryptography |
|---|---|---|
| Key material | One shared secret key for authorized parties | A pair of public key and private key |
| Typical tasks | Bulk data encryption, AEAD, MAC, key wrapping | Encrypting/protecting small keys, digital signatures, key agreement |
| Examples | AES-GCM, AES-KW, HMAC-SHA-256 | RSA-OAEP, RSA-PSS, ECDSA, Ed25519, X25519 |
| Speed | Typically faster for large data | Typically more resource-intensive per operation |
| Key distribution | Requires secure distribution of the shared secret | Public key can be published but must be **authenticated** |
| Impact of key compromise | Anyone who knows the symmetric key can perform operations within its capability | A leaked private key may allow forged signatures or decryption/key agreement depending on purpose |
| Common mistakes | Reusing AES-GCM nonces, exposing DEKs, overly broad decryption permissions | Trusting a fake public key, choosing the wrong algorithm, leaking or misusing the private key |

In practice, the two types of cryptography often **work together**: asymmetric cryptography to authenticate or establish/protect keys, and symmetric cryptography to encrypt bulk data with good performance.

## 3. Three Groups of Asymmetric Operations to Distinguish

### 3.1. Public-Key Encryption: Encrypting for a Recipient

In a **public-key encryption** scheme such as **RSA-OAEP**, the sender uses the **recipient's authenticated public key** to encrypt a small value; the recipient uses the **corresponding private key** to decrypt.

~~~mermaid
sequenceDiagram
    participant A as Sender
    participant B as Recipient
    A->>A: Fetch and authenticate B's public key
    A->>A: Encrypt(public_B, small secret)
    A->>B: Encrypted secret + algorithm metadata
    B->>B: Decrypt(private_B, encrypted secret)
    Note over B: Only provide plaintext when permissions and algorithm are valid
~~~

**Key point:** encrypting with a public key **does not authenticate the sender**, because anyone who knows B's public key can encrypt for B. If you need to know "who sent it?", you must use a digital signature or an appropriate authentication protocol. At the same time, RSA-OAEP has plaintext size limits based on the RSA modulus and OAEP parameters; it should not be used to encrypt large files directly.

In large systems, public-key encryption is commonly used to protect a short **DEK**, while large payloads are encrypted symmetrically with **AES-GCM**.

### 3.2. Digital Signature: Signing with the Private Key, Verifying with the Public Key

A **digital signature** is created using the **signer's private key** over a specified message/message representation. The verifier uses a **trusted public key** to check the signature.

~~~mermaid
sequenceDiagram
    participant S as Issuing service
    participant K as KMS/HSM holding private key
    participant V as Verifier
    S->>K: Sign(keyRef, bytes to sign)
    K-->>S: Signature
    S->>V: Message + signature + key identifier
    V->>V: Resolve trusted public key and algorithm
    V->>V: Verify(public key, message, signature)
    V-->>S: Valid / invalid result
~~~

For example, **Ed25519** is a digital signature algorithm based on an elliptic curve. It is not used as a mechanism to decrypt AES or RSA ciphertexts. **RSA-PSS** is also a digital signature scheme, whereas **RSA-OAEP** is an encryption scheme: these two names must not be swapped.

A valid signature indicates that the signature matches the message and public key under the algorithm. It **does not prove identity by itself** without a reliable way to establish that the public key belongs to the identified person/service. When a private key is misused, signatures can still be cryptographically valid; **Sign** permissions must be controlled, monitored, and subject to incident response.

**Do not explain digital signatures as "encrypting the message with the private key."** That description is false for Ed25519 and ECDSA and omits mandatory details in RSA-PSS. Use the proper **Sign/Verify** APIs.

### 3.3. Key Agreement: Parties Jointly Derive a Shared Secret

With **ECDH/X25519**, each party has its own private key and corresponding public key. The two parties exchange **public keys**, and each side combines its own private key with the other side's public key to compute a **shared secret**. A protocol-defined **KDF** then derives keying material or session keys from the shared secret.

~~~mermaid
flowchart LR
    A["A: private_A + public_B"] --> S1["Compute shared secret on A's side"]
    B["B: private_B + public_A"] --> S2["Compute shared secret on B's side"]
    S1 --> K["Two mathematically equivalent results"]
    S2 --> K
    K --> D["KDF + transcript/context"]
    D --> E["Session keys for AES-GCM / AEAD"]
~~~

Both sides compute **independently**, without sending private keys or the shared secret over the network. **Plain ECDH/X25519 does not authenticate the peer's public key**: if an attacker substitutes the public key, they can perform a *man-in-the-middle* attack. A complete protocol must authenticate the parties, bind the transcript, and validate necessary conditions on public-key inputs.

When using **ephemeral ECDH** and properly erasing ephemeral secrets, an authenticated protocol can provide **forward secrecy**: a later compromise of long-term authentication private keys is not enough to decrypt past sessions that were securely established. This depends on the entire protocol, not merely choosing the ECDH algorithm name.

### 3.4. Key Transport, KEM, and Key Agreement

Terms that are frequently confused:

| Mechanism | How the shared secret is established | Examples |
|---|---|---|
| **Key transport** | One party selects/generates a key and securely transports it to the other party | Wrapping a DEK with a KEK; encrypting a DEK with RSA-OAEP |
| **Key agreement** | Both parties contribute to compute the same secret | ECDH/X25519 within a protocol |
| **KEM (Key Encapsulation Mechanism)** | The encapsulating party produces an encapsulated ciphertext and a shared secret; the decapsulating party uses its private key to recover the shared secret | A KEM supported by an appropriate protocol and library |

A **KEM does not necessarily allow the sender to pick an arbitrary DEK and encrypt that DEK directly**. Instead, both sides obtain a shared secret after encapsulation/decapsulation and can use a KDF to derive appropriate keys. Always read the semantics of the specific API and protocol.

## 4. Common Algorithms and Parameters

| Algorithm/Scheme | Purpose | Example Implementation Choice | Constraints to Remember |
|---|---|---|---|
| **RSA-OAEP** | Encrypting or protecting small keys | 3072-bit RSA, OAEP with SHA-256 and matching MGF1 | Plaintext size limit; OAEP parameters must match on both sides |
| **RSA-PSS** | Digital signature | RSA with SHA-256, MGF1, and policy-defined salt | Do not replace with raw RSA encryption |
| **ECDSA** | Digital signature over EC curves | NIST P-256 with SHA-256 | Faulty or repeated signing nonce can leak private key; use standard libraries |
| **Ed25519** | EdDSA digital signature | JCA Ed25519 on a supported JDK | Do not use for encrypt/decrypt |
| **X25519** | Key agreement based on a Montgomery curve | Used with a KDF and peer authentication | Not a digital signature; does not establish peer trust by itself |
| **AES-GCM** | Data encryption after obtaining a DEK | AES-256-GCM, 96-bit nonce, 128-bit tag | **Symmetric cryptography**, combined in hybrid encryption |

Key lengths, curves, and algorithms must follow the system's security policy, compatibility requirements, data lifecycle, and regulatory requirements. Do not directly compare "256-bit EC = 256-bit RSA" because their mathematical structures and security levels are not equivalent by representation length alone. Nor can a classical scheme be considered **quantum-resistant** simply by using a longer key; transitioning to post-quantum cryptography requires selecting dedicated standards/protocols.

### 4.1. Hash, Padding, and Encoding Cannot Be Ignored

- For **RSA-OAEP**, you must know the OAEP digest, MGF, and label parameter. Inconsistent configuration between two ends can cause decryption failures or cause implementations to use unintended defaults.
- For **RSA-PSS**, both sides must agree on the digest, MGF, salt length, and message/digest representation per the API.
- For **ECDSA**, signatures have multiple encodings (such as ASN.1 DER or raw r||s format in some protocols). Use the exact encoding specified by the API contract.
- For **Ed25519**, use the exact variant specified by the protocol and the exact message bytes; do not add a pre-hash step under the assumption that "all signing APIs take a hash."
- For **JSON/JWS**, parties must sign and verify the exact bytes specified by the format standard, including encoding and canonicalization when required by the workflow. Do not arbitrarily re-serialize a JSON object with "the same meaning" and expect the signature to remain valid.

## 5. Public Key Authentication Is Just as Important as Protecting the Private Key

A public key **does not need to be secret**, but it must be reliably bound to the right identity, application, or security domain. If an attacker replaces a public key when a service fetches a partner key, the service could encrypt secrets for the attacker or mistakenly verify the attacker's signatures.

### 5.1. PKI and X.509 Certificates

**Public Key Infrastructure (PKI)** provides a model for issuing, distributing, verifying, and revoking certificates. An **X.509 certificate** typically contains the public key, subject information, issuer, validity period, intended key usage, and the CA's signature. A certificate **does not contain the corresponding private key**.

When a client verifies a TLS certificate, it must check the trust path to a configured trust anchor, hostname, validity period, intended usage, permitted algorithms, and revocation policy if required. Simply seeing a public key or a digitally signed certificate **is not enough to trust it** without checking the chain and usage constraints.

### 5.2. JWKS and the `kid` Field

A JWT-issuing service may publish its set of public keys via a **JWKS (JSON Web Key Set)**. The **kid** header of a JWS/JWT is only a **hint for selecting a key** from a list of **already trusted** keys. The verifier must never treat `kid`, a URL, or an algorithm name arbitrarily supplied by the token as a trusted source of public keys.

Example token verification flow:

1. Determine the **issuer** and JWKS endpoint from trusted configuration.
2. Allow only signing algorithms permitted by system policy; verify algorithm compatibility with the key.
3. Use **kid** to select the key within the approved public key set.
4. Verify the signature and critical claims such as **iss**, **aud**, **exp**, and **nbf** according to context.
5. Manage caching and key overlap windows during rotation; handle emergencies if a signing key is compromised.

Signing a token does not encrypt the JWT payload. If **confidentiality** is required, use JWE or encrypt the content with an appropriate solution; do not call a JWS-only token "encrypted."

## 6. Hybrid Encryption and Envelope Encryption

Asymmetric cryptography should not bear the entire load of encrypting large files or databases. A common design:

1. Generate a random symmetric **DEK (Data Encryption Key)**.
2. Encrypt the payload with **AES-GCM** using a unique nonce for that DEK and a defined AAD.
3. Protect the DEK using **RSA-OAEP with the recipient's valid public key**, an appropriate KEM and KDF, or a KEK inside a KMS/HSM.
4. Store/send **ciphertext + tag + nonce + encrypted/wrapped DEK + metadata** needed for decryption.
5. The recipient uses its private key or KMS/HSM unwrap permission to recover the DEK, then verifies the GCM tag and decrypts the data.

~~~mermaid
flowchart TD
    P["Payload to protect"] --> G["AES-GCM Encrypt with DEK + nonce + AAD"]
    D["Random secret DEK"] --> G
    D --> W["Protect DEK with RSA-OAEP / KEK / KEM+KDF"]
    PK["Recipient public key or wrapping KEK"] --> W
    G --> C["Ciphertext + authentication tag"]
    W --> ED["Encrypted/wrapped DEK"]
    C --> O["Complete ciphertext package"]
    ED --> O
    N["Nonce, key reference, algorithm, AAD context"] --> O
    O --> R["Recipient authenticates source and permissions, obtains DEK, verifies tag, decrypts"]
~~~

**A variant:** a KMS system can use a **symmetric KEK** and **GenerateDataKey/Decrypt/ReEncrypt** APIs to wrap the DEK without using an RSA key. A symmetric KEK is **not** an asymmetric private key. What the models have in common is protecting the DEK and restricting key usage by permissions.

### 6.1. Material and Metadata in an Encryption Package

| Component | Classification | Protection Rule |
|---|---|---|
| **Recipient private key** | Secret key material | Keep in a protected store; do not export plaintext unnecessarily |
| **Recipient public key** | Public key material | Authenticate the subject and issuing source |
| **Plaintext DEK** | Secret key material | Short-lived inside a trusted processing boundary |
| **Encrypted/wrapped DEK** | Encrypted key material | Protect access rights, integrity, and unwrap capability |
| **Ciphertext + GCM tag** | Encrypted data and AEAD authentication proof | Never ignore the tag or use data before verification |
| **Nonce/IV** | Per-encryption parameter | Not secret; must never repeat within the scope of the same DEK |
| **keyId, keyVersion, algorithm, formatVersion** | Key/ciphertext metadata | Must be validated and bound to the data and correct context |
| **Tenant ID, record ID, AAD** | Business context and authenticated metadata | Do not store secrets in AAD; verify tenant permissions independently |

**Encrypting for B's public key does not ensure the sender is A.** If an independently verifiable origin is needed, the system should use a digital signature from A or an authenticated protocol, with exact semantics about which data is signed and verified.

## 7. Java 17 Example: Signing and Verifying with Ed25519

Java Cryptography Architecture (JCA) supports using private/public keys through standard interfaces. The example generates an ephemeral key pair in memory, signs a byte array, and then attempts to modify the message:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.Signature;

public final class Ed25519SignatureDemo {
    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("Ed25519");
        KeyPair pair = generator.generateKeyPair();

        byte[] invoice = "invoice=123;total=250000"
                .getBytes(StandardCharsets.UTF_8);

        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(pair.getPrivate());  // Only the signer has the private key
        signer.update(invoice);
        byte[] signature = signer.sign();

        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(pair.getPublic()); // The recipient uses the public key
        verifier.update(invoice);
        System.out.println("Original valid: " + verifier.verify(signature));

        byte[] changed = "invoice=123;total=250001"
                .getBytes(StandardCharsets.UTF_8);
        verifier.initVerify(pair.getPublic());
        verifier.update(changed);
        System.out.println("Changed valid: " + verifier.verify(signature));

        // Do not log private keys, raw seeds, or secret information.
    }
}
~~~

Save as **Ed25519SignatureDemo.java**, then run with JDK 17+:

~~~bash
javac Ed25519SignatureDemo.java
java Ed25519SignatureDemo
~~~

The expected output is **Original valid: true** and **Changed valid: false**. In the demo, the public key is taken from the newly generated key pair so verification runs in the same program. In a real environment, the verifier must **obtain the public key from an authenticated source** and verify the correct issuer/purpose/version, rather than blindly accepting an arbitrary public key in a request.

**Note:** the program does not export the private key to a file. Calling a key export method such as **getEncoded()** may return key material with a software provider; with keys in a KMS/HSM, the private key may only be represented by a handle and cannot be exported. Non-exportability does not replace **Sign** access control.

## 8. Java 17 Example: RSA-OAEP Protecting a DEK, AES-GCM Encrypting the Payload

The second example clearly demonstrates the division of labor: **the RSA public key protects the DEK**, **the RSA private key recovers the DEK**, and **AES-GCM uses the DEK to encrypt/decrypt the payload**. The demo code runs in a single process to simplify testing; distributed systems need corresponding public-key distribution mechanisms and private-key access controls.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.SecureRandom;
import java.security.spec.MGF1ParameterSpec;
import java.util.Arrays;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.OAEPParameterSpec;
import javax.crypto.spec.PSource;

public final class HybridEncryptionDemo {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final OAEPParameterSpec OAEP_SHA256 =
            new OAEPParameterSpec("SHA-256", "MGF1",
                    MGF1ParameterSpec.SHA256, PSource.PSpecified.DEFAULT);

    public record Envelope(byte[] wrappedDek, byte[] nonce,
                           byte[] ciphertextWithTag) {}

    public static Envelope encrypt(
            byte[] plaintext, byte[] aad, java.security.PublicKey recipient)
            throws Exception {
        KeyGenerator keyGenerator = KeyGenerator.getInstance("AES");
        keyGenerator.init(256);
        SecretKey dek = keyGenerator.generateKey();

        // RSA-OAEP explicitly configures both the digest and MGF1 digest.
        Cipher wrap = Cipher.getInstance("RSA/ECB/OAEPPadding");
        wrap.init(Cipher.WRAP_MODE, recipient, OAEP_SHA256);
        byte[] wrappedDek = wrap.wrap(dek);

        byte[] nonce = new byte[12];
        RANDOM.nextBytes(nonce);
        Cipher aes = Cipher.getInstance("AES/GCM/NoPadding");
        aes.init(Cipher.ENCRYPT_MODE, dek, new GCMParameterSpec(128, nonce));
        aes.updateAAD(aad);
        byte[] ciphertextWithTag = aes.doFinal(plaintext);
        return new Envelope(wrappedDek, nonce, ciphertextWithTag);
    }

    public static byte[] decrypt(
            Envelope envelope, byte[] aad,
            java.security.PrivateKey recipientPrivateKey) throws Exception {
        if (envelope.nonce().length != 12) {
            throw new IllegalArgumentException("Invalid nonce size");
        }

        Cipher unwrap = Cipher.getInstance("RSA/ECB/OAEPPadding");
        unwrap.init(Cipher.UNWRAP_MODE, recipientPrivateKey, OAEP_SHA256);
        SecretKey dek = (SecretKey) unwrap.unwrap(
                envelope.wrappedDek(), "AES", Cipher.SECRET_KEY);

        Cipher aes = Cipher.getInstance("AES/GCM/NoPadding");
        aes.init(Cipher.DECRYPT_MODE, dek,
                new GCMParameterSpec(128, envelope.nonce()));
        aes.updateAAD(aad);
        return aes.doFinal(envelope.ciphertextWithTag()); // Verify tag
    }

    public static void main(String[] args) throws Exception {
        KeyPairGenerator rsaGenerator = KeyPairGenerator.getInstance("RSA");
        rsaGenerator.initialize(3072);
        KeyPair recipient = rsaGenerator.generateKeyPair();

        byte[] aad = "tenant=tenant-42;format=v1"
                .getBytes(StandardCharsets.UTF_8);
        Envelope envelope = encrypt(
                "Data to protect".getBytes(StandardCharsets.UTF_8),
                aad, recipient.getPublic());

        byte[] plaintext = decrypt(envelope, aad, recipient.getPrivate());
        System.out.println(new String(plaintext, StandardCharsets.UTF_8));

        try {
            decrypt(envelope, "tenant=tenant-other;format=v1"
                    .getBytes(StandardCharsets.UTF_8), recipient.getPrivate());
            throw new IllegalStateException("Expected authentication failure");
        } catch (AEADBadTagException expected) {
            System.out.println("Wrong AAD rejected");
        }

        // In real applications: do not log DEKs or sensitive plaintext.
    }
}
~~~

Save as **HybridEncryptionDemo.java**, then run with JDK 17+:

~~~bash
javac HybridEncryptionDemo.java
java HybridEncryptionDemo
~~~

The expected output is the properly recovered data and the line **Wrong AAD rejected**. The example uses a **random 96-bit nonce** for a single encryption; if reusing the same DEK across multiple encryptions, you must guarantee the nonce **never repeats within that DEK's scope**, including retries, multiple instances, or recovery after an incident. The example generates a new DEK each time to minimize key usage scope.

### 8.1. Limitations of the Demo Code

1. **No PKI system:** the public key is taken directly from the newly generated pair; production must authenticate the recipient's public key via certificates or an appropriate trust store.
2. **DEK resides in Java memory:** with a KMS/HSM, wrap/unwrap APIs can execute inside a hardware or service boundary, depending on key type and provider capabilities. Do not use the demo to conclude that every KMS allows DEK export.
3. **No metadata management:** must store the exact wrapping key ID/version, OAEP algorithm, nonce, ciphertext/tag, AAD format, and tenant permissions to recover historical data.
4. **Example AAD is a simple string:** when multiple user-supplied fields exist, a **structured, unambiguous, versioned** byte format is required. Never trust a tenant claimed by the request; tenant identity must be verified via access authorization.
5. **No sender authentication:** RSA-OAEP encrypts for the recipient; to verify the author/package, add a digital signature, appropriate MAC, or authenticated communication protocol.
6. **AES-GCM must verify the tag:** never accept plaintext when decryption fails, never ignore errors, and never automatically fall back to an unauthenticated mode.
7. **This is a single-JVM demo:** production requires memory management, handling revoked/destroyed keys, retries, rate limiting, auditing, backups, and traceability per policy.

## 9. KMS/HSM in Asymmetric Key Management

A **KMS (Key Management Service)** provides API-driven lifecycle, metadata, permission, and cryptographic operation management. An **HSM (Hardware Security Module)** is a dedicated hardware environment for protecting key material and performing cryptographic operations per device design. A KMS may use an HSM as its underlying protection layer, but the two concepts are not synonymous.

~~~mermaid
flowchart LR
    App["Authenticated workload"] -->|"Authorized Sign / Decrypt"| K["KMS API + policy"]
    K -->|"Execute with private key"| H["HSM or protected key store"]
    H -->|"Permitted signature / result"| K
    K --> App
    K -->|"Actor, keyId, operation, result"| L[("Audit logs")]
    Pub["Trusted public key store"] -->|"Public key for Verify/Encrypt"| App
~~~

In a **non-exportable private key** model, the application only holds a **key reference/handle**. It sends an authorized signing or decryption request and receives the result without ever retrieving the private key bytes. However, an attacker who compromises a workload with **Sign** permission can still generate signatures directly inside the HSM. Therefore, security must address **two separate attack surfaces**: who can **read the material**, and who can **cause the key to perform an operation**.

### 9.1. Key Material, Metadata, and Access Control

| Component | Examples | Security Requirement |
|---|---|---|
| **Private key material** | RSA private exponent, EC private scalar, Ed25519 seed | Keep secret, restrict export, protect memory/backups |
| **Public key material** | SPKI public key, public JWK | Authenticate subject and integrity |
| **Key reference** | Key ID, version, alias, HSM handle | Validated per tenant/purpose; aliases can change targets |
| **Key policy** | Only workload A has Sign permission | Least privilege; prevent unauthorized modification |
| **Lifecycle metadata** | Created, Active, Disabled, PendingDeletion | Enforce state and handle legacy data |
| **Audit metadata** | Principal, operation, key version, timestamp, result | Do not log raw keys, passphrases, or sensitive plaintext |

**Not all KMS/HSM keys are non-exportable.** Export, import, wrap, and algorithm capabilities depend on the key type and service. Policy administration permissions should not be granted alongside Sign/Decrypt permissions unnecessarily; separation of duties reduces the risk of abuse.

## 10. Asymmetric Key Pair Lifecycle

~~~mermaid
flowchart TD
    A["Generate key pair with secure library/CSPRNG"] --> B["Assign keyId, version, algorithm, purpose, and owner"]
    B --> C["Keep private key secure; distribute authenticated public key"]
    C --> D["Enable Sign/Decrypt/Agreement permissions"]
    D --> E["Use per policy and record audit logs"]
    E --> F["Rotate: generate new pair, publish new public key"]
    F --> G["Stop new operations with old private key"]
    G --> H["Maintain verify/decrypt for historical data when permitted"]
    H --> I["Revoke/disable, destroy when dependencies end"]
~~~

| Stage | Decisions to Make | Common Mistakes |
|---|---|---|
| **Key generation** | Use CSPRNG, policy-compliant algorithm/curve/key size | Generating keys from timestamps or weak random numbers |
| **Provisioning/registration** | Assign ID, version, purpose, owner, tenant, and environment | Reusing one signing/decryption key pair across unrelated purposes |
| **Storage** | Private key in KMS/HSM or protected store; controlled backups | Committing PEM to Git, embedding private keys in images or logs |
| **Usage** | Check permissions, key state, algorithm, context, and audit | API accepting arbitrary key ID, algorithm, or tenant from client |
| **Rotation** | Create new pair, route new requests, handle old public keys | Assuming changing an alias automatically re-encrypts ciphertexts/signatures |
| **Disable/revoke** | Block risky operations, update trust systems | Only deleting an alias without blocking use of a compromised private key |
| **Destruction** | Check historical ciphertexts, signatures, backups, and recoverability | Destroying a decryption private key while old data still depends on it |

### 10.1. Rotation of Signing Keys Differs from Decryption Keys

- **Signing key:** rotating **sign-v2 → sign-v3** means new signatures are created by private key v3. Older documents may still require **public key v2** for verification; keeping public key v2 does not require keeping signing permission on private key v2. If v2 was compromised, historical verification policy also depends on signing timestamps, certificates, and trust evidence.
- **Decryption key:** switching senders to public key **decrypt-v3** only affects new data. Ciphertexts encrypted under public key v2 still require the corresponding private key v2 (or must be migrated via a secure rewrap/re-encryption workflow). Destroying private key v2 too early can cause data loss.
- **Ephemeral key-agreement keys:** use and erase ephemeral private keys per protocol; do not retain copies of ephemeral secrets longer than needed. Session recovery and forward secrecy have distinct requirements unlike archival data-decryption key backups.

### 10.2. Disabling a Key, Revoking a Certificate, and Removing a Public Key Are Different

**Disabling a key in KMS/HSM** restricts operations through that system. **Certificate revocation** changes the certificate's trust status under PKI, via CRL/OCSP or equivalent policy. **Removing a public key from JWKS** may prevent verifiers from finding the key, though cached public keys may still be used until cache expiration. These are distinct actions that must be coordinated when responding to a private key compromise.

### 10.3. Formats and Components Requiring Protection

- **PKCS#8** represents private key information; it can be an unencrypted or encrypted container.
- **SubjectPublicKeyInfo (SPKI)** is the common structure for public keys.
- **DER** is a binary representation; **PEM** is a text representation with headers/footers and Base64 content. **PEM/Base64 does not encrypt for confidentiality by itself.**
- **X.509 certificate** contains a public key and authentication attributes; the private key is not inside the certificate.
- **JWK/JWKS** commonly holds public key information for web tokens; must validate key type, algorithm, `use`, issuer, and trusted source. Never publish private key fields of a JWK.

Example of a PEM header illustrating the format only, **not a real key**:

~~~text
-----BEGIN PRIVATE KEY-----
<BASE64_PKCS8_DER_PLACEHOLDER>
-----END PRIVATE KEY-----
~~~

If a file has **BEGIN PRIVATE KEY**, the private key container is typically unencrypted at the PKCS#8 layer. **BEGIN ENCRYPTED PRIVATE KEY** contains the private key in an encrypted container, though security still depends on the algorithm, KDF, password, and access permissions. Never conclude "a .pem file is safe" just because it is Base64-encoded.

## 11. Deployment Scenario: Signing JWTs and Decrypting Records Between Two Services

A system consists of an **Auth Service**, **API Gateway**, **Document Service**, and **KMS**:

1. **Auth Service** is granted **Sign** permission on private key version **auth-sign-v4** in KMS. API Gateway retrieves the public key from a trusted JWKS/source and verifies the signature, issuer, audience, and token expiration.
2. **Document Service** obtains the partner's public key **doc-encrypt-v2** over an authenticated channel, generates a random AES-256 DEK, encrypts the file with **AES-GCM**, and protects the DEK using an appropriate public-key encryption mechanism.
3. The partner keeps private key **doc-encrypt-v2** inside KMS/HSM and grants decrypt/unwrap permissions only to the workload processing documents for the right tenant.
4. The record stores **key ID/version, algorithm, encrypted DEK, nonce, ciphertext, tag, and AAD context**. Security metadata must be authenticated/bound by format, never trusted from an arbitrary request.
5. When rotating **auth-sign-v4 → v5**, the Gateway needs a policy-defined public-key overlap window to verify still-valid tokens. When rotating **doc-encrypt-v2 → v3**, older data must remain recoverable via private key v2 or be migrated before destruction.
6. KMS logs audit events for **actor, action, resource ID/version, timestamp, result**. Do not log private keys, plaintext DEKs, or document contents.

This example shows that although both use asymmetric cryptography, **signing keys** and **decryption keys** have completely different permissions, lifecycles, and destruction impacts. Do not apply a single policy to all private keys just because they share the PKCS#8 format.

## 12. Common Threats and Defenses

| Threat | Potential Consequence | Countermeasure |
|---|---|---|
| Private key in source code, config, CI logs, or open backups | Can forge signatures or decrypt data depending on purpose | KMS/HSM or proper secret store; secret scanning; rotate on leak |
| Workload with overly broad Sign/Decrypt permissions | Attacker compromising workload uses key without exporting material | Least-privilege IAM; tenant/purpose isolation; audit and anomaly monitoring |
| Substituted public key, JWKS fetched from untrusted URL | Encrypting for attacker or accepting forged signatures | PKI/trust store, pin issuer and endpoint, validate metadata |
| Allowing requests to freely choose `alg`/`kid` without validation | Algorithm confusion or selecting wrong key | Algorithm allowlist, check key type and purpose, fixed key source |
| Misusing raw RSA / PKCS#1 v1.5 | Padding oracle / insecure implementation risks | Use modern protocol-compliant schemes such as RSA-OAEP for new encryption where appropriate |
| Faulty ECDSA nonce or weak CSPRNG | Can expose the private key | Trusted cryptographic libraries, verify randomness source |
| Unauthenticated ECDH peer | Man-in-the-middle | Authenticate public key/peer and bind transcript in the protocol |
| Using RSA to encrypt DEK only while omitting content authentication | Ciphertext/metadata tampered or lacking authenticity | AEAD for payload; authenticate metadata and sender as needed |
| Deleting old decryption key immediately after rotation | Unable to read legacy ciphertexts/backups | Re-encrypt/re-wrap per design, test recovery before destruction |
| Assuming digital signatures protect confidentiality | Payload remains readable | Use encryption if data needs secrecy; signatures solve a different problem |
| Assuming keeping a key in an HSM is sufficient | Signing/decryption APIs can still be abused | IAM, separation of duties, quotas, and monitoring |

## 13. Pre-Production Checklist for Asymmetric Cryptography

1. **Define the goal:** do you need data confidentiality, signer authentication, or key agreement? Choose the right primitive.
2. **Choose parameters:** algorithm, curve/key size, hash, OAEP/PSS, encoding, and format per policy.
3. **Trust public keys:** are issuer/recipient, certificates, or trusted distribution sources authenticated?
4. **Protect private keys:** how is the key generated, where is it stored, is it exportable, who can read the material?
5. **Restrict operations:** who can Sign/Decrypt/DeriveKey? Are policies separated by purpose, tenant, and environment?
6. **Protect data:** if encrypting payloads, use hybrid/envelope encryption and appropriate AEAD; ensure correct nonce, tag, and AAD.
7. **Store metadata:** are key ID/version, algorithm, format, public-key trust, wrapped DEK, and recovery info complete?
8. **Rotation:** will existing documents, JWTs, and ciphertexts continue verifying/decrypting properly after the new key activates?
9. **Revocation and destruction:** have certificate revocation, caches, API permissions, backups, and recoverability been evaluated?
10. **Audit and response:** are key usage actors, actions, and results tracked without exposing sensitive data?

### Self-Check Questions

**Q1.** A recipient only needs to verify an Ed25519 signature. Does it need to receive the private key?

**Answer:** **No.** It needs a trusted public key and the exact message/signature bytes per the protocol.

**Q2.** Why must a partner's public key be authenticated even though it is called a "public key"?

**Answer:** Because a forged public key can cause data to be encrypted for an attacker or cause an attacker's signature to be mistaken for the partner's signature.

**Q3.** Is RSA-OAEP suitable for directly encrypting a 500 MB file?

**Answer:** **No.** RSA-OAEP only handles small plaintexts; a proper design encrypts the file with a DEK/AES-GCM and protects the DEK with RSA-OAEP or an appropriate KMS mechanism.

**Q4.** If two parties exchange X25519 public keys and compute a shared secret, has the partner's identity been authenticated?

**Answer:** **Not necessarily.** ECDH/X25519 itself does not authenticate the peer; an authentication protocol and key-exchange binding mechanism are required.

**Q5.** After generating signing key v2, can public key v1 be deleted immediately without affecting existing data?

**Answer:** **Not by default.** v1 signatures/tokens may still need verification. The transition window must be based on data lifetimes, trust policies, and incident assessment if the old key was compromised.

**Q6.** An HSM prevents exporting the private key. Can a compromised account with Sign permission still create forged signatures?

**Answer:** **Yes.** The HSM protects the key material, but an account with operational permissions can still abuse it. IAM, separation of duties, auditing, and alerting are required.

**Core takeaway:** Asymmetric cryptography provides **public-key encryption, digital signatures, and key agreement** through distinct mechanisms. A secure system must **authenticate public keys, keep private keys secret, use the right algorithm and purpose**, and then combine symmetric encryption, KMS/HSM, access control, auditing, and key lifecycle management for each real-world requirement.
