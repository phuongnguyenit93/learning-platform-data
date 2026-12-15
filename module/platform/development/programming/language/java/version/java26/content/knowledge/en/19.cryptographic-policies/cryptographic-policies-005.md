# Signing and Verifying with jarsigner or the JarSigner API

JAR signing creates a digital signature bound to the contents of entries in the archive. The signer uses a private key to sign; the recipient uses the public key in the certificate to verify the signature and detect contents modified after signing. A secure release process requires preparing a private key/certificate chain, signing after the JAR is finalized, adding a timestamp from a TSA, and verifying both integrity and signer identity/trust.

On JDK 26/27, there are two official ways to sign: the `jarsigner` command-line tool and the `jdk.security.jarsigner.JarSigner` API. The `JarSigner` API has existed since JDK 9 and resides in the JDK module `jdk.jartool`; it is neither preview nor incubator. JDK 26 adds support for signing and verifying JARs with post-quantum **ML-DSA** via both the tool and the API. This lesson uses PKCS12 keystores, default signatures based on key/provider, and current security policies; avoid outdated formats and algorithms.

## 1. What Does JAR Signing Protect?

A JAR is a ZIP archive that can contain classes, resources, a manifest, and metadata. When signing with `jarsigner`, the tool updates `META-INF/MANIFEST.MF` and adds two types of files:

- **Signature file (`.SF`)**: contains digests of sections in the manifest and digest information of the manifest itself.
- **Signature block (`.RSA`, `.DSA`, `.EC`)**: contains the digital signature over the `.SF` file along with the signer's certificate or certificate chain. The extension depends on the key/signature type; JDK 26 also supports ML-DSA according to the corresponding block-file rules.

The verification process checks the signature on `.SF`, digests of the manifest sections, and digests of each signed entry. If an entry's content changes after signing, verification fails when the entry is read.

JAR signing provides:

- **Integrity**: signed entry contents cannot be altered without detection.
- **Signer authentication**: the signature matches the private key corresponding to the public key in the certificate.
- **Certificate metadata**: the archive carries the certificate/chain so the recipient can check identity and trust.

JAR signing does not encrypt content, hide source/classes/resources, or determine on its own whether a certificate is trustworthy. The recipient still needs a trust policy to decide whether the certificate belongs to an accepted signer.

## 2. Preparing Keys and Certificates with keytool

`keytool` manages public/private keys and certificates in a keystore. JDK 26 sets the default keystore type to **PKCS12**. JKS and JCEKS may still appear in legacy systems, but JDK 26 warns when using them because these formats rely on outdated protection algorithms and are planned for removal in a future release. Use PKCS12 for new workflows.

### Creating a Key Pair for Testing

Example creating an RSA key pair in PKCS12:

```bash
keytool -genkeypair \
  -alias release \
  -keyalg RSA \
  -keysize 3072 \
  -dname "CN=Example Release,O=Example,C=VN" \
  -validity 365 \
  -storetype PKCS12 \
  -keystore release.p12
```

`keytool` prompts for passwords for the keystore and private key. Do not put passwords directly on the command line in shared scripts or CI environments that log commands. This example creates a self-signed certificate for testing; a self-signed certificate does not represent a publisher identity trusted by a CA.

Inspect the entry:

```bash
keytool -list -v -keystore release.p12 -storetype PKCS12 -alias release
```

Ensure the entry is a `PrivateKeyEntry`, has a suitable certificate chain, and the certificate is within its validity period. For production code signing, the certificate should be issued to the proper publisher and carry `KeyUsage`/`ExtendedKeyUsage` allowing code signing as required by the CA and consuming systems.

### Using a CA-Issued Certificate in Production

Common workflow:

```bash
# Create a Certificate Signing Request (CSR) from the private key already in the keystore.
keytool -certreq -alias release -keystore release.p12 -storetype PKCS12 -file release.csr

# After the CA issues the certificate/chain, import the CA root/intermediate if needed.
keytool -importcert -alias signing-root -keystore release.p12 -storetype PKCS12 -file signing-root.pem

# Import the certificate reply/chain for the alias holding the private key.
keytool -importcert -alias release -keystore release.p12 -storetype PKCS12 -file release-chain.pem
```

