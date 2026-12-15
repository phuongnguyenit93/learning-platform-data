# Configuring the AES-CTS Variant for SunPKCS11 When Supported by Native Providers

## 1. Context: why specify CS1, CS2, or CS3?

In Java, cryptographic applications typically invoke `javax.crypto.Cipher` with a **transformation** such as `AES/GCM/NoPadding` or `AES/CTS/NoPadding`. The actual operations are executed by a **JCA/JCE provider**. With `SunJCE`, operations mainly run in Java software; with `SunPKCS11`, Java acts as a **bridge** to a **native PKCS #11 library** for a hardware device/token or a software PKCS #11 implementation.

**AES-CTS** is AES in CBC mode with *Ciphertext Stealing* so that messages not divisible by the block size can be encrypted **without making the ciphertext longer than the plaintext**. NIST standardizes three variants: **CBC-CS1**, **CBC-CS2**, and **CBC-CS3**. They **do not necessarily produce identical ciphertext** for the same key, IV, and plaintext: the difference lies in how parts of the final ciphertext blocks are ordered.

Starting in **JDK 24**, **JDK-8330842** adds `CKM_AES_CTS` support to `SunPKCS11` **when the native PKCS #11 library actually supports that mechanism**. Because PKCS #11 does not self-declare which of **CS1/CS2/CS3** every vendor implements, Java adds the configuration property:

```properties
cipherTextStealingVariant = CS1
```

The value must be **the variant used by the native library**, **not** an option asking Java to change the ciphertext format it returns. **SunPKCS11 returns and accepts data using the CS3 convention** for compatibility with **SunJCE and Kerberos**, automatically converting the data if the backend uses CS1 or CS2.

This is the lesson **“Configuring the AES-CTS Variant for SunPKCS11 When Supported by Native Providers”** in the **JDK 24 Security Configuration** chapter of module **JAVA_VERSION_JAVA24**. Its goal is to understand **activation conditions**, configure and verify the exact provider, detect incompatibilities, and choose appropriate encryption approaches for systems running newer JDKs.

> **Currency as of 2026-11-29:** This is a **stable SunPKCS11 capability since Java 24**, not a preview feature, and **remains documented in the Oracle JDK 27 PKCS#11 Reference Guide**. For a **non-NSS** native library, if `cipherTextStealingVariant` is omitted, SunPKCS11 **disables the `CKM_AES_CTS` mechanism**, even if the library reports supporting it. **NSS** is the exception: SunPKCS11 knows NSS uses **CS1**, so the property is not required to infer its variant. **Do not** enable CS1/CS2/CS3 by guessing, and do not use AES-CTS for a new protocol if an **AEAD** mode like AES-GCM meets requirements, because **CTS protects confidentiality only and does not authenticate integrity**.

