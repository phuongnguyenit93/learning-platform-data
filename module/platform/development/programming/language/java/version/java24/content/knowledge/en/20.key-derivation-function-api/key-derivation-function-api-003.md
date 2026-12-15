# Creating `javax.crypto.KDF` and Selecting Algorithms and Providers

## 1. Objectives and Scope of This Lesson

In modern protocols, after a secret-agreement step (such as Diffie–Hellman, KEM, or a hybrid handshake), both parties obtain **input keying material** (IKM), which generally should not be fed directly into every cryptographic algorithm as-is. You need purpose-specific keys of exact lengths that are **isolated by usage**.

A **Key Derivation Function (KDF)** takes IKM and contextual parameters to **derive keying material**. Java provides the **`javax.crypto.KDF`** class in the Java Cryptography Architecture (JCA/JCE) to access KDF implementations via the **security providers** mechanism, in the same way `Cipher`, `Mac`, or `KeyAgreement` operate.

This lesson directly covers the **Key Derivation Function API** chapter in module `JAVA_VERSION_JAVA24`:

1. Instantiate a `KDF` object with `getInstance(...)`.
2. Choose the right algorithm: `HKDF-SHA256`, `HKDF-SHA384`, or `HKDF-SHA512`.
3. Distinguish **automatic provider selection** from **explicit selection by provider name or object**.
4. Understand **delayed provider selection** and why you should not query the provider name too early.
5. Build an example deriving an AES key via `HKDFParameterSpec` and verify error handling, compatibility, and key safety.

### Version Status: Preview in Java 24, Standard Since Java 25

| JDK | `javax.crypto.KDF` Status | Usage |
| --- | --- | --- |
| **Java 24** | **JEP 478 – Preview** | Requires `--enable-preview` at both compile time **and** runtime. |
| **Java 25** | **JEP 510 – Final** | Standardized API, keeping Java 24's syntax, **no preview flag needed**. |
| **Java 26 and newer JDKs maintaining the API** | `KDF` and `HKDFParameterSpec` remain present | Use the standard API; check supported algorithms and providers on the actual runtime. |

**Current note (11/2026):** Java 24 is an older non-LTS release past Oracle's regular update cycle. For new projects, prefer a supported JDK such as Java 25 LTS while still understanding the Java 24 preview for application upgrades. KDF differs from Java 24 features that were already final, such as Stream Gatherers or the Class-File API; preview requirements must be evaluated **per feature**.

> **Avoid conceptual confusion:** `javax.crypto.KDF` is a **key derivation API**, not a post-quantum cryptography (PQC) algorithm, does not replace `KEM`/`KeyAgreement`, and provides no security on its own if the input IKM is weak or compromised.

## 2. JCA Engine and Security Providers

In JCA, an application normally requests an **algorithm** by its standard name. A **provider** registers an implementation of that algorithm, which may be backed by software, native libraries, or dedicated hardware.

```text
             Java Application Code
                    |
       KDF.getInstance("HKDF-SHA256")
                    |
                 JCA/JCE
                    |
         list of registered providers
              /      |      \
         SunJCE    Provider B   Provider C
              \      |      /
             select implementation
                    |
          deriveKey / deriveData
                    |
           output keying material
```

**There are very different kinds of names:**

| Name | Example | Where Is It Used? |
| --- | --- | --- |
| **KDF algorithm** | `"HKDF-SHA256"` | `KDF.getInstance("HKDF-SHA256")` |
| **Security provider** | `"SunJCE"` | `KDF.getInstance("HKDF-SHA256", "SunJCE")` |
| **Resulting key algorithm** | `"AES"` | `kdf.deriveKey("AES", derivationSpec)` |

These three strings are **not interchangeable**. `"AES"` in `deriveKey` describes the output `SecretKey` type, **not** the KDF algorithm, provider, or encryption mode such as AES-GCM.

### KDF Algorithms Available in the JDK

The **Java Security Standard Algorithm Names** and **JDK Providers Documentation** for Java 24/25 list the following standard HKDF names:

| KDF Name | Underlying HMAC Function | HMAC Output Length (HashLen) | HKDF-Expand Output Limit |
| --- | --- | ---: | ---: |
| `HKDF-SHA256` | HMAC-SHA-256 | 32 bytes | Up to `255 × 32 = 8,160` bytes |
| `HKDF-SHA384` | HMAC-SHA-384 | 48 bytes | Up to `255 × 48 = 12,240` bytes |
| `HKDF-SHA512` | HMAC-SHA-512 | 64 bytes | Up to `255 × 64 = 16,320` bytes |

In Oracle/OpenJDK reference builds, **SunJCE** provides these implementations. **Do not** assume every JDK distribution, FIPS mode, or HSM supports all three: always verify the actual provider.

**Algorithm selection tip:** `HKDF-SHA256` is the common choice when the protocol does not mandate another hash and the IKM has appropriate entropy. If a protocol or security profile specifies `HKDF-SHA384`/`HKDF-SHA512`, follow that exact specification; do not swap the digest simply because the maximum byte output is larger. Consistency between both endpoints of a protocol matters more than assuming "SHA-512 is always better."

## 3. Creating `KDF` with `getInstance(...)`

### 3.1. Letting JCA Select the Provider (Recommended Default)

```java
import javax.crypto.KDF;

KDF kdf = KDF.getInstance("HKDF-SHA256");
```

This statement is placed inside a method that can throw `NoSuchAlgorithmException`. It requests a **`KDF` engine** for the algorithm name `HKDF-SHA256` and does **not** derive a key immediately. An `AlgorithmParameterSpec` must be supplied afterward when calling `deriveKey(...)` or `deriveData(...)`.

**Advantage:** the JVM can select the most suitable provider based on JCA configuration and the **input keying material**. This is the default choice for cross-platform applications unless security policy or hardware integration requires a specific provider.

### 3.2. Specifying a Provider by Name

```java
KDF kdf = KDF.getInstance("HKDF-SHA256", "SunJCE");
```

Do this only after confirming that **`SunJCE` is registered and actually supports the algorithm**. If the provider name does not exist, this throws `NoSuchProviderException`; if the provider exists but does not support the algorithm, it throws `NoSuchAlgorithmException`.

**Trade-off:** pinning a provider prevents the application from dispatching to another provider suited for an HSM/PKCS#11 device or another JVM distribution. Developers should not hardcode a specific provider merely because it appeared in a tutorial example.

### 3.3. Specifying a `Provider` Object

```java
import java.security.Provider;
import java.security.Security;

Provider provider = Security.getProvider("SunJCE");
if (provider == null) {
    throw new IllegalStateException("Provider SunJCE is not present on this JVM");
}
KDF kdf = KDF.getInstance("HKDF-SHA256", provider);
```

The benefit of this overload is that an application already holding a `Provider` instance can pass it directly without looking it up again by string name. It also **restricts** implementation selection to that provider. This example only illustrates syntax; in production code, consider automatic selection first.

### 3.4. Initialization Parameters `KDFParameters`

In addition to the overloads above, `KDF.getInstance` has overloads accepting `KDFParameters`:

```java
// Illustrative API signatures:
KDF.getInstance(String algorithm, KDFParameters parameters);
KDF.getInstance(String algorithm, KDFParameters parameters,
                String providerName);
KDF.getInstance(String algorithm, KDFParameters parameters,
                Provider providerObject);
```

In practice, these are **API documentation signatures**, not standalone valid calls inside a method since `algorithm`/`parameters` variables are not declared here. `KDFParameters` is for **parameters needed when creating the KDF engine** as required by the algorithm/provider; `HKDFParameterSpec` is an **`AlgorithmParameterSpec` for a single derivation** and is passed to `deriveKey`/`deriveData`. **Do not confuse these two parameter levels.**

For standard HKDF in SunJCE, `KDF.getInstance("HKDF-SHA256")` suffices; all IKM, salt, info, and output length belong in `HKDFParameterSpec` during the derive step. Do not call `getInstance("HKDF-SHA256", null)` without a cast: an uncast `null` call is **ambiguous** among the `String`, `Provider`, and `KDFParameters` overloads.

