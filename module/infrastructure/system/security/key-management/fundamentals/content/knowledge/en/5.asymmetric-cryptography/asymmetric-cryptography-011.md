# Hybrid Encryption: Combining Asymmetric and Symmetric Cryptography

Suppose Service A needs to send a 200 MB file containing customer data to partner B. B has an RSA key pair; A knows B's public key, yet has no shared secret key. Using RSA to encrypt the entire file directly is unsuitable: schemes like RSA-OAEP can only encrypt small amounts of data per operation, and processing cost is much higher than symmetric encryption. Conversely, AES-GCM is very efficient for encrypting the file, yet A and B do not yet share an AES key.

**Hybrid encryption** solves both problems by **combining an asymmetric mechanism to establish or protect a data key** with **symmetric encryption to protect the payload**. The sender can generate a random AES **Data Encryption Key (DEK)**, encrypt the file with that DEK using AES-GCM, and then encrypt/wrap the DEK to the recipient's trusted public key. Only the party authorized to use the corresponding private key can recover the DEK to decrypt the data.

Within the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, hybrid encryption is a major application combining symmetric cryptography, asymmetric cryptography, digital signatures, KMS/HSM, and envelope encryption. Secure operation requires full lifecycle management—from generation, provisioning, storage, usage, and rotation to revocation and destruction—alongside access controls and auditing.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why hybrid encryption requires both **key establishment/key protection** and **symmetric authenticated encryption**.
2. Distinguish **DEK**, **KEK**, public/private keys, **encrypted/wrapped DEK**, nonce, tag, AAD, and metadata.
3. Compare hybrid encryption based on **RSA-OAEP** with designs based on **KEM + KDF + AEAD**, and distinguish them from key agreement.
4. Describe an encrypted data package containing enough information for the recipient to recover data without exposing key material.
5. Implement a Java 17 example combining **RSA-OAEP/SHA-256** and **AES-256-GCM**, including AAD authenticity verification.
6. Design public-key distribution, KMS/HSM integration, access control, auditing, rotation, recovery, and key-compromise response.

## 2. Why Combine Two Cryptosystems?

### 2.1. Role of Each Component

| Component | Job in Hybrid Encryption | Why Use It? |
|---|---|---|
| **Public-key encryption/KEM/key establishment** | Protects the DEK or establishes a secret to derive the DEK | Eliminates needing both sides to pre-share a plaintext DEK |
| **Recipient private key** | Decrypts wrapped DEK or decapsulates to obtain shared secret | Only an authorized entity can recover the key per design |
| **Symmetric DEK** | Encrypts large payloads via an AEAD like AES-GCM | Efficient for large data and provides data authentication |
| **Nonce + authentication tag + AAD** | Provides AEAD inputs and authentication proof | Detects ciphertext tampering and binds contextual fields |
| **Package metadata** | Records version, algorithm, key reference, formatting info | Enables recipient to select the right key/decryption method and operate across rotations |

Do not oversimplify hybrid encryption as "encrypting with AES and then encrypting with RSA one more time." The **data** ciphertext is normally created only by AES-GCM; the asymmetric mechanism is used to **protect the AES key or establish a key**.

### 2.2. General Flow

~~~mermaid
flowchart TD
    P["Plaintext: file or record"] --> G["AES-GCM Encrypt"]
    D["Random AES DEK"] --> G
    N["Fresh nonce + AAD"] --> G
    G --> C["Ciphertext + authentication tag"]
    R["B's trusted public key"] --> W["RSA-OAEP Wrap DEK"]
    D --> W
    W --> E["Encrypted/wrapped DEK"]
    C --> O["Encryption envelope"]
    E --> O
    N --> O
    M["Version + algorithm + keyId + context"] --> O
    O --> X["Transmit/store protected package"]
    X --> U["B: uses authorized private key to unwrap DEK"]
    U --> V["AES-GCM Verify tag and decrypt"]
    V --> Q["Plaintext only when authentication succeeds"]
~~~

**The public key must be authenticated as belonging to B before A encrypts the DEK.** If an attacker substitutes their own key for B's public key, A will encrypt the DEK for the attacker even though both RSA-OAEP and AES-GCM are implemented properly.

### 2.3. Example with a 200 MB File

The sender performs two sets of operations:

1. Generate an AES-256 DEK using a cryptographically secure random number generator (**CSPRNG**), then encrypt the file with AEAD using a safe nonce and AAD strategy.
2. Encrypt/wrap the **32-byte DEK** using RSA-OAEP with B's public key, rather than feeding all 200 MB into RSA.

