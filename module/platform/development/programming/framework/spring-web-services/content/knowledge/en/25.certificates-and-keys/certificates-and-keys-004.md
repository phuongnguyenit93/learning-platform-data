# Validating Certificate Chains, Validity Periods, and Key Usage Purposes

In an enterprise SOAP system, an X.509 certificate can appear in several places: an HTTPS server's certificate, a client's certificate in an mTLS connection, or a certificate holding the **public key used to verify an XML Signature** in WS-Security. Simply parsing a `.cer` file or verifying a signature against the public key inside a certificate **does not prove that certificate is trustworthy**. A certificate might be expired, issued by an unauthorized CA, restricted to a different purpose, revoked, or belong to a partner unauthorized to call the service.

To use a certificate safely, the application must validate three layers:

1. **Trust chain:** does the target certificate build a valid certification path to a **trust anchor** the system explicitly trusts?
2. **Validity period and status:** at evaluation time, is the certificate within `NotBefore`–`NotAfter` and compliant with **revocation/CRL/OCSP** policies?
3. **Key usage purpose and identity:** do `BasicConstraints`, `KeyUsage`, `ExtendedKeyUsage`, and identity constraints permit using the key for **TLS server**, **mTLS client**, or **SOAP signing** as required by the contract?

This lesson belongs to the **Certificates and Keys** chapter of the **SPRING_WEB_SERVICES** module. In the **contract-first** SOAP development path using Spring Web Services (Spring-WS), XSD/WSDL defines the contract, JAXB maps the data, endpoints and SOAP clients exchange messages, while WS-Security, XML signatures, interceptors, certificates, and TLS protect transport and message integrity. This lesson focuses on **certificate evaluation**; SOAP Fault handling, signed parts, and interoperability testing connect at their respective boundaries.

Certificate names, paths, and `example.org` URIs are illustrative only. Java uses Java 17+; Spring-WS runs on the Jakarta ecosystem. Code snippets demonstrate validation algorithms and **do not replace approved PKI configurations and security policies**. Before deploying to production, verify against your exact JDK version, security providers, WSS4J version, and partner requirements.

## 1. What Is a Certificate and What Does It Actually Prove?

An X.509 certificate contains a public key, subject information, issuer, validity period, extensions, and the CA/issuer's signature.

| Field | Meaning | Common Pitfall |
| --- | --- | --- |
| `Subject` | Identity asserted in the certificate | Reading only `CN` and assuming it is the partner |
| `Issuer` | Entity that signed/issued the certificate | Seeing a familiar CA name and assuming it is trusted |
| `Serial Number` | Certificate identifier scoped to the issuer | Using serial alone as a global identifier |
| `SubjectPublicKeyInfo` | Public key and key algorithm | Confusing public key with private key |
| `NotBefore`/`NotAfter` | Validity time window | Checking only the leaf's expiry while ignoring other certs |
| `BasicConstraints` | CA vs end-entity, CA depth limit | Accepting an intermediate not authorized as a CA |
| `KeyUsage` | **Cryptographic operations** permitted for the key | Allowing a cert to sign data when `digitalSignature` is disallowed |
| `ExtendedKeyUsage` (EKU) | **Application purposes** like TLS server/client | Letting a `serverAuth` cert act as SOAP signer without policy |
| `SubjectAlternativeName` (SAN) | DNS/IP/URI and other names bound to the subject | Skipping HTTPS hostname verification |
| `CRL Distribution Points`/`AIA` | Metadata assisting revocation/issuer lookup | Letting URLs inside untrusted certs hit internal networks |
| `Certificate Signature` | Issuer's authenticating signature | Thinking a self-signed cert is trusted because its signature verifies |

A certificate **does not contain a private key**. The private key belongs to its owner and must be protected separately; the certificate gives the relying party the public key and metadata needed to decide whether to trust that key.

### 1.1. Public Key, Private Key, and Certificate

```mermaid
flowchart LR
    K["Partner's private key"] -->|"Sign data"| S["XML Signature"]
    C["Partner's certificate"] --> P["Public key"]
    P -->|"Verify signature"| V["XML Signature verifier"]
    C --> T["PKIX / trust policy"]
    S --> V
    V --> G{"Signature valid?"}
    T --> H{"Signer trusted?"}
    G --> B["Signed parts + authorization"]
    H --> B
```

A signature can be mathematically valid yet produced by a certificate **not belonging to a legitimate partner**. Conversely, a certificate may have a valid trust chain while the data signature is corrupted. Both cases must be rejected.

### 1.2. A Root CA Is Not Automatically the "Root of the Internet"

A **trust anchor** is a trust starting point configured by the application or organization. It can be a public root CA, an enterprise root CA, or a trust anchor expressed as a name and public key. Trust comes from the **receiving system's configuration**, not simply because a certificate has `BasicConstraints: CA=TRUE`.

For B2B integrations, truststores should contain only the anchors appropriate for that integration. Trusting the entire OS CA bundle can be overly broad when a contract expects a **specific partner's** certificate.

## 2. Building an X.509 Certificate Chain under the PKIX Model

A typical certification path:

```text
Leaf certificate:  soap-signer.partner.example.org
       │ Issuer: Partner Integration Intermediate CA
       ▼
Intermediate CA:   Partner Integration Intermediate CA
       │ Issuer: Enterprise Trusted Root CA
       ▼
Trust anchor:      Enterprise Trusted Root CA
       ▲
       └─ Configured in truststore / PKIX policy
```

The **leaf** certificate is issued by an **intermediate CA**; the intermediate is issued by a root CA or higher-tier CA. A root certificate may be self-signed, yet **you should not assume every trust anchor must be a self-signed root certificate**.

### 2.1. What Is Checked at Each Link?

A standard PKIX path evaluation examines:

1. **Issuer/Subject relationship:** the subordinate certificate's issuer matches the parent CA's subject/identifier; name matching **does not replace issuer signature verification**.
2. **Cryptographic certificate signatures:** each subordinate certificate is verified with the parent CA's public key using an allowed algorithm.
3. **Validity:** certificates along the path are neither expired nor not-yet-valid at evaluation time.
4. **BasicConstraints:** intermediates are explicitly permitted to act as CAs.
5. **KeyUsage:** CAs hold `keyCertSign` when `KeyUsage` is present; the leaf permits the operation's key usage.
6. **Path length constraints:** CAs must not issue chains of intermediates exceeding the depth permitted by CA certificates.
7. **Name constraints/policies:** name restrictions, certificate policies, and other PKIX constraints are enforced as needed.
8. **Revocation:** CRL/OCSP per system policy (see section 5); never assume it is always enabled.
9. **Algorithm constraints:** reject weak signature/key algorithms and key sizes per security baseline.
10. **Trust anchor:** the path terminates at an explicitly configured anchor appropriate for the context.

**A certificate chain is a chain of cryptographic evidence**, not merely a sequence of issuer names joined by arrows. Never build a custom verifier by comparing `getIssuerX500Principal()` to `getSubjectX500Principal()` and accepting it.

### 2.2. Leaf, Intermediate, and Trust Anchor

| Object | Role | Common Source |
| --- | --- | --- |
| **Leaf/end-entity** | Holds public key of TLS server, mTLS client, or SOAP signer | TLS handshake, WS-Security token, configured store |
| **Intermediate CA** | Certifies leaf/subordinate CAs | Chain sent by partner, intermediate store, managed repo |
| **Trust anchor** | Trust root for the relying system | Approved internal truststore/policy |

Normally, the certificate chain sent by a TLS server **does not need to include the root**; the client already holds preconfigured roots/trust anchors. Similarly, WS-Security `BinarySecurityToken` may carry one or more certificates to help locate the signer, yet **certificates attached by the sender must never automatically become trust anchors**.

### 2.3. Missing Intermediates and AIA Fetching

If a partner sends only the leaf and omits an intermediate, chain building can fail. Some environments/providers can fetch intermediates via **Authority Information Access (AIA)** or other sources, yet you should not rely on uncontrolled outbound network calls:

- Require partners to send all needed intermediates or distribute them via a vetted channel.
- Do not allow path builders to connect arbitrarily to URLs embedded in untrusted certificates if that violates outbound/SSRF policies.
- Account for caching, proxies, DNS, latency, revocation, and offline behavior.
- Never "fix" a missing intermediate by importing **every received leaf certificate** as a trust anchor.

### 2.4. `BasicConstraints` and `pathLenConstraint` Limits

An intermediate CA must have valid `BasicConstraints`, including `cA=true`. `pathLenConstraint` limits how many **non-self-issued CAs** may appear below that CA in a valid PKIX path; it is **not simply a count of arbitrary certificates**, and an end-entity leaf does not count as an intermediate.

Illustrative example:

```text
Root CA (trust anchor)
  └── Intermediate A: CA=true, pathLen=0
        └── Leaf signing certificate                ✅ expected chain shape
        └── Intermediate B (CA)
              └── Leaf certificate                  ❌ may violate A's pathLen
```

Do not write `chain.length - 2` to replace a PKIX validator; rules around self-issued certificates and policy extensions have subtle edge cases.

## 3. Checking Validity Periods: `NotBefore` and `NotAfter`

A certificate has a **validity window**, not just an expiration date:

```text
NotBefore            evaluation time                     NotAfter
    │                        │                              │
    ├────────────────────────┼──────────────────────────────┤
    Before NotBefore: not yet valid
    Between the two: passes time check
    After NotAfter: expired
```

Logical definition:

```text
Valid at time T ⇔ NotBefore ≤ T ≤ NotAfter
```

**Passing the time check does not imply overall trustworthiness.** An unexpired certificate can still be revoked, fail to chain to a trust anchor, have the wrong KeyUsage/EKU, or belong to an unauthorized signer.

### 3.1. Java API for Checking Validity Periods

```java
import java.security.cert.CertificateExpiredException;
import java.security.cert.CertificateNotYetValidException;
import java.security.cert.X509Certificate;
import java.time.Clock;
import java.util.Date;

public final class CertificateValidity {
    private CertificateValidity() { }

    public static void requireCurrentlyValid(
            X509Certificate certificate, Clock clock)
            throws CertificateExpiredException,
                   CertificateNotYetValidException {
        certificate.checkValidity(
                Date.from(clock.instant()));
    }
}
```

Using `Clock` lets tests pin evaluation time independently of CI machine clocks. `X509Certificate#checkValidity` **checks only the dates of a single certificate**; it **does not build chains, verify issuers, check EKU, check CRL/OCSP, or verify partner identity**.

### 3.2. Validity of Leaf and CA Intermediates

A leaf whose `NotAfter` is next year will still fail if its intermediate CA has expired. The PKIX validator evaluates certificates **along the certification path** at the target evaluation time alongside other constraints.

**Note on trust anchors:** when a certificate/key is configured directly as a trust anchor, PKIX does not treat it like an ordinary path certificate in `CertPath`; therefore **do not assume Java automatically enforces `NotAfter` on every root certificate in a truststore the same way as on leaves/intermediates**. Organizations still need separate lifecycle tracking, expiry monitoring, and retirement policies for roots/trust anchors.

### 3.3. Evaluation Time and Clock Skew

Certificates use absolute timestamps, typically displayed in UTC. Systems must:

- Synchronize clocks via a reliable source (NTP/chrony or equivalent).
- Never use local timezones to arbitrarily shift validity checks.
- Distinguish **certificate validity** from a SOAP message's **WS-Security `wsu:Timestamp`**.
- Avoid widening "clock skew" indefinitely just to accept not-yet-valid certificates.
- Separately check CRL/OCSP freshness windows and replay caches where enabled.

For **historical signatures / long-term validation**, proving **when** a signature was created via a trusted timestamping authority and checking certificate status at signing time is a different problem from validating an incoming SOAP request **right now**. Never treat a client-supplied `Created` field as a trusted PKIX evaluation time unless authenticated per policy.

## 4. `KeyUsage`: Which Cryptographic Operations Are Permitted?

`KeyUsage` is a bit-flag extension describing **cryptographic key usage**. Key bits include:

| Bit (0-indexed) | `KeyUsage` Name | General Meaning |
| --- | --- | --- |
| 0 | `digitalSignature` | Signing data / authentication operations |
| 1 | `nonRepudiation` / `contentCommitment` | Content commitment per profile |
| 2 | `keyEncipherment` | Encrypting/wrapping keys in compatible protocols |
| 3 | `dataEncipherment` | Directly encrypting data with the key |
| 4 | `keyAgreement` | Key agreement |
| 5 | `keyCertSign` | Signing/issuing CA certificates |
| 6 | `cRLSign` | Signing certificate revocation lists |
| 7 | `encipherOnly` | Constraint when `keyAgreement` is used |
| 8 | `decipherOnly` | Constraint when `keyAgreement` is used |

### 4.1. Common Scenarios

| Role | Relevant `KeyUsage` | Note |
| --- | --- | --- |
| CA signing certificates | `keyCertSign` | Must also have `BasicConstraints: CA=true` |
| CA/issuer signing CRLs | `cRLSign` | Must align with CRL issuer/signature validation |
| SOAP XML Signature | `digitalSignature` if KU extension requires | Do not infer from EKU `serverAuth` |
| TLS 1.3 certificate authentication | Typically `digitalSignature` | Also needs TLS/JSSE profile and matching EKU |
| Legacy TLS 1.2 RSA key exchange | May involve `keyEncipherment` | Do not apply legacy rules to all TLS cipher suites |
| mTLS client authentication | Typically `digitalSignature` | Also needs EKU `clientAuth` when policy mandates |
| XML Encryption | Depends on key management/encryption algorithm | Never assume a SOAP signing cert can also decrypt |

Seeing `digitalSignature=true` alone is not enough to qualify a **SOAP signer**: the application still requires a valid chain, agreed signing purpose, identity, and authorization. Conversely, never require `keyEncipherment` on ECDSA signing keys because it does not match that cryptographic mechanism.

### 4.2. Reading `KeyUsage` in Java

```java
import java.security.cert.CertificateException;
import java.security.cert.X509Certificate;

public final class KeyUsagePolicy {
    private static final int DIGITAL_SIGNATURE = 0;
    private static final int KEY_CERT_SIGN = 5;

    private KeyUsagePolicy() { }

    public static void requireDigitalSignature(
            X509Certificate cert) throws CertificateException {
        boolean[] usage = cert.getKeyUsage();

        // Strict example rule: require KU extension to be present.
        if (usage == null
                || usage.length <= DIGITAL_SIGNATURE
                || !usage[DIGITAL_SIGNATURE]) {
            throw new CertificateException(
                    "Digital signature usage is not permitted");
        }
    }

    public static void requireCaCertificate(
            X509Certificate issuer) throws CertificateException {
        if (issuer.getBasicConstraints() < 0) {
            throw new CertificateException(
                    "Issuer is not a CA");
        }
        boolean[] usage = issuer.getKeyUsage();
        if (usage != null &&
                (usage.length <= KEY_CERT_SIGN
                || !usage[KEY_CERT_SIGN])) {
            throw new CertificateException(
                    "CA key cannot sign certificates");
        }
    }
}
```

In X.509, `getKeyUsage() == null` means **the `KeyUsage` extension is absent**, not that every bit is `false`. This example applies a strict policy for **leaf SOAP signers**: if KU is missing, reject. Another TLS/PKIX profile might permit an absent KU if unconstrained; follow the applicable contract and standards rather than applying one rigid policy to every certificate type.

In production validation, **never replace PKIX path checking with a `requireCaCertificate` helper**. A PKIX provider also evaluates path length, name constraints, policies, signatures, and other constraints.

## 5. `ExtendedKeyUsage`: Which Applications May Use the Key?

`ExtendedKeyUsage` (EKU) expresses **application/protocol-level** purposes via OIDs.

