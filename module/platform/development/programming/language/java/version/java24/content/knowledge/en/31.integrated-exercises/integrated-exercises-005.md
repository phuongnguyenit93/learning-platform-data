# Testing KDF, ML-KEM, and ML-DSA with Sample Data and Result Verification

> **Chapter: Java 24 Integrated Practice.** This lab combines **HKDF (Key Derivation Function)**, **ML-KEM (Module-Lattice-Based Key-Encapsulation Mechanism)**, and **ML-DSA (Module-Lattice-Based Digital Signature Algorithm)** in one Java program: generating keys, encapsulating and decapsulating a shared secret, deriving an AES key, signing/verifying a message, encrypting with AEAD, tampering with data, and checking an official **RFC 5869 known-answer test vector**. The goal is to understand **inputs/outputs, API behavior, verification assertions, and security boundaries**—not to build a production communication protocol out of a few crypto calls.

**Important version note:** in **JDK 24 (03/2025)**, **JEP 478 — KDF API** is **preview** and requires `--enable-preview` at **both compile time and runtime**; **JEP 496 — ML-KEM** and **JEP 497 — ML-DSA** are **standard JCA/JCE implementations** of FIPS 203/204, not preview. **JDK 25 (09/2025)** **finalized the KDF API via JEP 510 with no API changes**, so this program also runs cleanly on JDK 25+ when **recompiled for the target release without preview flags**. As of **29/11/2026**, Java 24 is a non-LTS release past its regular update window; for long-term deployments choose a patched JDK/vendor release such as **JDK 25 LTS**. The preview instructions here apply specifically to **practicing Java 24**, not as a recommendation to keep preview flags in new production systems.

## 1. Learning Objectives and Verifiable Outcomes

After this lab, you will be able to:

1. Distinguish **KEM**, **KDF**, and **digital signatures**: three primitives with different purposes.
2. Invoke `KDF.getInstance("HKDF-SHA256")`, `HKDFParameterSpec`, `KEM.getInstance("ML-KEM")`, and `Signature.getInstance("ML-DSA")`.
3. Verify HKDF against an **exact known-answer dataset with fixed expected output**, rather than merely printing "no exception thrown."
4. Verify that sender and receiver recover the **same secret** after encapsulation/decapsulation with a matching key pair.
5. Verify the **ML-KEM-768 encapsulation ciphertext is 1,088 bytes** and the **shared secret is 32 bytes**; never confuse ciphertext with secret.
6. Sign a **clearly framed transcript** with ML-DSA-65 and confirm the signature is **valid on the original and rejected when one byte changes**.
7. Use HKDF to derive an **AES-256-GCM** key, encrypt a sample message, and confirm tag failure when ciphertext is modified.
8. Identify what this exercise **does not provide**: public-key authentication, replay protection, protocol negotiation, system-wide nonce policies, hybrid key exchange, and compliance certification.

### Completion Criteria

| Check | Expected value | Do not do |
| --- | --- | --- |
| **HKDF RFC 5869 / Test Case 1** | 42 bytes matching **expected OKM** | Print an arbitrary hex string and call it PASS |
| **ML-KEM-768** | Encapsulation ciphertext **1,088 bytes**; secret **32 bytes**; both sides match | Send `SecretKey.getEncoded()` over the network |
| **ML-KEM invalid size** | `DecapsulateException` on truncated ciphertext | Assume correct-length ciphertext is authenticated |
| **ML-DSA-65** | `verify(original, signature) == true` | Expect two signatures to be byte-identical |
| **ML-DSA tamper** | `verify(modified, originalSignature) == false` | Accept a modified message |
| **HKDF → AES-GCM** | Decrypts exact plaintext, tag passes verification | Reuse the same nonce with the same key across messages |
| **AES-GCM tamper** | `AEADBadTagException`, no plaintext returned | Catch the exception and keep using plaintext |
| **Logging** | Print only statuses, sizes, and provider names | Log private keys, shared secrets, or AES keys |

## 2. Primitive Composition Diagram

The three algorithms connect in this flow:

```mermaid
sequenceDiagram
    participant R as Receiver
    participant S as Sender
    R->>R: Generate ML-KEM-768 key pair (pkR, skR)
    S->>S: Generate ML-DSA-65 key pair (pkS, skS)
    R-->>S: pkR over an authenticated channel
    S->>S: ML-KEM.encapsulate(pkR) -> ct, K
    S->>S: HKDF(K, salt, info) -> AES key
    S->>S: AES-GCM encrypt + AAD -> encryptedData
    S->>S: ML-DSA.sign(skS, transcript) -> signature
    S-->>R: ct, salt, nonce, encryptedData, signature
    R->>R: ML-DSA.verify(pkS, transcript)
    R->>R: ML-KEM.decapsulate(skR, ct) -> K'
    R->>R: HKDF(K', salt, info) -> AES key'
    R->>R: AES-GCM decrypt + verify tag
    Note over S,R: pkS must be authenticated by the receiver beforehand
```

**Trust boundary explanation:**

- The **ML-KEM public key** is used by the sender to create the encapsulation. The sender must **authenticate** that public key; if an attacker substitutes their own public key, a round-trip can still succeed with the **wrong peer**.
- **ML-KEM ciphertext `ct`** is public data meant for transmission. **KEM shared secret `K`** stays confidential; the sender never transmits `K` and the receiver never receives `K`.
- **HKDF** takes `K`, `salt`, and `info` to derive a **purpose-bound key** (here for AES-256-GCM). HKDF **does not replace password hashing** or invent entropy from weak secrets.
- **ML-DSA** proves integrity and signer origin **only if** the signer's public key is already bound to a trusted identity. The lab keeps that public key in the same process for illustration, **without a PKI**.
- **AES-GCM** both encrypts and authenticates data/AAD. It **does not prove sender identity** if an attacker could establish the key.
- In real systems, use a standardized, security-reviewed protocol/cryptographic suite rather than turning this educational flow into a custom wire format.

## 3. Support Matrix and Running on the Right JDK

| Component | In JDK 24? | JDK 24 status | By JDK 25/27 |
| --- | --- | --- | --- |
| `javax.crypto.KEM` engine | **Since JDK 21** | Standard API | Still available |
| `ML-KEM` via `KeyPairGenerator`/`KEM` | **Yes — JEP 496** | Standard SunJCE provider | Still available; check vendor/patches |
| `ML-DSA` via `KeyPairGenerator`/`Signature` | **Yes — JEP 497** | Standard SUN provider | Still available; check vendor/patches |
| `javax.crypto.KDF` / `HKDFParameterSpec` | **Yes — JEP 478** | **Preview** | **Final in JDK 25, JEP 510** |
| `AES/GCM/NoPadding` | **Long-standing** | Standard JCE | Still available |
| TLS 1.3 hybrid ML-KEM | **Not in JDK 24** SunJSSE | Out of demo scope | JEP 527 in JDK 27 and vendor-specific backports |

### Required Tools

