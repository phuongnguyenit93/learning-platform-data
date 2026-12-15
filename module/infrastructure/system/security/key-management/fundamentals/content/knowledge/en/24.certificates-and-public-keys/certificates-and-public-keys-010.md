# CRL: Certificate Revocation List and How to Check Revoked Certificates

An API gateway receives a TLS certificate from an internal service. The certificate has a valid CA signature, matching hostname, and is still within its validity period. However, the corresponding private key was exposed in an old backup. The CA recorded the certificate revocation, yet some clients are still caching yesterday's revocation list. If only certificate signatures and validity are checked, those clients could continue accepting an identity that is no longer trustworthy.

**Certificate Revocation List (CRL)** is a PKI mechanism used to publish a list of revoked certificates. A CA or an authorized CRL issuer signs this list; relying parties download the CRL, verify its signature/scope/timestamps, and check the serial number of the certificate being authenticated. If the certificate appears in an applicable CRL, the validator rejects it according to policy.

A CRL is not just a simple list of serials. It contains **issuer, thisUpdate, nextUpdate, CRL number, authority key identifier, issuing distribution point, reason codes, and a digital signature**. A CRL is meaningful only when it has the right issuer, right scope, is fresh, has a valid signature, and is processed according to PKIX rules. With delta or indirect CRLs, the validator must also properly merge the base CRL and understand the issuer of each entry.

Within the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, this lesson connects certificates/public keys to key lifecycles, digital signatures, KMS/HSM, access control, and auditing. The goal is to understand how CAs publish revocation status and how applications decide whether to keep trusting a certificate, particularly when **private keys are compromised, certificates expire, CAs are revoked, or status-checking systems fail**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the role of **CRLs** in PKI/X.509 and distinguish CRLs from certificates, OCSP, trust stores, and certificate transparency.
2. Read key fields in a CRL: **issuer, thisUpdate, nextUpdate, revokedCertificates, CRL number, and signature**.
3. Explain why a serial number must be matched alongside **issuer** and CRL scope.
4. Distinguish **base/full CRL, delta CRL, indirect CRL, and partitioned CRL**.
5. Verify CRL signature, CRL issuer, KeyUsage cRLSign, Authority Key Identifier, and freshness.
6. Understand **CRL Distribution Points (CDP)**, Freshest CRL, reason codes, and invalidityDate.
7. Distinguish **revocationDate, invalidityDate, and removeFromCRL**.
8. Assess latency caused by publication cadence, caching, stale CRLs, and client behavior.
9. Configure CRL checking in Java 17 using **PKIXRevocationChecker and CertStore**, understanding boundaries with hostname and business authorization.
10. Design CA revoke/publish runbooks, positive/negative testing, monitoring, and audit evidence.

## 2. Where Does CRL Sit in PKI?

### 2.1. Certificates and CRLs Answer Different Questions

An **X.509 certificate** is signed by a CA, binding a public key to an identity, validity, and usage constraints. A **CRL** is signed by an issuer/CRL issuer, publishing certificates revoked within a specific scope.

| Object | Contents | Purpose |
|---|---|---|
| **Certificate** | Subject/SAN, public key, issuer, serial, validity, KeyUsage/EKU, CA signature | Attests public key binding to identity per CA |
| **CRL** | Issuer, update timestamps, revoked serials, reasons, and CRL signature | Publishes certificates no longer trusted |
| **Trust store** | Trust anchors and potentially trust policies | Defines which CAs/paths are trusted |
| **OCSP response** | Status for a specific certificate | Online status query |
| **Certificate Transparency log** | Public evidence of issuance within applicable scope | Detects mis-issuance; not a revocation list |

A certificate can:

- Have a valid CA signature.
- Have a matching hostname/SAN.
- Not be expired.
- Yet still **have been revoked**.

Therefore, a certificate's signature and validity period are insufficient to conclude the certificate is permitted for use.

### 2.2. CRL in the Trust Chain

~~~mermaid
flowchart TD
    R["Root CA / Trust anchor"] --> I["Intermediate CA"]
    I --> L["Leaf certificate"]
    I --> CRL["CRL signed by issuer or CRL issuer"]
    L --> V["Relying party / PKIX validator"]
    CRL --> V
    R --> V
    I --> V
    V --> D{"Path, identity, validity, and revocation valid?"}
    D -->|"Yes"| A["Proceed with peer authentication"]
    D -->|"No"| X["Reject per policy"]
~~~

Relying parties need to know:

1. Which issuer does the certificate belong to?
2. Which CRL applies to this certificate?
3. Does the CRL have a valid signature and the right CRL issuer?
4. Is the CRL fresh and does it cover the certificate?
5. Does the serial appear in revoked entries?
6. Are critical extensions and scope supported by the validator?

CRL checking is part of **certificate path validation**. It does not replace trust anchors, hostname/SAN, KeyUsage/EKU, validity, or business authorization.

### 2.3. Why Are CRLs Important to Key Management?

When a leaf certificate's private key is exposed, an attacker may attempt to prove possession of that private key. The CA must revoke the certificate attached to the affected public key. CRLs inform relying parties that the serial is no longer accepted.

When an **Intermediate CA's** private key is compromised, revoking the Intermediate certificate can affect all paths beneath that CA. When a **Root CA** is compromised, the trust anchor usually must be distrusted/updated via trust stores; an ordinary CRL does not automatically remove a root from every client.

**A CRL only communicates status information.** It does not erase stolen private keys, automatically close TLS sessions, revoke KMS grants, or make plaintext stolen by an attacker disappear.

## 3. CRL Structure Under X.509

### 3.1. CertificateList and TBSCertList

An X.509 CRL has the high-level structure:

~~~text
CertificateList ::= SEQUENCE {
    tbsCertList          TBSCertList,
    signatureAlgorithm   AlgorithmIdentifier,
    signatureValue       BIT STRING
}

TBSCertList ::= SEQUENCE {
    version              Version OPTIONAL,
    signature             AlgorithmIdentifier,
    issuer                Name,
    thisUpdate            Time,
    nextUpdate            Time OPTIONAL,
    revokedCertificates   SEQUENCE OF revokedCertificate OPTIONAL,
    crlExtensions         Extensions OPTIONAL
}

revokedCertificate ::= SEQUENCE {
    userCertificate      CertificateSerialNumber,
    revocationDate       Time,
    crlEntryExtensions   Extensions OPTIONAL
}
~~~

This is a simplified ASN.1 diagram to understand the fields. Actual encoding uses DER/ASN.1 per the applicable X.509 profile and RFCs.

### 3.2. CRL-Level Fields

| Field | Meaning | How Validator Uses It |
|---|---|---|
| **version** | CRL version; CRL v2 supports extensions | Determines structure and processing rules |
| **signature** inside TBSCertList | Algorithm used to sign CRL contents | Must match outer signatureAlgorithm |
| **issuer** | Distinguished Name of CRL issuer | Binds CRL to trusted issuer |
| **thisUpdate** | Timestamp when current CRL was issued/updated | Assesses effective timestamp of status info |
| **nextUpdate** | Expected timestamp for next CRL, if present | Assesses CRL freshness/expiry |
| **revokedCertificates** | List of revoked certificate entries | Looks up issuer + serial within scope |
| **crlExtensions** | CRL number, AKI, IDP, delta indicator, etc. | Identifies version, signer, and scope |
| **signatureAlgorithm** | CRL signature algorithm | Checks algorithm and policy |
| **signatureValue** | Signature over TBSCertList | Verifies CRL was not modified and was signed by signer |

