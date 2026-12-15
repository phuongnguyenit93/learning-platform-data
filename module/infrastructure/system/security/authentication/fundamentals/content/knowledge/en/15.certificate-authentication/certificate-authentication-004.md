# Certificate Chain — Digital Certificate Chains

## 1. What is a certificate chain?

A **certificate chain** (digital certificate chain) is the path linking X.509 certificates from the end-entity certificate being verified to a **trust anchor** configured and accepted by the verifier. Each certificate along the path is typically issued by a CA and signed with the parent CA's private key. The verifier uses the corresponding public key to verify the signature and path conditions.

A certificate chain typically takes the form:

```text
Leaf / End-entity certificate
        |
        | signed by Intermediate CA
        v
Intermediate CA certificate
        |
        | signed by Root CA or higher-level CA
        v
Root CA / Trust Anchor
```

For example: a browser visits https://shop.example.com. The server sends the hostname's TLS certificate along with the required intermediate certificates. The browser builds a path from the server certificate to a root CA already in the OS/browser trust store. Only if the path is valid, the hostname matches, and other TLS checks pass does the browser have a basis to trust that the peer is presenting a valid certificate for that domain.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, certificate chains are foundational to certificate-based authentication, TLS and mutual TLS (mTLS), workload authentication, tokens, and trust boundaries between services. A certificate is only part of the evidence: the system must also verify the chain, expected identity, revocation status, and proof that the private key holder genuinely controls that key.

### Learning objectives

After this lesson, learners will be able to:

- Distinguish leaf certificates, intermediate CAs, root CAs, and trust anchors.
- Describe how an X.509 certification path is built and validated.
- Explain why a valid CA signature alone is not enough to trust a certificate.
- Distinguish certificate chain validation from hostname/identity verification and proof-of-possession.
- Understand the role of trust stores, CAs, CRLs, OCSP, and certificate lifecycles.
- Apply certificate chains to TLS server authentication, client certificates, and mTLS.
- Identify misconfigurations in chains, trust anchors, EKU, SAN, revocation, and private key management.

## 2. Components in a certificate chain

### 2.1. Leaf certificate — end-entity certificate

The leaf certificate (also called the end-entity certificate) typically represents the server, user, device, or workload to be authenticated. It contains the public key and CA-signed attributes, such as:

- Subject and Subject Alternative Name (SAN).
- Issuer — the CA that issued the certificate.
- Serial number.
- Validity start and end times: notBefore and notAfter.
- Public key and key algorithm.
- Key Usage and Extended Key Usage (EKU).
- Relevant extensions and certificate policies.

The leaf certificate **does not contain the private key**. The private key is protected by its owner and used to prove control in protocols like TLS.

### 2.2. Intermediate CA

An intermediate CA is a CA authorized by a higher-level CA to issue certificates. Intermediates help separate issuance operations: the root CA can be kept offline or strictly protected, while intermediate CAs handle day-to-day certificate issuance.

An intermediate CA certificate needs appropriate CA attributes, for example:

- Basic Constraints indicating the certificate is allowed to act as a CA (CA:TRUE).
- Key Usage permitting certificate signing (keyCertSign) and CRL signing (cRLSign) when needed.
- pathLenConstraint, Name Constraints, or CA policies if applied.

Not every certificate signed by a CA has the authority to sign other certificates. If a leaf certificate is used as a CA or an intermediate lacks proper authority, the path must be rejected.

### 2.3. Root CA and trust anchor

A root CA is typically the CA at the top of a PKI hierarchy. Root certificates are usually self-signed, yet **self-signed does not mean trustworthy**. A verifier trusts a root because its public key/certificate was installed or configured through a trusted channel: the trust store of the operating system, browser, device, application, or organization.

In the PKIX model, a trust anchor is the point where path validation terminates. A trust anchor may be represented as a certificate or trusted key information depending on the implementation; not every trust anchor has to be a self-signed root certificate in the exact same format.

**Control over the trust store is control over the trust boundary.** If an untrusted root is added to the trust store, the system may accept certificates issued by that CA.

### Component comparison

