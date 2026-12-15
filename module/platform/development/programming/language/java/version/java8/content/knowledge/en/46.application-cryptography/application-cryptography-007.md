# `PKIXRevocationChecker`, OCSP, and CRL in Java

**Parent topic:** Application Cryptography. **Focus:** Checking whether X.509 certificates have been revoked during PKIX path validation in Java 8+ using `PKIXRevocationChecker`, `OCSP`, and `CRL`. This lesson distinguishes provider default mechanisms from an explicitly configured checker, explains the `PREFER_CRLS`, `NO_FALLBACK`, `ONLY_END_ENTITY`, and `SOFT_FAIL` options, how OCSP/CRL status information is obtained, and how to operate revocation checking safely.

**Versions:** `PKIXRevocationChecker`, `CertPathValidator`, `PKIXParameters`, `CertStore`, and the options in this lesson have been available since Java 8 and remain supported in current Java. Complete runnable programs use **Java 17+**. Content references Java SE 26 and active IETF standards; `RFC 6960` replaced `RFC 2560` for the OCSP protocol.

> **Key takeaway:** A valid signature and unexpired validity window **are not enough** to conclude a certificate remains trustworthy. A CA may revoke a certificate before its expiration date. PKIX revocation checking adds a step to query status via OCSP or inspect a CRL. `PKIXRevocationChecker` lets you configure the mechanism, preference order, and policy when status data is unavailable. `SOFT_FAIL` relaxes only specified connectivity/availability errors; it never turns a `revoked` certificate into a valid one.

## 1. Why Is Certificate Revocation Checking Necessary?

An X.509 certificate typically contains:
- Subject and public key.
- Issuer, typically a CA.
- Serial number.
- Validity start and end timestamps (`notBefore`, `notAfter`).
- Digital signature of the issuer.
- Extensions such as `KeyUsage`, `BasicConstraints`, `AuthorityInformationAccess`, and `CRLDistributionPoints`.

The digital signature confirms the certificate contents were signed by the issuer's key. The validity period confirms the certificate is neither before its start date nor past its expiration date. Yet a CA may still have to revoke a certificate within that period, for instance:

- The subject's private key was compromised or suspected of being copied.
- The subject changed roles or is no longer permitted to use the certificate.
- The CA issued the certificate with erroneous info or against policy.
- The system discovers a certificate was improperly issued.
- The certificate was replaced and the CA wants to invalidate the old one.

If an application checks only signatures and expiration dates, revoked certificates can still pass those checks. Thus PKIX validation often needs revocation status checking according to the application's security policy.

### 1.1. Four Distinct Questions During Validation

| Check | Question | Typical Mechanism |
| --- | --- | --- |
| Path building | Can an issuer chain be found connecting the target certificate to a trust anchor? | `CertPathBuilder` |
| Path validation | Are signatures, validity periods, constraints, policies, and PKIX rules valid? | `CertPathValidator` |
| Revocation | Has any certificate in the path been revoked? | OCSP or CRL via PKIX |
| Identity/hostname | Does the certificate represent the exact server the client connected to? | Hostname verification in TLS/JSSE |

These steps are related but do not replace each other. An unrevoked certificate can still be expired, fail hostname matching, fail EKU/policy, or fail to chain to a trust anchor. Conversely, a certificate with a valid signature and matching hostname can still be revoked.

### 1.2. Certification Path and Trust Anchor

A typical X.509 path is ordered from the target certificate toward the CA:

```text
End-entity certificate
        |
        v
Intermediate CA certificate
        |
        v
Intermediate CA certificate
        |
        v
Trust anchor (CA trusted by the application)
```

`CertPath` normally contains the target certificate and necessary intermediates. The trust anchor is supplied separately via `PKIXParameters`; the trust anchor certificate is omitted from `CertPath` per X.509 PKIX convention.

Revocation checking focuses on the certificates in the path that the provider must validate. A trust anchor directly trusted by the application is generally not treated as an intermediate certificate in the path; if an organization wishes to replace or revoke a trust anchor, it must update the corresponding trust store/trust policy.

## 2. Two Status Data Sources: CRL and OCSP

### 2.1. CRL — Certificate Revocation List

A `CRL` is a digitally signed list issued by a CA or an authorized CRL issuer. The list contains serial numbers of revoked certificates along with issuer info, timestamps, and relevant extensions.

A CRL typically contains:
- `issuer`: name of the CRL issuer.
- `thisUpdate`: timestamp when the status in the CRL was known to be accurate.
- `nextUpdate`: timestamp when the next update is expected.
- `revokedCertificates`: list of entries containing serial number, revocation time, and reason if present.
- `CRL number`: version number of the CRL if the extension is used.
- Signature of the CRL issuer.

The application downloads the CRL, verifies its signature and issuer, checks its validity window and scope, and searches for the target certificate's serial number. If the serial appears in an applicable CRL, the certificate is revoked.

**CRL Distribution Points** is a certificate extension that can indicate where to fetch the CRL. A CRL may cover only a subset of certificates or a subset of revocation reasons; never assume any downloadable CRL is complete proof for every certificate.

CRLs are typically updated periodically. An advantage is checking many certificates from one shared download that can be cached. Drawbacks are that CRLs can grow large, newly revoked certificates experience a delay until the next issuance, and clients must handle freshness/caching properly.

### 2.2. OCSP — Online Certificate Status Protocol

`OCSP` lets a client query the status of a specific certificate from an OCSP responder. Identifying information typically includes the certificate's issuer and serial number.

An OCSP response reports a status:
- `good`: at a minimum under RFC 6960, the responder indicates no certificate with the queried serial is currently revoked within the scope checked. This status **does not necessarily prove the certificate was ever issued**.
- `revoked`: the certificate has been revoked; the response may include revocation time and reason.
- `unknown`: the responder does not know the status, typically because it does not manage that issuer/certificate.

`unknown` does not mean `good`. RFC 6960 allows clients to consider alternative status sources, such as CRLs, when a responder returns `unknown`.

An OCSP response also includes timestamps:
- `thisUpdate`: most recent time the status was confirmed accurate.
- `nextUpdate`: expected time newer data will be available; this field may be absent.
- `producedAt`: timestamp when the response was generated.

The client must verify the response, the responder's signature and authorization, and validity timestamps. A responder may be delegated by the CA to sign responses using an appropriate responder certificate. Never accept an unverified text string or HTTP response as status proof.

OCSP generally supplies fresher status than CRLs, and single-certificate responses are typically small. In exchange, the client must connect to the responder, may reveal which certificate it is checking to the responder operator, and must handle network latency/failures.

### 2.3. Comparing CRL and OCSP

