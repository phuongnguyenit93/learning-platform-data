# Encapsulation (Key/Secret Encapsulation for Key Establishment)

In the **Key establishment** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, **encapsulation** typically refers to the operation of **encapsulating a shared key/secret using a Key Encapsulation Mechanism (KEM)**. A KEM lets one party use the recipient's **public encapsulation key** to produce a **shared secret** and an **encapsulation ciphertext**; the recipient uses their corresponding **private decapsulation key** to recover the same shared secret. From this shared secret, the protocol can derive session keys to encrypt data with AES-GCM or an equivalent AEAD.

Key point: **A KEM is not an arbitrary data encryption algorithm, and encapsulation does not mean taking an existing AES key and encrypting it directly with a public key**. Encrypting/wrapping an existing DEK is *key transport* or *key wrapping*; a true KEM normally generates the shared secret **during encapsulation**. The two approaches can be combined when building **envelope encryption**, yet should not be conflated.

For key management, a secure design must also address public-key authentication, KDF, AEAD, protocol context, handling forged ciphertexts, actual `Encapsulate`/`Decapsulate` permissions of SDKs and KMS/HSMs, key rotation, and keeping old data readable. This lesson moves from principles to implementation, operations, and common security pitfalls.

## 1. Learning objectives

After this lesson, you can:

- Describe the three algorithms **KeyGen**, **Encaps**, and **Decaps**, along with the roles of `pk`, `sk`, `ct`, and `ss`.
- Distinguish **KEM**, **ECDH/DHKEM**, **RSA-OAEP key transport**, **key wrapping**, **HKDF**, and **AEAD**.
- Explain what a KEM provides and what it **does not automatically guarantee**, especially sender authentication, replay protection, and forward secrecy.
- Understand classical and post-quantum algorithm selection issues, including **ML-KEM** and standardized hybrid combination mechanisms.
- Analyze architectures that generate session keys/DEKs, using KMS/HSM, IAM, auditing, key IDs, and rotation without losing the ability to read historical ciphertexts.
- Identify decapsulation errors, malicious ciphertext handling, out-of-trust-domain keys, and risks when private keys are compromised.

## 2. Minimal KEM model

A KEM has three conceptual operations:

```text
KeyGen() -> (pk, sk)

Encaps(pk) -> (ct, ss_sender)

Decaps(sk, ct) -> ss_recipient

When key pair and ciphertext are valid:
    ss_sender == ss_recipient
```

Here:

| Symbol | Meaning | Must remain secret? |
| --- | --- | --- |
| `pk` | Public key for **encapsulation**; belongs to the right recipient and algorithm. | Not secret, **yet its origin must be authenticated**. |
| `sk` | Private key for **decapsulation**. | **Yes**; requires least privilege, protected in appropriate KMS/HSM/keystore. |
| `ct` | Encapsulation ciphertext, sent to the recipient so both sides derive the same secret. | Usually public; must be treated as **untrusted input**. |
| `ss` | Shared secret produced by the KEM algorithm. | **Yes**; never log and never transmit in plaintext. |
| `enc` | Some protocols like HPKE call the encapsulated key data `enc`. | Public; do not confuse with application data ciphertext. |
| `K_session` | Session key derived from `ss` via the protocol's KDF. | **Yes**; use only for its intended purpose. |

```mermaid
sequenceDiagram
    participant R as Recipient
    participant S as Sender
    Note over R: KeyGen -> public pk, private sk
    R->>S: Publish pk over an authenticated channel
    S->>S: Encaps(pk) -> ct, ss_sender
    S->>S: KDF(ss_sender, context) -> K_session
    S->>R: ct + data ciphertext/tag
    R->>R: Decaps(sk, ct) -> ss_recipient
    R->>R: KDF(ss_recipient, context) -> same K_session
    R->>R: AEAD verify/decrypt data
```

**Correctness** of a KEM means that when generating a valid key pair and encapsulation, `Decaps(sk, ct)` yields the same secret the sender obtained. Security is defined more strictly through attack models; two sides computing the same secret cannot be taken to imply **authenticity of every message**.

### 2.1. Why can a secret be exchanged without sending the secret?

The sender does not need to know `sk`. `Encaps(pk)` generates `ct` and `ss`; given the public key and standard parameters, an adversary observing `ct` cannot feasibly deduce `ss`. The recipient holding the corresponding private key can process `ct` and recover `ss`.

The security mechanism relies on the KEM algorithm, parameters, randomness source, and correct implementation. The public key is not a secret, yet if the sender receives **an attacker's substituted public key**, the sender produces a secret the adversary can decapsulate with their own private key.

### 2.2. A KEM does not encrypt payloads on its own

A KEM supplies a **shared key/secret**, not integrity for JSON, PDFs, or business messages. To protect data, a protocol normally:

1. Runs `Encaps(pk)` to obtain `ct` and `ss`.
2. Applies a KDF such as HKDF or a **key schedule designated by the protocol suite** to produce session keys, base nonces, and/or auxiliary keys.
3. Encrypts data with **AEAD**, e.g., AES-GCM.
4. Transmits `ct`, algorithm metadata, nonce, ciphertext, and authentication tag.
5. The recipient decapsulates, re-derives the keys, and **uses plaintext only after AEAD verification succeeds**.

Even if `ss` has sufficient entropy, without a proper key schedule and context, parties can misuse one key across purposes or fail to bind identities/sessions.

## 3. How does encapsulation differ from key transport, ECDH, and key wrapping?

Related terms differ fundamentally:

| Mechanism | What does the sender start with? | Primary output | Notes |
| --- | --- | --- | --- |
| **KEM** | Recipient's public key and randomness per algorithm. | `ct` + **newly generated shared secret**. | Defines `KeyGen/Encaps/Decaps` with its own security model. |
| **RSA-OAEP key transport** | **An existing DEK/secret**, recipient's public RSA key. | RSA ciphertext wrapping the input secret. | Not automatically a standard KEM; requires exact OAEP parameters/metadata. |
| **ECDH** | One side's private key and the other side's public key. | Shared secret from key agreement. | Raw ECDH does not authenticate the peer; typically requires HKDF. |
| **DHKEM** | Recipient public key, ephemeral sender key pair, KDF. | Encapsulation `enc` and shared secret per protocol. | Can be defined atop ECDH; **HPKE** uses DHKEM suites. |
| **Symmetric key wrap** | Existing DEK and secret KEK. | Wrapped DEK. | Protects keys in storage/transit in symmetric-key systems. |
| **AEAD such as AES-GCM** | Symmetric key, nonce, plaintext, and AAD. | Ciphertext + tag. | Protects **payloads**, does not establish public-key shared secrets. |
| **HKDF** | High-entropy input keying material and context. | Derived keying material. | Not an encapsulation operation or payload encryption. |

**Commonly confused example:** a system randomly generates an AES-256 DEK and RSA-OAEP encrypts the 32 DEK bytes. That is **DEK wrapping/transport via RSA-OAEP**. Another system calls `Encaps(pk)`, takes `ss` and `ct`, and derives an AES key with HKDF. That is **KEM-based key establishment**. Both can build hybrid encryption, yet cryptographic guarantees must be verified per **the specific protocol**, rather than calling every RSA encryption a KEM.

### 3.1. Hybrid encryption diagram

```mermaid
flowchart LR
    PK["Trusted recipient public key"] --> KEM["KEM Encaps(pk)"]
    KEM --> CT["Encapsulation ciphertext ct"]
    KEM --> SS["Shared secret ss"]
    SS --> KDF["KDF / key schedule + context"]
    KDF --> KEY["AEAD session key"]
    M["Plaintext + AAD"] --> ENC["AEAD Encrypt"]
    KEY --> ENC
    NONCE["Protocol nonce"] --> ENC
    ENC --> PAY["Data ciphertext + tag"]
    CT --> MSG["Hybrid envelope"]
    PAY --> MSG
    NONCE --> MSG
```

In this model there are **two easily confused data components**: `ct` is the **encapsulation ciphertext**, while `PAY` is the **data ciphertext**. They serve different purposes and must be stored/serialized clearly.

## 4. Security criteria for a KEM

### 4.1. Confidentiality against passive observers

A secure KEM must ensure an adversary knowing only `pk` and `ct` cannot deduce `ss` with non-negligible probability. Proper randomness and algorithm execution are essential; a trivial seed or badly generated key pair can break security.

Never equate "`ct` looks unreadable to the naked eye" with security. Use evaluated primitives and exact parameters.

### 4.2. Chosen-ciphertext resistance: IND-CCA

When the recipient processes network-supplied `ct`, an attacker can craft **forged encapsulation ciphertexts** and observe responses. Real applications normally require **IND-CCA** (*indistinguishability under chosen-ciphertext attacks*) for the KEM, or equivalent security specified by the protocol.

Implementation principles:

- Use **standardized, tested KEMs/SDKs**; never write custom modular, lattice, or decapsulation rules.
- Validate input lengths and encodings per spec to avoid unbounded decoding or allocations.
- Never return **shared secrets, intermediate material, sensitive info**, or distinguishable error signals capable of creating an oracle.
- Handle invalid ciphertexts according to **the exact algorithm rules**; never invent "on error return an all-zero secret" or a fixed string.
- The AEAD layer must **fail closed**: invalid tag or context must never return plaintext.

