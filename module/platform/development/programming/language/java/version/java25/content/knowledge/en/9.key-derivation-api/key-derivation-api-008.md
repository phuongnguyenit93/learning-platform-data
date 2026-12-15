# Distinguishing Key Derivation with HKDF from Password Hashing and Random Number Generation

> **Chapter:** Key Derivation API  
> **Module scope:** `JAVA_VERSION_JAVA25` — exploring Java 25 capabilities still applicable in modern development, including new JCA cryptographic APIs, key management, secure random data generation, and JDK upgrade compatibility assessment.  
> **Objective:** Properly distinguish three tasks: **deriving keys from high-entropy keying material with HKDF**, **storing passwords with a password hashing KDF**, and **generating random data with SecureRandom**; practice HKDF using the Java 25 API and choose the right tool for the threat model.
>
> **Version status:** `javax.crypto.KDF` and `HKDFParameterSpec` are **final in JDK 25** under JEP 510. `--enable-preview` is not required. Content is also cross-checked against JDK 27 documentation to ensure this API remains supported as of **27/11/2026**; do not use older preview patterns from JDK 24 as current guidance.

An application often needs multiple types of cryptographic values: an AES key to encrypt data, an HMAC key to authenticate messages, a salt for storing a password hash, a nonce for AES-GCM, or an unpredictable single-use token. All of these values may be byte arrays, yet **their generation methods and security goals differ**.

- When you already have a **high-entropy shared secret/key material** (e.g., a shared secret from ECDH or KEM), use **HKDF** to create subkeys bound to purpose and context.
- When a user chooses a **low-entropy password**, use a slow, configurable-cost password hashing KDF such as **Argon2id**; in environments requiring FIPS, **PBKDF2-HMAC-SHA-256** may be an appropriate choice per policy.
- When you need **a fresh unpredictable value**, use **`SecureRandom`** to generate bytes; HKDF is not an entropy generator and does not replace a secure random source.

## 1. Distinguishing the Three Problems

| Problem | Input | Goal | Appropriate Tool | Reproducible Output? |
|---|---|---|---|---|
| **Key derivation (HKDF)** | High-entropy input key material (IKM), optional salt, context info | Create one or more fixed-length subkeys separated by purpose | `javax.crypto.KDF` + `HKDFParameterSpec` | **Yes**, if IKM, salt, info, algorithm, and length match |
| **Storing/verifying passwords** | Human-chosen password, unique per-record salt, cost parameters | Make each password guess expensive in CPU/memory; compare at login | Argon2id; PBKDF2-HMAC-SHA-256 when compatibility/FIPS is required | Yes, when using the exact password, salt, and stored parameters |
| **Generating random data** | OS/JVM entropy source | Generate salts, nonces, tokens, or fresh random keys | `java.security.SecureRandom`; `KeyGenerator` when generating algorithm keys | **Not reproducible from application input**; each call yields fresh bytes |

Three concepts are easily confused because all of them can output 16/32/64 bytes:

1. **HKDF does not create new entropy.** It transforms existing keying material for proper use. If IKM is weak or predictable, HKDF output does not become a strong secret either.
2. **Password hashing is intentionally slow/memory-intensive.** It reduces bulk password-guessing speed if a database is leaked. HKDF is designed for efficient key derivation and has no cost against password guessing.
3. **SecureRandom generates unpredictable data.** It does not know whether those bytes will serve as a salt, nonce, or token; the application must apply the protocol's exact rules.

```mermaid
flowchart TD
    A[Value to generate] --> B{What is the input source?}
    B -->|High-entropy shared secret / master key| C[HKDF]
    C --> D[AES / HMAC keys / context-bound subkeys]
    B -->|User-chosen password| E[Argon2id or appropriate PBKDF2]
    E --> F[Password hash stored with salt + parameters]
    B -->|Need fresh unpredictable bytes| G[SecureRandom]
    G --> H[Salt / nonce / token / random key material]
```

## 2. What Is Java 25's KDF API?

A **Key Derivation Function (KDF)** is an algorithm that uses input keying material and additional parameters to create new keying material. Java 25 standardizes access to KDFs through the `javax.crypto` package:

- `javax.crypto.KDF`: obtain an algorithm instance and request key or raw data derivation.
- `javax.crypto.spec.HKDFParameterSpec`: describe parameters for HKDF Extract, Expand, or Extract-then-Expand.
- `javax.crypto.SecretKey`: represent the output key for a target algorithm, such as `AES`.

JEP 510 promotes the KDF API from preview in JDK 24 to a **final API in JDK 25**; the API design did not change between the two releases. In Java 25 code, `--enable-preview` is unnecessary.

### Standard HKDF Algorithm Names

JDK 25 Java Security Standard Algorithm Names defines:

| Name used in `KDF.getInstance` | HMAC Hash | Hash Length | Max HKDF Length per RFC 5869 |
|---|---|---:|---:|
| `HKDF-SHA256` | HMAC-SHA-256 | 32 bytes | 8,160 bytes |
| `HKDF-SHA384` | HMAC-SHA-384 | 48 bytes | 12,240 bytes |
| `HKDF-SHA512` | HMAC-SHA-512 | 64 bytes | 16,320 bytes |

The JDK reference implementation supplies these algorithms via the **SunJCE** provider. Environments with other providers must verify that the provider supports the exact algorithm and parameter spec. Never assume every external JCA provider offers the exact same list.

Initialization example:

```java
KDF hkdf = KDF.getInstance("HKDF-SHA256");
```

`KDF` follows JCA's provider model. If no provider supports the requested algorithm, `getInstance` throws `NoSuchAlgorithmException`. If the algorithm exists but the provider does not support the parameter/key material combination, derivation may throw `InvalidAlgorithmParameterException`.

## 3. How Does HKDF Perform Extract and Expand?

HKDF per **RFC 5869** has two stages:

```mermaid
flowchart LR
    A[Input Key Material - IKM] --> B[HKDF-Extract]
    C[Optional Salt] --> B
    B --> D[Pseudorandom Key - PRK]
    D --> E[HKDF-Expand]
    F[Info: protocol / purpose / version] --> E
    G[Output length] --> E
    E --> H[Derived key material]
```

### 3.1. Extract: Normalizing Key Material

`HKDF-Extract` takes:

- **IKM (Input Key Material):** source secret, typically a shared secret from key agreement (e.g., ECDH), KEM, or a securely managed master secret.
- **Salt:** an optional value used in the HMAC Extract step. Salt is not a secret; it may be randomly generated or determined by protocol rules. When omitted, RFC 5869 defines salt as equivalent to a zero string matching the hash output length.

The output is **PRK (Pseudorandom Key)**, an intermediate key formatted suitably for the Expand step. Extract does not "upgrade" a weak password into a strong key; it assumes IKM already has adequate entropy.

### 3.2. Expand: Creating Context-Bound Keys

`HKDF-Expand` takes:

- **PRK:** result of Extract.
- **Info:** application/protocol context data, such as protocol name, version, transmission direction, or key purpose.
- **Length:** number of output bytes to generate.

`info` enables **domain separation**: from the same IKM/salt, two independent keys for two purposes can be created with different labels. For example:

- `acme:payments:v1:aes-gcm-encryption`
- `acme:payments:v1:hmac-authentication`
- `acme:payments:v1:client-to-server`

`info` is usually not a secret. It should have a stable, unambiguous format and versioning. Never reuse the same output key across multiple algorithms/functions just because they originate from the same shared secret.

### 3.3. Why Is HKDF Deterministic?

If all inputs match — IKM, salt, info, hash algorithm, and output length — HKDF yields the exact same output. This property is essential so two parties sharing a secret and parameters can derive identical keys.

To get a different output for another purpose, change `info` per the protocol contract or use salt per design. **Never append arbitrary random timestamps/UUIDs to info** if two sides must recompute the same key without a channel to transmit those parameters.

## 4. Java 25 Practice: Deriving an AES Key with HKDF

The following example creates a random IKM **solely to demonstrate the API**. In a real system, IKM usually comes from a `KeyAgreement`/`KEM` shared secret or a master key issued and managed by a KMS/HSM; do not invent a custom secret-exchange protocol.

File `HkdfAesDemo.java`:

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.HKDFParameterSpec;

public class HkdfAesDemo {

