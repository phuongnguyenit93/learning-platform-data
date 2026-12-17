# Comparing One-Way TLS Authentication with Certificate-Based Mutual Authentication

TLS protects data exchanged over a channel through encryption and integrity checks. When using certificate-based authentication, TLS also helps parties verify each other's identity during the handshake. **One-way TLS authentication** typically means the client verifies the server's certificate. **Mutual TLS authentication** (mTLS) requires both the client and server to verify each other's certificates.

The core difference lies in which party must prove its identity at the TLS layer. In one-way TLS, the server is authenticated via certificate, while client identity is usually handled at the application layer if needed. In mTLS, the client also presents a certificate and proves control of its private key; the server verifies the client certificate before accepting that identity. Both models encrypt and protect data integrity. mTLS adds cryptographic client authentication, not stronger encryption.

## 1. One-Way TLS Authentication

In the one-way certificate model, the server presents a certificate to the client. The client checks the certificate and verifies that the server it is connecting to controls the corresponding private key. The server does not require client identity at the TLS layer, so the TLS session does not inherently provide a cryptographic client identity to the server.

Conceptual flow:

```text
Client                                      Server
   │                                         │
   │──────── ClientHello ──────────────────>│
   │<─────── ServerHello ───────────────────│
   │<─────── Certificate (server) ──────────│
   │<─────── CertificateVerify ─────────────│
   │<─────── Finished ──────────────────────│
   │                                         │
   │  Check chain, name, validity, purpose   │
   │  and verify proof of key possession     │
   │                                         │
   │──────── Finished ─────────────────────>│
   │                                         │
   │<══════ protected TLS channel ══════════>│
```

The diagram focuses conceptually on certificate authentication messages; message order and details vary by TLS version and negotiation method. In a typical certificate handshake, the client verifies the server certificate path to an accepted trust anchor, checks the expected server identity, and verifies proof of private key possession bound to the handshake session.

After TLS is established, the client may send application-layer credentials, such as account credentials, tokens, or another authentication mechanism. That is a separate step. One-way TLS alone does not prove which user or service the client is.

## 2. Certificate-Based Mutual TLS Authentication (mTLS)

In mTLS, both parties authenticate their peer using certificates. The client verifies the server certificate just as in one-way TLS. At the same time, the server requests the client to present a certificate and verifies that certificate against policies for client identity.

Conceptual flow:

```text
Client                                      Server
   │                                         │
   │──────── ClientHello ──────────────────>│
   │<─────── ServerHello ───────────────────│
   │<─────── Certificate (server) ──────────│
   │<─────── CertificateVerify ─────────────│
   │<─────── CertificateRequest ────────────│
   │                                         │
   │──────── Certificate (client) ─────────>│
   │──────── CertificateVerify ───────────>│
   │──────── Finished ────────────────────>│
   │                                         │
   │  Client verifies server                 │
   │  Server verifies client                 │
   │                                         │
   │<══════ protected TLS channel ══════════>│
```

In TLS 1.3, the server sends `CertificateRequest` to request a client certificate during the handshake. The client can send a `Certificate` chain and a `CertificateVerify` message to prove control of the corresponding private key. If there is no suitable certificate or key-possession proof is invalid, the outcome depends on whether the server configures client authentication as mandatory or optional. With a mandatory policy, the handshake must fail if the client fails to provide valid proof.

In TLS 1.2, certificate-based client authentication is also performed during the handshake via certificate request, client certificate, and corresponding signature proof messages. Protocol details differ from TLS 1.3, but the principle remains unchanged: the server must verify the client's certificate and control of its private key.

## 3. Direct Comparison of the Two Models

| Criterion | One-Way Certificate TLS | Mutual Certificate TLS (mTLS) |
|---|---|---|
| Identities authenticated at TLS layer | Server authenticates to client | Server and client authenticate each other |
| Server certificate | Verified by client | Verified by client |
| Client certificate | Not required at TLS layer | Presented by client when requested by server |
| Client certificate verifier | None in basic one-way TLS flow | Server or TLS-terminating component |
| Proof of private key possession | Server proves control of its private key | Both server and client prove control of their respective private keys |
| How client is identified | Typically via application-layer auth or another mechanism | Can rely on identity bound to the client certificate |
| Trusted CA management | Client needs to trust CA issuing server cert | Client and server need appropriate trust policies for peer certs; the two CA sets may differ |
| Operations | Simpler on the client side | Requires issuing, distributing, rotating, and revoking client certificates |
| Common use cases | Websites and public services | Service-to-service communication, managed devices, partner APIs, and internal environments |

