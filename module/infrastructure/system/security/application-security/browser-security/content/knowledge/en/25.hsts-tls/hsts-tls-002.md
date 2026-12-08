# TLS Certificates: How Browsers Verify Server Identity

## 1. What Is a TLS Certificate?

When a user opens a website over HTTPS, the browser needs to verify that the other end of the connection truly represents the hostname the user intended to access. A **TLS certificate** is part of that verification mechanism. An X.509 certificate typically contains a public key, server identity, validity period, and the digital signature of a Certificate Authority (CA).

For example, a user accesses:

~~~text
https://shop.example.test
~~~

The server sends a certificate whose Subject Alternative Name (SAN) contains `shop.example.test`. The browser verifies the certificate, CA chain, and hostname before accepting the TLS connection. If the checks pass, the TLS handshake proceeds to completion so both parties establish session keys and protect data in transit.

A certificate is not "HTTPS encryption" itself. It helps authenticate identity and provides the public key or information needed during the handshake. The TLS handshake uses cryptographic algorithms to establish session keys; application data is then protected using symmetric encryption and integrity mechanisms appropriate for the TLS version/cipher suite.

In browser security, TLS certificates are critical because cookies, credentials, sessions, API requests, and application content all depend on connecting via HTTPS to the right server. HSTS can force the browser to use HTTPS only, but HSTS cannot fix a wrong or expired certificate. Proper certificate validation and TLS configuration remain essential.

This lesson belongs to the **HSTS and TLS** chapter of the **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY** module. The module analyzes security boundaries between the browser, origins, cookies, and web applications, including the Same-Origin Policy, CORS, XSS, CSRF, clickjacking, CSP, and security headers. This lesson focuses on PKI, X.509, certificate chains, hostname verification, certificate lifecycle, and how browsers handle certificate errors.

### Learning Objectives

After this lesson, learners will be able to:

1. Explain X.509 certificates and the roles of the public key, identity, validity period, and CA signature.
2. Describe PKI, trust stores, root CAs, intermediate CAs, and certificate chains.
3. Explain how browsers verify hostnames using SAN and why CN should not be used instead of SAN.
4. Identify hostname mismatch, expiration, not-yet-valid, untrusted chain, and improper usage errors.
5. Distinguish server certificates from client certificates in mutual TLS (mTLS).
6. Understand how the TLS handshake verifies private key possession and establishes session keys.
7. State the roles and limitations of OCSP, CRL, OCSP stapling, and Certificate Transparency.
8. Design workflows for issuing, deploying, renewing, and rotating certificates/private keys.
9. Understand the relationship between TLS certificates and HSTS.
10. Troubleshoot certificate errors using browser DevTools and command-line tools.

## 2. What Does an X.509 Certificate Contain?

X.509 is the digital certificate format widely used in TLS. A certificate is digitally signed by a CA so a verifier can confirm that the certificate's fields have not been tampered with and that the signature was created by the corresponding CA key.

A server certificate typically contains these important fields/extensions:

| Field/Extension | Role |
| --- | --- |
| Subject | Subject identity in X.509 structure; should not rely solely on CN for hostname verification. |
| Subject Alternative Name (SAN) | List of DNS names or IP addresses that the certificate represents. |
| Subject Public Key Info | Subject's public key and key algorithm. |
| Issuer | The CA that signed this certificate. |
| Serial Number | Certificate identifier within the issuer's scope. |
| Not Before / Not After | Time interval during which the certificate is valid. |
| Basic Constraints | Indicates whether the certificate is permitted to act as a CA and any path length limit. |
| Key Usage | Restricts key purposes, such as `digitalSignature` or `keyCertSign`. |
| Extended Key Usage (EKU) | Extended intended usages, such as TLS Web Server Authentication. |
| Signature Algorithm | Algorithm used by the CA to sign the certificate. |

Not every certificate contains every extension, nor do all fields carry the same meaning across certificate types. Browsers and TLS stacks check relevant extensions according to their profiles and policies.

### 2.1. Public Key and Private Key

An asymmetric key pair consists of:

- **Private key:** must be kept secret by the subject or key management infrastructure.
- **Public key:** placed inside the certificate for other parties to use during verification or security establishment.

