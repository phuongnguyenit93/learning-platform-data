# Auditing Cryptographic Providers, TLS, Certificates, and Active Security Configuration

## 1. Purpose of Security Verification During a JDK Upgrade

A Java application may compile and start cleanly after switching JDKs yet still fail when calling HTTPS services, reading private keys, validating certificates, or using hardware providers. The cause typically lies in the active security configuration: a different provider is selected, an algorithm was placed on a restricted list, the truststore changed, TLS handshake negotiation differs, or an obsolete security API no longer works.

This lesson belongs to the **Upgrade Impact** chapter of the **JAVA_VERSION_JAVA25** module, covering the topic **“Auditing Cryptographic Providers, TLS, Certificates, and Active Security Configuration”**. It sets Java 25 as the learning baseline and compares subsequent changes through JDK 27, the current GA line as of **27-11-2026**. Oracle JDK changes are explicitly noted by distribution; other JDK vendors may package different providers, truststores, and security properties.

The goal is to build a reproducible pre- and post-upgrade verification procedure, confirm the providers and security properties actually in effect, verify TLS/certificates against policy, and base rollout decisions on evidence.

### After This Lesson, You Will Be Able To

1. Identify the exact JDK vendor, build, JVM, and active providers.
2. Inspect provider order, cryptographic services, and the provider actually chosen for an operation.
3. Distinguish system properties from Java security properties.
4. Read and manage algorithm restrictions for TLS, certificate paths, and JCE.
5. Inspect keystores, truststores, certificate chains, hostnames, and revocation.
6. Investigate TLS handshakes using JSSE debugging and negotiated session details.
7. Evaluate key security changes between JDK 25, 26, and 27.
8. Detect code still depending on the disabled Security Manager.
9. Design a test matrix and rollout checklist for applications using custom providers, PKCS#11, or HSMs.

## 2. Four Layers to Verify

When saying “the application uses provider X and TLS Y”, separate four layers:

| Layer | Content | Examples to Record |
| --- | --- | --- |
| Runtime | Actual Java binary starting the process | JDK vendor, full version, VM name, OS, architecture |
| Provider | Registered JCA/JSSE implementations and priority order | `SUN`, `SunRsaSign`, `SunEC`, `SunJSSE`, `SunJCE`, `SunPKCS11`, or third-party providers |
| Security configuration | Policies and restrictions loaded into the JVM | `security.provider.n`, `jdk.tls.disabledAlgorithms`, `jdk.certpath.disabledAlgorithms` |
| Connection/trust material | TLS settings and certificates used in real sessions | `SSLContext`, truststore, keystore, certificate chain, protocol, cipher suite, named group |

One machine may have multiple JDKs installed; containers may use a different binary than the host; an application may build multiple `SSLContext` instances with different trust managers. Therefore, testing on a developer machine does not replace checking inside the production process.

## 3. Confirming the Running JDK, Vendor, and Update Level

Start with the exact binary in the deployment environment:

~~~bash
java -version
java -XshowSettings:properties -version
~~~

Record at least these properties:

| Property | Meaning |
| --- | --- |
| `java.version` | Java version |
| `java.runtime.version` | Full runtime version/build |
| `java.vendor` | JDK vendor |
| `java.vm.name` | JVM implementation |
| `java.vm.vendor` | JVM vendor |
| `java.vm.version` | VM version/build |
| `os.name` | Operating system |
| `os.arch` | CPU architecture |
| `java.home` | Actual runtime directory |

If the process is launched by a service manager, container entrypoint, or custom script, verify the exact executable the process invokes; do not rely solely on `JAVA_HOME` in an interactive terminal.

### Track the Security Baseline, Not Just the Major Version

CPU updates can add distrust policies, modify truststores, and patch security bugs even without changing the major version. According to Oracle's consolidated release notes, as of 17-11-2026 the security baselines are:

| Oracle JRE family | Security baseline |
| --- | --- |
| JDK 27 | `27.0.1.1+4` |
| JDK 25 | `25.0.5.1+4` |
| JDK 21 | `21.0.13.1+4` |

These are Oracle's baselines at publication time; other vendors have their own update schedules and build numbers. Always cross-check your vendor's security baseline and apply Critical Patch Updates (CPUs) per organizational policy. Do not treat an initial GA release as a long-term deployment target. [Oracle JDK 27 Consolidated Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html)

## 4. What Are Providers and How Does Provider Order Matter?

JCA (Java Cryptography Architecture) defines engine APIs such as `Cipher`, `Signature`, `MessageDigest`, `KeyFactory`, `KeyStore`, and `SecureRandom`. JSSE provides engines for TLS connections such as `SSLContext`, `KeyManagerFactory`, and `TrustManagerFactory`. Providers supply concrete implementations for each service and algorithm.

A JDK typically distributes implementations across multiple providers. On Oracle JDK 25, for example, the common list includes:

| Provider | Typical Role |
| --- | --- |
| `SUN` | `MessageDigest`, `SecureRandom`, certificate/path services, and foundational services |
| `SunRsaSign` | RSA signatures |
| `SunEC` | Elliptic-curve cryptography |
| `SunJSSE` | TLS/DTLS, `SSLContext`, trust/key manager factories |
| `SunJCE` | `Cipher`, `MAC`, `SecretKeyFactory`, and JCE services |
| `SunPKCS11` | Adapter to cryptographic tokens/HSMs via a native PKCS#11 library |
| `SunMSCAPI` / `Apple` | Integration with OS key stores or cryptographic services on those platforms |

