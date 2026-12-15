# Key Formats, Encapsulation Data, and Protocol Integration Boundaries

> **Chapter: ML-KEM Key Encapsulation — Java 24.** **JEP 496 — Quantum-Resistant Module-Lattice-Based Key-Encapsulation Mechanism** adds **ML-KEM** (per **NIST FIPS 203**) to the standard cryptographic providers of **JDK 24** through `KeyPairGenerator`, `KeyFactory`, and `javax.crypto.KEM`. This feature is **official**, not preview, and does not require `--enable-preview`. This lesson focuses on **public/private key formats**, the distinction between **encapsulation ciphertext** and **shared secret**, and what else is missing when assembling this primitive into a secure network protocol. As of **November 29, 2026**, non-LTS Java 24 is past its regular update cycle; prefer a supported JDK such as **Java 25 LTS** and verify your actual provider and protocol implementation. **Update note:** RFC 9935 (03/2026) standardized ML-KEM usage in X.509/PKCS#8; **JEP 527 in JDK 27** brought **post-quantum hybrid key exchange groups for TLS 1.3** into SunJSSE. **Having the ML-KEM primitive in JDK 24 does not mean TLS 1.3 automatically selects ML-KEM.**

## 1. What mechanism is ML-KEM?

**ML-KEM** is a *Key Encapsulation Mechanism* built on module-lattice (module-LWE) structures, standardized by NIST in **FIPS 203**. It is designed to establish a **32-byte shared secret** between two parties, using the receiver's public key to generate transmissible data and the receiver's private key to recover the same secret.

ML-KEM **is not**:

- A digital signature algorithm: post-quantum signature authenticity belongs to **ML-DSA** (FIPS 204, JEP 497), with completely different APIs and keys.
- An API for directly encrypting arbitrary files: ML-KEM **does not** take plaintext and return plaintext ciphertext like `AES/GCM`.
- A complete network protocol: it does not define how to distribute public keys, authenticate identities, frame messages, prevent replay, or confirm secret possession.
- A guarantee of absolute security against every conceivable future quantum computer: its security is **analyzed under current cryptographic assumptions and standards**.
- An unconditional byte-for-byte drop-in for "draft Kyber": **FIPS 203 ML-KEM** and pre-standardization CRYSTALS-Kyber drafts differ in ways that affect interoperability.

**Two-party concept:** the receiver typically holds the **key pair**; the sender needs only the receiver's **public key** to encapsulate.

```mermaid
sequenceDiagram
    participant R as Receiver
    participant S as Sender
    R->>R: Generate ML-KEM key pair (pk, sk)
    R-->>S: Publish pk via authenticated channel
    S->>S: Encapsulate(pk) => ciphertext ct + shared secret K
    S-->>R: Send ct (never send K)
    R->>R: Decapsulate(sk, ct) => K'
    Note over S,R: With valid keys and ciphertext, K = K'
    Note over S,R: K is fed into KDF, AEAD, and transcript binding
```

Note the phrase "**authenticated channel**": if an attacker swaps the receiver's public key for their own public key, the sender can still encapsulate "successfully," yet **is sharing a secret with the wrong party**. The KEM primitive **does not verify the receiver's identity**.

## 2. The three parameter sets and raw sizes per FIPS 203

FIPS 203 defines three parameter sets:

| Parameter Set | NIST Security Level | **Encapsulation Key** (raw public) | **Decapsulation Key** (raw expanded private) | **Encapsulation Ciphertext** | **Shared Secret** |
| --- | --- | ---: | ---: | ---: | ---: |
| **ML-KEM-512** | Category 1 | 800 bytes | 1,632 bytes | **768 bytes** | **32 bytes** |
| **ML-KEM-768** | Category 3 | 1,184 bytes | 2,400 bytes | **1,088 bytes** | **32 bytes** |
| **ML-KEM-1024** | Category 5 | 1,568 bytes | 3,168 bytes | **1,568 bytes** | **32 bytes** |

**These are raw FIPS 203 data sizes, not guaranteed to match `PublicKey.getEncoded()` or `PrivateKey.getEncoded()` lengths in Java.**

- **Encapsulation key `ek`** is the raw public key used by the sender to encapsulate.
- **Decapsulation key `dk`** is the raw expanded private key used by the receiver to decapsulate.
- **Ciphertext `ct`** is the **encapsulation data** sent from sender to receiver—not a document encrypted with AES.
- **Shared secret `K`** is always **32 bytes**, whether you pick 512, 768, or 1024; the difference in strength lies in the **lattice parameter set**, not in increasing shared secret length.
- **Category 1/3/5** are NIST target security levels; do not translate them loosely as "exact AES-128/192/256 equivalence" across all attack models.

Per FIPS 203, a private key seed is **64 bytes** and can derive the expanded decapsulation key and public key. The seed **is not the same** as the 1,632/2,400/3,168-byte expanded decapsulation key. Protocols and storage formats must know **which representation is in use** rather than guessing from byte arrays.

### Choosing a parameter set

- **ML-KEM-768** is commonly a balanced, widely adopted choice for new deployments, though you must follow your **protocol suite and partner security policy**.
- **ML-KEM-512** reduces wire sizes in exchange for a lower target security level.
- **ML-KEM-1024** targets a higher security level, but larger public keys and ciphertexts increase bandwidth, RAM, packet fragmentation, and CPU usage.
- Never negotiate parameter sets by guessing buffer sizes. Carry a **standardized algorithm ID or suite ID** in the protocol.

Especially for TLS: never unilaterally "switch up to ML-KEM-1024" if the peer does not support that suite's named group.

## 3. Java 24 classes for ML-KEM

JEP 496 adds the ML-KEM **implementation** to **SunJCE**, while the **KEM engine class** `javax.crypto.KEM` has been present since **JDK 21**. Consequently, code uses established JCA/JCE APIs instead of a standalone Kyber library API.

