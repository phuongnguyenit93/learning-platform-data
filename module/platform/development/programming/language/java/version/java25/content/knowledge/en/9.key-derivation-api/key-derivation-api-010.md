# Testing with Standard Vectors and Verifying Interoperability Across Components

> **Chapter:** Key Derivation API
>
> **Version:** Java 25 — **JEP 510: Key Derivation Function API** is an official API; preview does not need to be enabled. This lab uses HKDF-SHA256 per RFC 5869, verifies PRK and OKM against standard vectors, cross-checks outputs against an independent component, and uses the derived key at the encryption layer.

## 1. The Problem: Two Components Must Derive the Exact Same Key

A system has two components that need to use the exact same session key:

- **Producer** receives a shared secret from an authenticated key agreement process, along with salt and protocol context information.
- **Consumer** receives the same inputs per the protocol contract and independently derives the key to decrypt data.

If both sides merely agree on "using HKDF-SHA256" yet differ by a single byte of IKM, salt, info, concatenation order, or output length, the derived keys will differ completely. Both pieces of code may run without errors yet fail to exchange data.

Therefore, KDF testing requires two layers of evidence:

1. **Algorithmic correctness:** output matches independent standard vectors, such as RFC 5869 Appendix A.
2. **Interoperability contract:** components agree on input bytes, algorithm, length, and key usage; at least one end-to-end test proves data created by one side can be verified or decrypted by the other.

### Learning Outcomes

After this lesson, you can:

- Use Java 25's `javax.crypto.KDF` and `HKDFParameterSpec`.
- Distinguish `Extract`, `Expand`, and `Extract-then-Expand`.
- Verify PRK and OKM against standard HKDF-SHA256 vectors.
- Compare Java outputs with OpenSSL 3 or another independent implementation.
- Use `deriveKey` to obtain a `SecretKey`; use `deriveData` in vector tests when raw byte comparison is needed.
- Design a consistent IKM/salt/info/L contract across producer, consumer, and external systems.
- Identify encoding mismatches, provider issues, key length errors, domain separation issues, and common security mistakes.

## 2. Java 25 KDF API and Scope of Use

JEP 510 makes the KDF API an official feature in Java 25. The API provides a unified interface for deriving keys from **input keying material (IKM)** and algorithm-dependent parameters. On Oracle JDK 25, SunJCE supplies the standard HKDF variants:

| Algorithm Name | HMAC Hash | HashLen Length |
| --- | --- | ---: |
| `HKDF-SHA256` | HMAC-SHA-256 | 32 bytes |
| `HKDF-SHA384` | HMAC-SHA-384 | 48 bytes |
| `HKDF-SHA512` | HMAC-SHA-512 | 64 bytes |

These names are defined by Java Security Standard Algorithm Names; HKDF conforms to RFC 5869. Other providers may support additional algorithms or have their own support scope. Check the actual JDK distribution and provider in the deployment environment.

### Two Output APIs

| API | Result | When to Use |
| --- | --- | --- |
| `deriveKey(String alg, AlgorithmParameterSpec spec)` | A `SecretKey` carrying the target algorithm name, e.g., `AES` | Application code intends to use the key with `Cipher`, `Mac`, or an API accepting `SecretKey`. |
| `deriveData(AlgorithmParameterSpec spec)` | Raw byte array of keying material | Standard vector testing, cross-checking with another implementation, or when the protocol genuinely requires raw bytes. |

In production, prefer `deriveKey` to retain keys as `SecretKey` and avoid extracting raw bytes unnecessarily. `deriveData` may throw `UnsupportedOperationException` if the provider keeps outputs non-exportable.

### Distinguishing Two Parameter Types

- `HKDFParameterSpec` is an `AlgorithmParameterSpec` describing **a specific derivation operation**: IKM, salt, info, mode, and length.
- `KDFParameters` is an optional initialization parameter passed to some `KDF.getInstance(...)` overloads; it does not replace `HKDFParameterSpec` in `deriveKey`/`deriveData` calls.

`KDFParameters` is not needed for the basic HKDF examples in this lesson.

## 3. Understanding Extract, Expand, and Extract-then-Expand

HKDF consists of two stages:

~~~text
                    Extract
          salt + IKM  ---------->  PRK
                                      |
                                      | info + L
                                      v
                                   Expand
                                      |
                                      v
                                     OKM
