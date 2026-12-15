# ChaCha20 in Java 11+: Cipher, SecretKey, and Provider Selection

> **Parent topic:** ChaCha20. This lesson explains three core API layers in the Java Cryptography Architecture (JCA/JCE): `javax.crypto.Cipher` for encryption/decryption, `javax.crypto.SecretKey` to represent secret keys, and `java.security.Provider` to select implementations. The code runs on Java 11+ using ChaCha20 and ChaCha20-Poly1305 introduced in Oracle/OpenJDK in JDK 11 (JEP 329). These APIs remain supported on modern JDKs; do not use legacy stream ciphers or techniques that bypass authentication checks.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **raw ChaCha20** (a stream cipher, content confidentiality only) from **ChaCha20-Poly1305** (AEAD: encryption **and** data integrity/authenticity verification).
2. Create a `Cipher` via `Cipher.getInstance("ChaCha20")` or `Cipher.getInstance("ChaCha20-Poly1305")`, then call `init` and `doFinal` properly.
3. Generate a 256-bit ChaCha20 key with `KeyGenerator.getInstance("ChaCha20")`; know when to use `SecretKeySpec` for securely provisioned keys.
4. Configure a 12-byte nonce and 32-bit counter using `ChaCha20ParameterSpec` for raw ChaCha20; use `IvParameterSpec` for ChaCha20-Poly1305 in SunJCE.
5. Distinguish **Cipher algorithm names**, **key algorithm names**, and **provider names**; avoid erroneously calling `KeyGenerator.getInstance("ChaCha20-Poly1305")`.
6. Let JCA/JCE select the default provider, inspect the actual provider after `init`, and explicitly specify a provider only when compliance/hardware/key material genuinely requires it.
7. Run a demo with random keys, random nonces, AEAD round-trip, ciphertext/tag tampering detection, and comparison with raw ChaCha20.
8. Design a safe key/nonce lifecycle: never reuse a **(key, nonce)** pair for different encryptions, never log keys, and never skip tag checks.
9. Recognize `NoSuchAlgorithmException`, `InvalidKeyException`, `InvalidAlgorithmParameterException`, and `AEADBadTagException`, and perform QA using a test matrix.

## 2. Core Mechanism: Cipher, Key, Parameters, and Provider

When working with ChaCha20, each object has a distinct responsibility:

~~~text
Transformation name
    |
    | Cipher.getInstance("ChaCha20-Poly1305")
    v
Cipher (JCE engine API) --------------------------+
    |                                             |
    | Cipher.init(ENCRYPT_MODE, key, params)      | Provider: SunJCE or
    v                                             | another valid provider
SecretKey (256-bit key)                           |
    +--- KeyGenerator("ChaCha20")                 |
    +--- or SecretKeySpec(keyBytes, "ChaCha20")   |
                                                  |
AlgorithmParameterSpec                            |
    +--- IvParameterSpec(12-byte nonce)       <---+
             |
             v
       updateAAD(aad)  [AEAD only]
             |
             v
       doFinal(plaintext)
             |
             v
    ciphertext || 16-byte authentication tag
~~~

**Role of each API:**

| Component | Question it answers | What it does NOT do automatically |
| --- | --- | --- |
| `Cipher` | "Which transformation do I use to encrypt/decrypt?" | Does not guarantee system-wide nonce uniqueness |
| `SecretKey` | "Which secret key will be used?" | Does not generate nonces or perform encryption |
| `KeyGenerator` | "How do I generate a valid random key?" | Does not store or rotate keys long-term for you |
| `SecretKeySpec` | "How do I wrap existing key bytes into a Key object?" | **Does not** verify that bytes came from a secure random source |
| `ChaCha20ParameterSpec` | "What are the nonce and block counter for raw ChaCha20?" | Is not the parameter class for SunJCE's Poly1305 |
| `IvParameterSpec` | "Which nonce/IV is used for ChaCha20-Poly1305?" | Does not ensure the nonce has never been used before |
| `Provider` | "Where does the algorithm implementation live?" | Does not prove the algorithm is approved under every compliance regime |

**Key takeaway:** `SecretKey` is an interface, **not a "different" key type per mode**. With Oracle/OpenJDK SunJCE, the same 256-bit key labeled `ChaCha20` works for either the ChaCha20 stream cipher **or** ChaCha20-Poly1305; however, every **encryption** requires a fresh nonce, and purpose/key separation should be managed explicitly.

## 3. Two Transformations to Distinguish Clearly

### 3.1. ChaCha20: Stream Cipher Without an Authentication Tag

~~~java
Cipher raw = Cipher.getInstance("ChaCha20");
~~~

ChaCha20 takes:

- **Key:** 256 bits = 32 bytes.
- **Nonce:** 96 bits = 12 bytes.
- **Initial block counter:** 32-bit integer, passed via `ChaCha20ParameterSpec`.
- **Plaintext** and **ciphertext** have the exact same byte length, because this is a stream cipher with no block padding.
- **No authentication tag.** `Cipher.doFinal` returning decrypted bytes **does not prove** the ciphertext was not modified.

The mechanism XORs a keystream with the plaintext. If someone flips a bit in the ciphertext, the corresponding bit in the plaintext flips upon decryption **without any exception**. Therefore, to protect standalone application data, **do not choose raw ChaCha20 as the default**.

### 3.2. ChaCha20-Poly1305: AEAD with Integrity Verification

~~~java
Cipher aead = Cipher.getInstance("ChaCha20-Poly1305");
~~~

ChaCha20-Poly1305 combines:

- **ChaCha20** to encrypt the data;
- **Poly1305** to compute/verify an authentication tag;
- **AAD (Additional Authenticated Data)** if the application has metadata that requires integrity protection **without encryption**.

In the standard SunJCE variant: **12-byte nonce**, **16-byte tag**. The `doFinal` encryption output contains `ciphertext || tag`. On decryption, `doFinal` verifies the tag; if ciphertext, tag, AAD, key, or nonce do not match, it typically throws `AEADBadTagException`.

**Why AEAD is recommended:** many applications require both content confidentiality and assurance that ciphertext has not been forged. Raw ChaCha20 only satisfies the first; manually bolting on a MAC is tricky and error-prone regarding ordering, key separation, and message framing. For new data, prefer **ChaCha20-Poly1305** (or another AEAD permitted by your system/policy, such as AES-GCM).

### 3.3. Comparison Table