Primary sources: [JDK 24 Release Notes — JDK-8330842](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html), [Oracle JDK 24 PKCS#11 Reference Guide](https://docs.oracle.com/en/java/javase/24/security/pkcs11-reference-guide1.html), [Oracle JDK 27 PKCS#11 Reference Guide](https://docs.oracle.com/en/java/javase/27/security/pkcs11-reference-guide1.html), [NIST SP 800-38A Addendum](https://csrc.nist.gov/pubs/sp/800/38/a/sup/final).

## 2. Understanding the four layers: Java transformation, SunPKCS11, native PKCS #11, and token

```mermaid
flowchart TD
    A[Application: Cipher AES/CTS/NoPadding] --> B[Configured SunPKCS11 provider]
    B --> C{Native token has CKM_AES_CTS?}
    C -->|No| D[CTS not provided via token]
    C -->|Yes| E{Native variant known?}
    E -->|CS1 / CS2 / CS3 in config| F[Convert to Java CS3 convention]
    E -->|NSS recognized as CS1| F
    E -->|Unknown, not NSS| G[CKM_AES_CTS is disabled]
    F --> H[Native PKCS#11 Encrypt / Decrypt]
    H --> I[CS3-format ciphertext at Java boundary]
```

There are **four separate conditions** for an application to actually use AES-CTS through a token:

1. The JDK includes **`jdk.crypto.cryptoki`/SunPKCS11**, and the provider is configured and able to load the native library.
2. The native library and selected slot/token **support the `CKM_AES_CTS` mechanism** with the required capabilities.
3. Java knows the **exact backend variant CS1/CS2/CS3** (or identifies it as NSS).
4. The AES key and token policy permit **`CKA_ENCRYPT`/`CKA_DECRYPT`** with the desired algorithm, key length, and mechanism.

Conditions 1–3 allow the provider to **register the `Cipher` service**, yet **do not guarantee condition 4**. `Cipher.getInstance(...)` succeeding **does not prove** the HSM can actually encrypt a message. You must test with an **actual key accepted by the token**.

**Do not confuse SunPKCS11 with SunJCE:** the JDK shipping SunPKCS11 **does not mean it bundles a native PKCS #11 library** or an HSM. The `.so`/`.dll`/`.dylib` library, token, and supported mechanisms are supplied by the **vendor/environment**.

## 3. Three CBC-CS variants per NIST

### 3.1. Comparing CS1, CS2, and CS3

| Characteristic | CBC-CS1 | CBC-CS2 | CBC-CS3 |
| --- | --- | --- | --- |
| Main effect | Keeps the stolen block portion before the final full ciphertext block | Swaps the last two parts **when plaintext has an incomplete final block** | **Always** swaps the last two parts when possible, even when plaintext is block-aligned |
| When plaintext has a partial final block | Differs from CS2/CS3 in ordering of the last two parts | Same ordering rule as CS3 | Same ordering rule as CS2 |
| When plaintext is block-aligned (at least two blocks) | Compatible with ordinary CBC | Compatible with ordinary CBC | **May differ from** CBC because it still swaps the last two blocks |
| SunPKCS11 Java boundary | Converts backend CS1 to **CS3** | Converts backend CS2 to **CS3** | No variant conversion needed |
| Config value | `CS1` | `CS2` | `CS3` |

NIST SP 800-38A Addendum defines all three algorithms such that **the input is at least one block long**, and **`len(ciphertext) == len(plaintext)`**. For AES, the **block size is 16 bytes**, regardless of whether the key is 16, 24, or 32 bytes. Some backends/tokens may impose their own length restrictions with `CKM_AES_CTS`, so the application must test boundary lengths `16/17/31/32/33` bytes on the target backend.

**Crucial detail about CS3:** Do not assume two backends both labeled “AES-CBC-CTS” produce identical ciphertext simply because the data length is a multiple of 16. With **CS3 and at least two blocks of data**, the swap at the end still happens; this affects interoperability, especially when migrating from CBC or a CTS library that did not specify its variant.

### 3.2. CTS preserves length, not authenticity

```text
Plaintext length L >= 16 bytes
       │ AES-CBC + ciphertext stealing (CS1 / CS2 / CS3)
       ▼
Ciphertext length L bytes

DOES NOT inherently provide an authentication tag or detect ciphertext tampering.
```

- `AES/CTS/NoPadding` **is not ECB** or CTR and **is not** `AES/GCM/NoPadding`.
- CTS handles a partial final block by “borrowing” bytes from ciphertext blocks; it does **not** add PKCS#5/PKCS#7 padding like CBC/PKCS5Padding.
- To prevent leaking data patterns, an appropriate **16-byte IV** is required; **never reuse IVs arbitrarily with the same key**. Manage IVs/nonces strictly per protocol.
- CTS **does not resist deliberate tampering**. If a system uses CTS for compatibility standards, separate **integrity/authentication** per a reviewed design is needed (for example, an independent MAC with a separate key covering metadata). For new designs, prefer **AES-GCM/ChaCha20-Poly1305** when supported by the token/provider and permitted by protocol.
- `AES-128`/`AES-192`/`AES-256` denote **key sizes** (16/24/32 bytes), **not block sizes**. All still have a **16-byte block**.

## 4. Configuring `cipherTextStealingVariant`: right meaning and right place

### 4.1. Sample SunPKCS11 configuration file

Suppose you have a vendor PKCS #11 library on Linux and the manufacturer **confirms `CKM_AES_CTS` uses CBC-CS1**. A **standalone** configuration file such as `/etc/myapp/pkcs11-cts.cfg` can contain:

```properties
name = VendorCTS
library = /opt/vendor/lib/libpkcs11.so
slotListIndex = 0
cipherTextStealingVariant = CS1
```

**All paths, names, and slots above are placeholders only, not real library locations.** On Windows, choose the appropriate native DLL path; on macOS, it may be a dylib. `library` must point to the **native PKCS #11 implementation**, not the JDK's `libj2pkcs11.so` or a JAR.

| Property | Meaning | Notes |
| --- | --- | --- |
| `name` | Instance name; the Java provider typically displays `SunPKCS11-VendorCTS` | Keep the name stable for easier configuration/observability tracking |
| `library` | Absolute path to the native PKCS #11 library | Matches OS/CPU, vendor, and access permissions |
| `slotListIndex` | Index in the PKCS #11 slot list, `0` for the first slot | Distinct from `slot` (**slot ID**); do not specify both simultaneously |
| `cipherTextStealingVariant` | Variant **implemented by the native library** | Only `CS1`, `CS2`, or `CS3`; do not infer from Java-side preference |

If the vendor confirms the backend uses **CS2** or **CS3**, only change the last line to:

```properties
cipherTextStealingVariant = CS2
# or: cipherTextStealingVariant = CS3
```

Do not put both values in the same file. **One provider instance is configured for one native library/slot**, and the variant value must match that reality. If multiple tokens with different implementations are needed, create **multiple provider instances** with matching configurations.

### 4.2. The NSS exception

Oracle JDK 24/27 documentation notes that **NSS (Network Security Services)** is recognized by SunPKCS11 as implementing **`CKM_AES_CTS` with CS1**, so Java can apply the **CS1 → CS3** conversion even if you **do not declare `cipherTextStealingVariant`**.

**Do not apply the NSS exception to every implementation with an NSS-like name or repackaged by another vendor.** Verify that the native library and NSS configuration are actually recognized properly, then test encryption/decryption. Using NSS does not automatically guarantee `CKM_AES_CTS` is present on the token or allowed by policy.

### 4.3. What to do when the native variant is unknown?

**Do not test `CS1`, `CS2`, and `CS3` in turn on production data and pick whichever “looks plausible”.** Encrypted data without a MAC/tag can decrypt to arbitrary bytes with no reliable way to verify it is the true plaintext.

Instead:

1. Read vendor documentation on **`CKM_AES_CTS`** and NIST variants; request written confirmation or a test vector with key, IV, and plaintext.
2. Inspect the native library, firmware/HSM version, slot, mechanism information, and policies on a **test token**.
3. If uncertain, **keep `CKM_AES_CTS` disabled** per SunPKCS11's safe default (except for recognized NSS).
4. Where possible, replace the application flow with an **AEAD** mode under a standardized protocol instead of enabling CTS with an unverified variant.

## 5. Transformations supported since JDK 24

Oracle lists four `Cipher` names that can map to **`CKM_AES_CTS`**:

| Java transformation | Key condition | Mechanism |
| --- | --- | --- |
| `AES/CTS/NoPadding` | 128/192/256-bit AES per policy/provider | `CKM_AES_CTS` |
| `AES_128/CTS/NoPadding` | 128-bit AES key | `CKM_AES_CTS` |
| `AES_192/CTS/NoPadding` | 192-bit AES key | `CKM_AES_CTS` |
| `AES_256/CTS/NoPadding` | 256-bit AES key | `CKM_AES_CTS` |

**At the Java boundary, all four use the CTS/CS3 convention.** Names with `128/192/256` suffixes clarify key length by algorithm; they do **not** select `CS1`, `CS2`, or `CS3`. `Cipher.getInstance("AES/CS1/NoPadding")` **is not** a variant-selection mechanism described by Oracle.

**Use the full form `AES/CTS/NoPadding`.** `Cipher.getInstance("AES")` may pick different default modes/paddings across providers (for example ECB/PKCS5Padding), unsuitable for a system requiring CTS. Encryption and decryption must use the **exact same transformation, key, IV, and format**.

### 5.1. Practical provider conditions

`CKM_AES_CTS` is registered in SunPKCS11 **only when** the native implementation and configuration allow it. Even though the JDK documentation lists the algorithm names, runtime may still throw:

- `NoSuchAlgorithmException`/`NoSuchPaddingException` if the service is not provided.
- `InvalidKeyException` if the AES key is invalid or disallowed by the HSM.
- `InvalidAlgorithmParameterException` if the IV/parameters are inappropriate.
- `IllegalBlockSizeException` or other provider errors if the input fails length constraints.
- `ProviderException`/native PKCS#11 errors if the token encounters session, slot, firmware, or library errors.

**Listed in the manual ≠ proven supported on a real token.** Results must be verified on the actual HSM/vendor build and real keys.

## 6. Properly registering SunPKCS11 with `Provider.configure`

SunPKCS11 resides in module **`jdk.crypto.cryptoki`**. It can be configured in `conf/security/java.security` for a JDK installation or **configured per application**. In production, avoid editing the global JDK if only one service needs a specific provider; the application can load configuration at startup from a deployed path.

### 6.1. Java 24 example to probe provider and CTS mechanism

Create `Pkcs11CtsProbe24.java`. It **creates no secret keys, performs no encryption, and makes no HSM data calls**; its purpose is to confirm the config file parses, the provider instantiates, and the `Cipher` service is present:

```java
import java.security.Provider;
import java.security.Security;
import javax.crypto.Cipher;

public class Pkcs11CtsProbe24 {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            System.err.println("Usage: java Pkcs11CtsProbe24 /path/to/pkcs11-cts.cfg");
            System.exit(2);
        }

        Provider base = Security.getProvider("SunPKCS11");
        if (base == null) {
            throw new IllegalStateException(
                    "SunPKCS11 unavailable: check JDK distribution / jdk.crypto.cryptoki");
        }

        // Important: configure may RETURN A DIFFERENT Provider.
        // Use the returned instance, not the unconfigured base.
        Provider configured = base.configure(args[0]);
        String transformation = "AES/CTS/NoPadding";

        System.out.println("Provider=" + configured.getName());
        Provider.Service service =
                configured.getService("Cipher", transformation);
        if (service == null) {
            System.out.println("CTS service NOT available");
            System.out.println("Check CKM_AES_CTS, variant, token and disabledMechanisms");
            return;
        }

        Cipher cipher = Cipher.getInstance(transformation, configured);
        System.out.println("Cipher=" + cipher.getAlgorithm());
        System.out.println("Cipher provider=" + cipher.getProvider().getName());
        System.out.println("CTS service listed; encryption still needs a usable token key");
    }
}
```

Illustrative command on **JDK 24+** when you **already have a real cfg file and native library**:

```bash
javac --release 24 Pkcs11CtsProbe24.java

java --add-modules jdk.crypto.cryptoki \
     Pkcs11CtsProbe24 /etc/myapp/pkcs11-cts.cfg
```

**Running on Windows PowerShell**: keep the `java` command on one line and replace the cfg path with the supplied file. `--add-modules jdk.crypto.cryptoki` ensures the bridge module is in the module graph for modular/custom runtimes; it **cannot** add back a module stripped from a custom image.

**No HSM/native library on your machine?** The example cannot test that provider; use the SunJCE lab in Section 7 to understand CTS, but **do not report “SunPKCS11 PASSED” based on SunJCE results**.

### 6.2. Why must you keep the provider returned by `configure`?

Oracle requires:

```java
Provider base = Security.getProvider("SunPKCS11");
Provider configured = base.configure(configFilePath);
Security.addProvider(configured);  // Only if you want to install into the global provider list.
```

**Do not** write:

```java
Provider base = Security.getProvider("SunPKCS11");
base.configure(configFilePath); // Return value discarded.
Security.addProvider(base);    // Wrong: may still be the unconfigured provider.
```

`Provider.configure` **can return a new object**, so the caller must capture and use it. The example in Section 6.1 **passes the provider instance directly** to `Cipher.getInstance(transformation, configured)`, avoiding `Security.addProvider` and avoiding altering process-wide provider ordering.

For general applications, do not pin a provider if there is **no** need to use a token; let JCA pick an appropriate implementation. However, when **verifying HSM CTS**, explicitly specify the `Provider` so the test does not accidentally run through SunJCE.

### 6.3. Configuring via `java.security`

When an organization **actively manages its JDK image**, you can configure:

```properties
# Example entry in conf/security/java.security
# Illustrative only; index must match the real JDK's provider list.
security.provider.N=SunPKCS11 /etc/myapp/pkcs11-cts.cfg
```

`N` here is a **placeholder**, not copy-paste config. Do not edit global `java.security` in shared environments or inadvertently change provider ordering; other programs may use crypto providers under different policies. Security properties files are typically loaded at JVM startup, so after editing, **restart the relevant process**.

## 7. HSM-free lab: verifying CTS/CS3 semantics with SunJCE

Because an HSM is environment-dependent hardware or native software, the lab below only checks **length semantics and round-trip** of `AES/CTS/NoPadding` with **SunJCE**. It runs on **JDK 24** with SunJCE and **does not prove SunPKCS11 supports CKM_AES_CTS**.

Create `AesCtsSunJce24.java`:

```java
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.IvParameterSpec;

public class AesCtsSunJce24 {
    public static void main(String[] args) throws Exception {
        SecureRandom random = new SecureRandom();
        KeyGenerator generator = KeyGenerator.getInstance("AES", "SunJCE");
        generator.init(128, random);
        SecretKey key = generator.generateKey();

        for (int length : new int[]{16, 17, 31, 32, 33, 47}) {
            byte[] plaintext = new byte[length];
            byte[] iv = new byte[16];
            random.nextBytes(plaintext);
            random.nextBytes(iv); // Fresh IV for EACH encryption under the same key.

            Cipher encrypt = Cipher.getInstance("AES/CTS/NoPadding", "SunJCE");
            encrypt.init(Cipher.ENCRYPT_MODE, key, new IvParameterSpec(iv));
            byte[] ciphertext = encrypt.doFinal(plaintext);

            Cipher decrypt = Cipher.getInstance("AES/CTS/NoPadding", "SunJCE");
            decrypt.init(Cipher.DECRYPT_MODE, key, new IvParameterSpec(iv));
            byte[] restored = decrypt.doFinal(ciphertext);

            if (ciphertext.length != plaintext.length
                    || !Arrays.equals(plaintext, restored)) {
                throw new AssertionError("AES-CTS mismatch at length=" + length);
            }
            System.out.printf("length=%d, ciphertext=%d, roundTrip=true%n",
                    length, ciphertext.length);
        }
    }
}
```

Compile and run:

```bash
javac --release 24 AesCtsSunJce24.java
java AesCtsSunJce24
```

Every line is expected to show `length == ciphertext` and `roundTrip=true`. This output contains **no** real keys, IVs, or plaintext; test data is randomly generated, so ciphertext varies across runs.

**Limitations of this lab:**

1. It uses **SunJCE**, does not configure SunPKCS11, makes no native token calls, and does not verify a vendor's CS1/CS2/CS3 variant.
2. Both sides **use the same provider**, so a round-trip does not prove compatibility with another provider. Interop must be tested using **known-answer vectors** or encrypting on side A / decrypting on side B with the same key/IV and valid key management policy.
3. The lab generates keys/IVs in memory, which does not represent **non-exportable HSM keys** or a production protocol.
4. This is a **test of an unauthenticated mode**. For data flows requiring tamper resistance, never deploy `AES/CTS/NoPadding` directly to production without a properly designed authentication mechanism.

## 8. Real token verification: capabilities, keys, and interoperability

Once the SunPKCS11 `Cipher` probe succeeds, run a test cycle **against a staging token**:

### 8.1. Prerequisites before starting

- Native library/firmware is a **vendor-supported version**, matching OS/CPU architecture.
- Correct slot/token, with valid login/authorization session if required by the token.
- Token advertises **`CKM_AES_CTS`** with required encrypt/decrypt flags; not excluded via `disabledMechanisms` or `enabledMechanisms`.
- A **dedicated test AES key** allowed by token policy for encryption/decryption; **never** use a production root key for benchmarking.
- Actual **CS1/CS2/CS3 variant verified** via vendor docs or independent test vectors.

**Do not treat `Cipher.getInstance("AES/CTS/NoPadding")` without an explicit provider as proof the token was used:** JCA can pick **SunJCE** if SunPKCS11 lacks the service. In native tests, call `Cipher.getInstance(..., configured)` and log the actual provider name after `init`.

### 8.2. Testing encrypt/decrypt with a token key

Once you have a valid `SecretKey tokenKey` from a PKCS#11 keystore, key generator, or vendor key-management mechanism, test:

```java
// INTEGRATION SNIPPET: requires configured (Provider), tokenKey (SecretKey),
// random (SecureRandom), and plaintext (byte[]) from the test environment.
byte[] iv = new byte[16];
random.nextBytes(iv); // Fresh IV, never repeated with the same key.

Cipher encrypt = Cipher.getInstance("AES/CTS/NoPadding", configured);
encrypt.init(Cipher.ENCRYPT_MODE, tokenKey, new IvParameterSpec(iv));
byte[] ciphertext = encrypt.doFinal(plaintext);

Cipher decrypt = Cipher.getInstance("AES/CTS/NoPadding", configured);
decrypt.init(Cipher.DECRYPT_MODE, tokenKey, new IvParameterSpec(iv));
byte[] restored = decrypt.doFinal(ciphertext);

if (ciphertext.length != plaintext.length ||
        !java.util.Arrays.equals(restored, plaintext)) {
    throw new AssertionError("PKCS11 AES-CTS round-trip failed");
}
System.out.println("Native provider: " + encrypt.getProvider().getName());
```

This is a **snippet for integration into a token-enabled test harness**, not a standalone file; it requires `Cipher`, `IvParameterSpec` imports and the listed variables. Some HSMs **forbid importing `SecretKeySpec` from RAM into the token**, or reject encryption with keys restricted to wrapping. Do not bypass policy by exporting/importing arbitrary private/secret keys; create or load **authorized test keys** through vendor mechanisms.

Test multiple lengths: **16, 17, 31, 32, 33 bytes** and large/multi-chunk data if the system supports streaming. Individual providers may buffer `update()`/`doFinal()` differently, so before deploying you must run **tests matching the exact API pattern** of the real application, not only a single `doFinal`.

### 8.3. Interoperability testing, not just internal round-trips

Using a **test key usable across both providers**, with the same key and IV, build test vectors for:

| Test | Encryptor | Decryptor/comparator | What must be proven |
| --- | --- | --- | --- |
| A | SunJCE CS3 | SunJCE CS3 | Java/reference self round-trip |
| B | SunPKCS11 configured for native variant | Same SunPKCS11 | Token executes CTS and output length matches |
| C | SunPKCS11 | SunJCE CS3 | Ciphertext at **Java boundary** converted cleanly to CS3 |
| D | SunJCE CS3 | SunPKCS11 | Native provider decrypts CS3 passed down from Java |
| E | NIST/vendor reference vector | Both providers | Byte-level verification, not just encrypt/decrypt symmetry |

**Do not run C/D by exporting non-exportable keys from an HSM.** Where keys are non-exportable, use a **test key permitted for import into the token** or **public/vendor-supplied known-answer vectors** following staging procedures. If there is no authorized way to share a test key, perform partial verification and explicitly document the limitation instead of claiming proven cross-provider compatibility.

**Why test 32 bytes as well?** With block-aligned plaintext, some variants still differ even with no partial block; CS3 swaps the final two blocks (when there are at least two blocks). Testing only 17 or 31 bytes is insufficient to catch every variant misconfiguration.

## 9. Observing and diagnosing SunPKCS11

### 9.1. `showInfo=true` during debugging

You can temporarily add this to a **test environment** cfg:

```properties
name = VendorCTS
library = /opt/vendor/lib/libpkcs11.so
slotListIndex = 0
cipherTextStealingVariant = CS1
showInfo = true
```

When the provider initializes, SunPKCS11 can print **native library, slot, token, and mechanism** info reported by the library. Look for `CKM_AES_CTS` and verify which algorithms the `SunPKCS11-VendorCTS` instance actually registers.

**Do not leave `showInfo=true` enabled broadly in production logs**: output can expose token/slot metadata, library paths, or infrastructure configuration. Collect per active logging policy and turn it off once troubleshooting ends.

### 9.2. JDK debug flag

```bash
java --add-modules jdk.crypto.cryptoki \
     -Djava.security.debug=sunpkcs11 \
     Pkcs11CtsProbe24 /etc/myapp/pkcs11-cts.cfg
```

`-Djava.security.debug=sunpkcs11` can provide extra provider details while loading the library/slot/token. **Never print PINs, key material, or sensitive ciphertext** into logs. Debug logging carries overhead and can alter timing; do not leave it on continuously during throughput benchmarks.

### 9.3. Common errors

| Symptom | Likely cause | Check/remediation |
| --- | --- | --- |
| `Security.getProvider("SunPKCS11")==null` | JDK/custom image lacks `jdk.crypto.cryptoki` or provider not registered | Check JDK distribution/module list/provider config; include module in runtime |
| `Provider.configure` fails | Invalid cfg syntax, wrong library path, missing slot, or native load error | Verify `library`, `slot`/`slotListIndex`, OS permissions, and `sunpkcs11` logs |
| `AES/CTS/NoPadding` missing from provider | `CKM_AES_CTS` absent; variant unconfigured and not NSS; mechanism disabled | Check mechanism list + `cipherTextStealingVariant` + `enabledMechanisms`/`disabledMechanisms` |
| Token reports `CKM_AES_CTS` yet Java still won't use it | Config does not specify **native variant** and NSS exception does not apply | Declare exact `CS1`/`CS2`/`CS3` per vendor; do not guess |
| `Cipher.getInstance(...)` succeeds yet provider is `SunJCE` | JCA picked software implementation because token wasn't requested | Test with `Cipher.getInstance(transformation, configured)` and verify provider |
| `InvalidKeyException` or PKCS#11 `CKR_KEY_FUNCTION_NOT_PERMITTED` | Key lacks `CKA_ENCRYPT`/`CKA_DECRYPT` or key format rejected by token | Create/load policy-permitted test key; do not bypass HSM |
| `InvalidAlgorithmParameterException` | Wrong IV length or unsupported parameter | Use `IvParameterSpec` with a **16-byte** AES IV; consult vendor docs |
| `IllegalBlockSizeException` / token length error | Input shorter than one block or token length restriction | Test `16/17/31/32/33` and obey token constraints |
| `Ciphertext` differs between Java and native app | Wrong CS1/CS2/CS3 config or mismatched key, IV, or bytes | Compare controlled test vectors with **same key/IV** at lengths 17, 32, 33 |
| `javax.crypto.BadPaddingException` not thrown on tampered data | CTS/NoPadding **does not authenticate** | Do not treat error-free decryption as proof of integrity; use MAC/AEAD |
| `ProviderException` after token removal/disconnect | PKCS#11 session/token no longer valid | Handle session lifecycle, token failover, and controlled retries |
| Works on Java 24 yet fails on Java 27 | Native library, module graph, provider selection, or security policy changed | Pin vendor builds; compare mechanisms/known-answer vectors on each target JDK |

## 10. Security: when to deploy and when not to deploy AES-CTS

### 10.1. Cases with valid reasons to keep CTS

- **Interoperability with a still-supported legacy system**, such as a fixed CBC-CS3 protocol or Kerberos compatibility.
- **Pre-existing data format requiring length-preserving ciphertext**, coupled with a **separate integrity authentication mechanism**.
- **Keys stored in an HSM** where policy requires performing AES-CTS under an audited standard without exporting raw keys from the token.

Even with a valid reason, clarify the **variant at the native boundary** and test CS1/CS2/CS3 across boundary cases. Never change the variant label after data has already been encrypted and assume historical ciphertext remains readable without verification.

### 10.2. Cases where CTS should not be chosen for new designs

For **new services encrypting data needing confidentiality and tamper detection**, prefer **AES-GCM** or an appropriate AEAD mode (such as ChaCha20-Poly1305 if supported by the provider), with a **strict nonce/IV management process**. AES-CTS:

1. Produces no authentication tag.
2. Retains CBC malleability and does not prevent ciphertext modification.
3. Forces parties to agree on and document **CS1/CS2/CS3**, raising compatibility risk.
4. Cannot confirm plaintext was decrypted validly merely because `doFinal` threw no exception.

**Do not tack an “HMAC of ciphertext” onto an unreviewed design.** If CTS is required for compatibility, adopt encrypt-then-MAC, key separation, IV/metadata coverage, and error handling per a **reviewed protocol**. Do not treat CTS + an ad-hoc `MessageDigest` string as authenticated encryption.

### 10.3. Key/IV management and HSM lifecycle

- **Never log** keys, PINs, token passphrases, or raw secret bytes. Never pass PINs on the command line or in checked-in configs.
- **Generate fresh IVs per protocol** for encryptions under the same key, store/transmit IVs with ciphertext in a defined format, and authenticate them if the protocol uses a MAC.
- **Preserve HSM attributes** (`CKA_SENSITIVE`, `CKA_EXTRACTABLE`, `CKA_ENCRYPT`, `CKA_DECRYPT`). Do not try to export `non-extractable` keys merely to compare SunJCE against SunPKCS11.
- **Version** provider configs, vendor/firmware versions, token slots/key IDs, and crypto protocols. During rollback, understand which variant wrote existing ciphertext on the native side and CS3 formatting at the Java boundary.
- **Test error paths:** offline token, expired key, revoked key permissions, missing login session, firmware updates, and JVM restarts.

## 11. Selecting a mode/algorithm: decision table

| Goal | Recommended choice | What to verify |
| --- | --- | --- |
| Need to decrypt CS3 ciphertext from an AES-CTS system | `AES/CTS/NoPadding` via appropriate provider | Matching key/IV and native `cipherTextStealingVariant`; readability of legacy data |
| Native `CKM_AES_CTS` is CS1 | `cipherTextStealingVariant = CS1` | Java boundary converts CS1 ↔ CS3 properly for partial and full blocks |
| Native `CKM_AES_CTS` is CS2 | `cipherTextStealingVariant = CS2` | Especially test plaintexts whose length is **divisible by 16** |
| Native `CKM_AES_CTS` is CS3 | `cipherTextStealingVariant = CS3` | Select strictly from vendor docs, not by guessing outputs |
| Using NSS recognized by SunPKCS11 | Variant setting may be omitted; Java knows NSS is CS1 | `CKM_AES_CTS` actually present and permitted by token |
| Unknown variant or native lacks CTS support | **Do not force-enable CTS** | Keep `CKM_AES_CTS` disabled; pick another option per protocol |
| New data requiring confidentiality + integrity | **AEAD** such as AES-GCM instead of CTS | Nonce uniqueness, authentication tag, key policy, and HSM support |
| App only runs in software with no HSM requirement | JCA `Cipher` picks suitable provider; e.g., SunJCE | Do not hardcode SunPKCS11 or treat it as mandatory |
| High-request HSM workload | Benchmark directly on token with CTS if required | Session limits, CPU, native call overhead, concurrency, p95/p99 |

## 12. Safe rollout roadmap

### Step 1 — Verify version and platform

```bash
java --version
java --list-modules
```

Look for `jdk.crypto.cryptoki` in the list. If a custom runtime image created with `jlink` stripped this module, startup flags **cannot add back a missing module**; rebuild the runtime with the proper module graph.

**JDK 24 is sufficient** to configure CTS; the API and property remain on JDK 27. Nevertheless, use a JDK/vendor build receiving security support for production instead of pinning JDK 24 past its regular release cycle just to keep an option that is no longer new.

### Step 2 — Cross-check the native backend

Verify native `CKM_AES_CTS`, vendor variant CS1/CS2/CS3, slot ID/index, AES key sizes, and policy/firmware constraints. Do not write config based solely on a marketing bullet saying “AES-CTS supported”.

### Step 3 — Configure the provider under control

Create a dedicated cfg in a secret/config deployment store with `name`, `library`, `slot/slotListIndex`, `cipherTextStealingVariant`. Permissions on the config file and native library must suit the OS process; never store PINs in the file or repo.

### Step 4 — Probe the service, then run token tests

Use `Pkcs11CtsProbe24` to confirm the provider registers the transformation. Next, create/obtain a **test key**, encrypt/decrypt boundary lengths, test application integrity policies, and run cross-provider vectors if authorized to share the test key.

### Step 5 — Measure real performance

Measure throughput and latency of **encryption, decryption, and token sessions**, not just `Cipher.getInstance()` time. Compare at equal data sizes and concurrency on the target JDK; watch PCIe/network HSMs, session counts, session pooling, transient errors, and firmware restarts.

### Step 6 — Canary/rollout

Keep **crypto config, provider name, variant, vendor version, key identifiers** under change control; canary with non-sensitive data and verify backward compatibility. Have a rollback plan **that does not lose the ability to decrypt already-written data**, and monitor `NoSuchAlgorithmException`, `InvalidKeyException`, `ProviderException`, and functional metrics.

## 13. Misconceptions to avoid

| Misconception | Reality in JDK 24–27 |
| --- | --- |
| “JDK includes SunPKCS11 so no native library is needed” | SunPKCS11 is only a bridge; a PKCS #11 library and matching token/slot are required |
| “Setting CS3 makes the native HSM run CS3” | Config describes the **backend's existing variant**; SunPKCS11 normalizes output at the **Java boundary** to CS3 |
| “Omitting the variant lets the JVM guess right” | `CKM_AES_CTS` is disabled by default **unless NSS is known to use CS1** |
| “`AES/CTS/NoPadding` requires hardware” | SunJCE also supports the transformation; specify the provider when testing a token |
| “CTS is just like CBC/PKCS5Padding” | CTS preserves ciphertext length; PKCS5Padding typically increases length |
| “CTS guarantees messages weren't tampered with” | CTS **does not authenticate**; a proper MAC/protocol or AEAD is required |
| “A 1-byte plaintext can be encrypted with CTS” | NIST requires **at least 16 bytes** for AES; tokens may impose additional limits |
| “One round-trip with the token proves interop” | Known-answer/cross-provider vectors are needed, especially **32 bytes** |
| “256-bit AES key means a 256-bit IV too” | AES **block size is 128 bits**; CBC/CTS IV is **16 bytes** |
| “Must edit `java.security` on every JDK” | You can use `Provider.configure(cfg)` and pass the provider object directly to `Cipher` |
| “`Security.addProvider(base)` after `base.configure` is right” | Must use the **provider returned** by `configure` |
| “Every HSM imports `SecretKeySpec` and exports keys” | Token/HSM policy may forbid it; use authorized test keys |
| “AES-CTS in Java 24 is a preview API” | It is a **stable SunPKCS11 enhancement** JDK-8330842, requiring no `--enable-preview` |

## 14. Implementation checklist and references

1. **JDK capability:** JDK 24+ includes `SunPKCS11` in `jdk.crypto.cryptoki`; in JDK 27 the property remains documented.
2. **Native mechanism:** verify `CKM_AES_CTS` actually exists on the token with encrypt/decrypt permissions.
3. **Vendor variant:** confirm CS1/CS2/CS3, **never guess**; NSS is the documented Oracle exception.
4. **Correct config:** `cipherTextStealingVariant = CS1|CS2|CS3` describes the native variant; the provider returns CS3 convention.
5. **No accidental fallback:** use `Cipher.getInstance(..., configured)` when testing HSMs; log the provider name after `init` in test environments.
6. **Key controls:** 16/24/32-byte AES key, 16-byte IV, no leaked PIN/secret, no HSM policy bypasses.
7. **Boundary tests:** 16/17/31/32/33 bytes and streaming `update/doFinal`; CTS only supports inputs of at least one block per NIST.
8. **Interop tests:** round-trip on token **and** known-answer/cross-provider where permitted; check CS3 full-block cases.
9. **Sound security model:** CTS does not authenticate; greenfield designs prefer AEAD where appropriate.
10. **Rollout management:** versioned vendor firmware/native lib/JDK build/config/key IDs, canary, rollback, and monitoring.
11. **Diagnostics:** `showInfo=true` and `-Djava.security.debug=sunpkcs11` in staging, avoiding sensitive logs.
12. **Stay current:** do not remove CTS support just because JDK 24 is older, nor recommend CTS as the default for new encryption.

### Official sources

1. [Oracle JDK 24 Release Notes — JDK-8330842: SunPKCS11 CKM_AES_CTS](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html): four transformations, `cipherTextStealingVariant` config, disabled by default except NSS.
2. [Oracle Java 24 — PKCS#11 Reference Guide](https://docs.oracle.com/en/java/javase/24/security/pkcs11-reference-guide1.html): `name`/`library`/`slot`, `CKM_AES_CTS` mechanism, `Provider.configure`, `showInfo`, and debugging.
3. [Oracle Java 27 — PKCS#11 Reference Guide](https://docs.oracle.com/en/java/javase/27/security/pkcs11-reference-guide1.html): confirms the property and CTS algorithm family remain supported in newer JDKs.
4. [Inside Java — JDK 24 Security Enhancements](https://inside.java/2025/04/08/jdk24-security-enhancements/): official overview of SunPKCS11 AES-CTS and native support conditions.
5. [NIST SP 800-38A Addendum (2010) — Three Variants of Ciphertext Stealing](https://csrc.nist.gov/pubs/sp/800/38/a/sup/final): definitions of CBC-CS1/CS2/CS3, length limits, and non-expansion principle.
6. [NIST SP 800-38A Addendum PDF](https://nvlpubs.nist.gov/nistpubs/legacy/sp/nistspecialpublication800-38a-add.pdf): rules for swapping final ciphertext portions, including multi-block full-block CS3 cases.
7. [Oracle JDK 24 — JDK Providers Documentation](https://docs.oracle.com/en/java/javase/24/security/oracle-providers.html): `AES/CTS/NoPadding` in SunJCE, provider roles, and notes on selecting providers when tokens exist.
8. [Oracle Java 24 — `Provider.configure` Javadoc](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/security/Provider.html): use the **provider returned** by `configure`.
9. [Oracle Java 24 — `Cipher` Javadoc](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/Cipher.html): algorithm/mode/padding, `getInstance`, `init`, `update`, `doFinal`, and `getProvider`.
10. [Oracle Java 27 — Security Developer's Guide](https://docs.oracle.com/en/java/javase/27/security/): JCA/JCE configuration context, tokens, providers, and still-active cryptographic policies.