**Specifically for ML-KEM:** standard decapsulation specifies **implicit rejection** for certain invalid ciphertexts, yielding a pseudorandom secret instead of reporting an explicit error. Applications must never infer "decapsulation returned bytes" means the peer is valid; data authentication/key-confirmation layers above must still be checked. Never override the library's rejection rules.

### 4.3. Raw KEM does not authenticate the sender

Any adversary knowing the recipient's public key can normally call `Encaps(pk)` to produce a shared secret and send `ct` to the recipient. That **does not prove the sender's identity**.

If authentication is needed:

- The sender must authenticate the **recipient's public key** (X.509 certificate, trust store, pinning, or protected key directory).
- The recipient may need to authenticate the sender via **digital signatures**, channel authentication, pre-shared keys, or an appropriate authenticated KEM/HPKE mode.
- Context/AAD should bind `senderId`, `recipientId`, `tenantId`, `protocolVersion`, key references, and purpose when allowed by the protocol; **unauthenticated metadata can still be swapped**.
- If the application is vulnerable to replaying old messages, add **replay protection** at the protocol/business layer; a valid AEAD tag does not prove a message was never sent before.

Matching shared secrets on both sides is no proof that a party was **authorized to issue a payment command**.

### 4.4. Forward secrecy is not guaranteed by default

Suppose a message is encapsulated to a **static** recipient public key and `ct` is recorded. If the **static private decapsulation key is compromised in the future**, an adversary holding recorded `ct` can usually decapsulate and recover past secrets under that scheme. The sender having used fresh randomness during encapsulation **does not create forward secrecy against recipient private key compromise**.

Forward secrecy requires an appropriate protocol design, such as an **ephemeral authenticated key exchange** with proper session-key lifecycles. Some mechanisms combining KEMs with ephemeral keys or prekeys achieve different properties; never label all KEM-based encryption as "forward secret."

## 5. Common algorithms and standards

### 5.1. DHKEM: Diffie–Hellman-based encapsulation

A **Diffie–Hellman-based KEM (DHKEM)** can use ECDH/X25519 internally:

1. Recipient generates static key pair `(skR, pkR)` per suite.
2. Sender creates an **ephemeral key pair** `(skE, pkE)`.
3. Sender computes ECDH with `skE` and `pkR`, applying the suite's KDF to produce the shared secret.
4. Sender transmits protocol-encoded `pkE` as `enc`.
5. Recipient computes ECDH from `skR` and `pkE` to derive the same secret.

This is a **conceptual model**. You cannot substitute generic `HKDF(ECDH)` and claim compatibility with **HPKE's DHKEM**: the standard also specifies encoding, validation, KEM context, suite IDs, salt/info, and key schedule. For **X25519**, libraries/protocols must properly handle **all-zero** shared secret outputs.

### 5.2. ML-KEM: post-quantum KEM mechanism

**ML-KEM (Module-Lattice-Based Key-Encapsulation Mechanism)** is a lattice-based KEM standardized by NIST in **FIPS 203**. Parameter sets include **ML-KEM-512**, **ML-KEM-768**, and **ML-KEM-1024** with different target security levels per the standard.

| ML-KEM parameter set | Public encapsulation key (bytes) | Encapsulation ciphertext (bytes) | Shared secret (bytes) |
| --- | ---: | ---: | ---: |
| ML-KEM-512 | 800 | 768 | 32 |
| ML-KEM-768 | 1184 | 1088 | 32 |
| ML-KEM-1024 | 1568 | 1568 | 32 |

Values in the table help visualize **storage and transmission overhead** of ML-KEM; they are not the sole configuration selection criterion. Consider security level, performance, library support, standard mandates, and the full protocol.

**ML-KEM is not a digital signature.** To authenticate senders or sign evidence, add an appropriate signature scheme/certificate or authentication mechanism. Switching key agreement to ML-KEM also does not replace **RSA-PSS, ECDSA, Ed25519**, nor automatically make an entire protocol a complete post-quantum solution.

### 5.3. Comparison by use case

| Scenario | Option to consider | Verification checklist |
| --- | --- | --- |
| System already uses HPKE with X25519 | **DHKEM(X25519, HKDF-SHA256)** per matching HPKE suite. | Authenticate recipient key; use an HPKE library rather than writing custom key schedules. |
| Need to protect secret exchange against long-term quantum risk | **ML-KEM** per standard and ecosystem support. | Larger payloads than ECC, version/algorithm IDs, post-quantum crypto policy. |
| Classical + post-quantum transition phase | **Hybrid/composite key establishment** per evaluated protocol. | Secure secret combiner, context separation, verify both branches, anti-downgrade. |
| Java 17 app needs to wrap a DEK with RSA | **RSA-OAEP key transport** (do not call it a standard KEM). | OAEP hash/MGF parameters, RSA key size, error/AEAD handling, and public-key trust. |
| Only encrypting records within one service with KMS | **AES-GCM + symmetric DEK/KEK envelope** may be simpler. | KMS `GenerateDataKey`, nonce management, unwrap permissions, rewrap/re-encrypt. |

