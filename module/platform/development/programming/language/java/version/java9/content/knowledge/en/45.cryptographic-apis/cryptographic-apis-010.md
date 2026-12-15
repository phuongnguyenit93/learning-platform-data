# Verifying Current Algorithm Configurations Instead of Copying Legacy Defaults (Java 9+)

## Objectives

In Java applications using cryptography, the fact that an algorithm **is supported by a JDK or provider** does not prove that it meets current security requirements. JDK defaults, security providers, algorithm restriction policies, and TLS protocols can change across updates, JDK vendors, operating systems, and runtime environments.

After this lesson, you will be able to:

- Distinguish **supported algorithms**, **algorithms permitted in a given context**, and **algorithms chosen by the application**.
- Inspect `java.security` configuration and key restriction properties without arbitrarily altering maintained defaults.
- Verify active providers, cipher transformations, policy-allowed key lengths, and effective TLS settings.
- Write a standalone Java 17+ inspection program and self-verify cryptographic behavior using an AES-GCM test.
- Establish a configuration review workflow after upgrading JDKs, swapping providers, changing truststores, or deploying to new servers.

**Scope:** This lesson covers **inspecting and selecting current cryptographic configurations** in Java's Standard Cryptography Architecture (JCA/JCE/JSSE), suited for Java 9 and newer. Examples use maintained standard APIs; legacy configuration snippets are never recommended for new deployments.

## 1. Why Shouldn't You Copy Configuration Verbatim from Legacy Projects?

A line like the following fails to express complete security requirements:

```java
Cipher cipher = Cipher.getInstance("AES");
```

The argument `"AES"` **omits both mode and padding**. The selected provider is free to choose a default transformation, and that default may be inappropriate for the task. For new data encryption, explicitly specify the full transformation such as `"AES/GCM/NoPadding"`, along with authenticated key, nonce, and tag management.

Likewise, never copy a cipher-suite list, provider list, sample key, or `jdk.tls.disabledAlgorithms` string from another machine assuming your current environment is identical. Those choices depend on system requirements and the actual runtime.

Configuration should be evaluated across **four layers**:

| Layer | Question to Answer | Verification Tool |
| --- | --- | --- |
| **Runtime** | Which JDK, patch level, and environment are running? | `java -version`, `Runtime.version()`, `java.home` |
| **Provider** | Which provider executes each algorithm? What is the provider order? | `Security.getProviders()`, `getInstance(...).getProvider()` |
| **Policy** | Which algorithms, key lengths, or protocols are restricted in each context? | `Security.getProperty(...)`, `Cipher.getMaxAllowedKeyLength(...)`, provider configuration |
| **Application** | What transformation, key size, TLS protocol, and certificates does the code request? | Code/config review, real functional tests, handshake inspection |

**Rule:** `getInstance(...)` succeeding only proves an implementation exists for that request; it does **not** prove the algorithm complies with business security policy, that full TLS transactions will succeed, or that production configuration is verified.

## 2. Where Does Java Security Configuration Come From?

Java uses `java.security.Security` to manage **security properties** and the security provider list. A typical configuration location on modern JDKs is:

```text
<JAVA_HOME>/conf/security/java.security
```

This is a typical JDK path, not an absolute path across every distribution. Effective policies may also be influenced by supplementary property files, environment settings, profiles, and early application initialization.

Useful properties to inspect:

| Security Property | Inspection Purpose |
| --- | --- |
| `security.provider.n` | Priority order of providers when code omits an explicit provider. |
| `jdk.tls.disabledAlgorithms` | Restricts algorithms, protocols, key exchanges, or cipher suites in JSSE/TLS. |
| `jdk.certpath.disabledAlgorithms` | Restricts algorithms and key lengths during certificate-path validation. |
| `jdk.jar.disabledAlgorithms` | Restricts algorithms used to verify JAR signatures. |
| `crypto.policy` | Cryptographic policy supported by the runtime, if configured in that JDK build. |

These names are **examples of properties to inspect**, not fixed default values to copy into files. Read the **actual** runtime values using:

```java
String disabledTls = Security.getProperty("jdk.tls.disabledAlgorithms");
String disabledCertPath =
        Security.getProperty("jdk.certpath.disabledAlgorithms");
```

`Security.getProperty(...)` reads security properties. `System.getProperty(...)` reads **system properties**, a separate namespace; never confuse them when inspecting security policy.

Never overwrite another machine's entire `java.security` file with a copy from your machine. Doing so can silently discard recent security updates or alter provider ordering. If your organization requires custom policies, use the mechanism supported by the running JDK, apply it before security components initialize, track files in version control, and re-test after every upgrade.

## 3. Checking Active Algorithms and Providers

JCA/JCE exposes multiple service types:

| Service | API | Purpose |
| --- | --- | --- |
| Secure random generation | `SecureRandom` | Nonces, salts, and random material requiring a CSPRNG. |
| Cryptographic hashing | `MessageDigest` | E.g., SHA-256 for content hashes or secure checksums in appropriate contexts. |
| Message authentication codes | `Mac` | E.g., `HmacSHA256` with a secret key. |
| Encryption/decryption | `Cipher` | E.g., `AES/GCM/NoPadding` for authenticated encryption. |
| Digital signatures | `Signature` | E.g., `Ed25519` where supported by provider/system. |
| Key generation | `KeyGenerator`, `KeyPairGenerator` | Generate keys matching chosen type, size, and policy. |
| TLS | `SSLContext`, `SSLParameters` | Configure protocols, cipher suites, and trust material for TLS. |

To observe the **provider actually selected**, query the instance returned by `getInstance`:

```java
Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
String chosenProvider = cipher.getProvider().getName();
```

Notes:

- `Security.getProviders()` returns providers in priority order. That order influences implementation selection when no provider is specified explicitly.
- `Security.getAlgorithms("Cipher")` inspects registered algorithm names, though that list **does not necessarily enumerate every full transformation**. Calling `Cipher.getInstance("AES/GCM/NoPadding")` directly is the right way to verify whether a specific request has an implementation.
- An algorithm present in a provider may still be disallowed in **TLS**, **certificate validation**, or **JAR signing** by their respective policy restrictions.
- Do not hardcode `SunJCE` or a single vendor's provider unless backed by a verified requirement; pinning providers can break portability across runtimes, FIPS providers, or HSMs.

## 4. Practical Standalone Inspection Program in Java 17+

This example only **reads runtime state** without modifying security properties or opening network connections. It probes services an application may rely on, prints the selected providers, and distinguishes **default-enabled** TLS protocols from **implementation-supported** ones.

Save as `CryptoConfigAudit.java`:

```java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.Provider;
import java.security.SecureRandom;
import java.security.Security;
import java.security.Signature;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import javax.crypto.Cipher;
import javax.crypto.Mac;
import javax.net.ssl.SSLContext;

public final class CryptoConfigAudit {

    @FunctionalInterface
    interface Probe {
        Provider provider() throws GeneralSecurityException;
    }

    private static void show(String label, Probe probe) {
        try {
            System.out.println(label + "=" + probe.provider().getName());
        } catch (GeneralSecurityException e) {
            System.out.println(label + "=UNAVAILABLE("
                    + e.getClass().getSimpleName() + ")");
        }
    }

    public static void main(String[] args) throws Exception {
        System.out.println("jdk=" + Runtime.version().feature());

        String providerOrder = String.join(",",
                Arrays.stream(Security.getProviders())
                        .map(Provider::getName)
                        .toList());
        System.out.println("providers=" + providerOrder);

        for (String key : List.of(
                "jdk.tls.disabledAlgorithms",
                "jdk.certpath.disabledAlgorithms",
                "jdk.jar.disabledAlgorithms")) {
            System.out.println(key + "="
                    + Objects.toString(Security.getProperty(key), "(not set)"));
        }

        show("AES/GCM/NoPadding",
                () -> Cipher.getInstance("AES/GCM/NoPadding")
                        .getProvider());
        show("SHA-256",
                () -> MessageDigest.getInstance("SHA-256").getProvider());
        show("HmacSHA256",
                () -> Mac.getInstance("HmacSHA256").getProvider());
        show("Ed25519",
                () -> Signature.getInstance("Ed25519").getProvider());
        show("DRBG",
                () -> SecureRandom.getInstance("DRBG").getProvider());

        System.out.println("AES policy max key length="
                + Cipher.getMaxAllowedKeyLength("AES"));

        SSLContext tls = SSLContext.getInstance("TLS");
        tls.init(null, null, null);

        System.out.println("TLS default protocols="
                + Arrays.toString(
                        tls.getDefaultSSLParameters().getProtocols()));
        System.out.println("TLS supported protocols="
                + Arrays.toString(
                        tls.getSupportedSSLParameters().getProtocols()));
    }
}
```