The `release-chain.pem` file provided by the CA should contain the certificate reply and intermediate certificates in a format supported by `keytool`. When importing a reply into an alias that already holds a private key, `keytool` replaces the initial self-signed certificate with the new chain. Re-verify using `keytool -list -v`.

Do not generate a self-signed certificate and treat it as a production certificate. A self-signed certificate can only be trusted when recipients actively pin or install it as a trust anchor under a dedicated policy.

## 3. Signing a JAR with the jarsigner Tool

Assume:

- `app.jar` is the built and tested artifact.
- `release.p12` is a PKCS12 keystore with a `PrivateKeyEntry` named `release`.
- `app-signed.jar` is the output file.
- The TSA is an RFC 3161 timestamping service chosen by the publishing organization.

Sign the JAR and add a timestamp:

```bash
jarsigner \
  -keystore release.p12 \
  -storetype PKCS12 \
  -signedjar app-signed.jar \
  -tsa https://tsa.example.org \
  app.jar release
```

Replace the example URL with a TSA endpoint approved by the publishing organization. If `-tsa` is omitted, the signature has no timestamp. The tool will prompt for passwords when needed; there is no need to pass `-storepass`/`-keypass` directly on the command line.

Neither `-sigalg` nor `-digestalg` is specified in the basic example. `jarsigner` automatically picks the digest and signature algorithm based on the key, key size, provider, and JDK policy. JDK 26/27 uses SHA-384 as the default digest for JAR entries; the default signature algorithm is chosen to suit the key type. Defaults may be upgraded in future JDK releases. Specify algorithms explicitly only when there is a confirmed compatibility requirement across all verifying systems.

If `-signedjar` is omitted, `jarsigner` writes the signature directly into the input file. In release pipelines, create a separate output file to preserve the unsigned artifact as a reproducible input and avoid unintended overwrites.

## 4. What Does a Timestamp Mean?

A signer certificate typically has a validity period. If you sign without a timestamp, once the certificate expires or is revoked in the future, recipients may be unable to verify the signature under current policy.

When `-tsa` is used, `jarsigner` sends a request to a Time-Stamp Authority per **RFC 3161**. The TSA returns a token signed by the TSA, which is stored in the signature block. The token proves the JAR signature existed at a point in time attested by the TSA.

A timestamp lets the verifier evaluate the signer certificate as of the signing time, rather than requiring the certificate to still be valid at the current verification time. However:

- The TSA must be trusted and the TSA's certificate chain must be verifiable.
- The timestamp must be valid, still within acceptance policy, and not disabled by policy.
- A timestamp does not turn a certificate already revoked prior to the signing time into a valid one.
- A timestamp does not replace the signer's certificate chain or the organization's trust policy.

You can use `-tsacert alias` instead of `-tsa URL` if the TSA certificate in the keystore contains a Subject Information Access extension with the TSA address. `-tsapolicyid` specifies a TSA policy OID; `-tsadigestalg` selects the digest for the message imprint, defaulting to SHA-384.

## 5. Verifying with jarsigner

Basic command:

```bash
jarsigner -verify app-signed.jar
```

To inspect certificate details and individual entries, use:

```bash
jarsigner -verify -verbose -certs app-signed.jar
```

In CI/release gates, use `-strict`:

```bash
jarsigner -verify -strict -verbose -certs app-signed.jar
```

`-strict` makes severe warnings affect the exit code. When there are no errors but severe warnings exist, a non-strict command can still return exit code `0`; therefore, do not rely solely on checking the `jar verified` line or running without `-strict` in a release gate.

Some common severe warnings:

| Warning | Meaning |
| --- | --- |
| `hasExpiredCert` / `notYetValidCert` | Signer certificate is not valid at the verification time |
| `chainNotValidated` | Cannot build/verify a certificate chain to a trust anchor |
| `signerSelfSigned` | Signer certificate is self-signed; no accepted trust anchor |
| `disabledAlg` | Signature uses an algorithm disabled by security policy |
| `badKeyUsage` / `badExtendedKeyUsage` | Certificate does not permit code signing |
| `hasUnsignedEntry` | Archive contains entries not protected by a signature |
| `tsaChainNotValidated` | Timestamp or TSA certificate chain is invalid |

Informational warnings such as `legacyAlg` or `noTimestamp` still need to be read and addressed, even though `-strict` does not necessarily turn them into errors. `noTimestamp` especially needs review if the JAR must remain verifiable after the signer certificate expires.

If you want to match the signer against a specific alias in a keystore/truststore:

```bash
jarsigner -verify -strict -verbose -certs \
  -keystore trusted-signers.p12 \
  app-signed.jar release
```

The alias checks whether the signer certificate matches the expected entry in the specified keystore. This is one part of identity checking; you still need to understand the system's trust anchors, certificate paths, and revocation policy.

## 6. Enabling Certificate Revocation Checking When Needed

`jarsigner` does not enable revocation checking by default. The `-revCheck` option instructs the tool to contact an OCSP responder or CRL Distribution Point to check the revocation status of the certificate chain:

```bash
jarsigner -verify -strict -verbose -certs -revCheck app-signed.jar
```

This command may require network connectivity to OCSP/CRL endpoints. In air-gapped CI environments, define a clear policy: supply appropriate revocation data, use an internal trust service, or disable online revocation only under an approved policy. Do not interpret "revocation not checked" as "certificate is definitely not revoked."

## 7. Signing with the JarSigner API

If an application needs to integrate JAR signing into a Java workflow, use `jdk.security.jarsigner.JarSigner`. This API belongs to the JDK module **`jdk.jartool`**, package `jdk.security.jarsigner`; it has existed since JDK 9 and continues in JDK 26/27. Because this module is not in `java.base`, classpath applications must add the module at compile/run time; modular applications declare `requires jdk.jartool`.

Example using `KeyStore.PrivateKeyEntry` from PKCS12:

```java
import java.io.InputStream;
import java.io.OutputStream;
import java.net.URI;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.KeyStore;
import java.util.Arrays;
import java.util.zip.ZipFile;

import jdk.security.jarsigner.JarSigner;

public final class SignJar {
    private SignJar() {}

    public static void sign(
            Path inputJar,
            Path outputJar,
            Path keystorePath,
            String alias,
            char[] storePassword,
            char[] keyPassword,
            URI tsaUri
    ) throws Exception {
        KeyStore keyStore = KeyStore.getInstance("PKCS12");
        try (InputStream in = Files.newInputStream(keystorePath)) {
            keyStore.load(in, storePassword);
        }

        KeyStore.PasswordProtection protection =
                new KeyStore.PasswordProtection(keyPassword);
        KeyStore.PrivateKeyEntry entry;
        try {
            entry = (KeyStore.PrivateKeyEntry) keyStore.getEntry(alias, protection);
        } finally {
            protection.destroy();
            Arrays.fill(storePassword, '\0');
            Arrays.fill(keyPassword, '\0');
        }

        JarSigner.Builder builder = new JarSigner.Builder(entry);
        if (tsaUri != null) {
            builder.tsa(tsaUri);
        }

        // Default digest/signature algorithm based on JDK and private key.
        JarSigner signer = builder.build();

        // Use a separate output file; do not overwrite the input JAR.
        try (ZipFile input = new ZipFile(inputJar.toFile());
             OutputStream output = Files.newOutputStream(
                     outputJar,
                     StandardOpenOption.CREATE_NEW,
                     StandardOpenOption.WRITE)) {
            signer.sign(input, output);
        }
    }
}
```

`JarSigner` is immutable; `JarSigner.Builder` configures the key/certificate chain, digest, signature algorithm, signer name, and TSA before calling `build()`. `sign(ZipFile, OutputStream)` does not close the input or output stream itself. If an I/O error or signing error occurs after partial data has been written, the output may be inconsistent; close and discard the failed output file, then re-sign into a new file.