The CRL signature protects integrity and provenance of the signed contents, yet **does not by itself prove the signer is authorized**. The validator must also verify the CRL issuer, signer's certificate, KeyUsage, and related path/authorization.

### 3.3. Important Extensions

| Extension | Purpose |
|---|---|
| **CRL Number** | Monotonically increasing sequence number identifying newer CRL versions within an issuer/scope |
| **Authority Key Identifier (AKI)** | Assists in identifying the authority's public key/certificate that signed the CRL |
| **Issuing Distribution Point (IDP)** | Defines CRL scope, such as certificate types or distribution points |
| **Delta CRL Indicator** | Marks a CRL as delta and identifies the base CRL number to apply against |
| **Freshest CRL** | May point to where to retrieve delta CRLs for a certificate/CRL per profile |

CRL v2 extensions may carry critical or non-critical flags. If a validator encounters an **unsupported critical extension**, it must not arbitrarily ignore it; path validation must fail under applicable rules.

### 3.4. CRL Entry Extensions

Each entry typically contains:

- **userCertificate:** serial number of the revoked certificate.
- **revocationDate:** timestamp when the CA recorded the certificate as revoked.
- **reasonCode:** revocation reason, if supplied.
- **invalidityDate:** timestamp when the private key/certificate is known or suspected to have become invalid per evidence, which may be earlier than revocationDate.
- **certificateIssuer:** issuer of the certificate entry when using indirect CRLs.

Never interpret a serial number alone as a global ID. **A serial is only meaningful within an issuer's namespace**; the exact same serial number can appear in two different CAs.

## 4. CRL Distribution Points and Locating CRLs

### 4.1. CRL Distribution Points (CDP)

A certificate can include the **CRL Distribution Points** extension indicating where relying parties can fetch the applicable CRL. URIs may point to HTTP, LDAP, or schemes supported by the profile/infrastructure.

~~~text
Leaf certificate
    |
    +-- CRL Distribution Points extension
            |
            +-- https://pki.example.net/crl/intermediate-01.crl
            |
            +-- ldap://directory.example.net/cn=intermediate-01,...

Relying party:
    1. Read CDP from certificate
    2. Select matching distribution point
    3. Fetch CRL
    4. Verify issuer/signature/scope/freshness
    5. Check serial in CRL
~~~

The CDP address inside a certificate is **CA-signed metadata**, yet accessing the URI remains a network operation. Validators must guard against SSRF, unwanted URL schemes, dangerous redirects, DNS manipulation, oversized responses, and unbounded timeouts.

### 4.2. CDP Is Not AIA

Two commonly confused extensions:

| Extension | Typically Used For |
|---|---|
| **CRL Distribution Points (CDP)** | Locating CRLs |
| **Authority Information Access (AIA)** | Locating issuer certificates or OCSP responders, depending on access method |
| **Freshest CRL** | Locating delta CRLs when used by profile |

Do not treat an AIA OCSP URL as if it were a CRL URL. OCSP returns structured responses for a certificate; a CRL is a signed list.

### 4.3. A Certificate Can Have Multiple Distribution Points

A certificate can specify multiple distribution points or scopes. Validators must understand:

- Which distribution point covers the certificate.
- Which reason flags are covered.
- Which issuer/IDP applies.
- Whether multiple CRLs must be fetched to cover all reason categories.
- Which CRLs are complete/base and which are deltas.

**Do not grab the first downloaded CRL and assume it covers all cases.** A CRL may contain only one partition or a subset of reason codes.

### 4.4. CDP Does Not Guarantee CRLs Are Always Downloadable

A CRL endpoint may:

- Be temporarily unreachable.
- Return a stale CRL due to CDN/caching.
- Return malformed or tampered contents.
- Be slow due to a very large CRL.
- Be blocked by firewalls/proxies or offline clients.

Applications need **timeouts, bounded retries, caching, freshness policies, and fail-open/fail-closed decisions**. Never block a TLS handshake indefinitely fetching a CRL.

## 5. Validating a Legitimate CRL

### 5.1. Not Just Signature Verification

A validator should check according to scope/policy:

1. **Issuer binding:** CRL issuer matches the certificate's issuer or indirect CRL authorization.
2. **Signature:** CRL signature verifies with a trusted signer's public key.
3. **Signer authorization:** CRL signer's certificate has KeyUsage **cRLSign** when required by profile and has a valid path/delegation.
4. **Authority Key Identifier:** matches the authority key used.
5. **Scope:** Issuing Distribution Point, distribution point, certificate class, and reason flags cover the certificate.
6. **Freshness:** thisUpdate/nextUpdate align with clock and policy.
7. **CRL versioning:** CRL number/base/delta relationships are valid.
8. **Critical extensions:** validator understands required extensions.
9. **Entry semantics:** issuer+serial and entry extensions are processed properly.
10. **Algorithm policy:** signature and key sizes comply with policy.

### 5.2. KeyUsage cRLSign

A CA certificate may have KeyUsage allowing **keyCertSign** to sign certificates and **cRLSign** to sign CRLs. In some designs, CRLs may be signed by a **delegated CRL issuer** rather than the CA directly.

Do not assume every public key in a chain is permitted to sign CRLs. Verify the signer's certificate/authorization per PKI profile.

### 5.3. Issuer and Serial Must Go Together

~~~text
Certificate:
    issuer = CN=Intermediate-01, O=Example
    serial = 0x04A21F

CRL:
    issuer = CN=Intermediate-01, O=Example
    revoked entry = 0x04A21F

=> Entry may apply if CRL scope, signature, and freshness are valid.
~~~

If the same serial 0x04A21F appears in a certificate issued by Intermediate-02, the entry on Intermediate-01's CRL **does not automatically apply** to that certificate.

### 5.4. When Is Absence from a CRL Meaningful?

A CRL has no individual **good** entry per certificate. A validator typically infers a certificate is not listed in a valid, complete CRL covering that certificate at that time.

Absence can only be relied upon when:

- Exact issuer or indirect issuer mapping matches.
- Exact distribution point and scope match.
- The CRL is complete/base or has properly merged deltas.
- The CRL is fresh and signatures/extensions are valid.
- Reason coverage is sufficient per policy.

If a CRL is merely a partition that does not cover the certificate, **not seeing the serial does not mean the certificate is good**.

## 6. Types of CRLs

### 6.1. Complete/Base CRL

A **Complete CRL** (often called a full CRL in operations) publishes revoked entries within its scope at issuance time. A validator can use this CRL as a baseline state if:

- Issuer and distribution point match.
- Scope/IDP matches.
- Signature and freshness are valid.
- The CRL is not a delta requiring another base CRL.

