# Reading JDK 24 Algorithm Lists, Providers, and Security Compatibility Changes

## 1. Objectives and version scope

This lesson belongs to the **JDK 24 Security Configuration** chapter of module `JAVA_VERSION_JAVA24`, focusing on **inventorying actual algorithms, JCA/JCE/JSSE providers, and security properties** before upgrading an application. New Java 24 features such as Stream Gatherers, Class-File API, virtual threads, AOT, and post-quantum cryptography can coexist in the same runtime, yet **security** specifically must be verified against the **exact provider, JDK build, configuration, and peer** in use.

After this lesson, you will be able to:

1. Read JCA provider and algorithm lists via the CLI `java -XshowSettings:security` or the Java APIs `Security.getProviders`, `Security.getAlgorithms`, and `Provider.getServices`.
2. Distinguish **engine/service algorithm names** from provider implementations, security constraints, and the **cipher suite actually negotiated in TLS**.
3. Inspect `$JAVA_HOME/conf/security/java.security`, `security.provider.n` order, `jdk.tls.disabledAlgorithms`, `jdk.certpath.disabledAlgorithms`, and `jdk.jar.disabledAlgorithms`.
4. Pinpoint key JDK 24 changes: **ML-KEM (JEP 496)**, **ML-DSA (JEP 497)**, **KDF API preview (JEP 478)**, security-property file inclusion, wildcard TLS restrictions, disabling `TLS_RSA_*`, PKCS#11/TLS 1.3 updates, and **permanently disabling the Security Manager (JEP 486)**.
5. Write a standalone Java 24 program to collect a **provider inventory**, query algorithm lists, inspect the provider actually chosen for engines, and view TLS settings.
6. Diagnose compatibility errors such as `NoSuchAlgorithmException`, `InvalidKeyException`, and `SSLHandshakeException`, and test upgrades to a supported JDK.

> **Status as of 2026-11-29:** JDK 24 is a **non-LTS** release past its regular support cycle, so production deployments should use a vendor-supported JDK with security patches applied. JDK 24 **adds standard implementations** of ML-KEM and ML-DSA; the `javax.crypto.KEM` API has been standard since JDK 21. The `javax.crypto.KDF` API was **preview in JDK 24** and standardized in **JDK 25 (JEP 510)**. By JDK 27, **JEP 527** adds hybrid ML-KEM + ECDHE to TLS 1.3; never claim that merely having the ML-KEM primitive in JDK 24 means JDK 24 TLS uses hybrid post-quantum key exchange by default.

Algorithms and configuration can vary by **vendor, feature release, update release, OS, provider/HSM, and `jlink` image**. Output printed on the learner's machine is **better evidence** than an algorithm table copied from old docs.

## 2. Understanding the four layers of Java Security

```text
Java application (JCA / JCE / JSSE)
     |
     v
Engine API and algorithm name
    MessageDigest, Mac, Cipher, Signature, KEM,
    KeyAgreement, KeyPairGenerator, SSLContext ...
     |
     v
Provider registry and services
    SUN, SunJCE, SunRsaSign, SunEC, SunJSSE,
    SunPKCS11 (when configured), vendor/HSM providers
     |
     v
Security properties / algorithm constraints
    security.provider.n
    jdk.tls.disabledAlgorithms
    jdk.certpath.disabledAlgorithms
    jdk.jar.disabledAlgorithms
    truststore, key size, certificate policy ...
     |
     v
Actual crypto operation / TLS handshake
    key material, provider, peer, signature scheme,
    certificate chain, named groups, cipher suites
```

| Layer | Question | How to observe |
|---|---|---|
| **API/Engine** | Is there an API or engine to call? | `KEM.getInstance("ML-KEM")`, `Signature.getInstance("ML-DSA")`, `Cipher.getInstance("AES/GCM/NoPadding")` |
| **Provider** | Who implements the algorithm? | `Security.getProviders()`, `Provider.getService(...)`, `engine.getProvider()` if API supports it |
| **Security policy** | Is it restricted in TLS, cert paths, or signed JARs? | `Security.getProperty(...)`, `-XshowSettings:security:properties` |
| **Protocol/Peer** | Do both sides actually agree on algorithms and trust each other? | `SSLParameters`, handshake test, `javax.net.debug=ssl:handshake` |

**A provider advertising a service does not prove every input/key is accepted**, nor does it prove a cipher suite is allowed in TLS. A *supported* cipher suite is not necessarily *enabled*, and an *enabled* cipher suite still requires peer support, a suitable certificate, and a successful handshake.

Examples:

- `MessageDigest("SHA-256")`: computes a digest, **does not authenticate the sender**.
- `Mac("HmacSHA256")`: MAC using a **shared secret**.
- `Signature("ML-DSA")`: signs/verifies signatures; **does not encrypt payloads**.
- `KEM("ML-KEM")`: establishes a shared secret via encapsulation/decapsulation; **does not encrypt JSON**.
- `Cipher("AES/GCM/NoPadding")`: encrypts and authenticates data using a symmetric key with an appropriate IV/nonce.
- `SSLContext("TLS")`: TLS protocol using providers/certificates/constraints; does not automatically enable every JCA algorithm in the registry.

## 3. Common providers in Oracle/OpenJDK 24

JCA relies on a **service-provider architecture**, where providers can be searched in priority order. Avoid hardcoding a specific provider when the application does not require specialized keys/HSMs.