| Component | Role | Allowed to sign other certificates? |
|---|---|---|
| Leaf / end-entity | Represents server, client, user, device, or workload | Normally no |
| Intermediate CA | Issues leaf or subordinate CA certificates per delegated authority | Yes, if permitted by Basic Constraints and Key Usage |
| Root CA | Root of a PKI hierarchy | May sign intermediates; trust is based on being configured as a trust anchor |
| Trust anchor | Trust point configured by the verifier | Termination point of path validation, not necessarily a conventional self-signed certificate |

## 3. How is a certificate chain built?

Upon receiving a leaf certificate, the verifier must find a matching issuer for it, then continue finding the issuer of each intermediate until reaching an accepted trust anchor. Path building can use information such as:

- Issuer and Subject Distinguished Name (DN).
- Authority Key Identifier (AKI) and Subject Key Identifier (SKI).
- Signatures on the certificates.
- Intermediate certificates sent in the TLS handshake.
- Intermediates available in cache or fetched from policy-permitted distribution sources.
- Alternative paths caused by cross-signing or multiple issuing CAs.

Example chain sent by a server:

```text
1. shop.example.com              (leaf)
2. Example TLS Issuing CA 02     (intermediate)
3. [may be omitted] Example Root CA (trust anchor)
```

In TLS, the server typically sends the leaf along with required intermediates; the root is usually omitted because the client must already hold the trust anchor in its trust store. A server sending a root certificate **does not cause the client to automatically trust that root**. The client must rely on its local trust store/policy.

### Path diagram

```mermaid
flowchart TD
    L["Leaf certificate: api.example.com"] --> I["Intermediate CA: Example Issuing CA"]
    I --> R["Root CA certificate / Trust Anchor"]
    R --> T["Configured trust store"]
    L --> V["Verifier validates path and policy"]
    I --> V
    R --> V
    T --> V
    V --> D{"Path valid and identity matches?"}
    D -->|Yes| A["Continue TLS / authentication"]
    D -->|No| X["Reject connection"]
```

The diagram is a simplified model. In practice, a path builder may discover multiple distinct paths involving multiple intermediates or cross-signed certificates. One leaf may yield more than one path; the verifier selects a path that satisfies the trust store and current policy.

### Path building and path validation are two distinct tasks

- **Path building:** finding a sequence of certificates with matching issuer/subject relationships and signatures that links the leaf to a trust anchor.
- **Path validation:** verifying whether the built path is valid under PKIX rules and the verifier's policy.

Finding a chain with matching signatures does not mean the chain is accepted. Path validation must also evaluate expiration, CA constraints, key usage, algorithms, policies, and revocation as required.

## 4. What must the verifier check?

Never check only that "the leaf signature was validly signed by a CA." Full certificate chain verification must evaluate the following groups of conditions:

### 4.1. Trust anchor and path

- The path terminates at a trust anchor present in the configured trust store/policy.
- Each certificate's signature is verified using its corresponding issuer's public key.
- Issuer/subject relationships and key identifiers align.
- Intermediates have CA authority, keyCertSign, and satisfy path limits.
- No intermediate CA violates pathLenConstraint, Name Constraints, or related policies.

### 4.2. Validity period

Every certificate in the path must fall between notBefore and notAfter at verification time per policy. Server/client clocks must be synchronized; clock skew can cause valid certificates to appear not yet valid or expired.

Do not check only the leaf and ignore intermediates. An expired intermediate CA will cause path validation to fail even if the leaf certificate is still within its validity window.

### 4.3. Key Usage and Extended Key Usage

Certificates must be used for their intended purpose:

- TLS servers typically require EKU serverAuth.
- TLS client certificates typically require EKU clientAuth.
- CA certificates require appropriate flags/usages to sign other certificates.

A certificate valid for client authentication is not implicitly accepted as a server certificate. The verifier must enforce intended usage and application policy.

### 4.4. Expected identity: SAN and hostname

A valid certificate chain only indicates that the certificate can be trusted under the configured PKI. When authenticating a TLS server, the client must also verify that **the hostname it intends to connect to** matches an identity in the SAN.

