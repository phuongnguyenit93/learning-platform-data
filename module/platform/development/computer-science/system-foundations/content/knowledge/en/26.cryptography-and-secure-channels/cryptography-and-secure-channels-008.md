# Certificates, CAs, Trust Chains, and Hostname Verification

## 1. Why Does TLS Need Certificates?

When a browser connects to a server over HTTPS, both sides must establish a confidential and integrity-protected channel. Yet before sending sensitive data, the browser must also know it is talking to the intended server—for example, the server for the domain in the URL.

Public-key cryptography lets a party prove control of the private key corresponding to a public key. However, merely receiving a public key over the network does not tell you who owns it. An active intermediary attacker can swap the server's key for their own.

**Digital certificates** solve the problem of binding a public key to an identity or service name. In Web TLS, server certificates are typically X.509 certificates whose Subject Alternative Name (SAN) contains the DNS names or IP addresses the certificate represents. A Certificate Authority (CA) signs the certificate so users can verify the origin of that binding.

Verification does not stop at the signature of just any CA. The client must build and validate a certificate path to a **trust anchor** it already trusts, check intended usage constraints, and verify the hostname it is connecting to.

In **Computer Science System Foundations**, this topic connects public-key cryptography, digital signatures, TLS, networking, authentication, key management, and OS/browser trust models.

## 2. What Does a Digital Certificate Contain?

An X.509 certificate binds a public key to subject identity information and usage constraints. A certificate never contains the subject's private key.

An X.509 version 3 certificate typically includes these key fields and extensions:

| Field | Meaning |
|---|---|
| Version | X.509 structure version |
| Serial Number | Identifier issued by the CA within that CA's scope |
| Signature Algorithm | Algorithm used by the CA to sign the certificate |
| Issuer | Name of the issuing CA |
| Validity | Start and end timestamps of validity |
| Subject | Subject identity in X.509 naming structure |
| Subject Public Key Info | Subject's algorithm and public key |
| Subject Alternative Name | DNS names, IP addresses, or other identifiers represented by the certificate |
| Basic Constraints | Indicates whether the certificate is a CA certificate and path length limits |
| Key Usage / Extended Key Usage | Permitted cryptographic key usages and certificate purposes |
| Authority Key Identifier / Subject Key Identifier | Information aiding identification of issuer and subject keys |
| Certificate Signature | Issuer's signature over the certificate body |

In X.509 v3, SAN, Basic Constraints, Key Usage, and Extended Key Usage are critical extensions. Extensions may carry a `critical` flag; if a client does not understand a critical extension, it must reject the certificate per X.509 rules.

The certificate signature protects certificate contents against unauthorized modification. It does not prove the current server holds the private key; the TLS handshake verifies possession of that private key.

## 3. Private Key, Public Key, and Certificate Differ

Three items are frequently confused:

- **Private key:** secret, held by the subject and used for cryptographic operations such as signing.
- **Public key:** can be distributed publicly; other parties use it to verify signatures or perform algorithm-appropriate operations.
- **Certificate:** a CA-signed data structure containing a public key along with identity information and usage constraints.

~~~text
Subject generates key pair:
  private key  -> kept secret
  public key   -> placed in Certificate Signing Request (CSR)

CA verifies request and issues:
  certificate = subject info + public key + extensions + CA signature
~~~

A CSR typically holds the public key and requested subject info, signed with the corresponding private key to prove the requester controls that key. A CSR is not a certificate, and a CSR signature does not replace the CA's verification of identity or domain control.

If a private key leaks, anyone holding it can impersonate the subject wherever that key is accepted. Certificate revocation, re-issuance, and key compromise response are therefore vital to PKI operations.

## 4. What Is a CA?

A **Certificate Authority (CA)** is an organization or system authorized to sign and issue certificates according to its identity validation policies.

A CA typically performs:

- Verifying that the requester controls the domain name or identity being certified.
- Validating the CSR and requested attributes.
- Issuing certificates with appropriate validity period, SAN, Key Usage, and EKU.
- Signing certificates with the CA's private key.
- Publishing revocation information or certificate status via supported mechanisms.
- Protecting CA signing keys and logging issuance activity.

A CA does not make a certificate trustworthy merely because a signature exists. A client accepts a CA only if that CA—directly or via a valid certificate path—chains up to a trust anchor configured in the client's environment and satisfies validation policies.

## 5. Root CA, Intermediate CA, and Server Certificates

Public PKI typically uses a hierarchical model to reduce exposure of the root key.

~~~mermaid
flowchart TD
    R["Root CA<br/>Trust anchor in trust store"]
    I1["Intermediate CA"]
    I2["Specialized Intermediate CA"]
    L1["Server certificate<br/>www.example.test"]
    L2["Server certificate<br/>api.example.test"]
    R --> I1
    I1 --> I2
    I2 --> L1
    I2 --> L2
~~~

- **Root CA:** the top-level CA, usually self-signed in X.509 structure and distributed into trust stores via OS, browser, or enterprise policy. Root private keys are typically kept offline or inside HSMs.
- **Intermediate CA:** a subordinate CA signed by a root CA or higher-level CA. Its key signs downstream certificates; separating intermediates limits blast radius and minimizes usage of the root key.
- **Leaf / End-entity certificate:** the final certificate issued to a server, user, device, or service. TLS server certificates are typically leaf certificates.

Root certificates usually do not need to be sent by the server during a TLS handshake if the client already holds the matching root in its trust store. Servers typically send the leaf plus required intermediates so the client can build the path.

## 6. How Do CA Signatures Form a Chain of Trust?

Suppose an intermediate CA issues a server certificate:

1. The server generates a private/public key pair.
2. The server or management system creates a CSR containing the public key and names to certify.
3. The CA validates domain control per its policy.
4. The CA constructs the certificate body and signs it using the CA's private key.
5. The server receives the leaf certificate plus required intermediate certificates.
6. The client uses the issuer's public key to verify the signature on each child certificate.
7. This continues across intermediate CAs until reaching an appropriate trust anchor.

A signature on a child certificate proves that the holder of the issuer's private key signed that certificate's contents. The client must also verify that the issuer is permitted to issue CA certificates and itself has a valid trust path.

~~~text
Root CA
  | signs
  v
Intermediate CA
  | signs
  v
Server certificate (leaf)
  |
  +-- SAN: www.example.test
  +-- Public key: server public key
  +-- EKU: serverAuth
~~~

A certification path is a chain of certificates from the target certificate to a trust anchor. In practice, multiple valid paths may exist—for instance, when an intermediate CA is cross-signed by multiple roots. Thus, chain building is the process of finding candidate paths; path validation is verifying a path against rules and policies.

## 7. Trust Anchors and Trust Stores

A **trust anchor** is the starting point of trust configured by the client. In common Web PKI, this is typically a root CA certificate or trusted key information.

A **trust store** is the collection of trust anchors, potentially paired with trust policies, used by an OS, browser, runtime, or application.

Trust stores can differ across:

- Windows, macOS, and Linux distributions.
- Browsers with their own certificate stores vs. browsers using the OS store.
- Java runtimes, container images, and native applications.
- Personal devices vs. enterprise-managed devices.
- Staging/test environments vs. production environments.

Consequently, the same certificate may be accepted on one machine yet rejected on another if trust stores or policies differ.

A self-signed root is not automatically trustworthy. Only when the root or its key is deliberately installed into a trust store through a trusted process does the client treat it as a trust anchor.

## 8. Chain Building and Path Validation

These two steps are related yet distinct:

- **Chain building:** locating a certificate chain linking the leaf through issuer certificates up to a trust anchor.
- **Path validation:** verifying the candidate chain satisfies cryptographic rules, validity windows, purposes, CA constraints, and trust policies.

