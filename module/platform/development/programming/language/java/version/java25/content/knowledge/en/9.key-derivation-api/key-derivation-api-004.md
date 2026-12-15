# HKDF and the Roles of Input Keying Material, Salt, Info, and Output Length

An application often needs multiple keys for different purposes: encrypting data, authenticating messages, protecting communication sessions, or separating keys by protocol. Reusing a single root key for every purpose increases the blast radius if that key is compromised. **HKDF (HMAC-based Extract-and-Expand Key Derivation Function)** helps create derived keys from input keying material with suitable entropy, with well-defined context and output length.

In **Java 25**, the Key Derivation Function API has become an official API under **JEP 510**. The JDK provides the `javax.crypto.KDF` class together with `HKDFParameterSpec` to perform HKDF without writing custom HMAC loops. This lesson belongs to the **Key Derivation API** chapter of module `JAVA_VERSION_JAVA25`, focusing on the four components that determine the result: **IKM, salt, info, and output length**.

> **Current scope:** Examples use the stable API from Java 25, without requiring `--enable-preview`. HKDF is specified in RFC 5869. Java SE 25 standardizes the names `HKDF-SHA256`, `HKDF-SHA384`, and `HKDF-SHA512`. HKDF is suitable for keying material with good entropy, such as a shared secret from key agreement or a pre-shared key; it **is not password hashing or a slow KDF to resist password guessing**.

## 1. What Problem Does Key Derivation Solve?

Suppose a system has a shared secret from a key exchange process. The application needs an AES key to encrypt payloads and an HMAC key to authenticate a different message format. The exact same byte sequence should not be used directly for all purposes. We need a derivation operation that produces distinct keys, reproducible from the same valid inputs, yet separated by context.

```mermaid
flowchart TD
    I["Input Keying Material (IKM)<br/>shared secret / high-entropy key"]
    S["Salt<br/>Extract parameter"]
    E["HKDF-Extract<br/>HMAC(salt, IKM)"]
    P["Pseudorandom Key (PRK)"]
    C1["info: payments/v1/aes-gcm"]
    C2["info: payments/v1/hmac"]
    X1["HKDF-Expand"]
    X2["HKDF-Expand"]
    K1["AES key · 32 bytes"]
    K2["HMAC key · 32 bytes"]
    I --> E
    S --> E
    E --> P
    P --> X1
    P --> X2
    C1 --> X1
    C2 --> X2
    X1 --> K1
    X2 --> K2
```

HKDF divides the work into two stages:

1. **Extract:** transforms IKM into a fixed-length pseudorandom key, called PRK.
2. **Expand:** uses PRK together with **info** to produce the required length of keying material.

If the application already possesses a PRK qualifying under the protocol, the Expand stage can be used alone. In typical cases, using **Extract-then-Expand** normalizes input material before generating keys.

### 1.1. HKDF Does Not Create Entropy from Weak Data

A KDF is a **derivation** operation; it does not turn a weak secret into a strong secret. If IKM is merely the string `123456` or a user password, an attacker can guess passwords and run HKDF accordingly.

For user passwords, a password-based KDF with tuned computational/memory cost is needed to slow down guessing, such as **Argon2id** or **PBKDF2** depending on compatibility and compliance requirements. Java 25 offers PBKDF2 algorithms through existing cryptographic APIs like `SecretKeyFactory`; that does not mean `KDF.getInstance("HKDF-SHA256")` is password hashing. Use a maintained library/provider and configure it according to the system's security policy.

## 2. The Four Components of HKDF

| Component | Full Name | Role | Must Be Kept Secret? |
|---|---|---|---|
| **IKM** | Input Keying Material | Input secret/entropy for derivation | Usually **yes**; protect like key material |
| **salt** | Salt for Extract | Strengthens the Extract step, separates derivation runs/domains | Usually **no** |
| **info** | Context and application-specific information | Binds output to purpose, protocol, version, role | Usually **no** |
| **L** | Output length | Specifies number of **bytes** of keying material to generate | Not a secret |

These four components are not interchangeable:

- Changing **IKM** changes the root secret.
- Changing **salt** changes the Extract/PRK output.
- Changing **info** separates outputs by purpose even when IKM and salt are identical.
- Changing **L** retrieves a different number of output bytes from Expand.

Do not drop a parameter simply because the program still generates a key. Define its meaning in the protocol contract and store sufficient metadata so both sides can derive the same key.

## 3. IKM — Input Keying Material

**IKM** is the input to HKDF-Extract. Valid examples typically include:

- A shared secret from ECDH/ECDHE or an authenticated key agreement.
- A random secret generated with `SecureRandom` and stored in a secure keystore.
- A pre-shared key with high entropy distributed securely.
- One or more `SecretKey` components, including non-exportable keys, if the provider supports operating on that key material.