You do not need to specify `.digestAlgorithm("SHA-256")` or `.signatureAlgorithm("SHA256withRSA")` for every key. The builder defaults to SHA-384 digest and selects a signature algorithm based on the private key. If setting algorithms manually, verify compatibility with the key, provider, and security policy across all target JDKs.

### Compiling and Running with the JarSigner API

Classpath application:

```bash
javac --add-modules jdk.jartool -d out src/SignJar.java
java --add-modules jdk.jartool -cp out SignJar
```

Application using `module-info`:

```java
module com.example.signer {
    requires jdk.jartool;
}
```

If creating a custom runtime image with `jlink`, the image must include the `jdk.jartool` module for the application to use this API. If you only run the `jarsigner` CLI tool from the JDK, you do not need to write code or add the module to the application.

## 8. Verifying with the JarFile API

The `JarSigner` API is dedicated to signing and does not provide a symmetric verify method. To verify entries in an application, use `java.util.jar.JarFile` with `verify=true`. The JVM verifies digests/signatures when entry contents are read completely to the end. Afterward, `JarEntry.getCodeSigners()` returns the entry's signers.

```java
import java.io.InputStream;
import java.io.OutputStream;
import java.io.IOException;
import java.nio.file.Path;
import java.util.Enumeration;
import java.util.Locale;
import java.util.jar.JarEntry;
import java.util.jar.JarFile;

public final class VerifyJarEntries {
    private VerifyJarEntries() {}

    public static void verify(Path jarPath) throws IOException {
        try (JarFile jar = new JarFile(jarPath.toFile(), true)) {
            Enumeration<JarEntry> entries = jar.entries();

            while (entries.hasMoreElements()) {
                JarEntry entry = entries.nextElement();
                if (entry.isDirectory()) {
                    continue;
                }

                // Must read the entire entry to trigger signature/digest checking.
                try (InputStream in = jar.getInputStream(entry)) {
                    in.transferTo(OutputStream.nullOutputStream());
                }

                if (!isSignatureMetadata(entry.getName())
                        && entry.getCodeSigners() == null) {
                    throw new SecurityException(
                            "Unsigned JAR entry: " + entry.getName());
                }
            }
        }
    }

    private static boolean isSignatureMetadata(String entryName) {
        String name = entryName.toUpperCase(Locale.ROOT);
        if (!name.startsWith("META-INF/")) {
            return false;
        }

        String leaf = name.substring("META-INF/".length());
        if (leaf.contains("/")) {
            return false;
        }

        return leaf.equals("MANIFEST.MF")
                || leaf.endsWith(".SF")
                || leaf.endsWith(".RSA")
                || leaf.endsWith(".DSA")
                || leaf.endsWith(".EC")
                || leaf.startsWith("SIG-");
    }
}
```

If a signed entry has been altered, reading the stream can throw `SecurityException`. Only after reading the entire stream does `getCodeSigners()` return a result; if the entry is unsigned, the method returns `null`. The example above also rejects unsigned payload entries, because a JAR with valid signatures on some entries plus unsigned entries does not mean the entire archive is protected.

**Important limitation:** `JarFile` verifies the integrity and cryptographic signatures of entries, but does not verify or establish trust in the signer's certificate. If the application needs to decide whether a signer is trusted, retrieve `CodeSigner.getSignerCertPath()` and validate it using `CertPathValidator`/PKIX against a set of `TrustAnchor`s managed by the application. Check revocation, policy OIDs, timestamp time, and signer identity per business requirements. Do not treat `getCodeSigners()` returning non-`null` as proof that the certificate is trusted.

Example certificate path validation after an entry has been read completely:

```java
import java.security.CodeSigner;
import java.security.cert.CertPathValidator;
import java.security.cert.PKIXParameters;
import java.security.cert.TrustAnchor;
import java.util.Set;

static void validateSignerTrust(
        CodeSigner[] signers,
        Set<TrustAnchor> trustedRoots
) throws Exception {
    if (signers == null || signers.length == 0) {
        throw new SecurityException("Entry has no signer");
    }

    CertPathValidator validator = CertPathValidator.getInstance("PKIX");

    for (CodeSigner signer : signers) {
        PKIXParameters parameters = new PKIXParameters(trustedRoots);
        parameters.setRevocationEnabled(true);
        if (signer.getTimestamp() != null) {
            parameters.setDate(signer.getTimestamp().getTimestamp());
        }
        validator.validate(signer.getSignerCertPath(), parameters);
    }
}
```

`trustedRoots` must be constructed from trust anchors the application explicitly accepts; do not take an arbitrary certificate out of the JAR and treat it as a trust anchor. For timestamped signatures, the example sets the signer certificate validation date to the time recorded by the TSA; the application must still validate the TSA's certificate path and the validity of the timestamp token under a dedicated policy. PKIX validation is also subject to `jdk.certpath.disabledAlgorithms` and may require OCSP/CRL access when revocation is enabled.

## 9. Algorithm Policies Affecting Signing and Verification

`jarsigner` uses security properties in `<java-home>/conf/security/java.security` to determine which algorithms are blocked or considered legacy.

| Security Property | Scope | Impact |
| --- | --- | --- |
| `jdk.jar.disabledAlgorithms` | Algorithms/keys used in JAR signatures | If a signature uses a disabled algorithm, the JAR is treated as unsigned during verification |
| `jdk.security.legacyAlgorithms` | Algorithms evaluated as legacy | May still be accepted, but emits an informational warning; may be disabled in future JDKs |
| `jdk.certpath.disabledAlgorithms` | Building and validating certificate paths | Blocks certificate chains with algorithms/key sizes violating policy |
| `jdk.crypto.disabledAlgorithms` | JCE/JCA services such as Cipher, KeyStore, MessageDigest, Signature | New property since JDK 26; scope differs from dedicated JAR and CertPath policies |

Do not copy a `jdk.jar.disabledAlgorithms` value from a blog or older JDK to a current system. Lists can change across JDK updates and organizational policies. Read the `java.security` file of the exact JDK running signing/verification and cross-check against the release policies of receiving systems.

To debug blocked algorithms:

```bash
jarsigner -verify -J-Djava.security.debug=jar -verbose -certs app-signed.jar
```

If you encounter `disabledAlg` or `legacyAlg`, re-create the signature with a currently accepted algorithm/key, replace the certificate if needed, and update receiving systems. Do not remove an algorithm from the disabled list just to let an old JAR continue passing. Relaxing policy lowers protection for the entire runtime.

## 10. Signature Algorithms and ML-DSA on JDK 26/27

JDK 26/27 selects a default signature algorithm based on private key type and size. Algorithm groups noted in current documentation include:

| Private Key Type | Default Signature Algorithm | Notes |
| --- | --- | --- |
| RSA | SHA-256/384/512 with RSA depending on key size | Use a key size meeting policy and compatibility requirements |
| EC | SHA-384 or SHA-512 with ECDSA depending on curve/key size | Choose a named curve supported by the provider and receiving systems |
| RSASSA-PSS | RSASSA-PSS with hash/MGF matching parameters/key size | PSS parameters must be compatible on both sides |
| EdDSA | `EdDSA` | Uses the key's parameter set such as Ed25519 or Ed448 |
| ML-DSA | `ML-DSA` | Post-quantum signature; JDK 26 adds JAR signing/verification support via PKCS #7/RFC 9882 |

JDK 26 Release Notes confirm ML-DSA JAR signing works through both `jarsigner` and the `JarSigner` API. JDK 27 continues to include `ML-DSA` in `jarsigner`'s default selection table. When choosing ML-DSA, verify that certificate issuance, providers, distribution systems, and all verifying runtimes support it; not every external platform or tool supports it at the same level yet.

Do not choose SHA-1, MD5, or DSA for new signing workflows. A signature might be created by a provider yet still rejected by the verifying JDK's policy. Being able to invoke an algorithm does not mean it is accepted for code signing.