~~~

| Component | Meaning | Interoperability Rule |
| --- | --- | --- |
| **IKM** | Input keying material, usually a shared secret from key agreement or material with adequate entropy | Both sides must use identical bytes and concatenation order. |
| **salt** | Input that need not be secret; makes extraction and key usages more independent | If omitted, RFC 5869 specifies a default zero string of length HashLen. Protocol should clearly state whether salt is used. |
| **PRK** | Pseudorandom key produced by Extract, of length HashLen | Do not use directly as a key for arbitrary purposes; typically fed into Expand. |
| **info** | Data binding output to a specific application/context | Use domain separation; both sides must agree on exact bytes. |
| **L** | OKM length, measured in **bytes** | Must match on both sides and fit the target algorithm. |
| **OKM** | Output keying material from Expand | Can be used as a key once target algorithm and length are confirmed. |

### Choosing Mode by Purpose

| Mode | Java API | Result |
| --- | --- | --- |
| Extract | `HKDFParameterSpec.ofExtract().addIKM(...).addSalt(...).extractOnly()` | PRK |
| Expand | `HKDFParameterSpec.expandOnly(prk, info, length)` | OKM from an existing PRK |
| Extract-then-Expand | `HKDFParameterSpec.ofExtract().addIKM(...).addSalt(...).thenExpand(info, length)` | Complete OKM |

In most new workflows, use **Extract-then-Expand**. Split the two stages when the protocol requires storing/passing PRK or processing components at different times. Do not split stages manually just to make code look more detailed.

With HKDF, the output length limit is:

\[
L \leq 255 \times \mathrm{HashLen}
\]

For example, HKDF-SHA256 has HashLen = 32 bytes, so the theoretical limit for OKM is 8,160 bytes. Real systems typically derive only the length needed for AES keys or material specified by the protocol; never treat the maximum limit as a recommendation.

## 4. Java 25 API Structure

Key types:

| Type | Role |
| --- | --- |
| `javax.crypto.KDF` | Select algorithm and perform derivation. |
| `javax.crypto.spec.HKDFParameterSpec` | Declare HKDF parameters. |
| `HKDFParameterSpec.Builder` | Append IKM/salt parts and pick `extractOnly()` or `thenExpand(...)`. |
| `SecretKey` | Represent output key or provider-managed keying material. |
| `AlgorithmParameterSpec` | General parameter type accepted by derive methods. |

Minimal example:

~~~java
import java.security.spec.AlgorithmParameterSpec;
import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.HKDFParameterSpec;

KDF hkdf = KDF.getInstance("HKDF-SHA256");

AlgorithmParameterSpec params = HKDFParameterSpec.ofExtract()
        .addIKM(ikm)
        .addSalt(salt)
        .thenExpand(info, 32);

SecretKey aesKey = hkdf.deriveKey("AES", params);
~~~

`32` in the example above is 32 **bytes**, matching an AES-256 key. The name `AES` specifies the returned `SecretKey` type; the actual length is still determined by `HKDFParameterSpec`. Choosing a length incompatible with sizes accepted by the target algorithm can cause key-usage operations to fail.

### Builder Can Accept Multiple Parts of IKM and Salt

Java 25 allows calling `addIKM(...)` and `addSalt(...)` multiple times, with `byte[]` or `SecretKey`. Parts are incorporated in call order. This is useful when:

- IKM is assembled from a label, nonce, or multiple parts defined in the protocol.
- Part of the keying material resides in a non-exportable `SecretKey` from an HSM/token.
- The application wants to keep key material inside the provider instead of calling `getEncoded()` to extract bytes.

The builder is not thread-safe; create a separate builder per derivation.

## 5. RFC 5869 Standard Vector — Test Case 1 (SHA-256)

RFC 5869 Appendix A.1 provides an independent vector to test HKDF-SHA256.

**Inputs**

| Field | Hex Value | Length |
| --- | --- | ---: |
| Hash | SHA-256 | — |
| IKM | `0b` repeated 22 times | 22 bytes |
| Salt | `000102030405060708090a0b0c` | 13 bytes |
| Info | `f0f1f2f3f4f5f6f7f8f9` | 10 bytes |
| L | `42` | 42 bytes |

**Expected Outputs**

PRK — Extract result (32 bytes):