## 4. Why Can Provider Selection Be Delayed?

A distinctive feature of `KDF` is **delayed provider selection**.

```text
No provider specified:

KDF.getInstance("HKDF-SHA256")
          |
          | Final provider not yet locked
          v
Build HKDFParameterSpec from IKM / salt / info
          |
          v
kdf.deriveKey("AES", spec)
          |
          | Inspect which provider accepts
          | algorithm, parameters, and key material
          v
Provider selected; immutable on this KDF object
```

The Javadoc specifies that when `getInstance` has **no explicit provider**, the JVM may **wait until `deriveKey` or `deriveData`** to select a provider. The reason is that a provider matching the algorithm name might **not be able to handle the key material** of a particular call—for example, a **non-extractable** key inside a hardware device.

This process checks **registered security providers** in priority order, selecting the first provider that **supports the algorithm name, initialization parameters, and keying material**. On the reference JDK, the security property `jdk.security.provider.preferred` can also make the selection order for a **specific algorithm** differ from the order returned by `Security.getProviders()`.

### Pitfall: Calling `getProviderName()` Too Early

```java
KDF kdf = KDF.getInstance("HKDF-SHA256");

// Avoid doing this before derive if provider selection depends on key material:
String chosenTooEarly = kdf.getProviderName();

// At this point, the provider is already chosen; if the first provider
// cannot handle specialized IKM (such as an HSM key), derive may fail.
```

**`getParameters()` can also trigger early provider selection.** Once a provider has been selected, it cannot be changed for that `KDF` instance.

**Practical rule:** When using automatic provider selection:

1. Call `getInstance("HKDF-SHA256")`.
2. Prepare the complete `HKDFParameterSpec`.
3. Call `deriveKey(...)` or `deriveData(...)`.
4. **After it succeeds**, call `getProviderName()` to log which provider actually handled the operation.

**When must you specify a provider explicitly?** When the protocol, enterprise policy, FIPS evaluation, HSM hardware, or audit rules require pinning the provider. In that case, **verify the provider's compatibility and certification** against the exact policy; specifying `"SunJCE"` **does not automatically prove FIPS compliance**.

## 5. Complete Example: HKDF-SHA256 Creating an AES-256 Key

A standard KDF involves two steps per **RFC 5869**:

```text
       IKM (input secret) + salt
                    |
                HKDF-Extract
                    |
          PRK (pseudorandom key)
                    |
            HKDF-Expand(info, 32)
                    |
             32 bytes of keying material
                    |
           SecretKey named AES
```

In this example, `IKM` is **generated by `SecureRandom` for demonstration**, whereas a real system normally obtains IKM from an authenticated **key agreement/KEM** process or a secret source with proper entropy. `salt` is an optional public value making extraction more robust, and `info` is context that **separates the derivation purpose**.

Create **`KdfProviderDemo.java`**:

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.Provider;
import java.security.SecureRandom;
import java.security.Security;
import java.security.spec.AlgorithmParameterSpec;
import java.util.Arrays;
import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.HKDFParameterSpec;

public class KdfProviderDemo {
    private static final String KDF_ALGORITHM = "HKDF-SHA256";

