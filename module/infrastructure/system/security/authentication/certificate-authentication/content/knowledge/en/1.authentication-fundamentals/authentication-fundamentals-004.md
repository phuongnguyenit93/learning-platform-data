# One-Way Authentication, Mutual Authentication, and Trust Boundaries

Certificate-based authentication allows one party to verify the identity of another based on a certificate, certification chain, and proof that the party holds the corresponding private key. In a standard TLS connection, the client authenticates the server to know it is connecting to the right service. With mutual certificate authentication (mutual TLS, commonly abbreviated mTLS), the server also requests and validates the client's certificate. The two models serve different purposes and establish different trust boundaries.

The core design principle is distinguishing three tasks: verifying whether a certificate is attested by a trusted issuing authority, verifying whether the connecting endpoint truly possesses the corresponding private key, and deciding what the authenticated identity is allowed to do. A valid certificate does not automatically grant access to every resource.

The scope of this lesson is general security and protocol concepts. The principles apply independently of programming language, TLS library, or deployment platform.

## What Does a Certificate Confirm?

An X.509 digital certificate binds a public key to identifying information and is signed by a Certificate Authority (CA). A leaf certificate typically contains information such as:

- The subject's public key.
- Subject and identifiers in Subject Alternative Name (SAN), such as DNS names, IP addresses, URIs, or other identifiers per policy.
- Issuer, serial number, and validity period.
- Key Usage and Extended Key Usage (EKU) describing permitted purposes for using the key.
- The CA's signature over the certificate content.

A certificate does not contain the private key. The party being authenticated must prove the ability to use the corresponding private key, typically via a signature during the TLS handshake. Merely sending a certificate file does not prove the sender possesses the private key; certificates can be publicly copied.

A certificate chain typically has the following structure:

```text
Trust anchor (configured point of trust, typically a root CA)
        |
        v
Intermediate CA (intermediate CA, may have multiple tiers)
        |
        v
Leaf certificate (server or client certificate)
        |
        v
Proof of possession (proof of holding private key in handshake session)
```

An intermediate CA signs certificates at the lower tier. The verifier builds and validates a path from the leaf certificate to a trust anchor accepted by local policy. A root certificate does not automatically become trusted just because it is self-signed; it must be installed or distributed into the trusted store through a trustworthy process. Typically, the sender provides the leaf certificate and necessary intermediate CAs; the trust anchor is managed separately by the verifier.

## One-Way Authentication in TLS

In the common one-way model, the client authenticates the server. For example, a browser connects to an HTTPS service. The server sends the service's certificate and proves it holds the corresponding private key. The client checks the certificate chain, service name, and conditions according to its trust policy.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    participant T as Client's Trust Store
    C->>S: Initiate TLS connection
    S-->>C: Server certificate and private key proof
    C->>T: Verify chain and certificate policy
    T-->>C: Accept or reject
    C->>C: Match service name and intended usage
    C->>S: Complete handshake if valid
```

When authentication succeeds, the client has grounds to trust that the TLS endpoint on the other side is the service represented by the certificate and that the party is capable of using the private key. TLS simultaneously establishes session keys to protect data confidentiality and integrity over the transport channel.

In this model, the server does not necessarily authenticate the client's identity at the TLS layer. The client may still have to log in using a password, one-time code, security key, token, or another application authentication mechanism. Therefore, "TLS with a server certificate" does not mean the user has been authenticated.

### What Must the Client Check?

Validation does not stop at the CA's signature. Client policy typically needs to examine the following factors:

1. **Trust path:** each certificate's signature in the chain is valid, and the chain terminates at an accepted trust anchor.
2. **Service identity:** the DNS name or IP address the client intends to connect to must match an appropriate identifier in the certificate's SAN. A valid certificate chain alone does not prove it is the exact server the client intends to reach.
3. **Validity period:** the current time lies between `Not Before` and `Not After`; system clocks need reasonable synchronization.
4. **Intended usage:** Key Usage, EKU, and policy constraints allow the certificate to be used for server authentication.
5. **Algorithms and key strength:** signatures, algorithms, and key sizes meet current security policy.
6. **Certificate status:** check revocation according to system policy and capability, for example via CRL or OCSP.
7. **Path constraints:** CA limits, name constraints, and related certification policies must be satisfied.

If the service name does not match, the certificate has expired, a required intermediate CA is missing, or the chain terminates at an untrusted CA, the client must handle it according to the configured validation policy. Bypassing certificate errors just to "make the connection work" defeats authentication and opens the door to endpoint spoofing.

## Mutual Certificate Authentication (mTLS)

In mTLS, both ends of the connection authenticate each other. The client still checks the server certificate as in the one-way model. In addition, the server requests the client to provide a certificate and verifies that certificate against the trust store and policy designated for client identities.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    participant TC as Client's Trust Store
    participant TS as Server's Trust Store
    C->>S: Initiate TLS connection
    S-->>C: Server certificate and private key proof
    C->>TC: Verify server chain and identity
    TC-->>C: Accept or reject
    S-->>C: Request client certificate
    C-->>S: Client certificate and private key proof
    S->>TS: Verify client chain and policy
    TS-->>S: Accept or reject
    C->>S: Complete handshake and use TLS channel
```