- **Full JDK 24** (including `java`/`javac`); not a JRE or minimal image lacking a compiler.
- A terminal with permissions to create and run Java files; no Maven/Gradle or third-party crypto libraries needed for the main example.
- On JDK 25+, **update `--release` to the target JDK and recompile**, rather than copying JDK 24 preview class files to another JVM.

Commands for **JDK 24**:

```sh
java --version
javac --version
javac --enable-preview --release 24 PqcIntegratedLab24.java
java --enable-preview PqcIntegratedLab24
```

Commands for **JDK 25 LTS** (recompiling the same source):

```sh
javac --release 25 PqcIntegratedLab24.java
java PqcIntegratedLab24
```

For newer JDKs, substitute `25` with the corresponding release per `javac --help`. **Never** pass `javac --enable-preview --release 24` when the compiler is actually JDK 25/27; preview can only be enabled for the **compiler's own release**.

### Why Not Keep Java 24 for Production?

Java 24 is useful for seeing the API transition firsthand and testing the exact JEPs. Production operations require a **security-patched runtime, maintained JCA providers, and a standardized protocol**. **HKDF finalized in JDK 25**, so prefer the stable API for new code; ML-KEM/ML-DSA remain individual primitives that must be selected for your use case and do not by themselves guarantee TLS or certificate interoperability.

## 4. Sample Data, Parameter Sets, and Result Structure

This lab uses two kinds of inputs to avoid confusing **deterministic test vectors** with **randomized cryptography**:

| Data | Source | Fixed byte-for-byte output? |
| --- | --- | --- |
| **HKDF input vector** | **RFC 5869 Appendix A.1**: 22 bytes `0b`, 13-byte `salt` `00..0c`, 10-byte `info` `f0..f9` | **Yes**: 42-byte OKM |
| **ML-KEM key pair** | Provider's `SecureRandom`, ML-KEM-768 | **No**: keys differ across runs |
| **ML-KEM encapsulation ciphertext** | `KEM.Encapsulator.encapsulate()` | Not fixed bytes, **size 1,088** |
| **ML-KEM shared secret** | Receiver and sender derive identical K per session | Not fixed bytes; **32 bytes** |
| **ML-DSA key pair / signature** | ML-DSA-65 and `Signature.sign()` | Do not assume identical signature bytes across runs |
| **AES-GCM nonce and salt** | `SecureRandom` | Not fixed bytes; tested by properties |
| **Plaintext** | Sample UTF-8 string | **Yes**: receiver must recover exact bytes |
| **Ciphertext / tag** | AES-GCM with session key, nonce, and AAD | Not fixed bytes |

### FIPS 203/204 Sizes for Verification

| Primitive / parameter set | **Raw** public key | **Raw** private/decapsulation key | Encapsulation ciphertext or signature |
| --- | ---: | ---: | ---: |
| ML-KEM-512 | 800 B | 1,632 B | Ciphertext **768 B** |
| **ML-KEM-768** | **1,184 B** | **2,400 B** | Ciphertext **1,088 B** |
| ML-KEM-1024 | 1,568 B | 3,168 B | Ciphertext **1,568 B** |
| ML-DSA-44 | 1,312 B | 2,560 B | Signature **2,420 B** |
| **ML-DSA-65** | **1,952 B** | **4,032 B** | Signature **3,309 B** |
| ML-DSA-87 | 2,592 B | 4,896 B | Signature **4,627 B** |

**Note:** NIST **raw** sizes are **not** the length of Java's `getEncoded()`. Java public keys are typically encoded as **X.509 SubjectPublicKeyInfo DER** and private keys as **PKCS#8 DER**, including algorithm OIDs and encoding metadata. Never write assertions like `keyPair.getPublic().getEncoded().length == 1184`.

ML-KEM-768 produces a **32 B shared secret**. What is transmitted in the envelope is the **1,088 B ciphertext**, not the 32 B shared secret. ML-DSA-65 **signs data**; it cannot replace encapsulation or HKDF. In the lab, specify parameter sets explicitly so results are verifiable rather than calling parameterless generators and guessing defaults.

## 5. Complete Lab: One Java File, Four Test Groups

Create **`PqcIntegratedLab24.java`** in your working directory. The entire program uses only standard JDK packages; aside from **KDF API being preview on JDK 24 itself**, no external libraries are needed.

