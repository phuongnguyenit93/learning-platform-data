# Java 26's jdk.crypto.disabledAlgorithms Property

*Status verified against JDK 26 as of 27/11/2026.*

Java 26 adds the `jdk.crypto.disabledAlgorithms` security property so administrators can restrict algorithms at the JCA/JCE layer. This property lets you declare pairs of **cryptographic service type + algorithm name** that the JDK must not instantiate through the corresponding factories.

JDK 26 initially provides direct support for four services:

- `Cipher`
- `KeyStore`
- `MessageDigest`
- `Signature`

The property is defined in the `java.security` file. Its initial default value disables no algorithms by this new property. This is a JDK security configuration setting, not a new Java API, preview feature, or incubator module.

`jdk.crypto.disabledAlgorithms` applies at the JCA/JCE layer. It does not replace `jdk.tls.disabledAlgorithms` for TLS protocols/cipher suites or `jdk.certpath.disabledAlgorithms` for certification path validation.

## 1. Purpose and How It Works

JCA (Java Cryptography Architecture) and JCE (Java Cryptography Extension) provide factories for applications to request cryptographic services from registered providers. For example:

- `Cipher.getInstance(...)` creates an encryption/decryption cipher.
- `MessageDigest.getInstance(...)` creates a hash function.
- `Signature.getInstance(...)` creates an object for signing or verifying signatures.
- `KeyStore.getInstance(...)` creates a keystore of the requested type.

The new property provides a centralized restriction list for the four supported services. In the JDK reference implementation, the factory checks the requested service and name before returning an object. If the requested entry is on the blocked list, the factory refuses to create the object.

For example, if the policy blocks `MessageDigest.SHA-256`, a call to `MessageDigest.getInstance("SHA-256")` fails immediately at the service creation step. The application never even starts computing a digest.

This mechanism enforces a consistent policy even when factory calls originate from dependent libraries. It does not replace choosing secure algorithms, proper key management, certificate validation, or sound protocol design.

## 2. Supported Service Scope

| Service | Controlled Target | Example Name |
|---|---|---|
| `Cipher` | Encryption/decryption transformation | `AES/GCM/NoPadding` |
| `KeyStore` | Keystore type | `PKCS12` |
| `MessageDigest` | Digest algorithm | `SHA-256` |
| `Signature` | Signature algorithm | `SHA256withRSA` |

The names in the table only illustrate syntax. They do not imply these algorithms should be added to a production blocklist. A real policy must be based on a list approved by a security architect and the application's compatibility requirements.

The property is not a generic filter for every class in `java.security` or `javax.crypto`. Services such as `Mac`, `KeyAgreement`, `KeyFactory`, `KeyPairGenerator`, `SecretKeyFactory`, `AlgorithmParameters`, and `KEM` are not in the initial supported list published for JDK 26. Do not assume that adding an arbitrary service name to the property will cause the JDK to enforce restrictions on that service.

## 3. Service.Algorithm Syntax

The property value is a comma-separated list. Each element has the form:

```text
Service.Algorithm
```

Where:

- `Service` is one of the four supported services.
- `Algorithm` is the standard name of the algorithm, KeyStore type, or corresponding Cipher transformation.
- Entries are separated by commas.
- For Cipher, you should write the full transformation including algorithm, mode, and padding.

Illustrative example:

```properties
jdk.crypto.disabledAlgorithms=Cipher.AES/GCM/NoPadding, MessageDigest.SHA-256
```

This is a test configuration to verify that the rejection mechanism works. It intentionally blocks AES-GCM and SHA-256, which are modern choices; do not copy this example verbatim into production if your application still needs them.

For Cipher, the full transformation name helps the policy identify the exact variant to restrict. `AES/GCM/NoPadding` is different from `AES/CBC/PKCS5Padding`. Do not shorten the name assuming a single entry will cover every mode and padding.

For MessageDigest and Signature, use names according to Java Security Standard Algorithm Names, such as `SHA-256` or `SHA256withRSA`. For KeyStore, use the type name that the application passes to `KeyStore.getInstance()`, such as `PKCS12`.

Do not invent custom aliases or provider UI display names. Cross-reference the exact name your application actually passes into the factory with the standard name published by the JDK.

## 4. How Factories Reject Algorithms

In the JDK reference implementation, the factories of the four services check `jdk.crypto.disabledAlgorithms` before returning an object:

1. The application requests a service and an algorithm/type.
2. The factory checks the requested service and name against the restriction list.
3. If blocked, the factory rejects the call.
4. If not blocked, the JDK proceeds to locate a suitable provider and create the object as usual.