~~~text
077709362c2e32df0ddc3f0dc47bba63
90b6c73bb50f9c3122ec844ad7c2b3e5
~~~

OKM — Expand result (42 bytes):

~~~text
3cb25f25faacd57a90434f64d0362f2a
2d2d0a90cf1a5a4c5db02d56ecc4c5bf
34007208d5b887185865
~~~

This test verifies:

1. IKM/salt/info inputs were converted into the exact bytes.
2. The Extract stage produces the exact PRK.
3. The Expand stage produces the exact 42 bytes of OKM.
4. The Java implementation is compatible with the independent vector in the RFC.

Never use output produced by the implementation under test as the expected value. Expected values must come from a standard specification/vector or an independently verified implementation.

## 6. Writing Java 25 Tests for PRK and OKM

The following example uses JUnit 5. This is a **public test vector**, not a production secret.

~~~java
// File: HkdfRfc5869Test.java
package com.example.crypto;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import java.util.HexFormat;
import javax.crypto.KDF;
import javax.crypto.spec.HKDFParameterSpec;
import org.junit.jupiter.api.Test;

class HkdfRfc5869Test {

    private static final HexFormat HEX = HexFormat.of();

    @Test
    void matchesRfc5869Sha256TestCase1() throws Exception {
        byte[] ikm = HEX.parseHex("0b".repeat(22));
        byte[] salt = HEX.parseHex("000102030405060708090a0b0c");
        byte[] info = HEX.parseHex("f0f1f2f3f4f5f6f7f8f9");

        byte[] expectedPrk = HEX.parseHex(
                "077709362c2e32df0ddc3f0dc47bba63" +
                "90b6c73bb50f9c3122ec844ad7c2b3e5");

        byte[] expectedOkm = HEX.parseHex(
                "3cb25f25faacd57a90434f64d0362f2a" +
                "2d2d0a90cf1a5a4c5db02d56ecc4c5bf" +
                "34007208d5b887185865");

        // Test Extract separately to cross-check PRK.
        KDF extractKdf = KDF.getInstance("HKDF-SHA256");
        byte[] actualPrk = extractKdf.deriveData(
                HKDFParameterSpec.ofExtract()
                        .addIKM(ikm)
                        .addSalt(salt)
                        .extractOnly());

        assertArrayEquals(expectedPrk, actualPrk);

        // Test Extract-then-Expand to cross-check OKM.
        KDF expandKdf = KDF.getInstance("HKDF-SHA256");
        byte[] actualOkm = expandKdf.deriveData(
                HKDFParameterSpec.ofExtract()
                        .addIKM(ikm)
                        .addSalt(salt)
                        .thenExpand(info, 42));

        assertArrayEquals(expectedOkm, actualOkm);

        // Query provider only after derive.
        assertNotNull(extractKdf.getProviderName());
        assertNotNull(expandKdf.getProviderName());
    }
}
~~~

### Why Test Both Extract and Extract-then-Expand?

- Testing `extractOnly()` isolates bugs in IKM/salt or the Extract step.
- Testing `thenExpand()` confirms the common application path produces the right OKM.
- If PRK matches yet OKM fails, inspect `info`, `L`, mode, and the Expand step.
- If PRK fails, inspect input bytes, IKM/salt part order, digest, and provider.

`KDF` is not guaranteed thread-safe unless an implementation states otherwise. The test above uses separate instances for each derivation; never share one instance across concurrent tests/threads.

## 7. Testing Additional Empty Salt/Info Vector

RFC 5869 Appendix A.3 tests the case where salt and info have length 0. This case helps catch differences between:

- Omitting salt versus supplying an empty salt.
- Omitting info versus supplying an empty info.
- Encoding an empty string as 0 bytes versus mistakenly encoding two `0x22` quote characters.

With Java 25:

~~~java
byte[] ikm = HexFormat.of().parseHex("0b".repeat(22));
byte[] empty = new byte[0];

byte[] okm = KDF.getInstance("HKDF-SHA256").deriveData(
        HKDFParameterSpec.ofExtract()
                .addIKM(ikm)
                .addSalt(empty)
                .thenExpand(empty, 42));
~~~

Expected OKM for Test Case 3:

~~~text
8da4e775a563c18f715f802a063c5a31
b8a11f5c5ee1879ec3454e5f3c738d2d
9d201395faa4b61a96c8
~~~