Compile and run from the file's directory:

```sh
javac --release 17 -encoding UTF-8 CryptoConfigAudit.java
java CryptoConfigAudit
```

**Output depends on the environment**: JDK version, providers, property values, and protocol lists may differ on your machine. For instance, the lines below are an **excerpt observed on OpenJDK 24**, not a mandatory baseline:

```text
jdk=24
AES/GCM/NoPadding=SunJCE
SHA-256=SUN
HmacSHA256=SunJCE
Ed25519=SunEC
DRBG=SUN
AES policy max key length=2147483647
TLS default protocols=[TLSv1.3, TLSv1.2]
```

The actual program also prints provider order, restriction properties, and supported protocols. `UNAVAILABLE(...)` indicates the probed API failed to resolve an implementation; inspect the runtime/provider and check against project requirements.

**Interpreting results without drawing false conclusions:**

1. `Cipher.getInstance("AES/GCM/NoPadding")` succeeds: the transformation exists. It does not prove the application uses keys, IVs/nonces, or tags properly.
2. `Cipher.getMaxAllowedKeyLength("AES")` returning `2147483647` on unlimited-policy JDKs represents a **policy ceiling** (expressed here as `Integer.MAX_VALUE`), **not** that AES accepts multi-billion-bit keys. Actual keys must still have valid lengths supported by the provider.
3. `SSLContext.getDefaultSSLParameters().getProtocols()` lists default context protocols; `getSupportedSSLParameters().getProtocols()` may include disabled or restricted protocols. **Never equate “supported” with “allowed for production”.**
4. `SSLContext.getInstance("TLS")` and `init(...)` here **perform no TLS handshake**. They provide no evidence of real-connection certificate checks, hostname checks, negotiated protocol, or chosen cipher suite.
5. `Security.getProperty(key) == null` may simply mean the property is absent in the current implementation/config; **never infer** from `null` that an algorithm is allowed or the environment is safe.
6. `SecureRandom.getInstance("DRBG")` only probes whether a provider supports DRBG, and does not mean every application must specify `"DRBG"`. `new SecureRandom()` is also a valid CSPRNG API when backed by a proper provider; choose per policy and operational needs.

## 5. Selecting Current Encryption Configs and Self-Testing Behavior

For **general data encryption** requiring confidentiality and integrity verification, an AEAD mode such as **AES-GCM** is a maintained choice in JCA/JCE. A minimal self-test should confirm:

- Selecting the full transformation `AES/GCM/NoPadding`.
- Generating an AES key via `KeyGenerator` and a cryptographic random source for the nonce.
- Using `GCMParameterSpec` to specify the authentication tag length.
- Decryption recovers the exact original data; modified ciphertext/tag is rejected.

The standalone example below creates an ephemeral key and random nonce for **one** encryption pass, without storing or printing keys.

Save as `CryptoSelfTest.java`:

```java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class CryptoSelfTest {
    public static void main(String[] args) throws Exception {
        KeyGenerator keys = KeyGenerator.getInstance("AES");
        keys.init(128);
        SecretKey key = keys.generateKey();

        byte[] iv = new byte[12];
        new SecureRandom().nextBytes(iv);
        GCMParameterSpec parameters = new GCMParameterSpec(128, iv);

        byte[] input = "kiem tra".getBytes(StandardCharsets.UTF_8);

        Cipher encrypt = Cipher.getInstance("AES/GCM/NoPadding");
        encrypt.init(Cipher.ENCRYPT_MODE, key, parameters);
        byte[] ciphertext = encrypt.doFinal(input);

        Cipher decrypt = Cipher.getInstance("AES/GCM/NoPadding");
        decrypt.init(Cipher.DECRYPT_MODE, key, parameters);
        if (!Arrays.equals(input, decrypt.doFinal(ciphertext))) {
            throw new AssertionError("Round trip failed");
        }
        System.out.println("AES-GCM round-trip: PASS");

        ciphertext[ciphertext.length - 1] ^= 1;

        Cipher verify = Cipher.getInstance("AES/GCM/NoPadding");
        verify.init(Cipher.DECRYPT_MODE, key, parameters);
        try {
            verify.doFinal(ciphertext);
            throw new AssertionError("Tamper undetected");
        } catch (AEADBadTagException expected) {
            System.out.println("AES-GCM tamper detection: PASS");
        }
    }
}
```

Run:

```sh
javac --release 17 -encoding UTF-8 CryptoSelfTest.java
java CryptoSelfTest
```

**Exact output on JDK/providers supporting AES-GCM:**

```text
AES-GCM round-trip: PASS
AES-GCM tamper detection: PASS
```

Verified on OpenJDK 24. It demonstrates encryption/decryption and tamper detection working, **not a complete ciphertext storage format**.

When adopting AES-GCM in real applications:

- **Never reuse a `(key, IV/nonce)` pair for encryption.** The 12-byte random IV here is single-use; high-volume systems need an explicit nonce-allocation strategy and per-key encryption limits.
- Store the IV alongside the ciphertext/tag for decryption; protect and manage keys in an appropriate store (KMS/HSM or controlled keystore), **never** embedding secret keys in plaintext alongside payloads.
- If using AAD (additional authenticated data), supply the **exact same AAD** in the proper order before `doFinal` on both sides.
- Never ignore `AEADBadTagException`; failures may stem from corrupted ciphertext, tag, key, IV, or AAD. Never consume plaintext that failed tag verification.
- Use key lengths approved by security policy and supported by the provider. AES-128 and AES-256 are current choices depending on threat model; never pick key sizes by copying legacy examples.

## 6. Inspecting TLS: “Supported”, “Enabled”, “Allowed”, and “Negotiated”

TLS illustrates clearly why policies cannot be guessed from algorithm names.

```text
JSSE provider supports protocols/cipher suites
                    |
                    v
Security properties block disallowed choices
                    |
                    v
SSLContext / SSLParameters set initial enabled choices
                    |
                    v
Application server/client configures or overrides options
                    |
                    v
TLS handshake + peer + certificate determine actual outcome
```

Useful APIs:

```java
SSLContext context = SSLContext.getInstance("TLS");
context.init(null, null, null);

String[] enabled =
        context.getDefaultSSLParameters().getProtocols();
String[] supported =
        context.getSupportedSSLParameters().getProtocols();
```

Note that in some JSSE implementations, “disabled algorithms” still appear in the **supported** list yet cannot be negotiated during handshakes per policy. Therefore, **never take a `supported` list and enable everything in it**. For new applications, prefer TLS 1.3 when both peers support it; use TLS 1.2 only when required for compatibility and paired with current cipher-suite policies.

To verify real behavior, inspect at the **connection point**:

1. Which `SSLContext`, trust manager, and key manager are the client/server using?
2. On the live socket/engine, what do `getEnabledProtocols()` and `getEnabledCipherSuites()` return?
3. After handshake completion, what do `SSLSession.getProtocol()` and `getCipherSuite()` report?
4. Is the certificate chain validated properly? Does the client enable hostname verification (HTTPS endpoint identification)?
5. Do `jdk.tls.disabledAlgorithms` and `jdk.certpath.disabledAlgorithms` block disallowed choices as expected?

**Never disable hostname or trust-chain verification to make tests “PASS”.** `SSLContext.getInstance("TLS")` does not by itself prove an application checks server identity properly; HTTP libraries/connectors and endpoint configs must be audited per flow.