    private static void printKdfProviders() {
        System.out.println("Available KDF services on runtime:");
        for (Provider provider : Security.getProviders()) {
            for (Provider.Service service : provider.getServices()) {
                if ("KDF".equalsIgnoreCase(service.getType())) {
                    System.out.println("  provider=" + provider.getName()
                            + ", algorithm=" + service.getAlgorithm());
                }
            }
        }
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        SecureRandom random = new SecureRandom();
        byte[] ikm = new byte[32];
        byte[] salt = new byte[32];
        random.nextBytes(ikm);
        random.nextBytes(salt);

        byte[] info = "app/session/encryption/aes-gcm/v1"
                .getBytes(StandardCharsets.UTF_8);

        try {
            printKdfProviders();

            // Let JCA choose the provider based on algorithm and key material.
            KDF auto = KDF.getInstance(KDF_ALGORITHM);

            AlgorithmParameterSpec spec = HKDFParameterSpec.ofExtract()
                    .addIKM(ikm)
                    .addSalt(salt)
                    .thenExpand(info, 32); // 32 bytes for AES-256

            SecretKey aesKey = auto.deriveKey("AES", spec);

            // Query provider AFTER derive to preserve delayed selection.
            System.out.println("KDF algorithm: " + auto.getAlgorithm());
            System.out.println("Selected provider: "
                    + auto.getProviderName());
            System.out.println("Result key: "
                    + aesKey.getAlgorithm());
            // Intentionally do NOT print SecretKey or getEncoded() to logs.

            // Example specifying an explicit provider, if SunJCE is present.
            Provider sunJce = Security.getProvider("SunJCE");
            if (sunJce != null
                    && sunJce.getService("KDF", KDF_ALGORITHM) != null) {
                KDF explicit = KDF.getInstance(KDF_ALGORITHM, sunJce);
                SecretKey aes2 = explicit.deriveKey("AES", spec);
                System.out.println("Explicit provider: "
                        + explicit.getProviderName());
                System.out.println("Second key: "
                        + aes2.getAlgorithm());
            } else {
                System.out.println(
                        "SunJCE does not provide HKDF on this JVM; skipping.");
            }
        } finally {
            // Best-effort cleanup of source arrays.
            // Copies inside spec / SecretKey and provider are not
            // guaranteed to be erased by this operation.
            Arrays.fill(ikm, (byte) 0);
            Arrays.fill(salt, (byte) 0);
        }
    }
}
```

### Compiling and Running on JDK 24

```bash
java -version
javac -version
javac --enable-preview --release 24 KdfProviderDemo.java
java --enable-preview KdfProviderDemo
```

**You must use a JDK 24 compiler and runtime** to reproduce Java 24's preview status. During compilation, `javac` may warn about using a preview feature—that warning is expected under **JEP 478**.

On **Windows PowerShell**, you can run each command identically because there are no Bash line-continuation characters. On JDK 25 or newer releases with the standard API, such as Java 25:

```bash
javac --release 25 KdfProviderDemo.java
java KdfProviderDemo
```

**No `--enable-preview` is needed for `KDF` on JDK 25+.** Do not run `javac --release 24 --enable-preview` with a JDK 25 compiler to compile a "preview from an older release": preview only applies to the version of the compiler currently running.

### Expected Output — No Secrets Printed

Sample output shows **metadata**, not key material:

```text
Available KDF services on runtime:
  provider=SunJCE, algorithm=HKDF-SHA256
  provider=SunJCE, algorithm=HKDF-SHA384
  provider=SunJCE, algorithm=HKDF-SHA512
