# Certificate Chains, Timestamps, and Signer Trust

When receiving a signed JAR, mathematical signature verification only answers whether the signed content is unmodified and whether the signature matches the accompanying public key. To decide whether to trust that code, the application must also verify the signer certificate, build a certificate chain to an accepted **trust anchor**, check key usage, validity period, revocation, and algorithm policies. If the JAR has a timestamp, the timestamp and the Time Stamping Authority (TSA) certificate chain must also be verified.

Java 26 provides PKIX APIs, `JarFile`, `JarEntry`, `CodeSigner`, `Timestamp`, `CertPathValidator`, and the `jarsigner` tool to perform these steps. These are stable Java SE APIs, not preview or incubator. The crucial rule is that **a valid signature does not automatically make the signer trustworthy**: Javadoc for `JarFile` and `JarEntry` explicitly states that JAR verification does not include establishing trust for the signer's certificate. [Java 26 `JarFile`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/jar/JarFile.html) · [Java 26 `JarEntry`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/jar/JarEntry.html) · [Java PKI Programmer's Guide](https://docs.oracle.com/en/java/javase/26/security/java-pki-programmers-guide.html).

## 1. Distinguishing a Valid Signature from a Trusted Signer

A digital signature binds data to a private key. The corresponding public key can verify the signature, but that check alone does not identify who owns the private key. A CA-signed X.509 certificate binds the public key to the subject's identity/attributes. The certificate chain and trust anchor allow the recipient to decide whether to accept that binding.

| Question | Mechanism That Answers It | What Remains Unproven |
|---|---|---|
| Was JAR content modified after signing? | Checking manifest digests and `.SF`/signature block signatures. | Does not prove the signer is the organization the app intends to trust. |
| Does the signature match the certificate's public key? | Verifying the signature with the signer's public key. | The certificate could be self-signed or issued by an untrusted CA. |
| Is the signer certificate in a valid path? | Building/validating a PKIX certification path to a trust anchor. | Whether that trust anchor fits application policy remains the app's decision. |
| Is the certificate allowed to sign code? | Checking `KeyUsage`, `ExtendedKeyUsage`, and signer policy. | A certificate valid for TLS client/server use is not automatically a code-signing certificate. |
| Was the signature created while the signer certificate was valid? | A timestamp token signed by a TSA, then evaluating the signer certificate at the TSA-attested time. | A timestamp does not skip revocation checks, TSA trust, or weak-algorithm checks. |

Therefore, do not use the `jar verified` message alone to conclude an application can safely execute code from that JAR. Check integrity, certificate chain, usage purpose, and signer identity against an allow-list or system trust policy.

## 2. X.509 Certificate Chains and Trust Anchors

A typical certification path consists of:

1. **End-entity/leaf certificate:** the signer's certificate containing the public key used to verify the JAR signature.
2. **Intermediate CA certificate(s):** certificates of intermediate CAs that validate the public key of subordinate CAs.
3. **Trust anchor:** a root CA or certificate/key directly trusted by the recipient and configured in a truststore.

```text
JAR signature
     |
     v
Signer certificate (leaf)
     |
     | signed by Intermediate CA
     v
Intermediate CA certificate
     |
     | signed by Root CA
     v
Root CA / Trust Anchor
     |
     v
Truststore and application policy
```

A trust anchor is a pre-configured point of trust. Simply because a root certificate is bundled inside the JAR file or supplied alongside by the sender does not mean it should be trusted. Accepting a root without an independent verification channel would let an attacker send a fake root and a completely self-consistent chain they generated themselves.

By Java's `CertPath` convention, an X.509 chain is ordered from the target/leaf toward the certificate issued by the trust anchor; the certificate representing the trust anchor itself is not included in `CertPath`. `PKIXParameters` takes one or more `TrustAnchor`s or a `KeyStore` containing trusted certificate entries. `CertPathValidator` checks a path using the PKIX algorithm; `CertPathBuilder` can discover a path when the application only has the target certificate and supporting certificate sources. [Java 26 `CertPath`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/cert/CertPath.html) · [Java 26 `PKIXParameters`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/cert/PKIXParameters.html) · [Java 26 `CertPathBuilder`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/cert/CertPathBuilder.html).

### What PKIX Validates

PKIX path validation checks more than whether each certificate was signed by the preceding issuer. Depending on extensions, parameters, and policy, validation also checks:

- The signature on each certificate in the path.
- `notBefore`/`notAfter` validity at the evaluation time.
- `BasicConstraints`, CA authority, and path length constraints of intermediate CAs.
- Name constraints, certificate policies, and critical extensions.
- `KeyUsage` and algorithm/key-size constraints applicable to the path.
- Revocation status via OCSP or CRL if revocation checking is enabled and data is available.

An expired certificate, revoked certificate, signature using a prohibited algorithm, or certificate issued for the wrong purpose can all invalidate the path. A certificate's `Subject` containing a familiar company name does not substitute for any of these checks.

## 3. Creating a Truststore and Verifying a CA Before Trusting It

Java uses `KeyStore` to store private keys, certificate chains, and trusted certificate entries. For applications requiring a dedicated code-signing policy, use a separate truststore in the current **PKCS12** format rather than arbitrarily importing CAs into the JVM-wide truststore. This ensures the application trusts only CAs approved for software signing.

Before importing a root certificate, inspect its contents and fingerprint:

```bash
keytool -printcert -file company-code-root.cer -v
```

Compare the SHA-256 fingerprint against a value obtained through an independent channel, such as an authenticated internal PKI admin portal, signed release documentation, or direct confirmation from the CA administration team. Do not compare fingerprints only within the same email or same attachment containing the certificate.

After verification, create a dedicated truststore:

```bash
keytool -importcert \
        -alias company-code-root \
        -file company-code-root.cer \
        -keystore code-signing-trust.p12 \
        -storetype PKCS12
```

`keytool` prompts for trust confirmation and a password. Re-inspect the entry:

```bash
keytool -list -v \
        -keystore code-signing-trust.p12 \
        -storetype PKCS12
```

A root CA imported as a trusted certificate entry serves as a trust anchor in `PKIXParameters(KeyStore)`. Do not import a leaf certificate from a JAR as a trusted certificate just to silence the `chainNotValidated` warning; doing so shifts from a CA trust model to directly trusting one specific signer. Pin a leaf/public key only when that is an intentional policy with clear rotation and fingerprint verification procedures.

The JDK's default truststore (`cacerts`) serves CAs trusted by the JDK distribution for its general purposes. That list may not match the right policy for internal code signers. Manage trust anchors according to application purpose, environment, and requirements.

## 4. JAR Signature Block, Manifest, and Certificate Chain

When signing a JAR with `jarsigner`, the signature structure typically adds two file types under `META-INF`:

- `.SF` file: contains digests of the manifest or sections corresponding to individual entries.
- Signature block `.RSA`, `.DSA`, or `.EC`: contains the signature of `.SF` and the certificate or certificate chain authenticating the signer's public key.

When verifying, `jarsigner` checks the signature on `.SF`, digests between `.SF` and the manifest, then reads each listed entry to compare content digests. If an entry was altered after signing, checking fails. If a JAR has multiple signers, each signer has its own signature file/block pair.

The certificate chain packaged inside the signature block helps the recipient build a path, but **does not create a trust anchor by itself**. The root CA usually needs to be pre-configured in the recipient's truststore. Intermediate certificates may be sent alongside the signature or discovered via configured certificate sources.

A JAR may also contain unsigned entries. `jarsigner` emits the `hasUnsignedEntry` warning; the application must decide whether to accept mixed JARs. For executable artifacts, you should generally require all entries containing critical code/configuration to be signed by an approved signer.

## 5. What Does an RFC 3161 Timestamp Prove?

A signature timestamp is generated by a **Time Stamping Authority (TSA)**. When signing a JAR, `jarsigner` can send a hash imprint of the signature to the TSA. The TSA returns a separately signed `TimeStampToken` containing `messageImprint`, hash algorithm, policy, and `genTime` in UTC. The token is cryptographically bound to the signature sent to the TSA.

A timestamp is evidence that the stamped data existed **no later than the `genTime` attested by the TSA**. It is stronger than recording `System.currentTimeMillis()` in a manifest or filename, because that time is self-reported by the signer's machine without independent verification.

```text
JAR entries + manifest
          |
          v
      jarsigner
          |
          +--> .SF + signature block
                    |
                    v
              signer's signature
                    |
                    v
         hash of signature sent to TSA
                    |
                    v
         TSA creates TimeStampToken
         - messageImprint
         - genTime (UTC)
         - TSA signature
         - TSA certificate/policy
                    |
                    v
        token stored in signature block
```

### Timestamps and Expired Signer Certificates

Suppose a signer's code-signing certificate is valid from date A to date B. The JAR is signed and stamped by the TSA at time T, where A ≤ T ≤ B. If the certificate expires after B, a valid timestamp can let the verifier evaluate the signature at T instead of requiring the signer certificate to still be valid at the current time. This is why timestamps are crucial for distributed and long-term archived software.

A timestamp **does not extend a certificate's validity period** and does not turn an invalid signature into a valid one. To rely on a timestamp, at minimum:

1. The token has a valid TSA signature and `messageImprint` matches the signer's signature exactly.
2. `genTime` is verified and falls within the signer certificate's validity period.
3. The signer certificate was not revoked at signing time per appropriate revocation evidence; if the certificate was already revoked before T, a timestamp cannot save the signature.
4. The TSA certificate/path is trusted, satisfies the timestamping purpose, and is not rejected by revocation/algorithm policies.
5. Signing, hashing, key, and certificate path algorithms remain accepted by current security policy.

RFC 3161 requires the TSA to use a trusted time source and a key dedicated to timestamping. The TSA's certificate must contain `ExtendedKeyUsage` `id-kp-timeStamping` (`1.3.6.1.5.5.7.3.8`) marked critical. Verifiers must check token signature, imprint, nonce/timeliness where applicable, TSA certificate status, and TSA policy. [RFC 3161](https://www.rfc-editor.org/rfc/rfc3161.html).

### Timestamps Do Not Replace Revocation Checking

If a signer certificate is revoked due to private key compromise, you need to know the revocation time and reason. A timestamp can provide evidence that a signature existed before the revocation time, but only when the timestamp is trustworthy and policy allows accepting signatures made prior to that time. If key compromise is determined to have occurred before `genTime`, do not treat a timestamp as automatic permission to accept it.

TSA timestamps also have their own lifecycle. A TSA certificate can expire, be revoked, or use algorithms that are no longer accepted. `jarsigner` emits severe warnings `hasExpiredTsaCert` and `tsaChainNotValidated` when a timestamp is no longer valid under the tool's checks. Do not treat a timestamp as perpetual proof without a plan to preserve tokens, chains, revocation evidence, and suitable algorithms for long-term verification.

## 6. Signing a Timestamped JAR with `jarsigner`

Suppose you have PKCS12 keystore `release-signing.p12` with alias `releaseSigner`, containing the signing private key and certificate chain. Use an organization-trusted TSA:

```bash
jarsigner -keystore release-signing.p12 \
          -signedjar app-signed.jar \
          -tsa https://tsa.example.com \
          app.jar releaseSigner
```

If `-storepass` or `-keypass` is not provided, the tool prompts interactively. Avoid placing passwords directly on the command line or in scripts that could be captured in process lists/logs. `-tsa` specifies the TSA URL; `jarsigner` uses the RFC 3161 Time-Stamp Protocol and stores the token in the signature block. You can configure a TSA certificate via `-tsacert` if an alias in the keystore holds the TSA certificate with a Subject Information Access URL.

Do not manually select SHA-1/MD5 or weak keys for compatibility with a legacy system. Let the JDK select current default algorithms unless there is a specific interoperability requirement; if you must override `-sigalg`, `-digestalg`, or `-tsadigestalg`, check supported algorithms and disabled-algorithm policies across all verifying runtimes.

Verify the JAR:

```bash
jarsigner -verify -strict -revCheck -verbose -certs app-signed.jar
```

- `-verify` checks entry signatures and digests.
- `-verbose -certs` displays entry details and signer certificates.
- `-strict` ensures severe warnings result in a non-zero exit code.
- `-revCheck` instructs `jarsigner` to check revocation status via OCSP/CRL; this operation requires network access or appropriate revocation sources.

Without `-revCheck`, `jarsigner` does not enable revocation checking during chain validation. In CI, do not just check for the `jar verified` string: read all warnings, especially `chainNotValidated`, `tsaChainNotValidated`, `disabledAlg`, `badKeyUsage`, `badExtendedKeyUsage`, `hasUnsignedEntry`, and `noTimestamp`. `-strict` converts severe warnings into errors, but informational warnings such as `legacyAlg` or `noTimestamp` still need dedicated handling in CI/policy.

## 7. Validating Chains with the Java PKIX API

When an application needs to enforce its own trust policy, use `CertPathValidator` with the `PKIX` algorithm and a managed truststore. The example below illustrates validating an existing `CertPath`; `KeyStore` should contain only trusted certificate entries representing approved trust anchors.

```java
import java.security.KeyStore;
import java.security.cert.CertPath;
import java.security.cert.CertPathValidator;
import java.security.cert.PKIXParameters;
import java.util.Date;

static void validatePath(
        CertPath path,
        KeyStore trustStore,
        Date validationTime) throws Exception {

    PKIXParameters parameters = new PKIXParameters(trustStore);
    parameters.setDate(validationTime);

    // Enable revocation checking; the provider may need OCSP/CRL access.
    parameters.setRevocationEnabled(true);

    CertPathValidator validator = CertPathValidator.getInstance("PKIX");
    validator.validate(path, parameters);
}
```

`PKIXParameters(KeyStore)` extracts trust anchors from trusted certificate entries. Private-key entries in the keystore do not automatically become trust anchors. `setDate` sets the time at which PKIX evaluates path validity; if unset, PKIX evaluates at the current time by default. Revocation checking may require querying OCSP or CRL and can fail when data cannot be retrieved. In production environments, configure revocation sources, timeouts, caches, fallbacks, and offline behavior per security policy; do not enable `SOFT_FAIL` merely to mask network failures if the system requires fail-closed behavior.

If you already have the signer leaf and intermediate certificates, build a `CertPath` via `CertificateFactory` and call the validator. If intermediate certificates are missing, use `CertPathBuilder` together with `PKIXBuilderParameters` and `CertStore` to discover the path. Do not manually chain certificates by matching issuer names and treat that as validated.

## 8. Retrieving Signers and Timestamps from a JAR with `JarFile`

`JarFile` can verify entry contents and supply `CodeSigner` instances. You must open the JAR with verification enabled and read entries to EOF; `JarEntry.getCodeSigners()` has data only after the entry has been completely read and verified.

```java
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Path;
import java.security.CodeSigner;
import java.security.Timestamp;
import java.util.Date;
import java.util.jar.JarEntry;
import java.util.jar.JarFile;

static void inspectEntry(Path jarPath, String entryName) throws Exception {
    try (JarFile jar = new JarFile(jarPath.toFile(), true)) {
        JarEntry entry = jar.getJarEntry(entryName);
        if (entry == null) {
            throw new IllegalArgumentException("Entry not found: " + entryName);
        }

        // Read the entire entry so JarFile performs digest/signature checking.
        try (InputStream input = jar.getInputStream(entry)) {
            input.transferTo(OutputStream.nullOutputStream());
        }

        CodeSigner[] signers = entry.getCodeSigners();
        if (signers == null || signers.length == 0) {
            throw new SecurityException("Entry is unsigned: " + entryName);
        }

        for (CodeSigner signer : signers) {
            Timestamp timestamp = signer.getTimestamp();
            Date signingTime = timestamp == null
                    ? new Date()
                    : timestamp.getTimestamp();

            System.out.println("Signer path: " + signer.getSignerCertPath());
            System.out.println("Timestamp: " + signingTime);

            // Here call validatePath(signer.getSignerCertPath(),
            // signerTrustStore, signingTime) per application trust policy.
            // If timestamp != null, separately validate the TSA path/token and policy.
        }
    }
}
```

The example checks only one specific entry. For a real JAR, iterate over all payload entries the application will use, read each entry to EOF, reject unsigned entries if policy requires the entire artifact to be signed, and check each entry's signers. A JAR may have multiple signers; the application must decide whether it requires one specific signer, a set of signers, or at least one signer on an allow-list.

`CodeSigner.getTimestamp()` returns `null` if the signature is not timestamped. If present, `Timestamp.getTimestamp()` returns the time and `Timestamp.getSignerCertPath()` returns the TSA's path. This data allows the application to apply validation time and custom trust policies. However, reading `CodeSigner` does not replace validating the trust anchor, TSA certificate, revocation, and certificate usage purpose.

### Checking Certificate Usage Purpose

For the signer leaf, check `KeyUsage` `digitalSignature` if the extension is present and `ExtendedKeyUsage` `codeSigning` (`1.3.6.1.5.5.7.3.3`) if the certificate restricts usage purposes. For the TSA leaf, RFC 3161 requires EKU `id-kp-timeStamping` (`1.3.6.1.5.5.7.3.8`), and the EKU extension must be critical. JDK `jarsigner` emits severe warnings `badKeyUsage` and `badExtendedKeyUsage` when the signer certificate does not permit code signing.

Do not use a certificate having only EKU `serverAuth` or `clientAuth` as a code-signing certificate simply because it is trusted by a CA. The trust path proves the issuance chain; `KeyUsage`/EKU proves the permitted key purpose.

## 9. Evaluating Timestamps at the Right Point in Time

When a JAR has a timestamp, the evaluation time for the signer certificate is typically `Timestamp.getTimestamp()`, after the token and TSA have been verified. When there is no timestamp, there is no independent evidence of when the signature was created; certificate checks usually have to rely on the current time and policy regarding unsigned-time artifacts.

| State | How Signer Certificate Is Evaluated | Outcome to Consider |
|---|---|---|
| Not expired, no timestamp | At current time. | Path must still be valid; revocation and trust checks required. |
| Expired, valid timestamp within certificate validity | At the TSA's `genTime`. | Old signatures may continue verifying if signer path was valid then, TSA is trusted, and algorithms remain acceptable. |
| Expired, no timestamp | No trusted proof of signing time. | Do not infer the signature was created before expiry; JAR may no longer verify after expiry. |
| Revoked before or at `genTime` | Check revocation evidence and revocation time. | Do not accept merely because a timestamp is present. |
| Revoked after `genTime` | Requires historical evidence and revocation reason. | Timestamp may help prove the signature existed before revocation, but final acceptance depends on policy and compromise type. |
| TSA chain expired/untrusted or invalid token | Timestamp is rejected. | Do not use the timestamp to alter the signer's validation date. |

`PKIXParameters.setDate` only sets the time PKIX uses to evaluate the path. It does not verify the RFC 3161 token itself, prove `messageImprint` matches the signature, check TSA policy, or supply missing historical revocation data. Those steps must be performed by the timestamp verification mechanism and authoritative PKI policy.

## 10. Certificate Revocation: OCSP, CRL, and Fail-Closed Policy

A certificate can be revoked before expiration, for instance due to private key compromise, inaccurate subject details, or CA distrust. Two common mechanisms:

- **CRL (Certificate Revocation List):** the CA signs a list of revoked certificate serial numbers with an issue date and next update time.
- **OCSP (Online Certificate Status Protocol):** the client queries a responder about the status of a specific certificate.

`PKIXRevocationChecker` supports OCSP and CRL. Per Java 26 Javadoc, OCSP is preferred by default with CRL as fallback; you can use `PREFER_CRLS` or `NO_FALLBACK` to adjust this. `SOFT_FAIL` allows ignoring certain connection errors when fetching revocation status. This is a risk decision: a fail-open system may accept a certificate when it cannot verify whether the certificate has been revoked.

In critical release and artifact verification workflows:

- Retain check results and time-stamped revocation evidence sources.
- Ensure proper network routes, proxies, timeouts, and caching to OCSP/CRL endpoints.
- Explicitly define behavior when responders are unreachable.
- Distinguish `revoked`, `good`, and `unknown` statuses; do not treat `unknown` as `good`.
- For long-term timestamps, preserve the evidence needed to evaluate status at signing time, not just current status.

In `jarsigner`, revocation checking is not enabled by default; add `-revCheck` when policy requires it. This option requests revocation status checks for certificates in the signer chain. Do not assume it replaces full verification of the TSA token, TSA certificate path, EKU, and timestamp policy; those steps must be checked separately per trust policy. In code directly using PKIX APIs, check `PKIXParameters.isRevocationEnabled()` and configure `PKIXRevocationChecker` per policy.

## 11. Algorithm Policies in the JDK

A certificate chain can be structurally sound yet still be rejected because an algorithm or key size is no longer accepted. The JDK has related security properties:

| Security Property | Primary Scope |
|---|---|
| `jdk.certpath.disabledAlgorithms` | Algorithms/key sizes prohibited during certification path validation. |
| `jdk.jar.disabledAlgorithms` | Algorithms prohibited in JAR signature verification. If a signature uses a disabled algorithm, the JAR is treated as unsigned for verification. |
| `jdk.security.legacyAlgorithms` | Algorithms treated as legacy; tools may emit informational warnings foreshadowing future disabling. |

These properties are configured in `<java-home>/conf/security/java.security` in modern JDKs. Exact values vary by release and JDK vendor; do not copy a hard-coded list from old articles. `jarsigner` uses `jdk.jar.disabledAlgorithms` and `jdk.security.legacyAlgorithms`; Oracle's PKIX implementation uses `jdk.certpath.disabledAlgorithms` when building/validating paths.

Do not remove a global algorithm restriction just to let an old JAR pass checks. The proper fix is to re-release the artifact with current digest/signature algorithms and key sizes, update the certificate chain, re-timestamp with an appropriate TSA, or replace unmaintained dependencies. If a compatibility exception is needed during a transition period, it must have explicit scope, deadline, and approver.

## 12. Signer Identity and Allow-Lists

A certificate subject/CN is display information, not a unique identifier. Multiple certificates can share the same Common Name; an organization can rename itself, reissue certificates, or switch CAs. Applications should define signer policy using one or more factors:

- Approved trust anchor/CA for code signing.
- Required certificate policy OID or EKU/KeyUsage.
- Pinned certificate fingerprint or public key/SPKI if direct trust is needed.
- Signer identity and rotation rules managed in an allow-list.
- Artifact name, version, repository, or release metadata tied to an authenticated release process.

Do not compare only `X509Certificate.getSubjectX500Principal()` against a company name string. If pinning a certificate fingerprint, plan how to rotate the fingerprint when the certificate is reissued. If pinning a public key, evaluate key-compromise risks and how to transition to a new key.

A JAR with multiple signers is not automatically more trustworthy than a JAR with one signer. Define exact acceptance conditions: must have signer A, must have both A and B, or must have at least one signer belonging to an allowed group. Do not check "has any certificate" in place of a signer policy.

## 13. Key Warnings When Verifying a JAR

| `jarsigner` Warning | Meaning | Resolution |
|---|---|---|
| `chainNotValidated` | Signer certificate chain could not be validated to a trust anchor. | Check intermediates/roots and truststore; do not arbitrarily import the leaf to silence the warning. |
| `tsaChainNotValidated` | TSA chain or timestamp is invalid. | Verify TSA certificate, EKU, chain, revocation, and timestamp token. |
| `hasExpiredCert` | Signer certificate is expired at evaluation time. | Check whether a valid timestamp predates expiration; otherwise issue a new certificate and re-sign. |
| `hasExpiredTsaCert` | Timestamp is expired under the tool's validation. | Check TSA chain/token and long-term timestamp preservation plan. |
| `disabledAlg` | Algorithm or key size is prohibited by current policy. | Re-sign with a current algorithm; do not remove global restrictions. |
| `legacyAlg` | Algorithm is deemed weak/legacy though not yet disabled. | Plan re-signing before future JDKs disable it. |
| `badKeyUsage` / `badExtendedKeyUsage` | Certificate does not permit code signing. | Use a certificate issued for the proper purpose. |
| `hasUnsignedEntry` | Entries exist that are not integrity-checked by the signature. | Check whether entries can execute/affect the app; re-sign complete artifact if policy requires. |
| `noTimestamp` | Signature lacks a timestamp. | Consider re-signing with a TSA timestamp before long-term distribution. |

`jarsigner -strict` converts severe warnings into errors with a non-zero exit code. If only informational warnings exist, the tool may still return exit code 0; CI must inspect warnings and enforce its own policy rather than relying solely on exit code.

## 14. Verification Workflow Before Running a JAR

A release/deployment workflow can follow this order:

1. **Verify artifact origin:** fetch the JAR from an authenticated repository/release channel; check out-of-band hashes if required by workflow.
2. **Check signature and entry digests:** run `jarsigner -verify -strict -verbose -certs`; reject JARs with modified entries or failing unsigned-entry policy.
3. **Verify signer chain:** validate leaf/intermediates to a managed trust anchor; confirm `KeyUsage`/EKU and that signer identity is on the allow-list.
4. **Verify timestamp:** validate token, TSA chain, TSA EKU, `genTime`, message imprint, policy, and revocation evidence.
5. **Check algorithms:** cross-check against `jdk.jar.disabledAlgorithms`, `jdk.certpath.disabledAlgorithms`, and `jdk.security.legacyAlgorithms` of the deployment runtime.
6. **Evaluate revocation:** perform OCSP/CRL per policy; define clear behavior when revocation sources are unreachable.
7. **Record decision:** log signer fingerprint, chain/trust anchor, timestamp, revocation result, algorithms, and JDK build used for verification.
8. **Execute only after policy passes:** a mathematically valid signature from an untrusted signer must still be rejected.

## 15. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| A JAR with a valid signature is guaranteed safe. | A signature only proves content matches a private key; you still need signer trust and application policy. |
| A certificate chain bundled in the JAR creates trust by itself. | The chain only supplies path-building data; trust anchors must be configured independently by the recipient. |
| The root certificate must be inside `CertPath`. | By Java PKIX convention, the trust anchor is omitted from `CertPath`; it is supplied via `PKIXParameters`. |
| `jar verified` means the signer is trusted. | `JarFile` verification does not establish signer trust; separate PKIX validation and allow-lists are required. |
| Timestamp means file time or signer machine time. | An RFC 3161 token signed by a TSA proves data existed no later than `genTime`. |
| A timestamp extends the signer certificate's validity. | A timestamp provides evidence to evaluate the signature at signing time; certificates still expire and revocation must still be checked. |
| Having a timestamp means you don't need to check the TSA. | TSA signature, certificate path, EKU, revocation, and policy must all be verified. |
| OCSP/CRL is always checked by default in `jarsigner`. | `jarsigner` requires `-revCheck`; without this option, revocation checking is not performed. |
| `-strict` turns every warning into an error. | It turns severe warnings into errors; informational warnings can still return exit code 0. |
| Comparing CN in the certificate is enough. | CN is not a unique identifier; CA/trust policy, EKU, and signer pin/allow-list are required. |

## 16. Implementation Checklist

- [ ] Distinguished JAR signature verification from signer trust verification.
- [ ] Understood leaf, intermediate CA, and trust anchor; trusted roots are configured outside the artifact.
- [ ] Verified CA fingerprint via an independent channel before importing into truststore.
- [ ] Used a dedicated PKCS12 truststore per application policy when internal signer trust is needed.
- [ ] Checked PKIX path, validity period, `BasicConstraints`, `KeyUsage`, EKU, and algorithm constraints.
- [ ] Identified allowed signers via CA/policy/fingerprint or allow-list; not relying solely on CN.
- [ ] Read every JAR entry completely before calling `JarEntry.getCodeSigners()`.
- [ ] Decided how to handle unsigned entries and multi-signer JARs.
- [ ] Generated an RFC 3161 timestamp from a trusted TSA when long-term storage/verification is needed.
- [ ] Verified `messageImprint`, `genTime`, TSA chain, TSA EKU `id-kp-timeStamping`, and TSA revocation.
- [ ] Evaluated the signer certificate at a valid timestamp when a token exists; never used an invalid timestamp to bypass expiry.
- [ ] Enabled revocation checking per policy and understood behavior when OCSP/CRL is unreachable.
- [ ] Checked `jdk.certpath.disabledAlgorithms`, `jdk.jar.disabledAlgorithms`, and legacy warnings of the target JDK.
- [ ] Used `jarsigner -verify -strict` and handled informational warnings in CI.
- [ ] Established procedures for certificate/key rotation, timestamp preservation, and artifact re-signing.
- [ ] Re-verified on the exact JDK build running in production; no reliance on preview/incubator APIs or legacy mechanisms.

## Official References

- [Java SE 26 — `JarFile`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/jar/JarFile.html)
- [Java SE 26 — `JarEntry`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/jar/JarEntry.html)
- [Java SE 26 — `CodeSigner`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/CodeSigner.html)
- [Java SE 26 — `Timestamp`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/Timestamp.html)
- [Java SE 26 — `CertPathValidator`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/cert/CertPathValidator.html)
- [Java SE 26 — `PKIXParameters`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/cert/PKIXParameters.html)
- [Java SE 26 — `PKIXRevocationChecker`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/cert/PKIXRevocationChecker.html)
- [Java PKI Programmer's Guide](https://docs.oracle.com/en/java/javase/26/security/java-pki-programmers-guide.html)
- [The `jarsigner` Command — JDK 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jarsigner.html)
- [The `keytool` Command — JDK 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/keytool.html)
- [RFC 3161 — Internet X.509 Public Key Infrastructure Time-Stamp Protocol](https://www.rfc-editor.org/rfc/rfc3161.html)
- [RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and CRL Profile](https://www.rfc-editor.org/rfc/rfc5280.html)
- [JDK 26 — Disabling and Restricting Cryptographic Algorithms](https://docs.oracle.com/en/java/javase/26/security/java-cryptography-architecture-jca-reference-guide.html)

*Content updated: 27-11-2026. The PKIX/JAR APIs used in this lesson are stable Java SE APIs. A timestamp is only valid when the token and TSA are verified; trust anchors, revocation, and algorithms must comply with the deployed runtime's policy.*