The CA signs the certificate with the CA's private key. The browser uses the corresponding public key in the certificate chain to verify the signature.

The server must prove it possesses the private key corresponding to the public key in the certificate. In modern TLS, the `CertificateVerify` message proves key possession over the handshake transcript. The private key is never sent over the network in a standard TLS handshake.

### 2.2. Certificates Do Not Contain the Server's Private Key

The public certificate file can generally be sent to any client. The private key is a sensitive asset and must be stored separately with restricted read permissions, secure backups, and proper rotation.

If the private key is compromised, an attacker can impersonate the server under conditions tied to that certificate/key until the key/certificate is replaced and detection/revocation mechanisms take effect. Simply replacing the certificate file while continuing to use a compromised private key does not solve the problem.

## 3. PKI and the CA Trust Model

**Public Key Infrastructure (PKI)** is a system comprising CAs, certificates, keys, issuance/revocation processes, and verification policies. Browsers do not blindly trust any certificate sent by a server. They must construct a trust path from the server's certificate to a trust anchor trusted within the client's environment.

A chain typically consists of:

1. **Leaf/server certificate:** the certificate for the hostname the user is visiting.
2. **Intermediate CA certificate:** the intermediate CA that signed the leaf certificate.
3. **Root CA certificate:** a trust anchor trusted by the browser/OS or managed environment.

High-level diagram:

~~~mermaid
flowchart TD
    A["Browser trust store"] --> B["Root CA"]
    B --> C["Intermediate CA"]
    C --> D["Leaf certificate: shop.example.test"]
    D --> E["Server public key"]
    F["TLS handshake"] --> G["Browser verifies chain and hostname"]
    E --> G
~~~

A Root CA is typically self-signed and pre-installed in the trust store; the server normally sends the leaf certificate and required intermediates. Servers usually do not need to send the root certificate because the client already has the trust anchor or constructs an appropriate path.

### 3.1. Root CA and Trust Store

The trust store is the set of trust anchors accepted by the client environment. Depending on the browser, operating system, and organizational policy, the trust store may be managed independently by the browser, shared with the OS, or augmented by enterprise policy.

This explains why the same server may be trusted on one machine and untrusted on another: trust stores, system clocks, TLS inspection proxies, or internal policies may differ.

Never install an unfamiliar root CA merely to make a warning disappear on a personal machine. Installing a root CA allows that CA to sign certificates trusted by the system within the trust store's policy scope. Only install internal CAs through a verified administrative process.

### 3.2. Intermediate CAs

Intermediate CAs prevent the root key from having to directly sign every server certificate. The Root CA signs the intermediate; the intermediate signs leaf certificates. An intermediate can be revoked or replaced without changing the root trust anchor.

The server must be configured to send the proper intermediate chain. If an intermediate is missing, some clients may locate an alternate path automatically, while other clients will report an incomplete chain error. Never rely on browser caching to mask deployment errors.

### 3.3. Path Building and Chain Validation

The browser/TLS stack builds a suitable certificate path from the leaf to a trust anchor. This process verifies signatures, validity periods, constraints, usages, and relevant policies. Multiple valid paths may exist depending on cross-signing, the trust store, and available certificates.

Consequently, the chain sent by the server and the chain ultimately constructed by the client are not always identical. When debugging, inspect both the chain sent by the server and the validation result on the target client.

## 4. Hostname Verification and Subject Alternative Name

A certificate with a trusted chain can still be invalid for a website if the hostname does not match.

For example, a user visits:

~~~text
https://shop.example.test
~~~

The leaf certificate must contain the matching DNS name in the Subject Alternative Name (SAN). The browser verifies the requested hostname against the SAN according to hostname verification rules.

### 4.1. SAN Is Where DNS/IP Identities Are Declared

SAN can contain:

- DNS names such as `shop.example.test`.
- IP addresses if the certificate is issued for access by IP.
- Other `GeneralName` types for appropriate applications.

When accessing by IP address, a DNS-type SAN containing an IP string is not equivalent to an `iPAddress`-type SAN. The certificate must have the correct SAN type for how clients connect.

Modern browsers require SAN for server identity verification; do not rely on the Common Name (CN) in the Subject as a fallback. When issuing new certificates, always declare all DNS/IP names to be served in the SAN.