| EKU | OID | Use Case |
| --- | --- | --- |
| `serverAuth` | `1.3.6.1.5.5.7.3.1` | TLS WWW server authentication |
| `clientAuth` | `1.3.6.1.5.5.7.3.2` | TLS WWW client authentication, mTLS |
| `codeSigning` | `1.3.6.1.5.5.7.3.3` | Software code signing |
| `emailProtection` | `1.3.6.1.5.5.7.3.4` | S/MIME / email protection |
| `timeStamping` | `1.3.6.1.5.5.7.3.8` | Time-stamping per profile |
| `OCSPSigning` | `1.3.6.1.5.5.7.3.9` | Delegated OCSP responder per rules |

Beyond standard OIDs, an organization or PKI can define a **private EKU OID** for document/WS-Security signing. **There is no universal mandatory `soapSigning` EKU across all Spring-WS systems.** Determine SOAP signing certificate eligibility from your actual policy/contract rather than requiring `serverAuth` or `clientAuth` just because messages travel over HTTPS.

### 5.1. `KeyUsage` and `ExtendedKeyUsage` Must Both Align

For example, a TLS server certificate should satisfy:

```text
Certificate path: chains to a trusted CA
Validity:         within NotBefore..NotAfter
Identity:         SAN matches TLS server hostname
EKU:              serverAuth per profile/policy
KU:               suitable for TLS authentication/key algorithm
Revocation:       per active policy
Algorithms:       meets TLS/JVM baseline
```

For an **mTLS client certificate**, the matching EKU is `clientAuth` when required by profile. For a **SOAP XML signing certificate**, the application needs `digitalSignature` and **an EKU compliant with the agreed message-signing policy**, never assuming `clientAuth` means XML signing.

### 5.2. Intentionally Inspecting EKU in Java

```java
import java.security.cert.CertificateException;
import java.security.cert.CertificateParsingException;
import java.security.cert.X509Certificate;
import java.util.List;

public final class ExtendedKeyUsagePolicy {
    public static final String TLS_SERVER_AUTH =
            "1.3.6.1.5.5.7.3.1";
    public static final String TLS_CLIENT_AUTH =
            "1.3.6.1.5.5.7.3.2";

    private ExtendedKeyUsagePolicy() { }

    public static void requireExtendedUsage(
            X509Certificate certificate,
            String expectedOid)
            throws CertificateException {
        final List<String> usages;
        try {
            usages = certificate.getExtendedKeyUsage();
        } catch (CertificateParsingException ex) {
            throw new CertificateException(
                    "Unable to parse certificate EKU", ex);
        }

        // Example policy: EKU is required and must include the exact OID.
        if (usages == null || !usages.contains(expectedOid)) {
            throw new CertificateException(
                    "Required extended key usage is absent");
        }
    }
}
```

`getExtendedKeyUsage() == null` indicates the EKU extension is **absent**. Some profile implementations treat an absent EKU as unrestricted, whereas the sample policy above **deliberately requires EKU to be present**. Likewise, `anyExtendedKeyUsage` should not automatically substitute for a specific OID when strict policy requires `serverAuth` or `clientAuth`.

### 5.3. Verification Purpose Varies by Context

**A partner's SOAP signing certificate may differ from its TLS certificate.** Never take an HTTPS server's `serverAuth` certificate and assume it verifies SOAP Signatures. Never use a `serverAuth` key as an **mTLS client** identity. Check **the role at the boundary being verified**, not a vague label like "the partner's certificate".

## 6. Revocation: An Unexpired Certificate Can Still Be Untrusted

A certificate may be revoked before `NotAfter` if its private key is compromised, a partner is offboarded, or a CA discovers mis-issuance. Common mechanisms:

| Mechanism | How It Works | Operational Considerations |
| --- | --- | --- |
| **CRL** (Certificate Revocation List) | CA publishes a signed list of revoked certificate serials | Verify CRL signer, issuer, `thisUpdate`/`nextUpdate`, distribution, caching |
| **OCSP** | Queries a responder for a specific certificate's status | Trust the responder, check response validity window, availability/caching, privacy/network policy |
| **OCSP stapling** | TLS server attaches OCSP response in handshake when supported | Does not replace WS-Security revocation checks for a separate signer |
| **Pinning/short-lived certs** | Restricts allowed certificates/public keys and shortens lifetimes | Can complement, yet does not automatically replace full revocation policy |

**Having a truststore does not mean revocation checking is enabled.** `X509Certificate#checkValidity` checks dates only. `CertPathBuilder`/`CertPathValidator` can be configured for revocation, yet CRL/OCSP sources, failure handling, and provider options must be explicitly set.

### 6.1. Behavior When the Responder Is Unavailable

| Policy | When CRL/OCSP Cannot Be Reached | Trade-off |
| --- | --- | --- |
| **Fail closed** | Rejects or defers validation per policy | Stronger security, risk of availability impact |
| **Soft fail** | Conditionally accepts when status is unknown | Higher availability, accepts risk of revoked certificates |
| Bounded cache | Uses unexpired cached revocation status | Reduces network dependency; requires freshness management |

Never switch from fail closed to soft fail **silently** during a network outage. Require risk sign-off, alerting, time bounds, and documentation. Sensitive operations like payments or signing warrant stricter policies than low-risk public APIs.

### 6.2. Securing CRL/OCSP and AIA Sources

Certificates can embed CRL Distribution Points, Authority Information Access (AIA), or OCSP responder URIs. An application processing client-supplied certificates must avoid treating those addresses as **unrestricted** HTTP targets:

- Restrict outbound egress, DNS, proxies, and access to private networks.
- Enforce timeouts, response size limits, protocols, and redirect limits.
- Verify the signature/trust chain of CRL/OCSP responses, not just HTTP status.
- Never log full certificates or unnecessary identity data.
- Test outages, revoked, unknown, stale cache, and certificate rollover cases.

In WS-Security especially, a certificate attached inside a SOAP Header **must not gain arbitrary control over which network hosts the server contacts**.

## 7. Truststores, Keystores, and Trust Chains: Who Owns What?

Two `.p12` files can share the PKCS#12 format while serving completely different roles:

| Store | Primary Contents | Consumer | Action |
| --- | --- | --- | --- |
| **Inbound SOAP truststore** | Trust anchors, approved certificates | SOAP server / WSS4J | Validates message signer certificates |
| **HTTPS client truststore** | Trusted SOAP server CAs/certs | SOAP client / JSSE | Authenticates TLS server and hostname |
| **Outbound SOAP signer keystore** | App's private key and certificate chain | SOAP client/server sending signed messages | Generates `SignatureValue` |
| **mTLS client keystore** | Private key and client cert | HTTP client / JSSE | Authenticates client in TLS handshake |
| **HTTPS server keystore** | Private key and server cert | Web server / ingress | Authenticates TLS server |
| **mTLS server truststore** | Authorized client CAs/certs | HTTPS server / ingress | Validates client certificates at TLS boundary |

Never confuse a **public-key certificate** with a **`PrivateKeyEntry` holding a private key**. A service that only **verifies** SOAP signatures must not hold the partner's private key. Only a service **signing** responses or **decrypting** XML Encryption needs the matching private key for that task.

### 7.1. Truststore Contents Must Be Curated Intentionally

Key rules:

1. Build/manage truststores through authenticated configuration pipelines; never import arbitrary certs from incoming SOAP requests.
2. Enterprise root CAs differ from OS default root CAs; decide explicitly which anchor set applies to each service.
3. If pinning a partner's leaf or public key, implement **pin rollover** and a certificate replacement plan.
4. Passing a PKIX chain alone does not distinguish multiple partners under the same CA; enforce **partner identity mapping**.
5. Separate TLS truststores from WS-Security `Crypto` when policies or identities differ.
6. Protect store and private key passwords with a secret manager/keystore/HSM; never hard-code them in committed Java/YAML files.

### 7.2. TLS Trust Does Not Replace Message Trust

When TLS terminates at a gateway:

```mermaid
flowchart LR
    A["SOAP client"] -->|"mTLS / HTTPS"| G["API Gateway"]
    G -->|"Separate / internal TLS"| B["Spring-WS server"]
    A -.->|"WS-Security XML Signature"| B
    G -->|"Verified TLS peer identity"| ID["Identity mapping at boundary"]
    B -->|"Signature + PKIX + signed parts"| V["Message security validation"]
```

