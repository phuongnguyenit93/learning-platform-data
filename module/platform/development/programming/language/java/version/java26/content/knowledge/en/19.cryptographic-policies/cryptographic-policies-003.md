# Distinguishing General, TLS, and Certificate Algorithm Restrictions

## 1. Security Context on JDK 26 and JDK 27

The JDK does not have a single algorithm restriction list applied uniformly to every cryptographic operation. Different processing layers enforce separate policies:

- The JCA/JCE layer controls algorithms requested via cryptographic services such as Cipher, MessageDigest, Signature, and KeyStore.
- JSSE controls algorithms and protocols allowed for negotiation in TLS/DTLS.
- PKIX CertPath validates algorithms, keys, and signatures across certificate chains, CRLs, and OCSP responses.
- CA distrust policies can reject specific trust anchors based on CA identity and certificate issuance date.

JDK 26 includes three notable changes:

1. Adds the `jdk.crypto.disabledAlgorithms` Security Property to restrict algorithms at the JCA/JCE layer. Initially, this property supports Cipher, KeyStore, MessageDigest, and Signature services; by default, it initially disables no algorithms.
2. `SunX509 KeyManagerFactory` gains support for algorithm constraints and certificate checks when selecting local certificates for TLS, similar to `PKIX KeyManagerFactory`.
3. SunJSSE enforces a distrust policy for TLS server certificates issued after 17/03/2026 whose chains anchor to Chunghwa root CAs on the distrusted list.

JDK 27 continues to provide these policies. These are JDK/provider security configurations, not Java language preview or incubator APIs.

## 2. Four Control Layers to Distinguish

| Scope | Security Property or API | What Does It Control? |
|---|---|---|
| JCA/JCE services | `jdk.crypto.disabledAlgorithms` | Algorithms invoked through JCA/JCE cryptographic services |
| TLS/DTLS | `jdk.tls.disabledAlgorithms` | Protocols, cipher suites, key exchanges, signatures, and keys negotiated |
| Certificate path | `jdk.certpath.disabledAlgorithms` | Algorithms and key sizes in certificate chains validated by PKIX |
| Trust anchor / CA distrust | `jdk.security.caDistrustPolicies` | Specific CAs/roots rejected by policy and issuance date |

These policies can act together within a single TLS session. For example, a client might:

- Reject a cipher suite due to `jdk.tls.disabledAlgorithms`.
- Reject a signature or key in the certificate chain due to `jdk.certpath.disabledAlgorithms`.
- Reject the trust anchor due to a CA distrust policy.

Do not lump these failures into a generic "JDK does not support algorithm" error. You must identify which control layer rejected the operation.

## 3. General Algorithm Restrictions at the JCA/JCE Layer

### 3.1. JDK 26 Adds jdk.crypto.disabledAlgorithms

JDK 26 introduces the property:

~~~properties
jdk.crypto.disabledAlgorithms=Cipher.RSA/ECB/PKCS1Padding, MessageDigest.MD2
~~~

Each entry consists of a cryptographic service name and the corresponding algorithm:

- `Cipher.RSA/ECB/PKCS1Padding`: restricts this transformation when requesting the Cipher service.
- `MessageDigest.MD2`: restricts the MD2 algorithm when requesting the MessageDigest service.

JDK 26 initially supports four service types:

| Service | Example | Responsibility |
|---|---|---|
| Cipher | `Cipher.AES/GCM/NoPadding` | Encryption/decryption |
| KeyStore | `KeyStore.PKCS12` | Storing and loading keys/certificates |
| MessageDigest | `MessageDigest.MD2` | Computing digests |
| Signature | `Signature.SHA1withRSA` | Generating and verifying signatures |

Do not infer that this property automatically supports every JCA service type. When you want to restrict another service, check the JDK documentation and the deployed provider first.

Per the JDK 26 Release Notes, the property's initial value is empty, meaning no algorithms are blocked by this new policy yet. The JDK may add default values in later releases; always inspect the `java.security` file of the deployed runtime.

### 3.2. Example JCA/JCE Restriction Configuration

A supplemental security properties file can declare:

~~~properties
jdk.crypto.disabledAlgorithms=Cipher.RSA/ECB/PKCS1Padding, MessageDigest.MD2
~~~

An application requesting the corresponding service may receive an error indicating no suitable implementation was found or an error from the provider rejecting the algorithm, depending on the API and provider. Do not assume every operation throws the exact same exception type.

Example:

~~~java
import java.security.MessageDigest;

public class CryptoServicePolicyDemo {
    public static void main(String[] args) throws Exception {
        MessageDigest digest = MessageDigest.getInstance("MD2");
        System.out.println(digest.getProvider());
    }
}
~~~

If MD2 is blocked by the property and the provider honors that policy, the request can fail with `NoSuchAlgorithmException`. The goal is to prevent applications from invoking an algorithm marked as no longer permitted by the organization or runtime.

### 3.3. Scope of This Property

`jdk.crypto.disabledAlgorithms` controls cryptographic service requests at the JCA/JCE layer. It does not replace:

- `jdk.tls.disabledAlgorithms` during TLS negotiation.
- `jdk.certpath.disabledAlgorithms` during certification path validation.
- CA trust policies, hostname verification, or revocation checking.

An algorithm may be blocked when called directly via Cipher yet still have separate constraints when used in TLS or certificates. Conversely, an algorithm not blocked by `jdk.crypto.disabledAlgorithms` may still fail to negotiate in TLS because `jdk.tls.disabledAlgorithms` rejects it.

### 3.4. Override via System Property

JDK 26 allows overriding this Security Property value with a system property of the same name:

~~~bash
java -Djdk.crypto.disabledAlgorithms=Cipher.RSA/ECB/PKCS1Padding -jar app.jar
~~~

This mechanism can serve applications needing custom configuration, but it can also weaken process-wide security policy. Do not use the override to re-enable weak algorithms merely to avoid updating an integrated system.

This is a special characteristic of `jdk.crypto.disabledAlgorithms` explicitly noted in the JDK 26 Release Notes. Do not apply this override rule to all other Security Properties.

## 4. Algorithm Restrictions in TLS/DTLS

### 4.1. jdk.tls.disabledAlgorithms

`jdk.tls.disabledAlgorithms` is used by SunJSSE to eliminate components not allowed to be negotiated in TLS/DTLS:

- Protocol versions.
- Cipher suites.
- Encryption and MAC algorithms.
- Key exchange algorithms.
- Key sizes.
- Certain signature algorithms used in handshakes.

Examples of entry types typically found in current JDK configurations:

~~~properties
jdk.tls.disabledAlgorithms=SSLv3, TLSv1, TLSv1.1, RC4, DES, MD5withRSA, DH keySize < 1024, EC keySize < 224
~~~

This snippet illustrates syntax and restriction categories, not a complete list meant to replace JDK 27's default value. The `java.security` file in each JDK update may contain a different list.

If a cipher suite is blocked by this property, calling `SSLSocket.setEnabledCipherSuites()` or `SSLParameters.setCipherSuites()` does not allow that cipher suite to be used. JSSE may accept the API configuration without error, yet it will not negotiate a disabled cipher suite during the handshake.

### 4.2. jdk.tls.legacyAlgorithms Does Not Mean Disabled

Some algorithms remain supported for compatibility, though they are deprioritized. `jdk.tls.legacyAlgorithms` lists TLS/DTLS algorithms considered legacy.

During negotiation:

- Legacy algorithms are not chosen if other suitable candidates exist.
- If no other candidates exist, a legacy algorithm may still be negotiated.
- If an algorithm is also blocked by `jdk.tls.disabledAlgorithms` or `AlgorithmConstraints`, it is excluded completely.

For example, a system still supporting 3DES due to legacy devices might place that algorithm in legacy status during a transition period. Once 3DES is moved to the disabled list, it is no longer a fallback option.

Do not rely on legacy algorithms as a long-term production configuration. Upgrade peers and replace weak algorithms with currently recommended options.

### 4.3. AlgorithmConstraints for Per-Connection Policy