### 4.2. Wildcard Certificates

A common wildcard SAN:

~~~text
*.example.test
~~~

This wildcard typically matches a single leftmost label, for example:

~~~text
shop.example.test
api.example.test
~~~

It does not match:

~~~text
example.test
deep.shop.example.test
~~~

If both the apex domain `example.test` and single-level subdomains are needed, include both `example.test` and `*.example.test`. Never assume a wildcard covers arbitrary subdomain levels.

Wildcard certificates reduce the number of certificates to manage but increase the blast radius if the private key is compromised. A wildcard key can affect many hostnames within its scope. For sensitive or multi-tenant systems, consider dedicated certificates and isolated key management.

### 4.3. Hostname Mismatch

Errors can occur when:

- The certificate only lists `www.example.com` (or `www.example.test`), while the user visits the bare domain `example.test`.
- A CDN returns the certificate of another virtual host.
- A load balancer selects the wrong certificate based on SNI.
- The application is accessed by IP while the certificate only has DNS SANs.
- A wildcard does not match multi-level subdomains.
- A reverse proxy or staging route uses a different hostname than expected.

Never resolve hostname mismatch by disabling certificate checks on the client. Fix the certificate, DNS, SNI, or URL so they match.

## 5. Validity Period and System Time

Certificates specify `Not Before` and `Not After`. The client checks whether the current time falls within the validity window.

Common errors:

- The certificate has expired.
- The certificate has not yet reached `Not Before`.
- The client machine's clock is wrong.
- The server accidentally deployed an old certificate.
- One node in a cluster renewed while another node still serves the old certificate.

### 5.1. Renew Before Expiration

Do not wait until the final day to renew. Automated workflows should:

1. Monitor expiration dates across all hostnames and certificates.
2. Renew with enough buffer to handle failures.
3. Verify the SANs, issuer, chain, and validity dates of the new certificate.
4. Deploy consistently across all edge nodes, load balancers, and origin servers.
5. Verify the handshake externally after deployment.
6. Alert if any node continues serving an old certificate.

Successful renewal at the CA does not mean the new certificate is installed across all infrastructure.

### 5.2. System Clocks

Incorrect time can cause a valid certificate to appear not yet valid or expired. Ensure servers, proxies, and clients synchronize time using reliable sources. When encountering unexpected validity errors, check clocks and time zones before concluding the CA issued it incorrectly.

## 6. Key Usage and Extended Key Usage

A certificate can be validly signed with a matching hostname and still be unsuitable for the intended purpose.

### 6.1. Key Usage

Key Usage restricts cryptographic operations on the key. For example, a CA certificate typically needs `keyCertSign` to sign other certificates; a TLS server certificate typically needs `digitalSignature` depending on the algorithm and profile.

Do not use a CA certificate as a website leaf certificate. Basic Constraints and Key Usage help the browser/TLS stack distinguish certificate roles in the chain.

### 6.2. Extended Key Usage

EKU specifies extended purposes. For server certificates, EKU typically includes TLS Web Server Authentication (`serverAuth`). A certificate issued solely for client authentication or another purpose may be rejected for website server authentication.

When creating internal certificates, verify that the issuance template/profile has the proper EKU for a TLS server. Do not reuse a client certificate profile for a public HTTPS endpoint.

## 7. How Does the TLS Handshake Use Certificates?

The TLS handshake establishes security parameters, authenticates the server, and derives session keys. Details differ between TLS 1.2 and TLS 1.3; do not describe a single message sequence for all versions.

High-level TLS 1.3 flow:

~~~mermaid
sequenceDiagram
    participant C as Browser
    participant S as TLS Server
    C->>S: ClientHello (version, cipher suites, key share, SNI)
    S->>C: ServerHello (selected parameters, key share)
    S->>C: EncryptedExtensions
    S->>C: Certificate (certificate chain)
    S->>C: CertificateVerify (proof of private key)
    S->>C: Finished
    C->>S: Finished
    Note over C,S: Both parties complete authentication and use traffic keys
~~~

At a high level:

1. Client and server negotiate the TLS version, cipher suite, and key exchange parameters.
2. Server sends the certificate chain during the handshake.
3. Client verifies the certificate chain, hostname, validity period, usage, and required policies.
4. Client verifies `CertificateVerify` to confirm the server proved possession of the corresponding private key.
5. Both sides verify `Finished` and finish establishing session keys.
6. Application data is protected using the session's traffic keys.

In TLS 1.3, most of the handshake after `ServerHello` is encrypted. TLS 1.2 has a different sequence and details and can use different key exchanges. Certificates do not contain session keys, and the server's private key is never transmitted to the client.

### 7.1. SNI and Certificate Selection

A server can serve multiple hostnames on the same IP address. The client typically sends Server Name Indication (SNI) in `ClientHello` so the server can pick the certificate matching the hostname.

If SNI or virtual host configuration is wrong, the server may return another domain's certificate and the browser will report a hostname mismatch. Check SNI when one domain works while another domain on the same IP fails.

### 7.2. CertificateVerify Differs from the CA Signature

There are two distinct signatures/checks to separate:

- The CA signature on the certificate verifies that the certificate was issued by the CA and its contents were not altered.
- `CertificateVerify` during the handshake proves the server holds the corresponding private key and binds that proof to the current handshake.

If a certificate has a valid CA signature but the server does not hold the matching private key, the handshake cannot complete authentication as expected.

## 8. Certificate Chains on the Server

The server must send the leaf certificate along with the intermediate certificates required for the client to build a chain. The order usually starts with the leaf, followed by the intermediate closest to the leaf, continuing to higher intermediates if needed.

A common mistake is installing only the leaf certificate and forgetting the intermediates. Behavior may vary across clients because some clients have cached or can fetch intermediates, while others lack them.

### 8.1. Full Chain

Many platforms provide a file such as `fullchain.pem` containing both the leaf and intermediate certificates. Servers generally need to configure the full-chain file and matching private key according to the TLS server/load balancer documentation.

Never include the private key in the chain file or serve it in HTTP responses. Protect key files with appropriate permissions, a secret manager, or hardware-backed key management when required.

### 8.2. Checking Every Edge/Node

In architectures with CDNs, reverse proxies, load balancers, and multiple origin nodes, TLS may be terminated at multiple layers. Check the hostname from the client's perspective and identify which layer actually terminates TLS.

After rotating a certificate, verify across multiple points of presence and network regions. An older edge node might continue serving an expired certificate even after the origin is updated.

## 9. Certificate Authorities and Issuance

CAs verify domain control or identity according to the certificate type and issuance policy.

For domain-validated (DV) certificates, the CA typically verifies domain control via challenges such as:

- DNS-01: creating a required TXT record.
- HTTP-01: serving a token at a specific HTTP URL.
- TLS-ALPN-01: completing the challenge over TLS/ALPN where supported.

Challenges can be automated with the ACME protocol. Automation reduces manual effort, but account keys, DNS API credentials, and permissions to edit challenge records must be protected.

### 9.1. Domain Validation Is Not a Business Audit

A DV certificate proves the CA verified domain control via a challenge. It does not mean the CA audited application security, verified that website content is benign, or guaranteed the business is trustworthy in every respect.

Browser trust indicators do not replace brand verification, access controls, or business content validation.

### 9.2. CAA Records

A DNS Certification Authority Authorization (CAA) record lets a domain specify which CAs are authorized to issue certificates under the CAA mechanism. CAA helps reduce the risk of misissuance from unauthorized CAs, though it does not replace securing CA accounts, DNS, and certificate issuance workflows.

Configure CAA to match the CAs and certificate issuance services in use. Verify DNS changes and propagation times before relying on new records.

## 10. Certificate Revocation: CRL and OCSP

A certificate may need to be revoked before its expiration date—for instance, if the private key is compromised, the wrong hostname was issued, or the organization no longer controls the domain.

Two traditional mechanisms:

- **CRL (Certificate Revocation List):** a list of revoked certificate serial numbers published by the CA.
- **OCSP (Online Certificate Status Protocol):** the client queries a responder for the status of a specific certificate.

### 10.1. OCSP

Clients can query an OCSP responder to ask whether a certificate is still valid or revoked. How browsers perform this check and handle responder errors varies by browser, OS, policy, and time.