TLS authenticates the **hop peer**. XML Signature can protect SOAP parts across multiple hops, provided the right nodes are signed and verified. If the backend receives client identity forwarded by a gateway, secure that channel, strip spoofed headers, and enforce authorization—never trust an `X-Client-Cert` header sent directly by an Internet client.

## 8. Certificate Failures Commonly Missed by Happy-Path Tests

| Symptom | Likely Root Cause | What to Check |
| --- | --- | --- |
| Valid SOAP signature yet server rejects | Untrusted signer, wrong EKU/purpose, revoked, or missing signed parts | PKIX + policy + actual signed SOAP data |
| Unexpired leaf yet validation fails | Expired intermediate, wrong CA, `pathLen`, key usage | Full certification path |
| Root truststore name matches issuer yet fails | Missing right key/cert, wrong trust anchor, or algorithm constraint | Compare public keys/signatures/paths, not text names |
| Cert has `digitalSignature` yet rejected for TLS server | Missing `serverAuth` EKU / SAN / hostname match | TLS purpose and identity |
| Cert has `serverAuth` EKU yet XML signer rejected | SOAP signing policy differs from TLS server | SOAP signer EKU/KU/trust/partner identity |
| Self-signed cert signs payload | Signature math passes, trust fails | Trust anchor/pin policy |
| Client mTLS passes yet SOAP server rejects signature | mTLS and SOAP signer keys differ | WSS4J `Crypto` / WS-Security coverage |
| OCSP/CRL outage fails requests | Fail-closed revocation or expired cache | Responder/egress/availability policy |
| Certificate rollover causes outages | New cert not yet trusted/identity-mapped or stale cache | Update trust/pin + bounded overlap |
| Another partner under the same CA calls sensitive ops | Cert identity not bound to partner/tenant | Post-PKIX authorization |

Core takeaway: **never fix certificate errors by enabling "trust all", disabling hostname verification, or turning off XML Signature validation**. Pinpoint the exact failing layer and address its root cause.

## 9. Using Java PKIX APIs to Build Certification Paths

Java provides standard APIs for X.509 and PKIX:

| API | Role |
| --- | --- |
| `KeyStore` | Loads managed trust anchors and key entries |
| `CertificateFactory` | Parses X.509 certificates/CRLs and creates `CertPath` |
| `X509Certificate` | Reads validity dates, KU, EKU, SAN, and extensions |
| `X509CertSelector` | Identifies the target certificate when building a path |
| `PKIXBuilderParameters` | Trust anchors, candidate certificates, time, revocation, and path-building constraints |
| `CertStore` | Source of leaf/intermediate certificates and CRLs for path building |
| `CertPathBuilder` | Discovers a PKIX-compliant path from leaf to trust anchor |
| `CertPathValidator` | Validates a supplied `CertPath` under PKIX |
| `PKIXRevocationChecker` | Customizes CRL/OCSP checking on supported providers |
| `PKIXCertPathBuilderResult` | Result holding the certificate path, trust anchor, and policy tree/public key |

**Distinguish `build` from `validate`:** `CertPathBuilder` searches candidates for a valid path; `CertPathValidator` validates an ordered path you already have. A nice-looking `Subject` string never guarantees a valid path to an anchor.

### 9.1. Safely Loading a PKCS#12 Truststore

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;

public final class TrustStoreLoader {
    private TrustStoreLoader() { }

    public static KeyStore loadPkcs12(
            Path trustedStorePath, char[] password) throws Exception {
        KeyStore store = KeyStore.getInstance("PKCS12");
        try (InputStream input = Files.newInputStream(
                trustedStorePath)) {
            store.load(input, password);
        }
        return store;
    }
}
```

`trustedStorePath` must come from **managed configuration**, never a path extracted from a SOAP Body or HTTP request. `password` must come from a secret manager/safe input without hard-coding; clear the char array afterward when lifecycle permits. A truststore password protects container integrity/access—**it does not prove every certificate inside belongs to an authorized partner**.

If a truststore holds too many CAs and the app fails to bind partner identity, an unrelated certificate issued by one of those CAs can pass PKIX. That is an **overly broad trust policy**, not a PKIX algorithm bug.

### 9.2. Path Building Example with `CertPathBuilder` and Revocation Checking

```java
import java.security.GeneralSecurityException;
import java.security.KeyStore;
import java.security.cert.CertPathBuilder;
import java.security.cert.CertStore;
import java.security.cert.CollectionCertStoreParameters;
import java.security.cert.PKIXBuilderParameters;
import java.security.cert.PKIXCertPathBuilderResult;
import java.security.cert.X509CRL;
import java.security.cert.X509CertSelector;
import java.security.cert.X509Certificate;
import java.time.Clock;
import java.util.ArrayList;
import java.util.Collection;
import java.util.Date;
import java.util.List;

public final class PartnerCertificatePathBuilder {
    private PartnerCertificatePathBuilder() { }

    public static PKIXCertPathBuilderResult verifyPath(
            KeyStore trustedAnchors,
            X509Certificate leaf,
            Collection<X509Certificate> intermediates,
            Collection<X509CRL> trustedSourceCrls,
            Clock clock) throws GeneralSecurityException {

        X509CertSelector target = new X509CertSelector();
        target.setCertificate(leaf);

        PKIXBuilderParameters policy =
                new PKIXBuilderParameters(trustedAnchors, target);
        policy.setDate(Date.from(clock.instant()));

        List<Object> sources = new ArrayList<>();
        sources.add(leaf);
        sources.addAll(intermediates);
        sources.addAll(trustedSourceCrls);

        CertStore candidates = CertStore.getInstance(
                "Collection",
                new CollectionCertStoreParameters(sources));
        policy.addCertStore(candidates);

        // Important: never disable revocation just to make tests pass.
        // This lesson assumes provider + CRL/OCSP are configured
        // to verify every certificate per revocation policy.
        policy.setRevocationEnabled(true);

        CertPathBuilder builder =
                CertPathBuilder.getInstance("PKIX");
        return (PKIXCertPathBuilderResult) builder.build(policy);
    }
}
```

Explanation:

1. `trustedAnchors` contains **pre-selected** trust anchors; never build it by trusting an incoming `leaf`.
2. `X509CertSelector` targets the exact **leaf certificate** to evaluate.
3. `CertStore` supplies candidate intermediates and CRLs from **managed sources**; the builder selects a valid path from those candidates.
4. `setDate` fixes the evaluation timestamp; the clock must be trustworthy.
5. `setRevocationEnabled(true)` enforces revocation checking per configuration/provider. **Without reliable CRL/OCSP data, path building fails**, which is the expected fail-closed behavior when policy mandates revocation checks.
6. `PKIXCertPathBuilderResult` confirms path construction against PKIX parameters; it **does not prove** TLS hostname matching, business partner identity, XML signed parts, or the **application-specific EKU** required.

**Important boundary:** this snippet does not configure network fetching, OCSP/CRL trust policies, timeouts, certificate pinning, partner mapping, or security providers. Those must be configured and tested in the real system. When JSSE/TLS or WSS4J already handles certificates, prefer using **the stack's native certificate-validation pipeline** rather than adding a separate out-of-sync pipeline.

### 9.3. Inspecting the Result and Enforcing Purpose

After PKIX builds the path:

```java
PKIXCertPathBuilderResult pathResult =
        PartnerCertificatePathBuilder.verifyPath(
                trustStore,
                signingLeaf,
                intermediateCerts,
                crls,
                clock);

// Valid PKIX path found for the parameters above.
System.out.println(
        "Certification path certificates: "
        + pathResult.getCertPath().getCertificates().size());

// Next step: verify the leaf signer's purpose.
KeyUsagePolicy.requireDigitalSignature(signingLeaf);