### 5.4. Combining classical + post-quantum hybrid

A hybrid design can combine a shared secret from a classical mechanism (e.g., ECDH/DHKEM) and a secret from ML-KEM, then derive the final key via a **specified and analyzed combiner/KDF**.

```text
Classical branch:    ss_classical
Post-quantum branch: ss_pq
                         |
                         v
      Authenticated protocol-specific combiner
        with lengths, context, suite labels
                         |
                         v
                  final session key
```

**Do not concatenate `ss_classical || ss_pq` and call an arbitrary SHA-256 without a security specification.** The combination rule must protect lengths/encoding, prevent transcript substitution, separate algorithm domains, and handle per-branch errors. Recipients must reject peers forcing fallback to only the weaker branch when policy requires hybrid (*downgrade protection*).

Hybrid mechanisms do not automatically ensure **sender authentication**, data ciphertext protection, KMS availability, or private key lifecycle safety.

## 6. HPKE: KEM is only one part of standard hybrid encryption

**Hybrid Public Key Encryption (HPKE)** defines how to combine KEM, KDF, and AEAD into a standardized public-key encryption protocol suite. In HPKE, operations like `SetupBaseS` and `SetupBaseR` create sender/recipient contexts, from which `Seal`/`Open` protect data.

```mermaid
flowchart TD
    PKR["Authenticated recipient public key pkR"] --> KEM["HPKE KEM: enc, shared_secret"]
    KEM --> KS["HPKE key schedule: suite, info, mode, context"]
    KS --> A["AEAD key + nonce state"]
    A --> SEAL["Seal(AAD, plaintext)"]
    SEAL --> OUT["enc + ciphertext/tag + protocol metadata"]
    OUT --> OPEN["Recipient Setup + Open"]
    SKR["Recipient private key skR"] --> OPEN
    OPEN --> P{"Tag and policy valid?"}
    P -->|"Yes"| OK["Return plaintext"]
    P -->|"No"| FAIL["Reject"]
```

HPKE has multiple **modes** with different guarantees. **Base mode** lets a sender encrypt to a known recipient public key, yet **does not authenticate the sender's identity**. Modes with sender authentication or PSKs have distinct conditions and key management requirements; choose modes per trust model and policy.

When using HPKE in production:

- Pick compatible, supported **suites** (KEM ID, KDF ID, AEAD ID).
- Authenticate the recipient public key via a trusted channel; if sender authentication is needed, use an **appropriate mode/architecture**.
- Bind `info`, AAD, and context to tenant, role, protocol version, and business object per standard.
- Never generate/reset HPKE context nonces outside defined rules; avoid invalid state reuse.
- Fail closed on bad tags, bad contexts, wrong public keys, or malformed inputs.
- Store and version `enc` and required metadata if ciphertexts must be decrypted years later.

## 7. KEM and envelope encryption in storage systems

A design using a **KEM to protect DEKs** typically has two key layers:

- Random **DEK** using AES-GCM to encrypt the document.
- **KEM-derived wrapping key** created via Encaps with the recipient's public key, protecting the DEK with another AEAD.

```mermaid
sequenceDiagram
    participant App as Data writer service
    participant KMS as KMS/HSM
    participant DB as Data Store
    App->>App: CSPRNG -> DEK
    App->>App: AES-GCM encrypt payload with DEK
    App->>KMS: Fetch authenticated recipient public key
    KMS-->>App: pkR + keyRef + algorithm
    App->>App: Encaps(pkR) -> ctKEM, ss
    App->>App: KDF(ss, context) -> Kwrap
    App->>App: AEAD-wrap DEK using Kwrap + nonceWrap
    App->>DB: payload ciphertext/tag/nonce + ctKEM + wrappedDEK/tag + metadata
    DB-->>KMS: On read: ctKEM, wrappedDEK, metadata over controlled channel
    KMS->>KMS: Decaps(skR, ctKEM) per permissions
    KMS-->>App: Shared secret or unwrap result per API/policy
    App->>App: Derive Kwrap, verify wrapped DEK tag
    App->>App: AES-GCM decrypt payload with DEK
```

The diagram illustrates a **concept**, without claiming a specific KMS API supports a `Decaps` operation or returns shared secrets. Some systems support only symmetric wrapping or signing, some HSMs allow in-device derivation, and some products support specific KEM algorithms.

### 7.1. Metadata to store in the envelope

Illustrative logical structure:

```json
{
  "formatVersion": 1,
  "purpose": "encrypted-record",
  "recipientKeyId": "tenant-42/kem-v3",
  "kemSuite": "profile-defined-kem",
  "kdfSuite": "profile-defined-kdf",
  "aeadSuite": "AES-256-GCM",
  "encapsulation": "<base64url-ctKEM>",
  "wrappedDek": "<base64url-ciphertext-and-tag>",
  "nonceWrap": "<base64url-12-byte-nonce>",
  "nonceData": "<base64url-12-byte-nonce>",
  "ciphertextData": "<base64url-ciphertext-and-tag>"
}
```

This is an **illustrative schema, not a directly deployable standard**. Strings like `profile-defined-...` must be replaced with **application-controlled, registered suite IDs**. Encoders must protect or authenticate security-relevant fields via KDF context/AAD in an unambiguous format; never let attackers force weaker algorithms by modifying JSON.

**Two separate AEAD layers** require two distinct key/nonce domains: DEK wrapping uses `Kwrap`, while payload encryption uses `DEK`. Never reuse the same key and nonce across both layers. Prefer a library/protocol with specified serialization when possible.

### 7.2. Rotating recipient keys

When rotating `(pkR, skR)` to a new pair:

1. New public key must be published and authenticated before senders begin encapsulating to it.
2. **New ciphertexts** use the new recipient key ID.
3. Old data still requires the old private decapsulation key **or** migration of the DEK protection layer to the new recipient key.
4. Migrating only the **encapsulation/wrapping layer** while retaining the DEK can leave the payload ciphertext unchanged if the protocol permits and the old DEK was never compromised.
5. If the **old recipient private key was compromised and old encapsulation ciphertexts were collected**, treat DEKs unwrappable under the old key as threatened; **merely rewrapping the DEK does not erase the adversary's knowledge**. Assess exposure scope and **re-encrypt with a fresh DEK** when confidentiality must be restored for protected data.

**Distinguish clearly:** scheduled maintenance rotation can preserve readability of old ciphertexts; compromise rotation demands assessing historical data risk. A KEM with a compromised long-term recipient private key cannot hide past ciphertexts an attacker recorded.

### 7.3. Key lifecycle and backup dependencies

| Stage | Actions required |
| --- | --- |
| **Generate** | Generate `pk/sk` per matching suite using secure randomness/provider/KMS. |
| **Register** | Attach `keyId`, version, purpose, owner, tenant, algorithm, expiration, and state. |
| **Publish** | Distribute public keys with authentication and trustworthy key-change mechanisms. |
| **Encapsulate** | Use only exact trusted recipient public key and suite; bind context. |
| **Decapsulate** | Protect private key, enforce IAM, validate inputs, and limit usage. |
| **Rotate** | Publish new key, shift new traffic, handle historical ciphertexts. |
| **Revoke/disable** | Block use of suspected compromised private key; update trust/certs/permissions across systems. |
| **Destroy** | Inventory ciphertexts, key backups, and dependencies before deleting private key. |

Never destroy old `skR` merely because it no longer receives new ciphertexts if valid unwraps/migrations do not exist for data requiring long retention. A system storing ciphertexts in backups needs an appropriate private-key recovery path; for non-exportable HSM keys, use backup/replication mechanisms authorized by the vendor and policy.

## 8. Java 17 Example: wrapping a DEK with RSA-OAEP and encrypting data

**Standard Java 17 lacks a general KEM API like `javax.crypto.KEM` in newer JDKs.** Therefore, the runnable JCA example below demonstrates **key transport via RSA-OAEP**, an idea close to hybrid encryption yet **not an implementation of a standard KEM**. When ML-KEM/DHKEM/HPKE is needed, use compatible, evaluated providers and libraries matching the exact parameter sets and protocols.

### 8.1. Example flow

1. Recipient holds a 3072-bit RSA key pair; public key is authenticated.
2. Sender generates a random **AES-256 DEK**.
3. Sender uses **RSA-OAEP-SHA256 with MGF1-SHA256** to wrap the DEK.
4. Sender uses **AES-GCM** to encrypt payload, AAD, and a fresh nonce.
5. Recipient uses the private RSA key to unwrap the DEK, then AES-GCM verifies/decrypts the payload.