For example, a certificate issued by a trusted CA for api.internal.example does not prove the server serving payroll.example.com is legitimate. If the hostname mismatches, the client must reject per policy.

For TLS servers, modern hostname verification relies on Subject Alternative Name (SAN); do not rely on the legacy Common Name (CN) as a general substitute. For client or workload certificates, the system needs explicit identity mapping rules from SAN/URI/DNS name/subject or managed attributes to an account/service ID. Never use an arbitrary CN string as access privileges.

### 4.5. Algorithms and cryptographic strength

The verifier must enforce algorithm constraints on:

- Certificate signatures (e.g., hash/signature algorithms).
- Key sizes and key types.
- Key exchange or signature algorithms in the TLS handshake.
- Weak or policy-deprecated algorithms.

A chain with mathematically valid signatures that uses a prohibited algorithm may still need to be rejected.

### 4.6. Certificate policies and extensions

In PKIs with specific requirements, the verifier may need to validate Certificate Policies, Policy Constraints, Name Constraints, Critical Extensions, and related extensions. An unrecognized critical extension or one the verifier cannot properly process must cause the certificate to be rejected per standard rules rather than ignored.

### 4.7. Revocation status

A certificate can be revoked by the CA before expiration—for example, if the private key is compromised, the certificate was mis-issued, or the subject is no longer permitted to use it. The verifier can check:

- **CRL (Certificate Revocation List):** list of revoked certificate serial numbers issued by the CA.
- **OCSP (Online Certificate Status Protocol):** querying certificate status from an OCSP responder.
- **OCSP stapling:** server attaches a signed OCSP response so the client does not have to query directly in certain TLS flows.

Freshness, signature, validity window, and source of revocation data must be evaluated. The system must explicitly define how to handle unreachable status services: fail closed/hard-fail or conditional acceptance/soft-fail. The choice depends on risk, availability, and policy; soft-fail may improve connectivity but reduces the ability to detect revoked certificates.

### Summary verification table

| Verification group | Question |
|---|---|
| Trust | Does it chain to a configured trust anchor? |
| Signature | Is every certificate's signature valid? |
| Path constraints | Do intermediates have CA authority and satisfy path/name constraints? |
| Time | Are all required certificates valid at verification time? |
| Usage | Do Key Usage/EKU permit the current purpose? |
| Identity | Does SAN match the expected hostname or workload identity? |
| Algorithm | Do algorithms and key lengths comply with policy? |
| Revocation | Is revocation data sufficiently fresh and is fallback behavior defined when the responder is unavailable? |
| Proof of possession | Did the connecting party prove holding the corresponding private key? |

## 5. Certificate chains in TLS server authentication

When a browser connects over HTTPS, the TLS server sends its certificate and required intermediates during the handshake. The client generally performs:

1. Receive the certificate list from the server.
2. Build a path to a configured trust anchor.
3. Validate the path, signatures, validity periods, usage, extensions, and revocation status per policy.
4. Check that the SAN matches the hostname requested by the user.
5. Verify that the server proved control of the corresponding private key in the TLS handshake.
6. Complete remaining TLS checks before protecting application data.

In TLS 1.3, the server uses the CertificateVerify message to sign the handshake transcript with the private key corresponding to its certificate. This proves the server controls the private key and binds that proof to the current handshake. Merely sending a certificate file is insufficient to prove control of the private key.

### Valid certificate but wrong hostname

Suppose a server sends a certificate chain leading to a browser-trusted root CA, but the leaf certificate only has SAN login.example.net while the client is visiting login.example.com. The path may be valid, yet the server identity does not match. The client must reject the connection on hostname verification.

### Matching hostname but untrusted chain

A certificate has SAN login.example.com and is unexpired, but was signed by a private CA not yet installed in the client's trust store. If the application has not been configured to trust that CA through a trusted administrative channel, the client has no basis to accept the chain.

These two examples demonstrate that **path validation and identity matching are separate steps, both of which are necessary**.

## 6. Certificate chains in client authentication and mTLS