    public static void main(String[] args)
            throws GeneralSecurityException {

        SecureRandom random = new SecureRandom();

        // High-entropy random IKM, used solely as lab data.
        byte[] ikm = new byte[32];
        random.nextBytes(ikm);

        // Salt can be public; fresh bytes for this derivation.
        byte[] salt = new byte[32];
        random.nextBytes(salt);

        // Context label specifying which function this key serves.
        byte[] info = "acme:orders:v1:aes-gcm-encryption"
                .getBytes(StandardCharsets.UTF_8);

        KDF hkdf = KDF.getInstance("HKDF-SHA256");

        var parameters = HKDFParameterSpec.ofExtract()
                .addIKM(ikm)
                .addSalt(salt)
                .thenExpand(info, 32);

        SecretKey aesKey = hkdf.deriveKey("AES", parameters);

        // Print metadata only; never print key bytes.
        System.out.println("Key algorithm: " + aesKey.getAlgorithm());
        System.out.println("Derived key object created.");
    }
}
```

Compile and run with JDK 25:

```bash
javac --release 25 HkdfAesDemo.java
java HkdfAesDemo
```

No `--enable-preview` and no external dependencies beyond the JDK are needed. Output confirms the key type is `AES`; the program **does not print the key contents**.

### Reading Each Part of the Example

| Statement | Role | Notes |
|---|---|---|
| `new SecureRandom()` | Obtain a secure random byte source | Never replace with `Random` or `ThreadLocalRandom` for cryptographic data |
| `nextBytes(ikm)` | Generate random IKM in lab | In production use shared secret/master secret per protocol |
| `nextBytes(salt)` | Generate HKDF salt | Salt is usually non-secret; must be stored/transmitted if another party needs to derive the same key |
| `getInstance("HKDF-SHA256")` | Select HKDF with HMAC-SHA-256 | Algorithm name is in the JDK's standard list |
| `ofExtract().addIKM(...).addSalt(...)` | Declare Extract inputs | IKM/salt can be added multiple times in order if combining parts |
| `thenExpand(info, 32)` | Finalize Extract-then-Expand spec | `32` means 32 output bytes, fitting an AES-256 key |
| `deriveKey("AES", parameters)` | Derive and return `SecretKey` | Prefer preserving `SecretKey` rather than extracting bytes unnecessarily |

In a real protocol, both parties must agree on **IKM, salt, info, HKDF hash, and length**. If salt is randomly generated, it need not be secret yet must be properly stored/transmitted so the other side can reproduce the key. You cannot just send the derived AES key alone if the protocol requires the receiver to re-derive it independently.

## 5. Deriving Multiple Keys from One Shared Secret

A major HKDF use case is separating keys by purpose. Suppose two parties share an ECDH secret; instead of using one key for both encryption and authentication, derive them separately:

```java
byte[] encryptionInfo =
        "acme:chat:v1:aes-gcm".getBytes(StandardCharsets.UTF_8);

byte[] authenticationInfo =
        "acme:chat:v1:hmac-sha256".getBytes(StandardCharsets.UTF_8);

var encryptionSpec = HKDFParameterSpec.ofExtract()
        .addIKM(sharedSecret)
        .addSalt(sessionSalt)
        .thenExpand(encryptionInfo, 32);

var authenticationSpec = HKDFParameterSpec.ofExtract()
        .addIKM(sharedSecret)
        .addSalt(sessionSalt)
        .thenExpand(authenticationInfo, 32);

KDF hkdf = KDF.getInstance("HKDF-SHA256");

SecretKey encryptionKey =
        hkdf.deriveKey("AES", encryptionSpec);

SecretKey authenticationKey =
        hkdf.deriveKey("HmacSHA256", authenticationSpec);