Do not assume every browser always sends an OCSP request for every certificate or always hard-fails when a responder is unreachable. Some systems use proprietary revocation update mechanisms or soft-fail policies to avoid widespread availability disruptions.

### 10.2. OCSP Stapling

With OCSP stapling, the server fetches a signed OCSP response from the CA/responder and attaches it during the TLS handshake when appropriate. This reduces the need for individual clients to query the responder directly and can improve privacy/latency.

OCSP stapling does not by itself guarantee a certificate is unrevoked if the response is expired, missing, or invalid. The TLS server must be configured to refresh stapled responses, and clients still verify signatures/validity per policy.

### 10.3. CRLs and Limitations of Revocation Checking

CRLs can become large and must be updated/distributed. Browsers may use proprietary mechanisms to distribute revocation data more efficiently. When investigating revocation, identify the browser/version, trust store, and policy in use; do not draw conclusions solely from an OCSP URL inside the certificate.

If a private key is compromised, prioritize revoking the certificate, issuing a new certificate with a new key, redeploying, and investigating the scope of the compromise. Simply reissuing a certificate using the same compromised private key is insufficient.

## 11. Certificate Transparency

**Certificate Transparency (CT)** is a system of public logs recording issued TLS certificates. CT logs help domain owners, browsers, and monitoring systems detect unexpected certificate issuance.

Some browsers require public certificates to satisfy CT/SCT requirements per browser policy. An SCT (Signed Certificate Timestamp) is proof that a certificate was logged or accepted under the corresponding CT mechanism.

CT improves visibility into certificate issuance, but it:

- Does not prove a website's content is safe.
- Does not replace hostname verification or chain validation.
- Does not automatically revoke suspicious certificates.
- Does not protect the server's private key.
- Does not guarantee every internal certificate appears in public logs.

Domain owners should monitor CT logs for critical domains, investigate unfamiliar certificates, and coordinate with the CA/hosting provider when anomalous issuance is detected.

## 12. HSTS and TLS Certificates

HTTP Strict Transport Security (HSTS) instructs the browser to use HTTPS for a domain with a recorded HSTS policy. Example header:

~~~http
Strict-Transport-Security: max-age=31536000; includeSubDomains
~~~

HSTS helps prevent downgrades and certain SSL stripping scenarios by having the browser automatically upgrade HTTP requests to HTTPS under its stored policy.

However, HSTS does not make a bad certificate valid.

### 12.1. HSTS and Certificate Errors

When the browser knows a domain has an HSTS policy (either cached or on the preload list), certificate errors generally cannot be bypassed by clicking through like a typical HTTPS warning page. This is intentional: if the browser enforces HTTPS, it must uphold TLS identity verification.

If a certificate expires, has the wrong hostname, or has an untrusted chain, fix the certificate/server chain. Never instruct users to bypass warnings to log in.

### 12.2. HSTS Cannot Be Trusted Over HTTP

Browsers only accept HSTS headers over a valid secure connection under standard conditions. Therefore, the first HTTP visit before the browser learns HSTS can still have a gap if the domain is not preloaded or the policy is not yet cached.

The preload list can close the first-visit gap, but comes with strict deployment requirements and its own addition/removal processes. Do not enable `includeSubDomains` or `preload` until you are certain every subdomain serves HTTPS with a valid certificate.

### 12.3. HSTS Does Not Replace Certificate Management

HSTS does not:

- Issue or renew certificates.
- Fix SAN/hostname mismatches.
- Supply missing intermediates.
- Verify that private keys are protected.
- Replace OCSP/CRL/CT or TLS configuration.
- Protect HTTP endpoints of hostnames for which the browser has not recorded HSTS.

HSTS and certificate lifecycle management must be operated together.

## 13. How Mutual TLS (mTLS) Differs from Standard Server Certificates

In standard HTTPS, the server presents a certificate so the browser can verify the server's identity. The client does not need a certificate.

**Mutual TLS (mTLS)** requires both sides to authenticate with certificates according to protocol configuration:

- The server presents its server certificate.
- The client presents a client certificate when requested by the server.
- The server verifies the client certificate against the server's trust store/policy.

mTLS is commonly used in service-to-service communication, internal APIs, devices, or enterprise systems. It does not imply that all browser users must install client certificates.