The diagram describes authentication logic at a conceptual level; exact message ordering depends on TLS version and configuration. What matters is that both sides verify the peer's certificate and proof of private key possession before trusting the established identity for the connection.

The server can be configured to require client certificates as mandatory or optional. If mandatory, a missing or invalid certificate typically fails authentication and prevents the connection from being established per policy. If optional, the client may omit sending a certificate; the application must explicitly handle the state of a connection without an authenticated client identity. "No certificate" must never accidentally be treated as a valid identity.

### What Must the Server Check in a Client Certificate?

The server performs checks similar to the client verifying a server, but applies policies designated for the client role:

1. Build a chain from the client certificate to a trust anchor accepted by the server; verify signatures and intermediate CA constraints.
2. Check validity period, algorithms, key strength, and revocation status per policy.
3. Verify Key Usage and EKU appropriate for client authentication, typically `clientAuth` when EKU is used.
4. Verify proof of possession of the private key corresponding to the public key in the certificate.
5. Read the identifier recognized by policy, typically a SAN value or specified Subject attribute; do not assume every name field in the certificate represents an application identity.
6. Map that identifier to a service principal and apply separate authorization after authentication succeeds.

The server can restrict which CAs are allowed to issue client certificates, which identifier types are accepted, or which workload scope may connect. Trusting a broad CA does not mean every certificate issued by that CA should be granted access to the service.

### Both Sides Can Use Different CAs

Mutual authentication does not mean both certificates must be issued by the same CA. Each side's trust store serves a distinct authentication direction:

| Verifying Party | Certificate to Verify | Where Trust Source Is Typically Configured |
|---|---|---|
| Client | Server certificate | Client's trust store or trust bundle |
| Server | Client certificate | Server's trust store or trust bundle |

An organization can use a public CA for Internet-facing servers and a private internal CA for workload client certificates. The server should accept only the CAs, certificate types, and client identifiers allowed by service policy. Adding a CA to a trust store can expand the scope of accepted subjects, so trust bundle changes must be managed as security changes.

## Where Do Trust Boundaries Lie?

A trust boundary is where the system decides which evidence is accepted and which identities are allowed to proceed. In certificate-based authentication, this boundary does not lie solely at the CA. It also lies where trust anchors are distributed, where private keys are held, where certificate names and purposes are verified, where certificates are mapped to principals, and where authorization decisions are made.

```mermaid
flowchart TD
    A[Trust anchors and PKI policies] --> B[Certificate chain validation]
    B --> C[Identity and intended usage checks]
    C --> D[Proof of possession]
    D --> E[Authenticated peer identity]
    E --> F[Map to system principal]
    F --> G[Check permissions by resource and action]
    G --> H[Allow or deny request]
```

Each step answers a different question:

- Did the CA certify the public key bound to this identifier?
- Is the certificate appropriate for the role and service being connected to?
- Did the connecting endpoint prove it holds the private key?
- Which account, service, or workload does the identity in the certificate map to?
- Does that principal have permission to perform the specific action on the specific resource?

These questions should not be collapsed into a single "certificate is valid" condition. A certificate signed by a trusted CA may belong to a client that has no permission to call an administrative API. Authentication answers "who is the peer according to policy"; authorization answers "what is that peer allowed to do".

### Identifiers in Certificates and Identity Mapping

For servers, SAN typically contains the DNS names or IP addresses the client must verify. For clients, SAN may contain a workload identity URI, DNS, email, or an identifier following organizational convention. Subject Distinguished Name may also participate in mapping, but policy must clearly define which field is the authoritative identity source.

Avoid mapping permissions using only part of a display name or an unconstrained CN. Two different certificates can have the same display value; a trusted CA may issue many types of certificates for many purposes. The system should check issuer, SAN, EKU, CA policy, and required identity attributes before mapping a principal. If serial numbers or fingerprints are used, account for the fact that renewed certificates will have new values and require a mapping update process.

## Boundaries When TLS Terminates at a Proxy or Gateway

In architectures with reverse proxies, load balancers, or API gateways, the TLS connection from the client may terminate at the intermediary device. In that case, the proxy directly verifies the client certificate. The connection from the proxy to the backend service is a separate connection with its own TLS policy.

```text
Client -- mTLS --> Proxy / Gateway -- TLS or mTLS --> Backend Service
     |                    |                                 |
     |                    |                                 |
     +-- proves key ------+                                 |
                          +-- validates client cert         |
                          +-- forwards verified identity
```