Specifying a concrete provider is also not a way to bypass the policy. The `getInstance(algorithm, provider)` and `getInstance(algorithm, Provider)` overloads of the supported factories are still checked by the JDK reference implementation.

### Common Exceptions

| Service | Factory | Exception When Entry Is Blocked |
|---|---|---|
| Cipher | `Cipher.getInstance(...)` | `NoSuchAlgorithmException` |
| MessageDigest | `MessageDigest.getInstance(...)` | `NoSuchAlgorithmException` |
| Signature | `Signature.getInstance(...)` | `NoSuchAlgorithmException` |
| KeyStore | `KeyStore.getInstance(...)` | `KeyStoreException` |

For Cipher, `NoSuchPaddingException` can still occur when the provider does not support the requested padding. That is a different cause from the policy blocking the transformation. Read the exception and the effective configuration to distinguish a policy failure from a provider or transformation-name error.

## 5. Distinguishing from Other Properties

Java already has specialized properties for specific security contexts. `jdk.crypto.disabledAlgorithms` adds a JCA/JCE control layer; it does not replace those specialized properties.

| Property | Primary Scope | Example Application Area |
|---|---|---|
| `jdk.crypto.disabledAlgorithms` | Algorithms/types of the four supported JCA/JCE services | Creating Cipher, KeyStore, MessageDigest, Signature |
| `jdk.tls.disabledAlgorithms` | Protocols, cipher suites, key exchanges, and related components in TLS/DTLS | JSSE connection negotiation |
| `jdk.certpath.disabledAlgorithms` | Prohibited algorithms and conditions during certification path verification | PKIX/CertPath validation |
| `jdk.jar.disabledAlgorithms` | Algorithms and conditions related to JAR signature verification | Checking signed JARs |

For example:

- To restrict transformations an application can instantiate via `Cipher.getInstance()`, check `jdk.crypto.disabledAlgorithms`.
- To restrict TLS 1.2/1.3, cipher suites, or TLS negotiation components, check `jdk.tls.disabledAlgorithms`.
- To restrict algorithms accepted when verifying certificate chains, check `jdk.certpath.disabledAlgorithms`.
- To enforce policy on JAR signatures, check the specialized JAR property.

An algorithm can be used in multiple contexts. Blocking a Cipher transformation at JCA/JCE does not mean you have fully configured your TLS policy; conversely, TLS restrictions do not automatically become a blocklist for every standalone Cipher call in an application.

If an application uses JSSE, a restriction at the JCA/JCE layer can prevent a cryptographic service needed by JSSE from being created. Therefore, you need to test both direct service creation and actual TLS flows.

## 6. Default Value in JDK 26

JDK 26 introduces this property with an initial default value where no algorithms are blocked by `jdk.crypto.disabledAlgorithms`.

That does not mean JDK 26 allows every algorithm in every context by default. Other properties such as `jdk.tls.disabledAlgorithms` or `jdk.certpath.disabledAlgorithms` have their own policies and can block algorithms within their respective scopes.

Do not assume the default value will always remain empty in future JDK releases. The release notes explicitly state that the default list may change in the future. When upgrading the JDK, inspect the `conf/security/java.security` file of the deployed distribution and test the application against the new policy.

## 7. Configuration in the Security Properties File

When the JDK starts, default security properties are read from:

```text
<java-home>/conf/security/java.security
```

You can add or adjust the property in this file:

```properties
jdk.crypto.disabledAlgorithms=Cipher.AES/GCM/NoPadding, MessageDigest.SHA-256
```

Do not arbitrarily edit the configuration file bundled with the JDK directly in deployment pipelines. A more manageable approach is to create a separate policy file, store it in a controlled configuration system, and load it additionally at runtime.

Example `crypto-policy.security` file:

```properties
# Test example in an isolated environment.
jdk.crypto.disabledAlgorithms=MessageDigest.SHA-256
```

Launch the application with the supplemental file:

```bash
java -Djava.security.properties=file:/etc/myapp/crypto-policy.security -cp app.jar com.example.Main
```

The `-Djava.security.properties=<URL>` form appends the contents of the specified file to the master security properties file. Properties with the same name are processed according to security properties ordering rules; a value defined later can replace an earlier value.

There is another form:

```bash
java -Djava.security.properties==file:/etc/myapp/complete-java.security -cp app.jar com.example.Main
```

Two equals signs after the property name instruct the JVM to use the specified file to completely replace the master security properties file. This can drop default provider and security settings if the replacement file does not declare all of them. Use this only when you actively manage the entire JDK configuration and have tested all required security properties.

## 8. Overriding with the Same-Named System Property