Java 25 Javadoc specifies that empty byte arrays are ignored when adding IKM/salt; an empty `info` corresponds to an empty byte sequence. Use `byte[0]` to make this test case explicit.

## 8. Verifying Interoperability with OpenSSL 3

RFC vectors are Java-independent. You can run the exact same inputs using OpenSSL 3 to confirm two independent implementations produce identical results.

~~~bash
openssl version

openssl kdf -keylen 42 \
  -kdfopt digest:SHA256 \
  -kdfopt hexkey:0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b \
  -kdfopt hexsalt:000102030405060708090a0b0c \
  -kdfopt hexinfo:f0f1f2f3f4f5f6f7f8f9 \
  HKDF
~~~

OpenSSL CLI prints output as hex text by default unless `-binary` is specified. The output must match the exact 42-byte OKM in Section 5:

~~~text
3cb25f25faacd57a90434f64d0362f2a2d2d0a90cf1a5a4c5db02d56ecc4c5bf34007208d5b887185865
~~~

This is an interoperability check at the **algorithm and encoding level**. It proves Java and OpenSSL interpret an IKM/salt/info/L tuple identically per RFC 5869. In real systems, repeat with real protocol parameters in a test environment, never passing production keys on command lines or into shell history.

### Comparison Table When Two Sides Differ

| Item | Java 25 | OpenSSL 3 | Must Match |
| --- | --- | --- | --- |
| KDF | `HKDF-SHA256` | `HKDF` with `digest:SHA256` | Same HMAC-SHA-256 |
| IKM | `addIKM(byte[])` | `hexkey:` | Same bytes, same concatenation order |
| Salt | `addSalt(byte[])` | `hexsalt:` | Same bytes; clearly define missing/empty handling |
| Info | `thenExpand(info, L)` | `hexinfo:` | Same bytes and same domain label |
| Mode | `thenExpand` | Default `EXTRACT_AND_EXPAND` | Same Extract then Expand |
| Length | `L` in `thenExpand` | `-keylen L` | Same byte count, not hex character count |
| Output | `deriveData` | hex text or `-binary` | Compare raw bytes, not differently formatted strings |

If input bytes already match yet results still differ, check implementation/provider, library versions, and KDF mode. Never "fix" it by tweaking salt or info arbitrarily until both sides match; find the root cause of the discrepancy.

## 9. Verifying deriveKey and Key-Consuming Components

Vector tests often need raw bytes for comparison. In real applications, obtain `SecretKey` directly:

~~~java
import java.nio.charset.StandardCharsets;
import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.HKDFParameterSpec;

static SecretKey deriveAesKey(
        byte[] sharedSecret,
        byte[] salt,
        String direction) throws Exception {

    byte[] info = (
            "com.example.checkout/v1/aes-256-gcm/" + direction)
            .getBytes(StandardCharsets.UTF_8);

    return KDF.getInstance("HKDF-SHA256").deriveKey(
            "AES",
            HKDFParameterSpec.ofExtract()
                    .addIKM(sharedSecret)
                    .addSalt(salt)
                    .thenExpand(info, 32));
}
~~~

Producer and consumer must agree on:

- Same shared secret from key agreement or protected key source.
- Same salt bytes.
- Same `info`, including protocol version, purpose, and direction.
- Same HKDF hash and output length.
- Same key-consuming algorithm, e.g., AES-256-GCM.

For example, both sides can use `direction = "client-to-server"` to derive a key for one direction; the reverse direction uses a different label. This provides **domain separation**: same IKM/salt with different purposes produce different keys.

### Testing at the Cipher Layer

An integration test can:

1. Component A calls `deriveAesKey(...)` and encrypts plaintext with AES-GCM.
2. Component B invokes the same derivation contract independently and gets the corresponding `SecretKey`.
3. B decrypts ciphertext using the same nonce and AAD per protocol.
4. Verify recovered plaintext matches the original data identically.

~~~java
// Illustrative code for producer/consumer testing.
SecretKey producerKey = deriveAesKey(sharedSecret, salt, "client-to-server");
SecretKey consumerKey = deriveAesKey(sharedSecret, salt, "client-to-server");

byte[] nonce = new byte[12]; // Each encryption must use a unique nonce with that key.
new java.security.SecureRandom().nextBytes(nonce);