| Provider | Functional group | Important notes |
|---|---|---|
| **SUN** | Core `MessageDigest`, keystores, certificates, and **ML-DSA** `Signature`/key factory/keypair since Java 24 | JEP 497 / FIPS 204, ML-DSA-44/65/87 parameter sets |
| **SunJCE** | `Cipher`, `Mac`, symmetric keys, **ML-KEM** `KEM` and key generation since Java 24 | JEP 496 / FIPS 203, ML-KEM-512/768/1024 parameter sets |
| **SunRsaSign** | RSA signatures and related operations | Check key constraints and protocol signature schemes |
| **SunEC** | EC/ECDH, X25519/X448, EdDSA | Module `jdk.crypto.ec` must be in the runtime if used |
| **SunJSSE** | TLS/DTLS, `SSLContext`, key/trust managers | Cipher suite/protocol config is distinct from the Cipher engine list |
| **SunPKCS11** | Bridge to PKCS#11 modules/tokens/HSMs when configured with a native library | Do not treat a listed service name as proof the token/HSM can execute it |
| **XMLDSig** | XML Digital Signature | May have separate algorithm/policy restrictions |
| **OS/vendor providers** | E.g. SunMSCAPI (Windows), HSM/cloud providers | Depends on OS/vendor/provider priority and configuration |

Oracle generally recommends:

```java
Signature sig = Signature.getInstance("ML-DSA");
// Rather than hardcoding:
// Signature sig = Signature.getInstance("ML-DSA", "SUN");
```

**Exception:** when a private key resides in an HSM and cannot be exported, or compliance specifically requires it, select the provider **deliberately** and run an actual `initSign`/`sign`. Merely seeing `"SunPKCS11"` does not prove the key slot, firmware, algorithm mechanism, or authorization is ready.

### 3.1. Inventory checklist

| Engine type | Example algorithms (runtime-dependent) | Notes |
|---|---|---|
| `MessageDigest` | SHA-256, SHA3-256 | Hashing |
| `Mac` | HmacSHA256 | Keyed MAC |
| `Cipher` | AES/GCM/NoPadding, ChaCha20-Poly1305 | Algorithm + mode + padding/transformation |
| `Signature` | Ed25519, RSASSA-PSS, ML-DSA | Signatures require verifying trusted public keys |
| `KeyPairGenerator` | RSA, EC, ML-KEM, ML-DSA | Select explicit parameter sets |
| `KeyFactory` | RSA, ML-KEM, ML-DSA | Encoded key format and provider |
| `KEM` | ML-KEM, ML-KEM-512/768/1024 | Standard KEM API since JDK 21 |
| `KeyAgreement` | X25519, ECDH | Do not confuse with KEM |
| `KeyStore` | PKCS12, JKS, and hardware keystores per provider | Keystore type is not a crypto cipher suite |
| `SSLContext` | TLS, TLSv1.3 | Context is also governed by JSSE policy |
| `KDF` | HKDF-SHA256 in JDK 24 preview | Do not treat preview KDF as a final API on JDK 24 |

**Do not use** MD5, RC4, DES, TLS 1.0/1.1, or `TLS_RSA_*` in new designs simply because the service still appears in a provider list. Legacy services may remain to read old data while JSSE or certificate constraints reject them.

## 4. Quick read-only CLI commands

On JDK 24 or newer JDKs supporting these launcher options:

```bash
java --version
javac --version

java -XshowSettings:security -version
java -XshowSettings:security:properties -version
java -XshowSettings:security:providers -version
java -XshowSettings:security:tls -version
```

Each command can print many lines and may write to stderr depending on the launcher. They are **read-only** and do not modify security policy.

To view system properties and confirm the exact runtime:

```bash
java -XshowSettings:properties -version
```

On Linux/macOS, invoke the **absolute path** to your application's `$JAVA_HOME/bin/java`. On Windows PowerShell:

```powershell
$env:JAVA_HOME
Get-Command java | Select-Object Source
java -XshowSettings:security:providers -version
```

**Do not trust only your local terminal** when production runs as a Windows Service, IDE launch, container, or different `jlink` runtime. A custom runtime image may include fewer providers than a full JDK, especially providers in separate modules like `jdk.crypto.ec`.

### 4.1. Security properties vs System properties

| Kind | How to read | Examples |
|---|---|---|
| **Security property** | `java.security.Security.getProperty(name)` | `jdk.tls.disabledAlgorithms`, `jdk.certpath.disabledAlgorithms` |
| **System property** | `System.getProperty(name)` | `javax.net.ssl.trustStore`, `jdk.tls.server.newSessionTicketCount` |
| **Provider registry** | `Security.getProviders()` | Ordered list of providers |
| **Provider services** | `p.getServices()`, `p.getService(type, algorithm)` | Advertised services |
| **Algorithm name set** | `Security.getAlgorithms("Signature")` | Algorithm names for an engine type |
| **Supported TLS** | `SSLContext.getDefault().getSupportedSSLParameters()` | Supported protocols/suites, not necessarily enabled |
| **Default-enabled TLS** | `SSLContext.getDefault().getDefaultSSLParameters()` | Default-enabled protocols/suites, not yet negotiated |

**Common mistake:** `System.getProperty("jdk.tls.disabledAlgorithms")` may return `null` even when TLS is restricted. Because it is a **security property**, read it with `Security.getProperty`. Some **specifically designated** security properties have system-property overrides in newer JDKs; never assume every key can be overridden with `-Dkey=value`.

## 5. JDK 24 security changes to include in compatibility reviews