| API | Typical Call | Purpose |
| --- | --- | --- |
| `KeyPairGenerator` | `getInstance("ML-KEM")` | Generate public/private key pairs |
| `NamedParameterSpec` | `ML_KEM_512`, `ML_KEM_768`, `ML_KEM_1024` | Select FIPS 203 parameters |
| `KeyFactory` | `getInstance("ML-KEM")` | Convert public/private keys to or from key specs |
| `X509EncodedKeySpec` | `new X509EncodedKeySpec(bytes)` | Import public key in **X.509 SubjectPublicKeyInfo DER** |
| `PKCS8EncodedKeySpec` | `new PKCS8EncodedKeySpec(bytes)` | Import private key in **PKCS#8 DER** |
| `KEM` | `KEM.getInstance("ML-KEM")` | Create encapsulators and decapsulators |
| `KEM.Encapsulated` | `key()`, `encapsulation()`, `params()` | Retrieve shared secret, ciphertext, and optional parameters |
| `KEM.Decapsulator` | `decapsulate(ciphertext)` | Recover shared secret on receiver side |
| `MessageDigest.isEqual` | Compare two copies of a secret in **tests** | Avoid printing secrets to logs |

Family algorithm syntax:

```java
var generator = java.security.KeyPairGenerator.getInstance("ML-KEM");
generator.initialize(java.security.spec.NamedParameterSpec.ML_KEM_768);
var keyPair = generator.generateKeyPair();

var kem = javax.crypto.KEM.getInstance("ML-KEM");
var packet = kem.newEncapsulator(keyPair.getPublic()).encapsulate();
var result = kem.newDecapsulator(keyPair.getPrivate())
                .decapsulate(packet.encapsulation());
```

You may request a specific algorithm name like `KeyPairGenerator.getInstance("ML-KEM-768")` per standard algorithm names. However, `keyPair.getPublic().getAlgorithm()` often returns the **family name** `"ML-KEM"`, **not necessarily `"ML-KEM-768"`**. Therefore, **do not rely solely on `getAlgorithm()` for suite negotiation**.

### No preview flags or custom modules required

```sh
javac --release 24 MlKemFormatsDemo.java
java MlKemFormatsDemo
```

This example uses only APIs included in Java 24; neither `--enable-preview` nor incubator modules are required. On a JDK 21–23 runtime without an ML-KEM provider, `getInstance("ML-KEM")` will throw `NoSuchAlgorithmException`.

## 4. Three data items you must distinguish

An ML-KEM session involves at least these distinct byte values:

| Data | Source | Sent Over Network? | Kept Secret? |
| --- | --- | --- | --- |
| **Public key** (encapsulation key) | Generated and published by receiver | **Yes**, but must be bound to a **trusted identity** | No |
| **Encapsulation ciphertext** | Generated by sender using receiver's public key | **Yes**, typically part of a handshake/envelope | Not necessarily secret; **must be bound/authenticated by protocol** |
| **Shared secret** | Created by sender's `encapsulate`; recovered by receiver's `decapsulate` | **NEVER** send | **Yes**; feed into KDF/AEAD per suite |
| **Private key** (decapsulation key) | Generated and stored by receiver | **NEVER** distribute as handshake data | **Yes**; protect strictly |

`KEM.Encapsulated.encapsulation()` and `KEM.Encapsulated.key()` are **not the same value**. Sending `key().getEncoded()` alongside the message leaks the shared secret and breaks protocol security.

### `params()` does not mean "ML-KEM-768 parameters"

`KEM.Encapsulated` exposes three accessors:

```java
SecretKey secret = packet.key();        // Keep secret, do not send
byte[] ciphertext = packet.encapsulation(); // Send per protocol
byte[] optionalParams = packet.params();    // May be null
```

`params()` holds **optional auxiliary parameters** in the generic `KEM` API—it is **not** a required field carrying an `ML-KEM-768` identifier. For ML-KEM, the parameter set comes from the provider-selected key/algorithm, and the protocol must define a **suite ID** during negotiation. Never infer from `params() == null` that "algorithm checks can be skipped."

### One encapsulation differs from two-way key exchange

In a standard KEM, the sender generates one ciphertext and shared secret **for a receiver's public key**. This is **not** a `KeyAgreement` algorithm where both parties symmetrically exchange public keys and compute the same secret identically. Achieving **authenticated key establishment** requires additional design for identities, transcripts, and key confirmation.

## 5. Key formats: raw FIPS 203, X.509/SPKI, and PKCS#8

Distinguish the **algorithm's raw key material** from the **envelope format used to store and exchange keys**.

### Receiver's public key

- FIPS 203: the raw encapsulation key for ML-KEM-768 is **1,184 bytes**.
- In Java, `PublicKey.getFormat()` for export-capable providers can return **`"X.509"`**, i.e., **DER SubjectPublicKeyInfo**.
- `PublicKey.getEncoded()` then returns the entire **SPKI** structure, including **AlgorithmIdentifier/OID** plus the public key bytes; **its byte count exceeds 1,184**.
- When interoperating with other code, use `KeyFactory.generatePublic(new X509EncodedKeySpec(spkiDer))` if both sides agree on X.509 SPKI DER.
- If a peer accepts only **raw** public keys (1,184 bytes), **do not send Java's `getEncoded()` verbatim** expecting it to be raw. Use an adapter or a standardized protocol format.

### Receiver's private key

- FIPS 203: the **expanded decapsulation key** for ML-KEM-768 is **2,400 bytes**.
- A key pair can also be generated from a **64-byte seed**. Seed and expanded key are **distinct representations**.
- Java's `PrivateKey.getFormat()` on export-capable providers can return **`"PKCS#8"`**; `getEncoded()` then holds a DER structure (PrivateKeyInfo/OneAsymmetricKey) containing algorithm metadata and key material.
- **Never assume `privateKey.getEncoded().length` equals 2,400 bytes**, because it may wrap either a seed or an expanded key inside ASN.1 structures.
- With HSM/PKCS#11 or non-exportable providers, `getEncoded()` can **return `null`**. Production designs should use provider **key handles** rather than forcing private key export.