IKM does not have to be a `byte[]`. The Java 25 API allows adding IKM as `byte[]` or `SecretKey`. You can call `addIKM(...)` multiple times to supply keying material parts in order; this is helpful when one part resides in a cryptographic device and cannot be extracted into the JVM.

### 3.1. IKM Must Have Adequate Entropy

HKDF is designed to handle input material that may not be uniformly distributed, such as a shared secret from key agreement. However, it cannot fix an easily guessable secret source. If the input is compromised, all keys derived from it are at risk too.

| IKM Source | Assessment | Notes |
|---|---|---|
| Shared secret from authenticated key agreement | Suitable | Protect the key exchange process and peer authentication |
| Sufficiently long random secret from a CSPRNG | Suitable | Manage lifecycle and secret storage |
| High-entropy pre-shared key | Suitable | Have provisioning/rotation procedures |
| User password | Do not use HKDF directly | Choose a dedicated password KDF |
| Timestamp, user ID, sequence number | Unsuitable as a secret | Public/predictable data |
| Hash of public data | Does not create a secret | Hashing does not increase entropy |

### 3.2. IKM Can Consist of Multiple Parts

```java
var params = HKDFParameterSpec.ofExtract()
    .addIKM(labelBytes)
    .addIKM(sharedSecretBytes)
    .addIKM(deviceSecret)
    .addSalt(salt)
    .thenExpand(info, 32);
```

IKM parts are supplied in order. Per API documentation, the HKDF implementation concatenates IKM parts into a single value used in Extract. This is useful when part of the keying material resides in a non-extractable `SecretKey`; it is not a reason to concatenate arbitrary byte arrays in every application.

If multiple components are used, the protocol must clearly specify order, format, and boundaries for each component. Never concatenate unstructured data like `ab + c` and `a + bc` and expect them to be distinguished. If complex structure is needed, use length-prefixed encoding or a standardized format.

## 4. Salt — Parameter of the Extract Stage

HKDF-Extract is defined as:

```text
PRK = HMAC-Hash(salt, IKM)
```

In HMAC, **salt** acts as the HMAC key in the Extract step; **IKM** is the HMAC input data. Do not swap the order: salt is the HMAC Extract key, and IKM is the message/data.

Per RFC 5869:

- Salt is an **optional** parameter.
- If no salt is provided, HKDF uses a zero-byte string of length **HashLen**.
- Salt is usually random or pseudorandom and **does not need to be secret**.
- Even a lower-quality salt can contribute to output independence; when an application can generate an appropriate salt, the RFC encourages providing it.

With `HKDF-SHA256`, `HashLen = 32 bytes`. A 32-byte random salt is a common choice; the RFC does not mandate that every application must use a salt of exactly 32 bytes.

### 4.1. What Does Salt Help With?

Salt makes the Extract step less dependent on whether IKM is uniformly distributed and helps separate results across usage instances/domains. It also prevents two applications sharing the same IKM from generating the exact same PRK by default when no other context input differs.

Salt is **not**:

- A second password that needs hiding.
- An AES-GCM nonce.
- An IV for encryption.
- A replacement for IKM.
- A way to add entropy to weak passwords.

Salt is often stored alongside ciphertext or session metadata because the receiver needs the exact same salt to reproduce the key. Salt need not be hidden, though metadata should be authenticated per protocol design to prevent an attacker from tampering with parameters unexpectedly.

### 4.2. Generating Salt in Java 25

```java
import java.security.SecureRandom;

public final class SaltGenerator {

    private static final SecureRandom RANDOM = new SecureRandom();

    private SaltGenerator() {}

    public static byte[] newHkdfSalt() {
        byte[] salt = new byte[32]; // 32 bytes for HKDF-SHA256
        RANDOM.nextBytes(salt);
        return salt;
    }
}
```

`SecureRandom` is the API for generating cryptographic random data. The 32-byte length here is an illustrative choice matching SHA-256's `HashLen`; configure according to the actual protocol/algorithm. Never use `new Random()` to generate cryptographic IKM or salt.

### 4.3. Can Salt Be Omitted?

Yes. RFC 5869 clearly defines the unsalted case as substituting a zero string of length `HashLen`. The Java API allows omitting `addSalt(...)`:

```java
var specWithoutSalt = HKDFParameterSpec.ofExtract()
    .addIKM(ikm)
    .thenExpand(info, 32);
```

However, "the API allows omitting it" does not mean "it should always be omitted." In new designs, if the protocol can generate and store an appropriate salt, use it. If the protocol requires exact key reproduction between two parties, salt must be transmitted/stored with the session metadata.

## 5. Info — Separating Keys by Context

`info` is application/protocol data attached to the Expand step. It lets the same PRK yield different keys according to **intended use**.

For example, with the same IKM and salt but different info values:

```text
com.example.payments/v1/aes-256-gcm/encryption
com.example.payments/v1/hmac-sha256/authentication
com.example.payments/v1/client-to-server
com.example.payments/v1/server-to-client
```