```java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.security.PublicKey;
import java.security.SecureRandom;
import java.security.Signature;
import java.security.spec.NamedParameterSpec;
import java.util.Arrays;
import java.util.HexFormat;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.DecapsulateException;
import javax.crypto.KDF;
import javax.crypto.KEM;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.HKDFParameterSpec;

public final class PqcIntegratedLab24 {
    private static final SecureRandom RANDOM = new SecureRandom();

    // Demo context identifier; DO NOT turn directly into a production protocol.
    private static final byte[] CONTEXT = (
            "java24-pqc-lab/v1|ML-KEM-768|HKDF-SHA256|"
            + "AES-256-GCM|ML-DSA-65"
    ).getBytes(StandardCharsets.UTF_8);

    private static final byte[] SAMPLE = (
            "Java 24: thong diep mau de kiem tra KEM, KDF va chu ky so."
    ).getBytes(StandardCharsets.UTF_8);

    private PqcIntegratedLab24() { }

    public static void main(String[] args) throws Exception {
        if (args.length != 0) {
            throw new IllegalArgumentException(
                    "Bai lab khong nhan tham so");
        }

        System.out.println("JDK=" + Runtime.version());

        checkRfc5869Vector();
        checkMlKem768();
        checkMlDsa65();
        checkIntegratedEnvelope();

        System.out.println("ALL TESTS PASS");
    }

    private static void require(boolean condition, String message) {
        // Java 'assert' is disabled by default without -ea: use an explicit check.
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static void checkRfc5869Vector()
            throws GeneralSecurityException {
        // RFC 5869 Appendix A.1, test case 1: IKM is 22 bytes of 0x0b.
        byte[] ikm = new byte[22];
        Arrays.fill(ikm, (byte) 0x0b);

        byte[] salt =
                HexFormat.of().parseHex("000102030405060708090a0b0c");
        byte[] info =
                HexFormat.of().parseHex("f0f1f2f3f4f5f6f7f8f9");

        // Official 42-byte OKM; only this public vector may be printed if desired.
        byte[] expected = HexFormat.of().parseHex(
                "3cb25f25faacd57a90434f64d0362f2a"
                + "2d2d0a90cf1a5a4c5db02d56ecc4c5bf"
                + "34007208d5b887185865");

        byte[] actual = KDF.getInstance("HKDF-SHA256").deriveData(
                HKDFParameterSpec.ofExtract()
                        .addIKM(ikm)
                        .addSalt(salt)
                        .thenExpand(info, 42));

        require(actual.length == 42, "HKDF output khong dai 42 B");
        require(MessageDigest.isEqual(expected, actual),
                "HKDF RFC 5869 test vector mismatch");

        System.out.println("HKDF RFC5869-A.1: PASS (42 B)");

        // Best-effort scrub of this test output copy.
        Arrays.fill(actual, (byte) 0);
    }

    private static KeyPair generateKemReceiver()
            throws GeneralSecurityException {
        KeyPairGenerator generator =
                KeyPairGenerator.getInstance("ML-KEM");
        generator.initialize(NamedParameterSpec.ML_KEM_768);
        return generator.generateKeyPair();
    }

    private static KeyPair generateDsaSigner()
            throws GeneralSecurityException {
        KeyPairGenerator generator =
                KeyPairGenerator.getInstance("ML-DSA");
        generator.initialize(NamedParameterSpec.ML_DSA_65);
        return generator.generateKeyPair();
    }

    private static void checkMlKem768()
            throws GeneralSecurityException {
        KeyPair receiver = generateKemReceiver();
        KEM kem = KEM.getInstance("ML-KEM");

        KEM.Encapsulator encapsulator =
                kem.newEncapsulator(receiver.getPublic());
        KEM.Encapsulated encapsulated =
                encapsulator.encapsulate();

        byte[] ciphertext = encapsulated.encapsulation();
        SecretKey senderSecret = encapsulated.key();
        KEM.Decapsulator decapsulator =
                kem.newDecapsulator(receiver.getPrivate());
        SecretKey receiverSecret =
                decapsulator.decapsulate(ciphertext);

        require(ciphertext.length == 1088,
                "ML-KEM-768 ciphertext phai dai 1088 B");
        require(encapsulator.encapsulationSize() == 1088,
                "KEM provider report sai encapsulationSize");
        require(encapsulator.secretSize() == 32,
                "ML-KEM shared secret phai dai 32 B");
        require(decapsulator.secretSize() == 32,
                "Decapsulator secretSize mismatch");

        // Use getEncoded() ONLY for lab verification with a software provider.
        // Non-extractable HSM keys can return null.
        byte[] first = senderSecret.getEncoded();
        byte[] second = receiverSecret.getEncoded();
        require(first != null && second != null,
                "Lab can provider cho phep xuat secret");
        require(first.length == 32 && second.length == 32,
                "KEM shared secret khong dai 32 B");
        require(MessageDigest.isEqual(first, second),
                "ML-KEM sender/receiver secrets khac nhau");

        System.out.println("ML-KEM-768 round-trip: PASS");
        System.out.println("  encapsulation bytes=" + ciphertext.length);
        System.out.println("  secret bytes=" + encapsulator.secretSize());

        // Invalid length: the KEM API must reject it.
        byte[] truncated =
                Arrays.copyOf(ciphertext, ciphertext.length - 1);
        boolean rejected = false;
        try {
            decapsulator.decapsulate(truncated);
        } catch (DecapsulateException expected) {
            rejected = true;
        }
        require(rejected, "Ciphertext sai do dai khong bi tu choi");
        System.out.println("ML-KEM truncated ciphertext: PASS (rejected)");

        Arrays.fill(first, (byte) 0);
        Arrays.fill(second, (byte) 0);
    }

    private static byte[] sign(KeyPair signer, byte[] message)
            throws GeneralSecurityException {
        Signature signature = Signature.getInstance("ML-DSA");
        signature.initSign(signer.getPrivate());
        signature.update(message);
        return signature.sign();
    }

    private static boolean verify(
            PublicKey signerPublic, byte[] message, byte[] signatureBytes)
            throws GeneralSecurityException {
        Signature verifier = Signature.getInstance("ML-DSA");
        verifier.initVerify(signerPublic);
        verifier.update(message);
        return verifier.verify(signatureBytes);
    }

    private static void checkMlDsa65()
            throws GeneralSecurityException {
        KeyPair signer = generateDsaSigner();

        byte[] signature = sign(signer, SAMPLE);
        require(signature.length == 3309,
                "ML-DSA-65 signature khong dai 3309 B");
        require(verify(signer.getPublic(), SAMPLE, signature),
                "ML-DSA khong xac minh chu ky goc");

        byte[] modified = SAMPLE.clone();
        modified[0] ^= 0x01;
        require(!verify(signer.getPublic(), modified, signature),
                "ML-DSA da chap nhan thong diep bi sua");

        KeyPair someoneElse = generateDsaSigner();
        require(!verify(someoneElse.getPublic(), SAMPLE, signature),
                "ML-DSA da chap nhan sai public key");

        System.out.println("ML-DSA-65 sign/verify: PASS");
        System.out.println("  signature bytes=" + signature.length);
        System.out.println("ML-DSA tampered message: PASS (rejected)");
        System.out.println("ML-DSA wrong public key: PASS (rejected)");
    }

    private static SecretKey deriveAes256(SecretKey kemSecret, byte[] salt)
            throws GeneralSecurityException {
        return KDF.getInstance("HKDF-SHA256").deriveKey(
                "AES",
                HKDFParameterSpec.ofExtract()
                        .addIKM(kemSecret)
                        .addSalt(salt)
                        .thenExpand(CONTEXT, 32));
    }

    private static byte[] encrypt(
            SecretKey key, byte[] nonce, byte[] message)
            throws GeneralSecurityException {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, key,
                new GCMParameterSpec(128, nonce));
        cipher.updateAAD(CONTEXT);
        return cipher.doFinal(message); // ciphertext + GCM tag
    }

    private static byte[] decrypt(
            SecretKey key, byte[] nonce, byte[] ciphertext)
            throws GeneralSecurityException {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, key,
                new GCMParameterSpec(128, nonce));
        cipher.updateAAD(CONTEXT);
        return cipher.doFinal(ciphertext); // verifies GCM tag
    }

    // Length-prefix framing so transcript field boundaries are unambiguous.
    private static byte[] transcript(byte[]... fields)
            throws java.io.IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(bytes)) {
            for (byte[] field : fields) {
                out.writeInt(field.length);
                out.write(field);
            }
        }
        return bytes.toByteArray();
    }

    private static void checkIntegratedEnvelope() throws Exception {
        // Receiver holds private key for decapsulation.
        KeyPair receiverKem = generateKemReceiver();

        // Sender holds ML-DSA private key to sign the transcript.
        // Receiver MUST know this public key via a pre-authenticated channel.
        KeyPair senderDsa = generateDsaSigner();

        KEM kem = KEM.getInstance("ML-KEM");
        KEM.Encapsulated packet = kem
                .newEncapsulator(receiverKem.getPublic())
                .encapsulate();

        byte[] encapsulation = packet.encapsulation();
        byte[] salt = new byte[32];
        byte[] nonce = new byte[12];
        RANDOM.nextBytes(salt);
        RANDOM.nextBytes(nonce);

        SecretKey senderAes = deriveAes256(packet.key(), salt);
        byte[] encrypted = encrypt(senderAes, nonce, SAMPLE);

        // Version + suite in CONTEXT are bound into the signed transcript.
        byte[] signedContent = transcript(
                CONTEXT, encapsulation, salt, nonce, encrypted);
        byte[] signature = sign(senderDsa, signedContent);

        // Receiver: verify signature before decapsulating/decrypting.
        require(verify(senderDsa.getPublic(),
                        signedContent, signature),
                "Chu ky envelope khong hop le");

        SecretKey receivedSecret = kem
                .newDecapsulator(receiverKem.getPrivate())
                .decapsulate(encapsulation);
        SecretKey receiverAes = deriveAes256(receivedSecret, salt);
        byte[] decoded = decrypt(receiverAes, nonce, encrypted);
        require(MessageDigest.isEqual(SAMPLE, decoded),
                "Du lieu sau giai ma khac ban goc");

        System.out.println("KEM + HKDF + ML-DSA + AES-GCM: PASS");
        System.out.println("  plaintext bytes=" + SAMPLE.length);
        System.out.println("  ciphertext+tag bytes=" + encrypted.length);

        // Modify encrypted payload: original signature is no longer valid.
        byte[] alteredCiphertext = encrypted.clone();
        alteredCiphertext[0] ^= 0x01;
        byte[] alteredContent = transcript(
                CONTEXT, encapsulation, salt, nonce, alteredCiphertext);
        require(!verify(senderDsa.getPublic(),
                        alteredContent, signature),
                "Chu ky van hop le sau khi sua ciphertext");
        System.out.println("Envelope tampered signature: PASS (rejected)");

        // Even if signature check were bypassed to test AEAD alone, AES-GCM rejects it.
        boolean badTagDetected = false;
        try {
            decrypt(receiverAes, nonce, alteredCiphertext);
        } catch (AEADBadTagException expected) {
            badTagDetected = true;
        }
        require(badTagDetected,
                "AES-GCM khong phat hien ciphertext bi sua");
        System.out.println("AES-GCM tampered tag: PASS (rejected)");

        // Sample plaintext is non-sensitive; never log keys.
        Arrays.fill(decoded, (byte) 0);
    }
}
```