| Property | `ChaCha20` | `ChaCha20-Poly1305` |
| --- | --- | --- |
| Algorithm type | Stream cipher | AEAD |
| Java Cipher name | `"ChaCha20"` | `"ChaCha20-Poly1305"` |
| Key | 256 bits | 256 bits |
| Nonce | 12 bytes | 12 bytes |
| Java 11 SunJCE parameter | `ChaCha20ParameterSpec(nonce, counter)` | `IvParameterSpec(nonce)` |
| Application-supplied counter | Yes, in `ChaCha20ParameterSpec` | Not configured directly; AEAD manages it internally |
| Authentication tag | **None** | **16 bytes** |
| AAD | None | Yes, via `updateAAD` |
| Decryption when data is modified | Can return bad plaintext **silently** | Verifies tag and rejects when invalid |
| Recommendation for new stored/transmitted data | Do not use alone if authentication is needed | Usually an appropriate choice |

**Never confuse** JCE's `ChaCha20` with a TLS cipher suite whose name contains `CHACHA20_POLY1305`. TLS is a separate protocol where JSSE negotiates cipher suites during the TLS handshake; you do not call `Cipher.getInstance(...)` manually to enable a TLS cipher suite on an HTTP Client.

## 4. Obtaining a Cipher Instance: Choosing the Right Transformation Name

### 4.1. Names Supported by Oracle/OpenJDK Java 11

~~~java
Cipher stream = Cipher.getInstance("ChaCha20");
Cipher authenticated = Cipher.getInstance("ChaCha20-Poly1305");
~~~

These are **two illustrative calls**; `javax.crypto.Cipher` must be imported and exceptions declared/handled under `GeneralSecurityException`.

Per JEP 329 and SunJCE documentation, these are the proper algorithm names. SunJCE lists them as corresponding to `None/NoPadding` in its transformation table. Do not guess and write `"ChaCha20/GCM/NoPadding"` or `"ChaCha20/CBC/PKCS5Padding"`: GCM/CBC are modes for other algorithms and **are not valid ChaCha20 modes**.

For most block ciphers, Oracle recommends specifying the full transformation to avoid provider-default modes/padding. Specifically for **`"ChaCha20"` and `"ChaCha20-Poly1305"`, they are algorithm names with well-defined semantics** in supporting providers, so use those exact names; do not append arbitrary block cipher modes.

### 4.2. A Newly Created Cipher Is Not Ready to Use

~~~java
Cipher cipher = Cipher.getInstance("ChaCha20-Poly1305");

// Not initialized yet: cannot call doFinal on a payload successfully.
cipher.init(Cipher.ENCRYPT_MODE, key, new IvParameterSpec(nonce));

byte[] result = cipher.doFinal(plaintext);
~~~

This is **illustrative code** inside a method where `key`, `nonce`, and `plaintext` have been safely created.

`Cipher.getInstance` only locates an implementation; `init` sets the mode, key, and parameters; `doFinal` finishes processing. Never try to call `doFinal` on an uninitialized `Cipher`. Never share a single `Cipher` as a multi-threaded singleton: it holds **mutable internal state** and must not be considered thread-safe.

### 4.3. "Having a Cipher" Does Not Mean "Final Provider Selected"

JCA uses provider lookup and **delayed provider selection** in some engines, including `Cipher`. The final provider may only be decided when `init` inspects the actual `Key` object. Thus:

~~~java
Cipher c = Cipher.getInstance("ChaCha20-Poly1305");
c.init(Cipher.ENCRYPT_MODE, key, new IvParameterSpec(nonce));

String selectedProvider = c.getProvider().getName();
~~~

**Illustrative code.** Reading `getProvider()` **after `init`** reflects the provider actually chosen to handle the key and parameters. Per the JDK Security Developer's Guide, calling `getProvider()` before `init` can force the JDK to pick a provider prematurely; for HSM/opaque keys, that can cause incompatibility.

## 5. SecretKey: Generating Keys Properly, Never Using Passwords Directly

### 5.1. Preferred Approach: KeyGenerator("ChaCha20")

~~~java
KeyGenerator generator = KeyGenerator.getInstance("ChaCha20");
generator.init(256);

SecretKey key = generator.generateKey();
~~~

This is **illustrative code**; import `KeyGenerator` and `SecretKey`. `256` is the number of **bits**, i.e., 32 bytes. With SunJCE, `KeyGenerator.getInstance("ChaCha20")` produces a key suitable for **both ChaCha20 and ChaCha20-Poly1305**.

Do not assume `KeyGenerator.getInstance("ChaCha20-Poly1305")` exists: in the JDK, the standard algorithm name for the **key generator** is `"ChaCha20"`, even though the `Cipher` is named `"ChaCha20-Poly1305"`.

To control the randomness source explicitly:

~~~java
SecureRandom random = new SecureRandom();

KeyGenerator generator = KeyGenerator.getInstance("ChaCha20");
generator.init(256, random);

SecretKey key = generator.generateKey();
~~~

`SecureRandom` produces cryptographic-grade randomness per the provider. **Never use `java.util.Random`, current time, sliced/concatenated random UUIDs, or fixed ASCII strings** as production keys. A 256-bit key requires sufficient entropy; a 32-byte length **does not by itself make** a weak key strong.

### 5.2. SecretKeySpec: When You Already Have Proper Raw Key Bytes

~~~java
byte[] keyBytes = loadKeyFromSecureStore(); // Application-supplied helper.

if (keyBytes.length != 32) {
    throw new IllegalArgumentException("Expected 32-byte ChaCha20 key");
}

SecretKey key = new SecretKeySpec(keyBytes, "ChaCha20");
~~~

**Illustrative snippet** requiring implementation of `loadKeyFromSecureStore()` and imports for `SecretKeySpec` and `SecretKey`. `SecretKeySpec` only **wraps bytes and an algorithm name**; it does not fetch from KMS/HSM, generate randomness, validate source trustworthiness, or ensure secure storage.

**Do NOT do this:**

~~~java
// WRONG: UTF-8 password is not a random 256-bit key.
byte[] keyBytes = password.getBytes(StandardCharsets.UTF_8);
SecretKey wrong = new SecretKeySpec(keyBytes, "ChaCha20");
~~~

The bad snippet is an anti-pattern example; `password` is a hypothetical variable. If encrypting with a user password, use a policy-compliant **password-based KDF** with a random salt, work factor, and proper key management. Never convert a password straight into a key via `getBytes`, truncation, or a plain hash and consider it secure.

### 5.3. Key.getAlgorithm() and getEncoded()

`SecretKey` extends `Key`:

| API | Meaning | What to watch out for |
| --- | --- | --- |
| `key.getAlgorithm()` | Algorithm name, typically `ChaCha20` | Does not indicate whether the key is securely protected |
| `key.getFormat()` | Key encoding format, if exportable | Opaque/HSM keys may have no exportable format |
| `key.getEncoded()` | Key bytes in that format or `null` | Never log, print, or expose directly in JSON/API responses |
| `key.getClass()` | Class type of the Key implementation | Do not use to assume raw bytes are always available |
| `KeyGenerator.getProvider()` | Provider that generated the key | May differ from `Cipher`'s actual provider when keys are validly passed across |