Actual providers depend on modules, vendor, and build. Do not assume every JDK shares the same list or order.

### Provider Order

The `security.provider.n` properties in `java.security` define provider priority order. When an application calls a factory without specifying a provider, the JVM searches for a matching implementation in priority order. An earlier provider can change which implementation gets selected after an upgrade or when adding a new provider.

Oracle recommends that general-purpose applications avoid pinning provider names in every `getInstance` call. Generic calls let the runtime choose an appropriate implementation and avoid coupling to provider names specific to a single distribution. Pinning a provider may still be needed when compliance, HSMs, or policies explicitly mandate an implementation; in that case, test both the algorithm and the provider on the target environment. [JDK Providers Documentation](https://docs.oracle.com/en/java/javase/25/security/oracle-providers.html)

## 5. Listing Providers and Confirming the Selected Provider

Registered providers can be listed in Java:

~~~java
import java.security.Provider;
import java.security.Security;

public class ProviderInventory {
    public static void main(String[] args) {
        int position = 1;
        for (Provider provider : Security.getProviders()) {
            System.out.printf(
                    "%d. %s %s%n",
                    position++,
                    provider.getName(),
                    provider.getVersionStr());

            provider.getServices().stream()
                    .filter(service ->
                            service.getType().equals("Cipher")
                            || service.getType().equals("Signature")
                            || service.getType().equals("KeyStore")
                            || service.getType().equals("KeyFactory")
                            || service.getType().equals("SSLContext")
                            || service.getType().equals("TrustManagerFactory"))
                    .limit(12)
                    .forEach(service -> System.out.printf(
                            "   %s.%s%n",
                            service.getType(),
                            service.getAlgorithm()));
        }
    }
}
~~~

This list shows which providers and services are registered. It does not yet prove which service is picked for a specific operation.

### Printing the Provider for a Real Operation

~~~java
import java.security.Security;
import javax.crypto.Cipher;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

public class SelectedProvider {
    public static void main(String[] args) throws Exception {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        SSLContext sslContext = SSLContext.getInstance("TLS");
        TrustManagerFactory trustManagers =
                TrustManagerFactory.getInstance(
                        TrustManagerFactory.getDefaultAlgorithm());

        System.out.println("Cipher: " + cipher.getProvider().getName());
        System.out.println("SSLContext: " + sslContext.getProvider().getName());
        System.out.println(
                "TrustManagerFactory: "
                        + trustManagers.getProvider().getName());

        System.out.println(
                "Default KMF algorithm: "
                        + javax.net.ssl.KeyManagerFactory.getDefaultAlgorithm());
        System.out.println(
                "Default TMF algorithm: "
                        + TrustManagerFactory.getDefaultAlgorithm());
    }
}
~~~

The factories in this example are created via default provider selection. If production explicitly specifies a provider, add a test using that exact overload and record the returned provider.

### When Should You Pin a Provider?

- FIPS/compliance policy mandates a specific certified cryptographic module and configuration.
- Private keys reside inside an HSM and must be operated through the matching PKCS#11 provider.
- An algorithm requires a vendor-controlled implementation.
- The application has an operational contract requiring a fixed implementation across deployments.

Absent such requirements, prefer JCA's default provider selection. When pinning a provider, document the rationale, version, required services/algorithms, and how to test during JDK upgrades.

## 6. Checking Whether a Provider Supports the Right Services and Algorithms

A provider may be registered yet not support the algorithm the application calls. Do not check only the provider name.

Example checking essential services:

~~~java
import java.security.Provider;
import java.security.Security;

public class CheckCryptoServices {
    public static void main(String[] args) {
        String[][] required = {
                {"Cipher", "AES/GCM/NoPadding"},
                {"Signature", "SHA256withRSA"},
                {"MessageDigest", "SHA-256"},
                {"KeyFactory", "RSA"},
                {"KeyStore", "PKCS12"},
                {"SSLContext", "TLS"},
                {"TrustManagerFactory", "PKIX"}
        };

        for (String[] requirement : required) {
            String type = requirement[0];
            String algorithm = requirement[1];
            boolean found = false;

            for (Provider provider : Security.getProviders()) {
                if (provider.getService(type, algorithm) != null) {
                    System.out.printf(
                            "%s.%s -> %s%n",
                            type, algorithm, provider.getName());
                    found = true;
                }
            }

            if (!found) {
                System.out.printf(
                        "MISSING: %s.%s%n", type, algorithm);
            }
        }
    }
}
~~~

This example is an initial inventory. Some providers use aliases or different transformation names; final verification still requires instantiating the engine object and running an actual test operation.

With PKCS#11, an algorithm may be advertised by the provider while the token, firmware, or native library does not support the underlying mechanism. Verify token configuration, slots, login, key attributes, and real operations—do not rely solely on service listings.

## 7. Reading Active Security Properties

Security properties differ from system properties:

- `System.getProperty(...)` reads system properties, typically set with `-Dname=value`.
- `Security.getProperty(...)` reads Java security properties loaded from security files or set with `Security.setProperty(...)`.
- `System.setProperty(...)` does not replace `Security.setProperty(...)`.
- Several security properties are read and cached when `java.security.Security` initializes. Setting them afterward may have no effect and does not necessarily throw an exception.

Example reading relevant values:

~~~java
import java.security.Security;

public class ActiveSecurityProperties {
    public static void main(String[] args) {
        String[] names = {
                "security.provider.1",
                "security.provider.2",
                "jdk.tls.disabledAlgorithms",
                "jdk.tls.legacyAlgorithms",
                "jdk.certpath.disabledAlgorithms",
                "jdk.crypto.disabledAlgorithms",
                "jdk.security.caDistrustPolicies"
        };

        for (String name : names) {
            System.out.println(
                    name + " = " + Security.getProperty(name));
        }
    }
}
~~~

Not every property exists in every JDK release. For instance, `jdk.crypto.disabledAlgorithms` was added in JDK 26; on JDK 25, its value can be `null`. Record both the release and the actual value rather than inferring from a property list in another document.

### Diagnostic Tools

On JDK 25 and later:

~~~bash
java -XshowSettings:security -version
~~~

To observe security properties file loading and values:

~~~bash
java -Djava.security.debug=properties -jar app.jar
~~~

On JDK 27, you can inspect security properties of a running process directly:

~~~bash
jcmd <pid> VM.security_properties
~~~

This is a new command in JDK 27, useful for verifying production processes. On JDK 25, use `-XshowSettings:security`, debug logging, or a Java snippet reading `Security.getProperty`.

Do not publish broad debug logs in public places. Output can expose providers, policies, config paths, and implementation details.

## 8. The `java.security` File and Loading Custom Configurations

The master security properties file is typically located at:

~~~text
<java-home>/conf/security/java.security
~~~

This file holds provider registrations, algorithm constraints, and default security settings.

### Appending an Additional Configuration File

Use this system property at startup:

~~~bash
java -Djava.security.properties=file:/opt/app/security-extra.properties -jar app.jar
~~~

A single equals sign appends the additional file to the master security properties. Duplicate property names override earlier values according to processing order.

### Replacing the Entire Master File

~~~bash
java -Djava.security.properties==file:/opt/app/security-replacement.properties -jar app.jar
~~~

A double equals sign tells the JVM to use the specified file instead of the master file. This is a high-risk configuration: if the replacement file omits default provider registrations or algorithm restrictions, the runtime can change drastically or become weakened. Use only when your organization manages the entire file and runs dedicated testing.

### Including Configuration Files

The JDK supports the `include` directive inside security properties files. This allows splitting policies across files, such as a shared baseline profile and environment-specific profiles.

~~~properties
include /opt/java-security/profiles/prod.security
~~~

Included files and all parent directories must be writable only by trusted accounts. If an unauthorized user can alter the file or swap a parent directory, they can override security properties and weaken JVM protections.

### Dynamic Changes in Code

`Security.setProperty(name, value)` can be used when an application must adjust a security property before the corresponding component initializes. However, production policy should not depend on late dynamic changes because several values are cached and never re-read.

Prefer startup-managed configuration, version-controlled policy files, verifying final effective values, and testing initialization order. [The Security Properties File](https://docs.oracle.com/en/java/javase/25/security/security-properties-file.html)

## 9. Three Algorithm Restriction Layers to Distinguish

When upgrading JDKs, algorithm errors commonly involve three distinct security properties:

| Property | Applied Layer | Role |
| --- | --- | --- |
| `jdk.tls.disabledAlgorithms` | TLS/DTLS in the JSSE implementation | Restricts protocols, cipher suites, key sizes, and signature schemes in handshakes |
| `jdk.certpath.disabledAlgorithms` | Certificate path validation | Restricts signature algorithms, key sizes, and conditions in chains |
| `jdk.crypto.disabledAlgorithms` | JCE services | Restricts algorithms at the JCE layer such as `Cipher` or `MessageDigest` |

`jdk.crypto.disabledAlgorithms` was added in JDK 26. When upgrading from Java 25 to JDK 26/27, inspect this new property alongside the TLS and CertPath properties; do not treat them as one combined list.

In addition, `jdk.tls.legacyAlgorithms` flags legacy algorithms that JSSE may negotiate only when no better choice exists. If an algorithm is on both the legacy list and disabled by a property or `AlgorithmConstraints`, it will not be negotiated.

These security properties are implementation details; Oracle documentation explicitly notes that other JSSE implementations are not required to use the same properties or semantics. For other vendors, consult the actual provider's documentation.

## 10. Understanding the Impact of `jdk.tls.disabledAlgorithms`

JDK 25 introduces an important default change: SHA-1 is disabled in TLS/DTLS 1.2 handshake signatures. The following schemes are added to `jdk.tls.disabledAlgorithms`:

- `rsa_pkcs1_sha1 usage HandshakeSignature`
- `ecdsa_sha1 usage HandshakeSignature`
- `dsa_sha1 usage HandshakeSignature`

This targets handshake signatures and should not be misread as blocking all SHA-1 data in every context through the same property. Certificate paths have their own property and policy.

An older server may still send a certificate chain yet fail to complete the handshake if it offers only blocked signature schemes. The proper fix is to update the server/certificate/signature configuration to a supported algorithm and test compatibility with modern clients.

**Do not remove SHA-1 from the disabled list as a quick production fix.** If a transitional exception is unavoidable, it requires a risk assessment, narrow endpoint scope, removal deadline, and security approval.

## 11. Checking TLS Protocols and Cipher Suites

For new applications, use TLS 1.3, and TLS 1.2 when compatibility requires it. Do not configure SSLv3, TLS 1.0, or TLS 1.1 as fallback options.

Protocols and cipher suites supported by the runtime can be inspected using `SSLContext`:

~~~java
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLParameters;

public class TlsCapabilities {
    public static void main(String[] args) throws Exception {
        SSLContext context = SSLContext.getDefault();
        SSLParameters defaults = context.getDefaultSSLParameters();
        SSLParameters supported = context.getSupportedSSLParameters();

        System.out.println("Provider: " + context.getProvider().getName());
        System.out.println("Default protocols:");
        for (String protocol : defaults.getProtocols()) {
            System.out.println("  " + protocol);
        }

        System.out.println("Supported protocols:");
        for (String protocol : supported.getProtocols()) {
            System.out.println("  " + protocol);
        }

        System.out.println("Default cipher suites:");
        for (String suite : defaults.getCipherSuites()) {
            System.out.println("  " + suite);
        }
    }
}
~~~

The supported list is not the same as the enabled list. A protocol/cipher may exist in the provider yet be disabled by security properties or left off by default.

### Do Not Pin Cipher Suites Prematurely

Hard-coding a cipher suite list can block default JDK improvements and break compatibility when providers add TLS 1.3 or hybrid key exchange. Pin only when clear interoperability/compliance requirements exist; prefer letting JSSE apply safe defaults and verify the negotiated session.

## 12. Ensuring Hostname Verification in TLS Clients

A valid trust chain alone does not prove the server matches the hostname the application intends to reach. HTTPS clients require endpoint identification to prevent connecting to a server with a valid certificate issued to a different name.

Example using `SSLSocket` for HTTPS:

~~~java
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLParameters;
import javax.net.ssl.SSLSession;
import javax.net.ssl.SSLSocket;
import java.util.Arrays;

public class HttpsTlsProbe {
    public static void main(String[] args) throws Exception {
        String host = args[0];
        int port = Integer.parseInt(args[1]);

        try (SSLSocket socket = (SSLSocket) SSLContext.getDefault()
                .getSocketFactory()
                .createSocket(host, port)) {

            SSLParameters parameters = socket.getSSLParameters();
            parameters.setProtocols(new String[] {"TLSv1.3", "TLSv1.2"});
            parameters.setEndpointIdentificationAlgorithm("HTTPS");
            socket.setSSLParameters(parameters);

            socket.startHandshake();

            SSLSession session = socket.getSession();
            System.out.println("Protocol: " + session.getProtocol());
            System.out.println("Cipher: " + session.getCipherSuite());
            System.out.println("Peer: " + session.getPeerPrincipal());
        }
    }
}
~~~

This is a probe for HTTPS. For non-HTTPS TLS protocols, select the corresponding endpoint identity policy. Do not disable hostname verification to force a failing certificate to connect.

Do not install a `TrustManager` that always trusts or a `HostnameVerifier` that always returns `true`. “Trust all certificates” snippets defeat peer authentication and are never an upgrade solution.

## 13. Distinguishing Keystores and Truststores

The two store types serve distinct roles:

| Store | What It Holds | When Used |
| --- | --- | --- |
| Keystore | Application's own private keys and certificate chains; may also hold secret keys | TLS servers, mutual TLS clients, or digital signing |
| Truststore | Trusted certificate entries acting as trust anchors | Verifying peer/CA certificates |

In JSSE, common system properties are:

- `javax.net.ssl.keyStore` and `javax.net.ssl.keyStoreType`: specify the keystore for default key managers.
- `javax.net.ssl.trustStore` and `javax.net.ssl.trustStoreType`: specify the truststore for default trust managers.

When stores use passwords, avoid putting passwords directly on command lines or scripts exposed to process inspection/logs. Prefer secret managers, restricted-permission secret mounts, or secure callbacks/configuration.

### PKCS12

`PKCS12` is the default keystore type in modern JDKs. Check the runtime value with:

~~~java
System.out.println(java.security.KeyStore.getDefaultType());
~~~

When migrating older stores, convert formats only after verifying entry types, certificate chains, key passwords, and provider support. Do not change store formats at the same time as changing trust policies if you want to isolate failures cleanly.

## 14. Inspecting `cacerts` and Certificate Chains

List the JDK's default trust anchors:

~~~bash
keytool -list -cacerts
~~~

Inspect a custom truststore:

~~~bash
keytool -list -v -keystore truststore.p12 -storetype PKCS12
~~~

Inspect a certificate file before importing:

~~~bash
keytool -printcert -file root-ca.pem -v
~~~

Verify the SHA-256 fingerprint against an independent trusted source from the CA or issuing organization. Do not import a certificate as a trust anchor merely because it was sent over a connection or found in a config file.

When adding a CA to an application truststore:

~~~bash
keytool -importcert -alias internal-root-ca -file root-ca.pem -keystore truststore.p12 -storetype PKCS12
~~~

The command prompts for interactive confirmation. Verify the fingerprint before accepting. Avoid using `-noprompt` for importing trust anchors without controlled, independent verification.

### Fields to Verify in a Chain

- Are Subject and Issuer in the expected order and hierarchy?
- Are certificates within their validity periods?
- Does Subject Alternative Name include the hostname the client connects to?
- Does Basic Constraints properly mark CA status for intermediates/roots?
- Do Key Usage and Extended Key Usage match server/client authentication?
- Are signature algorithms and public key sizes still accepted by policy?
- Can the chain build up to a trust anchor the application genuinely trusts?
- Does revocation policy require OCSP or CRL?

`keytool -list` helps inspect entries and fingerprints, yet successfully parsing a certificate does not guarantee path validation or hostname verification will succeed.

## 15. Checking Truststore Changes When Upgrading the JDK

The default truststore can change between updates. A connection that succeeded on an older JDK may fail after upgrading because a CA was distrusted or a certificate chain expired.

A notable change in Oracle JDK 27:

- Two WISeKey Global GB and GC roots were added to `cacerts`.
- In JDK `27.0.1.0.3`, emSign/eMudhra and Comodo AAA roots were removed from `cacerts`.
- Compromised eMudhra intermediates were also placed on the blocked list; chains containing these intermediates can fail TLS session establishment and JAR signature validation.

These changes reflect Oracle JDK trust policy and specific updates. Other vendors may maintain different truststores. When upgrading, diff aliases/fingerprints between old and new truststores, identify dependent endpoints using those CAs, and work with the CA/operations team to update valid chains.

Do not manually re-add a distrusted CA merely to restore connectivity. Grant exceptions only with a risk assessment and approved policy. [Oracle JDK 27 Consolidated Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html)

## 16. Certificate Paths, OCSP, and CRL

Certificate path validation verifies more than individual certificate signatures. It also evaluates trust anchors, validity, basic constraints, key usage, algorithm constraints, and related policies.

If the application enables revocation checking, also check:

- Are CRL Distribution Points and OCSP responder URIs reachable?
- Are connection and read timeouts reasonable?
- Do proxies/firewalls block CA/OCSP/CRL access?
- Is the CRL overly large or malformed?
- Does the application handle unknown/revoked statuses per security policy?

In JDK 27, the property `com.sun.security.crl.maxSize` limits the size of CRLs downloaded over URI during certificate path validation; the default is 20 MiB. CRLs exceeding the threshold are not processed. You can enable `-Djava.security.debug=certpath` to inspect path validation details and active limits.

Do not disable revocation checking merely to bypass network errors. Diagnose the network, timeout, or CRL issue first, then design fallback behavior matching system risk policy.

## 17. Notable Cryptographic Changes in Java 25

JDK 25 includes several changes to include in upgrade testing:

| Change | Impact to Check |
| --- | --- |
| SHA-1 disabled in TLS/DTLS 1.2 handshake signatures | Older endpoints supporting only SHA-1 handshake signatures may fail to handshake |
| `SunJCE` PBE `SecretKeyFactory` supports Unicode passwords via UTF-8 | Verify encrypted key compatibility across different JDKs/providers |
| `SHAKE128-256` and `SHAKE256-512` added to the `SUN` provider | Check application/provider lookup if using the new digest algorithms |
| `SunPKCS11` adds HKDF support | Verify native PKCS#11 library, token, and real mechanisms |
| TLS Keying Material Exporters supported in JSSE/`SunJSSE` | Applications can extract EKM from TLS sessions for application protocols requiring exporters |
| TLS signature schemes can be disabled per TLS scope | Check signature policy for handshake vs. certificate usage |
| XML Security for Java updated to 3.0.5 and JAR validation strengthened | Test XML signatures and signed JARs used in integration workflows |

TLS exporters in Java 25 are provided through `ExtendedSSLSession.exportKeyingMaterialData(...)` or `exportKeyingMaterialKey(...)`. This is keying material bound to the TLS session; do not use exporter output directly as passwords or application keys without clear protocol design, label/context separation, and key lifecycle management.

For Unicode PBE passwords, Java 25 `SunJCE` switched to UTF-8. If encrypted keys are produced by another provider or implementation, test round-trips with identical charset/algorithm parameters instead of assuming all libraries encode passwords the same way. [JDK 25 Security Updates](https://docs.oracle.com/en/java/javase/25/migrate/security-updates.html) · [JDK 25 Release Notes](https://www.oracle.com/java/technologies/javase/25-relnote-issues.html)

## 18. Changes from JDK 26 Through JDK 27

When Java 25 is the baseline, subsequent changes can directly impact providers and TLS.

| Release | Change | What to Verify |
| --- | --- | --- |
| JDK 26 | Added `jdk.crypto.disabledAlgorithms` at the JCE layer | `Cipher`/`MessageDigest` restricted by new policy may fail to instantiate |
| JDK 26 | `SunX509` `KeyManager` adds algorithm constraints and certificate checks | Test applications using custom `SunX509` `KeyManagerFactory` |
| JDK 27 | TLS 1.3 key agreement uses `Generic` key algorithm for shared secrets | Third-party JCE providers must support `Generic` keys; otherwise handshakes may report “Could not generate secret” |
| JDK 27 | TLS 1.3 hybrid key exchange: `X25519MLKEM768`, `SecP256r1MLKEM768`, `SecP384r1MLKEM1024` | Check negotiated named group and compatibility with peers, proxies, HSMs/providers |
| JDK 27 | `ffdhe6144` and `ffdhe8192` removed from default named groups list | Re-add only for specific compatibility needs after evaluating cost |
| JDK 27 | TLS 1.3 supports zlib certificate compression, enabled by default | Test middleboxes/TLS peers for compatibility issues |
| JDK 27 | `javax.net.debug` syntax validated more strictly | Fix debug scripts using suboptions without a parent |
| JDK 27 | `jcmd VM.security_properties` added | Allows inspecting security properties of a running process |
| JDK 27 | `jdk.security.password.allowSystemIn` property added | Can block tools from reading passwords from stdin when no Console exists |

### Hybrid Key Exchange Is Not Post-Quantum Certificate Signatures

Hybrid key exchange combines a classical algorithm with a quantum-resistant algorithm to protect session key agreement. It does not convert certificate chains, certificate signatures, or trust anchors to post-quantum. Plan certificate/signature migration separately.

In JDK 27, `X25519MLKEM768` is preferred by default when both peers support it. You can confirm the negotiated group via JSSE handshake debugging and inspecting `key_share` in ServerHello.

### Custom Providers and `Generic` Secret Keys

With `SunJSSE`, changing TLS 1.3 key agreement to `Generic` is generally transparent. If an application replaces `SunJCE` with another JCE provider, confirm that provider supports the `Generic` key algorithm. Otherwise, TLS 1.3 handshakes can fail with `SSLHandshakeException` and message “Could not generate secret”.

This is why you must test the provider's `SSLContext`, `KeyAgreement`, `SecretKeyFactory`, and `Cipher` together in a real TLS flow, rather than testing only application AES encryption in isolation.

## 19. Debugging TLS Handshakes Without Weakening Security

Enable targeted debugging in test/staging environments:

~~~bash
java -Djavax.net.debug=ssl:handshake -jar app.jar
~~~

This option shows protocol versions, extensions, signature schemes, named groups, certificate chains, and negotiation details. On JDK 27, suboptions such as `verbose`, `packet`, or `plaintext` must accompany a valid parent option; malformed configs may be ignored. You can view supported options with:

~~~bash
java -Djavax.net.debug=help -version
~~~

Do not enable `plaintext` in production or send TLS debug logs to uncontrolled channels. Debugging can leak metadata, certificates, endpoints, and configuration details; `packet`/`plaintext` tracing carries higher risk.

### What to Look For in a Handshake

- Does ClientHello offer TLS 1.3/TLS 1.2 according to policy?
- Which protocol and cipher suite does ServerHello select?
- Was any signature scheme excluded by `jdk.tls.disabledAlgorithms`?
- Is there a named group supported by both sides?
- Was the full certificate chain sent and verified successfully?
- Does the hostname/SAN match?
- Which trust anchor or intermediate caused path validation to fail?
- Does TLS 1.3 key agreement fail when using a custom provider?
- Does the peer support hybrid groups or certificate compression?

If failure happens before certificate validation, focus on protocols, ciphers, signatures, groups, and providers. If failure happens after receiving certificates, focus on truststore, chain, algorithm constraints, hostname, and revocation.

## 20. Security Manager Is Disabled: Checking Legacy Dependencies

Since JDK 24, the Security Manager is permanently disabled. JDK 25 cannot enable it at startup or install a custom Security Manager at runtime. The system `java.policy` file has been removed; security/system properties solely serving Security Manager are ignored.

When upgrading legacy applications, search for these dependencies:

- Launching the JVM with `-Djava.security.manager` or similar values.
- Calling `System.setSecurityManager(...)`.
- Relying on `SecurityManager.checkPermission` to sandbox plugins.
- Using `AccessController.doPrivileged` as a security boundary.
- Granting file/network permissions via `java.policy` policy files.

Related APIs may return `null`/`false`, execute actions directly, or throw exceptions depending on the method. `doPrivileged` no longer provides a privilege boundary. Replace it with OS/container isolation, process boundaries, service identities, filesystem/network permissions, secret isolation, and dedicated sandboxes if running untrusted code.

This is a mandatory compatibility check for systems upgrading from older JDKs; never build new designs around the Security Manager. [Security Manager Is Permanently Disabled](https://docs.oracle.com/en/java/javase/25/security/security-manager-is-permanently-disabled.html)

## 21. Pre-Rollout Verification Workflow for Providers, TLS, and Certificates

Execute step-by-step on the exact application artifact and a production-like staging environment.

### Step 1 — Establish Runtime Baseline

Record:

- JDK vendor, full version, build, and VM name.
- OS, CPU architecture, and container image digest.
- Provider list and provider order.
- Key security properties.
- Keystore/truststore types, file checksums, aliases, and certificate fingerprints.
- Relevant JSSE system properties and JVM flags.

### Step 2 — Verify Provider Services

- Run the provider inventory.
- Instantiate real `Cipher`, `Signature`, `KeyFactory`, `SSLContext`, and `TrustManagerFactory` engines.
- Record the provider returned for each engine.
- Verify PKCS#11/HSM slots, login, mechanisms, and key attributes.
- If pinning a provider, verify it supplies all required services in real flows.

### Step 3 — Compare Security Properties

Compare at minimum:

- `security.provider.n`
- `jdk.tls.disabledAlgorithms`
- `jdk.tls.legacyAlgorithms`
- `jdk.certpath.disabledAlgorithms`
- `jdk.crypto.disabledAlgorithms` if supported by target JDK
- `jdk.security.caDistrustPolicies`
- Custom OCSP/CRL and TLS properties used by the application.

Save the actual values from the running process, not just intended config files.

### Step 4 — Verify Certificate Material

- Compare truststore and `cacerts` aliases/fingerprints.
- Check expiry, SAN, EKU, KeyUsage, issuer/subject, signature algorithms, and key sizes.
- Verify chains against real endpoints.
- Verify OCSP/CRL if policy enables revocation checking.
- Verify fingerprints out-of-band before importing CAs.
- Assess trust/distrust changes across every JDK update.

### Step 5 — Verify TLS Handshakes

- Test TLS 1.3 and TLS 1.2 per policy.
- Verify hostname checking.
- Record protocol, cipher suite, peer principal, and named group.
- Test mutual TLS if used.
- Test internal, partner, proxy, and load-balancer endpoints.
- On JDK 27, test hybrid key exchange and custom provider `Generic` key support.

### Step 6 — Run Security Regression Tests

- Sign/verify data using the target provider.
- Encrypt/decrypt sample payloads using active algorithms.
- Read keystores and private keys using the exact provider.
- Verify TLS fails closed when certificates have wrong hostnames, are expired, untrusted, or use forbidden algorithms.
- Verify signed JARs/XML signatures if the system uses them.
- Confirm logs contain no passwords, private keys, or secret material.

### Step 7 — Canary and Rollback

Deploy to a small group of instances. Monitor TLS handshake failure rates, certificate path errors, provider exceptions, handshake latency, OCSP/CRL errors, and connectivity to partner systems. You can roll back to the previous JDK build if regressions occur, yet never retain a runtime with unpatched vulnerabilities solely to avoid compatibility errors; instead update the peer/configuration or provider.

## 22. Common Upgrade Errors

| Symptom | Possible Cause | Investigation Direction |
| --- | --- | --- |
| `NoSuchAlgorithmException` | Provider lacks the service/algorithm or policy restricts it | Inspect provider inventory, services, and disabled algorithms |
| `NoSuchProviderException` | Code pins a provider missing from the new vendor/build | Check provider list; consider default provider selection |
| TLS handshake fails with handshake signature error | Peer supports only SHA-1 TLS 1.2 signatures or a disallowed signature scheme | Inspect `jdk.tls.disabledAlgorithms` and upgrade peer |
| `PKIX path building failed` | Missing intermediate/trust anchor, invalid chain, or distrusted CA | Inspect certpath debug, truststore, and certificate chain |
| `No subject alternative DNS name matching` | Hostname absent from SAN or wrong endpoint identity | Issue certificate with valid SAN; keep hostname verification |
| TLS 1.3 reports “Could not generate secret” | Custom JCE provider lacks `Generic` key algorithm on JDK 27 | Update provider or use a supporting build; re-test TLS 1.3 |
| TLS 1.3 does not negotiate hybrid group | Peer or middlebox does not support the named group | Check ServerHello `key_share` and network middleboxes |
| Certificate import succeeded yet TLS still fails | Imported leaf cert by mistake, wrong truststore, or path policy still blocks | Check actual store loaded by process and chain validation |
| PKCS#11 provider cannot see key | Wrong slot/token/login, mechanism, or key attributes | Inspect native library, token configuration, and provider logs |
| Password prompt fails in pipeline | stdin redirected, no console, or JDK 27 stdin password policy | Check `jdk.security.password.allowSystemIn` and secret input method |
| TLS debug option has no effect | `javax.net.debug` syntax violates parent/suboption relationship | Run `javax.net.debug=help` on the running JDK |
| Security properties unchanged despite `setProperty` | Property was already read/cached earlier | Configure at startup and verify final effective values |

## 23. Practical Exercise: Auditing an Application Before Upgrading from Java 25 to JDK 27

### Context

A Spring Boot service uses default `SunJSSE`, a PKCS#11 provider for HSM access, an internal truststore, and connects to several HTTPS endpoints. The team is preparing to move the runtime from JDK 25 to JDK 27.

### Tasks

1. Record Java vendor, full build, VM, OS, and CPU of the current JDK 25.
2. Export the provider list, provider order, and required services.
3. Capture active security properties from the running process.
4. List truststore/`cacerts` entries and save fingerprints of relevant CAs.
5. Check certificate chains, SAN, EKU, expiry, algorithm constraints, and revocation.
6. Run a TLS probe per endpoint and record protocol, cipher suite, and peer principal.
7. Run the same suite on JDK `27.0.1.1` or a newer CPU of the target vendor.
8. Check CA truststore changes, especially distrusted roots/intermediates.
9. Verify whether the custom JCE provider supports the `Generic` key algorithm for TLS 1.3.
10. Verify TLS hybrid key exchange when peers support it, while keeping compatibility tests for peers that do not.
11. Check new security properties such as `jdk.crypto.disabledAlgorithms` and `jdk.security.password.allowSystemIn`.
12. Confirm the application no longer depends on Security Manager or `java.policy`.
13. Compare handshake failures, provider exceptions, certpath errors, latency, and CPU.
14. Write the rollout/rollback decision along with changes required on peers or providers.

### Self-Assessment Questions

1. Why does a registered provider not prove that provider is selected for an operation?
2. Which security property controls provider order?
3. When should an application pin a provider versus letting JCA choose automatically?
4. Which read/write APIs distinguish system properties from security properties?
5. How do single equals and double equals differ in `java.security.properties`?
6. Which layers do `jdk.tls.disabledAlgorithms` and `jdk.certpath.disabledAlgorithms` control?
7. Which property did JDK 26 add to restrict JCE algorithms?
8. Why can JDK 25 reject a SHA-1 TLS 1.2 handshake even when the certificate parses cleanly?
9. Why can a valid certificate chain still fail hostname matching?
10. Why must truststores be diffed when upgrading JDK updates?
11. Which part of a connection does TLS hybrid key exchange protect, and which parts does it not replace?
12. Why can a custom provider cause TLS 1.3 to fail on JDK 27?
13. Which `jcmd` command in JDK 27 displays active security properties?
14. Why is Security Manager no longer a viable sandbox in Java 25?

## 24. Rollout Decision Checklist

- [ ] Confirmed exact JDK vendor, full version, and security baseline.
- [ ] Recorded provider list, provider order, and actually selected providers.
- [ ] Verified custom provider versions/builds are compatible with the target JDK.
- [ ] Tested PKCS#11/HSM token, native library, and mechanisms.
- [ ] Recorded active security properties from the running process.
- [ ] Avoided mistakenly using `System.setProperty` to modify Java security properties.
- [ ] Avoided replacing the entire `java.security` master file unless managing all providers and policies.
- [ ] Compared TLS, CertPath, and JCE disabled algorithms.
- [ ] Tested TLS 1.2/1.3, cipher suites, signature schemes, and named groups.
- [ ] Kept hostname verification enabled.
- [ ] Verified certificate chains, SAN, EKU, KeyUsage, validity, and trust anchors.
- [ ] Diffed truststores by alias/fingerprint between old and new JDKs.
- [ ] Verified OCSP/CRL works with appropriate timeouts and size limits.
- [ ] Confirmed custom JCE providers support `Generic` keys if using TLS 1.3 on JDK 27.
- [ ] Tested hybrid key exchange when peers support it.
- [ ] Removed any dependency on Security Manager or `java.policy`.
- [ ] Ensured passwords/private keys never appear in command lines or logs.
- [ ] Enabled TLS debugging only in controlled environments.
- [ ] Prepared regression tests, canary metrics, and a rollback plan.
- [ ] Scheduled re-verification after every JDK CPU update and provider change.

**Completion criteria:** learners can identify which providers and security properties are actually loaded, demonstrate TLS handshakes and certificate validation conform to policy, explain impactful changes between Java 25 and JDK 27, and build an upgrade plan with tests, canary, and rollback. Current security defaults should be preserved and tested; exceptions may be added only with documented rationale, narrow scope, and an expiration date.

## 25. Official References

- [Oracle JDK 25 — Security Updates](https://docs.oracle.com/en/java/javase/25/migrate/security-updates.html): provider changes, SHAKE, HKDF, TLS exporters, and SHA-1 handshake restrictions.
- [Oracle JDK 25 — JDK Providers Documentation](https://docs.oracle.com/en/java/javase/25/security/oracle-providers.html): provider architecture, provider order, and JDK services.
- [Oracle JDK 25 — The Security Properties File](https://docs.oracle.com/en/java/javase/25/security/security-properties-file.html): master file, include, override, and inspecting active properties.
- [Oracle JDK 25 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/25/security/java-secure-socket-extension-jsse-reference-guide.html): TLS, `SSLContext`, key/trust managers, exporters, and algorithm restrictions.
- [Java SE 25 — SSLParameters](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLParameters.html): protocols, endpoint identification, named groups, and signature schemes.
- [Java SE 25 — ExtendedSSLSession](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/ExtendedSSLSession.html): TLS keying material exporters.
- [Oracle JDK 25 — keytool Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/keytool.html): inspecting, importing, exporting, and managing keystores/certificates.
- [Oracle JDK 25 — Security Manager Is Permanently Disabled](https://docs.oracle.com/en/java/javase/25/security/security-manager-is-permanently-disabled.html): impact of JEP 486.
- [Oracle JDK 26 — Security Updates](https://docs.oracle.com/en/java/javase/26/migrate/security-updates.html): `jdk.crypto.disabledAlgorithms` property and JDK 26 changes.
- [Oracle JDK 27 — Security Updates](https://docs.oracle.com/en/java/javase/27/migrate/security-updates.html): provider, TLS, certificate, CRL, and security properties updates.
- [Oracle JDK 27 — Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): hybrid key exchange, `Generic` key algorithm, and TLS changes.
- [Oracle JDK 27 — Consolidated Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html): security baseline, CA additions/removals, and update-specific security fixes.

When applying this to vendors other than Oracle, consult the provider, truststore, and security properties documentation of that exact distribution. Security defaults, provider availability, and certificate roots can differ even within the same major JDK release.