// For a SOAP signer, check the CONTRACT's EKU OID if required.
// Do not assume serverAuth/clientAuth applies to every SOAP signer.
```

`trustStore`, `signingLeaf`, `intermediateCerts`, `crls`, and `clock` are created beforehand from trusted sources; this is an integration fragment, not a standalone `main` class. `getCertPath()` returns the certificate path **excluding the trust anchor itself**; inspect the anchor separately via `getTrustAnchor()`. Never use path length to determine partner identity.

### 9.4. Separate Checks for EKU and Certificate Identity

For a **TLS server certificate**, in addition to the PKIX path you need:

```java
// Under a strict TLS server security policy:
ExtendedKeyUsagePolicy.requireExtendedUsage(
        tlsServerLeaf,
        ExtendedKeyUsagePolicy.TLS_SERVER_AUTH);

// Hostname/SAN must be handled by JSSE TLS endpoint identification
// or an appropriate verified hostname checker.
```

For an **mTLS client certificate**, apply the client policy:

```java
ExtendedKeyUsagePolicy.requireExtendedUsage(
        tlsClientLeaf,
        ExtendedKeyUsagePolicy.TLS_CLIENT_AUTH);
```

The `requireExtendedUsage` examples enforce a policy requiring EKU presence. A TLS profile might allow absent EKUs when unconstrained, and real JSSE/TLS stacks enforce cipher-suite and authentication rules of their own. **Never replace the TLS stack's validator by calling only these two EKU helpers.**

### 9.5. Why Calling `certificate.verify(issuer.getPublicKey())` Alone Is Insufficient

`X509Certificate#verify(PublicKey)` checks only the **certificate signature** against the supplied public key. It does not:

- Build a complete PKIX path.
- Verify the issuer is a CA, `keyCertSign`, path length, or name constraints.
- Check leaf purpose/EKU.
- Anchor to an organization-trusted root.
- Check revocation or verify hostname/partner identity.
- Bind the certificate to SOAP signed parts or authorization.

Therefore use `CertPathBuilder`/`CertPathValidator` or the proper TLS/WSS4J trust processor instead of hand-rolling a `verify` loop.

## 10. `CertPathValidator` When You Already Have an Ordered Chain

If a partner or configuration supplies **an ordered `leaf -> intermediate(s)` chain** and you hold trusted anchors, Java can wrap it into a `CertPath` and validate it:

```java
import java.security.KeyStore;
import java.security.cert.CertPath;
import java.security.cert.CertPathValidator;
import java.security.cert.CertificateFactory;
import java.security.cert.PKIXParameters;
import java.security.cert.X509Certificate;
import java.time.Clock;
import java.util.Date;
import java.util.List;

public final class ProvidedChainValidator {
    private ProvidedChainValidator() { }

    public static void validate(
            List<X509Certificate> leafThenIntermediates,
            KeyStore trustedAnchors,
            Clock clock) throws Exception {

        CertificateFactory factory =
                CertificateFactory.getInstance("X.509");
        CertPath path = factory.generateCertPath(
                leafThenIntermediates);

        PKIXParameters policy =
                new PKIXParameters(trustedAnchors);
        policy.setDate(Date.from(clock.instant()));
        policy.setRevocationEnabled(true);

        CertPathValidator validator =
                CertPathValidator.getInstance("PKIX");
        validator.validate(path, policy);
    }
}
```

**Important note:** this example assumes the chain already provides enough material for the provider to validate, especially CRL/OCSP data when revocation is enabled. If extra certificate/CRL sources are needed, call `policy.addCertStore(...)` with managed sources and proper provider settings. When revocation data is missing, strict policy expects **rejection**; never remove `setRevocationEnabled(true)` to hide errors.

The chain passed to `generateCertPath` normally **omits the trust anchor**. Never append a self-supplied root from a message to the end of the path and treat it as trusted: trust comes strictly from the chosen `PKIXParameters`/`KeyStore`.

### 10.1. When to Use Builder vs Validator

| Problem | Appropriate API | Why |
| --- | --- | --- |
| Have a leaf and unordered/unknown set of intermediates | `CertPathBuilder` | Discovers a path matching trust anchors |
| Already have an ordered path with all intermediates | `CertPathValidator` | Validates the supplied path under PKIX |
| HTTPS server/mTLS certificate handled by JSSE | `TrustManager` / JSSE TLS stack | Performs chain + purpose/identity checks in TLS context |
| SOAP XML Signature handled by WSS4J | WSS4J `Crypto` / trust processor | Verifies signer in the message-security pipeline |

Common principle: **valid PKIX is only one part of authentication policy**. Systems must still verify partner/tenant, host identity, allowed operations, signed SOAP parts, and replay rules.

## 11. TLS Server: An Unexpired Certificate Still Must Match the Hostname

When a SOAP client POSTs to:

```text
https://soap.partner.example.org/services/orders
```

the TLS server certificate must satisfy chain, validity, KU/EKU, **and hostname identity**. DNS names are carried in `SubjectAlternativeName` (SAN).

**Examples:**

| Certificate SAN | Client Target URL | Typical Outcome |
| --- | --- | --- |
| `DNS:soap.partner.example.org` | `https://soap.partner.example.org` | Matches |
| `DNS:api.partner.example.org` | `https://soap.partner.example.org` | Mismatch |
| `DNS:*.partner.example.org` | `https://soap.partner.example.org` | May match per wildcard rules |
| `DNS:*.partner.example.org` | `https://a.b.partner.example.org` | Single-level wildcard mismatch per profile |
| `IP:203.0.113.20` | `https://203.0.113.20` | Requires matching IP SAN |

Never implement hostname matching via `certificate.getSubjectDN().getName().contains(host)`. Handle SANs, wildcards, IDNA, IP addresses, and TLS-profile name-matching rules properly.

### 11.1. JSSE Endpoint Identification

In Java TLS, **endpoint identification** must be enabled by the HTTP client/JSSE implementation or its configuration. On an application-managed JSSE socket, one approach is:

```java
import javax.net.ssl.SSLParameters;
import javax.net.ssl.SSLSocket;

void requireHttpsEndpointIdentity(SSLSocket socket) {
    SSLParameters parameters = socket.getSSLParameters();
    parameters.setEndpointIdentificationAlgorithm("HTTPS");
    socket.setSSLParameters(parameters);
}
```

This is a **fragment configuring an application-owned SSL socket prior to handshake**, not a full SOAP client example. With Spring-WS `WebServiceTemplate`, TLS is managed by `WebServiceMessageSender` and the HTTP client (JDK, Apache HttpClient, or another provider); configure truststores, hostname verification, and client certificates **on the real sender/TLS stack**. Do not assume the socket snippet above automatically covers every sender.

**Never disable hostname verification or install a trust-all `X509TrustManager`** to work around certificate errors. Doing so defeats MITM protection even if some SOAP operations also carry XML Signatures.

### 11.2. `soap:address`, Hostnames, and Certificates

In WSDL 1.1, `soap:address location` publishes the endpoint URL. If the WSDL advertises `https://internal-host:8443/soap` while production exposes `https://soap.partner.example.org/soap`, configure proper URL rewriting/public addresses. A certificate with SAN `soap.partner.example.org` is invalid when a client actually connects to `internal-host` and checks hostname matching against that host.

The root issue may be **WSDL address rewriting or reverse proxy configuration**, not a bad certificate. Still, **never fix it by skipping hostname checks**; fix the contract URL and proxy setup.

## 12. mTLS Client: Valid Certificate, Yet Which Partner Is Authorized?

When a Spring-WS server requires mTLS, the TLS termination point verifies the **client certificate**. Once chain/EKU/validity checks pass, the application must still map client identity:

```mermaid
flowchart TD
    H["TLS handshake + client certificate"] --> P{"PKIX & clientAuth purpose?"}
    P -->|No| R["TLS handshake rejected"]
    P -->|Yes| I["Verified client identity"]
    I --> A{"Partner/tenant/operation allowed?"}
    A -->|No| D["Authorization denied"]
    A -->|Yes| S["Process SOAP per policy"]
```

Examples:

- Partners A and B both hold certificates issued by the same Integration CA; only A may call `CancelOrder`. **B passing PKIX does not authorize B to cancel A's orders.**
- A TLS gateway authenticates the client, yet lacks a trusted identity channel to the backend; the backend must never trust a client-supplied `X-Client-Cert` HTTP header.
- A partner uses both old and new certs during rollover; identity mapping must accept both **within the approved window**, then retire the old cert.
- A `clientAuth` client certificate does not prove the SOAP Body was signed, because **mTLS protects only a single transport hop**.

### 12.1. Identity Mapping Must Avoid Naive Name Matching

Never use raw `CN` text as a sole identifier unless policy constrains the issuer and other attributes. Depending on PKI, use:

- Certificate fingerprint (exact certificate pin).
- Public key pin / SPKI fingerprint, paired with a clear key-rotation policy.
- Issuer + serial number, where issuer is PKIX-verified.
- PKI-issued SAN DNS/URI/otherName governed by organizational policy.
- Controlled full Subject DN profile, never a loose substring.

**A new certificate with the same Subject as an old certificate does not automatically inherit the same permissions.** Verify identity per agreed criteria tied to a governed partner registry.

## 13. WS-Security XML Signature: Signer Certificates Must Match Purpose

In Spring-WS, `Wss4jSecurityInterceptor` and Apache WSS4J verify SOAP signatures using X.509 certificates. Senders may attach `wsse:BinarySecurityToken` or `wsse:SecurityTokenReference` in the SOAP Header; the token's presence **never confers trust automatically**.

Conceptual flow:

```mermaid
flowchart TD
    M["SOAP Header: BinarySecurityToken + XML Signature"] --> X["WSS4J resolves signing certificate/key"]
    X --> S{"Signature digest + value valid?"}
    S -->|No| F["Reject / Security Fault"]
    S -->|Yes| C{"Certificate chain, date, purpose trusted?"}
    C -->|No| F
    C -->|Yes| B{"Body & required Headers really signed?"}
    B -->|No| F
    B -->|Yes| I{"Partner identity authorized?"}
    I -->|No| F
    I -->|Yes| E["@Endpoint may process"]
```

**Scope:** checking the signer certificate and checking signed SOAP parts are two independent barriers. A certificate passing PKIX/KU/EKU does not prove the sender signed `s:Body`; a valid Body signature does not prove the signer is authorized for that tenant.

### 13.1. Illustrative Spring-WS Bean for Signature Validation

```java
import org.apache.wss4j.common.crypto.Crypto;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

@Configuration
public class SoapSignatureValidationConfig {
    @Bean
    public Wss4jSecurityInterceptor inboundSignatureValidator(
            Crypto partnerSigningTrustCrypto) {

        Wss4jSecurityInterceptor interceptor =
                new Wss4jSecurityInterceptor();
        interceptor.setValidationActions("Timestamp Signature");
        interceptor.setValidationSignatureCrypto(
                partnerSigningTrustCrypto);
        return interceptor;
    }
}
```

This is a **partial configuration**, not a standalone program: you still need a `Crypto` bean backed by an appropriate **truststore/policy**, registration in `WsConfigurer#addInterceptors(...)` or equivalent framework wiring, error handling, and signed-parts enforcement. Package names and settings follow the illustrated Spring-WS/WSS4J line; verify APIs against your active version.

**Do not assume `setValidationActions("Timestamp Signature")` automatically checks every certificate purpose, revocation status, and required signed SOAP part.** Depending on your crypto provider and config, you may need extra controls to ensure:

- The signer certificate chains to the right trust anchors.
- `KeyUsage` and EKU match SOAP signing policy.
- Revocation checking is enabled and enforced properly.
- Identity/cert pin maps to an authorized partner.
- Signed `Body`, `Timestamp`, and SOAP Headers used for routing/authorization are actually covered.
- Timestamps are unexpired and anti-replay policy is active.

Spring-WS exception resolvers or JAXB schema validation **do not substitute for these checks**.

### 13.2. Do Not Confuse the Signer Certificate with TLS Certificates

A B2B SOAP client can involve:

```text
HTTPS connection:
  TLS server certificate -> host soap.partner.example.org
  mTLS client certificate  -> checkout-app gateway identity

SOAP message:
  WS-Security XML signing certificate -> partner-checkout signer
  Signature references -> SOAP Body, Timestamp, WS-A Action...
```

All three certificates can differ and be governed by **three distinct stores/crypto policies**. Never force them to match just because "they're all certificates", and never let passing TLS skip WS-Security signer trust checks.

### 13.3. A SOAP Signing Certificate Does Not Automatically Permit Encryption

`digitalSignature` and SOAP signing purpose do not mean a key may be used for decryption/key wrapping. When SOAP messages use WS-Security Encryption, use a **decryption key/certificate** aligned with the algorithm, policy, and private key access controls. Separate signing and decryption keys to limit blast radius upon key compromise.

## 14. Inspecting Certificates with CLI Tools in Controlled Environments

During operations, `keytool` and `openssl` help inspect metadata and chains for test or public certificates. **They are diagnostic tools**, not proof that production runtime uses the same truststore, purpose checks, or checkers.

### 14.1. Reading a Leaf Certificate

```bash
openssl x509 -in partner-leaf.pem -noout -subject -issuer -dates
openssl x509 -in partner-leaf.pem -noout -text
```

Fields to inspect: `Not Before`, `Not After`, `Basic Constraints`, `Key Usage`, `Extended Key Usage`, `Subject Alternative Name`, `Authority Key Identifier`, and `Subject Key Identifier`. Never conclude a cert is trusted just because `openssl x509 -text` prints syntactically valid metadata.

### 14.2. Verifying a TLS Server Path in Tests

```bash
openssl verify \
  -CAfile trusted-roots.pem \
  -untrusted partner-intermediates.pem \
  -purpose sslserver \
  -verify_hostname soap.partner.example.org \
  partner-server-leaf.pem
```

This command assumes a **test environment with trusted PEM files**. `-CAfile` sets anchors, `-untrusted` supplies candidate intermediates, `-purpose sslserver` checks OpenSSL's server purpose, and `-verify_hostname` checks host identity. Results reflect only this command's config and libraries; **they do not prove CRL/OCSP checks or Java application authorization policies**.

### 14.3. Inspecting a PKCS#12 Truststore with `keytool`

```bash
keytool -list -v -storetype PKCS12 -keystore partner-truststore.p12
```

Supply passwords through the tool's secure prompt; never pass secret passwords via shell history or CI logs. `keytool -list` reveals aliases, entry types, subjects/issuers/validity/extensions, yet **does not establish a SOAP connection** or prove WSS4J/JSSE beans actually load that store.

### 14.4. Checking Upcoming Expiration

```bash
# 2,592,000 seconds ≈ 30 days
openssl x509 -in partner-leaf.pem -noout -checkend 2592000
```

`-checkend` checks whether a leaf expires within a given window. In enterprise systems, track **intermediates, policy trust anchors, pinned certificates, and rollover dates**, not just one leaf file on disk. Alerts should report managed certificate aliases, purposes, and expiry dates without exposing sensitive keys/material.

### 14.5. Revocation Testing with OpenSSL Is Not Enabled by Default

Example with a verified test CRL:

```bash
openssl verify \
  -CAfile trusted-roots.pem \
  -untrusted partner-intermediates.pem \
  -crl_check \
  -CRLfile test-issuer-crl.pem \
  partner-leaf.pem
```

`-crl_check` here illustrates CRL checking within a limited scope; if policy requires checking the entire chain, supply all CRLs and use `-crl_check_all` per OpenSSL version and valid CRL data. **Never assume this single command covers OCSP, every intermediate's status, or all TLS/WS-Security constraints.**

## 15. Certificate Test Matrix

### 15.1. Trust Chain and CA Constraints

