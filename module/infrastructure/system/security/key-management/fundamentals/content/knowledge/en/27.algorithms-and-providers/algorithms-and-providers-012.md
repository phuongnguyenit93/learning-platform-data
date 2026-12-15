# JDK Crypto Policy

In the **Algorithm and Provider** chapter of the SECURITY_KEY_MANAGEMENT_FUNDAMENTALS module, this lesson explains the Java Development Kit (JDK) crypto policy and how it restricts or rejects cryptographic operations. Crypto policy affects permitted algorithms, key lengths, and certificate acceptance in specific contexts. Understanding the distinct policy layers helps operate Java consistently, avoids weakening security merely to keep an application running, and separates JCE limits from rules specific to TLS, PKI, or providers.

## 1. What Is JDK Crypto Policy?

**Crypto policy** is the set of security rules enforced by the Java runtime over cryptographic services. Rules can cap key lengths, disable weak algorithms or parameters, restrict TLS protocols, and govern certificate chain verification.

In Java, policy is expressed through security properties, provider configurations, runtime limits, and underlying cryptographic hardware policies. Some properties apply broadly to JCE services; others govern only TLS, certificate paths, or JAR signature verification.

Crypto policy helps organizations enforce a uniform cryptographic baseline. For example, an organization can disallow DES, RC4, or overly short RSA keys; restrict TLS to approved versions and cipher suites; or reject certificates signed with obsolete hashes.

Crypto policy is not an algorithm and does not replace key management policy. It does not generate keys, store private keys, manage user permissions, rotate keys, or destroy data. Those responsibilities remain handled by applications, KeyStores, KMS, HSMs, and governance processes.

## 2. Distinguishing Policy Layers

Multiple policy mechanisms in the JDK affect cryptography while governing different scopes.

| Policy layer | Scope | Example property/mechanism |
|---|---|---|
| JCE jurisdiction policy | Maximum key length limits permitted for JCE operations | crypto.policy |
| TLS algorithm constraints | Algorithms, protocols, cipher suites, and key sizes allowed in TLS | jdk.tls.disabledAlgorithms |
| Certificate path constraints | Disallowed certificate algorithms and attributes during PKI path validation | jdk.certpath.disabledAlgorithms |
| JAR signature constraints | Signature algorithms restricted when verifying signed JARs | jdk.jar.disabledAlgorithms |
| Provider policy | Algorithms, key sizes, modes, or operations supported by a provider | Per-provider configuration and limits |
| HSM/KMS policy | Key usage rights, algorithms, operations, and device/service boundaries | Key policies, mechanism policies, roles, and security domains |

These layers can apply simultaneously to a single operation. For example, an application might generate an AES key allowed by JCE limits while the HSM provider rejects that key size; or the TLS engine may reject a cipher suite via jdk.tls.disabledAlgorithms even though JCE allows that algorithm in standalone operations.

Therefore, when an operation is rejected, pinpoint which layer blocked it rather than blindly altering a global property.

## 3. crypto.policy and JCE Key Length Limits

The **crypto.policy** security property governs JCE jurisdiction policy limits. Common values are:

- **limited:** applies jurisdiction policy key length restrictions.
- **unlimited:** removes jurisdiction policy key length limits for algorithms governed by this policy.

In modern JDKs, unlimited is typically the default. Since JDK 9, unlimited strength jurisdiction policy is enabled by default. On JDK 8, behavior depends on update release and vendor; Oracle JDK 8u161 and later default to unlimited, whereas older builds may require policy files or explicit configuration. Always verify documentation for your exact vendor/build.

Unlimited removes only the jurisdiction policy's key length cap. It does not automatically permit all algorithms, modes, or protocols. DES, RC4, weak signature algorithms, or disabled TLS protocols may still be blocked by other policies.

For instance, an application may use AES-256 when the runtime allows that key size. However, the operation can still fail if the provider lacks AES-256 support, HSM policy forbids it, or the transformation is unimplemented by the provider.

## 4. What Do Limited and Unlimited Mean?

In legacy environments, applications may hit errors when using keys longer than runtime JCE caps. When that occurs, identify:

1. Running JDK vendor and update version.
2. Active crypto.policy value.
3. Actual algorithm and key length.
4. Provider executing the operation.
5. Additional limits from HSM/KMS or enterprise policies.

Do not blindly switch to unlimited to fix every cryptographic error. On modern JDKs, unlimited is usually already the default; if errors persist, the cause likely lies in the provider, algorithm, key format, or another security property.