Beyond JDK-wide Security Properties, applications can enforce constraints on a TLS context/socket through `java.security.AlgorithmConstraints` and `SSLParameters.setAlgorithmConstraints()`.

Example attaching a policy to `SSLParameters`:

~~~java
SSLParameters parameters = sslSocket.getSSLParameters();
parameters.setAlgorithmConstraints(applicationConstraints);
sslSocket.setSSLParameters(parameters);
~~~

`applicationConstraints` is an `AlgorithmConstraints` implementation supplied by the application to check `CryptoPrimitive`, algorithms, and keys against defined policies.

This custom constraint adds application/connection-level controls. It should not be used to relax algorithms already blocked by JDK-wide Security Properties.

### 4.4. Observing TLS Handshakes

You can enable JSSE debugging when you need to determine why a handshake fails to select a protocol or cipher suite:

~~~bash
java -Djavax.net.debug=ssl,handshake -jar app.jar
~~~

Useful details include proposed protocols, cipher suites, signature schemes, named groups, and handshake errors. Logs may contain certificate identifiers or connection metadata; enable only in controlled diagnostic environments.

## 5. Algorithm Restrictions in Certificate Paths

### 5.1. jdk.certpath.disabledAlgorithms

`jdk.certpath.disabledAlgorithms` is used by the CertPath implementation to reject weak algorithms or key sizes while building and validating certification paths.

Scope can include:

- Signatures of X.509 certificates in the chain.
- Public key algorithms and key sizes.
- CRLs and OCSP responses during path/revocation checking.
- Contextual conditions such as certificate usage, trust anchor, or date.

Example JDK 27 configuration with conditions such as:

~~~properties
jdk.certpath.disabledAlgorithms=MD2, MD5, SHA1 jdkCA & usage TLSServer, RSA keySize < 1024, DSA keySize < 1024, EC keySize < 224
~~~

The exact list may differ by JDK update. The example above illustrates how the policy combines algorithms, key-size constraints, and usage contexts.

### 5.2. Usage and Trust Anchor Conditions

A constraint can restrict SHA-1 specifically when a TLS server certificate is anchored at a built-in JDK root CA:

~~~properties
SHA1 jdkCA & usage TLSServer
~~~

Meaning:

- `SHA1`: signature algorithm using SHA-1.
- `jdkCA`: applies when the chain anchors at a CA recognized by the JDK as a JDK CA.
- `usage TLSServer`: applies to TLS server certificate purposes.

This is not a blanket ban on all SHA-1 certificates in every situation. Contextual conditions are part of the constraint expression.

Some constraints can use `denyAfter` to restrict an algorithm based on date. When inspecting a runtime's policy, read the full expression in `java.security` rather than merely searching for an algorithm name.

### 5.3. Trust Anchors and Self-Signed Certificates

The Oracle PKI Guide explicitly states that `jdk.certpath.disabledAlgorithms` does not apply those restrictions to trust anchors or self-signed certificates.

Therefore, do not assume every root certificate in a truststore has been checked by the same constraint set as intermediate or end-entity certificates. Administrators must still manage truststores, remove untrusted CAs, and monitor JDK distrust policies.

Furthermore, successfully parsing a certificate or verifying an individual signature does not mean the certification path is valid. Applications must verify chains, trust anchors, validity periods, usage purposes, hostnames, and revocation as required by the protocol.

### 5.4. Independent Certificate Path Inspection

You can request CertPath debugging when diagnosing validation failures:

~~~bash
java -Djava.security.debug=certpath -jar app.jar
~~~

The logs help pinpoint which algorithm condition, key size, or certificate path caused the PKIX validator to reject the chain. For TLS, combine this with JSSE handshake debugging to tell whether the error occurred during negotiation or certificate validation.

## 6. CA Distrust Is a Separate Trust Policy

Not every rejected certificate fails due to a weak algorithm.

JDK 26 adds a distrust policy for TLS server certificates issued after 17/03/2026 whose chains anchor to the Chunghwa root CAs listed in the release notes.

This policy is enforced by SunJSSE and controlled via `jdk.security.caDistrustPolicies`. The relevant policy identifier is `CHUNGHWA_TLS`.