A client typically checks:

1. Each child certificate's signature verifies under the next issuer's public key.
2. Certificates fall within their validity period at verification time.
3. Intermediate CA certificates have `Basic Constraints` permitting CA status.
4. CA `Key Usage` allows certificate signing (`keyCertSign`), if present.
5. Path length constraints and Name Constraints are respected.
6. The leaf certificate has an appropriate usage, such as EKU `serverAuth` for TLS server authentication.
7. Signature algorithms, key sizes, and cryptographic parameters satisfy client policy.
8. No policy violations or revoked status are detected under the client's active checking mechanism.
9. The path terminates at an accepted trust anchor.

Trust anchors are generally treated as trusted inputs to verification; do not assume every certificate in the chain undergoes identical checks as an ordinary CA certificate. Path validation details also depend on profiles, policies, and library implementations.

## 9. Basic Constraints, Key Usage, and Extended Key Usage

These extensions restrict a certificate's role.

### 9.1. Basic Constraints

- `CA:TRUE` indicates the certificate may act as a CA in a path.
- `CA:FALSE` or omitting CA status is standard for end-entity certificates.
- `pathLenConstraint` caps the number of non-self-issued intermediate CA certificates allowed below that CA in the path. Self-issued refers to matching issuer/subject names, not necessarily self-signed.

A leaf certificate must never be allowed to act as a CA to sign other certificates merely because it has a valid public key.

### 9.2. Key Usage

Key Usage restricts permitted key operations. Bits may include `digitalSignature`, `keyCertSign`, `cRLSign`, `keyEncipherment`, and others.

A CA signing certificates typically requires `keyCertSign`; a CA issuing CRLs typically requires `cRLSign`. When a leaf certificate declares Key Usage, modern TLS server certificates typically need `digitalSignature` for handshake authentication. Specific Key Usage bits must match the TLS version and algorithm.

### 9.3. Extended Key Usage

EKU expresses higher-level usage purposes, such as:

- `serverAuth`: TLS server authentication.
- `clientAuth`: TLS client authentication.
- `codeSigning`: code signing.
- `emailProtection`: email protection per applicable profile.

If a leaf certificate only permits `clientAuth` while a client validates it as a server certificate, the path may be cryptographically valid yet invalid for the intended purpose.

## 10. SAN Is Where Server Identity Is Declared

For TLS services, **Subject Alternative Name (SAN)** is the critical extension listing the identifiers a certificate represents.

SAN can hold:

- `dNSName`: DNS names, e.g., `www.example.test`.
- `iPAddress`: IPv4 or IPv6 addresses.
- Other identifier types defined by X.509 profiles.

A certificate can list multiple SAN entries:

~~~text
X509v3 Subject Alternative Name:
    DNS:example.test
    DNS:www.example.test
    DNS:api.example.test
    IP Address:192.0.2.10
~~~

The client must match the target name it intends to reach against an appropriate identifier in SAN. A certificate with SAN `www.example.test` is not automatically valid for `api.example.test` unless covered by a SAN entry or valid wildcard.

In modern service verification, never rely on Common Name (CN) in `Subject` as a fallback for SAN. Modern service identity verification rules rely on Subject Alternative Name; legacy clients might behave differently for compatibility, yet new systems should never depend on CN fallback.

## 11. What Is Hostname Verification?

**Hostname verification** is the step where the client checks whether the certificate represents the exact service name the client intended to connect to.

For example, a user visits:

~~~text
https://shop.example.test
~~~

The client must verify the certificate contains a DNS identifier matching `shop.example.test`. Being signed by a trusted CA is not enough: a valid certificate for `bank.example.test` does not prove the identity of `shop.example.test`.

Conceptual workflow:

1. Extract the reference identifier from the URL or connection configuration.
2. Determine whether it is a DNS name or an IP address.
3. Read the corresponding identifiers in SAN.
4. Match according to service-name matching rules.
5. Reject the connection if no matching identifier exists.

Hostname verification and chain validation are two distinct checks. Clients need both: a trusted certificate path and a leaf identity matching the connection target.

## 12. DNS Matching Rules and Wildcards

DNS names in SAN are matched according to the client's service-name verification rules.

A common wildcard appears in the leftmost label:

~~~text
*.example.test
~~~

This wildcard can match:

- `www.example.test`
- `api.example.test`

It does not match:

- `example.test`
- `a.b.example.test`

Wildcards are not arbitrary wildcards for any part of a name. Never write custom string checks like `contains` or `endsWith` to replace vetted TLS libraries.

For Internationalized Domain Names (IDNs), processing must follow IDNA rules and proper A-label representation. Arbitrary Unicode normalization can cause two visually identical names to have different underlying representations.

## 13. IP Verification Differs from DNS Verification

If a URL uses an IP address, the client must check for an `iPAddress` SAN containing that exact IP address.

For example:

~~~text
https://192.0.2.10/
~~~

A certificate containing only `dNSName: server.example.test` is not automatically valid for a URL targeting IP `192.0.2.10`, even if that DNS name resolves to this IP address. The client needs a matching `iPAddress` SAN for the IP used as the reference identifier.

Conversely, if connecting by DNS name, the client checks DNS SAN entries against that name. Never treat DNS resolution results as proof that a certificate for a different name is valid.

## 14. SNI and Hostname Verification Are Not the Same

**Server Name Indication (SNI)** is a TLS ClientHello extension allowing the client to state which hostname it wishes to reach. This helps when multiple websites share one IP address; the server can select the matching certificate and configuration for the requested name.

SNI helps the server pick a virtual host, yet does not verify whether the server holds the right identity.

~~~text
ClientHello:
  SNI = api.example.test
        |
        v
Server selects virtual host and sends certificate
        |
        v
Client verifies chain + validity + purpose
        |
        v
Client verifies SAN matches api.example.test
~~~

A server can receive SNI `api.example.test` and still send the wrong certificate. The client must independently verify the name inside the certificate. In standard TLS, SNI is observable on the wire; Encrypted ClientHello (ECH), where supported and deployed, aims to protect such sensitive ClientHello metadata.

## 15. How Does the TLS Handshake Use Certificates?

Certificates do not directly encrypt application data. They help authenticate peer identity and public keys. The TLS handshake then establishes symmetric session keys to protect data.

In TLS 1.3, a typical handshake proceeds as follows:

After ServerHello, subsequent handshake messages in normal flows are protected by handshake traffic keys. The diagram below simplifies encryption details and optional messages.

~~~mermaid
sequenceDiagram
    participant C as TLS Client
    participant S as TLS Server

    C->>S: ClientHello (versions, key share, SNI, ALPN)
    S-->>C: ServerHello (selected parameters, key share)
    S-->>C: EncryptedExtensions
    S-->>C: Certificate (leaf + intermediates)
    S-->>C: CertificateVerify (proves private key possession)
    S-->>C: Finished
    Note over C: Verify chain, SAN, validity, and policy
    C->>S: Finished
    C->>S: Encrypted application data
    S-->>C: Encrypted application data
~~~

Key distinctions:

- CA signature verifies the certificate contents were signed by the issuer.
- `CertificateVerify` in TLS 1.3 proves the server holds the private key matching the certificate's public key by signing the handshake transcript.
- `Finished` verifies handshake transcript integrity using derived keys.
- Symmetric session keys encrypt and authenticate application data.

Clients must verify the chain and hostname before trusting server identity. TLS 1.2 has a different handshake structure; do not apply TLS 1.3 message ordering verbatim across all TLS versions.

## 16. A Valid Certificate Does Not Mean Application Authorization