### RFC 9935 (03/2026) and ML-KEM formats in X.509

**RFC 9935 — ML-KEM in Certificates** clarifies algorithms, OIDs, and PKIX key representations:

| Parameter Set | OID `id-alg-ml-kem-*` | Raw Public Key in SPKI |
| --- | --- | ---: |
| ML-KEM-512 | `2.16.840.1.101.3.4.4.1` | 800 bytes |
| ML-KEM-768 | `2.16.840.1.101.3.4.4.2` | 1,184 bytes |
| ML-KEM-1024 | `2.16.840.1.101.3.4.4.3` | 1,568 bytes |

Per this RFC, `AlgorithmIdentifier.parameters` for ML-KEM must be **absent** (do not insert an arbitrary `NULL`), and the raw public key sits inside the `subjectPublicKey` **BIT STRING** of SPKI. For packaged private keys, the RFC defines **seed-only** (64 bytes), **expanded-key**, or combined structures, distinguished by **explicit ASN.1 tags**.

**RFC 9935 postdates Java 24's release.** Therefore, even if two libraries both claim ML-KEM and X.509/PKCS#8 support, **test actual import/export** across JDK 24, JDK 25/27, OpenSSL, or HSMs: encoding versions or accepted private-key variants may differ. Never assume automatic compatibility from the name `"ML-KEM"` alone.

### Do not confuse PEM with DER

Strings like:

```text
-----BEGIN PUBLIC KEY-----
... base64 ...
-----END PUBLIC KEY-----
```

are **textual PEM format** wrapping a key structure (usually DER). Java's `getEncoded()` returns **binary bytes**, without adding PEM headers. On JDK 24 you can use Base64 and the appropriate PEM labels when interoperating with external tools, but **not all PEM/PKCS#8/seed/raw forms are identical**. JDK 27 has PEM APIs still in preview (JEP 538); do not make them a prerequisite for JDK 24 examples.

## 6. Complete Java 24 example: key round-trip and encapsulation

Create **`MlKemFormatsDemo.java`** (a single file that compiles and runs on **JDK 24 or later**, without preview flags):

```java
import java.security.KeyFactory;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.spec.NamedParameterSpec;
import java.security.spec.PKCS8EncodedKeySpec;
import java.security.spec.X509EncodedKeySpec;
import java.util.Arrays;
import javax.crypto.DecapsulateException;
import javax.crypto.KEM;
import javax.crypto.SecretKey;

public final class MlKemFormatsDemo {

    public static void main(String[] args) throws Exception {
        // Receiver: generate key pair with an explicit parameter set.
        var generator = KeyPairGenerator.getInstance("ML-KEM");
        generator.initialize(NamedParameterSpec.ML_KEM_768);
        KeyPair pair = generator.generateKeyPair();

        // Illustrates export flow only for providers permitting key export.
        byte[] publicDer = pair.getPublic().getEncoded();
        byte[] privateDer = pair.getPrivate().getEncoded();
        if (publicDer == null || privateDer == null) {
            throw new IllegalStateException(
                    "Provider does not allow exporting one of the keys");
        }

        // KeyFactory reloads DER structures — NOT raw 1184/2400 bytes.
        KeyFactory factory = KeyFactory.getInstance("ML-KEM");
        PublicKey receiverPublic = factory.generatePublic(
                new X509EncodedKeySpec(publicDer));
        PrivateKey receiverPrivate = factory.generatePrivate(
                new PKCS8EncodedKeySpec(privateDer));

        KEM kem = KEM.getInstance("ML-KEM");

        // Sender: uses receiver's public key.
        KEM.Encapsulator encapsulator = kem.newEncapsulator(receiverPublic);
        KEM.Encapsulated packet = encapsulator.encapsulate();
        byte[] ciphertext = packet.encapsulation();
        SecretKey senderSecret = packet.key(); // Never send out.

        // Receiver: uses private key to recover shared secret.
        KEM.Decapsulator decapsulator = kem.newDecapsulator(receiverPrivate);
        SecretKey receiverSecret = decapsulator.decapsulate(ciphertext);

        // SunJCE test: shared secret can be exported for comparison.
        byte[] senderBytes = senderSecret.getEncoded();
        byte[] receiverBytes = receiverSecret.getEncoded();
        if (senderBytes == null || receiverBytes == null) {
            throw new IllegalStateException(
                    "Provider does not allow reading secret bytes in demo");
        }

        if (!MessageDigest.isEqual(senderBytes, receiverBytes)) {
            throw new AssertionError("Shared secrets do not match");
        }

        System.out.println("public format = " + pair.getPublic().getFormat());
        System.out.println("private format = " + pair.getPrivate().getFormat());
        System.out.println("public DER bytes = " + publicDer.length);
        System.out.println("private DER bytes = " + privateDer.length);
        System.out.println("KEM provider = " + encapsulator.providerName());
        System.out.println("encapsulation bytes = " + ciphertext.length);
        System.out.println("expected ct bytes = " + encapsulator.encapsulationSize());
        System.out.println("shared-secret bytes = " + encapsulator.secretSize());
        System.out.println("same shared secret = true");

        // Wrong-length ciphertext: behavior defined by the KEM API.
        byte[] truncated = Arrays.copyOf(ciphertext, ciphertext.length - 1);
        try {
            decapsulator.decapsulate(truncated);
            throw new AssertionError("Must reject wrong-length ciphertext");
        } catch (DecapsulateException expected) {
            System.out.println("truncated ciphertext rejected = true");
        }

        // Best-effort clearing of heap COPIES; does not guarantee scrubbing all copies.
        Arrays.fill(privateDer, (byte) 0);
        Arrays.fill(senderBytes, (byte) 0);
        Arrays.fill(receiverBytes, (byte) 0);
    }
}
```