```java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.SecureRandom;
import java.security.spec.MGF1ParameterSpec;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.OAEPParameterSpec;
import javax.crypto.spec.PSource;
import javax.crypto.spec.SecretKeySpec;

public class RsaOaepTransportDemo {
    record Envelope(byte[] wrappedKey, byte[] nonce, byte[] encryptedData) {}

    static final OAEPParameterSpec OAEP256 = new OAEPParameterSpec(
            "SHA-256", "MGF1", MGF1ParameterSpec.SHA256,
            PSource.PSpecified.DEFAULT);

    static Envelope encrypt(
            byte[] plaintext, byte[] aad,
            java.security.PublicKey recipientPublic,
            SecureRandom rng) throws Exception {

        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256, rng);
        SecretKey dek = generator.generateKey();

        Cipher wrap = Cipher.getInstance("RSA/ECB/OAEPPadding");
        wrap.init(Cipher.ENCRYPT_MODE, recipientPublic, OAEP256, rng);
        byte[] wrappedDek = wrap.doFinal(dek.getEncoded());

        byte[] nonce = new byte[12];
        rng.nextBytes(nonce);
        Cipher gcm = Cipher.getInstance("AES/GCM/NoPadding");
        gcm.init(Cipher.ENCRYPT_MODE, dek, new GCMParameterSpec(128, nonce));
        gcm.updateAAD(aad);
        byte[] encryptedData = gcm.doFinal(plaintext);
        return new Envelope(wrappedDek, nonce, encryptedData);
    }

    static byte[] decrypt(
            Envelope envelope, byte[] aad,
            java.security.PrivateKey recipientPrivate) throws Exception {

        if (envelope.nonce().length != 12) {
            throw new SecurityException("Invalid envelope");
        }
        Cipher unwrap = Cipher.getInstance("RSA/ECB/OAEPPadding");
        unwrap.init(Cipher.DECRYPT_MODE, recipientPrivate, OAEP256);
        byte[] rawDek = unwrap.doFinal(envelope.wrappedKey());
        if (rawDek.length != 32) {
            throw new SecurityException("Invalid envelope");
        }

        SecretKeySpec dek = new SecretKeySpec(rawDek, "AES");
        try {
            Cipher gcm = Cipher.getInstance("AES/GCM/NoPadding");
            gcm.init(Cipher.DECRYPT_MODE, dek,
                    new GCMParameterSpec(128, envelope.nonce()));
            gcm.updateAAD(aad);
            return gcm.doFinal(envelope.encryptedData());
        } finally {
            java.util.Arrays.fill(rawDek, (byte) 0);
        }
    }

    public static void main(String[] args) throws Exception {
        SecureRandom rng = new SecureRandom();

        KeyPairGenerator rsa = KeyPairGenerator.getInstance("RSA");
        rsa.initialize(3072, rng);
        KeyPair recipient = rsa.generateKeyPair();

        byte[] aad = "tenant=t17|record=r99|schema=v1"
                .getBytes(StandardCharsets.UTF_8);
        byte[] message = "Thông tin đơn hàng"
                .getBytes(StandardCharsets.UTF_8);

        Envelope sealed = encrypt(message, aad, recipient.getPublic(), rng);
        byte[] recovered = decrypt(sealed, aad, recipient.getPrivate());
        System.out.println(new String(recovered, StandardCharsets.UTF_8));

        // Changing AAD causes AES-GCM authentication to fail.
        byte[] wrongAad = "tenant=t18|record=r99|schema=v1"
                .getBytes(StandardCharsets.UTF_8);
        try {
            decrypt(sealed, wrongAad, recipient.getPrivate());
            throw new AssertionError("Tampered context accepted");
        } catch (javax.crypto.AEADBadTagException expected) {
            System.out.println("Changed AAD rejected");
        }
    }
}
```

The example uses `OAEPParameterSpec` to **lock down both OAEP hash and MGF1-SHA256**, avoiding reliance on provider defaults. The DEK derives entropy from `KeyGenerator`, not a password. GCM provides an authentication tag for content. If AAD changes, data decryption fails.

**Academic/production limitations:**

- This is **RSA-OAEP key transport**, **not a standard `Encaps/Decaps` KEM**, and does not prove ML-KEM security.
- The public RSA key must bind to a trusted recipient; the example creates the key pair in-process only for illustration.
- Never distribute private keys via `getEncoded()` into unprotected logs/files; production prefers HSM/KMS where required.
- For malicious ciphertexts, a real application must control format, version, size, error types, and response behavior to prevent padding/error oracles; the simple example could leak error distinctions if exposed directly as an Internet-facing API.
- `record Envelope` holds mutable byte arrays; production code should use controlled serialization and defensive copying.
- This article did not run Java/Gradle in STEP 4; verify JDK/provider compatibility and include test vectors and negative tests in testing before production use.
- For large data or streams, design streaming, capacity limits, protocol versioning, and protection of all security-relevant metadata.

### 8.2. Why not hand-write "ML-KEM in Java" at the application layer?

ML-KEM has strict structure and generation/decapsulation rules; a few lines generating matrices or hashes cannot replace a standard library. When needing a Java API in production:

1. Select a provider supporting the **exact approved ML-KEM suite** and verify JDK/API versions.
2. Use the provider's **KEM `encapsulate`/`decapsulate` API** or a supported HPKE/hybrid protocol.
3. Keep shared secrets within a trusted boundary, feed them into the right key schedule, and never log them.
4. Verify ciphertexts match the exact suite, key reference, format, and size limits.
5. Verify the AEAD/authentication layer, error responses, and rotation operations on historical data.