Never log sensitive data or private keys during TLS audits. Protocol, cipher suite, issuer fingerprint, and handshake failure reasons are usually sufficient for analysis.

## 7. Each Purpose Has Its Own Algorithm Selection Criteria

A “strong algorithm” is not one-size-fits-all. Typical vetted directions by purpose:

| Need | Current Approach Example | Must Verify |
| --- | --- | --- |
| Protecting data at rest/in transit at the application layer | Authenticated AES-GCM | Mode, key size, unique nonce per key, tag, key management |
| Protecting data in transit over networks | TLS 1.3 or TLS 1.2 with approved suites | Actual negotiated version, cipher suite, certificates/hostname |
| Keyed integrity verification | HMAC with SHA-256 or appropriate SHA-2 family | Secret key, generation/rotation, proper MAC verification |
| Non-secret data hashing | SHA-256 or SHA-3 as required | Do not confuse hashes with MACs or password hashing |
| Digital signatures | Ed25519 or policy-approved current signature algorithms | Key type, provider support, public-key trust, ecosystem compatibility |
| Cryptographic random generation | Vetted `SecureRandom` / DRBG | Provider, entropy, predictability requirements, initialization errors |
| Deriving keys from passwords | Organization-approved dedicated KDF | Salt, tuned work factor, secret handling, vetted library |

Specifically, **never hash passwords directly with `MessageDigest.getInstance("SHA-256")` and store the result**. Fast hashes serve other purposes, whereas password storage requires an appropriate password-hashing/KDF scheme, unique salt, and tuned work factor. The JDK provides PBE/PBKDF2 APIs; choose settings according to security standards and your authentication system rather than copying an arbitrary iteration count.

Provider support for an algorithm **does not imply** organizational approval. Where FIPS, KMS, HSM, or industry compliance applies, evaluate the actual module and configuration rather than assuming from provider names.

## 8. Document Cryptographic Decisions Instead of Keeping “Pretty Defaults”

For each cryptographic feature, record **concrete, auditable decisions**, such as:

| Field | Example Content |
| --- | --- |
| Purpose | Encrypt PII fields in the database |
| Transformation | `AES/GCM/NoPadding` |
| Key length | 128 or 256 bits, per approved standard |
| Key management | KMS/HSM or controlled keystore |
| Nonce/tag | Non-repeating nonce rule per key; 128-bit tag |
| Execution provider | Observed from deployed runtime, never assumed by name |
| Evidence | Self-test, tamper test, and decryption check on real artifacts |
| Environment version | JDK distribution, build, runtime image/container |
| Reviewer and review date | Tied to releases, JDK upgrades, or security requirement changes |

In documentation, separate **mandatory requirements** (e.g., “must use AES/GCM/NoPadding”) from **observed facts** (e.g., “currently running on provider A in runtime B”). Across upgrades, observed values may change while requirements must be intentionally re-evaluated.

## 9. Verification Workflow in Real Projects

### Step 1 — Identify the Deployed Runtime

On the machine/container running the real artifact:

```sh
java -version
```

Also verify `JAVA_HOME`, the actual executable path, JDK distribution, and JDK build in the pipeline. Never test against your IDE's JDK and assume production containers run the exact same build.

### Step 2 — Capture a Snapshot of Properties and Providers

Run `CryptoConfigAudit` from Section 4 in a production-equivalent environment. Record runtime version/build, provider order, relevant restrictions, and resolved implementations. This snapshot is **observational evidence**, not a template to overwrite defaults across machines.

### Step 3 — Cross-Check Against Business Requirements

For every use of `Cipher`, `Mac`, `Signature`, `MessageDigest`, `SecureRandom`, TLS, or `KeyStore`, inventory the requested algorithm, parameters, key size, selected provider, and key management. Separate data hashing, password hashing, digital signing, and message authentication.

### Step 4 — Test Runtime Execution

Call `getInstance` for mandatory algorithms/transformations and run behavioral checks. `CryptoSelfTest`, for example, proves AES-GCM encrypts/decrypts and detects tampering in the active runtime.