Complete CRLs can become large when a CA issues many certificates or retains revocation entries long-term. Clients must re-download the full list per cadence and cache policy.

### 6.2. Delta CRL

A **Delta CRL** contains only changes since an eligible base CRL. It reduces file size and transfer volume when lists are large, yet validators must properly combine the base and delta.

~~~mermaid
flowchart TD
    B["Base CRL number 100"] --> M["Current revocation state"]
    D["Delta CRL base=100, number=104"] --> M
    M --> V["Effective CRL view"]
    V --> Q["Check issuer + serial + scope"]
~~~

Points that must be checked:

1. Delta CRL Indicator identifies the **base CRL number** to which the delta applies.
2. Base and delta must match on issuer and scope/IDP semantics.
3. CRL numbers and timestamps must be processed by versioning rules, never picking files simply because a filename looks newer.
4. Validator must retain the applicable base CRL and apply the delta properly.
5. If a delta lacks a matching base or cannot be validated, never treat the delta as a complete CRL.

A delta CRL can contain new entries or state updates, including **removeFromCRL** where applicable. Never merge deltas by text concatenation or simply taking a union of all serials.

### 6.3. Indirect CRL

In an **indirect CRL**, the CRL issuer may differ from the issuer of listed certificates. CRL entries may contain the **certificateIssuer** extension to identify the certificate entry's issuer.

This is useful when a designated CRL issuer manages revocation for multiple CAs/issuers. Validators must:

- Authenticate the CRL signer and authority to publish indirect CRLs.
- Handle certificateIssuer according to entry inheritance rules inside the CRL.
- Match certificate issuer + serial, not just serial.
- Check Issuing Distribution Point for indirect CRL indication per profile.

If certificateIssuer is ignored, a serial could be mistakenly attributed to the wrong issuer.

### 6.4. Partitioned CRL and Issuing Distribution Point

Large CAs can partition CRLs by:

- Certificate/issuer groups.
- Distribution point scope.
- Certificate type such as user, CA, or attribute certificates per profile.
- Covered subset of reason codes.

**Issuing Distribution Point (IDP)** helps identify the CRL's scope, including certain certificate types and reason flags. Clients must verify the CRL actually covers the certificate being checked.

~~~text
CRL-Partition-A: certificate class / reason subset A
CRL-Partition-B: certificate class / reason subset B
CRL-Partition-C: certificate class / reason subset C

Validator:
    select matching distribution point
    verify IDP and reason coverage
    do not infer absence from an inapplicable partition
~~~

### 6.5. Comparison Table

| CRL Type | Contents | Advantages | Risks/Conditions |
|---|---|---|---|
| **Complete/Base** | Snapshot of entries in scope | Easy to understand, standalone when valid full CRL | Can grow large and consume bandwidth |
| **Delta** | Changes since base | Reduces transfer and storage overhead | Must properly merge with matching base, issuer, scope, and CRL number |
| **Indirect** | CRL published by another issuer for entries of different issuers | Supports centralized/delegated governance | Requires certificateIssuer mapping and authorization |
| **Partitioned** | Only a subset of certificates/reasons | Scales better | Cannot treat one partition as complete status |

## 7. Reason Codes and Revocation Timestamps

### 7.1. Common Reason Codes

| Reason Code | High-Level Meaning | Handling Guidance |
|---|---|---|
| **unspecified** | No specific reason stated | Handle as revoked status |
| **keyCompromise** | Subject's private key was compromised | Generate new keypair, revoke certificate, investigate key exposure |
| **cACompromise** | CA key was compromised | Review entire issuance scope and trust hierarchy |
| **affiliationChanged** | Affiliation/organizational details changed | Update identity and certificate |
| **superseded** | Certificate was replaced | Check new certificate and consumers |
| **cessationOfOperation** | Subject's operations ceased | Deprovision workload/identity |
| **certificateHold** | Certificate temporarily held/suspended per policy | May support removeFromCRL handling where appropriate |
| **privilegeWithdrawn** | Subject's privileges were withdrawn | Synchronize IAM/authorization |
| **aACompromise** | Attribute authority was compromised | Assess attribute certificates/trust domain |

Reason codes provide context for relying parties and incident response. They **do not replace revoked status**; a certificate listed in a CRL must still be handled per policy even when the reason is unspecified.

### 7.2. revocationDate and invalidityDate

- **revocationDate** is the timestamp recorded in the revoked entry, usually reflecting when the certificate was revoked in the CRL.
- **invalidityDate** is an optional entry extension indicating the time at which the private key/certificate is known or suspected to have become invalid or untrustworthy; it can be earlier than revocationDate.

Example:

~~~text
Day 10: Security discovers the private key may have been stolen.
Day 03: Forensics finds evidence the key was copied.
Day 10: CA publishes CRL with revocationDate.
invalidityDate may reflect Day 03 if policy/evidence allows.
~~~

When evaluating historical digital signatures, do not look solely at revocationDate and conclude every signature prior to that date is trustworthy. Consider invalidity evidence, trusted timestamps, and validation policies at signing time.

### 7.3. removeFromCRL Is Not a General Undo Button

**removeFromCRL** is a special reason code in CRL entries, commonly used in delta CRL processing to indicate a certificate is removed from the CRL under appropriate semantics—for example, a certificate previously in **certificateHold** status whose hold was lifted.

Do not interpret removeFromCRL as:

- A way to permanently erase any revocation.
- A way to arbitrarily reverse keyCompromise or cACompromise.
- Proof a certificate is automatically trusted again without path/status validation.

Un-holding must be executed by the CA following proper procedures, and relying parties must process base/delta CRLs per standard. A certificate revoked due to private key compromise normally requires a **new keypair/certificate**; exposed material must not be reused.

### 7.4. Reason Flags and Scope

A CRL distribution point may indicate a subset of covered reason flags. If a CRL covers only a subset of reasons, failing to find a serial does not prove the certificate was not revoked for a reason outside that subset.

Validators must compute **coverage** from distribution points, IDP, and reason flags under X.509/PKIX rules. This is another reason not to write custom CRL validators using simple serial-parsing logic.

## 8. CRL Publication, Freshness, and Caching

### 8.1. CA Revocation Does Not Mean Immediate Client Awareness

A typical lifecycle:

~~~mermaid
sequenceDiagram
    participant S as Security / RA
    participant CA as Issuing CA
    participant P as CRL Publication
    participant C as Cache/CDN/Directory
    participant V as Relying Party
    S->>CA: Request revoke issuer + serial
    CA->>CA: Validate authority and update revocation database
    CA->>P: Generate and sign CRL
    P-->>C: Publish new CRL
    V->>C: Fetch CRL according to refresh policy
    C-->>V: CRL with thisUpdate/nextUpdate
    V->>V: Verify signature, scope, freshness, serial
    V-->>V: Reject certificate if listed
~~~

Distinct timeline milestones:

1. **T_detected:** compromise detected.
2. **T_CA_recorded:** CA records revocation.
3. **T_CRL_published:** new CRL is published.
4. **T_cache_updated:** CDN/proxy/cache receives new CRL.
5. **T_client_refreshed:** relying party downloads or refreshes CRL.
6. **T_effective_rejection:** client actually rejects the certificate.