| Criterion | CRL | OCSP |
| --- | --- | --- |
| Data | List of many revoked certificates | Status for each queried certificate |
| Where specified | CRL Distribution Points | Authority Information Access (AIA), OCSP access method |
| Updates | Periodic CRL issuance schedule | Responder returns response per request |
| Caching | Cache CRL by issuer/scope/time | Cache response by CertID and validity interval |
| Size | Can be large when an issuer issues many certificates | Usually smaller for one certificate |
| Privacy | Downloading a CRL may avoid revealing which specific certificate is checked | Responder can observe which certificate the client queries |
| When unreachable | Cannot fetch fresh CRL or no matching CRL available | Cannot obtain response |
| Fallback option | Can try OCSP depending on policy | Can try CRL depending on policy |

OCSP stapling is a distribution mechanism in TLS: the server attaches a pre-fetched response so the client need not query the responder on every handshake. That is a TLS integration mechanism, distinct from merely configuring an OCSP URL for standalone PKIX validation. If an application obtains DER-encoded responses from a properly verified source, `setOcspResponses` can accept responses per certificate.

## 3. `PKIXRevocationChecker` in Java

`java.security.cert.PKIXRevocationChecker` is an extended `PKIXCertPathChecker` implementation for PKIX revocation checking.

Key APIs:

| API | Role |
| --- | --- |
| `CertPathValidator.getInstance("PKIX")` | Create a validator for the PKIX algorithm |
| `CertPathValidator.getRevocationChecker()` | Obtain a revocation checker from the validator |
| `CertPathBuilder.getInstance("PKIX")` | Create a builder for the PKIX algorithm |
| `CertPathBuilder.getRevocationChecker()` | Obtain a checker from the builder |
| `PKIXRevocationChecker.setOptions(...)` | Configure revocation options |
| `PKIXRevocationChecker.setOcspResponder(URI)` | Specify an OCSP responder |
| `PKIXRevocationChecker.setOcspResponderCert(...)` | Specify the OCSP responder certificate |
| `PKIXRevocationChecker.setOcspExtensions(...)` | Set extensions in OCSP requests |
| `PKIXRevocationChecker.setOcspResponses(...)` | Provide pre-fetched DER-encoded OCSP responses |
| `PKIXParameters.addCertPathChecker(...)` | Attach checker to validation parameters |
| `CertPathValidator.validate(...)` | Validate an existing path |

The checker obtained from a validator or builder must be cast to `PKIXRevocationChecker` if the provider returns that subtype:

```java
CertPathValidator validator =
        CertPathValidator.getInstance("PKIX");

PKIXRevocationChecker checker =
        (PKIXRevocationChecker) validator.getRevocationChecker();
```

This is a configuration snippet; it does not yet perform validation because there is no `CertPath` or trust anchors.

### 3.1. Proper Configuration Sequence

1. Create a `CertPathValidator` or `CertPathBuilder` for PKIX.
2. Obtain `PKIXRevocationChecker` from that object.
3. Configure options and OCSP/response details before attaching the checker.
4. Create `PKIXParameters` or `PKIXBuilderParameters` with trust anchors.
5. Add the checker to parameters.
6. Call `validate` or `build`.

Skeleton example:

```java
CertPathValidator validator =
        CertPathValidator.getInstance("PKIX");

PKIXRevocationChecker checker =
        (PKIXRevocationChecker) validator.getRevocationChecker();

checker.setOptions(EnumSet.of(
        PKIXRevocationChecker.Option.PREFER_CRLS));

PKIXParameters parameters = new PKIXParameters(trustAnchors);
parameters.addCertPathChecker(checker);

// Once an explicit checker is attached, the provider's default revocation
// mechanism can be disabled to avoid running a parallel default check.
parameters.setRevocationEnabled(false);

PKIXCertPathValidatorResult result =
        (PKIXCertPathValidatorResult)
                validator.validate(certPath, parameters);
```

This is an **application integration pattern**. `trustAnchors` is the configured set of `TrustAnchor` instances; `certPath` is the X.509 path ordered from target certificate toward issuer, excluding the trust anchor. The pattern runs only when the application supplies a real path and trust anchors.

### 3.2. Why Can `revocationEnabled=false` Be Set Once a Checker Is Attached?

`PKIXParameters` enables the provider's default revocation mechanism by default. However, when a `PKIXRevocationChecker` is added via `addCertPathChecker` or `setCertPathCheckers`, that checker is still invoked **regardless** of the `revocationEnabled` flag.

Therefore, once an application attaches an explicit checker, setting:

```java
parameters.setRevocationEnabled(false);
```

disables the provider's default mechanism while the explicit checker still performs revocation checking. This prevents running an extra default mechanism alongside the configuration explicitly chosen by the application.

**Warning:** if no `PKIXRevocationChecker` or alternative checker is attached, calling `setRevocationEnabled(false)` disables default revocation checking. Never use this line as a way to "bypass OCSP errors" in production.

### 3.3. Checkers Are Cloned When Added to Parameters

`PKIXParameters.addCertPathChecker` clones the checker to protect against the caller mutating the original object afterward. `getCertPathCheckers()` also returns clones.

Consequently:
- Call `setOptions`, `setOcspResponder`, and other setters **before** adding the checker.
- Do not modify the original checker after adding it expecting `parameters` to update.
- Do not share a stateful checker across multiple concurrent validation threads.
- Create appropriate checkers/parameters per validation or use a verified management mechanism.

Objects in the `CertPath` API are generally not guaranteed thread-safe unless explicitly documented. `PKIXParameters` and instance methods of `CertPathValidator` must also follow corresponding thread-safety rules.

## 4. `PKIXRevocationChecker` Options

`PKIXRevocationChecker.Option` provides four main options:

| Option | Meaning | When to Consider |
| --- | --- | --- |
| `PREFER_CRLS` | Prefer CRLs over OCSP | Environments with stable CRL infrastructure or wanting fewer OCSP queries |
| `NO_FALLBACK` | Disable fallback between OCSP and CRL | When policy requires using only one status source |
| `ONLY_END_ENTITY` | Check only the leaf/end-entity certificate | Only when policy permits skipping intermediate CA revocation checks |
| `SOFT_FAIL` | Allow succeeding in certain cases where status is unreachable due to temporary network/OCSP service errors | Only when risk policy permits and monitoring is in place |

### 4.1. Checker Defaults

When no options are set:
- OCSP is preferred.
- CRL serves as fallback if OCSP encounters issues per provider policy.
- All certificates within the checker's scope must be processed according to PKIX/provider rules unless restricted by an option.

`checker.getOptions()` may return an empty set when no options have been selected. This **does not mean** revocation checking is disabled; it represents the checker's default configuration.

### 4.2. `PREFER_CRLS`