In mutual TLS, both server and client can present certificates:

- Server sends its chain so the client can authenticate the server.
- Server requests a client certificate.
- Client sends its certificate chain and proves private key possession via a signature in the handshake.
- Server builds and validates the client's chain against the trust store dedicated to client authentication.
- Server checks clientAuth EKU, status, SAN/identity mapping, and authorization policy.

```mermaid
sequenceDiagram
    participant C as Client / workload
    participant S as Server / API
    C->>S: ClientHello
    S-->>C: CertificateRequest (if client certificate required)
    S-->>C: Server Certificate + intermediate chain
    S-->>C: CertificateVerify + Finished
    C->>C: Verify server chain and hostname
    C->>S: Client Certificate + chain
    C->>S: CertificateVerify + Finished with client private key
    S->>S: Verify client chain, EKU, status, and identity
    S-->>C: Complete TLS if policy passes
```

This is a conceptual description; exact order and messages depend on TLS version and handshake. In TLS 1.3, the client certificate is sent after the server's CertificateRequest, and the client sends CertificateVerify to prove private key possession.

### mTLS does not automatically determine business permissions

Suppose orders-service has a client certificate issued to the billing-worker workload. payments-api validates the chain and recognizes the caller as that workload. This does not mean billing-worker has permission to refund every transaction. The API still requires authorization based on service identity, scope, tenant, transaction, and action.

A client certificate also does not inherently prove which end user is acting. If a workload acts on behalf of a user, the system must pass user context via a verified token/delegation and keep the two identities separate:

- **Workload identity:** which service opened the mTLS connection?
- **User identity:** which user is being represented, and how were they authenticated?

### TLS termination at a proxy

If mTLS terminates at an API gateway/reverse proxy, the backend does not directly verify the client's original certificate. The backend can only trust identity information forwarded by the proxy when:

- The backend accepts connections only from authenticated proxies restricted at the network layer.
- The proxy validates the chain and maps identity per policy.
- The proxy strips client-supplied identity headers and sets the trusted header.
- The proxy-to-backend connection is protected, potentially with dedicated mTLS.
- The backend does not treat a single header as identity without an appropriate trust boundary and safeguards.

## 7. Trust stores and CA governance

A trust store is the collection of trust anchors that an application or environment uses to validate certificate chains. Trust stores may come from the operating system, runtime, browser, device, or application-specific configuration.

### Public trust stores and internal PKI

| Model | Characteristics | Risks/governance |
|---|---|---|
| Public Web PKI | Browsers/OS trust a set of root CAs governed by root programs | Must comply with issuance policies, audits, and ecosystem requirements |
| Private PKI | Organization operates root/intermediate CAs for internal domains, devices, and workloads | Must securely distribute trust anchors, manage CA keys, issuance, revocation, and auditing |
| Application-specific trust store | Application trusts only a dedicated set of CAs/anchors | Narrower trust scope, but requires consistent updates, rotation, and deployment |

Never add a root CA to a trust store just because a connection is failing. Installing a new root may allow that CA to issue certificates accepted by many applications. Verify the CA's fingerprint/distribution channel, purpose, scope, and owner before trusting it.

### Protecting CA private keys

CA private keys are extremely high-value assets: if compromised, an attacker can issue fraudulent certificates within the trusted scope of the CA. Typical controls include:

- Keeping the root CA offline or inside a protected environment/HSM when architecture permits.
- Restricting issuance permissions, separating duties, and requiring approvals.
- Using immutable auditing or issuance/revocation logging mechanisms.
- Protecting backups, recovery procedures, and key access permissions.
- Scoping intermediate CAs by purpose, namespace, domain, or certificate type.
- Monitoring anomalous activity and having an incident response plan for CA/key compromise.

### Cross-signing and multiple paths

An intermediate or root may be cross-signed by another CA to support compatibility across trust ecosystems. Consequently, the same leaf can have multiple paths to different trust anchors. Clients with different trust stores may build different paths and reach different outcomes.

When debugging certificate errors, inspect the **entire chain sent by the server, the client's actual trust store, the path selected by the path builder, and the validation policy**, rather than looking only at the leaf certificate.