Incident response must track **effective rejection**, not just status in the CA database.

### 8.2. thisUpdate and nextUpdate

- **thisUpdate:** timestamp when the current CRL was issued/reflects status.
- **nextUpdate:** expected timestamp for the next CRL edition.

Validators must enforce:

- Maximum CRL age per threat model.
- Permitted clock skew.
- Handling absent nextUpdate per profile/policy.
- Handling thisUpdate in the future.
- Detecting replayed CRLs or overly stale caches.

A valid signature does not make an old CRL fresh. A CRL signed yesterday may not reflect a certificate revoked this morning.

### 8.3. CRL Number and Rollback Protection

CRL Number helps distinguish CRL versions. Validators/CRL caches should prevent replacing a newer CRL with an older one within the same issuer/scope when policy and implementation allow detection.

Do not compare CRL numbers across different issuers as a global counter. Do not compare file modification times or filenames to determine which CRL is newer.

### 8.4. Caching and Refreshing

Caching reduces bandwidth and latency, especially for large CRLs. However, cache policies must:

- Respect thisUpdate/nextUpdate and max-age.
- Refresh before the CRL expires.
- Never serve stale CRLs indefinitely when endpoints fail.
- Distinguish fetch errors from revoked status.
- Enforce size limits and cache poisoning protections.
- Emit metrics for age, refresh failures, and CRL version.

### 8.5. Fail-Open and Fail-Closed

| Scenario | Fail-Closed | Controlled Fail-Open/Soft-Fail |
|---|---|---|
| CRL fresh and valid, serial not listed | May proceed if other checks pass | Same |
| CRL fresh and serial listed | **Reject** | **Must still reject** |
| CRL expired or stale | Reject if no other valid source | May temporarily allow per risk policy |
| CRL endpoint timeout | Reject or valid fallback | May temporarily allow with alerts/limits |
| Invalid CRL signature | Reject | Must never treat unauthenticated response as good |
| CRL scope does not cover certificate | Do not infer good; fetch right source or reject | Do not infer good; soft-fail does not cure scope mismatch |

**Soft-fail may only apply to certain status-determination failures per policy**, never overriding explicit revoked, invalid signature, or issuer mismatch. For sensitive mTLS/KMS/admin endpoints, consider fail-closed paired with HA, fresh caches, and short-lived certificates.

### 8.6. CRL Is Not Strictly Real-Time

CRLs are typically published on a schedule or event-driven basis and do not update instantaneously across all clients. Where rapid per-certificate checking is needed, OCSP may fit better; nevertheless OCSP carries its own cache, freshness, and outage trade-offs. Short-lived certificates can reduce part of the revocation burden yet do not replace incident response.

## 9. CRL vs. OCSP and Other Mechanisms

| Criterion | CRL | OCSP | Trust Store / Distrust | Short-Lived Certificate |
|---|---|---|---|---|
| Data | List of revoked entries in scope | Status for specific certificate | Installed trust anchors/policies | Short validity window |
| Retrieval | Download/cache CRL | Query responder or stapled response | Config/OS/app update channel | Issuance and renewal |
| Freshness | thisUpdate/nextUpdate, CRL number | thisUpdate/nextUpdate/producedAt | Version/update cadence | notAfter/clock |
| Privacy | Client downloads list; leaks less about specific queries than direct OCSP | Queries can reveal which certificate client checks | Depends on update channel | Not a status query |
| Scale | Large CRLs can consume bandwidth/storage | High request volume on responder | Broad trust-store distribution | High issuance/renewal volume |
| Outage | Cache/fallback or fail policy | Responder availability/cache/stapling | Update channel outage | CA/renewal outage |
| Root compromise | Does not auto-remove trust anchor | Does not auto-remove trust anchor | Requires distrusting root | Does not solve root compromise |

### 9.1. CRLs Have No Individual Good Entry per Certificate

An OCSP response has explicit **good/revoked/unknown** statuses. A CRL is a list; the validator checks whether the certificate has an entry in a properly scoped CRL. If no entry exists, absence can only be inferred as unlisted when the CRL is complete and covers the certificate at a valid time.

### 9.2. CRL and OCSP Can Coexist

A relying party may prefer OCSP with CRL fallback, or prefer CRL depending on policy/provider. However, do not arbitrarily mix data if:

- Issuer/scope do not match.
- Status evidence differs in freshness.
- One source reports revoked while another still caches an old good status.
- The provider has explicit precedence/fallback rules.

During a security incident, **trustworthy revoked evidence** must be enforced per policy; never use an old cache to override newer status.

### 9.3. Root CAs and Trust Anchors

Root CAs are typically configured as **trust anchors** outside the certificate path being validated. Revoking a root certificate via CRL does not automatically remove the root from all clients' trust stores. When a root private key is compromised or needs distrust, **trust-store updates/emergency distrust** via an appropriate administrative channel are required.

## 10. Java 17: Checking CRLs with PKIXRevocationChecker

### 10.1. Why Not Just Parse the CRL and Search Serials?

Code that manually parses serials and calls `contains` can miss:

- CRL signature and CRL signer authorization.
- Issuer mapping and indirect CRLs.
- Issuing Distribution Point and reason coverage.
- Base/delta CRL relationships.
- Freshness, CRL number, and critical extensions.
- Certificate path and trust anchors.

Therefore, use **PKIX CertPathValidator** and **PKIXRevocationChecker** from JCA/JDK, or a maintained validator with equivalent semantics. If building a custom parser, implement full X.509/PKIX rules and test thoroughly.

### 10.2. PKIX Example with CRLs in CertStore

The example below accepts a CertPath already ordered leaf-to-intermediate, approved trust anchors, CRLs retrieved from a trusted source, and required issuer/delegated CRL signer certificates. It enforces **preferring CRLs with no fallback to OCSP**; SOFT_FAIL is not enabled.

~~~java
import java.security.GeneralSecurityException;
import java.security.cert.CRL;
import java.security.cert.CertPath;
import java.security.cert.CertPathValidator;
import java.security.cert.CertStore;
import java.security.cert.CollectionCertStoreParameters;
import java.security.cert.PKIXCertPathValidatorResult;
import java.security.cert.PKIXParameters;
import java.security.cert.PKIXRevocationChecker;
import java.security.cert.TrustAnchor;
import java.security.cert.X509Certificate;
import java.util.ArrayList;
import java.util.Collection;
import java.util.Date;
import java.util.EnumSet;
import java.util.List;
import java.util.Set;

public final class CrlPkixValidation {

    private CrlPkixValidation() {}