Run with **JDK 24**:

```sh
java --version
javac --version
javac --release 24 MlKemFormatsDemo.java
java MlKemFormatsDemo
```

Expected lines include:

```text
public format = X.509
private format = PKCS#8
encapsulation bytes = 1088
expected ct bytes = 1088
shared-secret bytes = 32
same shared secret = true
truncated ciphertext rejected = true
```

Exact **public DER** and **private DER** byte lengths are omitted from the expected output because they depend on how the provider encodes keys. Moreover, an HSM provider may **forbid exporting** keys or secrets, so the `getEncoded()` calls in this demo are **not a mandatory pattern for production**.

### Why use `MessageDigest.isEqual`?

The example needs to prove both sides obtained the same secret **without printing the secret to stdout**. `MessageDigest.isEqual` is an appropriate byte comparison for tests and verification. In a production protocol, **never send both secrets over the network to compare them**; instead, use **authenticated key confirmation** or transcript-bound AEAD as specified by the protocol.

### Wrong-length checks are not enough for modified ciphertexts

`KEM.Decapsulator.decapsulate(...)` must reject an encapsulation with an **incorrect size** by throwing `DecapsulateException`. However, in ML-KEM, **a valid-length ciphertext with altered contents** can go through **implicit rejection** and yield a **different** shared secret rather than throwing an exception.

This is an **intentional cryptographic property**, never a "bug ignoring forged ciphertexts." Systems require **AEAD authentication or handshake transcript confirmation** to detect mismatched secrets between the two sides. **Never write a security check assuming "`decapsulate` did not throw means the peer is authenticated."**

## 7. Wire format design: what gets sent and in what order?

A protocol sending data after encapsulation must define clear **framing**. Illustrative **conceptual format—NOT an IETF standard format**:

```text
message {
    protocol_version      // e.g., 1 byte or bounded varint
    suite_identifier      // identifies ML-KEM-768 and companion AEAD/KDF
    recipient_key_id      // identifies which public key was used
    encapsulation_length  // bounded length matching the suite
    encapsulation_bytes   // ML-KEM ciphertext, e.g., 1,088 B for ML-KEM-768
    aead_nonce            // nonce matching AEAD requirements
    encrypted_payload     // data ciphertext + authentication tag
}
```

**Never place `sharedSecret` or `privateKey` inside the packet.** If your protocol uses `params`, specify their semantics and exact length; `KEM.Encapsulated.params()` does not construct protocol framing automatically.

A parser should:

1. **Bound total packet size before allocating arrays** to prevent DoS.
2. Validate `protocol_version` and `suite_identifier` **before decrypting**.
3. Select the matching public/private key via **`recipient_key_id`** and rotation policy.
4. Check `encapsulation_length` against the negotiated parameter set size; `1088` applies only to **ML-KEM-768**.
5. Never treat a valid length as proof of a valid ciphertext or an authenticated peer.
6. Bind the full suite, identities, and transcript into the KDF and authentication (AEAD AAD or standard handshake).
7. Handle truncation, unknown versions, unknown keys, and replays uniformly so error responses never become a **decryption oracle**.
8. Use **non-repeating AEAD nonces per key**, managing session boundaries and rotation.

If **TLS 1.3, HPKE, or an applicable IETF protocol** is available, prefer a **maintained, tested** implementation rather than inventing a custom wire format like the sketch above.

### Diagram: "receiving ciphertext" is not "receiving a secret"

```mermaid
flowchart TD
    A["Wire data: version + suite + key ID"] --> B["Select trusted private key"]
    C["Wire data: encapsulation ciphertext"] --> D["KEM.decapsulate(sk, ct)"]
    B --> D
    D --> E["Shared secret K (in memory only)"]
    E --> F["KDF: salt + info + transcript"]
    F --> G["AEAD and key-confirmation keys"]
    H["Wire data: nonce + encrypted payload"] --> I["Decrypt / verify AEAD tag"]
    G --> I
    I --> J{"Authentication succeeded?"}
    J -->|Yes| L["Accept plaintext"]
    J -->|No| R["Reject, expose no plaintext"]
```

**Note:** this diagram is a **responsibility block model**. A real design requires policies for authentication, key confirmation, replay/forward secrecy, and transcript verification before handling sensitive data.

## 8. The shared secret is input keying material, not an encryption protocol

`KEM.Encapsulated.key()` returns a `SecretKey` with algorithm **`"Generic"`** when using the zero-argument `encapsulate()`. `Decapsulator.decapsulate(byte[])` likewise returns a `Generic` `SecretKey`. **Typically, the shared secret is passed into a KDF** to derive:

- Encryption keys for the **sender → receiver** direction.
- Keys for the reverse direction if the protocol is bidirectional.
- Keys for key confirmation or separate exporters, with **purpose labels (domain separation)**.
- Session keys and update keys following the protocol's **key schedule**.

**Never reuse a single key directly for every purpose.** For AES-GCM, ensure a **unique nonce for every encryption under the same key** and verify the authentication tag before releasing plaintext.

### Using the **final KDF API from Java 25**

In **JDK 24**, `javax.crypto.KDF` under **JEP 478** was still preview. In **JDK 25**, **JEP 510** promotes the KDF API to a **final feature**. Because this guide favors currently applicable practices, the snippet below targets **JDK 25+** and **does not compile with `--release 24`**:

```java
import java.security.GeneralSecurityException;
import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.HKDFParameterSpec;

// JDK 25+, method inside an appropriate class.
// salt and transcriptHash must be agreed on by both sides per protocol.
static SecretKey deriveAes256(
        SecretKey kemSharedSecret,
        byte[] salt,
        byte[] transcriptHash) throws GeneralSecurityException {

    var derivation = HKDFParameterSpec.ofExtract()
            .addIKM(kemSharedSecret)
            .addSalt(salt)
            .thenExpand(transcriptHash, 32);

    return KDF.getInstance("HKDF-SHA256")
            .deriveKey("AES", derivation);
}
```

`thenExpand(..., 32)` requests a 32-byte output (AES-256). In this example, `transcriptHash` is merely an illustrative variable name; it is **insufficient** for a secure key schedule unless the protocol defines the encoding of `salt`, suite identifiers, peer identities, transcript, and directional labels. **Do not build a custom network protocol from this snippet alone.** Use the key schedule of TLS 1.3, an HPKE profile, or an audited protocol specification.

### What about JDK 24 specifically?

When targeting **JDK 24** strictly, you can:

- Use the `KEM` primitive (JEP 496) alongside an **established, vetted KDF** from an appropriate library or provider, avoiding the preview `KDF` API for long-lived production code.
- Or upgrade to **JDK 25+** and use the final `javax.crypto.KDF`.
- For network protocols, prefer a **TLS stack supporting standard hybrid groups** rather than stitching together ML-KEM, HKDF, and AES manually.

Never call `Cipher.getInstance("ML-KEM")` as though ML-KEM were a bulk data cipher. To encrypt data, use an **AEAD** such as `AES/GCM/NoPadding` per an appropriate protocol.

## 9. Authenticating receiver and sender and defending against man-in-the-middle

**Matching shared secrets does not mean the peer is authenticated.**

If the sender obtains the public key from an untrusted source:

```text
Real receiver: holds (pk_R, sk_R)
Attacker:      holds (pk_A, sk_A)

Attacker replaces pk_R with pk_A
Sender encapsulates to pk_A
Attacker decapsulates with sk_A
```

Cryptographically, every KEM step can look **completely valid**—yet the application established a secret with the **attacker**, not the intended receiver.

Therefore, a protocol needs at least:

1. **Authentication of the receiver's public key**: certificate chain/trust store, trusted pinning, or authenticated distribution.
2. **Algorithm and version binding into the transcript** to prevent downgrades or suite substitution.
3. **Key confirmation**: both sides prove possession of identical derived keys through authenticated steps without exposing the shared secret.
4. **AEAD authentication** over data ciphertexts and relevant associated data.
5. Policies for **replay protection, key rotation, lifetimes, and revocation**.
6. When mutual authentication is required, proving the **sender's** identity via the protocol rather than expecting ML-KEM alone to provide it.

**ML-KEM is key encapsulation, not a signature.** An ML-KEM public key in X.509 cannot sign certificates or replace signature authentication. For post-quantum signatures, check **ML-DSA (JEP 497/FIPS 204)** and certificate-validation support in your target JSSE/provider.

## 10. Forward secrecy, hybrid key exchange, and "harvest now, decrypt later" risk

### A long-lived private key can be an operational single point of failure

When many encrypted sessions encapsulate to **the same static ML-KEM public key**, whoever holds the corresponding private key can decapsulate recorded ciphertexts. If that private key **is compromised in the future**, past session data is exposed.

Hence, **deploying ML-KEM solely with a static recipient key does not automatically provide forward secrecy**. Overwriting or clearing session shared secrets in RAM reduces runtime exposure, but **does not mitigate compromise of a static private key**.

### Why does TLS use hybrid?

**Hybrid key exchange** combines a classical mechanism such as **X25519/P-256 ECDHE** with **ML-KEM** via a **standardized key combiner**, preserving security as long as at least one component holds under the protocol's threat model.

```mermaid
flowchart TD
    E["Ephemeral ECDHE secret"] --> K["RFC-compliant hybrid key combiner / HKDF"]
    P["ML-KEM shared secret"] --> K
    T["Transcript + suite + context"] --> K
    K --> S["TLS traffic secrets"]
    S --> A["AEAD protects application data"]
```

**Never simply concatenate two byte arrays and use them directly as an AES key**, and never invent a combiner that deviates from the RFC. Sound hybrid protocols require **proper ordering**, domain separation, transcript binding, error handling, peer authentication, and downgrade protection.

### Standards in effect today

- **FIPS 203 (2024)**: defines the ML-KEM primitive.
- **RFC 9935 (03/2026)**: ML-KEM OIDs and encodings for X.509/PKCS#8.
- **RFC 10024 (08/2026)**: defines **hybrid key agreement groups for TLS 1.3**, including `X25519MLKEM768`, `SecP256r1MLKEM768`, and `SecP384r1MLKEM1024`.

These RFCs **do not replace verifying actual support in your specific JDK/JSSE build**.

## 11. Java 24 vs. Java 27: having the primitive differs from TLS integration

This is the **single biggest trap** when reading JEP 496.

| Java Release / Component | ML-KEM via JCA/JCE | Hybrid ML-KEM in **SunJSSE TLS 1.3** |
| --- | --- | --- |
| **JDK 24 GA (03/2025)** | **Yes**, JEP 496, SunJCE `KeyPairGenerator`/`KeyFactory`/`KEM` | **Not yet integrated via JEP 527**; no automatic hybrid TLS just from `KEM.getInstance` |
| **JDK 25 LTS GA (09/2025)** | **Yes** | Initially lacked JEP 527; **supported update releases** may receive backports |
| **JDK 27 (09/2026)** | **Yes** | **JEP 527**, SunJSSE supports the three RFC 10024 hybrid groups |
| **JDK 25 and patched LTS releases (late 2026)** | Varies by patch and vendor | Oracle announced **backporting hybrid TLS to JDK 25 starting 10/2026**; verify exact patch/vendor rather than assuming all 25.0.x builds match |
| **Third-party JSSE** | May use another JCA provider | **Implementation-dependent**; does not automatically inherit SunJSSE behavior |