**Notes so the code teaches clearly without misleading:**

- Every run generates fresh **key pairs, encapsulation, salt, and nonce via the provider/`SecureRandom`**. Thus you cannot hard-code ciphertext, signatures, or AES keys into expected outputs.
- Only the **RFC 5869 vector** yields **byte-for-byte deterministic output**. It verifies `HKDF-SHA256` works properly before combining with KEM.
- `require(...)` is always enforced, unlike Java's `assert` keyword which is disabled without `-ea`.
- `Signature.initVerify(...)` takes the **ML-DSA public key**: this is the key that must be authenticated over a network. In the lab it is generated and kept in-process, so no real-world identity verification occurs.
- `getEncoded()` on the KEM shared secret is used **solely for verification on JDK software providers**. With HSMs or non-extractable keys, `getEncoded()` may return `null`, requiring tests that do not export raw secrets.
- `Arrays.fill` only clears **certain copies** we hold; it does not guarantee scrubbing all secret bytes inside the heap, JVM, GC, or provider.
- The program lacks session replay policies, PKI, HSMs, user identities, key rotation, or a formal wire protocol; **it is not a production cryptographic application**.

## 6. Compiling, Running, and Verifying Output

### 6.1. Running on JDK 24

In the directory containing `PqcIntegratedLab24.java`:

```sh
java --version
javac --version

# KDF/HKDFParameterSpec are PREVIEW in JDK 24.
javac --enable-preview --release 24 PqcIntegratedLab24.java

# Preview flag required at Java 24 runtime.
java --enable-preview PqcIntegratedLab24
```

**No** `--add-modules`, `--enable-native-access`, or `--add-opens` flags are needed just to run ML-KEM, ML-DSA, and HKDF here. If an organization's JCA/provider policy blocks an algorithm, inspect security providers/policies rather than opening modules arbitrarily.

**The compiler** may emit a note about preview APIs; this aligns with **JEP 478 in JDK 24**. Do not suppress warnings and assume the API is already final in release 24.

### 6.2. Sample Output — Check Statuses, Not Random Bytes

A successful run prints lines like:

```text
JDK=24...
HKDF RFC5869-A.1: PASS (42 B)
ML-KEM-768 round-trip: PASS
  encapsulation bytes=1088
  secret bytes=32
ML-KEM truncated ciphertext: PASS (rejected)
ML-DSA-65 sign/verify: PASS
  signature bytes=3309
ML-DSA tampered message: PASS (rejected)
ML-DSA wrong public key: PASS (rejected)
KEM + HKDF + ML-DSA + AES-GCM: PASS
  plaintext bytes=58
  ciphertext+tag bytes=74
Envelope tampered signature: PASS (rejected)
AES-GCM tampered tag: PASS (rejected)
ALL TESTS PASS
```

The `SAMPLE` string is pure ASCII and thus **58 bytes** in UTF-8; AES-GCM output is **74 bytes** because the authentication tag is **128 bits (16 bytes)** and `doFinal` appends the tag to the ciphertext. `JDK=24...` is illustrative because patch/build numbers vary. **Never write fixed expected hex strings** for key pairs, encapsulations, signatures, salts, nonces, or GCM ciphertexts.

If any `require(...)` fails, the program **throws `AssertionError` and does not print `ALL TESTS PASS`**. If an algorithm lacks a provider or rejects a key, the program throws a Java security exception; that signals an **unmet environment requirement**, never a reason to silently fall back to another algorithm.

### 6.3. Recompiling on JDK 25 and Later

On **JDK 25**, KDF is finalized via JEP 510:

```sh
javac --release 25 PqcIntegratedLab24.java
java PqcIntegratedLab24
```

You do not need `--enable-preview` **solely for KDF** on JDK 25. If building on JDK 27, recompile with `javac --release 27` and run on Java 27. **Never carry Java 24 preview class files (major 68, minor 65535) onto JVM 25/27**: preview artifacts bind to the release containing the preview API. Once recompiled on 25+, the KDF API is no longer preview.

Inspect class-file metadata if needed:

```sh
javap -verbose PqcIntegratedLab24
```

Look at `major version` and `minor version`. In Java 24, code using a preview API produces **68.65535** class files; compiling without preview on Java 25 produces class major **69** and minor **0**. This reflects the **compiler target**, not algorithmic strength.

## 7. Analyzing Each Verification Check: What Was Proven?

| Test run | Actually proves | Does **not** prove |
| --- | --- | --- |
| **RFC 5869 known-answer** | `HKDF-SHA256` computes exact OKM for the fixed public vector | That HKDF turns weak passwords into strong secrets, or that every provider is FIPS-certified |
| **KEM round-trip** | Two calls with matching ML-KEM keys and ciphertext reproduce the same shared secret | That the recipient was authenticated or that static keys give forward secrecy |
| **KEM truncated ciphertext** | API rejects wrong-sized buffers | That modifying a same-length ciphertext will always throw from `decapsulate` |
| **ML-DSA verify(true)** | Signature matches the message and verification public key | That the public key actually belongs to a trusted application identity |
| **ML-DSA verify(false)** | Modifying the message invalidates the original signature | That the system has replay protection, key revocation, or timestamp policies |
| **AES-GCM round-trip** | Sender/receiver derive matching AES keys via KEM + HKDF and decrypt correctly | That the network protocol handles authentication, session binding, and nonces properly |
| **AES-GCM bad tag** | Ciphertext modification is caught at the AEAD layer | That all error paths resist side channels or padding/timing oracles |
| **Program exit PASS** | Lab code paths satisfy the assertions | That the Java/JCA vendor passes compliance audits or full security reviews |