In demos with the software SunJCE provider, `getEncoded()` returns 32 bytes. In production, **HSM/token keys** may disallow exporting raw bytes, so `getEncoded() == null` is a real scenario rather than necessarily an error.

**Key management:** use a KMS/HSM/keystore matching the required protection level; enforce access control, lifecycle, rotation, key IDs, backup/recovery, key separation, and wipe sensitive data where possible. Do not serialize raw keys into a file next to the ciphertext just for decryption convenience.

## 6. Parameters: Nonce, Counter, and AAD Are Non-Negotiable

### 6.1. Raw ChaCha20: ChaCha20ParameterSpec

~~~java
byte[] nonce = new byte[12];
new SecureRandom().nextBytes(nonce);

ChaCha20ParameterSpec params =
        new ChaCha20ParameterSpec(nonce, 1);

Cipher raw = Cipher.getInstance("ChaCha20");
raw.init(Cipher.ENCRYPT_MODE, key, params);
byte[] encrypted = raw.doFinal(plaintext);
~~~

This is an **illustrative snippet**; import `ChaCha20ParameterSpec`, `Cipher`, `SecureRandom` and have `key`/`plaintext` ready.

Per the Java 11 API:

- `nonce` must be **exactly 12 bytes**; `ChaCha20ParameterSpec` rejects other lengths.
- `counter` is a 32-bit integer (`int`). The example uses **1**. Counter is the **block counter**, not a message count or nonce index.
- SunJCE validates the parameter type for ChaCha20. Do not use `IvParameterSpec` instead of `ChaCha20ParameterSpec` for raw ChaCha20.
- Do not increment `counter` arbitrarily to "reuse the same nonce across multiple messages": keystream regions can easily overlap, especially when payloads vary in length. **The safer strategy is using a distinct nonce per encryption under the same key**.

`ChaCha20ParameterSpec.getNonce()` returns a copy of the array. However, defensive copying in the API **does not replace** designing nonce uniqueness. A nonce does not need to be secret; a nonce **reused with the same key** can break security.

### 6.2. ChaCha20-Poly1305: IvParameterSpec

~~~java
byte[] nonce = new byte[12];
new SecureRandom().nextBytes(nonce);

Cipher aead = Cipher.getInstance("ChaCha20-Poly1305");
aead.init(Cipher.ENCRYPT_MODE, key, new IvParameterSpec(nonce));

aead.updateAAD("header-v1".getBytes(StandardCharsets.UTF_8));
byte[] sealed = aead.doFinal(plaintext);
~~~

This is an **illustrative snippet**. In SunJCE, `ChaCha20-Poly1305` uses **`IvParameterSpec` with an exact 12-byte nonce**; do not use `ChaCha20ParameterSpec` (with counter) to initialize AEAD. The internal counter follows the ChaCha20-Poly1305 specification; applications **do not** supply it manually.

**AAD** (Additional Authenticated Data):

- Is data that is **authenticated but not encrypted**: e.g., version, purpose, tenant ID, or record ID.
- The receiver must supply the **exact same AAD byte sequence** before decryption `doFinal`.
- If AAD differs, authentication tag verification fails.
- `updateAAD(...)` must be called **before** processing plaintext/ciphertext via `update(...)` or `doFinal(...)`.
- AAD does not replace application authentication/authorization; it protects the binding between data and explicit metadata.

### 6.3. Is a Nonce a Secret?

**No.** Nonces are commonly stored alongside ciphertext. However, a nonce must be **unique per encryption under a key**. With random 96-bit nonces, collision probability is very small at moderate scale, **but not zero**, and grows with encryption count (birthday bound). For very high volumes, multiple processes, or long-lived keys, consider a persistently allocated counter/epoch-based nonce manager or key rotation policy. Never derive nonces from `System.currentTimeMillis()`, PID, or a counter that resets on restart.

**Key rotation does not fix old ciphertexts exposed by nonce reuse**. This is a pre-deployment design requirement.

## 7. Complete Java 11+ Program, Tested with the JDK

The following demo connects **Cipher + SecretKey + Provider** together:

1. Generates a 256-bit ChaCha20 `SecretKey` via `KeyGenerator`.
2. Selects `Cipher.getInstance("ChaCha20-Poly1305")` **without pinning a provider**.
3. Encrypts a small text payload with a **12-byte nonce + AAD** and checks that ciphertext is 16 bytes longer than plaintext due to the tag.
4. Decrypts and checks the round-trip.
5. Flips one bit of the tag and checks `AEADBadTagException`.
6. Generates a different nonce to encrypt/decrypt **raw** ChaCha20 using `ChaCha20ParameterSpec`; shows that the raw stream cipher **does not automatically detect** modified ciphertext.
7. Logs the provider **after `init`** to reflect the actual implementation.

Create **`ChaCha20ProviderDemo.java`**:

~~~java
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.ChaCha20ParameterSpec;
import javax.crypto.spec.IvParameterSpec;

import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;

public class ChaCha20ProviderDemo {

    public static void main(String[] args) throws Exception {
        SecureRandom rng = new SecureRandom();

        KeyGenerator keyGen = KeyGenerator.getInstance("ChaCha20");
        keyGen.init(256, rng);
        SecretKey key = keyGen.generateKey();

        System.out.println("key.algorithm=" + key.getAlgorithm());
        System.out.println("key.bytes=" + key.getEncoded().length);

        // Use a fresh nonce per ENCRYPT; nonce need not be secret.
        byte[] nonce = new byte[12];
        rng.nextBytes(nonce);

        byte[] aad = "metadata-v1"
                .getBytes(StandardCharsets.UTF_8);
        byte[] clear = "Hello ChaCha20"
                .getBytes(StandardCharsets.UTF_8);

        // AEAD: ciphertext + authentication tag.
        Cipher seal = Cipher.getInstance("ChaCha20-Poly1305");
        seal.init(Cipher.ENCRYPT_MODE, key,
                new IvParameterSpec(nonce));
        seal.updateAAD(aad);

        byte[] sealed = seal.doFinal(clear);
        System.out.println("aead.provider="
                + seal.getProvider().getName());
        System.out.println("aead.tagBytes="
                + (sealed.length - clear.length));

        Cipher open = Cipher.getInstance("ChaCha20-Poly1305");
        open.init(Cipher.DECRYPT_MODE, key,
                new IvParameterSpec(nonce));
        open.updateAAD(aad);

        byte[] result = open.doFinal(sealed);
        System.out.println("aead.roundTrip="
                + Arrays.equals(clear, result));

        // Try tampering with the tag in the received data.
        byte[] tampered = sealed.clone();
        tampered[tampered.length - 1] ^= 1;

        boolean rejected = false;
        Cipher verify = Cipher.getInstance("ChaCha20-Poly1305");
        verify.init(Cipher.DECRYPT_MODE, key,
                new IvParameterSpec(nonce));
        verify.updateAAD(aad);

        try {
            verify.doFinal(tampered);
        } catch (AEADBadTagException expected) {
            rejected = true;
        }

        System.out.println("aead.tamperRejected=" + rejected);

        // RAW ChaCha20: use a DIFFERENT nonce from AEAD.
        byte[] nonce2 = new byte[12];

        do {
            rng.nextBytes(nonce2);
        } while (Arrays.equals(nonce2, nonce));

        ChaCha20ParameterSpec parameters =
                new ChaCha20ParameterSpec(nonce2, 1);

        Cipher raw = Cipher.getInstance("ChaCha20");
        raw.init(Cipher.ENCRYPT_MODE, key, parameters);
        byte[] rawCiphertext = raw.doFinal(clear);

        Cipher rawDecode = Cipher.getInstance("ChaCha20");
        rawDecode.init(Cipher.DECRYPT_MODE, key, parameters);

        System.out.println("raw.provider="
                + raw.getProvider().getName());
        System.out.println("raw.roundTrip="
                + Arrays.equals(clear,
                        rawDecode.doFinal(rawCiphertext)));

        // Modify raw ciphertext: no tag to report an error.
        byte[] changed = rawCiphertext.clone();
        changed[0] ^= 1;

        Cipher altered = Cipher.getInstance("ChaCha20");
        altered.init(Cipher.DECRYPT_MODE, key, parameters);

        System.out.println("raw.tamperingIsUndetected="
                + !Arrays.equals(clear, altered.doFinal(changed)));
    }
}
~~~