The recipient recovers the DEK with the private key and then decrypts the file once authentication checks pass. RSA-OAEP itself does not provide sender authentication; if proving A is the sender is required, add a **digital signature or appropriate protocol authentication mechanism**.

## 3. The KEM/DEM Model and Variants

In cryptographic literature, hybrid encryption is often presented via the **KEM/DEM** paradigm:

- **KEM (Key Encapsulation Mechanism):** generates a shared secret and an encapsulated ciphertext; the recipient uses the private key to decapsulate and obtain the same secret. The secret is typically passed through a **KDF** with appropriate context to generate keying material.
- **DEM (Data Encapsulation Mechanism):** uses the keying material to protect data. In modern designs, the DEM is usually an **AEAD** such as AES-GCM or ChaCha20-Poly1305.

One representation:

~~~text
Sender:
    (kemCiphertext, sharedSecret) = KEM.Encapsulate(recipientPublicKey)
    dek = KDF(sharedSecret, algorithmId || recipientId || context)
    (ciphertext, tag) = AEAD.Encrypt(dek, nonce, plaintext, aad)
    envelope = kemCiphertext || nonce || ciphertext || tag || metadata

Recipient:
    sharedSecret = KEM.Decapsulate(recipientPrivateKey, kemCiphertext)
    dek = KDF(sharedSecret, same context)
    plaintext = AEAD.DecryptAndVerify(dek, nonce, ciphertext, tag, aad)
~~~

This is **conceptual pseudocode**, not the API of a specific KEM. Protocols such as **HPKE (Hybrid Public Key Encryption, RFC 9180)** standardize how KEM, KDF, and AEAD combine with defined formats, parameters, and context. Whenever a suitable standard library/protocol exists, use it rather than building a custom protocol.

### 3.1. How Does RSA-OAEP Directly Encrypting a DEK Differ from Standard KEM?

| Criterion | RSA-OAEP Directly Encrypting DEK | KEM + KDF + AEAD |
|---|---|---|
| Key input | Sender **generates DEK**, encrypts DEK with B's public key | KEM produces a **shared secret** upon encapsulation, then derives DEK via KDF |
| Transported output | RSA-OAEP ciphertext of the DEK | KEM ciphertext and AEAD ciphertext |
| Recipient | RSA private key decrypts the exact DEK | Private key decapsulates; KDF produces the same DEK |
| What must be standardized | OAEP hash, MGF, key size, format, AAD, public key authentication | KEM suite, KDF, AEAD, info/context, format, and public key authentication |
| Sender authentication | **Not included by default** | **Not included by default in base mode**; depends on protocol/authenticated mode |
| Forward secrecy upon long-term recipient key leak | **Not included by default** | **Not included by default** if old packets can be decapsulated with the leaked recipient key |

Do not call any standalone **ECDH/X25519** algorithm a complete KEM. ECDH is a key-agreement operation; turning it into a hybrid encryption protocol requires peer authentication, ephemeral key handling, shared-secret processing, KDF, AEAD, formatting, and input validation. In many designs, high-level protocols already handle those pieces and applications should avoid stitching primitives manually.

### 3.2. Distinguishing from TLS

A **TLS 1.3** connection normally uses ephemeral key exchange to establish AEAD traffic keys, and certificates/signatures to authenticate endpoints. It is a channel-security protocol; it exemplifies **combining asymmetric and symmetric mechanisms**, yet **transport protection does not replace payload encryption for long-term storage**.

If a file is sent over HTTPS and then saved to a database in plaintext, TLS only protected the file while in transit. For confidentiality at rest or across trust boundaries, data-layer encryption is required along with corresponding DEK/KEK management rules.

## 4. How Are Hybrid Encryption and Envelope Encryption Similar and Different?

**Envelope encryption** is the pattern of using a **DEK** to encrypt data and using another key/mechanism to protect the DEK. When the DEK is protected by an **asymmetric public key**, the design is both envelope encryption and hybrid encryption. However, envelope encryption **does not require** asymmetric cryptography: a symmetric KEK inside a KMS can also wrap the DEK.

| Model | Key Protecting DEK | Who Recovers DEK? | Category |
|---|---|---|---|
| **RSA-OAEP + AES-GCM** | Recipient's RSA public key | Matching RSA private key | Hybrid encryption; envelope encryption |
| **HPKE/KEM + AEAD** | KEM creates shared secret; KDF derives AEAD key | Recipient decapsulates with private key | KEM/DEM hybrid encryption |
| **AES-KW + AES-GCM** | Symmetric KEK (e.g., in KMS/HSM) | Entity with Unwrap permission on KEK | Envelope encryption, **not necessarily** asymmetric hybrid |