`PREFER_CRLS` reverses the preference order so CRLs are tried before OCSP. Without `NO_FALLBACK`, the remaining mechanism can still act as a fallback per provider rules.

Example:

```java
checker.setOptions(EnumSet.of(
        PKIXRevocationChecker.Option.PREFER_CRLS));
```

This configures **CRLs preferred, with fallback still permitted**.

For CRL-only in an explicit checker:

```java
checker.setOptions(EnumSet.of(
        PKIXRevocationChecker.Option.PREFER_CRLS,
        PKIXRevocationChecker.Option.NO_FALLBACK));
```

This is a stricter choice: when CRLs cannot supply status per policy, the checker does not switch to OCSP.

### 4.3. `NO_FALLBACK`

`NO_FALLBACK` disables the fallback source. Without `PREFER_CRLS`, OCSP is preferred by default and does not fall back to CRL. With both options, CRL is preferred and does not fall back to OCSP.

Do not set `NO_FALLBACK` merely to cut network traffic if the system still depends on revocation status availability. A single data source can create a single point of failure; policy must explicitly define behavior when that source is down.

### 4.4. `ONLY_END_ENTITY`

`ONLY_END_ENTITY` restricts revocation checking to the target certificate. When enabled, intermediate CAs are not checked for revocation by that checker.

A revoked intermediate CA can compromise many certificates below it. Enable this option only when PKI policy/architecture explicitly handles intermediate checking in another layer or excludes it from application requirements.

### 4.5. `SOFT_FAIL`

`SOFT_FAIL` allows the revocation check to succeed in certain situations where status cannot be determined because:
- CRL or OCSP response cannot be retrieved due to network errors.
- The OCSP responder returns `internalError` or `tryLater` per the protocol.

When fallback is enabled, Java permits soft-fail only when **both mechanisms** fail due to the specified conditions. When `NO_FALLBACK` is enabled, those conditions apply to the single selected mechanism.

`SOFT_FAIL` **is not** an option to "ignore all revocation errors":
- A response confirming `revoked` is never treated as valid.
- Responses with invalid signatures, wrong issuers, or invalid structure do not become `good` just because `SOFT_FAIL` is set.
- An `unknown` status is not `good`; it must follow provider and policy handling/fallback.
- Trust misconfigurations, invalid certificate paths, or disallowed algorithms are not network errors skipped by `SOFT_FAIL`.

Using `SOFT_FAIL` is a **bounded fail-open** decision. For authentication, payments, digital signing, or sensitive access control, prefer fail-closed: if revocation status cannot be verified, reject the certificate until reliable status is obtained.

## 5. Two Defaults to Distinguish in Oracle JDK

There is an easily confused difference between **the SUN PKIX provider's default mechanism** and **a checker explicitly retrieved and attached by the application**.

### 5.1. When Using Only the Provider's Default Revocation

In current Oracle JDK / SUN provider:
- `PKIXParameters` defaults to `revocationEnabled=true`.
- Security property `ocsp.enable` defaults to `false`.
- With default revocation enabled and `ocsp.enable=false`, the provider uses CRLs.
- With `ocsp.enable=true`, the provider uses OCSP and can fall back to CRLs if OCSP encounters issues.

`ocsp.enable` is a **security property**, not an ordinary system property name. It can be configured in `java.security` or via `Security.setProperty` at an appropriate initialization point.

SUN provider default behavior table:

| `revocationEnabled` | `ocsp.enable` | Mechanism |
| --- | --- | --- |
| `true` | `false` | CRL |
| `true` | `true` | OCSP, CRL fallback |
| `false` | `false` | No revocation checking |
| `false` | `true` | No revocation checking |

This describes behavior documented by Oracle JDK for the SUN provider; other providers may have their own policies.

### 5.2. When the Application Attaches an Explicit `PKIXRevocationChecker`

For an explicit checker, the `PKIXRevocationChecker` API documents defaults:
- OCSP is preferred.
- CRL is fallback.
- `PREFER_CRLS` reverses preference.
- `NO_FALLBACK` disables fallback.

This is the checker's own configuration. Do not infer that `ocsp.enable=false` automatically turns an explicit checker into CRL-only. For exact control, configure `setOptions`.

## 6. Runnable Java 17+: Configuring a Checker and Attaching to `PKIXParameters`

This program tests retrieving the checker, setting options, configuring an OCSP responder, and attaching the checker to `PKIXParameters`. It **does not** call OCSP/CRL and **does not** validate a real certificate; the trust anchor uses a random key purely to illustrate parameter setup.

Create **`RevocationCheckerConfigDemo.java`**:

```java
import java.net.URI;
import java.security.KeyPairGenerator;
import java.security.cert.CertPathValidator;
import java.security.cert.PKIXParameters;
import java.security.cert.PKIXRevocationChecker;
import java.security.cert.TrustAnchor;
import java.util.Collections;
import java.util.EnumSet;
import javax.security.auth.x500.X500Principal;

public class RevocationCheckerConfigDemo {
    public static void main(String[] args) throws Exception {
        CertPathValidator validator =
                CertPathValidator.getInstance("PKIX");

        PKIXRevocationChecker checker =
                (PKIXRevocationChecker)
                        validator.getRevocationChecker();

        System.out.println("Algorithm: "
                + validator.getAlgorithm());
        System.out.println("Default options empty: "
                + checker.getOptions().isEmpty());

        checker.setOptions(EnumSet.of(
                PKIXRevocationChecker.Option.PREFER_CRLS));

        checker.setOcspResponder(
                URI.create("https://ocsp.example.test"));

        System.out.println("Prefer CRLs: "
                + checker.getOptions().contains(
                        PKIXRevocationChecker.Option.PREFER_CRLS));
        System.out.println("Fallback disabled: "
                + checker.getOptions().contains(
                        PKIXRevocationChecker.Option.NO_FALLBACK));
        System.out.println("OCSP override: "
                + checker.getOcspResponder());

        KeyPairGenerator generator =
                KeyPairGenerator.getInstance("RSA");
        generator.initialize(2048);
        var pair = generator.generateKeyPair();

        TrustAnchor anchor = new TrustAnchor(
                new X500Principal("CN=Example Root"),
                pair.getPublic(),
                null);

        PKIXParameters parameters =
                new PKIXParameters(
                        Collections.singleton(anchor));

        System.out.println("Default revocation enabled: "
                + parameters.isRevocationEnabled());

        parameters.addCertPathChecker(checker);
        parameters.setRevocationEnabled(false);

        PKIXRevocationChecker installed =
                (PKIXRevocationChecker)
                        parameters.getCertPathCheckers().get(0);

        System.out.println("Revocation flag after custom checker: "
                + parameters.isRevocationEnabled());
        System.out.println("Installed checker prefers CRLs: "
                + installed.getOptions().contains(
                        PKIXRevocationChecker.Option.PREFER_CRLS));
    }
}
```