### 7.1. Why Use an RFC 5869 Vector for KDF?

HKDF is **deterministic** given input keying material, salt, info, and output length. In RFC 5869 Appendix A.1:

```text
Hash  = SHA-256
IKM   = 0b (repeated 22 times)
salt  = 000102030405060708090a0b0c
info  = f0f1f2f3f4f5f6f7f8f9
L     = 42 bytes

PRK (32 bytes):
077709362c2e32df0ddc3f0dc47bba63
90b6c73bb50f9c3122ec844ad7c2b3e5

OKM (42 bytes):
3cb25f25faacd57a90434f64d0362f2a
2d2d0a90cf1a5a4c5db02d56ecc4c5bf
34007208d5b887185865
```

Both PRK and OKM here are **public standard test data** and may be printed when debugging the test vector. However, **never apply hex-printing habits** to randomly generated derived keys or KEM shared secrets in real applications.

In the API:

- `HKDFParameterSpec.ofExtract()` builds the **HKDF-Extract** step specification.
- `addIKM(...)` supplies **input keying material**.
- `addSalt(...)` adds salt. Salt is **not** necessarily secret; it may be sent in an envelope if the key schedule permits.
- `thenExpand(info, L)` performs **HKDF-Expand**, where **info** encodes context/purpose and desired byte length.
- `KDF.deriveData(...)` returns **raw bytes** for verifying the known-answer vector; `deriveKey("AES", ...)` returns a `SecretKey` for JCE ciphers.

**Never reuse identical `info` and key material across incompatible purposes.** Real protocols require **domain separation** and spec-defined labels/directions rather than arbitrary demo strings.

### 7.2. Why Doesn't the ML-KEM Test Expect a Fixed Shared Secret?

`KEM.Encapsulator.encapsulate()` uses entropy to produce a **fresh** encapsulation; the shared secret also changes on every run. Valid checks therefore assert:

1. Encapsulation and secret **byte lengths** match FIPS 203.
2. Decapsulating with the **matching private key** recovers the exact 32-byte secret.
3. Truncating the encapsulation throws **`DecapsulateException`**.
4. When modifying ciphertext **while keeping length unchanged**, do not conclude lack of an exception means valid data: ML-KEM uses **implicit rejection**; the receiver obtains a **different secret**, and tampering is only caught later by AEAD/handshake authentication.

**Never compare DER public-key byte counts against raw FIPS 203 sizes**; `X509EncodedKeySpec` and `PKCS8EncodedKeySpec` add ASN.1 wrappers and encoding variations. Interoperability tests must check protocol **algorithm IDs/OIDs** and provider formats.

### 7.3. Why Not Compare Two ML-DSA Signatures with `Arrays.equals`?

Signing the same message with the same private key can still yield different bytes depending on implementation randomness. **The invariant to test is `Signature.verify(...)` returning true on the original input** and false when the message changes or the public key mismatches. **Never compare a second signature byte-for-byte to validate the first.**

ML-DSA-65 generates a raw FIPS 204 signature of **3,309 bytes**. This is **not** the X.509 public key length or PKCS#8 private key length. A signature must bind to an explicit **message/transcript format** and a **trusted public key**; `Signature.verify` succeeding against an attacker-supplied key proves nothing about identity.

### 7.4. Why Verify Both Signature and GCM Tag?

In this lab:

- The **ML-DSA signature** protects the transcript containing `CONTEXT`, ML-KEM ciphertext, salt, GCM nonce, and encrypted payload. Altering any field invalidates **signature verification**.
- The **AES-GCM tag** protects the encrypted payload under the derived AES key, nonce, and AAD. Even if someone skipped ML-DSA verification, modified ciphertext still fails the **GCM tag check**.

The two layers serve distinct roles. In real protocols, **verification order, error messages, key management, and identity binding** must be specified carefully to prevent side channels, oracles, and authentication bypasses.

## 8. Extension Exercises with Expected Results

### Exercise A — Verify HKDF-Extract Separately per RFC 5869

**Requirement:** in addition to checking the 42-byte OKM, use `HKDFParameterSpec.ofExtract()...extractOnly()` to verify the **32-byte PRK** from Appendix A.1.

Code snippet for JDK 24 preview (placed after defining `ikm` and `salt` in Section 5):

```java
byte[] prk = KDF.getInstance("HKDF-SHA256").deriveData(
        HKDFParameterSpec.ofExtract()
                .addIKM(ikm)
                .addSalt(salt)
                .extractOnly());

byte[] expectedPrk = HexFormat.of().parseHex(
        "077709362c2e32df0ddc3f0dc47bba63"
        + "90b6c73bb50f9c3122ec844ad7c2b3e5");

require(MessageDigest.isEqual(expectedPrk, prk),
        "HKDF PRK mismatch");
```

**Expected:** the 32-byte PRK matches, and the 42-byte OKM still matches. Use public RFC vectors; never embed production secrets in assertions.

### Exercise B — Test All Three ML-KEM Parameter Sets

| Case | `NamedParameterSpec` | Encapsulation ciphertext | Shared secret |
| --- | --- | ---: | ---: |
| B1 | `ML_KEM_512` | **768 bytes** | **32 bytes** |
| B2 | `ML_KEM_768` | **1,088 bytes** | **32 bytes** |
| B3 | `ML_KEM_1024` | **1,568 bytes** | **32 bytes** |

**Requirement:** run keygen/encapsulate/decapsulate across all three parameter sets using `encapsulationSize()` and `secretSize()` instead of hard-coding a single size.

**Expected:** ciphertext sizes vary; secrets match per session; **do not** expect ML-KEM-1024 to have a 128-byte shared secret. **Never silently switch parameter sets between sender and receiver.**

### Exercise C — Test All Three ML-DSA Parameter Sets

| Case | `NamedParameterSpec` | Raw signature size |
| --- | --- | ---: |
| C1 | `ML_DSA_44` | **2,420 bytes** |
| C2 | `ML_DSA_65` | **3,309 bytes** |
| C3 | `ML_DSA_87` | **4,627 bytes** |

**Requirement:** parameterize `generateDsaSigner()` and verify `verify(message, signature) == true`, `verify(modified, signature) == false`, and rejection of the wrong public key.

**Expected:** signature sizes match FIPS 204 and verification succeeds/fails appropriately. **Never** compare two signatures for byte equality to force determinism.

### Exercise D — Vary HKDF `salt` or `info`

**Requirement:** reusing one KEM shared secret in the lab, derive two AES keys with **different `info`** values (e.g., `"pqc-lab/client"` and `"pqc-lab/server"`). Verify the derived outputs differ **when exportable on a software provider**, or verify ciphertext encrypted under one key fails decryption under the other.