**Do not equate a KEK with a private key.** In symmetric envelope encryption, the KEK is usually a shared secret key or an internal KMS key; in RSA-style hybrid encryption, the recipient's private key is the secret used to recover the DEK. **Unwrap/Decrypt** permissions, exportability, and lifecycles differ by model.

## 5. Required Components of an Encryption Envelope

An encrypted package must give the recipient enough information to know **the algorithm, key, version, nonce, and bytes to verify**.

| Component | Nature | Secret? | Security Notes |
|---|---|---|---|
| **Recipient private key** | Asymmetric key material | **Yes** | Keep secret; prefer KMS/HSM, restrict export and Decrypt permissions |
| **Recipient public key** | Public key material | No | **Must authenticate** owner, integrity, and usage rights |
| **Plaintext DEK** | Symmetric key material | **Yes** | Randomly generated; kept in trusted memory briefly |
| **Encrypted/wrapped DEK** | Encrypted key material | Needs appropriate protection | Not harmless metadata; restrict arbitrary read/unwrap permissions |
| **Ciphertext + tag** | Encrypted data with authentication | Not secret in the sense of a key | Must verify tag before using plaintext |
| **Nonce/IV** | AEAD parameter | No | For AES-GCM, must **never repeat within the same DEK** |
| **AAD** | Context authenticated but not encrypted | No | Binds tenant, record ID, version, or headers as needed |
| **keyId, keyVersion, algorithm, formatVersion** | Metadata | Usually no | Validate, prevent algorithm downgrade, resolve historical keys |
| **Sender authentication proof** | Digital signature or auth protocol outcome | Not a secret | Required and valid only when signing public key/origin is trusted |

An illustrative JSON envelope might look like:

~~~json
{
  "formatVersion": 1,
  "contentAlgorithm": "AES-256-GCM",
  "keyProtectionAlgorithm": "RSA-OAEP-SHA256-MGF1SHA256",
  "recipientKeyId": "partner-b-encryption",
  "recipientKeyVersion": "v4",
  "encryptedDek": "<BASE64_RSA_OAEP_CIPHERTEXT>",
  "nonce": "<BASE64_12_BYTE_NONCE>",
  "ciphertextWithTag": "<BASE64_CIPHERTEXT_PLUS_16_BYTE_TAG>",
  "aadContext": {
    "tenantId": "tenant-42",
    "recordId": "document-123"
  }
}
~~~

**All Base64 strings above are placeholders**, not real keys or ciphertexts. Base64 is a byte encoding, **not a security encryption algorithm**.

### 5.1. Binding Metadata Properly

AES-GCM authenticates **AAD** and ciphertext via the authentication tag. If **recipientKeyId** sits outside the package without being bound into protected data, an attacker can alter the reference, causing the system to pick the wrong key or fail; worse, if the application trusts unauthenticated fields to make authorization decisions.

Designs should place security-relevant **formatVersion, algorithm, key ID/version, tenant ID, and record ID** into AAD in a **structured, unambiguous** byte format, and then compare them against an **authenticated** context. However, putting a field in AAD does not automatically make its value trustworthy: a caller must never be allowed to claim another tenant's `tenantId` and request decryption.

Furthermore, AEAD only authenticates content **after obtaining the matching DEK**. If authenticating the **entire envelope before unwrapping** or authenticating the **sender** is required, a separate signature/MAC or protocol mechanism covering the relevant parts may be needed. For signatures, define exactly **which bytes are signed**, canonicalization rules, signer key ID, and trusted public key source.

### 5.2. Replay and Data Integrity

A valid envelope can be replayed while **AES-GCM still passes tag verification**. AEAD does not provide anti-replay. Workflows such as payments, control commands, or record updates must enforce **message IDs, sequences, record versions, expirations, and idempotency checks** at the business layer.

Nor is a tag **a digital signature**: any party holding the DEK can produce a valid ciphertext/tag. If you need to prove the package came from A in an asymmetric sense, use an explicitly designed signature/origin-authentication mechanism.

## 6. Java 17 Example: RSA-OAEP Protecting a DEK and AES-256-GCM Encrypting Data

This example uses **Java Cryptography Architecture (JCA)** and JDK 17+ to illustrate key material flow. The sender holds the recipient's **authenticated public key**, generates a random AES-256 DEK, encrypts the payload with AES-GCM, and **wraps the DEK** with RSA-OAEP. The recipient **unwraps the DEK** with its private key and verifies the GCM tag.

The code runs inside one JVM for observability and is not a complete KMS service. The RSA pair is freshly generated in the demo; in production, the recipient's private key should be protected by a KMS/HSM or appropriate keystore, and the public key must come from a trusted source.