Do not turn "having an ML-KEM library" into a claim that "my protocol is quantum-resistant and authenticated." The protocol also depends on sender authentication, trust model, AEAD, key lifecycle, and hybrid choices.

## 9. KMS/HSM, IAM, and abuse prevention

A sound design must answer **who is allowed to encapsulate**, **who is allowed to decapsulate**, and **who is allowed to change public keys or delete private keys**.

| Role | Permissions to grant | Permissions NOT granted by default |
| --- | --- | --- |
| Sender/encrypt workload | Read **authenticated public keys**, encapsulate/encrypt per policy. | Extract recipient private key, alter trust anchors, delete keys. |
| Recipient/decrypt workload | Decapsulate/unwrap for exact tenant, object, and purpose. | Administer policies or read any other tenant's keys. |
| Security key administrator | Create key pairs, manage versions, rotate, disable/destroy per approval. | Directly decrypt business data unless explicitly authorized separately. |
| Auditor | View key IDs, algorithms, administrative actions, success/failure counts. | Retrieve shared secrets/private keys or data plaintext. |
| Backup/recovery operator | Back up ciphertexts, metadata, and restore through authorized workflows. | Bypass policies to export private keys or unilaterally destroy keys. |

**Useful audits** include `actor`, `operation`, `keyId`, `algorithmSuite`, `tenant`, `requestId`, `timestamp`, `result`; never log `ss`, private keys, plaintext DEKs, or sensitive content. Do not log a KEM ciphertext assuming it is secret; ciphertexts are designed to be public, yet related metadata can still be sensitive and require appropriate retention/masking policies.

**HSMs cannot prevent all abuse:** a compromised workload can invoke `Decapsulate`/`Decrypt` APIs if it retains permission. Enforce **business authorization**, access evidence, rate limits, tenant filters, and anomaly monitoring.

## 10. Common design mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Calling RSA-OAEP encryption of an existing DEK a standard KEM. | Wrong security model and API assumptions; flawed protocol implementation. | Distinguish key transport/wrapping from spec-compliant `Encaps/Decaps`. |
| Trusting a public key taken from an unauthenticated request. | Sender encapsulates to attacker, exposing session key to adversary. | Authenticate recipient keys via trust store/PKI/fixed identifiers. |
| Treating KEM as proof of who sent the data. | Anyone knowing the public key can encapsulate and send forged messages. | Appropriate sender auth/signatures/HPKE mode and authorization checks. |
| Using `ss` directly and reusing it across purposes. | Lacks domain separation and safe interoperability. | Standardized KDF/key schedule with context and purpose labels. |
| Skipping AEAD authentication tag or using plaintext before verify. | Data can be tampered/misused. | AEAD fail closed; verify metadata and payload before use. |
| Not binding suite and key ID inside authenticated context. | Metadata swap, downgrade, wrong recipient/tenant. | Explicit protocol version, AAD/KDF context, and suite allowlist. |
| Returning distinct OAEP/decapsulation errors for network ciphertexts. | Can form an error oracle in certain designs. | Follow primitive spec, uniform errors at API boundary, limit observability. |
| Replacing ML-KEM implicit rejection with a fixed all-zero secret. | Breaks analyzed security properties. | Use standard library; never alter invalid-ciphertext handling. |
| Using a static KEM key while claiming forward secrecy. | If private key leaks, recorded past ciphertexts can be opened. | Design ephemeral authenticated key exchange when FS is needed. |
| Concatenating classical + PQ secrets and hashing ad-hoc. | Risks missing context binding, downgrade, or broken combiner. | Use analyzed/standardized hybrid key establishment. |
| Destroying old recipient private key right after rotation. | Old data cannot be decapsulated for decryption. | Dependency inventory, migration, and verification prior to destruction. |
| Rewrapping old DEKs after private key compromise and claiming safety. | Attacker already holding secret/DEK can still read corresponding data. | Assess compromise scope, replace DEKs, and re-encrypt where needed. |
| Logging shared secrets, plaintext DEKs, or private keys. | Leaks keying material outside protection boundary. | Log only operation metadata; clear in-memory secrets where feasible. |
| Mixing encapsulation ciphertext and payload ciphertext in one field. | Parsing, protocol migration, and auditing errors. | Clear envelope schema, version, lengths, key reference, separate nonces/tags. |

## 11. Application scenario: document-sharing service between two organizations

System A sends files to organization B. B has a public encapsulation key published through a controlled trust registry. A wants to protect file contents, while **B should decrypt only for the right tenant and access policy**.