| Change | What JDK 24 provides | Upgrade evaluation |
|---|---|---|
| **JEP 496 — ML-KEM** | `SunJCE` provides `KEM`, `KeyFactory`, `KeyPairGenerator` for ML-KEM-512/768/1024 per NIST FIPS 203 | Having the primitive does not mean every peer or JSSE already uses PQC in TLS |
| **JEP 497 — ML-DSA** | `SUN` provides `Signature`, `KeyPairGenerator`, `KeyFactory` for ML-DSA-44/65/87 per FIPS 204 | Check key formats, certificates, PKIX, HSMs, signing/verifying apps |
| **JEP 478 — KDF Preview** | `javax.crypto.KDF` API with HKDF in **preview** | Requires preview flags to build/run on Java 24; Java 25 finalized it in JEP 510 |
| **Include security properties** | `java.security` and other security-properties files can contain `include <path>` | Enables layered config management; understand ordering, file permissions, and precedence |
| **TLS cipher suite wildcards** | `jdk.tls.disabledAlgorithms` supports patterns like `TLS_RSA_*` | Patterns follow JDK-supported syntax; do not generalize wildcards to every property |
| **`TLS_RSA_*` disabled by default** | TLS cipher suites using *static RSA key exchange* are no longer negotiated by default | Servers/clients supporting only static RSA may fail handshakes |
| **TLS 1.3 tickets** | System property `jdk.tls.server.newSessionTicketCount` accepts 0–10, default 1 | Evaluate session resumption behavior; do not confuse with encryption algorithms |
| **SunPKCS11 and AES-CTS** | When a token supports `CKM_AES_CTS`, the provider can support AES/CTS if `cipherTextStealingVariant` is properly set | Variant CS1/CS2/CS3 must match native PKCS#11; never enable blindly |
| **JEP 486 — Security Manager** | Security Manager **cannot be re-enabled** at startup/runtime since JDK 24 | Sandbox models based on `java.policy`/Security Manager no longer work |
| **Signed JAR verification** | `jarsigner -verify` warns when a signature file references entries that were removed | Add artifact integrity tests; do not ignore warnings |

### 5.1. Choosing the right algorithm and parameter set

**Standard** JCA example on JDK 24:

```java
import java.security.KeyPairGenerator;
import java.security.Signature;
import java.security.spec.NamedParameterSpec;
import javax.crypto.KEM;

// ML-KEM and ML-DSA are two distinct engines.
KeyPairGenerator kemKeys = KeyPairGenerator.getInstance("ML-KEM");
kemKeys.initialize(NamedParameterSpec.ML_KEM_768);

KeyPairGenerator dsaKeys = KeyPairGenerator.getInstance("ML-DSA");
dsaKeys.initialize(NamedParameterSpec.ML_DSA_65);

KEM kem = KEM.getInstance("ML-KEM");
Signature signature = Signature.getInstance("ML-DSA");
```

This snippet is an **in-method illustration**. To produce actual signatures or shared secrets, you still must generate keys and execute the proper operations. Never call `Cipher.getInstance("ML-KEM")` to encrypt a payload, or `KeyAgreement.getInstance("ML-DSA")`.

**KDF in Java 24 is still preview:** `KDF.getInstance("HKDF-SHA256")` will not compile by default on JDK 24 without preview enabled. To avoid preview dependencies, applications can use a vetted HKDF library/provider or standard `Mac` APIs following RFC 5869; on JDK 25+, consider the finalized KDF API. **Do not treat a JDK 24 preview API as an immutable contract across all releases.**

### 5.2. Do not equate “TLS_RSA is banned” with “RSA certificates are banned”

`TLS_RSA_*` targets **cipher suites using static RSA key exchange**, which lack forward secrecy such as ECDHE provides. This **does not mean** all RSA certificates, RSA signatures, or `TLS_ECDHE_RSA_*` suites are disabled.

```text
TLS_RSA_WITH_AES_128_GCM_SHA256
  -> TLS_RSA_* pattern: disabled in JDK 24 default configuration

TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256
  -> uses ECDHE key exchange; not TLS_RSA_*,
     still subject to other constraints/provider/certificate/peer rules

TLS_AES_128_GCM_SHA256 (TLS 1.3)
  -> TLS 1.3 cipher suite name; does not describe static RSA key exchange
```

**Do not remove `TLS_RSA_*` from security policy as a “quick fix” for production handshakes**: that weakens policy. The right solution is upgrading peers/load balancers to support TLS 1.2 with ECDHE or TLS 1.3, configuring suitable ciphers/certificates, and testing end-to-end.

### 5.3. TLS 1.0/1.1 were disabled earlier, not newly in 24

Some provider docs list `TLSv1`/`TLSv1.1` in *supported* lists or protocol tables. However, on modern JDKs they are typically **disabled by default via `jdk.tls.disabledAlgorithms`**. Distinguish:

1. **Supported:** the engine recognizes the protocol/cipher suite at the implementation level.
2. **Enabled by default:** the set turned on in a context after reading policy.
3. **Actually negotiated:** the outcome of a handshake with a specific peer, certificate chain, and security constraints.

In compatibility reports, **never state “TLSv1.0 is enabled by default” merely because it appears in the supported list**.

## 6. Reading and managing security properties properly

### 6.1. Master security file

In JDK 24 (path under the active runtime):

```text
$JAVA_HOME/conf/security/java.security
```

Key sections worth reading:

```properties
# Structural illustration; do not copy verbatim as a replacement file.
security.provider.1=SUN
security.provider.2=SunRsaSign
security.provider.3=SunEC
security.provider.4=SunJSSE
security.provider.5=SunJCE

jdk.tls.disabledAlgorithms=SSLv3, TLSv1, TLSv1.1, RC4, \
    TLS_RSA_*, ...
jdk.certpath.disabledAlgorithms=...
jdk.jar.disabledAlgorithms=...
```

The `...` ellipses above **are not valid configuration syntax**; actual values vary across updates/vendors. Always **read the running copy** and never delete or overwrite restrictions without a reviewed security policy.