var encryption = javax.crypto.Cipher.getInstance("AES/GCM/NoPadding");
encryption.init(
        javax.crypto.Cipher.ENCRYPT_MODE,
        producerKey,
        new javax.crypto.spec.GCMParameterSpec(128, nonce));
byte[] ciphertext = encryption.doFinal(plaintext);

var decryption = javax.crypto.Cipher.getInstance("AES/GCM/NoPadding");
decryption.init(
        javax.crypto.Cipher.DECRYPT_MODE,
        consumerKey,
        new javax.crypto.spec.GCMParameterSpec(128, nonce));
byte[] recovered = decryption.doFinal(ciphertext);

if (!java.util.Arrays.equals(plaintext, recovered)) {
    throw new AssertionError("Producer/consumer interoperability failed");
}
~~~

This is a test skeleton; wrap it in a method and supply `sharedSecret`, `salt`, and `plaintext` from a test fixture. In real protocols, nonces must be unique per AES-GCM key; if AAD is used, both sides must supply identical AAD bytes. KDF does not generate nonces, does not exchange shared secrets itself, and does not replace protocol authentication.

## 10. Using Non-Exportable SecretKeys and Provider Selection

A notable benefit of the Java 25 API is that `HKDFParameterSpec.Builder` has overloads accepting `SecretKey`:

~~~java
var params = HKDFParameterSpec.ofExtract()
        .addIKM(protocolLabel)
        .addIKM(nonExtractableSharedSecret)
        .addSalt(salt)
        .thenExpand(info, 32);

SecretKey aesKey = KDF.getInstance("HKDF-SHA256")
        .deriveKey("AES", params);
~~~

`nonExtractableSharedSecret` may come from an HSM/token. The builder lets you combine multiple IKM parts without forcing the application to call `getEncoded()` on each `SecretKey`. However, **the chosen provider must support that type of keying material and device**.

### Delayed Provider Selection

When calling `KDF.getInstance("HKDF-SHA256")` without specifying a provider, Java can defer selecting the provider until the first `deriveKey`/`deriveData` call. The goal is picking a provider that actually supports the algorithm, parameters, and supplied key material.

- General-purpose applications should prefer `KDF.getInstance("HKDF-SHA256")`, avoiding hard-coding `"SunJCE"` unless there is an explicit deployment requirement.
- Calling `getProviderName()` or `getParameters()` **before** the derive call can force early provider selection; that provider might fail to handle HSM key material in the subsequent step.
- If a specific provider policy is required (e.g., FIPS environment), configure and verify the provider per system compliance requirements; a provider name alone does not prove the system holds certification.
- Oracle JDK 25 notes that SunJCE supports `HKDF-SHA256`, `HKDF-SHA384`, and `HKDF-SHA512`. Other JDK distributions/providers must be verified via integration tests in the exact deployment environment.

After the first derive completes, you can record the selected provider for inventory and diagnostics:

~~~java
KDF kdf = KDF.getInstance("HKDF-SHA256");
byte[] output = kdf.deriveData(spec);
String providerName = kdf.getProviderName();
~~~

`KDF` and `HKDFParameterSpec.Builder` are not guaranteed thread-safe. Never share a single instance/builder across concurrent derive calls unless the provider explicitly publishes thread-safety guarantees; create objects per operation or synchronize properly.

## 11. Designing an Interoperability Contract for Multiple Components

A KDF specification needs enough detail so two independent implementation teams produce identical outputs:

| Contract Field | Example | Notes |
| --- | --- | --- |
| KDF | `HKDF-SHA256` | State exact name/hash, not just "HKDF". |
| IKM source | Shared secret from an authenticated key agreement | Never pass secrets through logs or plaintext configs. |
| IKM composition | `componentA \|\| componentB` in specified order | Specify order and boundary framing; avoid ambiguous concatenation. |
| Salt | 32 bytes from protocol handshake | Specify source, size, and whether repeatable or fresh per protocol. |
| Info | UTF-8 of `example/protocol/v1/client-to-server/aes-256-gcm` | Specify encoding and exact spelling; include version and purpose. |
| Output length | 32 bytes | Never confuse bits, bytes, or hex character counts. |
| Output use | AES-256 | Matching algorithm and mode at the consumption layer. |
| Test vector | RFC 5869 A.1 + protocol-specific vector | Shared fixture used by CI across all components. |