```

This is a **code snippet** inside a method that already holds `sharedSecret` and `sessionSalt`; both variables must represent securely exchanged/established data. In protocols using AEAD such as AES-GCM, there is no need to add a separate HMAC over the same ciphertext if the design already relies on AEAD; the example only illustrates domain separation, not advice to stack multiple authentication mechanisms arbitrarily.

**Never share the same `info`** for two purposes. Different labels isolate outputs by context. In bidirectional protocols, also separate labels by send/receive direction to avoid key misuse across directions.

## 6. When to Use `deriveKey` and When to Use `deriveData`?

`KDF` offers two ways to get output:

| API | Returns | When Appropriate |
|---|---|---|
| `deriveKey(String alg, AlgorithmParameterSpec spec)` | `SecretKey` | When the result is a key for AES, HMAC, or a target algorithm |
| `deriveData(AlgorithmParameterSpec spec)` | `byte[]` | When the protocol needs raw derived bytes or material not representing a specific `SecretKey` |

Example:

```java
SecretKey key = hkdf.deriveKey("AES", parameters);
```

Prefer `deriveKey` for cryptographic keys. `SecretKey` preserves JCA's abstraction and can represent non-extractable keys. Never call `key.getEncoded()` just to log, serialize, or inspect; many providers may protect key material from export.

`deriveData` may throw `UnsupportedOperationException` if derived keying material is non-extractable. If the algorithm/provider operates on keys stored in an HSM, retrieving a raw byte array may not be supported. Also do not keep copies of byte arrays longer than needed.

## 7. How Does HKDF Differ from Password Hashing?

**Human-chosen passwords typically have low entropy**: they are predictable, reused, and vulnerable to dictionary attacks. HKDF is not built to slow down each guess; an attacker can test candidates very fast if they know the salt and protocol.

To store password hashes, use a dedicated algorithm with tunable **cost**:

- **Argon2id:** preferred choice for new systems when suitable libraries/runtimes exist; memory-hard design raising GPU/ASIC and brute-force costs.
- **scrypt:** suitable option when Argon2id is unavailable.
- **PBKDF2-HMAC-SHA-256:** option when an environment requires a FIPS-validated implementation or policy compatibility; iteration count must be set per current standards/policies and benchmarked.
- Never use fast hashes like `SHA-256(password)`, `MD5`, or custom hash compositions to store passwords. Do not select `bcrypt` for new designs when modern algorithms are available; maintain it only in legacy systems needing planned migration.

Per the actively maintained OWASP Password Storage Cheat Sheet, minimum recommended configurations for Argon2id include profiles such as `m=19 MiB, t=2, p=1`; for FIPS requirements, PBKDF2-HMAC-SHA-256 is recommended starting from `600,000` iterations. These are **reference baselines to benchmark and update per policy**, not fixed numbers for every workload or hardware profile.

### 7.1. Salt in Password Hashing

Each password record needs a **unique, random salt stored alongside the hash**. Salt does not need to be secret. It ensures two users with the same password still have different hashes and prevents reusing precomputed tables.

Information stored with a password hash typically includes:

- Algorithm name and version.
- Salt.
- Cost parameters (memory, iterations, parallelism, or work factor).
- Output hash.

When authenticating, read stored parameters, re-derive from the entered password, and compare safely. When policy upgrades, rehash upon successful login.

### 7.2. Argon2id and Java 25

`javax.crypto.KDF` in JDK 25 standardizes HKDF-SHA256/384/512; **it does not mean JDK 25 bundles Argon2id via `KDF.getInstance("Argon2id")`**. If selecting Argon2id, use a trustworthy, maintained cryptographic library supporting the right version; check hash encoding/verification, hash format, and parameter updates.

If FIPS is required, do not assume an Argon2id library satisfies it. Use an algorithm/provider/module certified for the deployment requirements.

### 7.3. PBKDF2 via JDK API When Appropriately Required

The JDK provides `SecretKeyFactory` with standard name `PBKDF2WithHmacSHA256` in suitable providers. The following example illustrates only **the PBKDF2 path**, not replacing the Argon2id recommendation for new applications unconstrained by FIPS:

```java
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.PBEKeySpec;

static byte[] derivePasswordHash(
        char[] password,
        byte[] salt,
        int iterations
) throws GeneralSecurityException {

    PBEKeySpec spec = new PBEKeySpec(
            password,
            salt,
            iterations,
            256
    );

    try {
        SecretKeyFactory factory =
                SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256");

        return factory.generateSecret(spec).getEncoded();
    } finally {
        spec.clearPassword();
    }
}
```

Illustrative invocation:

```java
SecureRandom random = new SecureRandom();
byte[] salt = new byte[16];
random.nextBytes(salt);

// Obtain iterations value from a benchmarked password-storage policy.
int iterations = configuredIterations;

byte[] passwordHash =
        derivePasswordHash(passwordChars, salt, iterations);
