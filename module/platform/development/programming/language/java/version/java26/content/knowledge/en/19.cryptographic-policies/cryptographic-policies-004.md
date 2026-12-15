# JAR Signing with ML-DSA Supported Since Java 26

## Objectives

After this lesson, you will be able to:

- Explain ML-DSA and its role in digitally signing JARs.
- Distinguish ML-DSA algorithm support in JCA starting in JDK 24 from JAR signing and verification integration starting in JDK 26.
- Generate ML-DSA key pairs and certificates using `keytool`.
- Sign JARs using `jarsigner` with the proper signature algorithm and digest algorithm.
- Understand the manifest, signature file, and signature block structure of a signed JAR.
- Verify signatures, content integrity, and certificate trustworthiness.
- Check compatibility across JDKs, Providers, build systems, and distribution platforms.
- Implement appropriate key management, timestamping, and cryptographic policies.

## 1. What is ML-DSA?

ML-DSA (Module-Lattice-Based Digital Signature Algorithm) is a post-quantum digital signature algorithm standardized in NIST FIPS 204. The algorithm is designed to protect signatures against classical attacks and quantum computers capable of breaking traditional public-key cryptographic assumptions.

ML-DSA is used for **signing and verifying signatures**, not for encrypting data. In the JAR signing workflow:

- The publisher uses an ML-DSA private key to create the signature.
- The JAR contains the signature along with the corresponding certificate or certificate chain.
- The recipient uses the public key in the certificate to verify the signature.
- Digests in the manifest are checked to detect whether JAR contents were modified after signing.

ML-DSA has three parameter sets:

| Parameter Set | Standard | Meaning |
|---|---|---|
| ML-DSA-44 | FIPS 204 | Lower security level of the three options; more compact signatures and keys |
| ML-DSA-65 | FIPS 204 | Intermediate option; used by the SUN Provider as default when no parameter set is specified |
| ML-DSA-87 | FIPS 204 | Highest security level of the three options; larger key/signature data |

Do not pick a parameter set solely by name or assume the highest level is always appropriate. Follow your cryptographic policy, certification requirements, performance, artifact size, and ecosystem compatibility.

Before standardization, ML-DSA was known as Dilithium. Implementations based on older Dilithium drafts are not automatically compatible with FIPS 204 ML-DSA. When integrating libraries or HSMs, confirm that the implementation supports the current ML-DSA standard.

## 2. Distinguishing JDK 24 and JDK 26

You must distinguish cryptographic primitive support from JAR signature format support:

| Version | Support |
|---|---|
| JDK 24 | JEP 497 adds ML-DSA implementation in Java Cryptography Architecture: key generation, signing, and verifying data via security APIs |
| JDK 26 | Adds the ability to create and verify JARs signed with ML-DSA via `jarsigner` and the `JarSigner` API, using PKCS #7/CMS per RFC 9882 |

Therefore, having the ML-DSA Signature algorithm in JDK 24 does not mean JDK 24's `jarsigner` supports the CMS structure needed to sign JARs with ML-DSA.

ML-DSA JAR signing was introduced in JDK 26 under change JDK-8349732. Oracle JDK 26 supports both directions: signing JARs and verifying ML-DSA-signed JARs.

This is a stable Java SE/JDK feature, not preview or incubator. You do not need `--enable-preview` or incubator modules.

## 3. Which Signature Structure Does a JAR Use?

A JAR is a ZIP format that can contain a `META-INF` directory. When `jarsigner` signs an entire JAR, the tool updates the manifest and adds signature files into `META-INF`.

A signed JAR typically has these components:

~~~text
application-signed.jar
|
+-- META-INF/
|   +-- MANIFEST.MF
|   +-- SIGNER.SF
|   +-- SIGNER.DSA
|
+-- com/example/Main.class
+-- application.properties
+-- ...
~~~

Role of each file:

- **MANIFEST.MF:** contains digests of the signed entries in the JAR.
- **SIGNER.SF:** contains the digest of the manifest or corresponding sections, thereby binding the JAR contents to the signature.
- **SIGNER.DSA:** signature block containing the CMS/PKCS #7 signature of the `.SF` file and the signer's certificate or certificate chain.

With ML-DSA keys, JDK 26 defaults to the `.DSA` extension for the signature block. This is a JAR format filename convention; it does not mean the signature inside uses the classic DSA algorithm. The actual algorithm is identified by the `AlgorithmIdentifier`/OID inside CMS `SignedData`.

The JAR specification reserves `.DSA`, `.RSA`, and `.EC` extensions for signature blocks. Therefore, do not rename `.DSA` to a custom extension like `.MLDSA`; JAR verification tools rely on standard conventions to recognize signature files.

## 4. How Are JAR Signatures Created and Verified?

The signing process comprises these main steps:

1. `jarsigner` reads each JAR entry and computes its digest.
2. Digests are written into sections in `MANIFEST.MF`.
3. The tool creates the `.SF` signature file containing digests of the manifest and relevant sections.
4. ML-DSA signs the signature file contents using a CMS structure.
5. The signature block is written into `META-INF` along with the certificate or certificate chain.

Verification runs in reverse:

1. Verify the ML-DSA signature in the signature block against the `.SF` file.
2. Check the digests in `.SF` against the manifest.
3. Recompute each entry's digest and compare it with the value in the manifest.
4. Check the certificate chain and security conditions if configured.

If a signed entry is modified, its digest no longer matches and verification fails. If an entry is added after signing, it is not protected by the original signature; `jarsigner` may warn that the JAR contains unsigned entries.

JAR signing does not encrypt contents. Recipients can still read files inside the JAR; the signature provides proof of integrity and signing origin according to a trusted certificate.

## 5. Generating ML-DSA Keys with keytool

JDK 26 provides ML-DSA via the SUN Provider. You can generate a key pair and store the private key and certificate in a PKCS12 keystore.

Example generating an ML-DSA-65 key:

~~~bash
keytool -genkeypair -alias signer -keyalg ML-DSA -groupname ML-DSA-65 -sigalg ML-DSA -dname "CN=Example Code Signing" -validity 365 -keystore signer.p12 -storetype PKCS12
~~~

Meaning:

- `-genkeypair`: generates a public key and private key.
- `-alias signer`: entry name in the keystore.
- `-keyalg ML-DSA`: selects the ML-DSA algorithm family.
- `-groupname ML-DSA-65`: selects the specific parameter set.
- `-sigalg ML-DSA`: uses ML-DSA to sign the self-signed certificate created by `keytool`.
- `-dname`: certificate subject information.
- `-validity 365`: certificate validity period in days.
- `-keystore signer.p12`: keystore file.
- `-storetype PKCS12`: uses the PKCS12 keystore format.

`keytool` will prompt for a password if not supplied. In real environments, do not put passwords directly on the command line or in scripts; use interactive prompts, protected secret mechanisms, or tokens/HSMs per operational policy.

The self-signed certificate in the example is suitable only for testing. Production requires a certificate issued by a CA or your organization's PKI, with subject, key usage, extended key usage, and chain meeting the distribution platform's code-signing policy.

### Choosing Another Parameter Set

You can replace the `groupname` value with one of these names:

~~~text
ML-DSA-44
ML-DSA-65
ML-DSA-87
~~~

Do not use `-keysize` as a substitute for the parameter set if the algorithm requires named parameters. `keytool` uses `-groupname` to pass the corresponding `NamedParameterSpec`.

You can inspect the entry after creation:

~~~bash
keytool -list -v -keystore signer.p12 -storetype PKCS12 -alias signer
~~~

Check the key algorithm, certificate, validity period, and fingerprint. Protect the keystore file and restrict private key access.

## 6. Signing a JAR with jarsigner

Assume you have `application.jar` and keystore `signer.p12` containing an ML-DSA-65 private key under alias `signer`.