The outputs will differ because info participates in HKDF-Expand. This is **domain separation**: a key meant for encryption will not be misused as an HMAC key, and a client-to-server key is isolated from server-to-client.

### 5.1. Info Is Not a Secret

`info` is usually a public label describing context and purpose. Do not put passwords, tokens, or private keys into info expecting them to be protected; HKDF does not encrypt this parameter. Instead, place actual secrets in IKM and control access to key material.

### 5.2. Choosing Stable and Unambiguous Info

An info value should express:

- Application or protocol name.
- Format/protocol version.
- Target key algorithm or role.
- Transmission direction or session type, if the protocol distinguishes them.

For example:

```java
import java.nio.charset.StandardCharsets;

byte[] info = (
    "com.example.billing/v1/aes-256-gcm/encryption"
).getBytes(StandardCharsets.UTF_8);
```

Avoid overly generic strings like `key` across all applications. If info includes multiple dynamic fields, use an encoding with clear boundaries (length-prefixing, CBOR/ASN.1 per protocol, or a standardized format). Avoid free-form string concatenation because distinct sets of fields could produce the exact same byte sequence.

### 5.3. Separating Keys by Purpose

```java
byte[] encryptionInfo = (
    "com.example.billing/v1/aes-256-gcm/encryption"
).getBytes(StandardCharsets.UTF_8);

byte[] authenticationInfo = (
    "com.example.billing/v1/hmac-sha256/authentication"
).getBytes(StandardCharsets.UTF_8);
```

When using the same IKM, salt, and HKDF algorithm, two different info values yield two distinct outputs by HKDF's design. That does not mean you can ignore target algorithm selection, key length, nonces, tags, or protocol authentication; domain separation is only one piece of the design.

## 6. Output Length — Output Length L

HKDF-Expand generates **OKM** (Output Keying Material) of length **L in bytes**:

```text
HKDF-Expand(PRK, info, L) -> OKM
```

For HKDF using an HMAC hash with output length **HashLen bytes**, the RFC 5869 bound is:

```text
0 < L <= 255 * HashLen
```

For example:

| Algorithm | HashLen | Max L per RFC 5869 |
|---|---:|---:|
| HKDF-SHA256 | 32 bytes | 8,160 bytes |
| HKDF-SHA384 | 48 bytes | 12,240 bytes |
| HKDF-SHA512 | 64 bytes | 16,320 bytes |

This is a protocol limit, not a recommendation to create an AES key thousands of bytes long. Choose the length **according to the key-consuming algorithm**:

| Purpose | Example Length | Meaning |
|---|---:|---|
| AES-128 | 16 bytes | 128 bits |
| AES-256 | 32 bytes | 256 bits |
| HMAC-SHA256 key material | 32 bytes commonly used | 256-bit key material |
| AES-GCM nonce | Typically 12 bytes | This is a separate nonce, not an HKDF output key length |

**Do not confuse bits and bytes:** `32` means 32 bytes = 256 bits. Passing `256` to `thenExpand(..., length)` means 256 **bytes**, not an AES-256 key.

### 6.1. Choosing Length by Key Algorithm

When using `KDF.deriveKey("AES", spec)`, the algorithm name `AES` describes the type of `SecretKey` returned. The `length` in `HKDFParameterSpec` is still chosen by the application. For AES-256, request 32 bytes:

```java
var params = HKDFParameterSpec.ofExtract()
    .addIKM(ikm)
    .addSalt(salt)
    .thenExpand(info, 32);

SecretKey aesKey = KDF.getInstance("HKDF-SHA256")
    .deriveKey("AES", params);
```

Do not request 16 bytes and label the key as AES-256. A provider may reject an invalid key algorithm/length combination with `InvalidAlgorithmParameterException` or an appropriate error.

## 7. The Extract and Expand Stages per RFC 5869

### 7.1. Extract

```text
PRK = HMAC-Hash(salt, IKM)
```

The goal is to condense IKM material into a pseudorandom key of length `HashLen`. PRK is secret material and must be protected as key material. If IKM is already a pseudorandom key of suitable quality, an application may use Expand-only per its designed protocol.

### 7.2. Expand

With `HashLen` as the hash output length, HKDF builds blocks:

```text
T(0) = empty
T(1) = HMAC(PRK, T(0) || info || 0x01)
T(2) = HMAC(PRK, T(1) || info || 0x02)
T(3) = HMAC(PRK, T(2) || info || 0x03)
...
OKM = first L bytes of T(1) || T(2) || ...
```

The blocks are concatenated and the first `L` bytes are taken as OKM. The counter at the end of each block is a single byte; hence `L` cannot exceed `255 * HashLen`.

### 7.3. Extract-then-Expand Is the Common Choice