Compile and run:

```bash
javac --release 17 RevocationCheckerConfigDemo.java
java RevocationCheckerConfigDemo
```

**Stdout:**

```text
Algorithm: PKIX
Default options empty: true
Prefer CRLs: true
Fallback disabled: false
OCSP override: https://ocsp.example.test
Default revocation enabled: true
Revocation flag after custom checker: false
Installed checker prefers CRLs: true
```

**Explanation:**
1. `getRevocationChecker()` returns the checker provided by the PKIX provider.
2. `getOptions()` is initially empty because no options have been set.
3. `PREFER_CRLS` prioritizes CRLs; `NO_FALLBACK` is unset, so fallback remains enabled.
4. `setOcspResponder` overrides responder addresses inferred from certificate AIA or default properties. In this CRL-preferred demo, that URL only matters if OCSP is actually used.
5. `PKIXParameters` enables revocation by default.
6. After adding the explicit checker, `setRevocationEnabled(false)` disables the provider's default mechanism; the attached checker stays active.
7. The program does not call `validate` because there is no real certificate path or CA. Do not treat this stdout as proof that any certificate passed revocation checking.

## 7. Configuring the OCSP Responder and Pre-Fetched Responses

### 7.1. Responder URI

`PKIXRevocationChecker.setOcspResponder(URI)` sets the OCSP responder address. If unset, the provider can look up the URL from the certificate's Authority Information Access extension or corresponding security configuration.

`setOcspResponder` overrides:
- URL set via the `ocsp.responderURL` security property.
- OCSP URL specified in the certificate AIA.

Example:

```java
checker.setOcspResponder(
        URI.create("https://ocsp.example.test"));
```

This is a configuration snippet with an illustrative URI. This URL does not itself create trust. The client must still verify the OCSP response and signer authority.

### 7.2. Responder Certificate

In some deployments, the responder signs responses using a CA-authorized certificate. You can specify the responder certificate:

```java
checker.setOcspResponderCert(authorizedResponderCertificate);
```

This is a configuration snippet; `authorizedResponderCertificate` must be a valid responder certificate per CA policy. Never grab an arbitrary certificate off the network and plug it in as a trust anchor.

### 7.3. OCSP Request Extensions

`setOcspExtensions(List<Extension>)` allows adding extensions to the request. One key example is the nonce extension. A nonce binds a request to a response to reduce replay of stale responses in certain models.

Nonces carry trade-offs:
- Increases ability to detect replayed responses.
- Can reduce effectiveness of caching/pre-produced responses.
- Requires responder support and proper extension handling.
- Avoid simultaneously supplying a custom nonce and enabling provider auto-nonce generation if configurations conflict.

Never build ASN.1 extensions from arbitrary strings. Use proper OIDs, DER encoding, and configuration matching RFC 6960 and the active provider.

### 7.4. Providing Pre-Fetched OCSP Responses

`setOcspResponses(Map<X509Certificate, byte[]>)` takes a map from certificates to DER-encoded OCSP responses:

```java
Map<X509Certificate, byte[]> responses =
        Collections.singletonMap(certificate, derResponse);

checker.setOcspResponses(responses);
```

This is an in-method snippet. `derResponse` must be a valid DER OCSP response for that specific certificate. Supplying raw bytes does not skip signature verification, responder authorization, freshness, or remaining PKIX checks.

This API is useful when the application manages its own response cache or has a TLS layer that collected responses earlier. Never pass arbitrary bytes or unverified responses.

## 8. CRL and `CertStore` in Java

`CertStore` is an abstraction allowing the PKIX implementation to locate certificates and CRLs. `PKIXParameters.addCertStore` adds a store to the data sources consulted by the validator/builder.

A `CollectionCertStore` can hold CRLs downloaded or read from files by the application. Example reading an appropriate DER/PEM CRL using `CertificateFactory`:

```java
CertificateFactory factory =
        CertificateFactory.getInstance("X.509");

X509CRL crl;
try (InputStream input =
        Files.newInputStream(Path.of("issuer.crl"))) {
    crl = (X509CRL) factory.generateCRL(input);
}

CertStore store = CertStore.getInstance(
        "Collection",
        new CollectionCertStoreParameters(
                Collections.singleton(crl)));

parameters.addCertStore(store);
```

This is an integration snippet requiring imports for `java.io.InputStream`, `java.nio.file.Files`, `java.nio.file.Path`, and `java.security.cert` classes. `parameters` is a `PKIXParameters` or `PKIXBuilderParameters` already initialized with trust anchors.

### 8.1. The CRL Must Match the Certificate Under Check

Merely reading a CRL file does not mean that CRL suffices to validate every certificate. The provider must determine that the CRL:
- Is signed by the issuer or a legitimately authorized CRL issuer.
- Has an issuer/authority matching the certificate.
- Covers the right distribution point and revocation reasons.
- Is valid per `thisUpdate`/`nextUpdate` and the validation timestamp.
- Contains no unhandled critical extensions.
- Uses signatures and algorithms permitted by policy/provider.

Never write ad-hoc logic saying "if the serial isn't in the file, the certificate is good." If the CRL has the wrong issuer, is stale, covers a different scope, or lacks full reason coverage, absence of a serial proves nothing.

### 8.2. CRL Distribution Points

Certificates may contain a `CRLDistributionPoints` extension specifying a URI or CRL location. In the Oracle SUN provider, fetching CRLs from this extension is controlled via the `com.sun.security.enableCRLDP` system property; Oracle JDK 26 documentation notes this mechanism is disabled by default for compatibility.

When used:

```bash
java -Dcom.sun.security.enableCRLDP=true MyCertificateValidationApp
```

This is a provider-specific setting, not a portable API across all providers. Check networking, proxies, URI allowlists, firewalls, and timeouts. CRL sources can be supplemented or replaced with an application-managed `CertStore`.

### 8.3. Delta CRLs and Provider Support

RFC 5280 describes delta CRLs and related extensions. However, do not assume every PKIX provider supports every CRL extension. Oracle JDK 26 documentation on the SUN CertPath implementation notes support limitations for `freshestCRL` and delta CRL extensions. If a system relies on delta CRLs, verify the actual provider/version or use a PKI solution with explicitly documented support.

## 9. Configuring and Executing Real Validation

A real application needs:
- Explicitly managed trust anchors.
- A built `CertPath` or a builder with target constraints.
- Intermediate/target certificates in proper order.
- Accessible OCSP/CRL sources per policy.
- Appropriate timeouts and proxies.
- Revocation checker configured before adding to parameters.

### 9.1. Validating an Existing `CertPath`