## 8. CRL, OCSP, and revocation strategies

Certificates usually have finite lifetimes, but a security event may require revoking one prior to expiration:

- Private key lost or copied.
- Certificate issued with wrong hostname, user, or workload.
- Device/workload decommissioned from the organization.
- Intermediate CA compromised or no longer trusted.
- Subject's privileges changed and the certificate is no longer appropriate.

### CRL

The CA publishes a Certificate Revocation List containing serial numbers of revoked certificates, along with timestamps and a signature. The verifier must verify the CRL signature, issuer, update window, and certificate status. Large CRLs or slow updates can create performance and freshness issues.

### OCSP

OCSP allows querying the status of a specific certificate. The verifier must validate the response signature, authorized responder, serial number, and response validity window. OCSP stapling lets the server send the signed response alongside the handshake, reducing direct client queries to the responder.

### Hard-fail or soft-fail?

- **Hard-fail:** reject if revocation status cannot be verified. Appropriate for certain high-risk systems, though responder/network outages can disrupt service availability.
- **Soft-fail:** proceed under permitted conditions if status cannot be retrieved. Can improve availability, but opens a window where revoked certificates are accepted.

Policy must specify certificate types, risk levels, caching capabilities, maximum acceptable staleness, and procedures when responders are unavailable. Do not default to soft-fail for all certificates or hard-fail without an operational plan.

### Revoking roots/intermediates

If an intermediate CA is compromised, revoking known leaf certificates may not be sufficient. The organization may need to remove the intermediate from the trust path or update trust stores/policies. If a root CA is compromised, the response scope is even larger: replacing trust anchors, reissuing certificates, and coordinating updates across all clients trusting that root.

## 9. Certificate lifecycle

A certificate chain is only as trustworthy as the processes issuing and managing the certificates within it.

```mermaid
flowchart TD
    A["Generate key pair and request certificate"] --> B["CA verifies request / identity"]
    B --> C["Issue leaf certificate"]
    C --> D["Distribute and install chain"]
    D --> E["Use in TLS / mTLS"]
    E --> F{"Still valid and trusted?"}
    F -->|Yes| E
    F -->|Expiring soon| G["Renew / rotate key per policy"]
    F -->|Compromised or mis-issued| H["Revoke and investigate"]
    G --> C
    H --> I["Update trust/revocation and replace credential"]
```

Stages:

1. **Key generation:** create the key pair in a suitable environment; the private key is not sent to the CA in a client-generated key pair model.
2. **Enrollment/CSR:** requester creates a Certificate Signing Request (CSR) and proves authority to request the certificate per policy.
3. **Identity validation:** the CA or registration authority verifies the domain, workload, user, device, or organization according to certificate type.
4. **Issuance:** the CA issues the certificate with appropriate SAN, Key Usage, EKU, validity period, and extensions.
5. **Deployment:** install the leaf and intermediate chain, protect the private key, and configure server/client.
6. **Monitoring:** track expiration, handshake errors, certificate changes, revocation, and CA activity.
7. **Renewal/rotation:** issue a new certificate before expiration; rotate keys periodically or on risk events.
8. **Revocation/retirement:** revoke upon compromise, mis-issuance, or decommissioning; remove keys and trust configurations per procedure.

### Automating issuance and renewal

For public TLS server certificates, ACME can automate proving domain control and renewal. For private PKI, organizations can use workload identities, internal CAs, or automated certificate issuance systems. Automation prevents certificate expirations caused by manual processes, but ACME client or issuance agent credentials/permissions must be protected, domains restricted, and changes monitored.

### Private keys must be protected separately

Certificates are generally public data; private keys are the secrets requiring protection. Never commit private keys to repositories, container images, tickets, or logs. Use HSMs, TPMs, keystores, or secret managers depending on workload capabilities. When a key is compromised, simply revoking the certificate is insufficient if an attacker can still use the key in a protocol that ignores revocation; the key must be replaced and every system trusting that certificate evaluated.

## 10. Java configuration example using a trust store