```mermaid
flowchart TD
    A["IKM"] --> B["HKDF-Extract"]
    S["salt"] --> B
    B --> C["PRK"]
    C --> D["HKDF-Expand"]
    I["info + L"] --> D
    D --> O["OKM"]
```

In Java 25 applications, `HKDFParameterSpec.ofExtract().addIKM(...).addSalt(...).thenExpand(info, length)` describes both steps in a single parameter spec. It is simple and lowers the risk of mishandling an intermediate PRK.

## 8. Using the Key Derivation Function API in Java 25

Java 25 makes `javax.crypto.KDF` an official API. JEP 510 finalizes the API previewed in Java 24. Core classes:

| Class/API | Role |
|---|---|
| `javax.crypto.KDF` | Obtain an implementation by algorithm name and invoke derive |
| `KDF.getInstance(...)` | Select algorithm/provider |
| `KDF.deriveKey(alg, spec)` | Return a `SecretKey` with the requested algorithm |
| `KDF.deriveData(spec)` | Return a raw byte array |
| `javax.crypto.spec.HKDFParameterSpec` | Specify Extract, Expand, or Extract-then-Expand |
| `HKDFParameterSpec.Builder` | Accumulate IKM/salt and build the parameter spec |
| `HKDFParameterSpec.expandOnly(...)` | Specify Expand only when a PRK already exists |

Standard algorithm names in Java SE 25:

- `HKDF-SHA256`
- `HKDF-SHA384`
- `HKDF-SHA512`

In the JDK reference implementation, these algorithms are supplied by the bundled security provider. Other providers may have their own algorithm sets; verify the provider and cryptographic policy of the actual runtime before deploying.

### 8.1. Complete Java 25 Example: Deriving an AES-256 Key

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.HKDFParameterSpec;

public class HkdfAesKeyDemo {

    private static final SecureRandom RANDOM = new SecureRandom();

    public static void main(String[] args) throws GeneralSecurityException {
        // Demo uses random bytes. Production typically receives IKM
        // from a key agreement or protected secret store.
        byte[] ikm = new byte[32];
        byte[] salt = new byte[32];

        RANDOM.nextBytes(ikm);
        RANDOM.nextBytes(salt);

        byte[] info = (
            "com.example.billing/v1/aes-256-gcm/encryption"
        ).getBytes(StandardCharsets.UTF_8);

        KDF hkdf = KDF.getInstance("HKDF-SHA256");

        var spec = HKDFParameterSpec.ofExtract()
            .addIKM(ikm)
            .addSalt(salt)
            .thenExpand(info, 32);

        SecretKey aesKey = hkdf.deriveKey("AES", spec);

        System.out.println("Key algorithm: " + aesKey.getAlgorithm());
        System.out.println("KDF algorithm: " + hkdf.getAlgorithm());
        // Provider has been selected after the derive operation.
        System.out.println("Provider: " + hkdf.getProviderName());

        // Do not print key bytes to terminal/logs.
    }
}
```

Run with JDK 25 GA:

```bash
java --version
javac --release 25 HkdfAesKeyDemo.java
java HkdfAesKeyDemo
```

**Explanation:**

1. `ikm` is the input keying material; in this example it is randomly generated solely for demonstration.
2. `salt` is 32 random bytes for HKDF-SHA256.
3. `info` distinguishes the key used for encryption within a specific application/version.
4. `thenExpand(info, 32)` requests 32 output bytes.
5. `deriveKey("AES", spec)` returns a `SecretKey`, avoiding manual byte slicing and key reconstruction.
6. `getProviderName()` is called **after derive**, once provider selection has taken place.

Never generate a new random IKM on every encryption if later decryption is needed without storing/looking up the corresponding material. In a real system, IKM must be generated, stored, exchanged, and rotated according to an explicit protocol; salt and info must also be stored/reproduced accurately.

### 8.2. Getting Raw Data with deriveData

When the goal is a byte sequence rather than a `SecretKey`:

```java
byte[] okm = KDF.getInstance("HKDF-SHA256")
    .deriveData(
        HKDFParameterSpec.ofExtract()
            .addIKM(ikm)
            .addSalt(salt)
            .thenExpand(info, 32)
    );

System.out.println("Derived bytes: " + okm.length);
```

`deriveData` returns a readable byte array. Use it only when raw keying material is genuinely required; if the goal is an encryption key, prefer `deriveKey` to keep the result within the `SecretKey` abstraction. A provider may reject exporting non-extractable key material with `UnsupportedOperationException`.

### 8.3. Checking Algorithm Names and Providers

```java
import java.security.Provider;
import java.security.Security;