**Provider order:** `security.provider.1` has higher priority than `security.provider.2` when a factory looks up an algorithm without a specified provider. However, actual provider selection also involves **key/provider compatibility, engine semantics, and dynamic conditions**. For `javax.crypto.KEM`, the encapsulator/decapsulator provider may only be determined when created with an **actual key**; `KEM.getInstance` alone does not confirm the final provider.

### 6.2. Security properties differ from system properties

Read policy via:

```java
String tls = java.security.Security.getProperty(
        "jdk.tls.disabledAlgorithms");
System.out.println(tls);
```

Passing `-Djdk.tls.disabledAlgorithms=...` **is not a guaranteed general mechanism** to override the security property of the same name. Some newer JDKs allow **certain specific properties** to be overridden, but rely on that only when explicitly documented for the **exact version**.

Conversely, `-Djdk.tls.server.newSessionTicketCount=2` is a **system property** documented by JDK 24 to configure TLS 1.3 session ticket counts. It is a specialized operational setting; leave it unchanged unless clearly needed.

### 6.3. Supplemental configuration without modifying the vendor file

The JDK supports an **additional security properties file** when launching an application:

```bash
java -Djava.security.properties=/etc/myapp/java-extra.security \
     -XshowSettings:security:properties -version
```

One equals sign after `java.security.properties` means **append**, where matching keys from the later file override earlier values. **Two equals signs** (`-Djava.security.properties==...`) **completely replace** the master security file, easily dropping providers/restrictions; **not recommended** for ordinary profiles.

In JDK 24 you can also use `include` **inside a security properties file**:

```text
# Illustrative example inside a security-properties file:
include /etc/myapp/security/company-profile.security
```

An `include` line is processed **where encountered**, so order/overrides matter. If an included file changes, the next startup may load different contents even with the same command line: control file permissions, checksums, and release provenance.

**Do not directly edit a shared `$JAVA_HOME/conf/security/java.security`** to fix a single application unless you have distribution/rollback plans for that entire JDK. In CI, keep supplemental files in a trusted, version-controlled artifact with restricted write permissions.

### 6.4. Warning: changing policy at runtime may be too late

`Security.setProperty(name, value)` exists, yet several components read security properties **early and cache** the result. Calling it after JSSE/PKIX has initialized may **fail to affect existing engines**, even though `Security.getProperty` returns the new value.

For reproducible behavior:

1. Configure **before initializing crypto engines**, preferably at startup.
2. Use controlled master/provider policies and security-file overlays.
3. Do not mutate properties inside request handlers or across threads while TLS is active.
4. Start a fresh runtime and test actual behavior, rather than just printing the property after `setProperty`.

### 6.5. Properties worth inventorying

| Security property | Scope |
|---|---|
| `security.provider.n` | Provider priority order |
| `jdk.tls.disabledAlgorithms` | Disables protocols, cipher suites, key-exchange/signature constraints in JSSE |
| `jdk.certpath.disabledAlgorithms` | Algorithm/key-size limits during **certificate path validation** |
| `jdk.jar.disabledAlgorithms` | Algorithm limits for signed JAR validation |
| `jdk.security.legacyAlgorithms` | Marks legacy algorithms for priority/compatibility behavior; **not necessarily a hard ban like disabledAlgorithms** |
| `keystore.type` | Default keystore type when an API omits it |
| `ssl.KeyManagerFactory.algorithm` | Default JSSE key-manager factory algorithm |
| `ssl.TrustManagerFactory.algorithm` | Default JSSE trust-manager factory algorithm |

Do not conflate `jdk.jar.disabledAlgorithms` with `jdk.certpath.disabledAlgorithms`: a signed JAR and a TLS certificate chain follow **different policies/validation paths**. Nor should you assume an algorithm is banned across **every JCA engine** merely because it appears in `jdk.tls.disabledAlgorithms`.

## 7. CLI tools for reading security and diagnostics

### 7.1. Viewing effective properties, providers, TLS

```bash
java -XshowSettings:security:properties -version
java -XshowSettings:security:providers -version
java -XshowSettings:security:tls -version
```

Check provider order and record configured key constraints **on the target runtime**. To log how files and includes are loaded:

```bash
java -Djava.security.debug=properties \
     -XshowSettings:security:properties -version
```

`-Djava.security.debug=properties` helps investigate the **origin and order of security properties**, and can emit many lines; avoid enabling it broadly in production. In an application making real TLS connections:

```bash
java -Djavax.net.debug=ssl:handshake -jar app.jar
```

Inspect `ClientHello`, `ServerHello`, protocols, cipher suites, certificate validation, and alerts. **Logs may contain internal info and sensitive metadata**, so collect only in secure environments with limited retention.

### 7.2. Inspecting truststores and signed artifacts

To list default trust anchors found by `keytool`:

```bash
keytool -list -cacerts
```

It may prompt for a keystore password when required by the CLI. **Never put passwords in command history, CI logs, or source code**; manage them through an approved secrets manager/mechanism.

For a properly signed JAR:

```bash
jarsigner -verify -verbose -certs signed-app.jar
```

JDK 24 adds warnings when a signature file references entries that are no longer present. **Do not treat “has signature files” as proof code integrity is intact**: inspect verification status, disabled algorithms, certificate validity, and organizational policy.

**Never turn a missing CA in the truststore into an excuse to disable TLS verification**, swap in a “trust all” TrustManager, or skip hostname verification. Fix it by updating the CA/certificate chain and truststore properly, then testing against the real peer.

## 8. Post-Java 24 version changes to be aware of