**Expected:** derived keys for distinct purposes are not interchangeable. Under AES-GCM, the mismatched key causes tag verification failure.

**Limitation:** HKDF is a KDF; it does not define who is client/server, who is authorized to sign, or message ordering. Direction labels must come from a **protocol spec**.

### Exercise E — Flip One Byte in the Transcript

**Requirement:** flip **one byte** of `salt`, `nonce`, `encapsulation`, `CONTEXT`, or `encrypted`, keeping the original signature unchanged.

**Expected:** `verify(...) == false`. In real applications, **reject before decrypting**, never exposing plaintext when signature verification fails.

### Exercise F — Test Invalid-Length Ciphertext Exception

**Requirement:** truncate one trailing byte from `KEM.Encapsulated.encapsulation()` and pass it to `decapsulate`.

**Expected:** `DecapsulateException`. Repeat with a corrupted ciphertext of **valid length** and observe that **absence of an exception does not imply validity**: protocol-level AEAD/authentication must catch it.

### Exercise G — Test AES-GCM Tampering

**Requirement:** flip one byte in the middle of the ciphertext or in the trailing GCM tag, keeping key/nonce/AAD unchanged.

**Expected:** `AEADBadTagException`; **no** valid plaintext is exposed. Never attempt to recover unauthenticated data using an unauthenticated decryption mode.

### Exercise H — Record Structured Output Without Logging Secrets

**Requirement:** record in a test report:

```text
jdk.version
provider.KDF
provider.KEM.encapsulator
provider.KEM.decapsulator
provider.ML-DSA
hkdf.vector.pass
mlkem.roundtrip.pass
mlkem.truncated.pass
mldsa.verify.pass
mldsa.tamper.pass
aesgcm.roundtrip.pass
aesgcm.tamper.pass
```

**Expected:** fields remain consistent across CI runs per vendor/patch; never log private keys, ML-KEM shared secrets, derived AES keys, random nonces *paired with keys*, or raw production payloads. Public RFC test vectors may be logged, while **clearly separating them from runtime session secrets**.

## 9. Automated Test Matrix and Interpreting Failures

To turn the lab into a **test gate**, separate "valid result" from "environment failure" rather than catching every exception and printing `PASS`.

| Test ID | Component | Action | Expected |
| --- | --- | --- | --- |
| **KDF-01** | HKDF | RFC 5869 A.1 with 22 B `0b`, standard salt/info | 42 B OKM matches vector |
| **KDF-02** | HKDF | Separate Extract + Expand | 32 B PRK, 42 B OKM match |
| **KDF-03** | HKDF | Change `info` or `salt` | Derived outputs differ; non-interchangeable |
| **KDF-04** | HKDF | Derive `AES` key, 32 B output length | AES-GCM encrypt/decrypt succeeds |
| **KEM-01** | ML-KEM-768 | Encapsulate → decapsulate with matching key pair | Secrets match |
| **KEM-02** | ML-KEM-768 | `encapsulationSize()` | **1,088 B** |
| **KEM-03** | ML-KEM-768 | `secretSize()` | **32 B** |
| **KEM-04** | ML-KEM | Truncate ciphertext | `DecapsulateException` |
| **KEM-05** | ML-KEM | Same-length corrupted ciphertext | **Do not judge by exception**; rejected at authentication |
| **KEM-06** | ML-KEM | Loop 512/768/1024 | Ciphertexts **768/1,088/1,568 B** |
| **DSA-01** | ML-DSA-65 | Sign and verify original message | `true` |
| **DSA-02** | ML-DSA-65 | Flip byte in message | `false` |
| **DSA-03** | ML-DSA-65 | Verify with another party's public key | `false` |
| **DSA-04** | ML-DSA | Loop 44/65/87 | Signatures **2,420/3,309/4,627 B** |
| **AEAD-01** | AES-GCM | Encrypt → decrypt with same key/nonce/AAD | Plaintext matches |
| **AEAD-02** | AES-GCM | Modify ciphertext or tag | `AEADBadTagException` |
| **AEAD-03** | AES-GCM | Change AAD without changing ciphertext | Tag fails |
| **BIND-01** | ML-DSA | Alter suite/context metadata in signed transcript | Signature fails |
| **ENV-01** | Runtime | JDK 24 compile preview + run preview | Starts cleanly and all PASS |
| **ENV-02** | Runtime | Recompile with JDK 25 release 25 | Runs without preview flag |
| **ENV-03** | Provider | Inspect active algorithm/provider | Matches policy; no silent fallback |
| **SEC-01** | Logging | Audit stdout and log files | Contains no key material/secrets |
| **SEC-02** | Failure handling | Run negative tests | Program never marks invalid data as "pass" |

**Anti-false-positive rule:** when a test expects `DecapsulateException` or `AEADBadTagException` and none is thrown, the test must **FAIL explicitly**, rather than continuing and printing "PASS" in `finally`. `require(...)` in the example enforces this.

### Why Not Call `System.out.println(Arrays.toString(secret))`?

Confirming two shared secrets match does not justify **printing them publicly**. Software-provider tests can compare bytes directly in memory without logging them. With HSMs, keys may be **non-extractable**, so production tests should verify **ability to sign/encrypt or perform key confirmation**, rather than demanding `SecretKey.getEncoded()`.

## 10. Distinguishing API Errors, Crypto Errors, and Protocol Errors

| Observation | Root cause category | Appropriate handling |
| --- | --- | --- |
| `javac` reports preview API not enabled | **JDK 24 preview KDF** | Pass `javac --enable-preview --release 24` or move to JDK 25+ |
| Java 24 runtime rejects preview class | Missing `--enable-preview` | Enable preview **on JVM 24 for 24 artifacts**, never across releases |
| JVM 25/27 refuses Java 24 preview class | Preview class files bind to version | **Recompile** on newer JDK against final API |
| `NoSuchAlgorithmException: ML-KEM` | Provider/JDK lacks algorithm | Verify JDK 24+ and security providers/policies |
| `NoSuchAlgorithmException: ML-DSA` | Provider lacks signature algorithm | Check JDK and active provider |
| `NoSuchAlgorithmException: HKDF-SHA256` | KDF implementation missing/unregistered | Check JDK preview/final state and providers |
| `InvalidAlgorithmParameterException` | Unsupported KDF spec/length or parameter set | Supply valid HKDF/ML-* spec per API contract |
| `InvalidKeyException` creating KEM encapsulator | Wrong key type or incompatible key provider | Never pass an ML-DSA key as an ML-KEM public key |
| `DecapsulateException` | Wrong-length KEM ciphertext or decapsulation failure | Reject input and abort handshake/protocol |
| Decapsulating **tampered same-length** ciphertext returns a secret | ML-KEM **implicit rejection** | Never treat as authenticated; AEAD/key confirmation must reject |
| `Signature.verify` returns `false` | Message/signature/key mismatch | Reject; inspect key identity and transcript per protocol |
| `SignatureException` | Malformed signature bytes or provider rejection | Never treat as "verify=true"; log safely and reject |
| `AEADBadTagException` | Wrong key/nonce/AAD or tampered ciphertext/tag | Reject whole message; never expose plaintext |
| `getEncoded() == null` | Provider keeps key non-extractable | Use crypto operations/key handles; never assume extractability |
| Repeated signatures differ byte-for-byte | Randomized/hedged signing, fresh key pairs | Verify with `verify`; **never** byte-compare raw signatures |
| Sign/verify PASS yet peer is spoofed | Signer public key unauthenticated | Add PKI/trust store/pinning and identity binding |
| AES-GCM decrypt PASS yet protocol suffers replays | Missing session/replay policy | Use a standard protocol with key schedules, sequence numbers, freshness |
| Java 24 has ML-KEM yet TLS skips PQ hybrid | KEM primitive **is not** TLS integration | Check JSSE/JDK/vendor, named groups, and real handshake |