## 11. Impact of Modifying a JAR After Signing

Signing must be one of the final pipeline steps:

1. Build classes/resources.
2. Package the JAR.
3. Run tests and inspect dependencies and archive contents.
4. Sign the final artifact and add a timestamp.
5. Verify with `jarsigner -verify -strict`.
6. Compute checksum/SHA-256 of the signed artifact and publish that exact file.

Do not re-run `jar`, zip tools, repackage plugins, or manifest-editing steps after signing. Modifying a signed entry breaks the digest match. Adding a new entry after signing leaves it unprotected by the existing signature, and `jarsigner` may report `hasUnsignedEntry`.

If multiple signers are required, you can sign the same JAR sequentially with multiple aliases. Each signer gets its own `.SF` and signature block pair. In that case, the verification policy must specify which signers are mandatory; do not simply check that at least one valid signature exists.

## 12. Using an HSM or PKCS #11

For production private keys, you can store keys in an HSM/token instead of a PKCS12 file. `jarsigner` supports PKCS #11 via the `SunPKCS11` provider:

```bash
jarsigner \
  -keystore NONE \
  -storetype PKCS11 \
  -addprovider SunPKCS11 \
  -providerArg token.cfg \
  -signedjar app-signed.jar \
  -tsa https://tsa.example.org \
  app.jar release
```

`token.cfg` is the provider configuration file for the HSM/token in use; alias `release` must be a key entry with an appropriate certificate chain. The PIN should be supplied via a protected authentication path or HSM secret management mechanism. Do not put the PIN in scripts or logs.

With the `JarSigner` API, an application can load a `KeyStore` from a PKCS #11 provider and retrieve a `PrivateKeyEntry` to pass into `JarSigner.Builder`. Both the provider and the HSM must support the chosen signature algorithm; run integration tests against the actual production device and policy.

## 13. Common Errors and Resolutions

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `keystore was tampered with, or password was incorrect` | Wrong password or wrong keystore type | Verify PKCS12/JKS type, alias, and password |
| `alias does not exist` or private key not found | Wrong alias or entry contains only a trusted certificate | Use an alias with a `PrivateKeyEntry`; inspect with `keytool -list -v` |
| `NoSuchAlgorithmException` when signing | Provider lacks signature/digest algorithm | Check provider, JDK, and algorithm name; do not force weak algorithms |
| `disabledAlg` | Security property blocks digest/signature/key size | Re-sign using a permitted algorithm/key; keep policy intact |
| `legacyAlg` | Algorithm still works but is considered legacy | Plan key/certificate replacement and re-sign with a current algorithm |
| `chainNotValidated` | Missing intermediate, untrusted root, or invalid certificate path | Import proper chain, configure trust anchor, and check validity/usage |
| `badKeyUsage` or `badExtendedKeyUsage` | Certificate does not allow code signing | Request a certificate with appropriate usage from the CA |
| `noTimestamp` | Signature lacks a timestamp | Re-sign with a trusted RFC 3161 TSA |
| `tsaChainNotValidated` | TSA token or TSA certificate chain is invalid | Check TSA endpoint, chain, timestamp policy, and truststore |
| `hasUnsignedEntry` | Unsigned entries exist or were added after signing | Rebuild complete JAR and re-sign the final artifact |
| `JarFile.getCodeSigners()` returns `null` | Entry was not read completely or is unsigned | Read stream to EOF; check for unsigned payload entries |
| `JarFile` reports valid signature but app does not trust signer | `JarFile` does not validate trust chains | Use PKIX `CertPathValidator` with explicit trust anchors |

## 14. Release Checklist