The two models do not differ in channel encryption goals. If negotiation succeeds, both establish session keys to protect data. mTLS adds certificate-based client identity verification at the TLS layer.

## 4. What Each Party Must Check

Certificate authentication is not just checking a CA signature. The verifying party must enforce policies suited to the certificate's role.

### 4.1. Client Checking the Server Certificate

In both one-way TLS and mTLS, the client generally must:

1. Build a path from the server certificate to an accepted trust anchor.
2. Verify signatures on the certificate and intermediate CAs.
3. Check validity period and revocation status according to policy.
4. Match the connected server name against the appropriate SAN, typically `dNSName` or `iPAddress`.
5. Check Key Usage, Extended Key Usage, and constraints related to server authentication.
6. Verify that the server proves control of the corresponding private key during the handshake.

A certificate signed by a trusted CA whose SAN does not match the target name still fails to authenticate the expected server. Similarly, a structurally valid certificate that is expired, revoked, or unsuitable for the intended purpose must be rejected per policy.

### 4.2. Server Checking the Client Certificate in mTLS

When authenticating a client by certificate, the server generally must:

1. Request the client certificate according to authentication policy.
2. Build and verify the client certificate path to a trust anchor accepted by the server.
3. Check validity period, revocation status, and cryptographic algorithms.
4. Check whether Key Usage and EKU fit the client authentication role.
5. Determine client identity from the policy-specified field, such as a SAN containing a URI, DNS, or other identifier.
6. Verify the signature proving the client controls the corresponding private key.
7. Map the authenticated identity to application-layer access permissions.

The server should not accept a client certificate merely because it was signed by some public or internal CA. The set of accepted trust anchors and certificate types must be bounded by the trust domain and client role.

## 5. Both Sides Do Not Need the Same CA

"Mutual" describes the authentication directions, not that both sides must use the same CA, same certificate, or same policy. The client may trust one set of CAs issuing server certificates; the server may trust a separate set of CAs issuing client certificates.

Example:

```text
Client verifies server:
  Server certificate → Service CA → Client-side trust anchor

Server verifies client:
  Client certificate → Device/Partner CA → Server-side trust anchor
```

Separating the two trust domains limits blast radius. A CA authorized to issue certificates for public servers is not necessarily authorized to issue identities for internal clients. The server can restrict client certificates by CA, policy OID, EKU, SAN, or governed attributes.

Using the same CA for both directions can still be valid if issuance policies and workflows clearly separate roles. However, client authentication rights must never be inferred merely because a certificate was signed by a CA trusted for server authentication.

## 6. Distinguishing Certificate Authentication from Authorization

A certificate helps verify a peer's identity or attributes. It does not automatically decide which resources the peer can access. After authenticating the client in mTLS, the system must map the verified identity to permissions.

For example, a certificate may confirm the client is `service-inventory`. That does not mean the service is authorized to read billing data or change administrative configuration. Authorization policy must define:

- Which identities can access which resources.
- Which operations are permitted: read, write, update, delete, or admin.
- Data scopes and tenants the identity may use.
- Additional conditions such as environment, time, risk level, or device state.
- How permissions are revoked when certificates, accounts, or partnerships change.

An arbitrary CN value or Subject string should not be used as an authorization rule unless that identifier is verified by the CA and governed by explicit policy. Prefer a stable identifier with controlled issuance and mapping rules.

## 7. When to Use One-Way TLS?

One-way TLS is typically suitable when the primary goal is to ensure the client connects to the right server and to protect data in transit. The client may be a browser, user app, or a service calling a public API.

Advantages:

- Certificate issuance workflows focus primarily on the server side.
- Users do not need to install and protect individual client certificates in the basic model.
- Suits services that must reach many centrally unmanaged clients.
- Can combine with application-layer user authentication using passwords, tokens, or other identity mechanisms.