~~~bash
jarsigner -keystore signer.p12 -storetype PKCS12 -sigalg ML-DSA -digestalg SHA-384 -signedjar application-signed.jar application.jar signer
~~~

`jarsigner` will prompt for the keystore/private key password if needed. Do not place real passwords in build scripts or command history.

Important options:

| Option | Role |
|---|---|
| `-keystore` | Keystore containing the private key and certificate chain |
| `-storetype` | Keystore type, e.g., PKCS12 |
| `-sigalg ML-DSA` | Selects the ML-DSA signature algorithm |
| `-digestalg SHA-384` | Selects the digest used for JAR entries |
| `-signedjar` | Specifies the output signed JAR filename |
| `-tsa` | URL of an RFC 3161 timestamping service |
| `-sigfile` | Selects the base filename for `.SF` and signature block |

With an ML-DSA key, `jarsigner` defaults to the `ML-DSA` signature algorithm. You can specify `-sigalg ML-DSA` explicitly to keep build configurations readable and auditable.

ML-DSA-44, ML-DSA-65, and ML-DSA-87 are key parameter sets; the signature algorithm name used in `jarsigner` is `ML-DSA`. The actual parameter set is determined by the selected key.

### Distinguishing -sigalg and -digestalg

These two options serve different roles:

- `-sigalg` selects the algorithm to generate the signature over the signature file.
- `-digestalg` selects the digest algorithm to hash the JAR entries.

With ML-DSA-65, SHA-384 is an option permitted by RFC 9882 in CMS when signed attributes are used. JDK 26 also uses SHA-384 as the default digest algorithm for `jarsigner` if unspecified.

If using ML-DSA-87, pay attention to the CMS `digestAlgorithm` requirements in RFC 9882: with signed attributes, suitable digests include SHA-512, SHA3-512, or SHAKE256. Choose a compatible configuration, such as SHA-512 if the tool's digest option governs the corresponding CMS field, and verify the artifact with an independent implementation. Do not assume every default digest fits every parameter set simply because the signing command succeeds.

## 7. Verifying an ML-DSA-Signed JAR

Use `jarsigner` with `-verify`:

~~~bash
jarsigner -verify -verbose -certs application-signed.jar
~~~

Options:

- `-verify`: verifies signatures and entry digests.
- `-verbose`: displays verification progress.
- `-certs`: displays signer certificate information.

When the signature is valid, `jarsigner` displays a verification success message. However, this result must be read alongside warnings about certificates, unsigned entries, disabled algorithms, or untrusted certificate chains.

You can use `-strict` to turn severe warnings into command error status:

~~~bash
jarsigner -verify -strict -verbose -certs application-signed.jar
~~~

In CI/CD, `-strict` helps catch certificate or JAR issues that a normal verify run might show only as warnings. Signatures and digests are checked using data inside the JAR; `jarsigner` also attempts to validate the signer certificate and reports warnings if the chain has issues.

**Note on `-keystore` during verification:** this option is not an arbitrary truststore selector. During verify, `jarsigner` can inspect the specified keystore to check whether the signer certificate matches an alias and display that alias. Alias matching does not automatically make a certificate a trust anchor. Trust anchors and PKIX policy must be configured in the verification environment used by the system, such as the JDK's trusted CA store; if the application needs a custom trust policy, perform certificate path validation using `CertPathValidator` with separately managed `TrustAnchor`s.

If revocation status checking is needed, the `-revCheck` option instructs `jarsigner` to query OCSP/CRL according to the certificate chain. Revocation checking is not enabled by default; consider network access, service availability, and fail-open/fail-closed policies.

### Verifying Certificates and Signer Identity

A valid ML-DSA signature does not by itself prove the signer is the organization the recipient expects. You must check:

- Whether the certificate was issued by an accepted CA or trust anchor.
- Whether the certificate chain is valid and within its validity period.
- Whether `KeyUsage` and `ExtendedKeyUsage` permit code signing.
- Whether the certificate has been revoked under checking policies.
- Whether fingerprint, subject, issuer, and key ID match the registered signer identity.

A self-signed certificate can verify a signature mathematically without establishing trust. Under standard PKI, install the fingerprint-verified root CA certificate into the truststore used by the verifying runtime. Pin a signer certificate directly as a trust anchor only when the system intentionally uses certificate pinning with clear key rotation and revocation procedures.

In a lab environment, a self-signed certificate typically triggers the severe warning `signerSelfSigned`; therefore, verifying with `-strict` can return an error exit code even though mathematical signature verification succeeds. This is expected when the certificate is untrusted, not a reason to disable `-strict` in production pipelines.

## 8. Timestamping JAR Signatures

Code-signing certificates can expire. If a JAR is signed without a timestamp, users may encounter verification failures after the certificate expires or after revocation policies change.

`jarsigner` supports timestamping with an RFC 3161 TSA service:

~~~bash
jarsigner -keystore signer.p12 -storetype PKCS12 -sigalg ML-DSA -digestalg SHA-384 -tsa https://tsa.example.org -signedjar application-signed.jar application.jar signer
~~~

The URL is only an example; replace it with a TSA trusted and supported by your organization. The timestamp token is stored inside the signature block.

The TSA's algorithms and certificate are a separate part of the timestamping process. Do not assume the TSA must use ML-DSA just because the JAR signer uses ML-DSA. Verify the TSA's algorithms, certificate chain, and compatibility with verifying clients.

Timestamping does not replace certificate chain validation or revocation policies. It provides evidence of when the signature was stamped under the TSA's trust model.

## 9. CMS Format and RFC 9882

JDK 26 uses Cryptographic Message Syntax (CMS), also referred to as PKCS #7 in the context of JAR signature blocks, to store ML-DSA signatures. RFC 9882 specifies how ML-DSA is used in CMS `SignedData`.

RFC 9882 defines `AlgorithmIdentifier`s for the three parameter sets:

| Parameter Set | OID |
|---|---|
| ML-DSA-44 | 2.16.840.1.101.3.4.3.17 |
| ML-DSA-65 | 2.16.840.1.101.3.4.3.18 |
| ML-DSA-87 | 2.16.840.1.101.3.4.3.19 |

These OIDs allow verifiers to identify the exact parameter set used to produce the signature. Do not use the `.DSA` file extension to infer the OID or parameter set.

RFC 9882 specifies that ML-DSA in CMS uses pure mode, not HashML-DSA pre-hash mode. When signed attributes are present, the signature is computed over the DER encoding of `SignedAttrs`; the `message-digest` attribute contains the digest of the `SignedData` content.

The digest algorithm in CMS must match the parameter set when signed attributes are used:

| Parameter Set | Compatible Digests per RFC 9882 |
|---|---|
| ML-DSA-44 | SHA-256, SHA-384, SHA-512, SHA3-256, SHA3-384, SHA3-512, SHAKE128, SHAKE256 |
| ML-DSA-65 | SHA-384, SHA-512, SHA3-384, SHA3-512, SHAKE256 |
| ML-DSA-87 | SHA-512, SHA3-512, SHAKE256 |

SHA-512 offers broad compatibility under RFC 9882. When building a signing pipeline for multiple systems, inspect the actual CMS `SignedData` and test verification using the implementations employed by recipients.

## 10. Compatibility Across JDKs and the Ecosystem

JDK 26 adds support for signing and verifying JARs with ML-DSA. That does not mean every Java runtime, build tool, or deployment platform supports it immediately.

You need to check:

- Whether the Java runtime verifying the JAR supports ML-DSA in CMS/RFC 9882.
- Whether the build tool invokes `jarsigner` from JDK 26 or newer.
- Whether the deployment system reads `.DSA` signature blocks and recognizes ML-DSA OIDs.
- Whether the certificate chain uses algorithms and profiles accepted by the verifier.
- Whether HSMs/PKCS#11 tokens support generating ML-DSA signatures and whether the Provider integrates with `jarsigner`.
- Whether supply-chain scanners, antivirus tools, repository scanners, and package managers support the new signature.

JDKs prior to 26 may already support ML-DSA primitives, but you cannot assume their `jarsigner` can verify ML-DSA-signed JARs. Check the exact verifier version.

If a library or pipeline uses a Dilithium draft implementation, do not assume signatures are compatible with FIPS 204/RFC 9882 ML-DSA. Upgrade and test against standard test vectors.

### Private Key Encoding Differences Between JDK 26 and JDK 27

JDK 27 changes the default PKCS#8 encoding of ML-DSA private keys to seed format. Older JDKs may be unable to read newly generated keys by default. If an ML-DSA keystore must be shared between JDK 26 and JDK 27, confirm private key encoding and compatibility settings per the target JDK's documentation.

Do not transfer keystore files across different JDKs without testing loading, signing, and verification in each environment. You may need to re-export/re-import or translate keys using `KeyFactory` according to organizational security policy.

## 11. Provider and HSM Support

Oracle JDK 26 provides ML-DSA in the SUN Provider, including `KeyPairGenerator`, `KeyFactory`, and `Signature` with ML-DSA-44, ML-DSA-65, and ML-DSA-87. `PKCS12` `KeyStore` is supported for storing key entries.

With an HSM or PKCS#11 token:

- Confirm the device and firmware support the desired ML-DSA parameter set.
- Confirm the corresponding PKCS#11 mechanism is exposed by the Provider.
- Confirm certificate chains and private key entries are properly accessible to `keytool`/`jarsigner`.
- Test JAR signing and verification on the actual HSM environment.
- Do not assume every Provider supporting ML-DSA also supports CMS/JAR signing via `jarsigner`.

General applications should let JCA choose the appropriate Provider by priority order. Specify a concrete Provider only when there is a clear operational, certification, or HSM integration requirement.

If using a PKCS#11 token, `jarsigner` can access the keystore via SunPKCS11 configuration, such as using `-keystore NONE -storetype PKCS11` with a configured Provider. Specific configuration depends on the token and PKCS#11 library.

## 12. Managing Signing Keys and Certificates

An ML-DSA private key is a security asset of the organization. If a private key is compromised, an attacker can produce forged JARs with valid signatures.

Operational principles:

- Keep private keys in an HSM, token, or protected keystore if the environment requires it.
- Restrict access to the alias and signing operations.
- Separate production signing keys from demo, test, and developer workstation keys.
- Never commit keystores, private keys, or passwords to source repositories.
- Record audit logs for signing activities, operator identity, artifact digest, and certificate serial.
- Maintain procedures for certificate rotation, revocation, and replacement.
- Retain signed artifacts, certificate chains, and timestamps for future inspection.
- Protect build and signing pipelines against artifact tampering after approval.

ML-DSA does not eliminate the need for certificate management, trust anchors, timestamps, code-signing policies, or private key protection. A strong algorithm cannot compensate for a stolen private key or a compromised release pipeline.

## 13. Algorithm Policies During Verification

`jarsigner` uses security properties to evaluate signing algorithms:

- `jdk.jar.disabledAlgorithms`: disabled algorithms; a JAR using a disabled algorithm is treated as an unsigned JAR.
- `jdk.security.legacyAlgorithms`: algorithms considered legacy; `jarsigner` may display an informational warning.

These properties reside in the JDK's `java.security` file. Do not remove an algorithm from the disabled list just to make an old JAR pass. Re-evaluate the signature, upgrade the signer, and produce a new artifact with an algorithm permitted by current policy.

ML-DSA is a standardized post-quantum signature choice, yet final policy still depends on organizational standards, regulators, and the verifier ecosystem.

## 14. Distinguishing JAR Signing from Other Security Mechanisms