- [ ] Use PKCS12 or HSM/PKCS #11 for private keys; do not create new JKS/JCEKS keystores.
- [ ] Signer certificate has valid chain, validity period, `KeyUsage`, and `ExtendedKeyUsage` for code signing.
- [ ] Public key/certificate distributed via a trusted channel; recipients have the right trust anchor.
- [ ] Algorithms and key sizes satisfy `jdk.jar.disabledAlgorithms`, `jdk.security.legacyAlgorithms`, and organizational policy.
- [ ] Use a trusted RFC 3161 TSA to create a timestamp when artifacts need long-term verification.
- [ ] Sign only after build/repackaging/manifest/resources are finalized.
- [ ] Run `jarsigner -verify -strict -verbose -certs` and resolve all severe warnings.
- [ ] Consider `-revCheck` based on revocation policy and OCSP/CRL reachability.
- [ ] If using the API, read all entries to EOF with `JarFile(..., true)`; check for unsigned entries.
- [ ] Validate certificate path and trust independently when using the `JarFile` API.
- [ ] Compute checksums and publish the exact signed and verified artifact.
- [ ] Protect keystores/passwords/PINs, restrict access permissions, and audit signing operations.

## Key Takeaways

- `jarsigner` signs and verifies JARs; `keytool` generates/manages key pairs, certificates, and keystores.
- JDK 26/27 defaults to PKCS12; JKS/JCEKS emit legacy warnings and migration is recommended.
- JAR signing creates manifest digests, `.SF`, and a signature block containing the signature and certificate chain.
- Use `-tsa` to add an RFC 3161 timestamp; timestamps allow evaluating signatures at signing time but do not replace trust/revocation policies.
- Use `jarsigner -verify -strict -verbose -certs` as a release gate; `-strict` turns severe warnings into a non-zero exit code.
- `jdk.jar.disabledAlgorithms` blocks weak signatures; `jdk.security.legacyAlgorithms` warns on legacy algorithms; do not relax policies to accept old JARs.
- The `JarSigner` API resides in the `jdk.jartool` JDK module; the builder takes a `PrivateKeyEntry` and signs a `ZipFile` to an `OutputStream`.
- `JarFile(..., true)` verifies entries when read to completion; `getCodeSigners()` has results only after the entry is completely read.
- `JarFile` does not verify certificate trust; applications must use PKIX/trust anchors separately.
- JDK 26 adds ML-DSA JAR signing support via both CLI and API; JDK 27 continues support.
- Signing is the final step once the JAR is complete; any payload modification after signing requires re-signing.

## References

- [The `jarsigner` Command, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jarsigner.html) — signing, verification, algorithms, timestamps, `-strict`, `-revCheck`, and warnings.
- [The `jarsigner` Command, Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jarsigner.html) — confirms workflow and algorithms continue to be supported in JDK 27.
- [JarSigner, Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.jartool/jdk/security/jarsigner/JarSigner.html) — JAR signing API.
- [JarSigner.Builder, Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.jartool/jdk/security/jarsigner/JarSigner.Builder.html) — `PrivateKeyEntry`, algorithms, TSA, and signer configuration.
- [Module `jdk.jartool`, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.jartool/module-summary.html) — module providing the `jarsigner` tool and JAR signing API.
- [The `keytool` Command, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/keytool.html) — generating key pairs, CSRs, importing certificates, and managing PKCS12.
- [JarFile, Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/jar/JarFile.html) — verifying entries in a signed JAR.
- [JarEntry, Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/jar/JarEntry.html) — `getCodeSigners()` and trust verification limits.
- [JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26all-relnotes.html) — ML-DSA support for signed JARs and JKS/JCEKS warnings.
- [Java Security Overview, Java SE 26](https://docs.oracle.com/en/java/javase/26/security/java-security-overview1.html) — `keytool` → `jar` → `jarsigner`/`JarSigner` API workflow and timestamping.
- [Security Properties File, Java SE 26](https://docs.oracle.com/en/java/javase/26/security/security-properties-file.html) — location and mechanics of security properties.
- [RFC 3161 — Internet X.509 Public Key Infrastructure Time-Stamp Protocol](https://www.rfc-editor.org/rfc/rfc3161) — timestamp tokens.
- [RFC 9882 — Use of the ML-DSA Signature Algorithm in the Cryptographic Message Syntax (CMS)](https://www.rfc-editor.org/rfc/rfc9882) — ML-DSA signature format used for JARs.