for (Provider provider : Security.getProviders()) {
    Provider.Service service = provider.getService("KDF", "HKDF-SHA256");
    if (service != null) {
        System.out.println(provider.getName()
            + " implements " + service.getAlgorithm());
    }
}
```

The list of providers/algorithms depends on the JDK distribution and security configuration. Do not automatically hard-code a provider name just because a development environment has that provider; in environments requiring HSM/FIPS, choose providers per policy and test with actual key material.

## 9. Distinguishing Extract-only, Expand-only, and Extract-then-Expand

Java 25 provides all three parameter spec styles:

| Style | When to Use | Creation API |
|---|---|---|
| Extract | Need to create PRK from IKM/salt before generating final keys | `HKDFParameterSpec.ofExtract().addIKM(...).addSalt(...).extractOnly()` |
| Expand | Already have a valid PRK per protocol | `HKDFParameterSpec.expandOnly(prk, info, length)` |
| ExtractThenExpand | Have IKM and want to derive the final key in one operation | `HKDFParameterSpec.ofExtract().addIKM(...).addSalt(...).thenExpand(info, length)` |

### 9.1. Extract-only Followed by Expand-only

Example:

```java
import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.HKDFParameterSpec;

KDF hkdf = KDF.getInstance("HKDF-SHA256");

// Step 1: obtain PRK.
SecretKey prk = hkdf.deriveKey(
    "HmacSHA256",
    HKDFParameterSpec.ofExtract()
        .addIKM(ikm)
        .addSalt(salt)
        .extractOnly()
);

// Step 2: use PRK to generate an AES key for a specific purpose.
SecretKey aesKey = hkdf.deriveKey(
    "AES",
    HKDFParameterSpec.expandOnly(prk, info, 32)
);
```

In the example, `prk` must be protected as a secret key. Only separate the two steps when the architecture needs to reuse the PRK per the protocol or interact with special key material pieces. For simple use cases, `thenExpand` avoids having to manage an intermediate PRK.

### 9.2. Multi-part IKM/Salt

`HKDFParameterSpec.Builder` allows calling `addIKM` and `addSalt` multiple times, including `SecretKey` inputs. This API is designed for cases where part of the IKM/salt resides in a keystore or cryptographic hardware and cannot be exported as `byte[]`. The builder is not thread-safe; create a new builder for each derivation and never share one across threads.

## 10. Output Length in Practice: Choosing the Right Key Size

Start from the target algorithm, then determine the required length:

| Target Key | Algorithm in deriveKey | L | Suggested Info |
|---|---|---:|---|
| AES-128 | `AES` | 16 bytes | `.../aes-128-gcm/encryption` |
| AES-256 | `AES` | 32 bytes | `.../aes-256-gcm/encryption` |
| HMAC-SHA256 | `HmacSHA256` | 32 bytes commonly used | `.../hmac-sha256/authentication` |
| Protocol-specific keying material | Per protocol | Per specification | Include protocol version and role |

Never set L solely based on the byte count of IKM. HKDF-Extract produces a PRK matching the hash length; Expand generates exactly L bytes. IKM length and final key length are two separate quantities.

### 10.1. Example: Separating Two Keys from the Same PRK

```java
byte[] encryptionInfo = (
    "com.example.chat/v1/aes-256-gcm"
).getBytes(StandardCharsets.UTF_8);

byte[] authenticationInfo = (
    "com.example.chat/v1/hmac-sha256"
).getBytes(StandardCharsets.UTF_8);

KDF hkdf = KDF.getInstance("HKDF-SHA256");

SecretKey prk = hkdf.deriveKey(
    "HmacSHA256",
    HKDFParameterSpec.ofExtract()
        .addIKM(ikm)
        .addSalt(salt)
        .extractOnly()
);

SecretKey encryptionKey = hkdf.deriveKey(
    "AES",
    HKDFParameterSpec.expandOnly(prk, encryptionInfo, 32)
);

SecretKey authenticationKey = hkdf.deriveKey(
    "HmacSHA256",
    HKDFParameterSpec.expandOnly(prk, authenticationInfo, 32)
);
```

Both keys are derived from the same IKM and salt but with different info. This is domain separation; it does **not** excuse choosing the wrong algorithm or omitting authentication. If the application uses AES-GCM, proper nonces (commonly 96 bits) are required and nonces must never be reused under the same AES key. HKDF does not generate nonces for you.

## 11. Verifying HKDF with RFC 5869 Test Vectors

A reliable way to verify an implementation is using published RFC test vectors. Test case 1 uses HKDF-SHA256:

| Parameter | Value |
|---|---|
| IKM | Byte `0b` repeated 22 times |
| Salt | `000102030405060708090a0b0c` |
| Info | `f0f1f2f3f4f5f6f7f8f9` |
| L | 42 bytes |
| PRK | `077709362c2e32df0ddc3f0dc47bba6390b6c73bb50f9c3122ec844ad7c2b3e5` |
| OKM | `3cb25f25faacd57a90434f64d0362f2a2d2d0a90cf1a5a4c5db02d56ecc4c5bf34007208d5b887185865` |

### 11.1. Java Test Using deriveData

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.HexFormat;
import javax.crypto.KDF;
import javax.crypto.spec.HKDFParameterSpec;
import org.junit.jupiter.api.Test;

class HkdfRfc5869Test {

    @Test
    void matchesRfc5869Sha256TestCase1() throws Exception {
        HexFormat hex = HexFormat.of();

        byte[] ikm = hex.parseHex("0b".repeat(22));
        byte[] salt = hex.parseHex(
            "000102030405060708090a0b0c");
        byte[] info = hex.parseHex(
            "f0f1f2f3f4f5f6f7f8f9");

        byte[] expected = hex.parseHex(
            "3cb25f25faacd57a90434f64d0362f2a"
          + "2d2d0a90cf1a5a4c5db02d56ecc4c5bf"
          + "34007208d5b887185865");

        byte[] actual = KDF.getInstance("HKDF-SHA256")
            .deriveData(
                HKDFParameterSpec.ofExtract()
                    .addIKM(ikm)
                    .addSalt(salt)
                    .thenExpand(info, 42)
            );

        assertEquals(hex.formatHex(expected), hex.formatHex(actual));
    }
}
```

