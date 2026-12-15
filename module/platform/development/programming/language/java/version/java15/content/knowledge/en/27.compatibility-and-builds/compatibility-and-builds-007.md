# Cryptographic Providers and Algorithm Support in Java

**Context:** Java 15 → Compatibility and Builds. The JCA/JCE mechanisms below are still used in current Java SE. The list of providers and algorithms must be verified on the application's **actual JVM**; you cannot conclude them from the Java version number alone. This lesson uses only knowledge, APIs, and recommendations still appropriate for modern systems.

## 1. What is a provider? Why can an application behave differently?

The Java Cryptography Architecture (**JCA**) and Java Cryptography Extension (**JCE**, part of Java SE) provide a unified API for hashing, MACs, encryption, digital signatures, key agreement, keystores, and random number generation. An application calls an *engine class*; a **cryptographic service provider** supplies the underlying algorithm implementation.

Example:

```java
MessageDigest digest = MessageDigest.getInstance("SHA-256");
Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
```

These two calls request a **service + algorithm**, without naming a specific implementation library. JCA/JCE looks up a registered provider that can satisfy the request. The same source code may pick different implementations across JDK vendors, operating systems, containers, runtime images, or environments with an HSM (Hardware Security Module).

| Concept | Meaning | Example |
| --- | --- | --- |
| **Engine/service type** | API type used to request functionality | `MessageDigest`, `Cipher`, `Mac`, `Signature`, `KeyAgreement`, `KeyStore`, `SSLContext` |
| **Algorithm name** | Algorithm/service name tied to an engine | `SHA-256`, `HmacSHA256`, `RSASSA-PSS`, `PKCS12` |
| **Cipher transformation** | Algorithm + mode + padding | `AES/GCM/NoPadding` |
| **Provider** | Component advertising and implementing services | `SUN`, `SunJCE`, `SunEC`, HSM provider |
| **Provider.Service** | Entry advertised by a provider for a service/algorithm pair | `Cipher` + `AES` |
| **Runtime support** | Ability to initialize and execute with concrete keys, parameters, and policy | AES-GCM encrypts and decrypts successfully |

Distinguish four levels: **(1) Java has the API**, **(2) a provider registers the algorithm name**, **(3) `getInstance` instantiates the engine**, and **(4) the operation executes with real keys/parameters**. An earlier level does not guarantee the next.

## 2. Common providers and scope of support

These are examples from the OpenJDK/Oracle JDK family. **Do not assume all of them are present** in every Java runtime; some also depend on modules, OS, or configuration.

| Provider | Typical role | Things to understand |
| --- | --- | --- |
| `SUN` | `MessageDigest` SHA-2, `SecureRandom`, X.509, PKIX | Does not imply it provides every kind of `Cipher`. |
| `SunJCE` | `Cipher`, `Mac`, `KeyGenerator`; e.g., AES-GCM and HMAC | Exact list depends on JDK and policy. |
| `SunRsaSign` | RSA keys and signatures | Do not assume every RSA encryption transformation comes from this provider. |
| `SunEC` | EC/ECDSA, ECDH, curve operations such as X25519 on supporting JDKs | May depend on runtime modules/components. |
| `SunJSSE` | TLS with `SSLContext` and related engines | Having `SSLContext("TLS")` does not guarantee TLS handshakes succeed with a peer. |
| `SunPKCS11` | JCA/JCE bridge to native PKCS#11/HSM libraries | Requires compatible library, token, configuration, and mechanisms; the bridge itself does not perform crypto. |
| Additional providers | HSM, third-party providers, OS integrations | Work only after proper installation and registration. |

Providers can be configured in `<java-home>/conf/security/java.security` or via the appropriate registration API. `Security.getProviders()` returns registered providers in general preference order; `Security.getProvider("Name")` returns the named provider or `null`. A JDK may also prefer specific providers per algorithm (e.g., `jdk.security.provider.preferred`). Therefore, list order alone is insufficient to deduce the final implementation for every call.