~~~java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.SecureRandom;
import java.security.spec.MGF1ParameterSpec;
import java.util.Base64;
import java.util.List;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.OAEPParameterSpec;
import javax.crypto.spec.PSource;

public final class HybridEncryptionExample {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final int NONCE_BYTES = 12;  // 96-bit GCM nonce
    private static final int TAG_BITS = 128;
    private static final String KEY_ID = "partner-b-key";
    private static final String KEY_VERSION = "v1";

    private static final OAEPParameterSpec OAEP_SHA256 =
            new OAEPParameterSpec(
                    "SHA-256", "MGF1",
                    MGF1ParameterSpec.SHA256, PSource.PSpecified.DEFAULT);

    public record Envelope(
            String recipientKeyId,
            String recipientKeyVersion,
            String encryptedDekBase64,
            String nonceBase64,
            String ciphertextWithTagBase64
    ) {}

    // Formatted, length-prefixed AAD prevents field ambiguity.
    private static byte[] aad(String tenantId, String recordId,
                              String keyId, String keyVersion)
            throws Exception {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        try (DataOutputStream data = new DataOutputStream(out)) {
            for (String value : List.of(
                    "envelope-format-v1", "AES-256-GCM",
                    "RSA-OAEP-SHA256-MGF1SHA256",
                    tenantId, recordId, keyId, keyVersion)) {
                byte[] encoded = value.getBytes(StandardCharsets.UTF_8);
                data.writeInt(encoded.length);
                data.write(encoded);
            }
        }
        return out.toByteArray();
    }

    public static Envelope encrypt(
            PublicKey trustedRecipientKey,
            String authenticatedTenant,
            String recordId,
            byte[] plaintext) throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256);
        SecretKey dek = generator.generateKey();

        byte[] nonce = new byte[NONCE_BYTES];
        RANDOM.nextBytes(nonce);

        Cipher aes = Cipher.getInstance("AES/GCM/NoPadding");
        aes.init(Cipher.ENCRYPT_MODE, dek,
                new GCMParameterSpec(TAG_BITS, nonce));
        aes.updateAAD(aad(authenticatedTenant, recordId,
                KEY_ID, KEY_VERSION));
        byte[] ciphertextWithTag = aes.doFinal(plaintext);

        // OAEP digest and MGF1 digest are explicitly configured.
        Cipher rsa = Cipher.getInstance("RSA/ECB/OAEPPadding");
        rsa.init(Cipher.WRAP_MODE, trustedRecipientKey, OAEP_SHA256);
        byte[] encryptedDek = rsa.wrap(dek);

        return new Envelope(
                KEY_ID,
                KEY_VERSION,
                Base64.getEncoder().encodeToString(encryptedDek),
                Base64.getEncoder().encodeToString(nonce),
                Base64.getEncoder().encodeToString(ciphertextWithTag));
    }

    public static byte[] decrypt(
            PrivateKey authorizedRecipientKey,
            String authenticatedTenant,
            String recordId,
            Envelope envelope) throws Exception {
        // Production must resolve keyId/version and check permissions
        // from a trusted registry/KMS before calling this method.
        if (!KEY_ID.equals(envelope.recipientKeyId())
                || !KEY_VERSION.equals(envelope.recipientKeyVersion())) {
            throw new IllegalArgumentException("Unexpected key reference");
        }

        byte[] nonce = Base64.getDecoder()
                .decode(envelope.nonceBase64());
        if (nonce.length != NONCE_BYTES) {
            throw new IllegalArgumentException("Invalid GCM nonce");
        }

        byte[] ciphertextWithTag = Base64.getDecoder()
                .decode(envelope.ciphertextWithTagBase64());
        if (ciphertextWithTag.length < TAG_BITS / 8) {
            throw new IllegalArgumentException("Missing GCM tag");
        }

        Cipher rsa = Cipher.getInstance("RSA/ECB/OAEPPadding");
        rsa.init(Cipher.UNWRAP_MODE, authorizedRecipientKey, OAEP_SHA256);
        byte[] encryptedDek = Base64.getDecoder()
                .decode(envelope.encryptedDekBase64());
        SecretKey dek = (SecretKey) rsa.unwrap(
                encryptedDek, "AES", Cipher.SECRET_KEY);

        Cipher aes = Cipher.getInstance("AES/GCM/NoPadding");
        aes.init(Cipher.DECRYPT_MODE, dek,
                new GCMParameterSpec(TAG_BITS, nonce));
        aes.updateAAD(aad(authenticatedTenant, recordId,
                envelope.recipientKeyId(),
                envelope.recipientKeyVersion()));
        return aes.doFinal(ciphertextWithTag); // Must verify tag
    }

    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("RSA");
        generator.initialize(3072);
        KeyPair recipient = generator.generateKeyPair();

        // Sender authenticated recipient's public key outside this demo.
        Envelope stored = encrypt(
                recipient.getPublic(), "tenant-42", "document-123",
                "Confidential file to protect".getBytes(StandardCharsets.UTF_8));

        byte[] restored = decrypt(
                recipient.getPrivate(), "tenant-42", "document-123", stored);
        System.out.println(new String(restored, StandardCharsets.UTF_8));

        try {
            decrypt(recipient.getPrivate(), "tenant-OTHER",
                    "document-123", stored);
            throw new IllegalStateException("Expected AAD rejection");
        } catch (AEADBadTagException expected) {
            System.out.println("Wrong tenant AAD rejected");
        }

        // Demo only prints dummy plaintext. Never log DEKs, private keys,
        // or real data plaintext in applications.
    }
}
~~~