    public static PKIXCertPathValidatorResult validate(
            CertPath certPath,
            Set<TrustAnchor> approvedTrustAnchors,
            Collection<X509Certificate> issuerAndSignerCertificates,
            Collection<? extends CRL> trustedCrls,
            Date validationTime)
            throws GeneralSecurityException {

        if (certPath == null || approvedTrustAnchors == null
                || approvedTrustAnchors.isEmpty()
                || issuerAndSignerCertificates == null
                || trustedCrls == null || trustedCrls.isEmpty()
                || validationTime == null) {
            throw new IllegalArgumentException(
                    "Missing PKIX validation input");
        }

        // CertStore holds only certificates/CRLs obtained from
        // controlled sources. Do not accept arbitrary material from callers.
        List<Object> material = new ArrayList<>();
        material.addAll(issuerAndSignerCertificates);
        material.addAll(trustedCrls);

        CertStore store = CertStore.getInstance(
                "Collection",
                new CollectionCertStoreParameters(material));

        PKIXParameters parameters =
                new PKIXParameters(approvedTrustAnchors);
        parameters.setDate(validationTime);
        parameters.addCertStore(store);

        // Use the checker explicitly configured below.
        parameters.setRevocationEnabled(false);

        CertPathValidator validator =
                CertPathValidator.getInstance("PKIX");
        PKIXRevocationChecker checker =
                (PKIXRevocationChecker) validator.getRevocationChecker();

        // Prefer CRL; do not fall back to OCSP.
        // Do not enable SOFT_FAIL: missing eligible CRL must be handled
        // under the validator's hard-fail policy.
        checker.setOptions(EnumSet.of(
                PKIXRevocationChecker.Option.PREFER_CRLS,
                PKIXRevocationChecker.Option.NO_FALLBACK));

        parameters.addCertPathChecker(checker);

        return (PKIXCertPathValidatorResult)
                validator.validate(certPath, parameters);
    }
}
~~~

Save as **CrlPkixValidation.java**. This is an integration helper; callers must supply **CertPath, trust anchors, and CRL materials** fetched reliably from inventory/PKI. The code does not auto-fetch CDPs and does not build trust anchors from peer-sent certificates.

### 10.3. Loading a CRL from File in a Test Environment

The short helper below reads a DER/PEM CRL supplied in a test fixture:

~~~java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.cert.CertificateFactory;
import java.security.cert.X509CRL;

static X509CRL loadTestCrl(Path path) throws Exception {
    CertificateFactory factory =
            CertificateFactory.getInstance("X.509");
    try (InputStream input = Files.newInputStream(path)) {
        return (X509CRL) factory.generateCRL(input);
    }
}
~~~

Parsing into X509CRL **does not verify trust, signer authorization, freshness, or scope**. Pass the CRL into PKIX validation alongside appropriate chain/trust anchors and signer certificates. Never fetch a CRL file from an arbitrary URL and treat it as trusted.

### 10.4. Important Options

| Option | Meaning | When to Use |
|---|---|---|
| **PREFER_CRLS** | Prefer CRL over OCSP | When policy mandates CRL as primary source |
| **NO_FALLBACK** | Do not switch to another mechanism if primary fails | When CRL-only/hard-fail is required by design |
| **SOFT_FAIL** | Allow ignoring certain failures to determine revocation status per checker semantics | Only with explicit risk acceptance; does not override explicit revoked |
| **ONLY_END_ENTITY** | Check only the end-entity certificate | Only when policy accepts skipping revocation checks on CA certificates |

Do not enable **ONLY_END_ENTITY** by default in environments where Intermediate CA compromise is a material threat. Define which path certificates require revocation checking per profile.

### 10.5. CRL Retrieval and the Java Runtime

The CertStore example above uses **explicitly supplied CRLs**, which is straightforward to control in tests and systems with a dedicated CRL distribution service.

If you want Java to automatically fetch CRLs from CDPs, inspect runtime/provider configuration. Some JDKs have the system property **com.sun.security.enableCRLDP** to enable CRL Distribution Point support. Do not assume every runtime, provider, or container image enables this identically; configure early, check outbound networking, timeouts, and integration tests.

**Never allow CRL fetching to block TLS handshakes indefinitely.** Manage caching and prefetching in an appropriate service/agent if latency must be controlled.

### 10.6. PKIX Validation Is Not Hostname Validation

PKIX path validation verifies chain/trust and constraints per PKIX. For TLS clients, you must still verify **expected hostname/SAN** via endpoint identification in JSSE or the TLS stack.

Furthermore, a valid certificate does not automatically grant business permissions. Applications must still check **workload identity, tenant, record authorization, and KMS grants** before returning data or executing Sign/Decrypt.

### 10.7. Limitations of the Java Example

1. Does not build CertPath itself; paths must be constructed properly and trust anchors must come from trusted config.
2. Does not fetch CRLs from CDPs; caller supplies CRLs and signer certificates.
3. Does not implement a custom delta/indirect CRL parser; handling depends on the PKIX provider.
4. Does not configure TLS hostname verification itself.
5. Does not prove OCSP/CRL endpoint availability in production.
6. Does not manage caching/freshness beyond checks performed by the provider.
7. Does not replace testing against real CAs/CRLs, revoked certificates, and each TLS client.

## 11. Runbook: CA Revocation and CRL Publication

### 11.1. Before Revoking

1. Identify **issuer, serial, certificate fingerprint, subject/SAN, and key purpose**.
2. Confirm appropriate reason: keyCompromise, cACompromise, superseded, or another reason.
3. If key compromise occurred, determine **suspected exposure time** and evidence for invalidityDate.
4. Determine whether certificate is leaf, Intermediate CA, or another type; analyze blast radius.
5. Identify CRL issuer, CDP, distribution point, base/delta policy, and relying parties.
6. Verify CA signing key/CRL signing key remains secure; if the signer is compromised, escalate immediately.
7. Identify which clients require hard-fail and which have controlled fallback.

### 11.2. Revoke and Publish

~~~text
T0: Incident/RA validates revocation request.
T1: CA records issuer + serial + reason + effective time.
T2: CA/CRL issuer generates new CRL.
T3: CRL signature is created under authorized cRLSign key.
T4: CRL Number, thisUpdate, nextUpdate and scope are verified.
T5: Publish to configured CDPs and replicate/cache.
T6: Verify downloaded CRL signature, issuer, scope and freshness.
T7: Test relying parties reject the revoked certificate.
T8: Record effective rejection time and evidence.
~~~

### 11.3. Post-Publication Checks

- Download the CRL from each published CDP/region.
- Verify issuer, signature algorithm, signature, AKI, and CRL number.
- Verify thisUpdate/nextUpdate and IDP/scope.
- Confirm the serial appears under the exact issuer context and reason.
- If delta CRL, confirm base CRL number and merge result.
- Confirm caches/CDNs do not continue returning stale editions.
- Test the revoked certificate on Java, gateways, service meshes, and critical clients.
- Record elapsed time from CA update to effective client rejection.

### 11.4. When CRL Publication Fails

1. Keep the incident open; do not report relying parties as protected.
2. Diagnose whether failure is in CA signer, HSM, CRL generation, publication endpoint, or replication.
3. If policy allows, use a tested alternate CRL publication path.
4. For high-risk services, activate denylist/emergency distrust or block the identity at gateway/IAM per plan.
5. Never generate a self-signed CRL using an unauthorized key.
6. Restore publication, verify the CRL, and rerun negative tests.
7. Document which clients have not received updated status and assign remediation owners.