| Aspect | Limited | Unlimited |
|---|---|---|
| JCE key length limit | May restrict per installed policy | Removes corresponding jurisdiction limits |
| Permits disabled algorithms | No | No |
| Bypasses TLS disabled algorithms | No | No |
| Bypasses provider/HSM limits | No | No |
| Proves FIPS compliance | No | No |

Unlimited does not imply choosing the largest key size for every scenario. Key sizes must match the algorithm, applicable standards, performance, compatibility, and data protection duration.

## 5. Configuring crypto.policy

Crypto policy is a runtime security property. Standard configuration lives in the JDK security properties file. Typical paths:

| Java version | Typical path |
|---|---|
| JDK 9 and later | JAVA_HOME/conf/security/java.security |
| JDK 8 installed as a JDK | JAVA_HOME/jre/lib/security/java.security |
| Standalone JRE 8 | JAVA_HOME/lib/security/java.security |

On runtimes supporting this property, configuration can look like:

~~~properties
crypto.policy=unlimited
~~~

On modern JDKs, this value is typically already the default. Change it only with clear justification after verifying behavior on your exact JDK vendor.

You can load additional security properties from a config file via a JVM option:

~~~bash
java -Djava.security.properties=/etc/myapp/crypto-overrides.security -jar app.jar
~~~

The supplemental file can hold properties to override. Loading a file with a single equals sign generally supplements/overrides properties from the main security configuration. Double-equals syntax replaces the entire default security properties baseline and can wipe out critical security settings; never use it unless actively maintaining a complete replacement baseline.

Avoid editing a shared JDK file directly across multiple applications without configuration management. In production, prefer versioned, tested configurations distributed uniformly via images or configuration management systems.

## 6. Security Properties vs. System Properties

Java has two easily confused property types:

- **Security property:** managed through java.security.Security and the java.security file.
- **System property:** passed via JVM `-D` arguments or the System API.

Examples:

| Property | Type | How to read |
|---|---|---|
| crypto.policy | Security property | Security.getProperty("crypto.policy") |
| jdk.tls.disabledAlgorithms | Security property | Security.getProperty("jdk.tls.disabledAlgorithms") |
| jdk.certpath.disabledAlgorithms | Security property | Security.getProperty("jdk.certpath.disabledAlgorithms") |
| java.security.properties | System property | System.getProperty("java.security.properties") |

Setting a system property with the same name does not modify a security property. Use the proper configuration mechanism. Moreover, some components read and cache policy upon initialization; modifying a security property mid-execution may not update already-created engines. Configure policies prior to startup and before initializing cryptographic services.

## 7. Inspecting Crypto Policy from Java

Applications can read security properties and query JCE key length limits via APIs.

~~~java
import java.security.Security;
import javax.crypto.Cipher;

public final class CryptoPolicyInfo {
    public static void main(String[] args) throws Exception {
        System.out.println("java.version = "
                + System.getProperty("java.version"));
        System.out.println("java.vendor = "
                + System.getProperty("java.vendor"));

        printSecurityProperty("crypto.policy");
        printSecurityProperty("jdk.tls.disabledAlgorithms");
        printSecurityProperty("jdk.certpath.disabledAlgorithms");
        printSecurityProperty("jdk.jar.disabledAlgorithms");

        int maxAesBits =
                Cipher.getMaxAllowedKeyLength("AES/GCM/NoPadding");
        System.out.println("Maximum allowed AES key length = "
                + maxAesBits);
    }

    private static void printSecurityProperty(String name) {
        System.out.println(name + " = " + Security.getProperty(name));
    }
}
~~~

A return value of Integer.MAX_VALUE from getMaxAllowedKeyLength normally indicates no maximum limit from jurisdiction policy for the queried transformation. It does not prove a concrete provider or device supports every key size.

Runtime inspection is a helpful diagnostic step, provided it runs inside the exact process, container, and JDK encountering errors. Running a snippet on an admin laptop with a different JDK does not prove production shares the same policy.

## 8. jdk.tls.disabledAlgorithms

The **jdk.tls.disabledAlgorithms** security property governs algorithms, protocols, or key constraints prohibited in TLS. It can block obsolete protocols, weak cipher suites, unsuitable key exchange algorithms, or certificate keys below minimum thresholds.

Common groups in TLS policies:

- Obsolete protocol versions.
- Weak cipher suites or encryption algorithms.
- Hashes or signatures no longer meeting baselines.
- Weak key exchange algorithms.
- RSA, DSA, or EC key sizes below policy thresholds.
- Time or context constraints supported by the JDK's constraint syntax.