**Never mask environment differences** by catching `Exception` and silently falling back to classical/weaker algorithms. Post-quantum security requirements demand **explicit capability negotiation and downgrade policies**; if a peer lacks support, failing vs. falling back is a protocol/security policy decision.

## 11. Security Considerations Before Moving from Lab to Production

### 11.1. Boundaries of KEM, KDF, Signatures, and AEAD

- **ML-KEM** establishes *keying material*, **not** arbitrary file/message encryption. `encapsulation()` does not hold plaintext.
- **HKDF** derives keys from a shared secret; it adds no entropy and is **not** a password-hashing algorithm. User passwords require dedicated password KDFs and policies (such as Argon2id or PBKDF2 within approved standards).
- **ML-DSA** provides digital signatures, not key exchange or encryption. `verify=true` authenticates identity **only when the public key is bound to a trusted identity**.
- **AES-GCM** provides confidentiality and integrity for ciphertext given proper key/nonce management, yet cannot verify the origin of a KEM public key.
- A **static ML-KEM recipient key** does not provide forward secrecy on its own: if the long-term private key is later compromised, previously recorded encapsulations can be decapsulated. Use **ephemeral/hybrid key exchange** and key lifecycles per protocol.

### 11.2. Nonces and Key Schedules

The lab creates **one AES-256 key and one 12-byte nonce for a single message**; never reuse the same nonce with the same AES-GCM key. Multi-message/multi-session systems need **deterministic nonce constructions, sequence numbers, key rotation, and message-count limits** per a reviewed protocol. Never generate unbounded random nonces under one key while ignoring birthday-bound collision limits.

**HKDF domain separation:** tailor `CONTEXT` by role and application, binding protocol version, suite, and transcript per spec. If one KEM secret derives multiple keys, assign **distinct purpose labels**, avoiding reusing `info` to produce identical AES keys for both directions.

### 11.3. Sizes, Serialization, and Providers

- **FIPS raw key sizes differ from DER key encodings.** In Java, `KeyFactory` supports `X509EncodedKeySpec`/`PKCS8EncodedKeySpec` when provided; **never slice fixed byte offsets out of DER** manually.
- For interoperable public keys/certificates across systems, follow **RFC 9935 (03/2026)** for ML-KEM in certificates and related standards for ML-DSA; test interop with the exact JDK/provider/PKI chain.
- Lab tests rely on **standard JDK SunJCE/SUN software providers**; HSM/PKCS#11 or custom providers can differ in behavior, key extractability, and algorithm support.
- **Having FIPS 203/204 implementations does not mean the provider holds a FIPS 140-3 certificate.** Compliance requires certified modules/providers, approved modes, and formal validation.
- Never extrapolate performance from a single educational run; benchmark keygen, signing, KEM, KDF, and AEAD independently under realistic load.

### 11.4. Protocol Design Cannot Be Copied Directly from Demo Code

The lab frames transcripts with a **4-byte length prefix** per field. That removes ambiguity **within one program**, **not as a standardized wire format** or a DoS-resistant network parser.

A real system needs at least:

1. **Defined protocol suite/version**, ML-KEM/ML-DSA parameter sets, HKDF, and AEAD.
2. **Public key authentication** before trusting keys: certificate chains, trust stores, pinning, or reviewed trust distribution.
3. **Frame/input length bounds before allocation**, validating algorithm IDs and canonical encodings.
4. **Binding transcript, identities, roles, suite, and key IDs** into authentication and key derivation.
5. **Replay and downgrade protection**, uniform error handling, key rotation, and revocation.
6. **Protection of private/shared/derived keys** in memory/HSM, never logging/exporting them to metrics.
7. **TLS 1.3 with supported and negotiated hybrid KEM** or another reviewed standard protocol, rather than shipping ad-hoc signature + ciphertext packets over the network.

**Current JDK comparison:** **JEP 527** integrates TLS 1.3 hybrid key exchange into **SunJSSE in JDK 27**, including groups like `X25519MLKEM768` per **RFC 10024 (08/2026)**; LTS updates may backport support depending on vendor. **JDK 24 having the ML-KEM JCA primitive does not mean its TLS 1.3 automatically negotiates hybrids.** When "post-quantum TLS" is required, inspect the **actual negotiated named group**, not just `KEM.getInstance("ML-KEM")`.

## 12. Checklist for Learners and Reviewers

- [ ] Check the active **JDK vendor/version/patch** via `java --version`.
- [ ] On **JDK 24**, pass `--enable-preview --release 24` to `javac` and `--enable-preview` to the JVM for KDF.
- [ ] On **JDK 25+**, recompile for the newer release and run **without preview** for KDF alone.
- [ ] Include **RFC 5869 Appendix A.1** matching all 42 OKM bytes.
- [ ] Keep sample data and public test vectors separate from **session-random keys/secrets**.
- [ ] Explicitly specify `NamedParameterSpec.ML_KEM_768` and `ML_DSA_65`, never relying on defaults.
- [ ] Distinguish **ML-KEM encapsulation ciphertext** from **shared secret**.
- [ ] ML-KEM round-trip yields identical **32-byte secrets** and a **1,088-byte ciphertext**.
- [ ] Truncated ML-KEM ciphertext is rejected; understand **implicit rejection** for modified same-length ciphertext.
- [ ] ML-DSA-65 produces a **3,309-byte signature**, verifying true on the original message.
- [ ] Tampered message or wrong public key causes `Signature.verify` to return false.
- [ ] HKDF derives the AES key using `salt`, `info`, and **domain separation**.
- [ ] AES-GCM uses a **fresh 12-byte nonce per encryption under a key**, **128-bit tag**, and consistent AAD.
- [ ] AES-GCM round-trip recovers the exact UTF-8 plaintext.
- [ ] Tampering with ciphertext or tag throws **`AEADBadTagException`**; never expose plaintext on bad tag.
- [ ] Signed transcript covers **suite/context, ML-KEM ciphertext, salt, nonce, and encrypted payload**.
- [ ] Never print key bytes, private keys, derived secrets, or signing secret material to logs.
- [ ] Include **always-on fail-fast assertions** independent of `-ea`, printing `ALL TESTS PASS` only when every test passes.
- [ ] Document lab limitations: no PKI, replay policy, key rotation, or protocol interoperability.
- [ ] For new production deployments, prefer a **security-patched JDK and standardized protocols**, not JDK 24 preview APIs.
- [ ] Cross-check FIPS 203/204, RFC 5869, RFC 9935, and version-matched JCA docs for interoperability.