### Compiling and Running

~~~bash
javac ChaCha20ProviderDemo.java
java ChaCha20ProviderDemo
~~~

Java 11 API compatibility can be verified on a newer JDK:

~~~bash
javac --release 11 ChaCha20ProviderDemo.java
java ChaCha20ProviderDemo
~~~

**Verified stdout on OpenJDK 24.0.2 with SunJCE provider:**

~~~text
key.algorithm=ChaCha20
key.bytes=32
aead.provider=SunJCE
aead.tagBytes=16
aead.roundTrip=true
aead.tamperRejected=true
raw.provider=SunJCE
raw.roundTrip=true
raw.tamperingIsUndetected=true
~~~

**Line-by-line explanation:**

1. `key.algorithm=ChaCha20`: correct key generator algorithm name.
2. `key.bytes=32`: the key from **software SunJCE** in the demo has a 32-byte `getEncoded()`; non-exportable HSM keys can return `null`, so do not use this print statement as general production logic.
3. `aead.provider=SunJCE`: the AEAD `Cipher` provider **after `init`** in the test environment. JVMs with different providers may print another name, which does not mean non-standard encryption if the implementation conforms to the spec.
4. `aead.tagBytes=16`: ChaCha20-Poly1305 produces a 128-bit tag, so AEAD ciphertext is 16 bytes longer than plaintext.
5. `aead.roundTrip=true`: with the same key, nonce, and AAD, decryption recovers the original content. **Reusing the nonce to DECRYPT the same ciphertext is normal**; what is forbidden is reusing the nonce to **ENCRYPT a different message under the same key**.
6. `aead.tamperRejected=true`: flipping one bit in the tag causes authentication verification to fail; `AEADBadTagException` is caught properly.
7. `raw.provider=SunJCE` and `raw.roundTrip=true`: raw ChaCha20 with matching nonce/counter between one encryption and decryption restores the plaintext.
8. `raw.tamperingIsUndetected=true`: flipping one bit of raw ciphertext produces different decrypted plaintext with **no tag to signal an error**. This does not mean tampering is acceptable; it proves raw ChaCha20 should not be used alone for data needing integrity.

**Demo scope:** Nonces are randomly generated and omitted from stdout so output stays stable. Real applications must persist **nonce + ciphertext/tag + format/version + key ID** safely to decrypt across restarts; the demo keeps everything in one process. Decrypting the same ciphertext twice in the demo **does not create two new encryptions**, so it does not violate the encryption nonce-uniqueness rule.

## 8. Provider Selection in JCA/JCE

### 8.1. Default: Do Not Pin a Provider Name

~~~java
Cipher cipher = Cipher.getInstance("ChaCha20-Poly1305");

cipher.init(Cipher.ENCRYPT_MODE, key,
        new IvParameterSpec(nonce));

System.out.println(cipher.getProvider().getName());
~~~

This is an **illustrative snippet**. `Cipher.getInstance(transformation)` lets JCA pick a provider with a matching implementation based on **priority order and key compatibility**. Provider configuration can come from the JDK, `java.security`, security policy, or external providers installed by the application.

Oracle documentation advises that **general-purpose applications should not hardcode a provider** without a specific need, because:

- Another JDK/vendor may lack that provider;
- A newer provider might offer hardware acceleration or better specialized configuration;
- HSM/PKCS#11 keys may be non-exportable and work only with a compatible provider;
- Pinning `SunJCE` can hurt portability or prevent using hardware-backed keys;
- Specifying an arbitrary provider name does not make an algorithm "more secure".

**Recommendation:** specify the **correct transformation name**, pass the right key/params, let JCA select the provider, and **log the actual provider after `init`** when diagnostics are needed.

### 8.2. What Is SunJCE?

In common Oracle/OpenJDK builds, `SunJCE` is the JCE provider bundled with the JDK; JDK 11 and modern JDK docs list:

- `Cipher`: `ChaCha20`, `ChaCha20-Poly1305`;
- `KeyGenerator`: `ChaCha20`, 256-bit keys;
- Other JCA/JCE algorithms and ciphers.

Here `SunJCE` **describes one JDK distribution's implementation**, not a mandatory requirement on every Java runtime. A host might use a FIPS provider, PKCS#11, or an enterprise provider.

Do not assume "every provider with Cipher ChaCha20 also has KeyGenerator ChaCha20" or "every provider offering both Ciphers accepts every kind of SecretKey". **Usability depends on service type, algorithm, key representation, parameter support, and policy.**

### 8.3. When Should You Explicitly Select a Provider?

~~~java
Cipher cipher = Cipher.getInstance(
        "ChaCha20-Poly1305", selectedProvider);
~~~

**Illustrative snippet**, where `selectedProvider` is a selected/verified `java.security.Provider`. The overload taking a `Provider` object does not require it to be registered globally, though the provider must implement the algorithm and accept the key/params.

Only pin when there is an **explicit reason**:

- Compliance/FIPS or certification mandates an approved provider;
- The key resides in an HSM/token and execution must occur inside the device's provider;
- Tests/benchmarks need to compare **a specific implementation**;
- Evaluated operational requirements dictate provider/version compatibility.