Defaults change across JDK versions and security patches. Never copy a list from outdated docs or overwrite the entire default value with a short custom list. Doing so can accidentally re-enable weak protocols/algorithms disabled by the vendor.

When changes are needed, extract the baseline from your exact JDK, evaluate individual constraints, test with real clients/servers, and document time-bound exceptions. When a TLS handshake fails, inspect negotiated protocol, cipher suite, certificate chain, key sizes, and JSSE logs before altering policy.

## 9. jdk.certpath.disabledAlgorithms

The **jdk.certpath.disabledAlgorithms** security property applies to certificate path validation. It can reject certificates or CA chains using unacceptable signature algorithms, public keys, or key sizes.

For instance, a certificate might:

- Be signed by a CA using SHA-1 while current policy forbids SHA-1 in certificate paths.
- Use an RSA key shorter than the permitted minimum.
- Contain a CA key or signature in a retired algorithm family.
- Violate time-based or validation-context constraints.

This differs from crypto.policy. A runtime might permit generating AES-256 keys while still rejecting a certificate chain whose signature algorithm or public key size violates policy.

When PKIX or CertPathValidator errors occur, check issuer chains, each certificate's signature, key sizes, validity, trust anchors, and disabled algorithm constraints. Never add untrusted CAs or disable certificate validation merely to bypass errors.

## 10. jdk.jar.disabledAlgorithms and JAR Signatures

The JDK can enforce **jdk.jar.disabledAlgorithms** to restrict algorithms used in JAR signatures. This affects integrity and provenance verification for signed Java artifacts.

If a JAR is signed using a policy-disabled algorithm, the runtime or verification tooling may warn or reject the signature depending on version and configuration. Legacy artifacts should be re-signed using approved algorithms under controlled release pipelines.

Never resolve failures by skipping signature verification or disabling artifact checks. Inspect the signing algorithm, timestamp, certificate chain, signing time, and verification-time policy.

## 11. Constraint Syntax and Key Size Limits

Some security properties use constraint lists specifying algorithm names, protocols, or key size conditions. Exact syntax and supported conditions depend on the JDK.

Commonly encountered conditions include:

- Prohibited algorithm or protocol names.
- keySize with comparison operators and bit thresholds.
- Time constraints such as denyAfter where supported by the property and version.
- Usage or context constraints if supported by the JDK.

Illustrative key size constraint syntax:

~~~properties
# Illustrates constraint structure only, not a production baseline.
jdk.tls.disabledAlgorithms=..., RSA keySize < 2048
~~~

The ellipsis denotes all other baseline constraints that must remain intact; never paste this illustrative line as a replacement config. When editing a security property, the new value usually replaces the old value completely rather than appending omitted entries.

Key size thresholds must follow current standards and organizational policy. Never treat illustrative numbers in this document as universal mandates across all organizations or JDK versions.

## 12. Relationship Between JDK Policy and Providers

JCA/JCE routes operations through providers. A provider may support a transformation while rejecting specific key sizes, parameters, or operations. Conversely, runtime policy may block an operation before the provider executes it.

A successful operation must simultaneously satisfy:

1. JDK security policy allows the algorithm and parameters.
2. Provider supports the transformation, key type, key size, and parameter spec.
3. KeyStore/KMS/HSM permits using that key object.
4. Key policy and principal permissions authorize the operation.
5. Input data and parameters are valid.

For example, crypto.policy might allow AES-256 while an HSM restricts keys to AES-128; or Cipher might instantiate while key policy blocks key export. These are distinct control layers.

Never swap providers or lower key sizes automatically upon errors. First identify which layer denied the operation, then adjust configuration or design within approved policy.

## 13. Crypto Policy and FIPS

FIPS 140 is a cryptographic module evaluation program under its governing standard. Setting crypto.policy=unlimited does not make an application or JDK FIPS compliant.

A deployment must evaluate:

- Validated/certified cryptographic module and exact version.
- Whether the active provider runs in its certified operational mode.
- Whether configuration, platform, OS, and module boundary stay within certification scope.
- Whether used algorithms and operations appear on the module's permitted list.
- Whether key generation, key storage, zeroization, and self-tests satisfy requirements.
- Whether the application inadvertently invokes providers outside the evaluated boundary.

Using a provider whose name implies FIPS or toggling a security property does not prove compliance. Cross-check certificates, the module security policy, and vendor deployment guides.

## 14. Deploying Consistent Policy

In distributed systems, instances may run differing JDK vendors or update levels. When policies diverge, the same application may connect on one node and fail on another.