| Scenario | Expected |
| --- | --- |
| Leaf signed by valid intermediate, matching anchor | Passes chain check; still check purpose/identity |
| Leaf signed by CA absent from truststore | Rejected |
| Self-signed leaf not pinned/trusted | Rejected |
| Missing intermediate | Never auto-import leaf as anchor; path build fails without a trusted source |
| Intermediate has `BasicConstraints: CA=false` | Rejected as issuer |
| CA has KU without `keyCertSign` | Rejected from certifying subordinate certificates |
| `pathLenConstraint` violated | Rejected |
| CA name constraints violated | Rejected |
| Signature on a certificate tampered with | Rejected |
| Weak algorithm/key size outside baseline | Rejected |
| Root/trust anchor removed from truststore | Previously trusted certificate is no longer accepted |

### 15.2. Validity Period and Revocation Status

| Scenario | Expected |
| --- | --- |
| Leaf `NotBefore` in the future | Rejected |
| Leaf expired | Rejected |
| Intermediate expired | PKIX path rejected |
| Unexpired cert yet revoked | Rejected when policy checks revocation |
| CRL past `nextUpdate` | Stale CRL data not trusted |
| OCSP returns `revoked` | Rejected |
| OCSP returns `unknown` | Handled per policy, never treated as `good` |
| Revocation responder unavailable | Fail closed / soft fail per approved policy |
| System clock skew | Monitored/alerted; never loosen bounds unconditionally |
| Leaf nearing expiration | Alert triggered with rollover plan |
| Cert rollover between two leaves | New cert accepted in phase; old cert retired on schedule |

### 15.3. KeyUsage, EKU, SAN, and Partner Identity

| Case | Expected |
| --- | --- |
| TLS server cert lacks `serverAuth` where required | Rejected |
| mTLS client cert has only `serverAuth`, lacks `clientAuth` | Rejected |
| SOAP signer lacks `digitalSignature` under strict policy | Rejected |
| SOAP signer has `serverAuth` yet fails signer policy | Rejected |
| CA issuer lacks `keyCertSign` in KU extension | Rejected |
| TLS server SAN mismatches hostname | Handshake/endpoint identity fails |
| Valid cert belongs to partner B calling partner A's API | Authorization denies |
| Cert from valid CA yet signer unregistered | Identity mapping / pin policy rejects |
| Valid SOAP signing cert yet SOAP Body unsigned | Signed-parts enforcement rejects |
| Valid mTLS client cert yet bad SOAP token/signature | SOAP security rejects |
| Valid signing cert yet wrong encryption key | Decryption / security policy rejects |

### 15.4. Execution Tests, Not Just Metadata Checks

Proper certificate tests need **controlled test fixtures**:

1. Dedicated test PKI: test root CA, intermediates, and leaf certificates with explicit profiles.
2. Intentionally expired, not-yet-valid, revoked, or wrong-KU/EKU certificates.
3. Separate test truststores for TLS server, mTLS client, and WSS4J signer.
4. Real TLS test server with matching and mismatching hostnames/SANs.
5. SOAP requests signed by test keys with complete or intentionally incomplete signed Body/Headers.
6. Spy/mocked business services proving **rejection occurs before any side effects** when certificate, signature, or security fails.

Never put **production private keys** in test resources or CI logs. Generate test keys with test PKI tooling under test-only access controls; never deploy self-signed certs to production just "to get the app running".

### 15.5. Test Layering in Spring-WS

Different test tools verify **different boundaries**:

| Tool | What to Test | Cannot Prove Alone |
| --- | --- | --- |
| JUnit + Java `CertPathBuilder`/`CertPathValidator` | PKIX, validity, KU/EKU against PKI fixtures | Real TLS hostname, SOAP signed parts |
| `MockWebServiceClient` | Server WS-Security interceptor rejects requests signed with bad certs in test context | Real TLS/mTLS handshakes |
| `MockWebServiceServer` | SOAP client sends right message/headers and handles mock responses | HTTP sender trusts real prod endpoint CA/cert |
| HTTP/TLS integration test | Truststore, hostname/SAN, mTLS, and real request routing | Automatically proves every SOAP Body/Header is signed |
| WSS4J SOAP contract test | Signer trust, signature verification, signed Body/Headers, and Faults | Business authorization unless role/tenant tested |

A high-value test sends a **request properly signed with partner B's key (valid CA chain) attempting to read A's resource**. It passes only when authentication accepts *B's identity* and authorization **denies B's access**. Conversely, an untrusted signer certificate must fail immediately at the security layer without side effects.

When writing `MockWebServiceClient` tests, do not merely assert "server returned a SOAP Fault"; use a spy/mocked business service to prove the endpoint **never executed** after WSS4J/PKIX rejected the request. With `MockWebServiceServer`, never conclude TLS works from a marshalling test alone: mocks never handshake with real certificates.

## 16. Certificate Lifecycle in Enterprise Integrations

Certificates always have finite lifetimes. A stable integration can suddenly fail across the board when a leaf or intermediate expires or a partner rotates keys.

### 16.1. Management Milestones to Track

| Milestone | Actions |
| --- | --- |
| Partner onboarding | Verify cert origin/issuer/profile; register identity and trust/pin |
| Receiving initial chain | Validate PKIX, KU, EKU, SAN, and revocation policy |
| Before `NotAfter` | Early alerts, request renewal, validate new chain |
| Rollover window | Allow old/new certs in a controlled window; test bidirectional SOAP |
| After new cert stabilizes | Retire old cert/pin on schedule; audit logs |
| Private key compromise | Revoke/quarantine, disable mapping/pin, emergency rotation |
| CA/algorithm deprecation | Update trust anchors, cipher/security policies, and contracts |

### 16.2. Example: Rotating a SOAP Signing Certificate

```mermaid
flowchart TD
    O["Partner announces new signing cert"] --> V["Verify announcement over trusted channel"]
    V --> C["Validate PKIX, dates, KU/EKU, identity, pin"]
    C --> T["Deploy versioned trust/partner mapping update"]
    T --> X["Test messages signed with old & new certs"]
    X --> P["Deploy across rollover window"]
    P --> M["Monitor signature failures & trust errors"]
    M --> R["Retire old cert, finalize policy"]
```

When renewing a leaf while **keeping the same public key**, certificate pins and key pins behave differently. If pinning the **full certificate fingerprint**, the new leaf must be allowlisted; if pinning the **public key/SPKI**, key-preserving renewal still matches the old pin yet prolongs exposure of one key. Choose based on risk and private-key rotation mandates, not operational convenience alone.

### 16.3. Avoid Blind "Trust on First Use"

An application that accepts a cert from a SOAP Header on first contact and saves it as trusted for future calls can be **hijacked by an attacker on the very first call** if onboarding is unauthenticated. If TOFU is ever needed in a specialized context, it must be a governed architectural decision with out-of-band verification and recovery plans—**never the default for financial/B2B services**.

## 17. SOAP Faults, Logging, and Investigating Certificate Failures

When certificate validation fails, never return raw Java/PKIX stack traces or truststore internals to the SOAP client.

| Internal Failure | Suggested Public SOAP Fault | Keep Private |
| --- | --- | --- |
| Untrusted certificate chain | `Security validation failed` | Trust anchor and path-building diagnostics |
| Expired certificate | Contract security error | Subject/issuer/serial, expiry dates in controlled logs |
| Wrong purpose/EKU | Contract auth/security error | Expected OID vs actual OID |
| Revoked certificate | Auth/security error | CRL/OCSP responder and verification output |
| TLS hostname mismatch | Usually TLS/transport error, **not necessarily a SOAP Fault** | Hostname, SAN, and TLS stack diagnostics |
| Valid signer cert yet Body unsigned | `Required security protection missing` | Signed-parts policy and verified references |
| Valid partner cert yet unauthorized | `Access denied` or non-disclosing error | Partner principal/tenant/business authorization |
| Misconfigured truststore/keystore | Safe server error / fail startup | Internal paths/secret access/trust policy configuration |

**Never expose publicly:** private key aliases, keystore passwords, truststore paths, unnecessary raw certificate chains, internal CRL/OCSP URLs, security library details, or stack traces.

An internal structured log might record:

```text
time=2026-11-27T03:15:00Z
correlationId=req-2026-714
operation=GetOrder
securityStage=CERTIFICATE_PURPOSE
partnerAlias=partner-A
result=DENY
```