| Topic | Java 24 | Java 25–27 / newer deployments |
|---|---|---|
| ML-KEM | SunJCE supports ML-KEM parameter sets (JEP 496) | Still supported; verify providers, encoded keys, and policies |
| ML-DSA | SUN supports ML-DSA parameter sets (JEP 497) | Still supported; PKIX/JWS/HSM depend on implementation/protocol |
| `javax.crypto.KDF` | **Preview** (JEP 478) | **Final since Java 25** (JEP 510) |
| Hybrid ML-KEM + ECDHE in TLS 1.3 | **Not automatically present from JEP 496** | **JDK 27 JEP 527** supports hybrid TLS via SunJSSE when both peers support it |
| `java.security` include | Added in Java 24 | Continues to exist; control files/provenance |
| `TLS_RSA_*` | Disabled by default | Keep reviewing restrictions per newer JDK/build; do not re-enable to mask errors |
| Security Manager | Permanently disabled (JEP 486) | Do not use Java Security Manager as a sandbox |
| CA roots and constraints | Per JDK 24/update build | **Can change in each security update**; diff effective config |

**Example encoding change:** Some update releases after JDK 24 added ML-KEM/ML-DSA private key encodings aligned with newer RFCs. Therefore **never assume `PrivateKey.getEncoded()` has a fixed length across JDKs/providers**, or treat successful keypair generation as proof other libraries can import/export the key. When migrating, test with vectors, PKIX/PKCS#8/X.509, and documented key formats.

**JEP 527 provides key exchange support**, not automatic replacement of all TLS signatures with ML-DSA; nor does it guarantee a peer or middlebox will negotiate hybrid just because the client runs JDK 27. Check the **actually selected named group** in the TLS handshake and both sides' policies.

## 9. Java 24 program: inventorying active algorithms and providers

Create **`SecurityCatalog24.java`**. The example uses **standard APIs available** in JDK 24; it does not import preview `javax.crypto.KDF` and does not require `--enable-preview`.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.Provider;
import java.security.Security;
import java.security.Signature;
import java.security.spec.NamedParameterSpec;
import java.util.Arrays;
import java.util.Set;
import java.util.TreeSet;

import javax.crypto.Cipher;
import javax.crypto.KEM;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLParameters;

public final class SecurityCatalog24 {

    private static void printProperty(String name) {
        System.out.println(name + " = " + Security.getProperty(name));
    }

    private static void printService(String type, String algorithm) {
        System.out.print(type + "." + algorithm + ": ");
        boolean found = false;

        for (Provider p : Security.getProviders()) {
            Provider.Service service = p.getService(type, algorithm);
            if (service != null) {
                if (found) System.out.print(", ");
                System.out.print(p.getName());
                found = true;
            }
        }
        if (!found) System.out.print("<not advertised>");
        System.out.println();
    }

    private static void printAlgorithms(String type) {
        Set<String> algorithms = new TreeSet<>(
                String.CASE_INSENSITIVE_ORDER);
        algorithms.addAll(Security.getAlgorithms(type));

        System.out.println(type + " algorithm names: "
                + algorithms.size());
        int printed = 0;
        for (String name : algorithms) {
            if (printed == 12) break; // readable output, not exhaustive.
            System.out.println("  " + name);
            printed++;
        }
        if (algorithms.size() > printed) {
            System.out.println("  ... (more names omitted)");
        }
    }

    private static void probeEngines() {
        try {
            Signature sig = Signature.getInstance("ML-DSA");
            System.out.println("ML-DSA Signature provider: "
                    + sig.getProvider().getName());

            KeyPairGenerator gen =
                    KeyPairGenerator.getInstance("ML-DSA");
            gen.initialize(NamedParameterSpec.ML_DSA_65);
            KeyPair keys = gen.generateKeyPair();

            byte[] message = "provider-smoke-test"
                    .getBytes(StandardCharsets.UTF_8);
            sig.initSign(keys.getPrivate());
            sig.update(message);
            byte[] signature = sig.sign();

            Signature verifier = Signature.getInstance("ML-DSA");
            verifier.initVerify(keys.getPublic());
            verifier.update(message);
            boolean valid = verifier.verify(signature);
            System.out.println("ML-DSA sign/verify: " + valid
                    + "; signature bytes: " + signature.length);
            if (!valid) {
                throw new IllegalStateException(
                        "ML-DSA verification failed");
            }
        } catch (GeneralSecurityException ex) {
            System.out.println("ML-DSA unavailable or unusable: "
                    + ex.getClass().getSimpleName()
                    + " / " + ex.getMessage());
        }

        try {
            KeyPairGenerator generator =
                    KeyPairGenerator.getInstance("ML-KEM");
            generator.initialize(NamedParameterSpec.ML_KEM_768);
            KeyPair receiver = generator.generateKeyPair();

            KEM kem = KEM.getInstance("ML-KEM");
            KEM.Encapsulator sender =
                    kem.newEncapsulator(receiver.getPublic());
            KEM.Encapsulated encapsulated = sender.encapsulate();
            KEM.Decapsulator recipient =
                    kem.newDecapsulator(receiver.getPrivate());

            byte[] encapsulation = encapsulated.encapsulation();
            boolean same = java.security.MessageDigest.isEqual(
                    encapsulated.key().getEncoded(),
                    recipient.decapsulate(encapsulation).getEncoded());

            System.out.println("ML-KEM encapsulator provider: "
                    + sender.providerName());
            System.out.println("ML-KEM encapsulation bytes: "
                    + encapsulation.length
                    + "; shared secret matches: " + same);
            if (!same) {
                throw new IllegalStateException(
                        "ML-KEM shared secrets differ");
            }
            // Never print or log shared secrets/private keys.
        } catch (GeneralSecurityException ex) {
            System.out.println("ML-KEM unavailable or unusable: "
                    + ex.getClass().getSimpleName()
                    + " / " + ex.getMessage());
        }

        try {
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            System.out.println("AES-GCM Cipher provider: "
                    + cipher.getProvider().getName());
        } catch (GeneralSecurityException ex) {
            System.out.println("AES-GCM unavailable: "
                    + ex.getMessage());
        }
    }