Client certificates require an EKU suitable for client authentication and separate management. Do not use a server certificate as a client identity simply because both are X.509.

## 14. Certificate Pinning and Why Caution Is Needed

Certificate/public key pinning is a technique where a client fixes an expected certificate or public key instead of relying solely on the public trust store. It can mitigate some risks of CA compromise, at high operational cost.

If the pin is wrong, keys are rotated without preparation, or backup pins are forgotten, applications can lose connectivity to valid servers. HTTP Public Key Pinning (HPKP) for browsers has been removed from modern browsers due to lockout and operational risks.

For browser-facing websites, prioritize:

- Strong TLS configuration.
- Certificate Transparency monitoring.
- Proper CAA configuration.
- ACME/account security.
- Private key protection and rotation.
- HSTS once deployment prerequisites are met.

Do not add custom pinning to browser apps without a clear threat model, backup pins, and well-tested rotation/incident response procedures.

## 15. Private Key Management and Rotation

Private keys generally carry greater risk than public certificates. Operational controls:

1. Generate keys in a controlled environment; consider an HSM or managed key service for sensitive systems.
2. Restrict key read permissions to the exact service/account.
3. Never commit private keys to Git, container images, or public artifacts.
4. Never send keys via chat, tickets, or logs.
5. Encrypt backups and restrict restore access.
6. Monitor access permissions and key export events.
7. Maintain procedures to rotate keys and certificates on expiration or suspected compromise.
8. After rotation, verify all edges/nodes are using the new key/certificate.

If a private key compromise is suspected, treat it as a security incident: isolate the exposure source, revoke the certificate where appropriate, generate a new key, reissue the certificate, deploy, and investigate logs. Replacing only the certificate while keeping the old key is not enough.

## 16. Issuing and Renewing Certificates with ACME

ACME automates interactions between a client and a CA to create an account, request certificates, prove domain control, and download issued certificates.

General workflow:

1. The client creates or uses an ACME account.
2. The client requests a certificate for the required identifiers.
3. The CA issues challenges.
4. The client completes the supported DNS/HTTP/TLS challenge.
5. The CA verifies domain control.
6. The client creates a Certificate Signing Request (CSR) containing the public key and SANs.
7. The CA issues the certificate.
8. The client deploys the leaf and intermediate chain along with the corresponding private key.
9. Automation monitors expiration and renews before expiry.

Protect the ACME account key and DNS provider credentials. For DNS-01, API tokens permitted to modify DNS zones require least-privilege scoping and storage in a secret manager. For HTTP-01, ensure the challenge endpoint is reachable and not broken by redirects or proxies.

### 16.1. Renewal Is More Than Running a Command

A solid pipeline checks:

- Do the SANs cover all production hostnames?
- Is the issuer/chain trusted by target clients?
- Does the certificate have updated validity dates?
- Is the server actually serving the new certificate?
- Does the private key match the certificate's public key?
- Have all nodes/regions been updated?
- Do HTTPS health checks and application flows succeed?

Configure alerts at multiple intervals before expiration to leave time to resolve CA, DNS challenge, or deployment failures.

## 17. Common Certificate Errors in Browsers

| Error / Symptom | Possible Cause | Diagnostic Step |
| --- | --- | --- |
| Certificate expired | `Not After` has passed | Check system time and the certificate served across all edges. |
| Certificate not yet valid | `Not Before` is in the future or clock is wrong | Check client/server time and certificate dates. |
| Name mismatch | SAN does not match accessed hostname | Check URL, SAN, SNI, and virtual host. |
| Unknown issuer | CA is not in client's trust path | Check issuer, intermediates, trust store, and enterprise proxy. |
| Incomplete chain | Server omitted an intermediate | Check full chain and TLS endpoint configuration. |
| Weak/unsupported algorithm | Key/signature/parameters fail browser policy | Issue a new certificate with supported algorithm/key size. |
| Wrong EKU/Key Usage | Certificate is not meant for server authentication | Check issuance profile and extensions. |
| Revoked certificate | Certificate was revoked | Verify status against trust/revocation policy. |
| SNI returns wrong certificate | Virtual host or load balancer selected wrong cert | Pass proper SNI during testing and review listener mappings. |