KDF algorithm: HKDF-SHA256
Selected provider: SunJCE
Result key: AES
Explicit provider: SunJCE
Second key: AES
```

Actual **provider lists and order may vary**, or the SunJCE branch may be skipped. Because `ikm` and `salt` are random, **key bytes vary across runs**, while the metadata above reveals no keys. Never use `System.out.println(Arrays.toString(aesKey.getEncoded()))`, write secrets to logs, commit test keys, or use hardcoded IKM in production.

## 6. Choosing `deriveKey` or `deriveData`?

Both methods perform **derivation**, but their output representations differ:

| API | Result | When to Use |
| --- | --- | --- |
| `deriveKey("AES", spec)` | `SecretKey` labeled with algorithm `AES` | When the result goes directly to `Cipher`, key APIs, or a hardware provider. |
| `deriveData(spec)` | `byte[]` containing raw keying material | When the protocol truly requires bytes for framing/further processing and policy permits export. |

Additional snippet, **placed inside a method using `spec` created as in Section 5**:

```java
byte[] raw = KDF.getInstance("HKDF-SHA256").deriveData(spec);
try {
    System.out.println("Derived byte count: " + raw.length);
} finally {
    Arrays.fill(raw, (byte) 0);
}
```

With the `spec` above, `raw.length` is **32**, without printing its contents. `deriveData` may throw `UnsupportedOperationException` if keying material created by the provider is **non-exportable** (e.g., an HSM).

**Advice:** If the protocol only needs a `SecretKey` for encryption, prefer **`deriveKey`** and avoid forcing raw bytes out. `SecretKey.getEncoded()` can return `null` for non-exportable keys, so **do not rely on it** to validate length or correctness across all key types. `thenExpand(info, 32)` already requests 32 bytes; receiving code should validate algorithm/size according to its own contract.

## 7. Choosing Algorithms Based on Security Requirements

### 7.1. HKDF Is for High-Entropy IKM, Not Password Hashing

`HKDF-SHA256` is designed for **key material with cryptographic entropy**, such as a shared secret after key agreement. It is **not** a *password stretching* function.

**Do not use**:

```java
// NOT RECOMMENDED: weak user passwords lack sufficient entropy.
// KDF.getInstance("HKDF-SHA256").deriveKey(
//     "AES", HKDFParameterSpec.ofExtract()
//         .addIKM(password.getBytes(StandardCharsets.UTF_8))
//         .thenExpand(info, 32));
```

For user passwords, consider **Argon2id** (via an appropriately reviewed/vetted implementation) or **PBKDF2WithHmacSHA256** in environments requiring JCA/FIPS compatibility, configuring iteration counts, salts, and upgrade policies per current security guidance. **JDK 24/25 does not automatically include `KDF.getInstance("Argon2id")`** just because the `KDF` API is extensible across algorithms.

### 7.2. Choosing Salt and Info for the Right Purpose

- **IKM:** keep secret, ensure sufficient entropy; obtain from a CSPRNG, authenticated key agreement, or properly managed key source.
- **Salt:** use a salt as appropriate to the protocol; in HKDF, salt need not be secret and may be transmitted/stored publicly if the same key must be re-derived. `SecureRandom` is a sensible source when the protocol does not specify a fixed value. Both sides need the **same salt** to reproduce the same output.
- **Info:** public context string for **domain separation**, e.g., `"app/session/encryption/aes-gcm/v1"` distinct from `"app/session/mac/hmac/v1"`. Different `info` normally produces a different key even when IKM/salt match.
- **Length:** `thenExpand(info, 32)` produces **32 bytes**; for `AES`, this is AES-256 key length. `HKDF-Expand` forbids outputs larger than **255 × HashLen**, and length must be positive.
- **Do not confuse roles:** HKDF `salt` is not an AES-GCM nonce/IV. If encrypting afterward with AES-GCM, you still need a **proper nonce, never repeated under the same key**, and proper tag verification.

### 7.3. KDF Does Not Replace Protocol Security

A KDF **does not authenticate** the peer, does not prevent MITM attacks on an unauthenticated handshake, does not sign data, does not conceal an exposed key, and does not turn a weak shared secret into fresh entropy. In post-quantum cryptography systems, KDF is the **key-material combining/derivation step** following an appropriate KEM/key agreement; using HKDF alone does not make an application "post-quantum secure."

When compliance requirements apply (FIPS, HSM, hardware-backed keys), evaluate the provider/JDK/algorithm/deployment policy as **a complete combination**, not merely the name `HKDF-SHA256`.

## 8. Discovering Providers and Services at Runtime

The provider list depends on the Java distribution, `java.security` configuration, installed providers, and hardware.

```java
import java.security.Provider;
import java.security.Security;