Per **JDK 27 release notes**:

- `X25519MLKEM768` is **enabled by default** and preferred when both peers support it.
- `SecP256r1MLKEM768` and `SecP384r1MLKEM1024` are **implemented**, though not necessarily enabled by default.
- JSSE exposes named-group configuration via `jdk.tls.namedGroups` or `SSLParameters.setNamedGroups(...)`.
- **Not every TLS 1.3 connection uses hybrid**: peers must support it, extensions/groups must be permitted, client and server policies must intersect on the group, and proxies or alternate providers must not block it.

### Verifying the negotiated group

On a JDK/JSSE build **with hybrid support**:

```sh
java -Djavax.net.debug=ssl:handshake -jar client.jar
```

In the **ServerHello** log, look for the `key_share` group, for example:

```text
"key_share (51)": {
    "server_share": {
        "named group": x25519mlkem768
    }
}
```

This is an illustrative log snippet; exact labels/formatting vary by JDK. **Having an ML-KEM provider listed among algorithms does not prove TLS handshakes used hybrid.** Check the **negotiated group name** on an actual connection.

**Log security:** TLS debug logs can expose endpoint identifiers, certificates, hostnames, and sensitive metadata; enable only in controlled test environments and never publish full logs externally.

### Can you use TLS on JDK 24?

**Normal TLS works**, but SunJSSE on JDK 24 **does not include JEP 527 hybrid named groups automatically**. If you require hybrid ML-KEM inside TLS, deploy a **JDK, vendor build, or patch that truly supports it**, or an alternate TLS provider compatible with RFC 10024. **Never "stuff ML-KEM ciphertexts" into TLS 1.3 application payloads** and call it a secure hybrid handshake.

## 12. Key lifecycle: generation, distribution, storage, rotation, and revocation

| Stage | Key Requirements | Mistakes to Avoid |
| --- | --- | --- |
| **Key generation** | Trusted provider, proper `SecureRandom`, policy-approved FIPS 203 parameters | Hardcoding seeds or using `new Random()` |
| **Public key distribution** | Source authentication, unambiguous format, appropriate certificate chain/pinning | Accepting any public key and assuming it belongs to the real receiver |
| **Private-key storage** | Keystore/HSM, access control, auditing, and policy-driven backup/rotation | Logging `privateKey.getEncoded()` or storing in plaintext configs |
| **Import/export** | Correct DER/raw/seed/expanded format; verify OIDs | Slicing fixed header byte offsets off `getEncoded()` to "extract the raw key" |
| **Encapsulation** | Fresh randomness, suite validation, sufficient entropy | Reusing deterministic randomness in production |
| **Decapsulation** | Correct key lookup, bounded ciphertext size, safe error handling | Treating "no exception" as proof of authentication |
| **Derived session keys** | Spec-compliant HKDF/key schedule, AEAD, unique nonces | Using one shared secret across all sessions, directions, and purposes |
| **Rotation/revocation** | Key IDs, retention/revocation of private keys by lifetime, peer notification | Deleting old keys before valid in-flight sessions complete |
| **Decommissioning** | Destroy key handles, purge backups per policy | Calling `Arrays.fill` once and assuming all copies are gone |

**Never guarantee "complete zeroization" on the JVM using `Arrays.fill` alone**, because copies can persist in native provider state, internal buffers, heap/GC memory, and due to compiler optimizations. Rely on dedicated providers, HSMs, or formal key management policies when high assurance is required.

## 13. Java errors vs. protocol errors: do not lump them together

Exceptions represent distinct failure categories:

| Point of Failure | Common Exception / Failure | Proper Handling |
| --- | --- | --- |
| `KeyPairGenerator.getInstance("ML-KEM")` or `KEM.getInstance("ML-KEM")` | `NoSuchAlgorithmException` | JDK/provider lacks support or policy disables the algorithm; **never fall back silently to a weaker algorithm** |
| `generator.initialize(spec)` | `InvalidAlgorithmParameterException` | Parameter set unsupported by provider/policy; check names and configuration |
| `KeyFactory.generatePublic/Private` | `InvalidKeySpecException` | Invalid DER/ASN.1/OID/key format or bytes; distinguish raw from SPKI/PKCS#8 |
| `kem.newEncapsulator(publicKey)` or `newDecapsulator(privateKey)` | `InvalidKeyException` | Wrong key type, wrong parameter set, or incompatible provider key |
| `decapsulate(ct)` with wrong-size ciphertext | `DecapsulateException` | Reject input; do not proceed to derive session keys |
| `decapsulate(ct)` with **valid-size** modified ciphertext | May **throw no exception** due to implicit rejection | **AEAD/handshake authentication** must catch the key mismatch; never return unauthenticated plaintext |
| `Cipher.doFinal(...)` with invalid AEAD tag | `AEADBadTagException` | **Reject** message/handshake and discard plaintext |
| TLS handshake lacks shared hybrid group | Negotiation may fail or choose another group per policy | Inspect `key_share`, enabled groups, and peer; **never assume post-quantum was used** |
| Private key lost or revoked | Cannot decapsulate corresponding sessions | Rotation policy, availability, backup/retention, revocation |
| Custom message framing | Truncation, length overflow, downgrade, replay | Use a standard protocol, bind metadata to transcript, enforce size limits |

**Do not build a decryption oracle:** detailed private-key operation errors should be logged carefully internally, while network responses must follow specifications so sensitive state is never leaked via messages, timing, or branching.

## 14. Exact test matrix by parameter set and format