```

Store `passwordHash` along with `salt`, algorithm, and `iterations`. When verifying, re-derive and compare using `MessageDigest.isEqual(expectedHash, candidateHash)` instead of comparing byte arrays with operators or stopping at the first differing byte. Calling `PBEKeySpec.clearPassword()` clears the spec's internal password copy; the caller must still manage and clear its own `char[]` in `finally` after use. Never hold passwords as long-lived `String`s or write passwords/hashes to logs.

## 8. SecureRandom for Salts, Nonces, Tokens, and Key Material

`SecureRandom` is JCA's CSPRNG, generating unpredictable bytes backed by secure environment entropy. Use `new SecureRandom()` for common needs:

```java
import java.security.SecureRandom;
import java.util.Base64;

SecureRandom random = new SecureRandom();

byte[] passwordSalt = new byte[16];
random.nextBytes(passwordSalt);

byte[] tokenBytes = new byte[32];
random.nextBytes(tokenBytes);

String token = Base64.getUrlEncoder()
        .withoutPadding()
        .encodeToString(tokenBytes);
```

| Data | Use SecureRandom? | Critical Condition |
|---|---|---|
| Salt for password hash | Yes | Each password record has its own salt; store salt alongside hash |
| Salt for HKDF | Usually possible | Salt is not secret; the other side needs the exact salt to reproduce output |
| Password reset/session token | Yes | Sufficient length, expiry, single-use, safe storage/comparison |
| Nonce/IV for AES-GCM | Possible | **Must never repeat nonce with the same key**; design uniqueness management rather than relying solely on randomness |
| Independent random AES key | Possible via `KeyGenerator`/provider | Manage lifecycle, storage, rotation; never print key bytes |
| IKM used for HKDF | Only when design needs a random master secret | Typically comes from key agreement/KEM or a secret manager |

### Do Not Confuse Salt with Nonce

- **Salt** gives a derivation/hash a distinct context; usually non-secret and typically stored with the result.
- **Nonce/IV** is an encryption operation parameter; with AES-GCM, ensure **the same nonce is never repeated under the same key**. Salt does not replace nonce.
- **Token** is a secret/random value authorizing usage rights; requires sufficient entropy, expiration, and single-use mechanisms.
- **HKDF info** is a public context label, neither salt nor entropy.

Never use `java.util.Random`, `Math.random()`, or `ThreadLocalRandom` for password salts, tokens, cryptographic nonces, or keying material. Those generators lack a CSPRNG contract for security purposes.

## 9. Decision Table: Choosing the Right Tool

| Question | Choose | Do Not Choose |
|---|---|---|
| Already have shared secret from ECDH/KEM, need protocol AES/HMAC keys | **HKDF** | Password hash or random bytes untied to key agreement |
| Both parties need to derive the same key from the same shared secret and context | **HKDF with agreed salt/info** | Independent SecureRandom on each side |
| Storing login passwords | **Argon2id**; PBKDF2 when required | HKDF, plain SHA-256, decryptable encryption |
| Need a password-derived encryption key | Password-based KDF designed for passwords (Argon2id/PBKDF2 per policy) | HKDF directly on password |
| Need a fresh nonce/IV/token | **SecureRandom** and uniqueness/expiry rules | HKDF with fixed IKM or insecure Random |
| Need an independent random master key | KeyGenerator/KMS/HSM or SecureRandom per design | Using password directly as key |
| Need to split encryption/authentication keys from the same IKM | **HKDF with distinct info** | Using the same key bytes for multiple functions |

### Rules of Thumb

- **HKDF:** from an existing strong secret, produce purpose-bound subkeys.
- **Password hashing:** from a weak password, make guessing expensive.
- **SecureRandom:** create fresh unpredictable values from an entropy source.

## 10. Common Security Mistakes

| Mistake | Why It Is Wrong | How to Redesign |
|---|---|---|
| Using `HKDF-SHA256` directly on user passwords | HKDF is fast, lacks dictionary/brute-force resistance | Use Argon2id or an appropriate password KDF |
| Using `SHA-256(password)` to store passwords | Fast hash allows massive password guessing rates | Password hashing KDF with unique salt and cost |
| Using HKDF to "create entropy" from weak IKM | KDF does not add nonexistent entropy | Establish shared secret/master secret per proper protocol |
| Using the same `info` for encryption and authentication keys | Fails to separate usage domains | Use separate labels carrying protocol/version/purpose |
| Treating salt as needing secrecy | Complicates storage/transmission without protecting the actual property | Salt is usually public; keep IKM/passwords/keys secret |
| Using one system-wide password salt | Users with identical passwords get identical hashes; easy precomputation | Unique random salt per record |
| Using `Random` or `ThreadLocalRandom` for tokens | Lacks CSPRNG guarantees | Use `SecureRandom` |
| Using random nonces without uniqueness checks in AES-GCM | Repeated nonce under the same key can break AEAD security | Design counter/nonce allocation or probability bounds per standard |
| Calling `getEncoded()` and logging keys | Exposes key material | Keep `SecretKey`, never log keys/IKM |
| Reusing `HKDFParameterSpec.Builder` across threads | Builder is not thread-safe | Create a new builder per derivation |
| Deriving unnecessarily many bytes | Increases processing/storage surface and invites misuse | Request only the required key length |
| Hard-coding PBKDF2 iteration counts ignoring policy | Parameters may become outdated or too costly for current load | Follow security policy, benchmark, and store cost per hash |
| Confusing password hashing with encryption | Hashes cannot be decrypted; encryption requires key/nonce/tag | Clarify requirement: verify password vs. recover plaintext |

## 11. Testing HKDF Correctness

Tests should verify the protocol contract rather than printing keys:

1. **Reproducibility:** identical IKM, salt, info, algorithm, and length must yield identical derived material.
2. **Context separation:** changing `info` (e.g., encryption to authentication) must yield different output.
3. **Session separation:** changing IKM or salt must yield different output with negligible collision probability.
4. **Right key type:** `deriveKey("AES", ...)` returns a `SecretKey` with algorithm `AES`.
5. **Length bounds:** output length must be greater than 0 and not exceed HKDF's `255 × HashLen` limit.
6. **Provider compatibility:** verify the target provider/runtime supplies `HKDF-SHA256` or the selected algorithm.
7. **No data leaks:** logs contain no IKM, PRK, derived keys, or passwords.

Example metadata check:

```java
if (!"AES".equals(aesKey.getAlgorithm())) {
    throw new IllegalStateException("Unexpected key algorithm");
}
```

Never test by printing `aesKey.getEncoded()` to the console or committing expected secret bytes to a repository. To test cryptographic compliance, use **published RFC 5869 test vectors** in dedicated tests and check bytes in test memory, never using fixed vectors as production salt/IKM.

### Checking Provider/Algorithm

If the deployment environment uses custom providers, verify KDF availability:

```java
import javax.crypto.KDF;
import java.security.GeneralSecurityException;