This test compares output against a published vector rather than an arbitrary value. If results differ, check algorithm name, byte encoding, IKM/salt order, info, output length, and provider before modifying cryptographic code.

### 11.2. Why Use Test Vectors Instead of Only Checking Length?

A test like `assertEquals(32, key.getEncoded().length)` only proves the output has 32 bytes. It does not prove IKM, salt, info, and the Extract/Expand sequence are correct. Test vectors verify the entire calculation chain for a known set of inputs.

In production applications, also maintain interoperability tests across implementations/providers if the protocol exchanges keys with other systems. Never print PRK, OKM, or secret bytes to logs when a test fails; report the test case name and non-secret metadata.

## 12. Safety When Using Derived Keys

HKDF is only one part of cryptographic design. Once you have a `SecretKey`, you still must use the key-consuming algorithm properly.

### 12.1. Do Not Print Key Bytes or Put Them in Logs

Avoid:

```java
System.out.println(HexFormat.of().formatHex(aesKey.getEncoded()));
```

Log non-sensitive metadata instead:

```java
System.out.println("Derived algorithm: " + aesKey.getAlgorithm());
```

`SecretKey.getEncoded()` may return raw key bytes if the key is extractable; for non-extractable keys, the result may be `null`. Do not call it just for debugging. Prefer passing `SecretKey` directly to `Cipher.init`/`Mac.init`.

### 12.2. Store Enough Metadata to Re-derive

The decrypting side needs the corresponding IKM, salt, info, KDF algorithm, and L matching the encrypting side. Typically:

- Store salt and KDF version/identifier next to the ciphertext or record.
- Determine info by protocol version and key purpose.
- Fetch IKM from a protected keystore/HSM/secret management system.
- Never store PRK/derived keys in unprotected locations.
- Have plans for rotation, migration, and revocation of key material.

Salt may be public, yet metadata still requires integrity protection per the protocol. If an attacker modifies version/algorithm/info, the two sides could derive different keys or trigger authentication errors.

### 12.3. Do Not Reuse Keys Across Multiple Roles

Use distinct info for encryption and authentication; choose the right length and algorithm for each key. Do not request 64 output bytes and arbitrarily slice the first half for AES and the second half for HMAC unless the protocol defines that exact split. Running two Expand calls with distinct info usually expresses intent much better.

### 12.4. HKDF Does Not Encrypt Data

`KDF.deriveKey` creates a key. It does not perform encryption, authentication, nonce management, or storage. An encryption workflow typically includes these components:

1. Authenticated and protected source of IKM/secret.
2. HKDF producing keys with clear salt, info, and L.
3. `Cipher` using an AEAD algorithm (e.g., AES-GCM) with a valid nonce.
4. Ciphertext, nonce, salt, and metadata stored/transmitted in a defined format.
5. Recipient reproducing the exact key and verifying the tag before using plaintext.

## 13. Providers, Thread Safety, and API Errors

### 13.1. KDF Objects and Builders Are Not Thread-Safe

Java SE 25 documentation explicitly notes that `KDF` is not thread-safe by default; `HKDFParameterSpec.Builder` is also not thread-safe. Never share a KDF/Builder instance across multiple threads performing concurrent derivations without synchronization.

A simple pattern is creating a new KDF and Builder per derivation:

```java
SecretKey deriveKey(byte[] ikm, byte[] salt, byte[] info)
        throws GeneralSecurityException {

    KDF kdf = KDF.getInstance("HKDF-SHA256");

    var spec = HKDFParameterSpec.ofExtract()
        .addIKM(ikm)
        .addSalt(salt)
        .thenExpand(info, 32);

    return kdf.deriveKey("AES", spec);
}
```