## 13. Self-Check: Questions and Short Answers

**1. Why is `--enable-preview` required on JDK 24 but not on JDK 25 for this lab?**

Because `javax.crypto.KDF` and `HKDFParameterSpec` were introduced as **preview by JEP 478 (Java 24)** and **finalized by JEP 510 (Java 25)**. The ML-KEM/ML-DSA primitives are **standard implementations in Java 24**, not the reason preview is required.

**2. How do `KEM.Encapsulated.key()` and `encapsulation()` differ?**

`key()` is the **shared secret** kept confidential and fed to KDF; `encapsulation()` is the **KEM ciphertext** sent to the receiver for decapsulation. **Never transmit `key().getEncoded()` over the network.**

**3. Why does the HKDF test compare bytes while the ML-DSA test calls `verify`?**

HKDF has a **deterministic known-answer vector** for the RFC 5869 inputs, allowing byte comparison. ML-DSA signatures/key pairs may use randomness; what matters is **signature validity against the message and public key**, not byte equality across runs.

**4. If ML-KEM ciphertext is modified yet `decapsulate` throws no error, is it safe?**

ML-KEM uses **implicit rejection**. Lack of an exception never proves peer authentication or valid ciphertext. Higher layers must verify **AEAD tags, signature/handshake authentication, and key confirmation** per protocol.

**5. Does a valid ML-DSA signature prove the sender is an authorized user?**

No. The receiver needs a **trusted public key already bound to an identity**. If you blindly accept a public key attached by an attacker, `verify=true` only proves the signature matches that key.

**6. Can KDF replace a password hashing algorithm?**

No. HKDF derives keys from **input keying material with sufficient entropy**. Low-entropy passwords require dedicated password KDFs and policies, never a single HKDF pass.

**7. Can a lab combining KEM, KDF, ML-DSA, and AES-GCM be deployed directly on the Internet as a secure protocol?**

No. It lacks a standardized wire format, peer authentication, replay protection, session state, key rotation, uniform error handling, audits, and protocol review.

**8. Does passing this test prove Java 24's TLS is already using ML-KEM?**

No. This tests **JCA/JCE primitives**; hybrid TLS requires **SunJSSE/provider support** for named groups and verification on a real TLS handshake.

## 14. Conclusion

This lab produces **three independent lines of evidence**: a **deterministic match** against **HKDF RFC 5869**, **invariants and round-trip matching** for **ML-KEM**, and **valid/invalid signature checks** for **ML-DSA**. Combined with **AES-GCM**, learners practice keeping shared secrets private, deriving context-bound keys, authenticating transcripts, and detecting tampered ciphertexts **without ever printing a secret key**.

The enduring skills are **using JCA/JCE providers, FIPS 203/204 standards, RFC 5869 HKDF, the finalized JDK 25 KDF API, and verifying failures at proper authentication layers**. Do not retain dependencies on **JDK 24 preview KDF** or turn lab code into a homegrown production protocol.

## Official References

- [JEP 478 — Key Derivation Function API (Preview)](https://openjdk.org/jeps/478) — KDF in Java 24 is **preview**.
- [JEP 510 — Key Derivation Function API](https://openjdk.org/jeps/510) — **final in JDK 25**, keeping the JDK 24 preview API unchanged.
- [JEP 496 — Quantum-Resistant Module-Lattice-Based Key-Encapsulation Mechanism](https://openjdk.org/jeps/496) — ML-KEM in Java 24.
- [JEP 497 — Quantum-Resistant Module-Lattice-Based Digital Signature Algorithm](https://openjdk.org/jeps/497) — ML-DSA in Java 24.
- [Oracle JDK 24 — KDF](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/KDF.html) — preview contract, `deriveData`, `deriveKey`, and provider selection.
- [Oracle JDK 24 — HKDFParameterSpec](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.html) — `ofExtract()`, `addIKM()`, `addSalt()`, `thenExpand()`.
- [Oracle JDK 24 — KEM](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/KEM.html) — encapsulator/decapsulator.
- [Oracle JDK 24 — KEM.Encapsulator](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/KEM.Encapsulator.html) — `encapsulationSize()`, `secretSize()`, and `encapsulate()`.
- [Oracle JDK 24 — KEM.Decapsulator](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/KEM.Decapsulator.html) — `decapsulate()` and `DecapsulateException`.
- [Oracle JDK 24 — NamedParameterSpec](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/security/spec/NamedParameterSpec.html) — ML-KEM and ML-DSA constants.
- [Oracle JDK 24 — Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/24/docs/specs/security/standard-names.html) — standard algorithm names for KDF/KEM/Signature.
- [Oracle JDK 24 — JDK Providers](https://docs.oracle.com/en/java/javase/24/security/oracle-providers.html) — ML-KEM, ML-DSA, and HKDF provider support.
- [Oracle JDK 24 — Preview Features](https://docs.oracle.com/en/java/javase/24/language/preview-language-and-vm-features.html) — compile/run flags for preview.
- [Oracle JDK 25 — KDF](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KDF.html) — **final** API.
- [Inside Java — JDK 24 Security Enhancements](https://inside.java/2025/04/08/jdk24-security-enhancements/) — JEP 496/497 and signature usage.
- [Inside Java — JDK 25 Security Enhancements](https://inside.java/2025/09/24/jdk25-security-enhancements/) — confirms KDF finalized in JDK 25 without API changes.
- [NIST FIPS 203 — ML-KEM](https://csrc.nist.gov/pubs/fips/203/final) — three parameter sets and ciphertext sizes.
- [NIST FIPS 204 — ML-DSA](https://csrc.nist.gov/pubs/fips/204/final) — three parameter sets and signature sizes.
- [RFC 5869 — HKDF](https://www.rfc-editor.org/rfc/rfc5869.html) — **Appendix A.1** IKM/salt/info, PRK, and OKM test vector used in the lab.
- [RFC 9935 — ML-KEM in Certificates](https://www.rfc-editor.org/rfc/rfc9935.html) — PKIX key representation and OIDs (published 2026).
- [RFC 10024 — Post-Quantum Traditional Hybrid Key Agreement for TLS 1.3](https://www.rfc-editor.org/rfc/rfc10024.html) — TLS 1.3 hybrid groups (2026).
- [JEP 527 — Post-Quantum Hybrid Key Exchange for TLS 1.3](https://openjdk.org/jeps/527) — hybrid TLS integration in JDK 27.
- [RFC 5116 — Authenticated Encryption with Associated Data](https://www.rfc-editor.org/rfc/rfc5116.html) — nonce/AAD/AEAD model explaining the GCM checks.
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — selecting supported JDKs and security updates.