## 12. Threat Model: Common Mistakes When Using CRLs

| Risk | Consequence | Control |
|---|---|---|
| **Searching serial only, ignoring issuer** | Revocation applied to wrong certificate | Match issuer + serial and indirect mapping |
| **Using CRL with wrong scope/partition** | Failing to detect revoked certificate | Check CDP, IDP, and reason coverage |
| **Accepting stale CRL** | Clients keep trusting revoked certificate after old publication | Freshness/max-age and refresh monitoring |
| **Not verifying CRL signature** | Attacker modifies list or injects fake entries | PKIX CRL signer validation |
| **Not checking cRLSign authorization** | Trusting a signer lacking CRL signing authority | Validate signer certificate and KeyUsage |
| **Ignoring AKI/issuer binding** | Confusing CRL signer/key | Verify authority identity |
| **Using delta CRL without base** | Effective status is inaccurate | Validate base number and scope |
| **Unioning all delta serials** | Mishandles removeFromCRL and update semantics | Use compliant PKIX implementation |
| **Ignoring certificateIssuer in indirect CRL** | Attributes serial to wrong issuer | Support indirect CRL per profile |
| **Misunderstanding reason flags** | Infers good from partition lacking full coverage | Check reason coverage |
| **CRL endpoint timeout without policy** | Outages or unintended soft-fail | Timeouts, fallbacks, and fail policy |
| **CRL URL causing SSRF** | Validator accesses dangerous internal endpoints | Scheme/host allowlist, egress controls |
| **Unbounded oversized CRL** | Memory/CPU exhaustion | Response size limits, cache, streaming/provider controls |
| **CRL rollback** | Clients accept older edition | CRL Number/version and cache anti-rollback |
| **CA CRL signing key exposed** | Attacker can forge CRLs | HSM, separate cRLSign key, revoke/replace signer |
| **Handling Root CA compromise only with CRL** | Root remains in trust anchors | Out-of-band distrust/trust-store update |
| **Trusting absence in partial CRL** | Revoked certificate goes undetected | Complete scope coverage |
| **Not testing actual TLS stack** | Clients silently fail to enforce CRL | Negative handshake tests |
| **Not terminating active sessions** | Existing connections persist after revocation | Session/channel invalidation |
| **CRL logs containing secrets** | Exposes private keys/credentials during debug | Metadata-only logging |

### 12.1. Compromised CRL Signer

If the private key used to sign CRLs is exposed, an attacker can forge CRLs within the signer's capability and trust:

- Omit a revoked certificate from the list.
- Add a valid certificate to the list to cause denial of service.
- Produce CRLs with forged freshness/numbers within the signer's scope.

Mitigations:

1. Protect CRL signing keys in an HSM or appropriate boundary.
2. Restrict key usage to cRLSign only when profile allows.
3. Separate CA administration and CRL signer administration.
4. Monitor CRL number, publication source, and audits.
5. Maintain plans to replace the signer certificate/key and distribute updated trust/status.

### 12.2. Untrusted CRL Endpoints

The CDP URI sits inside a CA-signed certificate, yet the endpoint itself can be hijacked, redirected, or have its DNS altered. The **CRL signature** remains the content verification layer; HTTPS endpoints do not replace CRL signature verification.

Never treat a CRL as valid solely because it was downloaded over HTTPS. Conversely, a CRL with a valid signature that is expired or wrong-scoped is still insufficient to judge a certificate good.

## 13. Testing CRLs

### 13.1. Positive/Negative Matrix

| Test Case | Expected Result | Objective |
|---|---|---|
| Certificate not revoked, CRL complete/fresh/in-scope | PASS if path and identity valid | Baseline |
| Certificate serial appears in CRL | **DENY** | Revocation enforcement |
| Same serial but different issuer | Do not misapply entry | Issuer binding |
| Invalid CRL signature | **DENY** | Integrity |
| CRL signer lacks cRLSign authorization | **DENY** | Signer authority |
| CRL past nextUpdate | **DENY or valid fallback per policy** | Freshness |
| thisUpdate in future beyond clock skew | **DENY** | Clock/freshness |
| CRL Number lower than already accepted edition | No cache rollback | Versioning |
| IDP does not cover certificate | Do not infer good | Scope |
| Insufficient reason flags coverage | Do not infer good | Reason coverage |
| Delta missing matching base | **DENY** | Delta semantics |
| Delta with valid removeFromCRL for certificateHold | Apply merge rules properly | Hold removal |
| Indirect CRL with different certificateIssuer | Match right issuer | Indirect mapping |
| Unsupported critical extension | **DENY** | Extension handling |
| CRL endpoint timeout | Follow fail policy | Availability |
| Oversized CRL response | Bounded/handled safely | DoS resistance |
| CRL endpoint redirects to disallowed private IP | **DENY** | SSRF/egress |
| New CRL published while cache is stale | Refresh or reject per freshness | Propagation |
| Intermediate CA revoked | Affected paths must fail | Chain revocation |
| Root CA distrusted yet still in local trust store | Clients must update/deny | Trust anchor management |

### 13.2. Tests for Java PKIX

- Valid CertPath with fresh CRL and unrevoked certificate.
- Leaf serial present in CRL under exact issuer.
- Intermediate CA serial present in CRL.
- Invalid CRL signature or untrusted CRL signer certificate.
- CRL lacking cRLSign usage per profile.
- Stale CRL or missing CRL for target certificate.
- Delta CRL with matching base and mismatched base.
- Indirect CRL with certificateIssuer mapping.
- Wrong hostname even when PKIX path is valid.
- Unreachable CRL endpoint when using runtime auto-fetch.

### 13.3. Testing Real TLS Behavior

Do not test only a parser function. Run handshakes on real client stacks:

- Java 17 JSSE with default truststore and custom truststore.
- API gateways/reverse proxies/load balancers.
- Service mesh sidecars and mTLS workload clients.
- Mobile/IoT clients if in scope.
- Clients with dedicated CRL caches or restricted CRL fetching.

Verify **revoked certificates are rejected**, valid certificates still work, stale CRLs are not accepted indefinitely, and outages behave per policy.

## 14. Case Study: Revoking an mTLS Certificate After Private Key Exposure

### 14.1. Context

A payment platform uses an internal PKI:

~~~text
Internal Root CA
    |
    +-- Intermediate CA: service-issuing-01
            |
            +-- billing-writer certificate
            +-- billing-reader certificate
            +-- reconciliation-worker certificate

CRL:
    http://pki.internal.example/crl/service-issuing-01.crl

Runtime:
    Java 17 services
    API gateway
    Service mesh sidecars
    KMS-backed signing and wrapping keys
~~~

A developer discovers the `billing-writer` private key may have been copied from a debug archive. The certificate has 60 days remaining. Security requires immediate revocation, yet some service mesh nodes are using stale CRL caches.

### 14.2. Wrong Actions to Avoid