If the backend service merely receives a header like `X-Client-Cert-Subject`, that does not by itself prove the original client had a valid certificate. The header is trustworthy only when the proxy has validated the certificate, stripped any same-named headers sent externally, written the normalized value, and the backend service only accepts traffic from the proxy over a protected channel. If a client can reach the backend service directly or set the header itself, the trust boundary is broken.

If the proxy uses mTLS with the backend service, the certificate on that hop typically authenticates the proxy's identity or proxy workload. It does not automatically prove the original client's identity. To pass end-to-end identity, the system needs a protected identity-propagation mechanism explicitly verified on the receiving side. In service mesh environments, distinguish each proxy/service's workload identity from the end-user identity at the application layer.

## Private Key Management and Certificate Lifecycle

The trustworthiness of authentication depends on protecting private keys. If a private key is stolen, an attacker can prove key possession and impersonate the subject for as long as the certificate remains accepted. Important management measures include:

- Generate keys in a controlled environment; consider HSMs, TPMs, or protected key stores when risk warrants it.
- Restrict read and usage permissions for keys; avoid distributing one shared private key across multiple services or environments.
- Track expiration dates and automate issuance, distribution, and certificate replacement.
- Establish revocation and compromised-key response procedures, including key rotation, certificate revocation, and blast-radius investigation.
- Manage CAs, trust anchors, and trust bundles under change control, testing before broad rollout.
- Ensure accurate system clocks to evaluate certificate validity windows and revocation status data.

CRL and OCSP are common mechanisms for providing revocation status. Checking can be affected when status services are unreachable. A "soft fail" policy can preserve availability but accepts the risk of continuing to trust an unchecked certificate; "hard fail" reduces the chance of accepting a revoked certificate but can disrupt connections when checking infrastructure suffers an outage. The choice must be based on the service's threat model and availability requirements. Short-lived certificates and automated rotation reduce the window of risk, but do not completely replace incident response procedures for compromised keys.

## Misconfigurations and Troubleshooting Analysis

| Symptom | Possible Cause | What to Check |
|---|---|---|
| Client reports untrusted issuer | Missing intermediate CA, trust anchor not installed, or invalid chain | Check sent chain, certification path, and trust store for the right environment |
| Certificate is valid but hostname mismatches | SAN does not contain the accessed DNS/IP or client connected to the wrong endpoint | Compare actual hostname with SAN and routing configuration |
| mTLS fails due to missing client certificate | Server requires mandatory certificate but client did not send one or lacks corresponding key | Check certificate requirement policy and client-side key store |
| Client certificate rejected | CA not accepted, wrong EKU, expired, revoked, or identifier not mapped | Check each verification condition and the service's principal policy |
| Connection succeeds but API returns permission denied | TLS authentication succeeded but principal lacks business permissions | Check identity mapping step and authorization policy |
| Backend does not receive original client identity | TLS terminates at proxy or identity header is not properly protected | Check TLS boundaries, direct backend access paths, and identity-forwarding mechanism |
| Intermittent failures | Clock skew, inconsistent trust configurations, certificate rotation, or inconsistent revocation status | Compare timestamps, trust bundles, deployment versions, and verification logs at each hop |

During investigation, record the leaf certificate, issuer, SAN, EKU, validity period, trust anchor used, and the failing verification step. Do not disable certificate verification or accept all CAs as a temporary troubleshooting measure; doing so turns a diagnosable configuration error into an identity spoofing vulnerability.

## Testing and Review Criteria

A certificate-based authentication design should be tested on both success and rejection paths. A test suite should include:

1. Valid server certificate, matching SAN, matching EKU, and chain terminating at a trust anchor are accepted.
2. Expired, not-yet-valid, or SAN-mismatched server certificates.
3. Missing intermediate CA, untrusted CA, or invalid certificate signature.
4. Certificate with wrong intended usage, algorithm, or key policy.
5. mTLS with valid client certificate and valid proof of private key possession.
6. mTLS when client sends no certificate, sends a certificate from an unaccepted CA, or sends an expired/revoked certificate.
7. Certificate authenticated, but principal lacks permission to invoke the requested action.
8. TLS terminated at a proxy: forged headers from client are stripped and backend trusts only proxy-authenticated identity over a protected channel.
9. Trust anchor or certificate rotation: parties transition as planned without inadvertently expanding trust scope.

During review, confirm whether one-way or mutual configuration is intentional; each side's trust store contains the right CAs; service name verification is enabled; client certificates are required at the right strictness; identities are clearly mapped; and authorization occurs after authentication. Testing both misconfigurations and lifecycle changes helps uncover trust boundaries that have expanded unintentionally.

## Conclusion

One-way authentication typically helps the client verify the server; mTLS adds a step where the server verifies the client using a certificate and proof of private key possession. Each side needs its own trust policy, and certificates do not need to be issued by the same CA. Security boundaries also depend on key management, identity verification, principal mapping, authorization, and handling of intermediate TLS termination points. Failures at these steps must be handled per explicit policy; thread safety, access permissions, or user identity must never be inferred solely from a successful TLS handshake.