for (Provider provider : Security.getProviders()) {
    for (Provider.Service service : provider.getServices()) {
        if ("KDF".equalsIgnoreCase(service.getType())) {
            System.out.printf("%s → %s%n",
                    provider.getName(), service.getAlgorithm());
        }
    }
}
```

This snippet represents **code inside a method** and is implemented completely in `printKdfProviders()` in Section 5.

**Three distinct layers to verify:**

1. **Does the provider exist?** `Security.getProvider("SunJCE") != null`.
2. **Does the provider advertise the KDF algorithm?** `provider.getService("KDF", "HKDF-SHA256") != null`.
3. **Can the provider actually process the required IKM/spec?** Instantiate `KDF` and run `deriveKey(...)`/`deriveData(...)` with a **non-sensitive representative test input** matching the target environment (e.g., an HSM with a test key).

The second check **does not suffice** to prove the third, especially when keys live inside an HSM and cannot be exported. If only standard software support is needed, use automatic provider selection and record the provider name **after derivation succeeds**.

### When Must a Provider Be Pinned?

| Requirement | Recommendation | Risks to Evaluate |
| --- | --- | --- |
| Standard Java application | `KDF.getInstance("HKDF-SHA256")` | Relies on the provider list configured at runtime. |
| HSM/PKCS#11 integration | Prefer a provider capable of handling **token-resident keys**, via automatic selection or explicit pinning as required | Software providers may fail on non-extractable keys; `deriveData` may be unavailable. |
| System mandating a specific provider | `KDF.getInstance(algorithm, providerName/providerObject)` | Device, certifications, and provider build must match the environment; no automatic fallback. |
| CI across multiple vendors/JDKs | Automatic selection verified in smoke tests | Provider lists and priority orders may differ. |
| Audit requiring the executing provider | Record `getProviderName()` **after** derive | Never log key bytes, IKM, sensitive salt, or the full `AlgorithmParameterSpec`. |

## 9. Handling Common Errors

| Error / Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `KDF is a preview API and is disabled by default` on JDK 24 | Missing `--enable-preview` at compile/run time | Use `javac --enable-preview --release 24 ...` and `java --enable-preview ...` on JDK 24. |
| `cannot find symbol: KDF` | Compiler older than JDK 24, or lower `--release` | Check `java/javac -version` and toolchain; target an appropriate JDK. |
| `NoSuchAlgorithmException` on `getInstance(...)` | No provider advertises the KDF name, or wrong algorithm name | Inspect `Security.getProviders()` and standard names `HKDF-SHA256/384/512`. |
| `NoSuchProviderException` on `getInstance(alg, "SunJCE")` | Named provider is not registered | Check `Security.getProvider("SunJCE")`; avoid hardcoding unnecessarily. |
| `NoSuchAlgorithmException` when pinning provider | Provider exists but does not support the requested algorithm | Check `provider.getService("KDF", algorithm)`; select an appropriate provider. |
| `InvalidAlgorithmParameterException` at derive | Invalid output length, incompatible HKDF spec/IKM, or parameter rejected by provider | Verify `thenExpand`, hash length, IKM, salt, info, and provider contract. |
| `UnsupportedOperationException` on `deriveData` | Result is not permitted to export as `byte[]` | Use `deriveKey` when the target API accepts `SecretKey`; check token/HSM policy. |
| Failure at derive after calling `getProviderName()` early | Accidentally locked provider before seeing key material | Create a new `KDF` and call derive before querying the provider, or pin the key-supporting provider. |
| Changing provider name breaks code when switching JDK vendors | Pinned `SunJCE` in code incompatible with another runtime | Prefer automatic selection; pin only for explicit deployment requirements. |
| `getEncoded()` returns `null` | Non-extractable key from a hardware provider | Do not depend on raw key bytes in logic; pass `SecretKey` to compatible crypto APIs. |
| Sharing one `KDF` across virtual threads causes failures | `KDF` is not guaranteed thread-safe | Create a separate `KDF` instance per task or synchronize per provider documentation. |
| Using HKDF to store passwords | HKDF has no brute-force slowdown mechanism | Use an appropriate password hashing/KDF algorithm like Argon2id or PBKDF2 per policy. |

## 10. Testing and Upgrading Across JDKs

### 10.1. Minimum Test Matrix

| Scenario | Expected Outcome |
| --- | --- |
| JDK 24 + preview flags, `HKDF-SHA256` | `deriveKey("AES", spec)` succeeds when a provider supports it. |
| JDK 25 without preview flags, same demo | Succeeds using the finalized `KDF` API. |
| `HKDF-SHA384` and `HKDF-SHA512` | Selects the right algorithm if a provider exposes the service. |
| Pinning `SunJCE` on the reference runtime | Succeeds if the provider has the requested KDF service. |
| Non-existent provider name | `NoSuchProviderException`. |
| Non-existent algorithm | `NoSuchAlgorithmException`. |
| Testing HSM-specific key material | Succeeds only when the chosen provider supports that material. |
| Identical IKM, salt, info, hash, and output length | HKDF output is **deterministic** for identical inputs (use test vectors). |
| Different `info` or `salt` | Output values differ; verifies domain separation. |
| Two threads accessing the same `KDF` | Do not assume safety without provider guarantees. |

### 10.2. Verify Against RFC 5869 Rather Than "Arbitrary Strings"

To ensure an implementation works properly, use the **official RFC 5869 test vectors**, especially for SHA-256. A test should not merely call `deriveKey` and check `!= null`: it should verify bytes cleanly within **test scope** against standard outputs (test vectors are public data, not production keys). With real secret data, **never** save secrets into snapshots, log files, or CI artifacts.

### 10.3. Integrating with Other Security Components

- After **KeyAgreement** or **KEM**, obtain the IKM per protocol and derive a `SecretKey` via HKDF. For systems using ML-KEM/TLS hybrid or other PQC schemes, follow the corresponding **secret-combining specification**.
- When `Cipher` uses `AES/GCM/NoPadding`, supply the AES key and nonce/IV per AES-GCM rules. **Never assume** HKDF allocates nonces on its own.
- For hardware-backed keys, prefer a provider handling the key material on-device, avoiding forcing raw IKM export into the JVM merely to use HKDF via a software provider.
- Verify derivation capability, lengths, and all providers in the actual deployment environment, not only on a developer laptop.

### 10.4. Pre-Deployment Checklist

- [ ] Confirm version: **JDK 24 = preview**, **JDK 25+ = standard API**.
- [ ] Use exact names `HKDF-SHA256`/`HKDF-SHA384`/`HKDF-SHA512` per protocol.
- [ ] Prefer `KDF.getInstance(algorithm)` and **delayed provider selection** when an explicit provider is unnecessary.
- [ ] If pinning a provider is required, verify provider registration, algorithm support, and actual key material.
- [ ] Do not call `getProviderName()`/`getParameters()` before derive when key-dependent selection is desired.
- [ ] Distinguish `KDFParameters` at engine creation from `HKDFParameterSpec` at derivation.
- [ ] Use high-entropy IKM with proper salt and info; never use HKDF instead of password hashing.
- [ ] Do not log IKM/SecretKey bytes; wipe sensitive arrays best-effort while recognizing internal copies remain.
- [ ] Do not share `KDF` across threads unless the provider guarantees thread safety.
- [ ] Test with RFC 5869 test vectors and validate on the target JDK/provider.

## Official Documentation Still Applicable

1. [OpenJDK — JEP 478: Key Derivation Function API (Preview)](https://openjdk.org/jeps/478): preview release of `javax.crypto.KDF` in Java 24.
2. [OpenJDK — JEP 510: Key Derivation Function API](https://openjdk.org/jeps/510): finalized API since Java 25, unchanged from preview.
3. [Oracle Java SE 24 — `javax.crypto.KDF`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/KDF.html): `getInstance` overloads, provider selection, `deriveKey`, `deriveData`, thread safety, and exceptions.
4. [Oracle Java SE 24 — `HKDFParameterSpec`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.html): `ofExtract`, `addIKM`, `addSalt`, `thenExpand`, and `expandOnly`.
5. [Oracle Java SE 25 — `KDF`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KDF.html), [`HKDFParameterSpec`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.html): documentation for the finalized API.
6. [Oracle Java SE 24 — JDK Providers Documentation](https://docs.oracle.com/en/java/javase/24/security/oracle-providers.html): `SunJCE` support for HKDF-SHA256/384/512 and why providers should not be pinned unnecessarily.
7. [Oracle Java SE 24 — Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/24/docs/specs/security/standard-names.html): standard KDF names.
8. [Oracle Java SE 25 — JCA Reference Guide](https://docs.oracle.com/en/java/javase/25/security/java-cryptography-architecture-jca-reference-guide.html): `HKDF-Extract/Expand` and JCA integration.
9. [IETF — RFC 5869: HMAC-based Extract-and-Expand Key Derivation Function](https://www.rfc-editor.org/rfc/rfc5869): HKDF algorithm and standard test vectors for verification.