Distinction:

| Scenario | Cause |
|---|---|
| Certificate signed with a blocked algorithm | `jdk.certpath.disabledAlgorithms` |
| Certificate anchored at a CA distrusted by issuance date | `jdk.security.caDistrustPolicies` |
| TLS handshake uses a blocked cipher suite/protocol | `jdk.tls.disabledAlgorithms` |
| Application invokes a restricted Cipher/Signature service | `jdk.crypto.disabledAlgorithms` |

Chunghwa certificates issued on or before 17/03/2026 remain trusted until expiration per the published policy. Certificates issued after this date and anchored at affected roots will be rejected.

Do not remove `CHUNGHWA_TLS` from configuration to work around production connection errors. If a system still depends on a distrusted CA, work with the CA and replace the certificate with an accepted chain.

## 7. JDK 26: Changes in SunX509 KeyManagerFactory

JDK 26 adds support for algorithm constraints and certificate checks to the default `SunX509 KeyManagerFactory`, aligning its local certificate selection behavior closer to `PKIX KeyManagerFactory`.

When choosing a local certificate for TLS, SunX509 can evaluate:

1. Signature algorithms sent by the peer in the TLS `signature_algorithms_cert` extension.
2. Constraints from `jdk.tls.disabledAlgorithms`.
3. Constraints from `jdk.certpath.disabledAlgorithms`.
4. Certificate validity period and certificate extensions.

This helps the key manager avoid selecting a certificate incompatible with algorithms accepted by the peer or JDK security policies.

Distinguish the two sides:

- `KeyManager` selects local credentials/certificates to send to the peer.
- `TrustManager` validates the certificate chain sent by the peer.

JDK 26 improves local certificate selection in SunX509. That does not replace the trust manager or certificate path validation on the receiving side.

## 8. Comparing Policies with Practical Scenarios

| Scenario | Policy to Check | Why |
|---|---|---|
| App calls `MessageDigest.getInstance("MD2")` | `jdk.crypto.disabledAlgorithms` | Restricts the MessageDigest service at JCA/JCE |
| App requests a weak Cipher transformation | `jdk.crypto.disabledAlgorithms` | Restricts the Cipher service |
| Client cannot negotiate TLSv1.1 | `jdk.tls.disabledAlgorithms` | Protocol version is excluded |
| Server only offers 3DES cipher suites | `jdk.tls.disabledAlgorithms` and `jdk.tls.legacyAlgorithms` | Distinguishes total prohibition from legacy fallback |
| TLS chain contains SHA-1 in a prohibited context | `jdk.certpath.disabledAlgorithms` | PKIX rejects the certificate path |
| TLS server uses a distrusted root CA after the policy date | `jdk.security.caDistrustPolicies` | Trust anchor is rejected under CA policy |
| SunX509 picks the wrong local certificate | JDK 26 SunX509 checks, TLS/certpath properties | Evaluates peer signature algorithms and constraints when selecting local credentials |
| JAR signed with a weak algorithm | `jdk.jar.disabledAlgorithms` and `jdk.security.legacyAlgorithms` | This falls under JAR signature verification scope, not TLS handshake |

## 9. Configuring Security Properties Safely

### 9.1. Configuration File Location

Primary security configuration file for JDK 26/27:

~~~text
<java-home>/conf/security/java.security
~~~

Inspect values in this file to see the default policy of the running JDK. Values can change across JDK feature releases, CPU/security updates, vendors, or custom distributions.

### 9.2. Using a Supplemental Configuration File

You can add a separate security properties file via a system property:

~~~bash
java -Djava.security.properties=C:/security/company.security -jar app.jar
~~~

The supplemental file is loaded alongside the master security properties file. If the same property appears in the later file, the later value replaces the earlier value entirely; the JVM does not automatically append to lists.

Therefore, if you want to add a constraint to `jdk.tls.disabledAlgorithms` or `jdk.certpath.disabledAlgorithms`, preserve the necessary default entries in the new value. Do not write a short value that inadvertently drops all existing restrictions.

The double-equals form:

~~~bash
-Djava.security.properties==C:/security/company.security
~~~

replaces the entire master security properties file. Do not use this form if the goal is only to add a few policies; doing so can drop provider registrations and default security policies.

### 9.3. Security.setProperty and Configuration Timing

Applications can use:

~~~java
String current =
        Security.getProperty("jdk.certpath.disabledAlgorithms");

System.out.println(current);
~~~

Some Security Properties are read and cached when the security subsystem or providers initialize. Calling `Security.setProperty()` after that point may not affect components that have already cached the value. For deployment policies, prefer configuring before JVM startup or using a managed security properties file.

Specifically, `jdk.crypto.disabledAlgorithms` also has the same-named system property override mechanism described earlier; do not generalize this mechanism to TLS or CertPath properties.

## 10. Inspecting Effective Policies

### 10.1. Printing Security Settings

Use:

~~~bash
java -XshowSettings:security -version
~~~

This command prints a summary of security settings used by the JDK. Use it to verify the actual runtime rather than only reading a configuration file that the process might not have loaded.

### 10.2. Tracing Security Properties Loading

~~~bash
java -Djava.security.debug=properties -version
~~~

Log lines show the final property values and how files/includes were processed. When a property is defined across multiple files, inspect the final value rather than looking only at the supplemental configuration file.

### 10.3. Inspecting TLS Protocols and Cipher Suites

~~~bash
keytool -showinfo -tls
~~~

Or:

~~~bash
java -XshowSettings:security:tls -version
~~~

The displayed list of default protocols/cipher suites does not necessarily include every algorithm providers might support; algorithms excluded by `jdk.tls.disabledAlgorithms` still cannot be negotiated.

### 10.4. Debugging Certificate Paths and TLS Handshakes

~~~bash
java -Djava.security.debug=certpath -jar app.jar
~~~

~~~bash
java -Djavax.net.debug=ssl,handshake -jar app.jar
~~~

These two log groups help separate PKIX path validation errors from TLS negotiation errors. Do not simply expand the cipher suite list when the true cause is an untrusted certificate chain.

## 11. Legacy, Disabled, and Not Enabled by Default

These three states have different meanings:

| State | Meaning | Can It Be Used? |
|---|---|---|
| Disabled | Blocked by policy | Cannot be used within policy scope |
| Legacy | Still supported, but deprioritized or warned | May be used only when no better choice exists, depending on subsystem |
| Not enabled by default | Disabled in default configuration | Can be explicitly enabled by the application if not disabled |

In TLS specifically, `jdk.tls.legacyAlgorithms` does not equal `jdk.tls.disabledAlgorithms`. A legacy algorithm can serve as a fallback; a disabled algorithm will not be negotiated even if the application tries to enable it via `SSLParameters`.

For signed JARs, `jdk.jar.disabledAlgorithms` determines which algorithms cause a JAR signature to be treated as invalid; tools such as `keytool` and `jarsigner` can also warn about legacy algorithms via corresponding security properties.

Do not choose a legacy algorithm just because it still appears in a provider's list. A provider's ability to implement an algorithm does not mean policy allows using it in a specific context.

## 12. Testing Process When Upgrading from JDK 25 to JDK 26/27

### 12.1. Checking JCA/JCE Services

- Record the Cipher, KeyStore, MessageDigest, and Signature calls the application actually makes.
- Check `jdk.crypto.disabledAlgorithms` values on JDK 26 and JDK 27.
- Test code paths that depend on restricted algorithms.
- Confirm the application produces clear error messages and has safe alternatives.

### 12.2. Checking TLS

- Record peer TLS protocols, cipher suites, signature schemes, and named groups.
- Inspect `jdk.tls.disabledAlgorithms` and `jdk.tls.legacyAlgorithms`.
- Test handshakes against actual servers/clients.
- Confirm no reliance on disabled TLS versions or cipher suites.
- Verify the application does not try to re-enable policy-blocked cipher suites.

### 12.3. Checking Certificate Paths