If optimizing performance by reusing instances, adhere to the specific provider's documentation and synchronize properly. Do not infer that because some other JCA APIs are thread-safe, `KDF` must be too.

### 13.2. Delayed Provider Selection

When calling `KDF.getInstance("HKDF-SHA256")` without specifying a provider, provider selection can be deferred until `deriveKey` or `deriveData` executes. This allows selecting a provider capable of operating on the actual key material, such as a non-extractable key inside an HSM.

Therefore, when working with hardware keys, **do not call `getProviderName()` or `getParameters()` too early** and assume that provider is guaranteed to support the key material supplied afterward. Perform the derivation first, then inspect which provider was selected.

### 13.3. Possible Errors

| Error | Common Cause | Where to Check |
|---|---|---|
| `NoSuchAlgorithmException` | Provider lacks the requested KDF name | Check JDK/provider and HKDF-SHA256/384/512 names |
| `InvalidAlgorithmParameterException` | Invalid parameter spec or key algorithm/length combination | Check IKM, salt, info, L, and target key algorithm |
| `IllegalArgumentException` | Non-positive output length when building spec | Ensure L > 0 |
| L exceeds limit | L > 255 * HashLen | Reduce L or redesign key derivation per protocol |
| `UnsupportedOperationException` from deriveData | Key material is non-extractable via provider | Use deriveKey if target is SecretKey; check provider |
| Parties derive different keys | Salt/info/IKM/version/length mismatch | Compare metadata and exact encoding without logging secrets |
| Insecure derivation from password | HKDF does not slow down brute-force | Choose an appropriate password KDF |
| Wrong output despite matching length | Wrong parameter order or encoding | Run RFC 5869 test vector |

## 14. Confusions to Avoid

| Misconception | Reality |
|---|---|
| IKM is the salt | IKM is keying material; salt is a separate Extract parameter. |
| Salt must be secret | HKDF salt is typically public; IKM is the critical secret. |
| Info is a password/secret | Info is a context label; never use it to hide data. |
| L is measured in bits | L is measured in **bytes**. |
| HKDF-SHA256 always creates AES-256 | Only when requesting 32 bytes and using the AES key algorithm appropriately. |
| HKDF works directly for passwords | HKDF is not password hashing or a slow KDF. |
| Java 25 KDF API is preview | It is an official API in Java 25 under JEP 510. |
| KDF encrypts payloads itself | KDF only derives key material; use Cipher/Mac separately. |
| Salt replaces nonce | Salt is for key derivation; nonce belongs to the encryption algorithm. |
| A KDF object can be shared across all threads | The API is not thread-safe by default. |
| Writing a custom HMAC loop is better than the standard API | Prefer tested APIs/providers; never roll your own HKDF. |
| Provider is always chosen immediately at getInstance | Provider selection can be deferred until derive. |

## 15. Test Matrix and Practice Exercises

### 15.1. Test Matrix

| ID | Scenario | Expected Result |
|---|---|---|
| KDF-01 | Call KDF.getInstance("HKDF-SHA256") on JDK 25 with a supporting provider | KDF instance created |
| KDF-02 | Derive AES key with IKM/salt/info and L=32 | Returns SecretKey with algorithm AES |
| KDF-03 | Run twice with identical IKM/salt/info/L | Identical output if provider/algorithm/inputs match |
| KDF-04 | Change IKM | Output changes |
| KDF-05 | Keep IKM but change salt | PRK and output change |
| KDF-06 | Keep IKM/salt but change info | Output changes |
| KDF-07 | Change L from 16 to 32 | OKM length changes to exact byte count |
| KDF-08 | Set L to 0 | Rejected |
| KDF-09 | Set L over 255 * HashLen | Rejected by implementation |
| KDF-10 | Omit addSalt | Per RFC, uses default zero salt of length HashLen |
| KDF-11 | Use Expand-only with valid PRK | Produces output per info and L |
| KDF-12 | Use Extract-only | Obtains PRK of length HashLen |
| KDF-13 | Run RFC 5869 SHA-256 test case 1 | Output matches RFC vector |
| KDF-14 | Use IKM as a non-extractable SecretKey | Passes only when provider supports that key material |
| KDF-15 | Run across multiple threads | Each thread uses its own KDF/Builder or synchronizes properly |
| KDF-16 | Call getProviderName after derive | Identifies the provider that actually handled it |
| KDF-17 | Attempt using a short password as IKM | Design rejected in review; switch to a password KDF |
| KDF-18 | Inspect logs | No IKM, PRK, OKM, or raw key bytes present |

### 15.2. Exercise A — Separating AES and HMAC Keys

From the same high-entropy IKM and salt:

1. Derive an AES-256 key with info `.../aes-256-gcm/encryption` and L=32.
2. Derive an HMAC-SHA256 key with info `.../hmac-sha256/authentication` and L=32.
3. Verify the two keys differ via a lab test; do not print raw keys to logs.
4. Record salt, info, algorithm, and length to reproduce the results.
5. Explain why the same info is not used for both purposes.