static void verifyHkdfAvailable() throws GeneralSecurityException {
    KDF.getInstance("HKDF-SHA256");
}
```

Test on the **exact production JDK distribution, provider, container image, and FIPS mode**. Having an algorithm name in standard names does not guarantee every externally installed provider implements it identically.

## 12. Compatibility When Upgrading from Java 24 to Java 25 and Newer JDKs

The KDF API was previewed in Java 24 (JEP 478) and **finalized in Java 25** under JEP 510; the published API did not change. From Java 25 onward, the API can be used normally without enabling preview.

| Milestone | KDF API Status | Action |
|---|---|---|
| **JDK 24** | Preview | Code using the API requires enabling preview for that release; no longer current guidance |
| **JDK 25** | Final, JEP 510 | Remove preview flags used solely for KDF; use `KDF`/`HKDFParameterSpec` normally |
| **JDK 26/27** | API remains present from JDK 25; HKDF algorithm names remain documented | Keep final code; check provider/policy of the target runtime |

Check toolchain:

```bash
java -version
javac -version
```

Compile sample:

```bash
javac --release 25 HkdfAesDemo.java
java HkdfAesDemo
```

If source still passes `--enable-preview` solely for KDF, remove that flag when targeting Java 25+. If the project still uses **another preview feature**, the preview flag may still be needed for that part; do not confuse feature scopes.

### When Using JDK Providers or HSM/KMS

- `KDF.getInstance` selects implementations via JCA providers.
- The JDK reference implementation supplies `HKDF-SHA256`, `HKDF-SHA384`, and `HKDF-SHA512` in SunJCE.
- An HSM/KMS may manage non-extractable IKM. The `HKDFParameterSpec.Builder.addIKM(SecretKey)` API supports passing a `SecretKey` into the builder without forcing the application to read raw bytes; the provider must support that key form and operation.
- Do not call `getProviderName()` before derivation if expecting provider selection based on specific key material; the JDK documents delayed provider selection. Test derivation directly on the real runtime.

## 13. Practice Exercises

### Exercise A — Deriving an AES Key

1. Create `HkdfAesDemo.java` per Section 4.
2. Generate random 32-byte IKM and 32-byte salt in the lab.
3. Use `HKDF-SHA256`, `info=acme:orders:v1:aes-gcm-encryption`, and output length 32.
4. Verify `SecretKey.getAlgorithm()` returns `AES`.
5. Re-run the program and explain why a new salt changes the output.
6. Never print key bytes.

### Exercise B — Domain Separation

1. Keep IKM and salt fixed in a test fixture.
2. Derive two outputs with different encryption and authentication `info`.
3. Compare outputs in test memory to verify they differ.
4. Change info while keeping all other parameters fixed; explain why both parties in a protocol must agree precisely on labels.

### Exercise C — Password Storage

1. Generate a fresh salt for each password record with `SecureRandom`.
2. Design a storage record including algorithm, salt, cost parameters, and hash.
3. Use Argon2id via an appropriate library; if the lab requires built-in JDK APIs, implement PBKDF2-HMAC-SHA-256 and benchmark it.
4. Test valid/invalid passwords via a verification routine and safe comparison.
5. Explain why HKDF is unsuitable for password storage.

### Exercise D — Random Tokens and Nonces

1. Generate a 32-byte token with `SecureRandom`, URL-safe Base64 encoded.
2. Generate a 16-byte salt for password hashing.
3. Design an AES-GCM nonce rule guaranteeing non-repetition under the same key.
4. Explain why salt, nonce, token, and HKDF info cannot be used interchangeably.

**Completion criteria:** the learner accurately identifies the input type and threat model before selecting an algorithm; uses HKDF only with IKM of adequate entropy; uses a password KDF for passwords; uses SecureRandom for fresh values; and keeps keys/passwords out of logs.

## 14. Reference Sources

1. [JEP 510 — Key Derivation Function API](https://openjdk.org/jeps/510): final status in Java 25 and API design.
2. [Java SE 25 — `javax.crypto.KDF`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KDF.html): `getInstance`, `deriveKey`, `deriveData`.
3. [Java SE 25 — `HKDFParameterSpec`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.html) and [Builder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.Builder.html): Extract, Expand, `addIKM`, `addSalt`, `thenExpand`.
4. [Java SE 25 — Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/25/docs/specs/security/standard-names.html): `HKDF-SHA256`, `HKDF-SHA384`, `HKDF-SHA512`, and PBKDF2 names.
5. [Java Cryptography Architecture Reference Guide](https://docs.oracle.com/en/java/javase/25/security/java-cryptography-architecture-jca-reference-guide.html): using KDF, HKDF, and providers.
6. [Oracle Providers Documentation](https://docs.oracle.com/en/java/javase/25/security/oracle-providers.html): HKDF algorithms supplied by SunJCE.
7. [RFC 5869 — HMAC-based Extract-and-Expand Key Derivation Function](https://www.rfc-editor.org/rfc/rfc5869): HKDF Extract/Expand specification, salt, info, and output limits.
8. [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): Argon2id, scrypt, PBKDF2, and updated password storage parameters.
9. [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): Argon2 design and parameters.
10. [Java SE 27 — KDF API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/KDF.html) and [JCA Reference Guide JDK 27](https://docs.oracle.com/en/java/javase/27/security/java-cryptography-architecture-jca-reference-guide.html): confirming the KDF API continues in modern JDKs.

**Conclusion:** HKDF is for **deriving subkeys from strong keying material and binding keys to context**; password hashing is for **slowing down password guessing**; `SecureRandom` is for **generating fresh unpredictable values**. Java 25 provides a final HKDF API via `javax.crypto.KDF`, yet choosing the right algorithm still starts from the input data type and security goal, not merely from which API recently arrived in the JDK.