`CertPathValidator` validates an already-constructed path. Integration structure:

```java
CertPathValidator validator =
        CertPathValidator.getInstance("PKIX");

PKIXRevocationChecker checker =
        (PKIXRevocationChecker) validator.getRevocationChecker();

checker.setOptions(EnumSet.of(
        PKIXRevocationChecker.Option.PREFER_CRLS));

PKIXParameters parameters = new PKIXParameters(trustAnchors);
parameters.addCertPathChecker(checker);
parameters.setRevocationEnabled(false);

try {
    PKIXCertPathValidatorResult result =
            (PKIXCertPathValidatorResult)
                    validator.validate(certPath, parameters);

    System.out.println("PKIX validation: PASS");
    System.out.println("Validated public key algorithm: "
            + result.getPublicKey().getAlgorithm());
} catch (CertPathValidatorException ex) {
    System.out.println("PKIX validation: FAIL");
    System.out.println("Certificate index: " + ex.getIndex());
    System.out.println("Reason: " + ex.getReason());
    throw ex;
}
```

This is an application integration snippet assuming `trustAnchors` and `certPath` are already loaded. It shows where to wire the checker into the workflow; actual outcomes depend on certificates, CRLs/OCSP, provider, and networking.

### 9.2. Building and Validating a `CertPath`

When the application lacks a full path, `CertPathBuilder` can discover a path from target constraints, trust anchors, and `CertStore` instances:

```java
CertPathBuilder builder =
        CertPathBuilder.getInstance("PKIX");

PKIXRevocationChecker checker =
        (PKIXRevocationChecker) builder.getRevocationChecker();

checker.setOptions(EnumSet.of(
        PKIXRevocationChecker.Option.PREFER_CRLS));

PKIXBuilderParameters parameters =
        new PKIXBuilderParameters(trustAnchors, targetSelector);

parameters.addCertPathChecker(checker);
parameters.setRevocationEnabled(false);

PKIXCertPathBuilderResult result =
        (PKIXCertPathBuilderResult)
                builder.build(parameters);
```

This is an integration snippet assuming `trustAnchors` and `targetSelector` are declared. `PKIXBuilderParameters` inherits settings from `PKIXParameters`, including revocation and `CertStore`.

The builder can try different candidate paths when one candidate fails validation. The provider dictates build/backtracking algorithm details; consult provider docs if the application depends on specific path-building behavior.

### 9.3. Catching and Analyzing `CertPathValidatorException`

A validation failure can arise from:
- Invalid certificate signature.
- Expired or not-yet-valid certificate.
- Unable to chain path to a trust anchor.
- Revocation status is `revoked` or undeterminable per policy.
- Invalid or stale CRL/OCSP response.
- Algorithm/key size blocked by security policy.
- Unhandled critical extension.

Use `CertPathValidatorException.getIndex()` and `getReason()` to inspect the failing certificate position and API reason. Combine causes and provider debug output to distinguish path failures, network failures, and revocation failures. Never catch all exceptions and return "certificate valid."

## 10. Default OCSP/CRL in Oracle JDK: Operational Properties

The following properties are **provider-specific** settings. They are not a universal API guaranteed across all JDK vendors.

| Property | Type | Effect |
| --- | --- | --- |
| `ocsp.enable` | Security property | Enables OCSP in the SUN provider's default revocation mechanism; default `false` |
| `ocsp.responderURL` | Security property | Specifies default OCSP responder when overriding URL from AIA |
| `com.sun.security.enableCRLDP` | System property | Allows SUN provider to use CRL Distribution Points in certificates to find CRLs |
| `com.sun.security.ocsp.timeout` | System property | OCSP connect timeout |
| `com.sun.security.ocsp.readtimeout` | System property | OCSP response read timeout |
| `com.sun.security.crl.timeout` | System property | CRL connect timeout |
| `com.sun.security.crl.readtimeout` | System property | CRL read timeout |
| `com.sun.security.cert.timeout` | System property | Connect timeout when fetching certificates via AIA |
| `com.sun.security.cert.readtimeout` | System property | Read timeout for certificates fetched via AIA |
| `jdk.certpath.disabledAlgorithms` | Security property | Restricts weak algorithms/key sizes during `CertPath` validation in providers supporting this property |

Oracle JDK 26 documentation describes a 15-second default timeout for corresponding CRL and OCSP connect/read timeouts; `0` means infinite timeout. Never set infinite timeouts casually because validation can hang when an endpoint stops responding.

Security properties are normally configured in `java.security` or via `Security.setProperty` at an appropriate initialization point. System properties are passed at JVM launch, for example:

```bash
java -Dcom.sun.security.enableCRLDP=true \
     -Dcom.sun.security.ocsp.timeout=5 \
     -Dcom.sun.security.ocsp.readtimeout=5 \
     MyCertificateValidationApp
```

This is a configuration example for the Oracle/SUN provider; verify property names, units, and support on the target runtime. Never blindly copy provider-specific settings to another JDK vendor without checking documentation.

## 11. `SOFT_FAIL` and Fail-Open / Fail-Closed Decisions

Revocation checking depends on external systems: OCSP responders, HTTP/LDAP repositories, CRL issuers, DNS, proxies, and networks. A certificate may be unrevoked yet the client cannot fetch status data.

Two common policies:

- **Fail-closed / hard-fail:** if status cannot be verified per requirements, reject the certificate. Higher security when accepting an invalid certificate carries high consequences; in return, service availability depends on the status system.
- **Soft-fail / bounded fail-open:** accept certain undetermined-status cases caused by specified availability errors. Higher service availability, yet risks continuing to use a certificate whose fresh revocation status is unknown.

`SOFT_FAIL` covers only the conditions documented by the Java API. It is not a way to bypass arbitrary certificate errors. If enabled, you must:
1. Record suppressed exceptions via appropriate diagnostics, such as the checker's `getSoftFailExceptions()`.
2. Monitor network/OCSP/CRL failure rates and response latencies.
3. Alert when status retrieval fails continuously.
4. Set distinct policies based on operation sensitivity.
5. Verify that a `revoked` response is still rejected.

Never use `SOFT_FAIL` to hide trust store misconfigurations, CRL signing errors, expired responses, wrong issuers, or disallowed algorithms.

## 12. OCSP Status, Freshness, and Response Verification

### 12.1. `Good` Does Not Mean Every Certificate Condition Is Valid

OCSP `good` answers only the revocation status question within the response's scope. It does not replace:
- Certificate signature verification.
- Validity period checks.
- Certificate chain and trust anchor verification.
- Hostname/subject identity checks.
- Key usage/EKU/policy checks.
- Algorithm constraint checks.