| Mechanism | Goal |
|---|---|
| ML-DSA JAR signing | Verifies artifact integrity and signing origin according to a certificate |
| TLS | Protects the transport channel between endpoints |
| HPKE | Encrypts and authenticates messages per HPKE mode |
| Unsigned hash/checksum | Detects modification if the reference value comes from a trusted source |
| JAR signing with RSA/ECDSA | JAR signing based on classical algorithms |

ML-DSA does not encrypt JARs, does not replace TLS, and does not authenticate downloaders. A signature establishes identity only if the certificate chain and trust policy are validated by the recipient.

You can deploy multiple signers concurrently in one JAR during an ecosystem transition, but you must evaluate verifier rules: does the system accept any one of multiple signatures or require all signatures to be valid? Do not assume adding a second signature automatically makes all old and new platforms compatible.

## 15. Testing and CI/CD Integration

A JAR signing pipeline should include these steps:

1. Build the artifact from version-pinned sources and dependencies.
2. Compute the artifact's digest prior to signing for audit records.
3. Obtain the ML-DSA private key from the keystore/HSM under authorized permissions.
4. Sign the JAR using JDK 26 or later.
5. Verify the signature immediately after signing.
6. Check certificate chain, key usage, timestamp, and warnings.
7. Verify the signed artifact is not altered during upload/repository publishing.
8. Re-verify after downloading the artifact from the repository or mirror.
9. Run compatibility tests against recipient runtimes and tools.

Example verification commands:

~~~bash
jarsigner -verify -verbose -certs application-signed.jar
jarsigner -verify -strict -verbose -certs application-signed.jar
keytool -list -v -keystore signer.p12 -storetype PKCS12 -alias signer
~~~

If you want to verify whether the signer matches a known alias in a keystore, you can specify the keystore and alias:

~~~bash
jarsigner -verify -verbose -certs -keystore signer-registry.p12 application-signed.jar signer
~~~

The keystore in this command serves to match the signer's alias; do not treat it as a general truststore option replacing the runtime's trust anchor configuration.

Tests should cover:

- Unmodified JAR.
- An entry modified after signing.
- An entry added after signing.
- Expired or untrusted certificate.
- Signature block removed or modified.
- JAR verified using JDK 26 and target runtimes.
- Certificate chain using algorithms supported by the PKI system.
- Digest and signature algorithms conforming to the approved profile.

Do not merely check for exit code `0`. Read warnings and use `-strict` in release gates to catch severe issues.

## 16. Common Errors

| Scenario | Cause | Resolution |
|---|---|---|
| `NoSuchAlgorithmException` when signing with ML-DSA | Runtime or Provider does not support ML-DSA | Use a supporting JDK/Provider and verify algorithm names |
| `InvalidKeyException` | Private key is not ML-DSA or Provider rejects the key | Check alias, key algorithm, and parameter set |
| Error reading keystore | Incompatible keystore type/password/PKCS#8 encoding | Check PKCS12, the JDK that created the key, and private key format |
| `jarsigner` fails to verify signature block | Older runtime or CMS implementation does not support RFC 9882 | Use JDK 26+ and check interoperability |
| JAR verified but certificate warning | Signature is valid but chain is untrusted or certificate has issues | Check truststore, chain, validity period, and key usage |
| Unsigned entry warning | Entry was added after signing or is outside signed coverage | Re-sign the complete artifact |
| Disabled algorithm warning/error | JDK policy rejects the algorithm | Use a current algorithm and do not bypass security properties |
| TSA failure | TSA unreachable or incompatible certificate/algorithm | Check URL, trust chain, digest, and timestamp response |

## 17. Feature Status in Java 26