JDK 26 allows the `jdk.crypto.disabledAlgorithms` system property to override the security property of the same name.

Example:

```bash
java -Djdk.crypto.disabledAlgorithms=MessageDigest.SHA-256 -cp app.jar com.example.Main
```

If this system property is set, its value supersedes the value in the security properties file. Do not assume the two lists will be merged automatically.

This is a point requiring strict control in production: a JVM argument added by a launch script, container manifest, or deployment configuration can replace the restriction list set by administrators in `java.security`.

An empty system property is still a set value. Therefore, if it replaces the list in the security properties file with an empty string, the blocked entries in that file may no longer take effect. Control permissions to modify JVM arguments and verify the final configuration at startup.

Use the override mechanism only when there is an approved compatibility requirement with specific application scope, a remediation deadline, and security testing. Do not place a broad system property override into a shared image/container if the goal is to maintain a centralized block policy.

## 9. Changing the Property Programmatically

Java provides the method:

```java
Security.setProperty("jdk.crypto.disabledAlgorithms",
        "MessageDigest.SHA-256");
```

However, setting a security property programmatically does not guarantee every component will pick up the new value at any arbitrary time. Oracle documentation notes that some security properties may already have been read and cached when the `java.security.Security` class is initialized. If set too late, the change might not take effect and may not necessarily throw an exception.

Therefore:

- Prefer static configuration in the security properties file or JVM startup options.
- If you must set it programmatically, do so at the earliest startup phase, before the relevant cryptographic services are initialized.
- Do not change the restriction list while the application is actively processing requests.
- After configuring, re-check the effective value and run a test attempting to create a blocked service.

Do not use `System.setProperty()` instead of `Security.setProperty()` when the goal is to change a security property. These are two different configuration namespaces, even though this property has a JDK-published system-property override mechanism.

## 10. Example Testing a Blocked Algorithm

Create a separate policy file solely for the test:

```properties
jdk.crypto.disabledAlgorithms=MessageDigest.SHA-256
```

Java example:

```java
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

public class CryptoPolicyCheck {
    public static void main(String[] args) {
        try {
            MessageDigest.getInstance("SHA-256");
            throw new AssertionError(
                    "SHA-256 should have been blocked by the test policy"
            );
        } catch (NoSuchAlgorithmException expected) {
            System.out.println("Policy applied: " + expected.getMessage());
        }
    }
}
```

Compile and run on JDK 26:

```bash
javac --release 26 CryptoPolicyCheck.java
java -Djava.security.properties=file:/etc/myapp/crypto-policy.security CryptoPolicyCheck
```

The expected result is that the factory refuses to create the MessageDigest and the program prints a message confirming the policy was applied.

This is a negative test: SHA-256 is a widely supported hash algorithm and is typically still needed by applications. Blocking it here only serves to prove the mechanism works in an isolated environment. Do not use this test list as a production configuration.

If the program still manages to create the MessageDigest, check:

1. Is the application actually running on the intended JDK 26?
2. Is the security properties file URL accurate and is the file readable?
3. Is a `-Djdk.crypto.disabledAlgorithms` system property overriding the list?
4. Are the service name and algorithm name spelled correctly and using standard names?
5. Does the JDK build in use implement this property?
6. Is the supplemental configuration file overridden by another declaration of the same name processed later?

## 11. Inspecting the Effective Configuration

You can view a summary of security settings using:

```bash
java -XshowSettings:security -version
```

To trace the reading of security properties and included files:

```bash
java -Djava.security.debug=properties -Djava.security.properties=file:/etc/myapp/crypto-policy.security -cp app.jar com.example.Main
```

Debug information helps determine:

- Which security properties were loaded.
- How the master file and supplemental files were processed.
- The final value after processing declarations and includes.
- Whether any declaration was overridden in order.

JDK 26 also supports the `jdk.InitialSecurityProperty` JFR event to record initial security property values within a process. You can use JFR when you need to retain startup configuration evidence or compare across environments.

Do not merely look at a policy file and conclude the application is using the right policy. Verify that the JVM actually reads that file, that no unexpected system property overrides it, and that the factory of the blocked service genuinely rejects the call.

## 12. Impact on Providers and Third-Party Libraries

JCA/JCE uses a provider architecture. Applications typically call standard factories and let the JDK select a provider by priority order. This property is checked by the JDK reference implementation in the factories of the four supported services before creating an object.

That has several consequences:

- Calling a provider by name is not a way to bypass the blocklist.
- A third-party library calling `Cipher.getInstance()` or `MessageDigest.getInstance()` can still be affected by the policy.
- When a library catches `NoSuchAlgorithmException` and switches to another algorithm, the fallback behavior must be inspected to ensure it does not weaken the policy.
- A library may fail immediately at startup if it eagerly creates a blocked service.
- Custom providers or implementations that do not follow JDK reference behavior may differ; test with the exact JDK vendor and provider being deployed.

Oracle documentation states clearly that these security properties are not guaranteed to be used by other JDK implementations. Therefore, if a system uses multiple JDK vendors, verify support from each vendor rather than assuming the property name is a universal Java SE contract.

## 13. Process for Rolling Out Policies to Production

A change at the cryptographic layer can break compatibility with applications, libraries, data formats, or integrated systems. Roll out in stages:

1. **Inventory services:** locate calls creating Cipher, KeyStore, MessageDigest, and Signature in the application and its dependencies.
2. **Define the policy:** have the security architect approve the service/algorithm to block and the rationale.
3. **Create a dedicated profile:** store the list in a version-controlled and access-controlled security properties file.
4. **Negative testing:** verify that services on the deny-list cannot be instantiated.
5. **Positive testing:** verify that valid services can still be instantiated and critical business flows work.
6. **Integration testing:** run TLS, certificate verification, data signing/verification, keystore reading, and related cryptographic operations.
7. **Canary rollout:** apply to a canary environment or a subset of instances first.
8. **Observe errors:** monitor for NoSuchAlgorithmException, KeyStoreException, startup failures, and library fallbacks.
9. **Expand rollout:** deploy broadly only after compatibility is confirmed.
10. **Review on JDK upgrades:** compare default security properties, providers, and release notes of the new JDK.

Do not add an algorithm to the list merely because its name appeared in a report. You need to know which service requests that algorithm, which applications still depend on it, and which replacement has been verified.

## 14. Misconceptions to Avoid

| Misconception | Correct Understanding |
|---|---|
| This property blocks every cryptographic algorithm in Java | JDK 26 initially supports only Cipher, KeyStore, MessageDigest, and Signature |
| It replaces `jdk.tls.disabledAlgorithms` | The two properties have different scopes |
| It replaces `jdk.certpath.disabledAlgorithms` | Certificate path validation still has its own policy |
| Java 26 blocks a list of algorithms by default using this property | The initial default value has no algorithms blocked by the new property |
| Adding `-Djdk.crypto.disabledAlgorithms` appends to the `java.security` file | The same-named system property overrides the security property value |
| Editing the file guarantees the JVM uses the policy | You must verify the file is loaded and check the effective value |
| Setting `Security.setProperty()` at any time takes effect | Some properties may already have been read and cached |
| Specifying a concrete provider bypasses the blocklist | The JDK reference implementation's factories still check the property |
| This is a Java preview API | This is a JDK 26 security property, not preview/incubator |

## 15. Operational Checklist

- [ ] Verified that the JDK vendor and release support `jdk.crypto.disabledAlgorithms`.
- [ ] Identified the four services within the supported scope.
- [ ] Used standard JCA/JCE service and algorithm names.
- [ ] For Cipher, explicitly specified the full transformation to control.
- [ ] Blocklist approved by the security architect.
- [ ] Distinguished this property from TLS and CertPath restrictions.
- [ ] Controlled `java.security.properties` and included files.
- [ ] Checked whether the same-named system property overrides the security property.
- [ ] Tested both blocked factories and valid factories.
- [ ] Tested actual third-party libraries and providers.
- [ ] Verified final configuration using `-XshowSettings:security` or `java.security.debug=properties`.
- [ ] Re-checked the policy after upgrading the JDK.

## References

1. [Oracle JDK 26 Release Notes – New Security Property jdk.crypto.disabledAlgorithms (JDK-8244336)](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html)
2. [Oracle Java SE 26 – Java Secure Socket Extension (JSSE) Reference Guide: Disabled and Restricted Cryptographic Algorithms](https://docs.oracle.com/en/java/javase/26/security/java-secure-socket-extension-jsse-reference-guide.html)
3. [Oracle Java SE 26 – The Security Properties File](https://docs.oracle.com/en/java/javase/26/security/security-properties-file.html)
4. [Oracle Java SE 26 API – Cipher](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/crypto/Cipher.html)
5. [Oracle Java SE 26 API – MessageDigest](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/MessageDigest.html)
6. [Oracle Java SE 26 API – Signature](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/Signature.html)
7. [Oracle Java SE 26 API – KeyStore](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/KeyStore.html)
8. [Oracle Java SE 26 – System Properties](https://docs.oracle.com/en/java/javase/26/docs/api/system-properties.html)