A specific browser error code may group multiple causes. Use the certificate viewer, Security panel, and TLS diagnostics to pinpoint the actual case.

## 18. Investigating Certificates with DevTools

In Chrome/Chromium browsers, you can:

1. Open the HTTPS page.
2. Open DevTools.
3. Select the Security panel if provided by the browser.
4. Inspect connection status, certificate, and origin details.
5. Open certificate details to verify Subject, SAN, Issuer, validity, and chain.
6. Select the main Network request and inspect protocol/remote endpoint if needed.
7. Open Console to view TLS/certificate errors if any.

UI layout and tab names vary by browser/version. The browser's or OS's certificate viewer can provide detailed chain and trust results.

Do not inspect only the homepage. Also check API hostnames, media CDNs, auth domains, and embedded subdomains because each hostname may serve a separate certificate.

## 19. Lab A — Inspecting a Certificate Chain with OpenSSL

On a test environment or hostname you are authorized to check:

~~~bash
openssl s_client -connect shop.example.test:443 -servername shop.example.test -verify_hostname shop.example.test -showcerts -verify_return_error
~~~

Parameter meanings:

- `-connect` specifies the TCP host and port.
- `-servername` sends SNI so the server picks the certificate for the hostname.
- `-verify_hostname` asks OpenSSL to verify the hostname against the certificate.
- `-showcerts` displays the certificates sent by the server.
- `-verify_return_error` exits with an error on verification failure rather than continuing to display output.

Observe the leaf certificate, intermediate chain, and verification outcome. The command may require configuring an appropriate CA file/path for your OpenSSL environment. Never pass flags that skip verification to conclude an endpoint is secure.

## 20. Lab B — Inspecting SAN, Issuer, and Validity Dates

Retrieve the certificate from a test server:

~~~bash
openssl s_client -connect shop.example.test:443 -servername shop.example.test -showcerts
~~~

You can save the leaf certificate to a PEM file in a lab environment and inspect its details:

~~~bash
openssl x509 -in leaf.pem -noout -subject -issuer -dates -text
~~~

The `-text` option displays all certificate extensions; verify:

- Does the DNS SAN include the hostname to be accessed?
- Does the Issuer lead to a trusted CA?
- Are `Not Before` / `Not After` valid?
- Are Key Usage / EKU appropriate for server authentication?

Never upload private key files. A leaf certificate is public data, though you should still avoid including internal URLs or sensitive metadata in public reports.

## 21. Lab C — Comparing Valid and Invalid Hostnames

In a lab you manage, use two hostnames:

~~~text
shop.example.test
api.example.test
~~~

Configure the server with a certificate whose SAN covers only `shop.example.test`. Access both hostnames and observe:

- `shop.example.test` passes hostname verification if the chain and other conditions are valid.
- `api.example.test` encounters a name mismatch because SAN does not cover that hostname.
- Switching to the correct URL or issuing a certificate with the appropriate SAN resolves the error.

Do not disable certificate validation in the browser/client to make a test pass.

## 22. Lab D — Observing HSTS with an Invalid Certificate

On a lab domain configured with HSTS, test scenarios in a controlled environment:

1. Access HTTPS with a valid certificate.
2. Record the HSTS header and browser state.
3. Temporarily serve an expired or wrong-hostname certificate on an isolated staging host.
4. Observe that the browser blocks the connection and does not allow bypassing the HSTS warning in the usual way.
5. Restore the valid certificate and retest.

Do not swap certificates on production or user-facing domains. This lab only demonstrates that HSTS enforces HTTPS and certificate validation must still succeed.

## 23. TLS Certificate Review Checklist