- Only deleting the private key file from the current pod and assuming old copies disappeared.
- Issuing a new certificate using the exact exposed private key.
- Recording the serial in a custom denylist file without updating the CRL/PKI.
- Publishing a new CRL without checking CDNs/caches or client behavior.
- Testing only a CRL parser without testing real mTLS handshakes.
- Assuming revoking the certificate automatically revokes KMS grants and tokens issued to the workload.

### 14.3. Remediation Workflow

**Step 1 — Identify the certificate.** Record issuer, serial, fingerprint, SAN/URI identity, EKU clientAuth, validity, CDP, and service instances using the certificate.

**Step 2 — Contain.** Isolate the suspected compromised workload/pod, preserve the debug archive as evidence, and revoke related credentials and sessions per incident scope.

**Step 3 — Generate new keypair.** Generate a new private key inside an approved boundary, create a CSR, have the CA verify workload identity, and issue a new certificate. Never reuse the suspected exposed key.

**Step 4 — Revoke old certificate.** CA records issuer + serial, reason keyCompromise if appropriate, and invalidityDate if sufficiently reliable evidence exists.

**Step 5 — Publish CRL.** CRL issuer generates a new CRL, signs with an authorized cRLSign key, updates CRL number/thisUpdate/nextUpdate, and publishes to CDP.

**Step 6 — Verify distribution.** Download the CRL from each endpoint/region; verify signature, issuer, scope, serial, and freshness. Confirm caches/CDNs do not serve stale editions.

**Step 7 — Update service mesh.** Ensure sidecars and Java trust managers actually refresh the CRL or receive status updates through an approved mechanism.

**Step 8 — Test old/new identities.** Old certificate must be rejected on critical clients; new certificate must connect cleanly under the right trust domain.

**Step 9 — Revoke related access.** Audit KMS grants, API tokens, service sessions, and signing permissions tied to `billing-writer`. CRLs do not replace IAM revocation.

**Step 10 — Audit.** Record T_detected, T_CA_recorded, T_CRL_published, T_cache_updated, and T_effective_rejection.

### 14.4. If the CRL Endpoint Cannot Update Yet

If a subset of clients cannot fetch the new CRL:

1. Do not declare the entire fleet has rejected the old certificate.
2. Block the old identity/certificate at the gateway or service mesh per emergency policy.
3. Isolate clients with stale CRLs or lacking revocation support.
4. Use a tested alternate CRL publication/cache path if available.
5. Track each client group until effective rejection evidence is confirmed.
6. Record exceptions, owners, and remediation deadlines.

### 14.5. Investigating Key Management Scope

An exposed mTLS certificate does not implicitly prove KEKs/DEKs were exposed. However, check whether the workload identity had permission to:

- Call KMS Sign/Decrypt/Unwrap.
- Obtain access tokens or assume roles.
- Read secrets/configs from other services.
- Access debug archives, heap dumps, or environment variables.

If an attacker used the workload identity to call KMS, inspect **KMS audit logs** and revoke grants/tokens. If plaintext DEKs were stolen, merely revoking the certificate will not revoke the ability to decrypt ciphertext the attacker holds.

## 15. Auditing, Monitoring, and CRL Inventory

### 15.1. Events to Record

| Event | Required Metadata | Do Not Log |
|---|---|---|
| **Revocation request** | Incident ID, issuer, serial, fingerprint, reason, requester | Private key, PIN |
| **CA status update** | CA ID, serial, effective time, operator, approval | CA signing secret |
| **CRL generation** | CRL issuer, CRL number, thisUpdate, nextUpdate, scope | CRL signer private key |
| **CRL signing** | HSM keyRef, algorithm, operation ID, result | Raw signing key |
| **CRL publication** | CDP, region, object version, publish time, checksum | Admin credentials |
| **CRL fetch/cache** | Client group, CRL number, age, endpoint, result | Customer payload |
| **Validation decision** | Certificate issuer/serial, path result, reason, policy revision | Session secrets |
| **TLS rejection** | Service/client group, certificate ref, failure category, time | Raw certificate private key |
| **Trust update** | Client fleet/version, issuer changes, rollout status | Trust-store admin token |

### 15.2. Useful Metrics

- **CRL age** relative to thisUpdate/nextUpdate and policy maximum age.
- **CRL publication lag** from CA database to each CDP/region.
- **CRL fetch success/failure** by client group.
- **CRL number drift** across publication endpoints/caches.
- **Revoked certificate acceptance attempts** and actual handshake outcomes.
- **Unknown issuer/scope mismatch** errors.
- **CRL signature validation failures**.
- **Delta CRL base mismatch** and merge failures.
- **CRL size, parse time, memory consumption**.
- **Clients not checking revocation** or failing to refresh status.
- **Time from revoke request to effective rejection**.
- **Intermediate/Root distrust rollout coverage**.

Zero fetch errors does not prove clients are checking CRLs. A client that never fetches CRLs may simply have revocation checking disabled. Reconcile **configuration inventory with negative handshake tests**.

### 15.3. CRL Inventory

For each issuer/PKI profile, manage:

- Issuer identity, keyRef, and CRL signer identity.
- CDP/Freshest CRL locations.
- Full/base/delta/indirect/partitioned behavior.
- CRL Number and publication cadence.
- thisUpdate/nextUpdate policy.
- Supported reason codes and reason coverage.
- Clients/validators relying on the CRL.
- Cache/replication topology.
- Key backup/rotation/revocation for the CRL signer.
- Owner, incident contact, and DR publication path.

## 16. CRL Implementation Checklist

1. **Issuer binding:** Is the CRL issuer identified and validated properly against certificate/path?
2. **Serial:** Does revocation lookup use issuer + serial, not serial alone?
3. **Signature:** Is the CRL signature verified using a trusted signer's public key?
4. **Signer authorization:** Does the signer have cRLSign usage/delegation per profile?
5. **AKI:** Is Authority Key Identifier handled properly?
6. **Scope:** Do Issuing Distribution Point and CRL Distribution Point cover the certificate?
7. **Reason coverage:** Are reason flags sufficient to infer status per policy?
8. **Freshness:** Are thisUpdate/nextUpdate, clock skew, and max age checked?
9. **Version:** Is CRL Number used properly within issuer/scope; do caches resist rollback?
10. **Base/delta:** Does a delta CRL have a matching base and merge per PKIX?
11. **Indirect:** Is certificateIssuer mapping supported if the profile uses indirect CRLs?
12. **Critical extensions:** Do unsupported critical extensions cause validation failure?
13. **Entry semantics:** Are reasonCode, revocationDate, invalidityDate, and removeFromCRL properly understood?
14. **CDP retrieval:** Are URI/scheme/redirect/timeout/size limits controlled?
15. **AIA separation:** Are AIA OCSP URLs kept distinct from CRL Distribution Points?
16. **Caching:** Do caches refresh before expiry without holding stale CRLs indefinitely?
17. **Publication:** Do all CDPs/regions hold the same planned state/version?
18. **Signer security:** Are CRL signing keys protected, preferring HSM/least privilege?
19. **CA compromise:** Is there an emergency distrust path for Intermediate/Root when CRLs do not suffice?
20. **Root trust anchor:** Are teams avoiding assuming roots auto-vanish from trust stores via CRL?
21. **Fail policy:** Are explicit revocations always rejected, with clear policies for stale/unavailable/unknown?
22. **Java PKIX:** Are PKIXRevocationChecker/CertStore configured and tested against the exact provider?
23. **Hostname:** Is TLS endpoint identification checked separately from path validation?
24. **IAM:** Are revoked certificates synchronized with workload sessions, tokens, and KMS grants?
25. **Session:** Do long-lived TLS/gRPC channels have terminate/re-authenticate workflows?
26. **Tests:** Are revoked, stale, bad signature, wrong issuer, wrong scope, delta mismatch, and outage cases tested?
27. **Monitoring:** Are CRL age, publication lag, fetch failures, and effective rejection metrics tracked?
28. **Audit:** Are issuer/serial, CRL number, actor, timestamps, and decisions logged without secrets?
29. **Inventory:** Does each issuer have an owner, cadence, CDP, clients, and recovery plan?
30. **Final acceptance:** Is there evidence critical clients reject revoked certificates while still accepting valid ones?