Configuration management should:

1. Inventory JDK vendor, version, update level, and providers per environment.
2. Capture actual runtime security properties.
3. Define baseline policy per organizational standards.
4. Separate baseline configs from legacy system exceptions.
5. Store versioned configurations under review.
6. Test TLS, certificate paths, JAR verification, and critical JCE operations.
7. Distribute via immutable images or configuration management.
8. Monitor post-deployment errors and maintain approved rollback procedures.
9. Remove exceptions once applications are upgraded.

With containers, inspect the actual JDK inside the image. The host OS may run a completely different JDK than the container runtime. Never rely solely on a terminal's JAVA_HOME or developer workstation JDK version.

## 15. Troubleshooting Crypto Policy Errors

| Symptom | Potential policy layer | Investigation step |
|---|---|---|
| Illegal key size or key length error | JCE jurisdiction policy or provider | Inspect crypto.policy, getMaxAllowedKeyLength, provider, and key size |
| TLS handshake failure | TLS algorithm constraints, protocol/cipher support, or certificate | Enable controlled JSSE diagnostics; check protocol, cipher suite, key size, and chain |
| CertPathValidatorException | Certificate path constraints or chain/trust issue | Check certificate signatures, key sizes, issuer, trust anchor, and disabled constraints |
| JAR signature rejected/warned | JAR disabled algorithms or certificate/timestamp | Check signing algorithm, timestamp, chain, and JDK version |
| ProviderException/InvalidKeyException | Provider or HSM/KMS policy | Check provider, key object, mechanism, operation rights, and device |
| Behavior differs across nodes | Inconsistent JDK/provider/policy | Compare vendors, updates, security properties, and runtime images |

Safe diagnostic steps:

1. Record actual JDK vendor/version and provider.
2. Read relevant security properties inside the failing process.
3. Reproduce with a minimal test on the exact runtime.
4. Inspect key size, transformation, certificate chain, and parameters.
5. Pinpoint the exact constraint or provider rejecting the operation.
6. Choose application upgrade, certificate re-issuance, algorithm change, or governed policy update.
7. Run regression tests and document the decision.

Never turn off all algorithm constraint checks, trust every certificate, or fall back to weaker algorithms. Those workarounds mask root causes and weaken security across the entire runtime.

## 16. Common Mistakes

- **Equating unlimited with allowing every algorithm:** disabled algorithm properties remain enforced.
- **Checking only developer workstation JDKs:** production containers may run different runtimes.
- **Overwriting all TLS disabled algorithms with a short list:** accidentally re-enables weak algorithms or protocols.
- **Confusing system properties with security properties:** configuration is ignored by the runtime as intended.
- **Changing policy after engines initialize:** components may already have cached configs.
- **Shrinking key sizes to silence errors:** weakens protection instead of fixing root causes.
- **Disabling certificate validation:** permits connections to untrusted peers.
- **Swapping providers without assessment:** can alter algorithms, parameter handling, or protection boundaries.
- **Assuming unlimited means FIPS:** compliance depends on certified modules and exact configurations.
- **Leaving exceptions undocumented:** policies stay relaxed indefinitely without owners or expiration dates.

## 17. Crypto Policy Review Checklist

- [ ] Exact JDK vendor, version, and update level are identified.
- [ ] Actual crypto.policy and JCE limits are verified.
- [ ] JCE limits are distinguished from TLS, CertPath, and JAR algorithm constraints.
- [ ] Provider and HSM/KMS limits are verified.
- [ ] Security properties are derived from the exact JDK baseline.
- [ ] Disabled algorithms are never overwritten with lists omitting baseline constraints.
- [ ] Retired protocols, modes, or algorithms are never re-enabled.
- [ ] Configurations apply before cryptographic services initialize.
- [ ] JCE operations, TLS handshakes, and certificate paths are tested on real runtimes.
- [ ] Exceptions specify owner, justification, compensating controls, and expiration date.
- [ ] Containers/images and nodes enforce consistent policies.
- [ ] FIPS is never claimed solely from crypto.policy or provider names.

JDK crypto policy provides the control layer enabling runtimes to enforce consistent cryptographic baselines. crypto.policy primarily governs JCE key length limits; TLS, certificate paths, and JAR signatures have dedicated security properties; and providers and HSM/KMS impose additional constraints. By pinpointing the exact policy layer, inspecting real runtimes, and managing changes under control, organizations can resolve compatibility issues while sustaining proper protection for keys, certificates, and data.