- Test chains with signature algorithms and key sizes conforming to current policy.
- Test expired certificates, wrong purposes, or mismatched hostnames.
- Test untrusted trust anchors.
- Test CRL/OCSP if the application enables revocation checking.
- Inspect `jdk.certpath.disabledAlgorithms` and CA distrust policies.

### 12.4. Checking KeyManager

If the system uses `SunX509 KeyManagerFactory`, re-test local certificate selection after upgrading to JDK 26. Confirm the selected certificate:

- Matches signature algorithms advertised by the peer.
- Does not violate TLS/certpath constraints.
- Is valid and has appropriate extensions.
- Is properly configured in the keystore.

### 12.5. Checking JDK Vendors and Updates

These Security Properties reflect JDK/provider implementation behavior. Oracle JDK and other JDK distributions may differ in values or level of support. Always verify the actual runtime, the runtime's security file, and the provider handling connections.

## 13. Configuration Mistakes to Avoid

- Do not overwrite all of `jdk.tls.disabledAlgorithms` or `jdk.certpath.disabledAlgorithms` just to add a single entry.
- Do not use `java.security.properties==...` when you only want to add a few policies.
- Do not treat `jdk.crypto.disabledAlgorithms` as a replacement for TLS or CertPath policies.
- Do not assume every provider enforces Oracle/SunJSSE-specific properties.
- Do not re-enable weak algorithms just to fix compatibility errors.
- Do not treat `legacyAlgorithms` as completely disabled algorithms.
- Do not treat successful certificate parsing as a trusted certificate path.
- Do not skip hostname verification or revocation checking just because the signature algorithm is allowed.
- Do not directly edit shared JDK installations without version control and a deployment process.
- Do not set a Security Property too late after providers have cached values.

## 14. Conclusion

JDK 26 adds `jdk.crypto.disabledAlgorithms` so organizations can restrict algorithms at the JCA/JCE service layer. This is a general policy for specific service types, not a filter replacing all TLS or certificate path checks.

Three layers to remember:

- `jdk.crypto.disabledAlgorithms`: restricts algorithms by JCA/JCE service such as Cipher, KeyStore, MessageDigest, and Signature.
- `jdk.tls.disabledAlgorithms`: excludes protocols, cipher suites, key exchanges, or signatures disallowed from negotiation in TLS/DTLS.
- `jdk.certpath.disabledAlgorithms`: checks algorithms and key sizes in certification paths; may include conditions by usage and trust anchor.

Additionally, `jdk.security.caDistrustPolicies` handles rejecting specific CAs based on trust policy, while `jdk.tls.legacyAlgorithms` indicates deprioritized older choices rather than disabled ones.

JDK 26 also improves local certificate selection in `SunX509 KeyManagerFactory` by applying peer signature algorithms and TLS/CertPath constraints. When upgrading to JDK 26/27, inspect each policy layer, run tests on the exact provider, and make adjustments only after pinpointing the true cause.

## Official References

- [JDK 26 Release Notes — New Security Property jdk.crypto.disabledAlgorithms](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html)
- [JDK 26 Release Notes — Support Algorithm Constraints and Certificate Checks in SunX509 Key Manager](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html)
- [JDK 26 Release Notes — Distrust TLS Server Certificates Anchored by Chunghwa Root Certificates](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html)
- [Security Properties File — Java SE 27](https://docs.oracle.com/en/java/javase/27/security/security-properties-file.html)
- [Java Secure Socket Extension (JSSE) Reference Guide — Java SE 27](https://docs.oracle.com/en/java/javase/27/security/java-secure-socket-extension-jsse-reference-guide.html)
- [Java PKI Programmer's Guide — Java SE 26](https://docs.oracle.com/en/java/javase/26/security/java-pki-programmers-guide.html)
- [JCA Reference Guide — Java SE 27](https://docs.oracle.com/en/java/javase/27/security/java-cryptography-architecture-jca-reference-guide.html)
- [JDK 26 Security Updates — Java SE 26 Migration Guide](https://docs.oracle.com/en/java/javase/26/migrate/security-updates.html)
- [Disabling and Restricting Cryptographic Algorithms in the JDK — Oracle Java Security](https://ops.java/security/articles/disabling-crypto-algorithms/)