**FIPS note:** do not assume ChaCha20-Poly1305 is permitted in every FIPS/compliance environment. A provider implementing an algorithm **does not mean** that algorithm or execution path is approved by your organization's standards/certifications. If policy restricts algorithms, choose an option approved by the security team instead of bypassing policy.

### 8.4. Risks of Pinning by Provider Name

~~~java
// Example valid only when a provider named SunJCE is installed.
Cipher pinned = Cipher.getInstance(
        "ChaCha20-Poly1305", "SunJCE");
~~~

This is **not the recommended default style**. If that provider is absent, `NoSuchProviderException` may occur; if the provider exists but does not support the transformation, `NoSuchAlgorithmException` or `NoSuchPaddingException` may be thrown depending on the request.

If the key is not in a format accepted by the pinned provider, `InvalidKeyException` can occur at `init`. A provider's presence at runtime **does not guarantee** compatibility with a specific key.

### 8.5. Listing Providers for Diagnostics

~~~java
for (Provider provider : Security.getProviders()) {
    Provider.Service service =
            provider.getService(
                    "Cipher", "ChaCha20-Poly1305");

    if (service != null) {
        System.out.println(
                provider.getName() + " supports Cipher:"
                        + service.getAlgorithm());
    }
}
~~~

**Illustrative code** inside a method; requires importing `java.security.Provider` and `Security`. There is no fixed stdout because the provider list varies by JDK, vendor, and configuration.

You can also use:

~~~java
Provider[] candidates =
        Security.getProviders("Cipher.ChaCha20-Poly1305");
~~~

This is an **illustrative snippet**. `candidates` can be `null` when no registered provider matches; check before iterating.

**Important:** `getService(...) != null` only shows that a provider registers the service; you must still test `Cipher.init(...)` with **real keys and params** and verify round-trip/authentication. That is how you confirm real provider compatibility in an application.

## 9. Delayed Provider Selection and Key Compatibility

JCA/JCE supports delayed provider selection for certain engines like `Cipher`. This is especially helpful when the application uses HSM-originated keys.

### Scenario Example

~~~text
KMS/HSM returns SecretKey (opaque, getEncoded() == null)
             |
             v
Cipher.getInstance("ChaCha20-Poly1305")
             |
             v
Cipher.init(..., opaqueKey, params)
             |
             +---- Provider A: only accepts software raw keys -> unsuitable
             |
             +---- Provider B: manages keys inside HSM -> potentially suitable
             |
             v
getProvider() after init -> the actually selected provider
~~~

This is a **conceptual model**, not a claim that a specific HSM supports ChaCha20-Poly1305.

**Risk of calling `getProvider()` too early:** The Security Developer's Guide explains that calling `getProvider()` before `Cipher.init(...)` can force early provider selection before the key can be evaluated, making hardware-backed keys incompatible. Therefore:

1. Obtain `Cipher` by transformation, without pinning a provider unless justified.
2. Provide the **`SecretKey`** and **nonce/params** at `init`.
3. Once `init` succeeds, read `cipher.getProvider()` for auditing.
4. Create a new `Cipher` instance if a different context is needed or the provider might vary by key. Do not rely on automatic reselection when reusing an already-initialized object.
5. Do not work around this by exporting private/raw keys to memory if policy forbids it. Check provider/algorithm support or pick an appropriate cryptographic design.

### KeyGenerator and Cipher May Use Different Providers

~~~java
KeyGenerator keygen = KeyGenerator.getInstance("ChaCha20");
SecretKey key = keygen.generateKey();

Cipher cipher = Cipher.getInstance("ChaCha20-Poly1305");
cipher.init(Cipher.ENCRYPT_MODE, key,
        new IvParameterSpec(freshNonce));

System.out.println(keygen.getProvider().getName());
System.out.println(cipher.getProvider().getName());
~~~

**Illustrative code**, requiring `freshNonce` to be declared with 12 bytes. The two provider names **may differ**. Do not assume that because `KeyGenerator` comes from provider X, `Cipher` must also come from provider X.

## 10. Designing a Safe Data Format for Encryption and Decryption

`Cipher.doFinal` does not create a file format with version, key ID, or separate nonce storage. Applications must define a **message format** if they persist ciphertext.

Conceptual diagram:

~~~text
+---------+------------------+----------------+---------------------+
| version | key-id / context | nonce (12 B)   | ciphertext || tag   |
+---------+------------------+----------------+---------------------+
        metadata checked via AAD       encrypted and tagged payload
~~~

A sound production format typically includes:

- **Version:** a version byte/value to support algorithm migrations.
- **Key ID:** a reference to a securely stored key, **never the raw key**.
- **Nonce:** 12 public bytes; decryption needs the same nonce.
- **Ciphertext + tag:** encrypted and authenticated payload.
- **AAD:** binds version/key-id/context to the ciphertext where needed, using one unambiguous encoding and verified consistently on decryption.
- **Length bounds:** reject oversized or malformed inputs prior to allocation.
- **Canonical encoding:** metadata fields have explicit length-encoding rules to avoid string concatenation ambiguity.

### A Reasonable AAD Example

If a record belongs to tenant `tenant-42` and version `v1`:

~~~java
byte[] aad = "v1|tenant-42"
        .getBytes(StandardCharsets.UTF_8);
~~~

This is an **illustrative snippet**. In real designs, do not blindly concatenate with a delimiter if tenant names or key IDs can contain that delimiter. Use fixed-length encoding, canonical protobuf/CBOR rules, or an explicit schema.

**AAD is not encrypted.** Do not place secrets in AAD thinking they are hidden. AAD detects metadata tampering, but does not replace permission checks for viewing a tenant's record.

### Decrypting and Verifying the Tag Before Using Plaintext

~~~java
Cipher open = Cipher.getInstance("ChaCha20-Poly1305");
open.init(Cipher.DECRYPT_MODE, key,
        new IvParameterSpec(nonce));

open.updateAAD(aad);
byte[] plaintext = open.doFinal(ciphertextAndTag);
~~~

This is an illustrative snippet. With untrusted input, **use or expose plaintext only after `doFinal` succeeds authentication**. Never pass unauthenticated plaintext to parsers, loggers, UI, or databases before tag verification.

**Do not replace `AEADBadTagException` with a fallback to "decrypt anyway".** A bad tag is a security/integrity failure, not a minor warning.

## 11. Nonce Reuse Is a Critical Error, Not an Optimization

Invariant: **for each key, the nonces of two distinct encryptions must differ**.