1. B generates a recipient key pair under an approved KEM suite. The private key stays in KMS/HSM or protected custody; the public key binds organization ID and key ID.
2. A authenticates B's public key and suite from the trust registry; never trust self-asserted key URLs in requests.
3. A generates a random AES DEK, encrypts the file with AEAD, and computes tags covering data and critical metadata.
4. A encapsulates to B, derives a wrapping key via KDF, wraps the DEK with AEAD, and builds a versioned envelope.
5. A can **sign a manifest** or use an agreed sender-authentication mode so B knows the package truly came from A; **raw KEM does not guarantee that**.
6. B checks access permissions, tenant, issuer/trust info, and envelope structure before calling decapsulation.
7. B derives the wrapping key, verifies wrapped DEK, recovers DEK, and decrypts payload after verifying the AEAD tag.
8. Audits record key ID/version, workload identity, data object, and outcome; never DEK/private key/`ss`.
9. When rotating B's key, new documents use the new public key; old documents are migrated/kept decryptable per policy and backup tests.
10. If B's private key leaks, A/B investigate issued ciphertexts and consider fresh DEKs/re-encryption, not merely switching public keys for new data.

Role separation decouples **confidentiality**, **authentication**, **authorization**, and **recoverability**: no single primitive solves everything.

## 12. Secure encapsulation implementation checklist

1. **Determine need:** is a KEM truly needed, or are RSA-OAEP key transport / symmetric key wrap / TLS sufficient?
2. **Choose suite:** are KEM, KDF, AEAD algorithms, versions, and interoperability specified and approved?
3. **Key generation:** are `pk/sk` pairs generated with right algorithm, CSPRNG/entropy, provenance, and owner?
4. **Trust:** does recipient public key bind the right identity, tenant, and purpose via PKI/trust store/trusted config?
5. **Sender authentication:** if required by business logic, are signatures/authenticated modes present; never confuse `Encaps(pk)` with sender proof?
6. **Context binding:** are `keyId`, suite, tenant, recipient, object ID, and protocol version bound into authenticated data?
7. **KDF/AEAD:** is the shared secret processed via the protocol's key schedule with proper nonces/tags, rejecting bad ciphertexts before using plaintext?
8. **Ciphertext validation:** are length limits, encodings, spec-compliant error/implicit-rejection handling, and anti-oracle protections enforced?
9. **Private key control:** is the decapsulation private key in HSM/KMS/keystore with least privilege, separating admin and workload?
10. **Rotation:** is there a phased rollout of new public keys, sender cutover, and retention of old-ciphertext decryption as long as needed?
11. **Compromise response:** is routine rotation distinguished from private key leakage; is there a plan to re-encrypt DEKs/payloads if historical secrets leaked?
12. **Audit and backup:** are operations, key versions, actors, and outcomes logged without secrets; are recovery tested and keys inventoried before destruction?
13. **Migration:** when moving to ML-KEM/hybrid, are anti-downgrade controls and an evaluated combiner protocol in place?
14. **Testing:** have wrong keys, bad tags, tampered ciphertexts/contexts, oversized inputs, unavailable providers, and historical rotations been tested?

## 13. Self-check questions

1. Write the three operations `KeyGen`, `Encaps`, `Decaps` and explain why the recipient derives the same shared secret without receiving the secret in plaintext.
2. Distinguish **KEM encapsulation ciphertext** from payload **AEAD ciphertext**. Why are both needed in hybrid encryption?
3. Why is wrapping an existing DEK with RSA-OAEP key transport rather than automatically a standard KEM?
4. If the sender encapsulates to a spoofed public key, what happens even though the ML-KEM algorithm is completely valid?
5. Why does **a KEM not authenticate the sender on its own**, and what additional mechanism is needed in a payment system?
6. How important is IND-CCA when an attacker can submit invalid ciphertexts to a decapsulation API? Why should you never override ML-KEM's implicit rejection rule?
7. Does HPKE base mode prove the sender's identity? What roles do KEM, KDF, and AEAD play in HPKE?
8. Why does using a static recipient KEM private key generally fail to provide forward secrecy against future key compromise?
9. In envelope encryption using a KEM, why separate `Kwrap` and `DEK`? How does rotating the recipient key differ from re-encrypting the payload?
10. If the recipient private key was compromised and the attacker saved old encapsulation ciphertexts, is merely rewrapping DEKs under a new public key enough to restore confidentiality?
11. A system wants to combine ECDH and ML-KEM: why avoid ad-hoc secret concatenation and hashing, and how should downgrades be prevented?
12. An HSM holds a non-exportable private decapsulation key: why is a compromised workload still a risk, and what should IAM/auditing restrict?

**Remember:** **encapsulation in key establishment is the mechanism that creates and encapsulates a shared secret for the recipient to recover with a private key**, not a payload encryption algorithm or sender-authentication guarantee. Secure design must combine **standard KEMs, public-key trust, KDF/key schedules, AEAD, access controls, auditing, and key lifecycles**; especially distinguishing routine rotation from handling compromised secrets and protecting historical data.