Save as **HybridEncryptionExample.java** and run:

~~~bash
javac HybridEncryptionExample.java
java HybridEncryptionExample
~~~

On JDK 17 with providers supporting these transformations, expected output includes the decrypted demo content and **Wrong tenant AAD rejected**. Ciphertext and encrypted DEK change across runs because the program generates a fresh key and random nonce each time.

### 6.1. Why Does the Code Use RSA-OAEP Instead of Custom RSA?

- **RSA-OAEP** is a padded encryption scheme designed for public keys; the code performs neither raw RSA nor custom padding.
- Configuring **OAEPParameterSpec** explicitly sets the **SHA-256** digest and **MGF1 SHA-256** digest. If two ends use different MGF1 hashes, unwrapping can fail.
- With 3072-bit RSA and OAEP SHA-256, plaintext limit per encryption is **384 − 2×32 − 2 = 318 bytes**. An AES-256 DEK is **32 bytes**, fitting cleanly; large files do not.
- **Cipher.WRAP_MODE/UNWRAP_MODE** accurately expresses protecting a **key**, rather than encrypting a large document with RSA.

### 6.2. Limitations of the Example

1. **Public key trust is pre-assumed.** The demo uses a newly generated pair's public key. Production requires certificates/PKI, trust stores, pinning, or authenticated distribution channels.
2. **No real KMS/HSM.** The private key lives in the JVM for illustration. KMS/HSM providers may only allow Decrypt/Unwrap operations via key handles and dedicated APIs; not all keys are exportable/importable.
3. **No historical version list.** The demo hardcodes `KEY_ID` and `KEY_VERSION`. In production, decryption services must resolve the exact key from authenticated metadata, versions, tenants, and policies.
4. **AAD is reconstructed from trusted context.** The code requires tenant and record IDs from an authenticated caller. Taking those values blindly from an unverified request is insufficient.
5. **No sender authentication.** Anyone holding B's public key can create a new envelope for B. To accept data only from A, add a digital signature or protocol authentication mechanism.
6. **Anti-replay is not implemented.** The exact same envelope can still be decrypted again. Business systems must track message IDs, sequences, and processing state.
7. **Cannot control every byte in Java memory.** In the example, DEK, plaintext, and keys live on the heap for simplicity. Production must minimize lifetimes, restrict dumps/traces/logs, and handle plaintext according to sensitivity.
8. **Do not reuse a DEK indefinitely.** The code generates a DEK per envelope; if reusing a DEK across records, you must ensure GCM nonces are **unique under the same key** and cap encryption counts.

## 7. Digital Signatures and Hybrid Encryption: When to Combine Them?

Hybrid encryption protects data **confidentiality** for an authorized recipient. However, it **does not prove who the sender is**. For example, partner B publishes a public key so any customer can send confidential data: both A and an attacker can use this public key to create a cryptographically valid envelope.

If B only accepts records issued by A, **A must be authenticated** via mTLS, a digital signature over the envelope, or an equivalent mechanism per system design.

~~~mermaid
sequenceDiagram
    participant A as Sender A
    participant B as Recipient B
    A->>A: Authenticate B's encryption public key
    A->>A: Create hybrid encryption envelope
    A->>A: Sign specified data/package with A's signing private key
    A->>B: Envelope + signature + signing key reference
    B->>B: Verify A's signing public key from trusted source
    B->>B: Verify signature and check recipient/tenant/policy
    B->>B: Unwrap DEK, verify AEAD tag, decrypt
    B-->>A: Process or reject per verification result
~~~