RFC 6960 states explicitly that `good` indicates at a minimum that no certificate with the queried serial is revoked within the status inquiry scope; it does not necessarily prove the certificate was ever issued.

### 12.2. `Revoked` and `Unknown`

- `revoked`: must be treated as revoked and the certificate rejected per policy.
- `unknown`: the responder cannot determine status. The client can try CRLs or another source if policy permits. Never automatically turn `unknown` into `good`.
- OCSP protocol errors such as `tryLater` or `internalError`: indicate service errors; these can interact with `SOFT_FAIL` per Java options, subject to fallback and explicit policy.

### 12.3. Freshness and Replay

Stale OCSP responses may not reflect a recent revocation. Therefore check:
- `thisUpdate` is reasonable relative to validation time.
- `nextUpdate`, if present, has not passed.
- `producedAt` is reasonable and policy-compliant.
- Response signature, signer, and responder authorization are valid.
- Nonce if policy uses request-response binding.

Nonces help bind requests and responses to curb replay in supporting deployments. However, pre-produced/cached responses may be incompatible with nonces depending on responder design. Nonce usage, cache lifetimes, and freshness must be tested against real CAs/responders.

## 13. OCSP Stapling and TLS/JSSE

OCSP stapling allows a TLS server to include a pre-fetched OCSP response during the handshake. This can:
- Reduce direct client requests to the OCSP responder.
- Reduce client latency.
- Reduce responder visibility into which certificates individual clients are checking.
- Shift response-fetching overhead to the server.

The client must still verify the response and its freshness. Stapling does not automatically make a certificate valid; stale or invalidly signed stapled responses must be rejected.

**API distinction:** `PKIXRevocationChecker.setOcspResponder` only configures the responder URL for the checker. It does not enable full TLS stapling or configure every `SSLContext`/`TrustManager` in an application. If using JSSE, configure trust managers/SSL parameters per the JDK's JSSE guide and test actual handshakes.

Beyond revocation, HTTPS clients must perform endpoint identification (hostname verification) per policy. Revocation checking does not replace hostname verification.

## 14. Performance, Caching, and Availability

Revocation checking can add network round-trips to certificate validation. Impact depends on chain length, caching, concurrency, responder latency, and how the provider fetches CRLs.

Operational guidelines:
- Cache CRLs/OCSP responses keyed by issuer, certificate ID, and validity window; never use cached entries past `nextUpdate`.
- Synchronize machine clocks; clock drift can make valid responses or CRLs appear stale or not-yet-valid.
- Configure finite connect and read timeouts.
- Verify proxies, DNS, firewalls, and egress policies toward AIA/CRL DP URLs.
- Do not fetch arbitrary URLs from certificates without proper network/egress controls.
- Monitor responder failures, HTTP statuses, timeouts, cache hits, response age, and soft-fails.
- For high-load systems, consider OCSP stapling, centralized CRL caching, or properly operated internal status sources.

CRL caches are typically reusable across many certificates sharing the same issuer/scope; OCSP caches typically bind to certificate ID and response validity interval. Improper caching can prolong acceptance of stale status after a certificate is revoked.

### 14.1. Never Set Infinite Timeouts

Oracle JDK 26 documents `0` as infinite for CRL/OCSP timeouts. In server applications, infinite timeouts can pin threads, connections, or requests indefinitely. Set finite deadlines aligned with SLAs and security policy; never automatically convert timeouts into `"good"` unless policy explicitly permits soft-fail.

### 14.2. Not Every Provider Supports Every Extension

PKIX is a standard, yet providers can differ in:
- Supported certificate/CRL extensions.
- How CRLs are retrieved from distribution points.
- Delta CRL support.
- Caching, network timeouts, and responder fallback.
- Debug output and custom properties.

Provider documentation is part of deployment design. Test on the exact JDK vendor/version deployed, not only on a developer workstation.

## 15. Debugging and Troubleshooting

With the Oracle/SUN provider, CertPath tracing can be enabled via:

```bash
java -Djava.security.debug=certpath MyCertificateValidationApp
```

This trace can reveal details of path building/validation. Do not leave verbose debugging permanently enabled in production if log volume or certificate details pose operational concerns.

When catching `CertPathValidatorException`:
- Read `getIndex()` to see which certificate in the path failed.
- Read `getReason()` and `getCause()`.
- Distinguish signature/path errors, expired certificates, revocation status, and network/`CertStore` errors.
- Check whether the chain includes intermediates matching the issuer.
- Check whether OCSP responder/CRL endpoints are reachable.
- Check whether the response/CRL matches the issuer, timestamps, and freshness.
- Check system clock and timeouts/proxies.

Never catch exceptions and return `true` or ignore all `CertPathValidatorException` failures. Classify errors by reason and approved policy.

## 16. Common Pitfalls