| Test Case | Input / Operation | Expected Result |
| --- | --- | --- |
| ML-KEM-512 | Keygen, encapsulate, decapsulate | Ciphertext **768 B**, shared secret **32 B**; both sides match |
| ML-KEM-768 | Same | Ciphertext **1,088 B**, secret **32 B** |
| ML-KEM-1024 | Same | Ciphertext **1,568 B**, secret **32 B** |
| Public key DER round-trip | `getEncoded()` → `X509EncodedKeySpec` → `KeyFactory` | KEM continues to succeed |
| Private key DER round-trip | `getEncoded()` → `PKCS8EncodedKeySpec` → `KeyFactory` | Receiver decapsulates properly (when provider allows export) |
| Raw vs. DER | Compare SPKI/PKCS#8 lengths against FIPS 203 sizes | Never assume the two formats are byte-for-byte identical |
| Swapped key | Sender uses a public key not matching receiver's private key | Fails to produce matching shared secrets / AEAD verification fails |
| Truncated ciphertext | Remove one byte | `DecapsulateException` |
| Valid-length tampered ciphertext | Flip any byte while keeping length | **Do not rely on exception**; downstream AEAD/tag/handshake must reject |
| Suite mismatch | Wire `ML-KEM-512` while server selects `ML-KEM-768` | Reject per protocol/suite policy |
| Missing key provider | Run on runtime lacking ML-KEM support | Report clear capability gap; never downgrade silently |
| Non-exportable key | HSM/provider `getEncoded() == null` | Use key handle without forcing private key export |
| Cross-vendor export/import | Java with OpenSSL/other provider | OID/DER/seed/expanded forms and FIPS 203 ciphertexts must interoperate |
| NIST test vectors | Use applicable known-answer/ACVP vectors | Keygen/Encap/Decap match FIPS 203 and target implementation |
| JDK 27 TLS | Connect to peer supporting `X25519MLKEM768` | Verify `key_share` negotiated the expected named group |
| JDK 24-only TLS | Standard JDK 24 SunJSSE | Never cite `KEM.getInstance` as proof of hybrid TLS |
| Replay | Replay message with identical ciphertext/nonce | Blocked by protocol replay/session policy |
| Load test | Representative traffic, concurrency, constrained bandwidth | Latency, CPU, handshake sizes, and fragmentation stay within budget |

### How should you test a **same-length** invalid ciphertext?

Avoid this pattern:

```java
// INCORRECT: cryptographic failure may not surface as an exception here.
if (kem.newDecapsulator(privateKey).decapsulate(ciphertext) != null) {
    // "Peer authenticated" — wrong conclusion!
}
```

Instead, **test the full protocol**: modify the ciphertext without updating the corresponding authenticated data/tag; verify that **AEAD/tag/handshake confirmation fails** and no plaintext is released. For a hybrid protocol, also test modifying the algorithm ID or transcript to confirm anti-downgrade protection.

## 15. Measuring performance and transmission overhead

ML-KEM has larger ciphertexts and public keys than traditional ECC choices. Before selecting a suite, measure **end-to-end**, not just `encapsulate()`:

- **CPU**: keygen, encapsulation, decapsulation, KDF, AEAD, and certificate verification.
- **Handshake size**: public key/SPKI + ciphertext + certificates/metadata, **distinct from raw primitive sizes**.
- **Bandwidth and fragmentation**: TCP/TLS records, QUIC datagrams, MTU, and retransmissions.
- **Memory**: DER buffers, ciphertexts, and handshake state; keys stored in provider/HSM.
- **Latency p95/p99**: RTT impact, packet loss, TLS peer selection, and handshake fallback.
- **Provider/JDK/vendor patches**: speed and key-encoding handling can differ.
- **Operational security**: keeping private keys in HSMs, key rotation, logging, and auditing.
- **Power / constrained-device budgets**: embedded devices or gateways with tight CPU/RAM limits.

There is no justification for saying "ML-KEM-1024 is always better" for all workloads. If a protocol specifies ML-KEM-768, changing the suite unilaterally **breaks interoperability**; upgrades require coordinated policy across peers.

## 16. Pitfalls to avoid when upgrading JDKs

| Claim | Reality as of Late 2026 |
| --- | --- |
| "JDK 24 ML-KEM is preview." | **False**: **JEP 496 is an official feature** |
| "`javax.crypto.KEM` only arrived in JDK 24." | **False**: the KEM engine arrived in **JDK 21**; JEP 496 added the **ML-KEM provider** |
| "`KEM.Encapsulated.key()` is the ciphertext to transmit." | **False**: it is the **shared secret that must stay private** |
| "`encapsulation()` contains encrypted application data." | **False**: it is the **KEM ciphertext**, not AES ciphertext |
| "Raw ML-KEM-768 public key is 1,184 bytes so `getEncoded()` is 1,184 bytes." | **False**: SPKI/DER adds outer ASN.1 structure |
| "ML-KEM-768 private keys always export as 2,400 bytes." | **False**: raw expanded keys differ from seed/PKCS#8; some providers disallow export |
| "ML-KEM-1024 shared secrets are 1,024 bits long." | **False**: FIPS 203 specifies **32 bytes** across all three parameter sets |
| "Valid-length encapsulation data is guaranteed valid at the application layer." | **False**: implicit rejection; AEAD/authentication verifies validity |
| "ML-KEM alone provides identity authentication and forward secrecy for static keys." | **False**: requires protocol design, authentication, and ephemeral/hybrid key exchange |
| "JDK 24 has ML-KEM, so its TLS 1.3 automatically uses X25519MLKEM768." | **False**: **JEP 527 arrived in JDK 27**, with selective backports |
| "No JDK 25 release has hybrid TLS." | **Inaccurate as of late 2026**: specific vendor updates have backported it |
| "Printing one of the protocol keys to logs for debugging is fine." | **Unsafe**: logging keys/secrets destroys confidentiality |
| "You can concatenate ECDHE secret + ML-KEM secret and use it directly as an AES key." | **Never do this**: use the **protocol's standardized key schedule/combiner** |

## 17. Secure integration checklist