Certificates answer identity and key ownership questions: has the peer proven control of a private key bound to a trusted identity?

**Authorization** is a separate question: what is that identity permitted to do?

For instance, a client certificate may be signed by an internal CA with a completely valid chain. Yet the service must still map the certificate identity to an account or role, check whether it has permission to read the requested resource, and check internal policy restrictions.

Never treat “TLS handshake succeeded” as proof that a user is authorized to perform every operation.

## 17. Certificate Revocation: CRL and OCSP

Certificates may need revocation before expiration—for example, private key compromise, misissuance by a CA, or loss of domain control.

Two common mechanisms:

- **CRL (Certificate Revocation List):** a list of revoked certificates published by a CA, typically identified by issuer and serial number.
- **OCSP (Online Certificate Status Protocol):** the client or validator queries an OCSP responder for certificate status.

An OCSP responder can return statuses such as `good`, `revoked`, or `unknown` along with response validity timestamps. Responses must have their signatures verified and freshness checked per policy.

Not all TLS clients check revocation identically. Some clients soft-fail when unable to reach a responder; others enforce stricter policies. Never assume every browser immediately rejects connections whenever an OCSP responder is unreachable.

## 18. OCSP Stapling and Limitations of Revocation Checking

With **OCSP stapling**, the server fetches a signed OCSP response from the responder and attaches it inside the TLS handshake. Clients can verify the response without querying the responder directly on every connection.

Benefits:

- Reduces direct client traffic to OCSP responders.
- Lowers latency and responder load.
- Prevents the responder from observing which domains individual clients visit.

However, stapling requires fresh responses and valid signatures. Clients must still verify the chain, SAN, and relevant policies. OCSP stapling does not replace hostname verification.

Revocation checking also has inherent limits: status updates lag, responders can experience outages, and soft-fail vs. hard-fail behaviors vary. Critical systems must plan certificate lifecycles and key-compromise response rather than relying solely on a single OCSP query.

## 19. Validity Periods and System Clocks

X.509 certificates carry two timestamps:

- `notBefore`: when the certificate becomes valid.
- `notAfter`: when the certificate expires.

Clients compare current system time against the validity window. If the system clock is wrong, a valid certificate may appear not yet valid or expired.

Common causes:

- Client machines lacking NTP synchronization.
- VMs or embedded devices booting with inaccurate clocks.
- Certificates expiring without timely renewal.
- New certificates deployed prior to their `notBefore` timestamp.

PKI operations must monitor expiration dates, automate renewals, verify deployments, and keep system clocks reliably synchronized.

## 20. Self-Signed Certificates and Private CAs

A **self-signed certificate** is signed with the private key corresponding to its own public key. Root CAs are typically self-signed, yet being self-signed does not make a certificate automatically trusted.

Scenarios:

- A server's self-signed certificate absent from the trust store is normally untrusted by clients.
- If an organization explicitly installs an internal root CA onto managed devices, certificates issued by that private CA can be validated within the organization.
- A self-signed leaf certificate can be accepted if an application explicitly pins/trusts that key or certificate, though this demands strict rotation and recovery workflows.

Private CAs are useful for internal services, devices, labs, or enterprise environments. They require managing roots/intermediates, issuance permissions, key protection, revocation, and trust anchor distribution.

## 21. Mutual TLS (mTLS)

In standard TLS, the server presents a certificate so the client verifies server identity. With **mutual TLS**, the server also requests a client certificate to authenticate the client.

~~~text
One-way TLS:
  Client verifies Server certificate

Mutual TLS:
  Client verifies Server certificate
  Server verifies Client certificate
~~~

mTLS is commonly used for service-to-service communication, IoT devices, internal APIs, or systems requiring strong workload/device identity.

When validating a client certificate, the server must verify:

- Chain leading to a client-dedicated trust anchor.
- Validity window and revocation status per policy.
- SAN or device/user identity.
- `clientAuth` EKU and matching Key Usage.
- Mapping identity to application permissions.