**Prefer omitting the provider** in ordinary application code: `Cipher.getInstance("AES/GCM/NoPadding")`. Pin a provider only when specifically required—such as an HSM, non-exportable keys, policy, or compliance certification—and treat the provider name, key type, and registration mechanism as deployment conditions to test.

## 3. What does "supports an algorithm" mean?

**Level 1 — Service advertisement:** `Security.getAlgorithms("MessageDigest")` lists registered digest names. `Security.getProviders("Cipher.AES")` finds providers advertising `Cipher` + `AES`; the result can be `null`. You can iterate `provider.getServices()` and inspect `Provider.Service.getType()` / `getAlgorithm()` to see what a provider advertises.

**Level 2 — Engine instantiation:** `Cipher.getInstance("AES/GCM/NoPadding")` tests the **entire transformation**. `Security.getAlgorithms("Cipher")` usually lists only base algorithm names, **not** every mode/padding combination. An advertised `Cipher.AES` alone does not prove AES-GCM works.

**Level 3 — Initialization with real keys/parameters:** call `init` with the key size, key type, IV/nonce, tag, curve, or RSA-PSS parameters that your application actually uses. A provider may advertise an algorithm yet reject an HSM key or specific parameter set. For `Cipher`, `Mac`, and several other engines, the JDK may **defer provider selection until `init`** so it can pick an implementation matching the key. Hence `getProvider()` before `init` can lock in a choice too early; to record the provider performing the actual operation, call it after `init`.

**Level 4 — Performing the operation and checking results:** run `doFinal`, `sign`/`verify`, `generateSecret`, keystore loading, or a TLS handshake against a real endpoint. For authenticated encryption (AEAD), verify that tampered ciphertext/tag is rejected.

**Level 5 — Deployment conditions:** TLS/certificate path policies, FIPS configuration, HSM permissions, native library versions, key types, and runtime images can restrict behavior even when APIs/algorithms are registered.

| Goal | Engine and example choices still suitable | Verification limits |
| --- | --- | --- |
| Hashing data | `MessageDigest("SHA-256")` | A digest does not authenticate a sender; plain SHA-256 is unsuitable for storing passwords. |
| Keyed MAC | `Mac("HmacSHA256")` | Requires a secret key and a genuinely succeeding `init`. |
| Authenticated encryption | `Cipher("AES/GCM/NoPadding")` | AES key, unique nonce per encryption with the same key, authentication tag. |
| Digital signatures | `Signature("RSASSA-PSS")`, `Signature("SHA256withECDSA")` | Key type/length, PSS parameters, actual sign and verify. |
| Key agreement | `KeyAgreement("X25519")` or `KeyAgreement("ECDH")` | Curve, key encoding, and shared secret derivation step. |
| Key/certificate storage | `KeyStore("PKCS12")` | Load/store, alias, password, and key type. |
| Secure connections | `SSLContext("TLS")` | Policy-allowed protocols/cipher suites, trust chain, and real handshake. |
| Randomness/keys | `SecureRandom`, `KeyGenerator("AES")` | Entropy quality, key length, and usable provider compatibility. |

The names above are **examples of capabilities to verify**, not universal guarantees. Use standard names from the *Java Security Standard Algorithm Names* specification; consult the exact JDK/provider documentation when relying on a specific algorithm or mode.

## 4. Provider audit program: `CryptoProviderAudit.java`

Create **`CryptoProviderAudit.java`**:

```java
import java.security.GeneralSecurityException;
import java.security.KeyStore;
import java.security.MessageDigest;
import java.security.Provider;
import java.security.Security;
import java.security.Signature;
import javax.crypto.Cipher;
import javax.crypto.Mac;
import javax.net.ssl.SSLContext;

public class CryptoProviderAudit {
    @FunctionalInterface
    private interface Lookup {
        Provider find() throws GeneralSecurityException;
    }

    private static void check(String label, Lookup lookup) {
        try {
            Provider p = lookup.find();
            System.out.printf("%-22s : OK (%s)%n", label, p.getName());
        } catch (GeneralSecurityException e) {
            System.out.printf("%-22s : MISSING (%s)%n",
                    label, e.getClass().getSimpleName());
        }
    }

    public static void main(String[] args) {
        for (Provider p : Security.getProviders()) {
            System.out.printf("Provider: %s (%s)%n",
                    p.getName(), p.getVersionStr());
        }
        Provider[] aes = Security.getProviders("Cipher.AES");
        System.out.println("Cipher.AES providers: " +
                (aes == null ? 0 : aes.length));

        check("SHA-256",
                () -> MessageDigest.getInstance("SHA-256").getProvider());
        check("HmacSHA256",
                () -> Mac.getInstance("HmacSHA256").getProvider());
        check("AES/GCM/NoPadding",
                () -> Cipher.getInstance("AES/GCM/NoPadding").getProvider());
        check("RSASSA-PSS",
                () -> Signature.getInstance("RSASSA-PSS").getProvider());
        check("KeyStore PKCS12",
                () -> KeyStore.getInstance("PKCS12").getProvider());
        check("SSLContext TLS",
                () -> SSLContext.getInstance("TLS").getProvider());
    }
}
```

Compile/run on a JDK supporting the source (for example, Java 17+):

```bash
javac CryptoProviderAudit.java
java CryptoProviderAudit
```

The program prints the list of providers, the count of providers advertising `Cipher.AES`, and `OK (provider-name)` or `MISSING (exception-type)` for each service. **There is no fixed stdout** for provider names/counts because they depend on the runtime. This is an inventory step; `getProvider()` before `init` on delayed-selection engines reflects only the query-time choice, without guaranteeing that provider will execute with every key. Real operations must still be tested as shown next.

Use `Security.getProviders("Cipher.AES")` to find providers advertising the engine + algorithm, **not** as proof of GCM mode. When inventorying all services of a provider, iterate `Provider.getServices()` instead of assuming all providers share the same algorithm list.

## 5. Real smoke test with AES-GCM: `AesGcmSmokeTest.java`

Create **`AesGcmSmokeTest.java`**:

```java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public class AesGcmSmokeTest {
    public static void main(String[] args) throws Exception {
        KeyGenerator keyGenerator = KeyGenerator.getInstance("AES");
        keyGenerator.init(128);
        SecretKey key = keyGenerator.generateKey();

        byte[] iv = new byte[12];
        new SecureRandom().nextBytes(iv);
        byte[] input = "kiem tra provider".getBytes(StandardCharsets.UTF_8);

        Cipher encrypt = Cipher.getInstance("AES/GCM/NoPadding");
        encrypt.init(Cipher.ENCRYPT_MODE, key, new GCMParameterSpec(128, iv));
        byte[] ciphertext = encrypt.doFinal(input);

        Cipher decrypt = Cipher.getInstance("AES/GCM/NoPadding");
        decrypt.init(Cipher.DECRYPT_MODE, key, new GCMParameterSpec(128, iv));
        byte[] restored = decrypt.doFinal(ciphertext);
        if (!Arrays.equals(input, restored)) {
            throw new AssertionError("AES-GCM round-trip failed");
        }
        System.out.println("AES-GCM round-trip: PASS");
    }
}
```

```bash
javac AesGcmSmokeTest.java
java AesGcmSmokeTest
```

When AES-GCM works and the providers accept the generated key, exact stdout is:

```text
AES-GCM round-trip: PASS
```