1. **Checking only signatures and expiration dates:** certificates can still be revoked before expiration.
2. **Thinking OCSP and CRL are two types of certificates:** they are two revocation status distribution mechanisms.
3. **Thinking `ocsp.enable` defaults to `true`:** in Oracle JDK 26, this security property defaults to `false` for the SUN provider's default mechanism.
4. **Thinking `PKIXParameters` disables revocation by default:** the flag defaults to `true`.
5. **Confusing provider defaults with an explicit checker:** SUN provider defaults and `PKIXRevocationChecker` defaults are two different layers.
6. **Calling `setRevocationEnabled(false)` without attaching another checker:** unintentionally disables revocation checking.
7. **Thinking `setRevocationEnabled(false)` disables an attached explicit checker:** the explicit checker still runs per API contract.
8. **Attaching the checker and then modifying options:** the checker is cloned on add; mutating the original object does not update the copy inside `parameters`.
9. **Sharing one checker across threads:** checker methods are not guaranteed thread-safe.
10. **Using `ONLY_END_ENTITY` without evaluating intermediate CAs:** skips intermediate revocation status.
11. **Enabling `SOFT_FAIL` for every application:** increases risk when responders are unavailable.
12. **Thinking `SOFT_FAIL` accepts revoked certificates:** the option applies only to certain retrieval failures.
13. **Treating OCSP `unknown` as `good`:** `unknown` means the responder does not know the status.
14. **Treating OCSP `good` as proof the certificate was definitely issued:** RFC 6960 makes no such guarantee.
15. **Ignoring `thisUpdate`/`nextUpdate`:** stale responses may miss recent revocations.
16. **Skipping responder signature/authorization verification:** unverified responses are not evidence.
17. **Downloading a CRL manually and searching only for serial:** skips issuer, signature, scope, reason coverage, and freshness checks.
18. **Using a CRL with the wrong issuer or distribution point:** yields false conclusions about certificate status.
19. **Assuming every CRL covers all revocation reasons:** CRLs can be scoped to specific reasons.
20. **Assuming every provider supports delta CRLs:** extension/provider support must be verified.
21. **Omitting a CRL from `CertStore` when offline/local sources are needed:** the provider may not find the data.
22. **Confusing `CertStore` with `TrustStore`:** `CertStore` supplies certificates/CRLs for building/validating; trust anchors define trusted CAs.
23. **Believing `setOcspResponder` is mandatory:** if AIA already contains a proper URL, the provider can extract it from the certificate.
24. **Thinking `setOcspResponder` automatically enables TLS stapling:** it configures the checker's responder, not full TLS behavior.
25. **Treating an OCSP URL as a trust anchor:** the URL specifies where to query, not proof that the responder is authorized.
26. **Not setting finite timeouts:** network failures can stall requests too long.
27. **Setting timeout `0` without knowing it means infinite:** can hold threads indefinitely.
28. **Caching responses past `nextUpdate`:** risks using stale status.
29. **Ignoring system clocks:** clock skew can make valid responses/CRLs appear stale or not-yet-valid.
30. **Treating a config demo with a random trust anchor as real path proof:** configuring a checker does not validate a certificate.
31. **Thinking PKIX revocation checking verifies hostnames:** hostname verification is a separate TLS step.
32. **Thinking `CertPathValidator` finds all intermediate certificates automatically:** the validator checks an existing path; the builder finds paths.
33. **Ignoring `CertPathValidatorException`:** turns invalid paths into trusted ones.
34. **Failing to test on production provider/version:** network behavior and extension support may differ from dev runtimes.
35. **Treating RFC 2560 as the current protocol spec:** RFC 6960 replaced RFC 2560.
36. **Treating OCSP error responses as `good`:** `internalError`/`tryLater`/`unauthorized` are protocol errors, not confirmations of non-revocation.
37. **Enabling soft-fail without monitoring:** the system can silently run for long periods without revocation evidence.
38. **Testing only an unrevoked certificate:** must also test revoked, unknown, stale responses, and network outages.
39. **Skipping CRL signature or delegated CRL issuer verification:** risks trusting unauthorized data.
40. **Confusing revocation with expiration:** an expired certificate and a revoked certificate are two independent states.

## 17. Deployment Checklist

- [ ] Do trust anchors have clear provenance and lifecycle management?
- [ ] Is `CertPath` ordered target → intermediate, with no trust anchor inside the path?
- [ ] Using `CertPathValidator` for existing paths or `CertPathBuilder` when path discovery is needed?
- [ ] Is revocation explicitly enabled in policy?
- [ ] Is the application using provider defaults or an explicit `PKIXRevocationChecker`?
- [ ] If attaching a checker, are options configured before adding to `parameters`?
- [ ] Is it understood that the checker is cloned when added?
- [ ] Is OCSP priority vs CRL priority explicitly chosen?
- [ ] Is fallback enable/disable behavior understood?
- [ ] Is `ONLY_END_ENTITY` restricted strictly to cases allowed by policy?
- [ ] Was fail-closed vs soft-fail decided based on risk?
- [ ] If `SOFT_FAIL` is used, are monitoring and alerting configured?
- [ ] Is the OCSP responder taken from AIA or a controlled override URL?
- [ ] Are response signers / authorized responders verified?
- [ ] Is OCSP response freshness checked?
- [ ] Is `unknown` status handled distinctly from `good`?
- [ ] Are CRL issuer, signature, distribution point, scope, and freshness valid?
- [ ] Do CRL/OCSP retrievals have explicit timeouts, proxies, and network egress rules?
- [ ] Does `CertStore` hold appropriate CRL/certificate sources if operating offline?
- [ ] Does the provider/version support the PKI extensions the deployment relies on?
- [ ] Are revoked, unknown, stale, malformed, network outage, and fallback cases tested?
- [ ] Is TLS hostname verification performed separately?
- [ ] Do logs/debug outputs give adequate diagnostics without exposing unnecessary data?
- [ ] Are JDK security properties / algorithm constraints kept at a secure baseline?

## 18. Test Scenarios to Cover

| Scenario | Expected Verified Outcome |
| --- | --- |
| Valid certificate, OCSP `good` | Path accepted if all other PKIX checks pass |
| Certificate revoked via OCSP | Path rejected |
| OCSP `unknown`, matching CRL available | Provider/policy executes fallback properly |
| OCSP responder timeout, CRL reachable | CRL fallback works if enabled |
| Both OCSP and CRL timeout, `SOFT_FAIL` off | Revocation check fails per hard-fail policy |
| Both OCSP and CRL timeout, `SOFT_FAIL` on | Soft-fails only under API-permitted conditions; exception recorded |
| `NO_FALLBACK` on, preferred source fails | Does not switch to remaining source |
| `PREFER_CRLS` on | CRL tried first per provider |
| `ONLY_END_ENTITY` on | Intermediates not checked by checker |
| CRL past `nextUpdate` | Stale CRL not treated as current status |
| CRL wrong issuer or invalid signature | Validation fails |
| OCSP response invalid signature | Validation fails |
| Stale OCSP response | Stale response rejected |
| Intermediate CA revoked | Path fails if policy checks intermediates |
| Trust anchor changed | Update trust store / trust policy |
| OCSP endpoint unreachable via proxy | Timeout/soft-fail/fallback follows policy |
| Prolonged network outage | Metrics/alerts fire, never silently ignored |
| Wrong TLS hostname yet unrevoked certificate | Hostname check still rejects |
| Cached OCSP response | Never used past freshness interval |
| JDK/provider upgrade | Revocation regression tests on new runtime |

## 19. Java 17+: Checker Configuration Verification Suite

This program verifies configuration invariants without connecting to OCSP or fetching CRLs. It does not validate a certificate path; real path tests require test-environment certificate/CRL/OCSP fixtures.

Create **`RevocationCheckerConfigChecks.java`**:

```java
import java.net.URI;
import java.security.KeyPairGenerator;
import java.security.cert.CertPathValidator;
import java.security.cert.PKIXParameters;
import java.security.cert.PKIXRevocationChecker;
import java.security.cert.TrustAnchor;
import java.util.Collections;
import java.util.EnumSet;
import javax.security.auth.x500.X500Principal;

public class RevocationCheckerConfigChecks {
    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) throws Exception {
        CertPathValidator validator =
                CertPathValidator.getInstance("PKIX");

        PKIXRevocationChecker checker =
                (PKIXRevocationChecker)
                        validator.getRevocationChecker();

        check(checker.getOptions().isEmpty(),
                "initial options should be empty");

        checker.setOptions(EnumSet.of(
                PKIXRevocationChecker.Option.PREFER_CRLS,
                PKIXRevocationChecker.Option.NO_FALLBACK));

        check(checker.getOptions().contains(
                PKIXRevocationChecker.Option.PREFER_CRLS),
                "prefer CRLs");
        check(checker.getOptions().contains(
                PKIXRevocationChecker.Option.NO_FALLBACK),
                "disable fallback");

        URI responder = URI.create(
                "https://ocsp.example.test");
        checker.setOcspResponder(responder);

        check(responder.equals(checker.getOcspResponder()),
                "responder URI");
        System.out.println("Checker options and URI: PASS");

        KeyPairGenerator generator =
                KeyPairGenerator.getInstance("RSA");
        generator.initialize(2048);
        var pair = generator.generateKeyPair();

        TrustAnchor anchor = new TrustAnchor(
                new X500Principal("CN=Test Root"),
                pair.getPublic(),
                null);

        PKIXParameters parameters =
                new PKIXParameters(
                        Collections.singleton(anchor));

        check(parameters.isRevocationEnabled(),
                "PKIX default revocation flag");

        parameters.addCertPathChecker(checker);
        parameters.setRevocationEnabled(false);

        PKIXRevocationChecker installed =
                (PKIXRevocationChecker)
                        parameters.getCertPathCheckers().get(0);

        check(!parameters.isRevocationEnabled(),
                "default provider mechanism disabled");
        check(installed.getOptions().contains(
                PKIXRevocationChecker.Option.PREFER_CRLS),
                "checker cloned with options");
        check(installed.getOptions().contains(
                PKIXRevocationChecker.Option.NO_FALLBACK),
                "checker cloned with fallback option");

        System.out.println("PKIXParameters wiring: PASS");
        System.out.println("Custom checker retained: PASS");
        System.out.println("All checks: PASS");
    }
}
```

Run:

```bash
javac --release 17 RevocationCheckerConfigChecks.java
java RevocationCheckerConfigChecks
```

**Stdout:**

```text
Checker options and URI: PASS
PKIXParameters wiring: PASS
Custom checker retained: PASS
All checks: PASS
```

The test confirms a checker can be obtained from the PKIX provider, options/URI can be configured, and the checker is retained in `parameters` after cloning. It **does not** verify a live responder is reachable or real CRL/OCSP responses are valid.

## 20. Review Questions

1. Why are a valid certificate signature and unexpired validity window insufficient for trust?
2. What data does a CRL contain and how is it verified?
3. What statuses can OCSP return?
4. Why does `unknown` not mean `good`?
5. Under RFC 6960, does `good` prove a certificate was ever issued?
6. How does `CertPathValidator` differ from `CertPathBuilder`?
7. Does a trust anchor belong inside `CertPath` per X.509 convention?
8. Since which Java version has `PKIXRevocationChecker` existed?
9. Which API retrieves the checker from `CertPathValidator`?
10. What does `PREFER_CRLS` change?
11. What does `NO_FALLBACK` do?
12. Which certificates does `ONLY_END_ENTITY` skip?
13. Which error categories does `SOFT_FAIL` permit skipping per API?
14. Does `SOFT_FAIL` accept a `revoked` certificate?
15. Why can `revocationEnabled=false` be set once an explicit checker is attached?
16. Why must the checker be configured before calling `addCertPathChecker`?
17. Which URL sources does `setOcspResponder` override?
18. In what format does `setOcspResponses` accept response data?
19. Can `CertStore` hold CRLs?
20. Why is searching only for a serial number in a CRL file insufficient?
21. Is `ocsp.enable` a system property or a security property?
22. In Oracle JDK 26, what is the default value of `ocsp.enable`?
23. Does `PKIXParameters` enable or disable revocation by default?
24. Why must `thisUpdate` and `nextUpdate` be checked?
25. Does OCSP stapling skip response verification by the client?
26. Does revocation checking replace hostname verification?
27. When should fail-closed be chosen?
28. If using `SOFT_FAIL`, which metrics should be monitored?

**Suggested answers:** (1) The CA can revoke before expiration. (2) Signed list of serials/reasons/times; must verify issuer, signature, scope, and freshness. (3) `good`, `revoked`, `unknown`. (4) The responder could not determine status. (5) No. (6) Validator checks an existing path; builder discovers a path. (7) No. (8) Java 8. (9) `getRevocationChecker()`. (10) Prefers CRLs. (11) Disables fallback between OCSP and CRL. (12) Intermediate CAs. (13) Certain network errors and OCSP `internalError`/`tryLater`. (14) No. (15) The explicit checker still runs; the flag disables the provider's default mechanism. (16) Parameters clone the checker on add. (17) `ocsp.responderURL` and the URL in AIA. (18) DER-encoded OCSP response. (19) Yes. (20) Must verify issuer, signature, scope, reason coverage, and freshness. (21) Security property. (22) `false`. (23) Enabled. (24) To avoid stale responses/CRLs. (25) No. (26) No. (27) Whenever undetermined status must cause certificate rejection. (28) Timeouts, response age, soft-fail exceptions, CRL/OCSP errors, and fallback frequency.

**Conclusion:** `PKIXRevocationChecker` gives applications control over PKIX revocation via OCSP or CRL. Understanding the difference between an explicit checker and provider defaults, fallback choices, checked certificate scope, and `SOFT_FAIL` limits is essential for correct configuration. Use real trust anchors and `CertPath`s, verify OCSP/CRL signatures and freshness, set finite timeouts, test both revoked states and network errors, and keep revocation separate from hostname verification. These APIs have existed since Java 8 and remain current; when deploying, always verify real JDK/provider behavior.

## Current Official References

- `PKIXRevocationChecker` — Java SE 26 API: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/cert/PKIXRevocationChecker.html
- `PKIXRevocationChecker.Option` — Java SE 26 API, `PREFER_CRLS`/`NO_FALLBACK`/`ONLY_END_ENTITY`/`SOFT_FAIL`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/cert/PKIXRevocationChecker.Option.html
- `PKIXParameters` — Java SE 26 API, `revocationEnabled`, `CertStore`, and checker cloning: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/cert/PKIXParameters.html
- `CertPathValidator` — Java SE 26 API: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/cert/CertPathValidator.html
- `CertPathBuilder` — Java SE 26 API: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/cert/CertPathBuilder.html
- Oracle `Java PKI Programmer's Guide` — CertPath, CRL, OCSP, provider behavior and configuration: https://docs.oracle.com/en/java/javase/26/security/java-pki-programmers-guide.html
- **RFC 6960** — X.509 Online Certificate Status Protocol (OCSP), obsoleting RFC 2560: https://www.rfc-editor.org/rfc/rfc6960
- **RFC 5280** — Internet X.509 PKI Certificate and Certificate Revocation List (CRL) Profile: https://www.rfc-editor.org/rfc/rfc5280