    public static void main(String[] args) throws Exception {
        System.out.println("Java version: " + Runtime.version());
        System.out.println("Vendor: " + System.getProperty("java.vendor"));
        System.out.println("Java home: " + System.getProperty("java.home"));

        System.out.println("\n== Provider order ==");
        for (Provider p : Security.getProviders()) {
            System.out.println(p.getName() + " "
                    + p.getVersionStr() + " : " + p.getInfo());
        }

        System.out.println("\n== Services ==");
        printService("Signature", "ML-DSA");
        printService("KeyPairGenerator", "ML-KEM");
        printService("KEM", "ML-KEM");
        printService("Cipher", "AES"); // Base algorithm.

        System.out.println("\n== Partial algorithm names ==");
        printAlgorithms("Signature");
        printAlgorithms("KEM");
        printAlgorithms("Cipher");

        System.out.println("\n== Security properties ==");
        printProperty("jdk.tls.disabledAlgorithms");
        printProperty("jdk.certpath.disabledAlgorithms");
        printProperty("jdk.jar.disabledAlgorithms");
        printProperty("keystore.type");

        System.out.println("\n== Crypto operation probes ==");
        probeEngines();

        System.out.println("\n== Default TLS context ==");
        SSLContext context = SSLContext.getDefault();
        SSLParameters defaults = context.getDefaultSSLParameters();
        SSLParameters supported = context.getSupportedSSLParameters();
        System.out.println("Enabled protocols: "
                + Arrays.toString(defaults.getProtocols()));
        System.out.println("Supported protocols: "
                + Arrays.toString(supported.getProtocols()));
        System.out.println("Enabled suite count: "
                + defaults.getCipherSuites().length);
        System.out.println("Supported suite count: "
                + supported.getCipherSuites().length);
    }
}
```

### Compile and run

```bash
java --version
javac --version
javac SecurityCatalog24.java
java SecurityCatalog24
```

**No preview needed**, and no external dependencies for a standard JDK 24 build with full crypto providers. A custom runtime or different JDK provider may omit ML-KEM/ML-DSA support; the example prints **unavailable** rather than assuming every vendor includes them. `SSLContext.getDefault()` can fail if the runtime was configured without a required TLS provider; that indicates a configuration issue to investigate.

### Reading the output properly

- **Provider order:** listed per **runtime configuration**. Do not assume SUN is at position 1 or SunPKCS11 is always present in every environment.
- **Service names:** `Provider.getService("Cipher", "AES")` checks the base algorithm; a concrete transformation like `AES/GCM/NoPadding` is also verified via `Cipher.getInstance(...)`.
- **Algorithm listing:** prints at most 12 names per engine to keep output concise; **not an exhaustive list**. For a full inventory, remove the limit and save controlled artifacts.
- **ML-DSA probe:** both creates the engine **and signs/verifies bytes**, which is better than checking the registry alone.
- **ML-KEM probe:** `KEM.getInstance` can defer implementation selection; `KEM.Encapsulator.providerName()` reflects the provider chosen when instantiated with a concrete key. The test never logs the shared secret.
- **TLS supported vs enabled:** only shows **context configuration**, not proof that a server accepted a protocol/suite. End-to-end handshakes are required.
- **Do not hardcode fixed sample output values**: provider/algorithm counts, ordering, and constraints can differ even between two patch-level builds of the same JDK.

**Example limitation:** the KEM test uses `SecretKey.getEncoded()` to compare two shared secrets on a software provider. An HSM with non-exportable keys may forbid exporting; with HSMs, test using operations performed inside the provider (derive/MAC/encrypt), **never force-export secret keys** to compare directly.

## 10. Scenario-based compatibility test table

| Scenario | Symptom | What to verify | Recommended action |
|---|---|---|---|
| **Legacy TLS peer with only `TLS_RSA_*`** | `SSLHandshakeException`, `handshake_failure` | ClientHello/ServerHello, server ciphers, `jdk.tls.disabledAlgorithms` | Upgrade server config for ECDHE/TLS 1.3; do not re-open static-RSA as a long-term fix |
| **TLSv1/TLSv1.1 peer** | `protocol_version`, `no appropriate protocol` | Enabled vs supported protocols and disabled policies | Upgrade protocol to TLS 1.2/1.3 |
| **Legacy certificate chain** | CertPath validation failed, key-size or signature algorithm constrained | `jdk.certpath.disabledAlgorithms`, chain, truststore | Replace certificates/CA/algorithms accordingly; never use a trust-all TrustManager |
| **Signed JAR** | `jarsigner -verify` entry warning, weak signature | `jdk.jar.disabledAlgorithms`, validity, JAR integrity | Re-sign/repackage from a trusted source |
| **ML-KEM engine** | `NoSuchAlgorithmException` or `InvalidKeyException` | SunJCE/provider, key format, ML-KEM parameter set | Use a supporting JDK/provider and matching parameter set |
| **ML-DSA signature** | `NoSuchAlgorithmException` or verify returns false | SUN/provider, signed bytes, public key and parameter set | Test actual signing/verifying and verify public key identity |
| **HSM/PKCS#11** | Provider named yet sign/cipher fails | Native token, slot login, mechanisms, AES-CTS variant | Update provider config/vendor driver; run real operations |
| **KDF API** | Compile missing class/preview warning on JDK 24 | JEP 478 preview API and flags | Move to the standard API in JDK 25+ or supported derivation |
| **Security Manager dependency** | JVM error when enabling `java.security.manager` | JEP 486, startup flags, legacy dependencies | Remove Security Manager; move sandboxing/least privilege to OS/container |
| **Custom `jlink` runtime** | Full JDK works yet image hits crypto errors | Stripped modules/providers (`jdk.crypto.ec`, `jdk.crypto.cryptoki`, ...) | Add required modules/service providers, relink, and retest |
| **Different truststore in container** | Local TLS succeeds, production fails | `java.home`, `cacerts`, environment-specific truststore | Pin truststore/cert chain; compare SHA-256 and versions |
| **JDK 27 hybrid TLS** | ML-KEM supported yet connection still uses pure X25519 | JEP 527, named groups, peer/proxy TLS version | Inspect selected group in handshake rather than inferring from API presence |

### Methodical TLS troubleshooting sequence

```text
1. java --version, full build/vendor
2. -XshowSettings:security:tls/properties
3. SSLContext enabled vs supported
4. Run handshake with target peer, temporary debug enabled
5. Inspect negotiated protocol + cipher suite + certificate chain
6. Check constraints / truststore / client auth
7. Fix peer/CA/config properly, run integration tests
8. Pin artifacts and rollback plan
```

In TLS 1.3, a suite name like `TLS_AES_128_GCM_SHA256` **does not indicate** the named group used for key exchange. To confirm JDK 27 hybrid PQC, read the **selected named group**, not merely the cipher suite.

## 11. Security upgrade checklist: JDK 24 → supported JDK

1. **Pin the actual runtime.** Record `java --version`, vendor/build, OS/CPU, command line, `java.home`, and module list if using `jlink`.
2. **Export inventory.** Capture `-XshowSettings:security:properties`, `:providers`, `:tls`, and Java provider probe output; never log secrets.
3. **Annotated security config diff.** Compare providers, priorities, `jdk.tls.disabledAlgorithms`, `jdk.certpath.disabledAlgorithms`, `jdk.jar.disabledAlgorithms`, truststores, property includes, and patches.
4. **Evaluate cryptography.** Test `Signature`, `Cipher`, `KEM`, `KeyAgreement`, `KeyFactory` using **real policy-compliant keys**; choose explicit ML-KEM/ML-DSA parameter sets when applicable.
5. **Test TLS 1.2/1.3.** Connect to all critical upstreams/downstreams, testing mTLS, hostname validation, certificate revocation where used, cipher suites, and named groups.
6. **Verify HSM providers.** Distinguish provider presence, service registration, token login, key import/export, actual operations, and FIPS/CMVP validation.
7. **Remove Security Manager dependencies.** Never rely on `-Djava.security.manager=allow` or `java.policy` as a sandbox starting in Java 24.
8. **Never downgrade policy to fix handshakes.** Avoid re-enabling `TLS_RSA_*`, TLS 1.0/1.1, or banned algorithms unless formal policy grants a bounded exception with mitigations; default to upgrading the peer.
9. **Check signed artifacts.** Run `jarsigner -verify`, verify provenance/SBOM, CA trust, disabled algorithms, and checksums before deploying.
10. **Integration tests + canary.** Compare TLS error rates, certificate path errors, handshake latency/CPU, peak load, and signature/KEM errors; maintain JDK/config rollback and patching plans.

**For AOT/custom runtime images:** security providers and policies must reside inside the tested artifact. A packaged runtime image does not automatically receive host JDK patches; you must **relink + test + redeploy** when the JDK is patched.

**For code using virtual threads:** high concurrency increases the importance of testing TLS handshakes, session resumption, and proxies under realistic load; however, no “virtual-thread-only” security property is automatically enabled just by using virtual threads.

## 12. Common misunderstandings

| Misunderstanding | Accurate understanding |
|---|---|
| “Having the `KEM` service means TLS automatically enables ML-KEM.” | The KEM primitive is separate from JSSE handshakes. JDK 27 JEP 527 adds hybrid TLS support, still dependent on the peer. |
| “ML-DSA and ML-KEM perform the same function.” | ML-DSA is for **signatures**; ML-KEM is for **key encapsulation**. |
| “Use `KDF` directly on JDK 24 without preview.” | The KDF API is **preview** in JDK 24 and final in JDK 25. |
| “An algorithm in `getAlgorithms()` is always usable in TLS.” | TLS has JSSE constraints, peer support, certificate validation, and negotiation. |
| “Supported protocols mean enabled.” | **No**; the JDK may recognize TLSv1 while policy blocks it. |
| “Banning `TLS_RSA_*` means banning all RSA certificates.” | It targets static RSA key-exchange suites. RSA signatures/certificates follow separate rules. |
| “Re-enabling TLS_RSA is a good bug fix.” | No; upgrade the peer to ECDHE/TLS 1.3 and keep forward secrecy. |
| “`System.getProperty` reads every security property.” | Use `Security.getProperty` for security constraints. |
| “Setting a Security property after creating SSLContext always takes effect.” | Not guaranteed; some values may be cached early. |
| “`-Djava.security.properties==file` only overrides one key.” | **Double equals** replaces the master file and can strip critical providers/policies. |
| “`getInstance` succeeding proves every key/HSM works.” | Must actually run `initSign`/`sign` or encapsulate/cipher on the target provider/key. |
| “Java 24 still uses Security Manager to sandbox plugins.” | **False**: permanently disabled starting in JDK 24. |
| “JDK 24 ML-KEM already carries FIPS 140 validation.” | Complying with the **FIPS 203 algorithm** does not mean the provider/HSM holds a **FIPS 140 certificate**. |
| “New JDK patches don't affect security config.” | CA roots, disabled algorithms, providers, and protocol behavior can change in update releases. |
| “Small `jlink` images surely still include all crypto providers.” | Modules/services may be missing; verify on **`image/bin/java`**. |

## 13. Exercises and completion criteria

### Exercises

1. Run `java -XshowSettings:security:providers -version` and record the provider order in your **active JDK**; why shouldn't you assume the Oracle docs order applies across all vendors?
2. With `SecurityCatalog24`, print available `Signature.ML-DSA`, `KEM.ML-KEM`, and `Cipher.AES` services. Distinguish service listing from actual signing/encapsulation results.
3. Compare the output of `Security.getProperty("jdk.tls.disabledAlgorithms")` and `System.getProperty("jdk.tls.disabledAlgorithms")`. Why can they differ?
4. Locate `TLS_RSA_*` in JDK 24 constraints. Why does this **not ban** `TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256` even though it contains `RSA`?
5. In a TLS test, `getSupportedSSLParameters()` still lists TLS 1.0 while `getDefaultSSLParameters()` does not. Interpret supported/disabled/negotiated.
6. Given a legacy application using `-Djava.security.manager=allow` for sandboxing, state the Java 24 error and alternative isolation mechanisms.
7. In CI, you need to add a PKCS#11 provider for an HSM. Why is seeing the `SunPKCS11` name insufficient to confirm the algorithm can sign?
8. Compare the `javax.crypto.KDF` API between JDK 25+ and JDK 24. Which version needs preview, and which is final?
9. Two microservices upgrade JDKs differently and one hits `SSLHandshakeException`. Build a checklist covering version/build, TLS debug, security constraints, cert chain, provider, and peer.
10. On JDK 27 with a compatible peer, inspect the TLS 1.3 hybrid named group. Why doesn't `TLS_AES_128_GCM_SHA256` indicate whether ML-KEM is in use?

### Completion checklist

- [ ] Read `java --version` and `-XshowSettings:security:properties|providers|tls` accurately.
- [ ] Use `Security.getProviders()`, `Provider.getService()`, and `Security.getAlgorithms()`.
- [ ] Distinguish engine/provider support, security policy, supported/enabled, and TLS negotiated.
- [ ] Know `SUN` supports ML-DSA and `SunJCE` supports ML-KEM since JDK 24 in matching Oracle/OpenJDK builds.
- [ ] Know the KDF API is **preview in JDK 24** and **final in JDK 25**.
- [ ] Know `security.provider.n`, `jdk.tls.disabledAlgorithms`, `jdk.certpath.disabledAlgorithms`, and `jdk.jar.disabledAlgorithms`.
- [ ] Understand including security-property files and single vs double equals when specifying overlays.
- [ ] Understand `TLS_RSA_*` is disabled by default in JDK 24, distinct from RSA certificates and `ECDHE_RSA` suites.
- [ ] Know Security Manager is permanently disabled since JDK 24.
- [ ] Never hardcode provider/algorithm/security property values from an older JDK as a universal standard.
- [ ] Know JDK 27 JEP 527 supports hybrid TLS while requiring negotiated-group verification.
- [ ] Maintain integration tests for TLS/certpath/signed JAR/HSM, recording vendor/full build and rollback plans.

## 14. Official and still-valid references

1. [Oracle JDK 24 — The Security Properties File](https://docs.oracle.com/en/java/javase/24/security/security-properties-file.html) — file path, provider priority, includes, overlays, debug.
2. [Oracle JDK 24 — JDK Providers Documentation](https://docs.oracle.com/en/java/javase/24/security/oracle-providers.html) — SUN, SunJCE, SunJSSE, SunPKCS11, ML-KEM, and ML-DSA tables.
3. [Oracle JDK 24 — Security Updates](https://docs.oracle.com/en/java/javase/24/migrate/security-updates.html) — JDK 24 changes for includes, TLS patterns, PKCS#11, tickets, and RSASSA-PSS names.
4. [Oracle — JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html) — `TLS_RSA_*`, Security Manager, TLS tickets, SunPKCS11, signed JARs.
5. [Inside Java — JDK 24 Security Enhancements](https://inside.java/2025/04/08/jdk24-security-enhancements/) — JEP 496/497, JEP 478, and security updates.
6. [OpenJDK — JEP 496: ML-KEM](https://openjdk.org/jeps/496) — ML-KEM implementation in JDK 24.
7. [OpenJDK — JEP 497: ML-DSA](https://openjdk.org/jeps/497) — ML-DSA implementation in JDK 24.
8. [OpenJDK — JEP 478: KDF API (Preview)](https://openjdk.org/jeps/478) and [JEP 510: KDF API](https://openjdk.org/jeps/510) — preview vs standard.
9. [OpenJDK — JEP 486: Permanently Disable the Security Manager](https://openjdk.org/jeps/486) — Security Manager sandbox can no longer be enabled.
10. [Oracle JDK 24 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/24/security/java-secure-socket-extension-jsse-reference-guide.html) — supported/enabled TLS, restrictions, certificates.
11. [Oracle JDK 24 — Troubleshooting Security](https://docs.oracle.com/en/java/javase/24/security/troubleshooting-security.html) — `-XshowSettings:security` and debugging.
12. [Oracle JDK 24 — Java Security API `Security`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/security/Security.html) — provider registry, algorithm listing, and security properties.
13. [Oracle JDK 24 — Java API `Provider`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/security/Provider.html) — service registry and provider descriptions.
14. [Oracle JDK 24 — Java API `KEM`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/KEM.html) — key-based provider selection in encapsulator/decapsulator.
15. [OpenJDK — JEP 527: Post-Quantum Hybrid Key Exchange for TLS 1.3](https://openjdk.org/jeps/527) — hybrid TLS in JDK 27.
16. [Oracle JDK 27 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/27/security/java-secure-socket-extension-jsse-reference-guide.html) — comparing hybrid groups and TLS security on newer JDKs.