| Component | Status |
|---|---|
| ML-DSA JCA primitive | Available since JDK 24 per JEP 497 |
| ML-DSA-44, ML-DSA-65, ML-DSA-87 | Supported by SUN Provider in JDK 26 |
| ML-DSA key generation via `keytool` | Supported |
| ML-DSA JAR signing via `jarsigner` | Supported since JDK 26 |
| ML-DSA JAR verification | Supported since JDK 26 |
| `JarSigner` API | Supports ML-DSA since JDK 26 |
| CMS/PKCS #7 encoding | Per RFC 9882 |
| Preview/incubator | Neither preview nor incubator |

The `JarSigner` API resides in the `jdk.jartool` module, package `jdk.security.jarsigner`. Modular applications referencing this API must declare:

~~~java
module com.example.signing {
    requires jdk.jartool;
}
~~~

If you only invoke the `jarsigner` CLI in a pipeline, you do not need to add the module to application source code.

## 18. Implementation Checklist

- [ ] Build and sign with JDK 26 or newer supporting ML-DSA JARs.
- [ ] Select the ML-DSA-44/65/87 parameter set according to policy.
- [ ] Private key generated and stored in a secure keystore or HSM.
- [ ] Certificate chain issued and trusted by artifact-consuming systems.
- [ ] `jarsigner` uses the `ML-DSA` signature algorithm compatible with the key.
- [ ] Digest algorithm complies with the CMS/RFC 9882 profile and parameter set.
- [ ] Signature block generated in `META-INF` without renaming the `.DSA` extension.
- [ ] JAR verified with JDK 26 and target runtimes.
- [ ] Checked trust chain, key usage, expiry, revocation, and timestamp.
- [ ] No passwords or private keys in source code or build logs.
- [ ] HSM/Provider verified in practice if using hardware keys.
- [ ] Tests exist to detect unsigned entries and tampered contents.
- [ ] Pipeline preserves the artifact intact after signing and re-verifies after publishing.
- [ ] Key encoding compatibility plan exists if sharing keystores between JDK 26 and JDK 27.

## Conclusion

Java 26 adds the ability to sign and verify JARs with ML-DSA following CMS/PKCS #7 RFC 9882 through `jarsigner` and the `JarSigner` API. JDK 24 already provided ML-DSA primitives in JCA, but JDK 26 integrates this post-quantum algorithm into the JAR signing workflow. You can generate keys with `keytool` using ML-DSA-44, ML-DSA-65, or ML-DSA-87, then run `jarsigner` with the `ML-DSA` signature algorithm. The signature block defaults to the `.DSA` extension by JAR convention, even though the signature inside is ML-DSA. For safe deployment, you must verify the digest/CMS profile, certificate chain, trust, timestamp, Provider, receiving runtimes, and private key protection; a valid signature alone does not prove identity if the certificate is untrusted.

## References

- [JDK 26 Release Notes – Signed JAR Support for ML-DSA (JDK-8349732)](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html)
- [JDK 26 jarsigner Command Reference](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jarsigner.html)
- [JDK 26 keytool Command Reference](https://docs.oracle.com/en/java/javase/26/docs/specs/man/keytool.html)
- [Java Security Standard Algorithm Names – ML-DSA](https://docs.oracle.com/en/java/javase/26/docs/specs/security/standard-names.html)
- [JDK 26 Providers Documentation – SUN Provider](https://docs.oracle.com/en/java/javase/26/security/oracle-providers.html)
- [Java SE 26 API – JarSigner](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.jartool/jdk/security/jarsigner/JarSigner.html)
- [Java SE 26 API – JarSigner.Builder](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.jartool/jdk/security/jarsigner/JarSigner.Builder.html)
- [JEP 497 – Quantum-Resistant Module-Lattice-Based Digital Signature Algorithm](https://openjdk.org/jeps/497)
- [RFC 9882 – Use of the ML-DSA Signature Algorithm in the Cryptographic Message Syntax (CMS)](https://www.rfc-editor.org/rfc/rfc9882.html)
- [NIST FIPS 204 – Module-Lattice-Based Digital Signature Standard](https://csrc.nist.gov/pubs/fips/204/final)