### Byte Encoding Is a Common Source of Bugs

If `info` is a string, both sides must agree on:

- Charset (e.g., UTF-8).
- Unicode normalization if the protocol permits Unicode characters.
- Field separation scheme (length-prefixing, structured encoding, or standardized format).
- Casing and label versioning.

Never directly concatenate arbitrary strings like `"ab" + "c"` and `"a" + "bc"` without boundary delimiters, since both yield identical bytes `abc`. For critical protocols, define the `info` structure using an unambiguous binary/canonical format.

### Domain Separation

Never reuse the exact same IKM/salt/info tuple for different purposes. For example:

| Purpose | Illustrative `info` |
| --- | --- |
| Client → server encryption | `checkout/v1/client-to-server/aes-256-gcm` |
| Server → client encryption | `checkout/v1/server-to-client/aes-256-gcm` |
| Dedicated MAC key | `checkout/v1/client-to-server/hmac-sha256` |

These labels are examples; if a protocol already defines labels, adhere strictly to the protocol standard. Never change a label inside an active version, as doing so makes the two parties derive different keys.

## 12. Common Errors and How to Diagnose Them

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `NoSuchAlgorithmException` at `getInstance` | Provider/JDK lacks KDF name support | Check JDK distribution, provider list, and `HKDF-SHA256/384/512` names. |
| `InvalidAlgorithmParameterException` | Invalid `info`, PRK, length, or parameter combination | Check mode, PRK length, and `L <= 255 * HashLen`. |
| Java and OpenSSL produce different outputs | Differing IKM/salt/info bytes, digest/mode/L | Re-run with the exact RFC vector; compare each input in hex. |
| PRK matches yet OKM differs | Differing `info`, length, or Expand implementation | Check `info`, `L` in bytes, and test Expand separately. |
| Result changes across requests | Unintended different IKM/salt or mixing test fixtures with runtime data | Log non-sensitive metadata: algorithm, version, lengths, provider; never log key bytes. |
| `deriveData` throws `UnsupportedOperationException` | Provider keeps key material non-exportable | Use `deriveKey` and pass `SecretKey` directly to consumer if API supports it. |
| Provider selected yet cannot use HSM key | Provider locked before key material was supplied | Avoid calling `getProviderName()`/`getParameters()` before derive; verify provider supports the key object. |
| Producer/consumer derive same key yet AES-GCM fails | Nonce, AAD, ciphertext framing, or tag handling mismatch | Test AEAD layer independently after KDF vectors pass. |
| Wrong output when IKM has multiple parts | Differing `addIKM`/`addSalt` order or encoding mismatch | Standardize order, length, and byte representation in protocol contract. |
| Tests pass on dev laptop yet fail in production | Different JDK/provider/FIPS policy or HSM | Run the exact same vectors in the production image/runtime and check the actual provider. |

## 13. Security Boundary: HKDF Is Not Password Hashing

HKDF is an HMAC-based KDF suited to **extracting/expanding keying material with adequate entropy**, such as a shared secret from key agreement or a securely managed root key. HKDF does not turn a weak password into a strong secret.

Never use `HKDF-SHA256` to store user passwords. Password hashing requires dedicated algorithms with unique salts and computational/memory costs designed to resist password guessing. Choose a password-hashing solution per system security policy; do not confuse "KDF" in general with "password-based KDF."

Principles to uphold:

- **Never hard-code production IKM** in source code, shared test fixtures, or repositories.
- **Never log IKM, PRK, OKM, `SecretKey.getEncoded()`, or passwords.**
- Salt usually need not be secret; yet it must be generated/chosen per protocol requirements and never used in place of IKM.
- `info` need not be secret yet is critical to binding keys to purposes.
- Never reuse AES-GCM nonces with the same key.
- Never roll custom HKDF or chain HMAC manually via `Mac` in production code when standard APIs/providers support it.
- If FIPS/compliance is required, verify approved algorithms, providers, modules, versions, and configurations in the real environment.

## 14. Practice Exercises

### Exercise A — Testing RFC 5869 Test Case 1

Write a JUnit test for the 22-byte `0b` IKM, salt, and info exactly as in Section 5. Verify both PRK from `extractOnly()` and OKM from `thenExpand(...)`.