**Why is this test valuable?** `KeyGenerator` generates a 128-bit AES key, `SecureRandom` produces a 12-byte IV, and `GCMParameterSpec(128, iv)` specifies a 128-bit tag. `encrypt.doFinal` encrypts and produces the tag; `decrypt.doFinal` decrypts **while authenticating** the tag. Thus it exercises steps that `Security.getAlgorithms` and `Cipher.getInstance` do not prove.

This test uses an ephemeral key. In real applications, **never reuse the same IV/nonce with the same AES-GCM key** across two encryptions; store/transmit the IV alongside the ciphertext/tag and keep the key secret. If ciphertext, tag, key, or IV mismatches, decryption can throw `AEADBadTagException`: treat that as an authentication failure and never ignore it. With HSM/FIPS, test with **real key types** (which may be non-exportable) and the real provider/configuration; a key generated by one provider is not automatically usable by another.

## 6. Builds, runtimes, and compatibility

### Choosing providers sensibly

```java
Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
```

In general application code, this form lets JCA pick an appropriate implementation automatically. When pinning a specific provider is mandatory, confirm the provider is registered, use the `getInstance(transformation, provider)` overload, and maintain integration tests for that provider, key, parameters, and token. Avoid hardcoding `SunJCE` merely because the developer workstation has it.

**Three layers to distinguish:**

1. **Build/API:** `javac --release 15` (if the toolchain in use still supports Java 15) checks APIs/class files for that target; it **does not simulate** the target JRE's provider set, security policy, or hardware devices. For new systems, use a JDK still receiving security support.
2. **Runtime image:** JDK builds in CI, containers, and production may differ in vendor/version, `java.security` configuration, `jlink` modules, providers, or native PKCS#11. Check `java -version` and run audits on **the exact final runtime**.
3. **Policies and key material:** key sizes, key types, FIPS policies, `jdk.tls.disabledAlgorithms`, `jdk.certpath.disabledAlgorithms`, native libraries, HSM/token permissions, or keystores can cause operations to fail even when the algorithm name is registered.

Steps to include in release verification:

1. Record **JDK vendor/version, base image, and security configuration files** for every runtime environment.
2. List the application's exact requirements: engine, algorithm/transformation, key size/curve, parameters, keystores, and certificates, rather than vague requirements like "needs RSA and AES."
3. Run `CryptoProviderAudit` on each target runtime; record the actual providers and results for mandatory algorithms.
4. Run real operations using **real keys or equivalent key types**: AES-GCM round-trips; sign/verify for signatures; load/read keys for keystores; handshake with a test endpoint for TLS.
5. When using HSM/PKCS#11, verify the `jdk.crypto.cryptoki` module as needed, native libraries, token config, cryptographic mechanisms, and access permissions. Having `SunPKCS11` listed does not mean hardware is ready.
6. Re-test after changing JDKs, vendors, container images, security policies, or key generation/storage methods. Never test solely on a laptop and assume production matches.

**Specifically for TLS:** having `SSLContext("TLS")` proves only that the engine is provided. Actual TLS sessions also depend on policy-allowed protocols/cipher suites, trust stores, certificate chains, and the remote peer. A JCA inventory does not replace handshake testing.

## 7. Common errors and troubleshooting

| Error/Symptom | Possible cause | Check or remediation |
| --- | --- | --- |
| `NoSuchAlgorithmException` | No matching service/algorithm, typo, runtime missing provider | Check engine, standard name, registered providers, and actual JDK. |
| `NoSuchPaddingException` | Transformation mode/padding unsupported | Check full `algorithm/mode/padding`, not just `Cipher.AES`. |
| `NoSuchProviderException` | Explicitly requested provider name is not registered | Compare `Security.getProviders()` with runtime configuration. |
| `InvalidKeyException` | Wrong key algorithm/size, or HSM key unusable by this provider | Verify key type, executing provider, and token permissions. |
| `InvalidAlgorithmParameterException` | Invalid IV, tag, curve, or PSS parameters | Cross-check the provider's specific parameter set. |
| `AEADBadTagException` | AEAD authentication failed: ciphertext/tag/key/IV mismatch | Check transport and IV/key handling; **never ignore the error**. |
| `KeyStoreException` or load failure | Mismatched keystore type, password, alias, provider, or data | Verify `PKCS12`, data, and real keys. |
| `SSLHandshakeException` | Incompatible certificate/trust, TLS version, cipher suite, or policy | Diagnose handshake and TLS policies separately. |