The following Java snippet illustrates configuring an SSLContext so an application uses a dedicated trust store for HTTPS connections. The trust store must be distributed via a trusted administrative channel and contain the exact required CAs/anchors:

```java
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;
import javax.net.ssl.HttpsURLConnection;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;

char[] trustStorePassword = obtainPasswordFromSecretManager();

KeyStore trustStore = KeyStore.getInstance("PKCS12");
try (InputStream input = Files.newInputStream(Path.of("app-truststore.p12"))) {
    trustStore.load(input, trustStorePassword);
}

TrustManagerFactory tmf = TrustManagerFactory.getInstance(
    TrustManagerFactory.getDefaultAlgorithm()
);
tmf.init(trustStore);

SSLContext sslContext = SSLContext.getInstance("TLS");
sslContext.init(null, tmf.getTrustManagers(), null);

HttpsURLConnection connection = (HttpsURLConnection)
    new java.net.URL("https://api.example.com").openConnection();
connection.setSSLSocketFactory(sslContext.getSocketFactory());
// Preserve HttpsURLConnection's default hostname verification.
connection.connect();
```

This is an illustrative trust configuration example, not complete code for every application:

- The trust store must contain approved trust anchors and be updated when CAs change.
- Never install a TrustManager that accepts all certificates or ignores chain errors.
- Never install a HostnameVerifier that always returns true; hostname verification is a separate step that must be preserved.
- Revocation policy may require additional configuration via the JSSE/PKIX provider and runtime environment; do not assume every runtime checks CRL/OCSP identically.
- In production applications, manage trust store passwords via a secret manager, restrict file permissions, and track trust anchor rotation.

### When mTLS client certificates are needed

The client also needs to load its private key and certificate chain into a key store and configure a KeyManagerFactory for SSLContext. The server must request the client certificate, validate the chain against a client-dedicated trust store, and map the identity to a workload/account. Simply loading a client certificate into a key store does not make the server trust it automatically; the server still requires the appropriate CA and validation policy.

## 11. Common certificate chain errors

| Error | Cause | Resolution |
|---|---|---|
| unable to get local issuer certificate | Missing intermediate or issuer cannot be found | Install/send the proper intermediate; verify chain and distribution sources |
| self signed certificate | Chain ends in an untrusted self-signed certificate | Configure the trust anchor via a trusted channel; do not disable validation |
| certificate has expired | Leaf or intermediate expired, or clock skewed | Inspect the full chain and synchronize time; renew/replace certificate |
| hostname mismatch | SAN does not match the hostname requested by the client | Reissue certificate with the correct SAN; do not skip hostname verification |
| unsupported certificate purpose | EKU/Key Usage unsuitable | Issue certificate with the proper serverAuth/clientAuth/CA purpose |
| path length constraint exceeded | Intermediate chain exceeds CA limits | Fix CA hierarchy and reissue the proper chain |
| certificate revoked | Serial has been revoked by the CA | Investigate cause, replace key/certificate, and check status |
| unknown CA | Client/server lacks the corresponding trust anchor | Distribute the proper trust anchor and verify issuer/path |
| bad certificate in mTLS | Invalid client cert, chain, proof-of-possession, or policy | Check server-side trust store, EKU, handshake, and private key |
| Works on one machine, fails on another | Different trust stores, caches, path building, or runtimes | Compare trust stores, actual sent chains, runtime versions, and policies |

### Do not "fix" by disabling verification

Workarounds such as a trust-all X509TrustManager, disabling hostname verification, or accepting all self-signed certificates can turn TLS into an encrypted connection directly to an attacker. Find the root cause in the chain, trust store, hostname, validity period, EKU, or CA configuration and fix the right component.

## 12. Real-world scenarios

### Scenario A — Server omits intermediate

The leaf certificate for api.example.com is signed by an intermediate CA. Some users' browsers have the intermediate cached and connect successfully; a fresh client without the intermediate fails to build the chain.

**Lesson:** servers must send the required intermediates per configuration; do not rely on caches or every client's ability to fetch AIA.