This is an **illustrative structured log sample**, not emitted live data. Use standardized correlation IDs, restrict log access, strip PII/secrets, and enforce log retention. Never log raw certificates or private keys just because a security failure is hard to debug.

### 17.1. Why Do TLS Failures Produce No SOAP Fault?

The TLS handshake happens **before** SOAP bytes ever reach `MessageDispatcherServlet`. If JSSE rejects a certificate or hostname, the client sees an `SSLHandshakeException` or transport error with no SOAP Envelope. When a SOAP signing certificate fails **after TLS succeeds**, WSS4J can return a SOAP security Fault per configuration. Diagnostics must separate these two stages.

### 17.2. Do Not Use "Retry" to Fix Certificate Failures

Expired certificates, wrong EKUs, and untrusted issuers are **configuration/trust failures**; immediate retries will never make the certificate valid. When an OCSP/CRL responder is unavailable, fail-closed policy can fail multiple requests; handle this via approved operational/availability controls rather than altering TLS trust or disabling revocation mid-outage.

## 18. Spring-WS Application Checklist

1. **Identify each certificate's role:** HTTPS server, mTLS client, SOAP signer, XML decryption, or CA.
2. **Never accept a certificate merely because it parses or has a matching `SignatureValue`.**
3. **Build/validate a PKIX path** to relying-party-approved trust anchors; never auto-trust attached certificates.
4. **Check `NotBefore`/`NotAfter`** across the leaf and certification path; manage trust anchor lifecycles separately.
5. **Enforce `BasicConstraints`, `keyCertSign`, `pathLen`, and name constraints** for CAs per PKIX.
6. **Enforce `KeyUsage` and EKU per role**; TLS `serverAuth` is not automatically mTLS `clientAuth` or SOAP signing authority.
7. **Enable and test revocation** per policy: CRL/OCSP, availability, caching, and fail-open/fail-closed behavior.
8. **Verify identity separately:** TLS hostname/SAN, business partner/tenant/operation; PKIX trust does not imply authorization.
9. **Separate truststores from private-key keystores by purpose**; load secrets from a managed vault, never log or commit them.
10. **In Spring-WS/WSS4J, verify signed SOAP parts after trusting the signer**; a valid cert does not guarantee Body, Timestamp, or Action were signed.
11. **Never bypass TLS identity or WSS4J verification** to silence transient failures.
12. **Test negative certificate cases and rollovers** before release; monitor expirations, CA changes, and security failures.
13. **Never leak internal details in SOAP Faults**, and distinguish TLS errors from SOAP security Faults.
14. **QA both client and server:** client validates response signers when required; server validates inbound signers and business permissions.

## 19. Self-Check Exercises

**Q1.** A certificate's `NotAfter` is six months away. Can you conclude it is trusted and safe?

**Answer:** No. You must build a path to a trusted anchor, check `NotBefore`, KU/EKU, revocation, algorithms, and identity/authorization for the intended purpose.

**Q2.** A leaf certificate's `Issuer` name matches a CA in the truststore, yet the leaf signature does not verify with the CA's public key. Should it be accepted?

**Answer:** No. PKIX requires verifying certificate signatures and all constraints, not merely matching `Issuer`/`Subject` text.

**Q3.** Does `X509Certificate#checkValidity()` check revocation and `KeyUsage`?

**Answer:** No. It checks only the certificate's dates at the requested time. Revocation, PKIX, KU/EKU, and identity are separate checks.

**Q4.** An intermediate has `BasicConstraints: CA=false`, yet its public key verifies the leaf signature. Is it valid as an issuer?

**Answer:** No. `BasicConstraints` prohibits it from acting as a CA; PKIX must reject this chain.

**Q5.** A TLS server certificate has EKU `clientAuth` without `serverAuth`, in a profile requiring `serverAuth`. Is it accepted?

**Answer:** No. The certificate's purpose does not match the TLS server role.

**Q6.** A certificate has `KeyUsage.digitalSignature=true`. Can it sign SOAP requests for every partner and tenant?

**Answer:** No. You still need to verify the trust chain, contract-required signer EKU, and partner/operation/tenant authorization.

**Q7.** A SOAP request carries a valid XML Signature with a self-signed leaf cert created by an attacker. How must it be handled?

**Answer:** Reject it unless that cert/public key is explicitly approved as trusted per policy. A valid signature only proves possession of that key, not partner authenticity.

**Q8.** Does WSS4J `setValidationActions("Timestamp Signature")` automatically prove the signer cert is unrevoked and the SOAP Body is signed?

**Answer:** Not conclusively. You must verify revocation/crypto provider configuration and signed-parts enforcement on the actual Body/Headers, backed by negative tests.

**Q9.** A PKIX-trusted certificate belongs to partner B, yet the SOAP Body requests reading A's data. Should it be allowed?

**Answer:** No. Certificate trust does not grant business permissions. Identity binding and authorization must restrict tenant, resource, and operation.

**Q10.** An HTTPS server certificate is valid and unexpired, yet its SAN omits the hostname the client is calling. What is the right fix?

**Answer:** Fix the endpoint URL/hostname or the certificate SAN per contract; never disable hostname verification.

**Q11.** A truststore holds a root CA. Can you assume Java PKIX always checks that root certificate's `NotAfter` the same way as an intermediate?

**Answer:** No. Trust anchors represent trust configuration and follow different semantics from path certificates; root/anchor lifecycles must be managed separately.

**Q12.** A CRL/OCSP responder is unreachable. Should the system disable revocation checks to reduce production errors?

**Answer:** Never unilaterally. Fail-closed vs soft-fail behavior must be pre-defined and approved, with monitoring and availability/cache controls.

**Q13.** A `serverAuth` certificate is used to sign the SOAP Body. Is its EKU automatically suitable just because SOAP runs over HTTPS?

**Answer:** No. TLS server certificates and SOAP signing certificates serve different roles; check SOAP signer purpose per policy and `digitalSignature` KU.

**Q14.** During certificate rotation, the partner's new cert has the exact same Subject DN as the old cert. Should the system auto-trust it without onboarding?

**Answer:** No. Validate the chain/trust, certificate identity/pin, and partner permissions through a verified rollover workflow.

**Q15.** Why can `openssl verify` pass while `WebServiceTemplate` in production still fails?

**Answer:** Runtime may use a different truststore, hostname/URL, TLS provider/cipher policy, or certificate chain, or the SOAP layer may enforce separate WS-Security signature/purpose checks. Inspect the actual sender and WSS4J configuration.

**Q16.** When PKIX validation fails, should the SOAP Fault return the path to `partner-truststore.p12` and full exception details so the client can self-debug?

**Answer:** No. Return a safe public security error with a correlation ID; record detailed diagnostics in protected, secret-redacted internal logs.

## Key Takeaways

- **An X.509 certificate is trusted only within a specific context** when its PKIX path reaches an approved trust anchor, validity/revocation pass, and purpose and identity match.
- **`NotBefore` and `NotAfter` are necessary but insufficient.** `checkValidity` does not replace PKIX, revocation, KU/EKU, or authorization.
- **`BasicConstraints`/`keyCertSign`/`pathLenConstraint` govern CAs; `KeyUsage` governs cryptographic operations; `ExtendedKeyUsage` governs application purposes.** Never conflate them.
- **TLS `serverAuth`, mTLS `clientAuth`, and WS-Security SOAP signing are distinct purposes.** There is no single universal SOAP-signing EKU across all contracts.
- **A trusted certificate chain does not guarantee the right hostname or authorized partner.** TLS requires SAN/endpoint identity; business logic requires partner identity mapping and authorization.
- **CRL/OCSP requires an explicit policy**, covering network failures, caching, and `revoked`/`unknown` states; having a truststore does not mean revocation is active.
- **Spring-WS/WSS4J must also verify the XML Signature and signed SOAP parts.** A valid signer certificate does not guarantee the SOAP Body or Headers were signed.
- **Never arbitrarily disable hostname verification, trust validation, or revocation.** Test negative certificate cases and manage rollovers before going to production.