| Scenario | Acceptable? | Why |
| --- | --- | --- |
| Encrypt message A with (key K, nonce N) | Yes, if N is fresh | Single use of pair K, N |
| Decrypt ciphertext of A with (K, N) | **Yes** | Receiver must use the exact key/nonce to verify/decrypt |
| Encrypt a different message B with (K, N) | **No** | Nonce reuse breaks security |
| Encrypt B with (K, N2) different from N | Yes, if uniqueness and policy hold | Fresh key+nonce pair |
| Encrypt B with (K2, N) under a different key K2 | Can be, with proper key separation | Uniqueness applies per key |
| Changing only initial counter with same K, N to encrypt B | Should not be done ad hoc | Risks keystream reuse/overlap; hard to audit |
| Generating N from time or a resettable counter | Unsafe | Can repeat nonces across restarts or processes |
| Generating random 96-bit nonces with SecureRandom | Practical for moderate scale | Non-zero collision probability; system must quantify and bound key lifetime |
| Persisted/distributed unique nonce counter | Can suit large scale | Must avoid duplicates across failover/restart/sharding |

Some providers may reject nonce reuse on the **same `Cipher` object** or specific modes. However, **never rely on a provider to detect nonces already used by another `Cipher` object, another process, or before a restart**. Enforcing uniqueness is the application design's responsibility.

### When the Application Runs Multiple Processes

Independent workers calling `new SecureRandom().nextBytes(nonce)` under a shared key have low collision probability at moderate scale, but it is not a guarantee of "absolute uniqueness". For billions of messages, backup/restore, or failover, use an evaluated and concurrency-tested nonce/epoch allocation scheme. Never put a counter into `String.format("%d", System.currentTimeMillis())` and treat it as a safe 12-byte nonce.

## 12. Cipher Lifecycle and update/doFinal Operations

### 12.1. Cipher Is Not an Object to Share Across Threads

Every `Cipher` holds internal state: mode, key, nonce/counter, processed byte count, AAD, and auth state.

**Do NOT do this:**

~~~java
// Illustrative anti-pattern:
static final Cipher SHARED = Cipher.getInstance(
        "ChaCha20-Poly1305");

// Multiple threads later call init/update/doFinal on SHARED.
~~~

This is **anti-pattern code**, and a static initializer like this would need to handle checked exceptions, so it is not a standalone runnable class. Even with synchronization locks, **each encryption requires a fresh nonce**; a singleton `Cipher` easily leads to state/reinit misuse.

**Instead:** create a fresh `Cipher` per operation or manage each `Cipher` under an explicit isolated lifecycle; handle `SecretKey` per key-management policy, use a thread-safe nonce manager, and bound resources.

### 12.2. Calling updateAAD, update, and doFinal in Order

~~~java
Cipher seal = Cipher.getInstance("ChaCha20-Poly1305");
seal.init(Cipher.ENCRYPT_MODE, key, new IvParameterSpec(nonce));

seal.updateAAD(aad);             // AAD BEFORE payload.
byte[] firstPart = seal.update(part1);
byte[] lastPart = seal.doFinal(part2);
~~~

Illustrative snippet; with some providers, `update` may return an empty array or `null` depending on buffering. Never assume each `update` call outputs the exact number of input bytes provided. For AEAD, the authentication tag is included in the finalized output; handle multi-part results carefully.

### 12.3. Do Not Use CipherInputStream to "Swallow" Tag Errors

The Java 11 Javadoc for `CipherInputStream` warns that it can catch `BadPaddingException`/integrity exceptions and **fail to propagate them** to the caller in some cases. Applications requiring authenticated decryption should therefore use the **Cipher API directly** so tag errors are caught reliably.

For large files, stream with a bounded format and **quarantine unauthenticated plaintext** until `doFinal` succeeds. Do not publish temporary files or stream plaintext to users before tag verification completes.

**This does not mean every large file must fit entirely into RAM**: use an AEAD streaming design suited to your provider and secure storage, enforce size bounds, and handle exceptions/cleanup explicitly.

## 13. Classifying Errors at the Proper Layer

| Symptom | Common error type / cause | What to do |
| --- | --- | --- |
| `Cipher.getInstance("ChaCha20")` fails | `NoSuchAlgorithmException` or `NoSuchPaddingException` (if transformation specifies padding) | Check runtime/provider/transformation |
| `Cipher.getInstance("ChaCha20-Poly1305", "X")` fails | `NoSuchProviderException` or algorithm unsupported | Remove unnecessary pinning or install/configure appropriate provider |
| `KeyGenerator.getInstance("ChaCha20")` not found | `NoSuchAlgorithmException` | Check provider/runtime and supported algorithms |
| Wrong key length | `InvalidKeyException` on `init` | Use a 32-byte key from KMS or `KeyGenerator` |
| AEAD nonce not 12 bytes | `InvalidAlgorithmParameterException` with SunJCE | Pass `IvParameterSpec` with exact 12 bytes |
| Raw ChaCha20 nonce not 12 bytes | `IllegalArgumentException` in `ChaCha20ParameterSpec` | Validate nonce beforehand |
| Passing `ChaCha20ParameterSpec` to AEAD | `InvalidAlgorithmParameterException` with SunJCE | Use `IvParameterSpec` |
| Passing `IvParameterSpec` to raw ChaCha20 | `InvalidAlgorithmParameterException` with SunJCE | Use `ChaCha20ParameterSpec` |
| Calling `doFinal` on uninitialized `Cipher` | `IllegalStateException` | Initialize mode/key/params first |
| Bad ciphertext/tag/AAD on AEAD decryption | `AEADBadTagException` / `BadPaddingException` per provider | Reject data; **never use plaintext** |
| Sharing `Cipher` across threads | State corruption / nondeterministic errors | Keep state isolated per operation |
| Hardcoded provider rejects HSM key | `InvalidKeyException` / unsupported | Pick a provider compatible with the key |
| Non-exportable key | `getEncoded() == null` | Use HSM key handle; do not force export |
| Failing to store nonce with ciphertext | Cannot decrypt/verify tag after restart | Store nonce/version/key-ID in an authenticated format |
| Raw ChaCha20 with modified ciphertext | May throw **no exception** | Use AEAD to verify integrity |
| Nonce reuse with the same key | Severe cryptographic vulnerability | Nonce manager / key rotation; review design before deployment |

**Note on exception messages:** do not assert on exact JDK/provider exception message text as a stable API; rely on **exception types** and controlled test scenarios. Never log full keys, plaintext, sensitive nonce-reuse details, or raw ciphertext tags to "debug".

## 14. Testing Provider Integration and Correctness

Do not merely test that `Cipher.getInstance(...)` returns an object. An implementation must be verified with **valid keys, valid nonces, valid AAD, bad tags, and the target provider**.

### Test Matrix