## 17. Self-Check Questions

**Question 1.** What is a CRL?

**Answer:** A CRL is an X.509 list signed by a CA or authorized CRL issuer containing certificates revoked within a defined scope.

**Question 2.** Why does a CRL need both issuer and serial?

**Answer:** Serial numbers are not global IDs; they are only meaningful within an issuer's scope. You must match issuer + serial and CRL scope.

**Question 3.** Is a valid CRL signature enough to trust a CRL?

**Answer:** **No.** You must verify signer authority, cRLSign, issuer/AKI, scope, freshness, critical extensions, and policy.

**Question 4.** What do thisUpdate and nextUpdate mean?

**Answer:** thisUpdate indicates when the CRL was issued/updated; nextUpdate indicates when the next edition is expected. They support freshness evaluation.

**Question 5.** Does a CRL lacking an entry for a certificate always mean the certificate is good?

**Answer:** **No.** It is only meaningful when the CRL has the right issuer, is complete, fresh, right-scoped, and covers the certificate/reasons under check.

**Question 6.** What is CRL Number used for?

**Answer:** Identifying/versioning CRLs within an issuer/scope and aiding rollback detection; never compare it as a global counter across different CAs.

**Question 7.** How do a base CRL and a delta CRL differ?

**Answer:** A base/full CRL is a snapshot within scope; a delta contains only changes since a matching base. Validators must properly combine base and delta.

**Question 8.** Can you download only a delta CRL and use it as a full CRL?

**Answer:** **No.** A delta requires its corresponding base CRL and merging per PKIX rules.

**Question 9.** What is an indirect CRL?

**Answer:** A CRL issued by a CRL issuer different from the certificate's issuer; entries may use certificateIssuer to identify the true issuer.

**Question 10.** What does Issuing Distribution Point provide?

**Answer:** Defines the CRL scope, potentially restricting certificate class, distribution point, or reason coverage.

**Question 11.** How do CDP and AIA differ?

**Answer:** CDP points to where to retrieve CRLs; AIA typically points to issuer certificates or OCSP responders. Never use them interchangeably.

**Question 12.** What is the role of KeyUsage cRLSign?

**Answer:** Indicates a public key/certificate is permitted to sign CRLs per profile. Validators must verify the CRL signer's authority.

**Question 13.** Can revocationDate and invalidityDate differ?

**Answer:** **Yes.** invalidityDate can indicate when the key/certificate is believed to have lost trustworthiness, earlier than when the CA recorded revocation.

**Question 14.** What does removeFromCRL mean?

**Answer:** A special entry used in CRL processing, typically for lifting certificateHold in delta CRLs under appropriate semantics; not a general undo button for key compromise.

**Question 15.** If a CRL endpoint times out, can the certificate be treated as good?

**Answer:** **Not by default.** You must apply fail-open/fail-closed policy and risk acceptance. Fetch errors are not proof of good status.

**Question 16.** If a CRL explicitly reports a certificate as revoked, may soft-fail ignore it?

**Answer:** **No.** Soft-fail must never override an authenticated explicit revoked status.

**Question 17.** Does a CRL automatically close open TLS connections?

**Answer:** **No.** You must terminate/drain sessions or force re-authentication per incident policy.

**Question 18.** Does a CRL replace IAM revocation of KMS grants?

**Answer:** **No.** Certificate trust and KMS authorization are separate control planes.

**Question 19.** For a Root CA compromise, can you merely publish a CRL to make all clients stop trusting the root?

**Answer:** **No.** Roots are typically pre-installed trust anchors; distrust/trust-store updates via a separate administrative channel are required.

**Question 20.** Does Java `X509Certificate.checkValidity()` check CRLs?

**Answer:** **No.** It checks notBefore/notAfter. Revocation requires a PKIX checker or corresponding mechanism.

**Question 21.** Does parsing a CRL into X509CRL prove the CRL signature is valid?

**Answer:** **No.** Parsing only reads structure. You must verify the signature and signer authorization, or use PKIX validation.

**Question 22.** Does PKIX path validation automatically verify hostnames?

**Answer:** **Do not assume so.** TLS endpoint identification/SAN validation must be configured in the TLS client.

**Question 23.** What consequences can an exposed CRL signer private key cause?

**Answer:** An attacker can forge CRLs within the signer's scope, omit revoked entries, or add entries to cause DoS. Protect signer keys and handle compromise.

**Question 24.** Why must you test actual TLS handshakes after publishing a CRL?

**Answer:** Because clients may have CRL checking disabled, hold stale caches, lack extension support, or handle fallback differently. Only handshake tests prove actual behavior of supported stacks.

## 18. Summary

**CRL** is a PKI mechanism for publishing revoked certificates, enabling relying parties to stop trusting certificates prior to expiration. A valid CRL must be checked for **issuer, signature, signer authorization, scope, freshness, version, and entries**. Merely downloading a file and searching serials does not guarantee accurate certificate status.

Principles to remember:

- **Issuer + serial:** never treat serials as global identifiers.
- **Signature + authorization:** verify the CRL signer and cRLSign authority.
- **Scope:** check CDP, IDP, reason flags, and indirect issuer mapping.
- **Base/delta:** combine deltas with the matching base; never treat a delta as a full CRL.
- **Freshness:** thisUpdate, nextUpdate, CRL Number, and caching must be managed; a valid signature does not make an old CRL fresh.
- **Reason semantics:** understand keyCompromise, cACompromise, certificateHold, invalidityDate, and removeFromCRL.
- **Client enforcement:** CA publication does not prove all clients received status; run negative TLS/mTLS tests.
- **PKI and IAM:** CRLs do not delete private keys, revoke KMS grants, or close existing sessions.
- **Trust anchor:** Root CA compromise requires emergency distrust/trust-store updates, not just CRLs.

**Key takeaway:** A CRL only protects systems when relying parties verify **issuer provenance, signature, scope, timestamps, and certificate status**, and actually reject revoked credentials. Combining **PKIX validation, reliable CRL publication, cache/freshness policies, monitoring, and real TLS testing** ensures revocation is effective and verifiable.