**Pitfalls to avoid:**

- Treating `Security.getAlgorithms(...)` output as proof that every operation works with every key.
- Calling `Cipher.getInstance("AES")` without mode/padding: defaults are provider-dependent and may be insecure. For new encryption, prefer authenticated transformations like `AES/GCM/NoPadding`.
- Choosing MD5 or SHA-1 for new signature hashes, or DES/3DES/RC4 and ECB as defaults merely because providers still register them. **Remaining present for compatibility does not mean suitable for new designs.**
- Using `java.util.Random` to generate keys/IVs, reusing static IVs with GCM, or ignoring authentication verification.
- Confusing JCA support with whether an algorithm/cipher suite is permitted in TLS or PKIX certificate validation.
- Hardcoding provider names, provider order, or one machine's audit stdout into business logic.
- Changing JDK or `--release` while skipping tests for native HSMs, token permissions, keystores, and security policies in the deployment environment.

## 8. Scenarios and applied exercises

**Scenario A — Changing JDK vendors:** `Security.getProviders()` returns a different list than before, yet the AES-GCM smoke test still prints `PASS`. Reasonable conclusion: provider names/order changed, while **the capability needed by the app** works; still test the remaining features the app uses.

**Scenario B — "Has AES" yet AES-GCM fails:** `Security.getProviders("Cipher.AES")` is non-empty, yet `Cipher.getInstance("AES/GCM/NoPadding")` or `init` fails. Check mode/padding, keys, and policies: registering `Cipher.AES` is only a starting point.

**Scenario C — Moving a private key into an HSM:** sign/verify code works with software keys but fails with token keys. Inspect the provider selected **after `initSign`**, non-exportable key constraints, HSM mechanisms, and policies; never attempt to export private keys if policy forbids it.

Exercises:

1. Run `CryptoProviderAudit` on a laptop and on the target container. Record the actual providers for `SHA-256` and `AES/GCM/NoPadding` and explain differences.
2. Compare `Security.getProviders("Cipher.AES")` with `Cipher.getInstance("AES/GCM/NoPadding")`. State which support level each test verifies.
3. Flip one byte of ciphertext or IV in `AesGcmSmokeTest` before decryption. Confirm that decryption rejects the modified data.
4. Design a dedicated smoke test for an app using `RSASSA-PSS` or `KeyStore("PKCS12")`: which steps must go beyond `getInstance`?

**Completion self-check:** you can identify registered providers, specify accurate engine/algorithm/transformation names, verify both `init` and actual operations, and build compatibility tests for the deployed runtime/build.

## Official references

- [JCA Reference Guide](https://docs.oracle.com/en/java/javase/25/security/java-cryptography-architecture-jca-reference-guide.html) — provider architecture and implementation selection.
- [JDK Providers Documentation](https://docs.oracle.com/en/java/javase/25/security/oracle-providers.html) — documented providers and algorithms in JDK releases.
- [Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/25/docs/specs/security/standard-names.html) — standard service, algorithm, and transformation names.
- [Security API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/Security.html) and [Cipher API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/Cipher.html) — `getProviders`, `getAlgorithms`, `getInstance`, `init`, `doFinal`.
- [PKCS#11 Reference Guide](https://docs.oracle.com/en/java/javase/25/security/pkcs11-reference-guide1.html) — PKCS#11 configuration and HSM usage conditions.

The references above describe API mechanisms and current behavior; before shipping to production, combine the documentation for your **running JDK/provider** with real-world tests.