The signature must cover **explicitly defined bytes**: typically format version, algorithms, recipient key reference, encrypted DEK, nonce, ciphertext/tag, and security metadata. Design stable canonicalization and avoid signatures covering only one field while others can be swapped.

Signing/encryption order (**sign-then-encrypt**, **encrypt-then-sign**, or authenticated protocol composition) carries distinct properties regarding verifiability, signer privacy, and metadata. Choose a **standard protocol** and follow its rules; never assume one order fits all scenarios.

## 8. Protecting Keys with KMS/HSM in Real Architectures

**KMS (Key Management Service)** manages key identities, operation permissions, states, versions, policies, and auditing per service capability. **HSM (Hardware Security Module)** protects material inside a dedicated hardware boundary and executes cryptographic operations per device design. A KMS can use an HSM underneath.

In hybrid encryption, two patterns are common:

| Architecture | How Key Material Is Used | Advantages and Notes |
|---|---|---|
| **Public key outside app; private key in KMS/HSM** | Sender encrypts DEK with public key; recipient calls Decrypt/Unwrap with private key via key reference | Recipient needs not export raw private key. Must restrict Decrypt permissions and publish accurate public keys/versions |
| **DEK/KEK via KMS envelope encryption** | Application obtains or uses DEK via API; symmetric KEK resides in KMS/HSM | Suitable for internal data storage; not necessarily asymmetric hybrid, yet shares DEK protection and auditing needs |

A **non-exportable** private key prevents the application from reading key bytes, yet does not stop a compromised account from **calling Decrypt** to recover DEKs if it holds that permission. Therefore, control both **who can read key material** and **who can invoke the key**.

### 8.1. Segregation of Operation Permissions

| Principal | Permissions Needed | Permissions Normally Unneeded |
|---|---|---|
| **Sender A** | Read B's public key from trusted source, encrypt payload, send envelope | B's decryption private key; administer or destroy B's keys |
| **Decryption service B** | Decrypt/Unwrap with exact key ID, version, tenant, purpose | Export raw private key; edit policies; read other tenants' keys |
| **Key administrator** | Create, rotate, configure policies, and schedule deletion | Decrypt arbitrary business data unless approved |
| **Auditor** | View action logs, key references, and status | DEKs, private keys, plaintext, or secrets inside context |
| **Signature verification service** | Access A's signing public key via trust store | A's signing private key |

Logs should record **principal, action, keyId/version, tenant, request/correlation ID, timestamp, and outcome**. Never log **plaintext DEKs, private keys, passphrases, plaintext, or secret tokens**. If encryption context contains sensitive data, never dump the entire context automatically into logs.

## 9. Key Lifecycle and Impact on Historical Data

~~~mermaid
flowchart TD
    A["Generate recipient key pair and DEK per policy"] --> B["Register key ID, version, purpose, and owner"]
    B --> C["Protect private key; publish trusted public key"]
    C --> D["Encrypt/Unwrap per permissions and store envelope"]
    D --> E["Audit, enforce usage limits, evaluate rotation"]
    E --> F["Create new key pair/KEK"]
    F --> G["New data references new version"]
    G --> H["Rewrap/re-encrypt or retain decrypt-only for old data"]
    H --> I["Verify backups, recovery, and dependencies"]
    I --> J["Disable, revoke, or destroy old key per workflow"]
~~~

| Event | What Changes? | Impact on Encrypted Envelopes |
|---|---|---|
| **Creation/provisioning** | New recipient key pair and DEK | Attach key reference, version, owner, purpose, and policy |
| **Usage** | Generate DEK/nonce; wrap DEK and encrypt payload | Store encrypted DEK, nonce, ciphertext/tag, AAD, and recovery metadata |
| **Rotate recipient key** | Recipient's public/private pair changes | New packets encrypt to new public key; old packets still need old private key or migration |
| **Rotate DEK** | DEK encrypting payload changes | Changing DEK of legacy data requires decrypting/re-encrypting the data |
| **Rotate symmetric KEK** | Replace wrapping KEK in envelope encryption | Can rewrap DEK without changing AES-GCM payload ciphertext, depending on API |
| **Disable/revoke** | Narrow usage permissions or trust status | Can block decrypting old packets; requires transition planning |
| **Destroy** | Private key/KEK can no longer be used | Historical packets relying on that key may lose recoverability |

### 9.1. Rewrap vs. Re-Encrypt

**Rewrap** changes the **DEK protection layer**—for instance, unwrapping the DEK with the old private key and re-encrypting the **same DEK** with the new public key. If the DEK does not change, the payload's AES-GCM ciphertext **can remain unchanged**, yet all metadata/AAD referencing the key version must be handled consistently.