For TLS specifically, run integration tests against a **controlled endpoint** and inspect negotiated protocol/cipher suite; reading `SSLContext` alone is insufficient.

### Step 5 — Evaluate Exceptions and Failure Cases

Your test plan should verify:

- Missing mandatory provider or transformation: startup/configuration fails clearly without silently picking another algorithm.
- Unacceptable key length: aborts with an appropriate error rather than silently shrinking the key.
- Altered ciphertext, wrong tag, or wrong key: decryption fails; unauthenticated data is never used.
- Peer uses disallowed protocol/cipher suite or invalid certificate: TLS handshake fails per policy.
- After JDK upgrades or security-property/provider changes: run regression tests and analyze changes before releasing.

### Step 6 — Manage and Update Under Control

Compare snapshots across runtimes and releases; review JDK security release notes. If a connection breaks after an upgrade, diagnose the root cause (certificate, algorithm, key, TLS version, truststore, handshake) rather than hastily relaxing `jdk.*.disabledAlgorithms` to get the app running again.

Security changes must be reviewed, bounded by compatibility tests, and paired with plans to retire non-compliant dependencies. Avoid “quick fixes” that disable certificate/hostname checks or swap algorithms without impact assessment.

## 10. Common Misconceptions

| Misconception | What to Remember |
| --- | --- |
| “`Cipher.getInstance("AES")` runs, so it's secure.” | Mode/padding are unspecified; specify the full transformation and proper parameters. |
| “`Security.getAlgorithms(...)` lists an algorithm, so it's approved.” | The list shows provider service registrations; per-purpose policies may block or forbid usage. |
| “`getSupportedSSLParameters()` lists protocols allowed in deployment.” | `supported` differs from `enabled`, `policy-allowed`, and `negotiated`. |
| “Large `Cipher.getMaxAllowedKeyLength("AES")` means AES takes arbitrary key sizes.” | That is a policy limit; providers/algorithms still require valid key lengths. |
| “Use SHA-256 for everything involving ‘hash’.” | General hashing, MACs, signatures, and password storage have distinct requirements. |
| “My dev JDK config matches production defaults.” | Measure on the exact deployed runtime image, JDK build, providers, and app config. |
| “Loosening `jdk.tls.disabledAlgorithms` is a quick TLS fix.” | It can re-enable unsafe primitives; fix compatibility and investigate the cause instead. |
| “One AES-GCM test guarantees whole-system security.” | You still need key/nonce management, failure testing, TLS, certificates, and sound operations. |

## 11. Pre-Release Checklist

- [ ] Recorded JDK vendor, version/build, and actual runtime artifact/image.
- [ ] Verified provider order, required algorithms, and full transformations.
- [ ] Read `jdk.tls.disabledAlgorithms`, `jdk.certpath.disabledAlgorithms`, and `jdk.jar.disabledAlgorithms` from the runtime.
- [ ] Verified key sizes against both policy **and** provider execution support.
- [ ] Tested authenticated encryption, decryption, and rejection of tampered data.
- [ ] Verified TLS enabled/negotiated parameters, trust chains, and hostname checks on a test endpoint.
- [ ] Documented cryptographic decisions, security requirements, deployment snapshots, and owners.
- [ ] Automated re-verification after JDK upgrades, provider changes, or security config updates.

## Official Sources to Cross-Check Against Your JDK

- [Java SE Security Developer's Guide — JCA Reference Guide](https://docs.oracle.com/en/java/javase/25/security/java-cryptography-architecture-jca-reference-guide.html)
- [Java SE 25 — The Security Properties File](https://docs.oracle.com/en/java/javase/25/security/security-properties-file.html)
- [Java SE 25 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/25/security/java-secure-socket-extension-jsse-reference-guide.html)
- [Java SE 25 — `java.security.Security` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/Security.html)
- [Java SE 25 — `javax.crypto.Cipher` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/Cipher.html)

When using a different JDK release, consult **the documentation and release notes for your exact runtime version** to confirm current values and limits. Never treat a default list taken from another release's documentation as a universal baseline.