- [ ] Leaf certificate contains full DNS/IP SANs for all served hostnames.
- [ ] Not relying on Common Name instead of SAN.
- [ ] Wildcards verified to match only the intended label scope.
- [ ] `Not Before` / `Not After` are valid and system clocks are accurate.
- [ ] Issuer chain resolves to an appropriate trust anchor.
- [ ] Server sends all required intermediate certificates.
- [ ] Basic Constraints, Key Usage, and EKU fit the certificate's role.
- [ ] TLS server proves possession of the corresponding private key.
- [ ] Private keys are protected and never committed/logged/shared.
- [ ] Certificates are deployed consistently across CDN, proxies, load balancers, and all nodes.
- [ ] SNI/virtual hosts return the right certificate for each hostname.
- [ ] Automated renewal and pre-expiration alerts are configured.
- [ ] ACME/DNS API credentials are least-privilege scoped.
- [ ] Key rotation and suspected key-compromise response procedures exist.
- [ ] OCSP/CRL behavior is understood without assuming browsers always hard-fail on responder errors.
- [ ] OCSP stapling is considered and response freshness is checked.
- [ ] Certificate Transparency is monitored and unfamiliar certificates are investigated.
- [ ] CAA is configured appropriately for authorized CAs.
- [ ] Not relying on legacy pinning or HPKP for browsers.
- [ ] Server certificates and client certificates in mTLS are properly separated.
- [ ] HSTS is enabled only when all hostnames/subdomains in scope serve valid HTTPS.
- [ ] Users are never instructed to bypass certificate warnings.
- [ ] Website, API, auth, media, and auxiliary hostnames are tested with browsers and TLS tools.

## 24. Common Misconceptions

| Statement | Assessment | Explanation |
| --- | --- | --- |
| “Having a certificate means the website is secure.” | **False** | Certificates authenticate identity/connections under PKI; they do not audit the application or content. |
| “The certificate itself encrypts HTTPS data.” | **False** | The TLS handshake uses the certificate for authentication; traffic keys protect session data. |
| “Only CN needs to match the hostname.” | **False** | Modern browsers rely on SAN for hostname verification. |
| “Wildcard `*.example.test` matches `example.test` and all subdomain levels.” | **False** | Wildcards usually match a single label; apex domains need an explicit SAN. |
| “The server must send the root CA.” | **False** | Clients normally already have trust anchors; servers send leaf and required intermediates. |
| “A chain that works in one browser works in all browsers.” | **False** | Trust stores, path building, and policies can differ. |
| “Expired certificates can be ignored if HSTS is enabled.” | **False** | HSTS forces HTTPS and certificate validation must still pass. |
| “OCSP is always queried and hard-failed by every browser.” | **False** | Revocation checking depends on the browser, OS, and policy. |
| “OCSP stapling replaces full certificate validation.” | **False** | It only supplies OCSP status; chain, hostname, and validity must still be checked. |
| “CT logs prove a website is benign.” | **False** | CT improves visibility into issuance, without evaluating website content. |
| “A DV certificate proves the business was audited.” | **False** | DV verifies domain control via challenges. |
| “mTLS means the server certificate is sent twice.” | **False** | mTLS requires the client to authenticate with a client certificate as well. |
| “Replacing the certificate is enough when a private key leaks.” | **False** | You must generate a new key, revoke the old certificate, and investigate exposure scope. |
| “Installing an unknown root CA affects only one website.” | **False** | A trust anchor can affect verification for many hostnames within the trust store's scope. |
| “HSTS issues certificates or fixes chains.” | **False** | HSTS only forces the browser to use HTTPS per stored policy. |

## 25. Summary

A TLS certificate is cryptographic evidence binding a public key to a server identity under a PKI trust chain. Browsers must verify the chain, SAN/hostname, validity period, constraints, and intended usage before accepting a connection. The TLS handshake then verifies that the server holds the matching private key and establishes session keys to protect data.

Three principles to remember:

1. **Verify identity properly:** SAN must match the hostname, the chain must lead to a trusted anchor, and validity and Key Usage/EKU must be appropriate.
2. **Manage the entire lifecycle:** protect private keys, deploy full chains, monitor CT/revocation, automate renewal, and rotate keys during incidents.
3. **Coordinate TLS with browser policies:** HSTS forces HTTPS but does not fix bad certificates; mTLS is two-way authentication; COOP/CSP and other mechanisms protect separate boundaries.

When a browser reports a certificate error, ask: **Which hostname is the URL using, does the SAN match, which chain did the server send, does the client trust the anchor, is the certificate valid and properly used, did SNI pick the right certificate, and is HSTS forcing the browser to refuse the connection?** Answering those questions pinpoints the root cause instead of bypassing a security warning.