### Scenario B — Valid chain but wrong hostname

A load balancer uses a certificate issued by a public CA with a completely valid chain, yet the SAN only contains staging.example.com. A client visits production.example.com and must receive a hostname mismatch error.

**Lesson:** trusting a CA does not mean trusting every hostname; identity matching is a separate step.

### Scenario C — mTLS authenticates workload but lacks authorization

report-worker has a client certificate issued by a private CA. finance-api validates the chain and recognizes the workload. However, the worker is only permitted to read reports for tenant A; it is not permitted to delete tenant B's data.

**Lesson:** the certificate chain verifies connection identity; authorization still checks actions and resources.

### Scenario D — Compromised private key

An intermediate CA's private key is copied. An attacker can attempt to issue fraudulent certificates within the CA's permitted scope. Simply renewing one server's leaf certificate will not resolve the incident.

**Lesson:** respond at the CA level: halt issuance, revoke/remove the intermediate from the trust path, rotate keys, update trust stores, and investigate issued certificates.

## 13. Testing and reviewing certificate chains

A test suite should cover:

| Test case | Expected result |
|---|---|
| Valid leaf + intermediate + trust anchor | Accepted if hostname/usage/policy also pass |
| Missing intermediate | Rejected if a valid path cannot be built |
| Self-signed root not in trust store | Rejected |
| Root in trust store, but leaf has wrong hostname | Rejected |
| Expired or not-yet-valid certificate | Rejected |
| Intermediate missing appropriate CA constraints | Rejected |
| EKU unsuitable for intended purpose | Rejected |
| Invalid signature or prohibited algorithm | Rejected |
| Revoked certificate | Handled per revocation policy, typically rejected |
| Client certificate without valid proof-of-possession | Handshake rejected |
| Chain leads to another CA outside the trust store | Rejected |
| Two different chain paths due to cross-signing | Accepts a path satisfying configured trust anchor and policy |

In operations, monitor expiring certificates, handshake errors by issuer/serial, OCSP/CRL responders, trust store changes, unexpected certificate issuance, and mTLS errors by workload. Logs can record issuer, serial, fingerprint, normalized SAN, outcome, and reason; never log private keys or handshake secrets.

## 14. Design and operations checklist

- [ ] Trust anchors are distributed via trusted administrative channels and have an owner.
- [ ] Servers send the leaf along with the required intermediate chain.
- [ ] Verifiers distinguish path building from path validation.
- [ ] Check signatures, validity periods, CA constraints, Key Usage, and EKU.
- [ ] Verify SAN/hostname or identity mapping according to purpose.
- [ ] Enforce accepted algorithms and key strengths.
- [ ] Maintain policies for CRL/OCSP, caching, and responder unavailability behavior.
- [ ] TLS handshake verifies proof-of-possession of the private key.
- [ ] mTLS keeps workload identity and user identity separate; authorization is enforced at the service.
- [ ] Proxy termination has protected trust boundaries and identity forwarding mechanisms.
- [ ] CA private keys are protected; issuance permissions, backups, and audits are controlled.
- [ ] Automated renewal/rotation and expiration alerting are in place.
- [ ] Incident response procedures exist for compromised leaf, intermediate, or root keys.
- [ ] Test hostname mismatches, missing intermediates, revoked certs, and misconfigured trust stores.
- [ ] Never disable certificate validation to resolve connection errors.

## 15. Summary

A certificate chain is the path of trust from a leaf certificate to a trust anchor configured by the verifier. To accept a certificate, the system must **build and validate the path**, checking the trust anchor, signatures, validity periods, CA constraints, usage, algorithms, and revocation. For TLS servers, hostname must also be verified; during the handshake, the connecting party must prove control of the corresponding private key.

In mTLS, certificate chains help authenticate workloads or client certificates, but do not grant business permissions on their own and do not prove end-user identity. Managing trust stores, CA private keys, certificate lifecycles, revocation, and proxy boundaries are all parts of the same trust model. With a clear grasp of these steps, systems can use certificates to authenticate services and devices in a controlled manner rather than relying solely on network location or a single CA signature.