**Re-encrypt** uses a **new DEK** to re-encrypt the data plaintext. This requires authorized plaintext access and must generate a new nonce/tag under the new key and AAD. If a DEK was ever exposed or a GCM nonce was ever repeated, merely rewrapping the old DEK **does not fix** the risk to the data.

**Subtle point:** if the AES-GCM AAD bound **recipientKeyVersion=v1**, simply editing metadata to **v2** during rewrapping will cause tag verification to fail. Systems must design explicitly: either keep wrapping metadata separate from payload AAD where appropriate and authenticate it separately, or perform controlled payload re-encryption/re-authentication under the new context. Never "change the label" and bypass verification failures.

### 9.2. Does Forward Secrecy Happen Automatically?

**No.** If the sender stores many RSA-OAEP envelopes encrypted to B's long-term public key, an attacker who records old envelopes and later obtains B's private key **can decrypt old DEKs** and read the data. AES-GCM does not fix this weakness.

Forward secrecy requires a **protocol** with ephemeral session secrets created and properly erased, alongside proper authentication and state handling. Switching to ECDH/HPKE base mode with a static recipient private key does not automatically guarantee that a future compromise of the recipient key cannot decrypt previously captured records.

### 9.3. Managing Old Public Keys and Certificates

When B rotates private keys, senders must receive the **new public key from a trusted source** and stop encrypting new data to the old version per policy. B may need to retain **Decrypt-only** permission with the old private key long enough to read legacy data or perform rewrapping. If the private key leaks, assess captured historical packets and execute incident response immediately.

If public keys are issued via **X.509 certificates**, **certificate revocation** (CRL/OCSP/trust policy) differs from **disabling a private key in KMS**. Stopping public-key publication likewise does not clear cached or copied keys. These mechanisms must be coordinated according to the response objective.

## 10. Common Mistakes and Threats

| Design Mistake | Risk | Control |
|---|---|---|
| Using RSA-OAEP to encrypt large files directly | Exceeds plaintext limit and poor performance | Encrypt payload with AEAD; protect key with RSA/KEM |
| Not authenticating recipient's public key | Encrypting DEK for attacker's key | PKI, trust store/pinning, verify recipient and key usage |
| Equating encrypting for B with proving A is the sender | B accepts envelopes from impersonators | Digital signatures, mTLS, or origin-authentication protocol |
| Rolling custom KEM/KDF/AEAD without checks | Mixing wrong context, misusing raw shared secret, broken formatting | Use HPKE/standard protocols and vetted libraries when feasible |
| Repeating AES-GCM nonce with the same DEK | Can break confidentiality and authenticity | Unique nonce per key; cap usage count; rotate DEK |
| Ignoring tag or releasing plaintext before verify | Tampered data enters business logic | Use plaintext only after AEAD verification succeeds |
| AAD missing tenant/record, or taken from untrusted input | Ciphertext swapping or cross-context bypass | Bind needed metadata, take tenant from trusted identity, enforce IAM |
| Granting overly broad Decrypt/Unwrap permissions | Compromised workload decrypts without exporting private key | Least privilege, key policy per workload/tenant/purpose, auditing |
| Storing plaintext DEKs/private keys in logs, Git, CI, or open backups | Key exposure, loss of data security | KMS/HSM, avoid export, protect secrets, scrub sensitive values from logs |
| Changing only key ID during rotation without rewrap/re-encrypt | Cannot decrypt old packets or AAD mismatches | Migration plan and versioned data validation |
| Destroying old private key too early | Historical ciphertext DEKs lost | Verify restore/recovery, wait out dependencies, require destruction approval |
| Replaying valid envelopes | Duplicate business execution despite valid tags | Message ID, sequence, expiry, and idempotency |
| Believing long keys are "quantum-resistant" | Misjudging store-now-decrypt-later risks | Track post-quantum standards, migration roadmaps, and crypto agility |

## 11. Architecture Scenario: Sending Confidential Documents Across Two Organizations

Suppose **Service A** in Organization A sends customer records to **Service B** in Organization B. Both need to ensure only B can read the data, B verifies the true sender, and all actions are traceable.

**Proposed workflow:**