**Pass criteria:** byte arrays must match expected values exactly, not merely matching length or prefix.

### Exercise B — Testing Empty Vectors

Run RFC 5869 Test Case 3 with empty salt and info.

**Pass criteria:** explain the difference between an empty byte array and the hex string `"00"`; output matches the standard vector.

### Exercise C — Cross-Checking with OpenSSL

Run the OpenSSL 3 command in Section 8 with the exact same inputs.

**Pass criteria:** 42-byte output matches Java and the RFC. Record JDK version, provider, OpenSSL version, and output representation.

### Exercise D — Two Components Sharing a Contract

Create `KeyProducer` and `KeyConsumer`, each calling its own derive function while following the same protocol contract. Producer encrypts a test payload; consumer independently derives the key and decrypts.

**Pass criteria:** ciphertext decrypts successfully only when algorithm, IKM, salt, info, output length, nonce, and AAD match.

### Exercise E — Separating Keys by Purpose

Derive two keys from the same IKM and salt using different `info`: one key for AES-GCM, and another key for a separate protocol purpose.

**Pass criteria:** prove outputs differ, explain domain separation, and avoid reusing the same key across multiple purposes.

## 15. Acceptance Checklist

- [ ] Use JDK 25+ and the final KDF API; do not enable `--enable-preview`.
- [ ] Choose the right standard algorithm name (`HKDF-SHA256`, `HKDF-SHA384`, or `HKDF-SHA512`).
- [ ] Run independent RFC test vectors for both PRK and OKM.
- [ ] Test edge-case vectors when the protocol permits empty salt/info.
- [ ] Cross-check at least one vector against another implementation (e.g., OpenSSL 3).
- [ ] Agree precisely on byte encoding, IKM/salt concatenation order, `info`, mode, and `L`.
- [ ] Use `deriveKey` for production when consumers take `SecretKey`; restrict raw `deriveData` bytes to tests/protocols requiring them.
- [ ] Avoid `getEncoded()` for keys that need not be exported; verify provider/HSM.
- [ ] Do not share `KDF`/builder concurrently unless the implementation guarantees thread safety.
- [ ] Use domain separation and labels with version/purpose.
- [ ] Never use HKDF to hash passwords; never log key material.
- [ ] Have producer-to-consumer integration tests, including nonce/AAD if using AEAD.
- [ ] Run vector tests on the exact deployment JDK vendor/provider/runtime.

## 16. Official References

1. [JEP 510 — Key Derivation Function API](https://openjdk.org/jeps/510): official KDF API in Java 25.
2. [Java SE 25 — javax.crypto.KDF](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KDF.html): `getInstance`, `deriveKey`, `deriveData`, delayed provider selection, and thread safety notes.
3. [Java SE 25 — HKDFParameterSpec](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.html): Extract, Expand, Extract-then-Expand, and output limits.
4. [Java SE 25 — HKDFParameterSpec.Builder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.Builder.html): appending multiple IKM/salt parts via bytes or `SecretKey`.
5. [Java SE 25 — Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/25/docs/specs/security/standard-names.html): `HKDF-SHA256`, `HKDF-SHA384`, `HKDF-SHA512` names.
6. [Oracle JDK 25 — JDK Providers Documentation](https://docs.oracle.com/en/java/javase/25/security/oracle-providers.html): SunJCE algorithm list, including HKDF variants.
7. [RFC 5869 — HMAC-based Extract-and-Expand Key Derivation Function](https://www.rfc-editor.org/rfc/rfc5869.html): HKDF definition, salt/info, and Appendix A test vectors.
8. [OpenSSL 3 — EVP_KDF-HKDF](https://docs.openssl.org/3.0/man7/EVP_KDF-HKDF/): Extract, Expand, and Extract-and-Expand modes.
9. [OpenSSL 3 — openssl-kdf](https://docs.openssl.org/3.0/man1/openssl-kdf/): CLI to cross-check KDF outputs with Java components.

**Remember:** A key derivation operation is only interoperable when all parties agree on **algorithm, input bytes, salt, info, length, and key usage**. Use standard vectors to verify the implementation, cross-check with an independent component, and only then run end-to-end producer/consumer tests. With Java 25, `KDF` and `HKDFParameterSpec` provide the standard API for HKDF; responsibility for protocol design, secret management, and provider control remains with the system using it.