| Test | Expectation |
| --- | --- |
| `KeyGenerator("ChaCha20")` 256-bit | Key has right size and works with target cipher |
| ChaCha20-Poly1305 round-trip | Plaintext recovered byte-for-byte |
| ChaCha20-Poly1305 modified ciphertext | `AEADBadTagException` |
| ChaCha20-Poly1305 modified tag | `AEADBadTagException` |
| ChaCha20-Poly1305 modified AAD | `AEADBadTagException` |
| ChaCha20-Poly1305 modified nonce | Tag mismatch; decryption rejected |
| ChaCha20-Poly1305 wrong key | Tag mismatch; decryption rejected |
| ChaCha20-Poly1305 empty plaintext | Tag still produced; round-trip passes |
| Raw ChaCha20 round-trip | Decrypted bytes match with matching nonce/counter |
| Raw ChaCha20 modified ciphertext | Plaintext must never be treated as authenticated |
| 16-byte key | Rejected for 256-bit ChaCha20 |
| 11- or 13-byte nonce | Rejected per parameter spec/provider |
| Provider lacking Cipher service | Reports unsupported; no silent fallback to another algorithm |
| Explicit supported provider with invalid key | `init` fails observably |
| Non-exportable HSM key | Does not depend on `getEncoded()`; uses compatible provider |
| Multi-threaded encryption with same key | Nonces differ; no shared `Cipher` state |
| Nonce manager restart/failover | Never reuses old key+nonce pairs |
| Official RFC test vectors | Ciphertext/tag match algorithm expected values rather than self-round-trip only |

### Why Official Test Vectors Matter

A round-trip can **succeed even when a provider has a symmetric bug in both encrypt and decrypt**. When evaluating a crypto implementation or new provider, test **known-answer vectors** from RFC 8439 and boundary cases (nonce, counter, empty plaintext, AAD, tag) rather than relying solely on self-round-trips.

Java 11 tests should run on **both the target JDK and the real production provider/configuration**; do not extrapolate from SunJCE on one machine to assume an HSM/FIPS provider behaves identically.

### Unit Tests vs. Integration Tests

- **Unit tests**: check length/format validators, nonce manager, key-ID encoding, exception handling, and absence of data leaks.
- **Integration tests**: execute `Cipher.init/doFinal` against the real provider with real provisioned test keys; verify outputs and bad-tag rejections.
- **Security tests**: verify no nonce reuse across nodes, no unauthorized key export, no tag bypass, and no out-of-policy provider pinning.
- **Regression tests**: re-run after JDK/provider upgrades; a provider priority change can expose hardware key compatibility issues.

## 15. Practical Choices by Scenario

| Need | Recommendation |
| --- | --- |
| Java 11+ app encrypting small data under a secret key | `ChaCha20-Poly1305` with 256-bit `SecretKey`, unique 12-byte nonce, AAD as needed |
| Need to decrypt again after restart | Manage keys and key-IDs separately; store nonce and ciphertext+tag in a versioned format |
| Inspect which provider is actually used | `cipher.getProvider()` **after `init`** |
| Portability across JVMs | Use `Cipher.getInstance("ChaCha20-Poly1305")` without pinning provider; check runtime support |
| Using HSM keys | Select a key-compatible provider; do not require `getEncoded()` |
| Compliance mandates a specific provider | Pin per approved policy; test in the real environment |
| System only needs TLS/HTTPS | Let JSSE/HTTP client negotiate TLS; do not manually use `Cipher` for TLS records |
| Only need XOR keystream without integrity | Understand raw ChaCha20 limits; new apps usually still pick AEAD |
| Encrypting very large files | Bounded streaming, authenticate before publishing, clean up temp files |
| Multiple services sharing a key | Multi-process nonce allocator and key separation; do not rely solely on clocks |
| App must run on a provider lacking ChaCha20 | Pick a policy/runtime-supported AEAD (e.g., AES-GCM) instead of writing ChaCha20 yourself |

**Do not choose ChaCha20 just because it is "faster than AES"**: performance depends on CPU, provider, platform, dataset, and hardware acceleration. Measure with proper benchmarks; prioritize security policy and compatibility first.

## 16. Common Pitfalls in Code Review

| Misconception | Why dangerous/wrong | How to fix |
| --- | --- | --- |
| "`Cipher.getInstance("ChaCha20")` already includes authentication." | No MAC/tag | Choose `ChaCha20-Poly1305` |
| "`KeyGenerator` also uses the name `ChaCha20-Poly1305`." | Standard KeyGenerator name is `ChaCha20` | Use the right service algorithm name |
| "`SecretKeySpec` generates a strong key." | It only wraps existing bytes | `KeyGenerator`/KMS with sufficient entropy |
| "32 ASCII characters = strong 256-bit key." | Entropy may be low | Never use raw strings/passwords as keys |
| "`getEncoded()` always returns raw key bytes." | HSM/token keys can be opaque | Use handles and compatible providers |
| "`getProvider()` before `init` always reflects the provider used." | Delayed provider selection | Read after `init` |
| "Pinning SunJCE everywhere is safest." | Reduces portability; can break HSM/compliance | Do not pin unless required |
| "AEAD Cipher uses `ChaCha20ParameterSpec`." | SunJCE requires `IvParameterSpec` | Match spec to transformation |
| "Raw ChaCha20 uses `IvParameterSpec`." | Raw needs nonce + counter | `ChaCha20ParameterSpec` |
| "Nonces must be hidden like passwords." | Nonce need not be secret | Store with ciphertext; ensure uniqueness |
| "Every encrypt can reuse the same nonce if plaintext differs." | Causes nonce reuse | Allocate a fresh nonce per encryption |
| "Changing only the counter with the same nonce is enough." | Risks keystream overlap | Unique nonce per message |
| "Poly1305 tag is optional data that can be dropped." | Drops integrity/authenticity | Store and verify tag |
| "Having AAD means AAD is encrypted." | AAD is authenticated only, not encrypted | Never put secrets in AAD |
| "On `AEADBadTagException`, just take the plaintext." | Unauthenticated data | Reject and clean up |
| "Raw ChaCha20 bit flips throw `BadPaddingException`." | Stream cipher has no tag | Use AEAD |
| "`Cipher` is a thread-safe singleton." | Holds mutable state | Separate `Cipher` per operation |
| "Testing round-trip is enough to validate a provider." | Misses standard conformance bugs | Test vectors + negative cases |
| "`CipherInputStream` always propagates tag errors." | Javadoc warns it may swallow integrity exceptions | Use `Cipher` directly / authenticated streaming design |
| "One key can encrypt unlimited messages with random nonces with zero collision risk." | Collision probability rises with usage count | Caps / key rotation / nonce manager |
| "Any provider named SunJCE is compliant everywhere." | Compliance depends on module/mode/certification | Verify actual policy and provider certification |

## 17. Secure Implementation Checklist