mTLS authenticates identity at the channel layer. Applications still require authorization, credential scoping, certificate lifecycle management, and handling lost devices or compromised keys.

## 22. Certificate Transparency and Issuance Monitoring

In public Web PKI, **Certificate Transparency (CT)** logs certificates into publicly auditable logs. The goal is enabling detection of misissued or unintended certificates for a domain.

CT does not replace:

- CA signatures.
- Chain validation.
- Hostname verification.
- Certificate revocation.
- Private key protection.

CT provides visibility and issuance auditing. Domain owners can monitor logs to detect unexpected certificates and respond per incident procedures.

## 23. Server Certificate Issuance and Renewal Workflow

A typical PKI workflow:

1. Generate the private key on the server or a secure key management system.
2. Generate a CSR containing the public key and service names to certify.
3. Submit the CSR to the CA.
4. The CA verifies domain control or identity.
5. The CA issues the leaf certificate and intermediate chain.
6. Deploy the certificate and private key to the target service.
7. Configure the server to serve the leaf plus required intermediates.
8. Verify chain, SAN, validity, EKU, and handshakes from real clients.
9. Monitor expiration dates and renew automatically ahead of expiry.
10. When rotating keys, deploy the new certificate, verify operation, then revoke or retire the old key per procedure.

ACME is a protocol automating domain control validation and certificate issuance/renewal. Automation eliminates forgotten-renewal outages yet does not remove the need for private key protection, config validation, and issuance monitoring.

## 24. Protecting Private Keys and Operating CAs

Leaf certificate private keys must be guarded against unauthorized access. CA keys—especially root CA keys—require even stronger protection because they can sign many downstream certificates.

Common measures:

- Restrict private key read permissions to service accounts.
- Store CA keys in HSMs or suitable key-protection hardware.
- Keep root CAs offline when operational models permit.
- Separate approval and issuance duties.
- Maintain audit logs for signing and revocation actions.
- Keep encrypted key backups with strict access control.
- Plan key rotation, revocation, and compromise incident response.
- Never place private keys in source code, container images, or Git repositories.

Key backups also introduce risk: copies can be stolen. Protect backups at the same sensitivity tier as original keys and test recovery in controlled environments.

## 25. Common Certificate Errors and Diagnostics

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Unknown CA / unable to get local issuer | Missing intermediate or root absent from trust store | Check chain sent by server and client trust store |
| Certificate expired | `notAfter` has passed | Check validity dates and renewal pipeline |
| Not yet valid | `notBefore` is in the future or clock is wrong | Check system clock and certificate dates |
| Hostname mismatch | SAN does not match URL name | Inspect SAN and reference identifier |
| Wrong purpose | Incompatible EKU or Key Usage | Inspect extensions and TLS purpose |
| Invalid signature | Certificate tampered, wrong chain, or mismatched algorithm/key | Check issuer, signature, and chain |
| Revoked | Certificate revoked by CA | Check CRL/OCSP and replace certificate |
| Incomplete chain | Server omitted required intermediates | Configure full chain in correct order |

A chain error is not synonymous with hostname mismatch. A certificate can have a trusted chain yet the wrong SAN; conversely, SAN can match yet the CA is untrusted. Read exact error types carefully to avoid fixing the wrong layer.

## 26. Using OpenSSL to Inspect Certificates

Inspect certificate contents using OpenSSL:

~~~sh
openssl x509 -in server-cert.pem -noout -text
~~~

View only SAN:

~~~sh
openssl x509 -in server-cert.pem -noout -ext subjectAltName
~~~

Verify chain against provided root and intermediate:

~~~sh
openssl verify \
  -CAfile root-ca.pem \
  -untrusted intermediate-ca.pem \
  -purpose sslserver \
  -verify_hostname www.example.test \
  server-cert.pem
~~~