- [ ] Clear application goal: **key establishment**, not confused with signatures or bulk encryption.
- [ ] Select one of **ML-KEM-512/768/1024** per suite/security policy, not inferred from key-length numbers.
- [ ] Distinguish **raw FIPS 203** from **DER X.509 SPKI** and **DER PKCS#8**; never slice DER with guessed offsets.
- [ ] Verify provider support for `KeyPairGenerator`, `KeyFactory`, and `KEM` on the **exact JDK/vendor/patch**.
- [ ] Use a trustworthy randomness source; never hardcode seeds or secrets.
- [ ] Public keys are **authenticated**; private keys use key management/HSM per requirements.
- [ ] Transmit only **encapsulation ciphertext**, never shared secrets or private keys.
- [ ] Define and validate **suite, version, key ID, and ciphertext length** in the protocol.
- [ ] Bind algorithm, identities, and transcript into a **verified KDF/AEAD key schedule**.
- [ ] Use AEAD and **verify tags**; never infer validity from `decapsulate` not throwing.
- [ ] Implement nonce management, key rotation, and replay/downgrade protection.
- [ ] When forward secrecy is needed, use a standardized protocol/hybrid KEM + ephemeral exchange.
- [ ] Never assume **JDK 24 SunJSSE** includes hybrid TLS; verify **JEP 527**, JDK 25 updates, and JSSE provider.
- [ ] Test interoperability with **RFC 9935**, OpenSSL/Java/HSM, covering both seed and expanded PKCS#8 if needed.
- [ ] Run known-answer tests, ciphertext-mutation tests, failure handling, and packet-size/DoS tests.
- [ ] Test handshakes over live connections and confirm the negotiated named group.
- [ ] Never log key material, private-key exports, shared secrets, or session traffic keys.
- [ ] Run on a security-patched JDK and review crypto provider changes on every patch release.

**Conclusion:** **Java 24 ML-KEM (JEP 496)** supplies the standard primitive for two parties to establish a **32-byte shared secret**, where the sender transmits an **encapsulation ciphertext** sized by the parameter set and the receiver uses its **private key** to decapsulate. However, **encrypting and keying a secure protocol requires far more than a single `KEM` call**: standard key formats, peer identification, KDF/AEAD, versioning/suites, replay/downgrade protection, and multi-implementation testing. For current hybrid TLS, verify **JEP 527/RFC 10024** against your exact deployed JDK/JSSE build instead of assuming Java 24 includes it automatically.

## Official references

- [JEP 496 — Quantum-Resistant Module-Lattice-Based Key-Encapsulation Mechanism](https://openjdk.org/jeps/496) — ML-KEM in Java 24; `KeyPairGenerator`, `KeyFactory`, and `KEM`.
- [NIST FIPS 203 — Module-Lattice-Based Key-Encapsulation Mechanism Standard](https://csrc.nist.gov/pubs/fips/203/final) — three parameter sets, `ek`/`dk`/ciphertext sizes, and 32-byte shared secret.
- [Java SE 24 — KEM](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/KEM.html) — creating encapsulators/decapsulators, provider selection.
- [Java SE 24 — KEM.Encapsulated](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/KEM.Encapsulated.html) — distinguishing `key()`, `encapsulation()`, and `params()`.
- [Java SE 24 — KEM.Encapsulator](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/KEM.Encapsulator.html) — `encapsulate()`, `encapsulationSize()`, `secretSize()`.
- [Java SE 24 — KEM.Decapsulator](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/KEM.Decapsulator.html) — `decapsulate(...)` and `DecapsulateException`.
- [Java SE 24 — NamedParameterSpec](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/security/spec/NamedParameterSpec.html) — constants `ML_KEM_512`, `ML_KEM_768`, `ML_KEM_1024`.
- [Java SE 24 — Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/24/docs/specs/security/standard-names.html) — algorithm, parameter, and encoding names.
- [Java SE 24 — Java Cryptography Architecture Reference Guide](https://docs.oracle.com/en/java/javase/24/security/java-cryptography-architecture-jca-reference-guide.html) — key establishment flows and managing JCA providers.
- [Inside Java — JDK 24 Security Enhancements](https://inside.java/2025/04/08/jdk24-security-enhancements/) — ML-KEM and ML-DSA in JDK 24.
- [RFC 9935 — ML-KEM in Certificates (03/2026)](https://www.rfc-editor.org/rfc/rfc9935.html) — SPKI, PKCS#8/OneAsymmetricKey, OIDs, and seed/expanded key formats.
- [RFC 10024 — Post-Quantum Traditional Hybrid Key Agreement for TLS 1.3 (08/2026)](https://www.rfc-editor.org/rfc/rfc10024.html) — three TLS 1.3 hybrid groups.
- [JEP 527 — Post-Quantum Hybrid Key Exchange for TLS 1.3](https://openjdk.org/jeps/527) — JDK 27 TLS feature.
- [Oracle — JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — `X25519MLKEM768` enabled by default in SunJSSE, verifying `key_share`.
- [Oracle — Post-Quantum Cryptography in LTS JDK Releases](https://blogs.oracle.com/java/post-quantum-cryptography-in-long-term-support-jdk-releases) — selective backport schedule for supported LTS JDK releases.
- [JEP 510 — Key Derivation Function API](https://openjdk.org/jeps/510) — `javax.crypto.KDF` final in JDK 25.
- [Java SE 25 — KDF](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KDF.html) — HKDF as a standard key derivation engine.
- [Java SE 25 — HKDFParameterSpec.Builder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.Builder.html) — deriving keys with `addIKM`, `addSalt`, and `thenExpand`.
- [RFC 9180 — Hybrid Public Key Encryption](https://www.rfc-editor.org/rfc/rfc9180.html) — principles of KEM + KDF + AEAD and authentication modes.
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — selecting a maintained JDK release.