- [ ] Choose **ChaCha20-Poly1305** if the application needs both secrecy and integrity.
- [ ] Use standard transformation `"ChaCha20-Poly1305"` and `KeyGenerator("ChaCha20")`.
- [ ] Source 256-bit keys from a trusted CSPRNG or KMS/HSM; never directly from passwords/strings.
- [ ] Every encryption under a key has a **unique** 12-byte nonce, even across multiple processes.
- [ ] Use `IvParameterSpec` for AEAD, calling `updateAAD` before payload if AAD exists.
- [ ] Use `ChaCha20ParameterSpec` for raw ChaCha20 and understand it has **no authentication tag**.
- [ ] Store nonce, key-ID, version, and ciphertext + tag in a consistent format.
- [ ] Expose plaintext only when AEAD decrypt `doFinal` has verified the tag successfully.
- [ ] Never log raw keys/plaintext/tags or disable error handling on tag mismatch.
- [ ] Do not pin a provider without justification; inspect provider after `init`.
- [ ] If pinning a provider, test with actual key types (software/PKCS#11/HSM), key policies, and compliance rules.
- [ ] Never call `getEncoded()` on an opaque key and treat `null` as an encryption failure.
- [ ] Never share one `Cipher` state across threads.
- [ ] Enforce data size, time, and resource limits for streaming/files.
- [ ] Test standard test vectors and negative cases: wrong key, wrong AAD, tampered ciphertext/tag.
- [ ] Run regression tests when upgrading JDK/providers and audit nonce/key lifecycles.
- [ ] Code targeting Java 11 uses only Java 11 APIs and still-applicable practices.

## 18. Knowledge Self-Check

**Question 1.** How does `Cipher.getInstance("ChaCha20")` differ from `Cipher.getInstance("ChaCha20-Poly1305")`?

**Answer:** The former is a **stream cipher that does not authenticate data**; the latter is **AEAD** with a tag to detect tampering and support for AAD.

**Question 2.** Is generating a key for ChaCha20-Poly1305 via `KeyGenerator.getInstance("ChaCha20-Poly1305")` correct?

**No.** The standard algorithm name for `KeyGenerator` in SunJCE is **`"ChaCha20"`**, and the 256-bit key works for both Cipher transformations.

**Question 3.** How long is a ChaCha20 nonce in Java 11, and how does raw mode pass the counter?

**12 bytes**. Raw ChaCha20 uses `new ChaCha20ParameterSpec(nonce, initialCounter)`, with a 32-bit counter.

**Question 4.** For AEAD, do you use `ChaCha20ParameterSpec` to initialize instead of `IvParameterSpec`?

**Not in SunJCE.** ChaCha20-Poly1305 uses `IvParameterSpec` with a 12-byte nonce; the counter is managed internally.

**Question 5.** Why shouldn't `"SunJCE"` be hardcoded everywhere?

**Because** of other runtimes/providers, HSM opaque keys, compliance, hardware acceleration, and delayed selection. Let JCA select the provider unless forced by a requirement.

**Question 6.** When should you inspect which provider actually handles the Cipher?

**After `Cipher.init(...)`** using `cipher.getProvider().getName()`, especially with opaque keys and delayed provider selection.

**Question 7.** Are encrypting A and decrypting A with the same key + nonce considered forbidden nonce reuse?

**No.** Decryption must use the same key and nonce. What is dangerous is **encrypting two different messages** with the same key+nonce pair.

**Question 8.** If one bit of the AEAD tag is flipped, should the receiver parse the plaintext?

**No.** `AEADBadTagException` indicates unauthenticated data; reject the entire message and do not release plaintext.

**Question 9.** Does `SecretKeySpec` create a key with good entropy?

**No.** It only wraps existing raw bytes into an object. Key quality depends on the byte source and key management.

**Question 10.** Can `CipherInputStream` be used by default to decrypt large AEAD files and reliably receive tag errors?

**No.** Its Javadoc warns it may not propagate integrity failures. Decryption designs should use the Cipher API directly and never publish plaintext until tag verification finishes.

## 19. Official References — Java 11 and Modern JDKs

- [Oracle JDK 11 Release Notes — JEP 329: ChaCha20 and Poly1305](https://www.oracle.com/java/technologies/javase/11-relnote-issues.html): confirms `ChaCha20` and `ChaCha20-Poly1305` are available since JDK 11.
- [Java SE 11 — `Cipher`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/crypto/Cipher.html): `getInstance`, `init`, `updateAAD`, `doFinal`, key/nonce uniqueness, and exceptions.
- [Java SE 11 — `KeyGenerator`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/crypto/KeyGenerator.html): `SecretKey` generation and provider selection.
- [Java SE 11 — `SecretKey`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/crypto/SecretKey.html): secret key interface.
- [Java SE 11 — `SecretKeySpec`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/crypto/spec/SecretKeySpec.html): wrapping raw key material.
- [Java SE 11 — `ChaCha20ParameterSpec`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/crypto/spec/ChaCha20ParameterSpec.html): 12-byte nonce and 32-bit initial counter for ChaCha20.
- [Java SE 11 — `IvParameterSpec`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/crypto/spec/IvParameterSpec.html): nonce for SunJCE's ChaCha20-Poly1305.
- [Java SE 11 — `Provider`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/security/Provider.html) and [`Security`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/security/Security.html): listing and selecting providers/services.
- [Oracle JDK 11 — Providers Documentation](https://docs.oracle.com/en/java/javase/11/security/oracle-providers.html): SunJCE support for ChaCha20/ChaCha20-Poly1305, algorithm names, and parameter details.
- [Oracle JDK 26 — Providers Documentation](https://docs.oracle.com/en/java/javase/26/security/oracle-providers.html): confirms Cipher transformations remain supported; recommends **not pinning providers** for general applications.
- [Oracle Java 11 — CipherInputStream](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/crypto/CipherInputStream.html): warning regarding authenticated decryption.
- [Java SE 11 — Standard Algorithm Names](https://docs.oracle.com/en/java/javase/11/docs/specs/security/standard-names.html): key generator and transformation names.
- [RFC 8439 — ChaCha20 and Poly1305 for IETF Protocols](https://www.rfc-editor.org/rfc/rfc8439): algorithms, nonce/tag formats, and official test vectors.

**Remember:** `Cipher` is the cryptographic operation API; `SecretKey` holds/represents the secret key; `Provider` determines the implementation. In Java 11+, use **`KeyGenerator("ChaCha20")`** for 256-bit keys; prefer **`Cipher.getInstance("ChaCha20-Poly1305")`** to protect both confidentiality and integrity; use **`IvParameterSpec`** for AEAD and **`ChaCha20ParameterSpec`** for raw ChaCha20. **Never reuse a nonce when encrypting with the same key**, and **never force SunJCE** without an evaluated security/hardware/compliance reason.