### 15.3. Exercise B — Changing One Parameter at a Time

Use a fixed test IKM (never use a production secret). Run these cases:

- Same salt, info, L: output must be reproducible.
- Change only salt: output changes.
- Change only info: output changes.
- Change only L: output length changes.
- Omit salt: verify behavior against the RFC and compare with an explicit HashLen-length zero salt.

Do not put fixed test IKM into production code; vector data is strictly for testing.

### 15.4. Exercise C — Verifying RFC 5869

Run `HkdfRfc5869Test` and compare output with test case 1. Then try SHA-384 or SHA-512 with corresponding vectors if the provider supports them, and note the exact provider/algorithm names. If discrepancies occur, check byte encoding and lengths before concluding the JDK has a bug.

### 15.5. Exercise D — Evaluating Password Misuse

Draft a design proposal using a user password directly as IKM and deriving an AES key with HKDF. Critique the proposal by explaining offline guessing risks and replace it with an appropriate password KDF. Use only test data, never real user passwords.

## 16. HKDF Design Review Checklist

Before shipping code to production, review these questions:

- Where does IKM come from? Does it have sufficient entropy and is it protected as a secret?
- If IKM has multiple parts, are order and encoding explicitly specified?
- Is salt generated/stored/transmitted consistently? Is a random salt needed per protocol?
- Does info distinguish application, protocol version, key purpose, and direction?
- Is info encoding unambiguous and stable across languages/runtimes?
- Is L the exact **byte length** of the target key and within RFC bounds?
- Is deriveKey used instead of unnecessarily exporting raw keys?
- Are provider/JDK version and algorithms permitted by the security policy?
- Are RFC test vectors and interoperability tests in place?
- Are KDF/Builder instances safe from improper concurrent sharing?
- Are salt and metadata stored so keys can be reproduced?
- Do rotation/revocation and key version migration plans exist?
- Is using HKDF directly on weak passwords avoided?
- Are nonces, authentication tags, and encryption algorithms managed independently?
- Are secrets/derived keys absent from logs, metrics, and unnecessary crash dumps?

## 17. Self-Assessment Questions

1. How does IKM differ from salt in HKDF-Extract?
2. Why can salt be public while still playing a security role?
3. When salt is omitted, what substitute value does RFC 5869 specify?
4. Which step does info participate in and how does it separate keys by purpose?
5. Why can the same IKM and salt with two different info values produce two different keys?
6. Is L measured in bits or bytes? What L is needed for AES-256?
7. How is the HKDF output limit calculated per RFC 5869?
8. When should Extract-only, Expand-only, and Extract-then-Expand be used?
9. Why is HKDF unsuitable for directly deriving keys from user passwords?
10. Which standard HKDF KDF names does Java 25 provide?
11. What is the difference between deriveKey and deriveData?
12. Why should calling getProviderName before the first derive be avoided when using HSM key material?
13. Why should KDF and HKDFParameterSpec.Builder not be shared concurrently without synchronization?
14. Does HKDF replace AES-GCM nonces or authentication tags?
15. Why are RFC test vectors more important than merely asserting that output has 32 bytes?

**Completion criteria:** You can accurately explain the roles of **IKM, salt, info, and L**, write Java 25 code using KDF/HKDFParameterSpec to create purpose-bound keys, verify results with RFC 5869 test vectors, and understand the boundaries of HKDF in password/key management design.

## 18. Official References

- [OpenJDK JEP 510 — Key Derivation Function API (final in Java 25)](https://openjdk.org/jeps/510)
- [Java SE 25 API — javax.crypto.KDF](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KDF.html)
- [Java SE 25 API — HKDFParameterSpec](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.html)
- [Java SE 25 API — HKDFParameterSpec.Builder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.Builder.html)
- [Java SE 25 Security Standard Algorithm Names — KDF Algorithms](https://docs.oracle.com/en/java/javase/25/docs/specs/security/standard-names.html)
- [Oracle JDK Providers — KDF algorithms](https://docs.oracle.com/en/java/javase/25/security/oracle-providers.html)
- [RFC 5869 — HMAC-based Extract-and-Expand Key Derivation Function](https://www.rfc-editor.org/rfc/rfc5869)
- [RFC 9106 — Argon2 Memory-Hard Function for Password Hashing and Proof-of-Work](https://www.rfc-editor.org/rfc/rfc9106)

**Key takeaway:** HKDF creates keying material from IKM via Extract and Expand. **Salt** assists Extract, **info** separates contexts, and **L** determines the number of output bytes. Java 25 provides an official API to perform HKDF; applications must still select IKM with suitable entropy, define consistent metadata, protect key material, and use keys according to the target algorithm.