Inspect a TLS connection and hostname:

~~~sh
openssl s_client \
  -connect www.example.test:443 \
  -servername www.example.test \
  -verify 5 \
  -verify_hostname www.example.test \
  -verify_return_error \
  -showcerts
~~~

If connecting to an IP while verifying a DNS name, pass the IP to `-connect` while passing SNI and hostname verification separately. If the URL uses an IP as the target identity, check the `iPAddress` SAN with an option such as `-verify_ip`.

These illustrative commands validate chains and names under OpenSSL's configuration; they do not guarantee every application shares the same trust store or policy. Standard `verify` commands also do not automatically enforce full revocation policies. Inspect exact error outputs, OpenSSL versions, trust stores, and actual verification flags.

## 27. Common Misconceptions

- **Trusting every self-signed certificate:** self-signed only describes how it was signed; trust must come from explicit trust anchor configuration.
- **Checking only the leaf signature:** the entire path and policies must be validated.
- **Forgetting to send intermediates:** clients may fail to build the chain.
- **Using a CA-valid certificate with the wrong name:** chain validation does not replace hostname verification.
- **Using CN instead of SAN:** modern clients verify service identity via SAN.
- **Confusing SNI with hostname verification:** SNI helps the server pick a certificate; clients still must check SAN.
- **Thinking certificates contain the private key:** certificates contain only the public key and signed metadata.
- **Thinking the CA signature proves the server holds the private key:** TLS `CertificateVerify` proves key possession during the handshake.
- **Thinking a valid certificate grants access:** authentication and authorization are separate steps.
- **Assuming every client hard-fails when OCSP is unreachable:** revocation checking policies vary.
- **Forgetting renewals:** expired certificates break connections under normal validation policies.
- **Committing private keys to repositories:** exposes identity and enables service impersonation.

## 28. Server Certificate Verification Checklist

When diagnosing a TLS connection, proceed in order:

1. Identify the exact hostname or IP the application intends to reach.
2. Inspect which leaf certificate and intermediates the server sends.
3. Check `notBefore`/`notAfter` and the client clock.
4. Build a chain to a trust anchor in the application's actual trust store.
5. Verify signatures, Basic Constraints, Key Usage, EKU, and related policies.
6. Verify SAN matches the reference identifier under DNS/IP rules.
7. Check SNI to confirm the server picked the intended virtual host and certificate.
8. Check revocation status per client policy.
9. Confirm the TLS handshake verifies server possession of the private key.
10. If TLS succeeds yet requests are still rejected, inspect application-layer authorization.
11. Verify renewal automation, full-chain deployment, and expiry monitoring.

## 29. Key Takeaways

- X.509 certificates bind a public key to an identity and usage limits; they never hold private keys.
- CAs sign certificates after verifying requests according to CA policies.
- A Root CA acts as a trust anchor once installed in a trusted trust store; self-signing does not create trust on its own.
- Intermediate CAs provide hierarchy and limit exposure of root keys.
- Chain building finds candidate paths; path validation verifies paths against rules and policies.
- Basic Constraints, Key Usage, and EKU constrain roles for CA and leaf certificates.
- SAN holds DNS or IP identifiers used to verify servers.
- Hostname verification is distinct from chain validation; both are required.
- Wildcard DNS typically covers only one leftmost label, not arbitrary subdomain levels.
- SNI helps the server select a virtual host; it does not prove server identity.
- TLS `CertificateVerify` proves the server holds the matching private key; TLS uses symmetric session keys to protect data.
- CRL, OCSP, and OCSP stapling aid revocation checks, though client policies differ.
- mTLS authenticates both endpoints; authorization remains an application decision.
- Certificate Transparency aids issuance monitoring and does not replace chain or hostname verification.
- Private keys must be protected, renewed, and rotated systematically.
- On TLS errors, distinguish chain, expiry, purpose, SAN, revocation, and application permission failures.