1. **Provision key identities:** B generates an encryption key pair managed in KMS/HSM; publishes the public key and key ID/version via a trusted certificate/registry. A generates or uses a dedicated signing private key with Sign permission.
2. **Authenticate recipient:** A verifies B's public key/certificate, algorithm, and key usage. A never accepts a substitute public key simply from a request-supplied URL.
3. **Encrypt:** A generates a random DEK and encrypts the file with AES-GCM; unique nonce within DEK scope; AAD binds tenant, document ID, format, and security fields.
4. **Protect DEK:** A wraps the DEK using the public-key encryption or KEM mechanism agreed with B, creating an envelope with key reference and decryption parameters.
5. **Authenticate origin:** A signs the specified envelope fields; B verifies the signature against A's signing public key fetched from a trusted source. If mTLS/another protocol is used, verification must preserve the required semantics.
6. **Authorized decryption:** B checks recipient, tenant, and policy; calls KMS/HSM Decrypt/Unwrap with the right private key/version; verifies the AES-GCM tag before releasing plaintext into trusted processing.
7. **Audit and anti-replay:** both sides log correlation ID, message ID, key reference, principal, action, and outcome. B rejects duplicate requests per business rules.
8. **Rotation/recovery:** B publishes the new public key before shifting traffic, handles old envelopes with permitted old private keys or controlled rewrapping, and destroys keys only after confirming recoverability.

In this workflow, **mTLS secures the connection**, **digital signatures authenticate the sender**, **hybrid encryption keeps payload confidential**, **KMS/HSM protects key usage**, and **auditing and lifecycle policies** support secure operations. These layers solve distinct problems and must work in concert.

## 12. Checklist When Designing Hybrid Encryption

1. **Security goals:** what level of confidentiality, integrity, sender authentication, anti-replay, and/or forward secrecy is needed?
2. **Vetted mechanisms:** using RSA-OAEP + AEAD or KEM/KDF/AEAD per standard protocol; are all algorithms and parameters explicitly identified?
3. **Public-key trust:** does the sender authenticate the recipient's public key and verify owner, key usage, status, and expiration?
4. **DEK protection:** is the DEK generated by CSPRNG/KMS; kept out of logs/configs; governed by key lifetime, scope, and rotation policies?
5. **Nonce and AEAD:** is the nonce non-repeating per DEK, tag verified, and AAD canonicalized and reconstructed properly?
6. **Metadata:** does the envelope include key ID/version, format, algorithm, nonce, ciphertext/tag, and encrypted DEK sufficient for historical decryption?
7. **Sender authentication:** if needed, is there a signature or origin-authentication protocol covering the right data?
8. **Least privilege:** who can Sign, Encrypt, Decrypt/Unwrap, Rotate, and Destroy? Are roles, tenants, and environments separated?
9. **Recovery on rotation:** do you know when to rewrap vs. re-encrypt, how to handle AAD, and backups before key destruction?
10. **Audit and incident response:** are actor/action/outcome logged without leaking keys? Is there a response plan if a private key or DEK leaks?

### Self-Assessment Questions

**Q1.** Why not use RSA-OAEP to directly encrypt a 200 MB file?

**Answer:** RSA-OAEP only processes small plaintexts determined by key length and parameters. Appropriate designs encrypt the file with AES-GCM and use RSA-OAEP to protect the small DEK.

**Q2.** Does an envelope encrypted for B's public key prove it came from A?

**Answer:** **No.** Anyone holding B's public key can create an envelope for B; a signature or origin-authentication protocol is required if proving A is needed.

**Q3.** B stores its RSA private key in a non-exportable HSM. Can Decrypt permission still be abused?

**Answer:** **Yes.** Anyone with Decrypt/Unwrap permission can make the HSM decrypt encrypted DEKs without exporting the raw private key; IAM, permission scoping, auditing, and monitoring are required.

**Q4.** When rotating the recipient private key from v1 to v2, can you simply change `keyVersion` in old JSON envelopes?

**Answer:** **No.** Old encrypted DEKs remain tied to private key v1. You must preserve v1 unwrapping or run controlled rewrapping; if AAD binds the version, handle that AAD binding accordingly.

**Q5.** Does changing the KEK protecting the DEK mean the AES-GCM data has been encrypted with a new DEK?

**Answer:** **No.** Rewrapping only replaces the key/method protecting the DEK. Changing the DEK requires re-encrypting the data via a secure process.

**Q6.** Does hybrid encryption based on a long-term public key provide forward secrecy by default?

**Answer:** **No.** If the long-term recipient private key is later compromised, captured historical encrypted DEKs can be decrypted. Forward secrecy requires protocols with ephemeral secrets and appropriate key-handling guarantees.

**Core takeaway:** Hybrid encryption combines **asymmetric key establishment/protection** with **efficient symmetric AEAD encryption**. A secure design requires authenticating public keys, choosing the right algorithms/protocols, protecting DEKs and private keys, binding metadata, restricting Decrypt/Unwrap permissions, auditing, and planning rotation/recovery for both new and historical data.