Limitations:

- The server gets no cryptographic client identity from one-way TLS.
- Relying solely on TLS without application authentication leaves the server unaware of which user or service sent the request.
- Application authentication must be designed separately, including credential management, revocation, and authorization.

A good example is a public website: users need to verify the real website, while user identity is verified afterwards using an account or separate login mechanism.

## 8. When to Use mTLS?

mTLS fits when both sides need connection-layer identity verification and can manage certificates for participants. Common scenarios:

- Internal service-to-service communication.
- Partner APIs needing to identify the exact calling system.
- Devices or machines connecting to management platforms.
- Administrative or data-transfer channels between infrastructure components.
- Systems needing to restrict access by cryptographic workload or device identity.

Advantages:

- The server can verify client identity right in the TLS handshake.
- Certificates and private keys provide an identification mechanism without sending shared passwords in every request.
- Policies can restrict CA, EKU, SAN, and certificate attributes per client group.
- Can reduce reliance on static tokens or widely distributed credentials when key issuance and protection are well designed.

Costs and Limitations:

- Every client needs a certificate identity and a protected private key.
- Requires issuance, renewal, key replacement, revocation, and certificate distribution workflows.
- The server must manage trusted CAs, identity mapping, and authorization policies.
- CA or private key incidents can affect many connections; monitoring and response are required.
- Partner integrations can be more complex due to coordinating trust stores, identifiers, and lifecycles.

## 9. Mandatory mTLS and Optional mTLS

A server can request client certificates in two primary ways:

- **Mandatory (required):** the client must provide a suitable certificate and prove private key control. If the certificate is missing or verification fails, the connection is not accepted per policy.
- **Optional (optional):** the server requests or allows a certificate but may continue the connection when the client does not provide one, depending on configuration and protocol. The application must clearly distinguish connections without certificate identity from certificate-authenticated connections.

Optional mode is useful during transitions or when an endpoint serves multiple client groups. However, if the application accidentally treats every successful TLS connection as client-authenticated, optional mode can create an authorization vulnerability.

A secure design must clearly specify behavior for:

| Situation | Mandatory mTLS | Optional mTLS |
|---|---|---|
| Client sends valid certificate | Proceed if other checks pass | May proceed with verified certificate identity |
| Client sends no certificate | Reject client authentication | May proceed with unauthenticated-by-certificate state |
| Invalid chain or expired certificate | Reject | Typically reject invalid certificate; must not fall back to authenticated state |
| Valid certificate, identity unauthorized | TLS may authenticate, app must deny operation | App must deny operation similarly |

Certificate verification errors should never be turned into an anonymous login that continues allowing access to mTLS-protected resources. If a fallback mode exists, resources and permissions allowed in that mode must be defined separately.

## 10. General mTLS Deployment Workflow

An mTLS deployment must manage both sides of the authentication relationship:

1. **Define identity and scope:** list services, devices, or partners needing authentication; specify which identifiers go into certificates.
2. **Design CA domains:** decide which CAs may issue server certificates and which may issue client certificates; define corresponding trust anchors.
3. **Generate and protect keys:** each side generates its own key pair; private keys are stored in appropriate keystores and not distributed with public certificates.
4. **Request and issue certificates:** submit the public key and identifying info; the CA verifies identity or control per policy.
5. **Configure server side:** install server certificate, needed chain, private key, and client certificate request policy.
6. **Configure client side:** install trust anchors to verify the server; install client certificate and private key usage rights if mTLS requires it.
7. **Build verification policy:** specify chain, SAN, EKU, Key Usage, validity, revocation, and algorithm checks in both directions.
8. **Map identity to permissions:** define which certificate identities may call specific resources and operations.
9. **Test:** test valid certificates, missing certificates, wrong CA, wrong SAN, expired, revoked, wrong EKU, and mismatched keys.
10. **Deploy and monitor:** track handshake errors, expiring certificates, CA changes, identity mapping failures, and anomalous behavior.

## 11. Managing the Client Certificate Lifecycle

mTLS increases the number of certificates to manage because both servers and clients may hold certificates. Each client identity must be tracked throughout its lifecycle:

- **Issuance:** verify service, device, or partner identity before issuing.
- **Distribution:** deliver public certificates and needed chains; protect private keys within the subject's environment.
- **Usage:** restrict keys to client authentication and the right identity.
- **Renewal:** issue a new certificate before expiration, re-verifying identity per policy.
- **Key rotation:** generate a new key pair on schedule or when compromise is suspected.
- **Revocation:** invalidate certificates when devices are lost, services are decommissioned, keys are exposed, or partners are no longer permitted.
- **Decommissioning:** delete or disable old keys, update identity lists and associated permissions.

The server must check revocation status per policy and have ways to enforce permission changes. If a client identity is revoked while old session caches or tickets remain accepted, changes might not take effect immediately. Session resumption and open connections must be managed alongside the certificate lifecycle.

## 12. Common Mistakes When Deploying mTLS

- **Installing client certificates without validating them:** chain, validity, EKU, SAN, revocation status, and proof of possession must all be verified.
- **Trusting every CA in the trust store:** restrict CAs permitted to issue client identities to the appropriate trust domain.
- **Using the same policy for server and client certificates:** the two roles may require different EKUs, identifiers, and CA sets.
- **Confusing authentication with authorization:** a valid certificate does not automatically grant access to all resources.
- **Treating optional mTLS as mandatory:** the application must know whether the connection actually authenticated the client via certificate.
- **Accepting bad certificates and silently downgrading:** verification failures should not become high-privilege anonymous identities.
- **Not managing revocation:** certificates of decommissioned services or devices can still be accepted if status is not updated.
- **Not rotating session tickets during emergency revocation:** old sessions may continue inheriting previously authenticated identities.
- **Using one certificate for multiple unrelated identities:** blast radius expands when a key is compromised.
- **Not protecting client private keys:** uncontrolled distribution of key files defeats the value of mTLS.
- **Not monitoring expiration:** expired client certificates can cause widespread outages without alerts and renewal plans.

## 13. Illustrative Scenarios

### 13.1. Public Website

A user visits a website. The browser verifies the server certificate and domain name, then establishes a TLS channel. The website authenticates the user via an account or application-layer mechanism. This is the certificate-based one-way TLS model at the TLS layer.

### 13.2. Two Internal Services Calling Each Other

Service A connects to Service B. A verifies B's server certificate. B simultaneously requires A to present a client certificate. B verifies A's CA, service identity, and proof of private key possession. Afterwards, B maps A's identity to API call permissions. This is mTLS.

### 13.3. Partner API Integration

An organization lets partners call an API via mTLS. Each partner is issued a client certificate with a unique identifier. The server trusts only approved partner CAs or issuance profiles; identity in the certificate maps to granted API scopes. When the contract ends, the certificate is revoked and related permissions removed; old sessions are also handled per policy.

## 14. Model Selection Review Checklist

Before choosing one-way TLS or mTLS, confirm:

- Does client identity need to be verified at the TLS layer, or only server identity?
- Are clients centrally managed enough to issue, protect, and rotate certificates?
- Which CA verifies client identities and which trust anchors does the server accept?
- Do client certificates have appropriate EKU, SAN, Key Usage, and validity periods?
- How does the server handle missing certificates, invalid certificates, or unauthorized identities?
- How is certificate identity mapped to application-layer permissions?
- Are processes in place for revocation, renewal, key replacement, and compromised certificates?
- How are session resumption and open connections handled when identity or permissions change?
- Are handshake errors, expiring certificates, and unusual key usage monitored?
- Can parties test and coordinate trust store updates when CAs or policies change?

Certificate-based one-way TLS authenticates the server to the client and fits when client identity is handled at another layer or requires no TLS authentication. mTLS authenticates both sides, enabling the server to identify the client via certificate and proof of private key possession. In return, mTLS demands systematic management of client identities, CAs, certificates, keys, revocation, and authorization. In both models, certificate authentication must be separated from authorization, ensuring every decision relies on the verifier's exact trust anchors and policies.

## Reference Standards

- RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3.
- RFC 5246 — The Transport Layer Security (TLS) Protocol Version 1.2.
- RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and Certificate Revocation List (CRL) Profile.
