# Mandatory or Optional Client Certificate Mode

In mutual TLS (mTLS), the server can require the client to present a digital certificate to prove its identity. During deployment, a decision must be made as to whether the client certificate is **mandatory** or **optional**. In mandatory mode, the connection proceeds only when the client provides a certificate that passes verification checks. In optional mode, the server can accept a client that does not present a certificate, but it must clearly recognize that the connection has no certificate-authenticated client identity.

This choice directly affects the trust boundary. If a system permits connections without a certificate yet the application treats those connections as authenticated, callers can access resources beyond their granted permissions. Conversely, requiring certificates at an access point serving diverse client groups may block clients that have not been issued certificates.

This lesson explains how to choose and enforce both modes at a general system-security level, independent of programming language and deployment platform.

## Objectives

After this lesson, learners can:

- Distinguish requesting a certificate from requiring a valid certificate.
- Explain server and client behavior when a certificate is requested but the client has no suitable certificate.
- Distinguish mandatory mode, optional mode, and one-way authentication.
- Identify client certificate verification conditions, including trust chain, validity, purpose, and proof of private key control.
- Design how certificate identities map to application permissions without treating optional connections as authenticated.
- Build a test matrix covering certificate present, no certificate, and invalid certificate cases.

## 1. What Role Does the Client Certificate Play in mTLS?

In standard TLS with server authentication, the client verifies the server's certificate. The server proves its service identity and the client establishes a secure channel to the intended service.

With mTLS, the server also requires the client to prove its identity using a certificate. Each side verifies the other according to policy:

~~~text
SERVER AUTHENTICATION
Client     ---------------------->  Server
           verify server certificate

MUTUAL AUTHENTICATION
Client     <--------------------->  Server
           verify certificates
           of both parties
~~~

A client certificate typically represents a user, device, service, or organization. It contains a public key and identifying information signed by a CA. During the handshake, the client must also prove control of the corresponding private key; sending a copy of the certificate alone is insufficient to prove key usage rights.

The server must then map the authenticated identity to a managed profile or subject. Validating the certificate does not automatically grant permission to read data, call APIs, or perform administrative operations.

## 2. Distinguishing Requesting a Certificate from Requiring a Certificate

Two decisions must be clearly separated:

1. **Does the server ask the client to present a certificate during the handshake?**
2. **If the client does not present a certificate or lacks a suitable certificate, does the server allow the connection to proceed?**

A server may send a certificate request yet still let the handshake proceed if the client has no certificate. This is optional authentication mode. If the server requires a valid certificate and rejects the connection when no suitable certificate is received, that is mandatory mode.

| Mode | Server Requests Certificate? | Client Presents No Certificate | Authentication Meaning |
|---|---|---|---|
| No certificate-based client auth | No | Handshake proceeds with server auth | No client identity verified by certificate |
| Optional | Yes | May proceed if policy allows | A connection without a certificate must be treated as unauthenticated by mTLS |
| Mandatory | Yes | Handshake rejected or unaccepted | Only clients with valid certificates may establish connections per policy |

Therefore, "sent a certificate request" does not mean "authenticated the client." The final handshake state and application decisions must reflect whether the client actually provided a valid identity.

## 3. Behavior During the TLS Handshake

### Server Sends CertificateRequest

When client authentication is needed, the server sends a certificate request message during the handshake. The request may indicate certificate types, signature algorithms, and CAs that the server accepts or prefers the client to select.

The CA list in the request helps the client select a suitable certificate. It does not replace the trust store or verification policy on the server side. The server must still independently verify the certification chain and identity of the received certificate.

### Client Has a Suitable Certificate

If the client has a certificate meeting the request, it sends the certificate and handshake proof showing it controls the corresponding private key. The server verifies the handshake signature, certification chain, intended usage, validity period, revocation status, and other policies.

If all mandatory conditions pass, the server can confirm the client identity and continue establishing the connection.

### Client Lacks a Suitable Certificate

If the client has no suitable certificate, the protocol lets the client indicate it has no certificate to send, depending on the TLS version. In TLS 1.2, the client may send an empty certificate list. In TLS 1.3, the client sends an empty Certificate message when no appropriate certificate exists.

Next, behavior depends on server policy:

- In mandatory mode, the server rejects the connection because the required proof of identity was not received.
- In optional mode, the server may continue the handshake but must mark the connection as having no client certificate authentication.

### Client Sends a Certificate, but It Is Invalid

Optional mode usually only means accepting the absence of a certificate. It should not be interpreted as ignoring an invalid certificate that was presented. If a client sends a certificate with a bad signature, expiration, untrusted chain, wrong purpose, or fails to prove private key control, a secure policy should generally reject authentication and potentially reject the entire connection.

Some products offer specific configuration options for handling untrusted certificates. Do not rely on option names or generic assumptions; verify actual behavior and ensure the application never treats an invalid certificate as an authenticated identity.

## 4. Key Differences Between TLS 1.2 and TLS 1.3

Both TLS 1.2 and TLS 1.3 support requesting client certificates during the handshake, though message structure and placement differ.

| Aspect | TLS 1.2 | TLS 1.3 |
|---|---|---|
| Certificate request | Server sends CertificateRequest during handshake | Server sends CertificateRequest during handshake |
| No suitable certificate | Client may send Certificate with an empty list | Client sends an empty Certificate |
| Server decision | Server decides whether to continue without a certificate | Server decides whether to continue without a certificate |
| Key control proof | Client signs handshake data per protocol mechanism | Client sends CertificateVerify to prove private key control |
| Post-handshake authentication | No standard post-handshake client auth mechanism like TLS 1.3 | Can use post-handshake authentication when supported and negotiated |

In both versions, the client sending an empty certificate list does not by itself determine whether the connection succeeds or fails. Server policy determines mandatory vs. optional mode.

TLS 1.3 also supports post-handshake client authentication in some cases. This mechanism does not mean an application can arbitrarily elevate an unauthenticated connection to authenticated. The server must request, complete, and verify that flow before permitting operations requiring client identity.

## 5. Client Certificate Verification Conditions

When a client presents a certificate, the server must verify it thoroughly. It should not merely check that the certificate is parseable or signed by some CA.

### Trust Chain

The server builds a path from the client certificate to a CA or trust anchor permitted for client authentication. Use a CA set tailored to the client group or partners, rather than accepting every CA in an overly broad trust store when unnecessary.

### Identity

Identifying information in the certificate must map to a registered subject. This can use Subject, Subject Alternative Name, or attributes per an agreed certificate profile. Mapping rules must be unambiguous, unique within the required scope, and not rely on arbitrary client-asserted name strings.

### Validity Period and Revocation Status

The certificate must fall within Not Before and Not After at the time of evaluation. The server must also check revocation status per policy, such as via OCSP, OCSP stapling, CRL, or an organization-used status mechanism.

### Intended Usage and Key Type

If the certificate has Extended Key Usage (EKU), the `clientAuth` purpose must align with client authentication. Key Usage and key type must permit the signing operation needed in the handshake. If the certificate was issued for another purpose, it should not be accepted merely because the trust chain is valid.

### Proof of Private Key Control

The server must verify proof in the handshake that the client controls the private key corresponding to the public key in the certificate. A copy of a certificate can be public and copied; it does not prove the sender has permission to use the private key.

### Other Constraints

The server must enforce Basic Constraints, CA Key Usage, path length, Name Constraints, critical extensions, and relevant path policies. A client certificate validly signed by a CA does not exempt these checks.

## 6. Mandatory Mode: When to Use It?

Mandatory mode is suitable when every client allowed access must have a pre-registered cryptographic identity. Examples:

- Communication between managed internal services.
- Organization-owned devices connecting to control gateways or sensitive services.
- Partner APIs restricted to certificate-issued organizations.
- Administrative systems requiring strong authentication for all connections.

### Advantages

- Prevents anonymous clients from passing through a connection point requiring mTLS.
- Clear authentication policy that is easy to audit at the connection boundary.
- Ties client identity to registered certificates and profiles.
- Reduces risk of the application accidentally processing requests from unauthenticated clients.

### Operational Costs and Risks

- Each client must be issued, distributed, and protected with a certificate and private key.
- Expired, revoked, or unrenewed certificates can disrupt connections.
- New clients must be registered and issued credentials before accessing.
- The system must handle key lifecycles, device replacements, ownership transfers, and revocations.
- If the server uses the wrong or overly narrow CA set, legitimate clients may be rejected.

### Deployment Prerequisites

Before enabling mandatory mode, ensure:

1. A process for verifying client identity and issuing certificates.
2. A secure channel for distributing certificates and private keys.
3. An inventory of clients, owners, and certificate lifetimes.
4. Renewal, revocation, and key replacement workflows.
5. A dedicated trusted CA set and verification policy for clients.
6. Monitoring for authentication errors and client support.
7. A credential reissuance plan when devices are lost or replaced.

Without issuance and revocation processes, mandatory mTLS can create hard-to-recover operational outages.

## 7. Optional Mode: When to Use It?

Optional mode is appropriate when a single endpoint serves multiple client groups, only some of which possess client certificates. Examples:

- A service gateway receiving both certificate-bearing internal clients and external clients using another authentication mechanism.
- A transition phase migrating from non-certificate authentication to mTLS.
- A service supporting certificate-bearing clients for advanced features while allowing another group to access public features.

### Benefits

- Supports phased migration without forcing all clients to be issued certificates immediately.
- Can serve different client groups at the same endpoint if authorization is clearly designed.
- Allows exposing public or low-sensitivity functions to clients without certificates.

### Risks

- Connections without certificates can still complete TLS; the application might confuse them with authenticated connections.
- Some processing flows might skip checking certificate status before granting access.
- If certificate identity is used to grant permissions but authentication status is not accurately propagated, identity confusion can occur.
- Switching from optional to mandatory can break unregistered clients.

### Safety Rules for Optional Mode

- Clearly distinguish the state of having a valid certificate from having no certificate.
- If the client presents no certificate, allow only flows that do not require mTLS identity.
- If the client presents a certificate that is invalid, handle it according to rejection policy; do not silently downgrade to anonymous state.
- Do not map uncertificated connections to a default broad-privilege account.
- Enforce authorization at the application layer for every request.
- Log authentication status and rejection reasons.
- Set a deadline for the optional phase if it is used to transition to mandatory.

## 8. Decision Matrix for Client Cases

Policy must predefine desired outcomes for each situation. The table below is a template for organizations to adapt:

| Case | Mandatory Mode | Safe Optional Mode |
|---|---|---|
| Client sends valid certificate and proves private key | Accept connection, then authorize | Accept connection, mark client identity as authenticated |
| Client sends no certificate | Reject | May proceed, but without mTLS identity |
| Client sends expired certificate | Reject | Reject certificate; do not treat as authenticated client |
| Client sends certificate not signed by trusted CA | Reject | Reject certificate per policy |
| Client sends wrong-purpose certificate | Reject | Reject certificate per policy |
| Client fails to prove private key control | Reject | Reject authentication; must not assign identity from certificate |
| Client has valid certificate but lacks app permission | Connection may authenticate, request denied | Connection may authenticate, request denied |

Key distinction: in optional mode, the absence of a certificate may be permitted; sending an invalid certificate should not become a way to bypass checks.

## 9. Authentication and Authorization Must Be Separated

After validating the certificate, the server can tell which service, device, or user the client is. The application still needs to decide what that identity is permitted to do.

For example, two services both have valid certificates:

- The reporting service is only permitted to read aggregated data.
- The administrative service is permitted to modify configurations within approved scope.

Both complete mTLS, yet their permissions differ. The same permissions should not be granted solely because both certificates were issued by a trusted CA.

In optional mode, the application must at minimum distinguish:

- Client authenticated by certificate with mapped identity.
- Client presented no certificate and has no mTLS identity.
- Client presented a certificate but authentication failed.

Do not merge the latter two states into a single "connected" state. A successful handshake state only says a TLS channel was established; it does not prove the client has an identity or access rights.

## 10. Trust Boundaries and Deployment Architecture

In architectures with load balancers, reverse proxies, API gateways, or security gateways, determine which component actually terminates TLS.

### TLS Terminated at Proxy or Gateway

If a proxy terminates TLS from the client, the proxy is the component that receives and verifies the client certificate. The connection from the proxy to the backend server is a separate connection. Backend servers should not automatically trust a header containing client identity unless:

- Only the proxy is allowed to send that header.
- The proxy-to-backend connection is authenticated and protected.
- Headers from external clients have been stripped or overwritten.
- The propagated identity has protected provenance and integrity.
- The backend enforces an explicit trust policy toward the proxy.

If the backend also needs independent cryptographic authentication, mTLS can be used between the proxy and backend. This is a separate authentication relationship and does not automatically inherit the end-client's identity.

### TLS Terminated at the Target Service

If TLS terminates directly at the service, that service must request, verify, and map the client certificate. All nodes or deployment zones must have consistent policies to avoid some nodes unexpectedly enforcing mandatory mode and others optional mode.

### Prevent Optional Mode from Being Misunderstood Downstream

If a proxy permits clients without certificates but the backend assumes every request coming from the proxy has been mTLS-authenticated, the trust boundary has been misunderstood. Authentication status must be propagated securely, and the backend must trust only verified sources.

## 11. Transitioning from Optional to Mandatory

An organization can start with optional mode to measure clients, then transition to mandatory. The transition requires data and clear milestones.

### Phase 1: Observation

- Enable certificate requests while allowing clients without certificates to proceed to appropriate functional scopes.
- Record groups of clients with valid certificates, without certificates, and with failing certificates.
- Identify owners of uncertificated clients.
- Do not grant sensitive permissions to connections lacking mTLS identity.

### Phase 2: Issuance and Support

- Verify identities of clients needing continued access.
- Issue certificates and private keys via secure processes.
- Distribute certificates, intermediate chains, and appropriate CA configurations.
- Test renewal, revocation, and key replacement.
- Pilot across representative client groups.

### Phase 3: Narrowing Optional Scope

- Move ready groups to mandatory requirements.
- Restrict uncertificated clients to public functions or migration environments.
- Communicate final deadlines to remaining clients.
- Monitor errors and assist remediation by owner.

### Phase 4: Mandatory Enforcement

- Switch policies at TLS termination points to mandatory.
- Reject clients not providing valid certificates.
- Check all nodes, zones, gateways, and fallback paths.
- Monitor authentication failures and confirm legitimate clients continue working.
- Remove exception configurations once no longer needed.

If a client cannot upgrade, decide whether to decommission it, provide a separate access point with restricted permission scope, or maintain a time-bound exception. Do not quietly leave optional mode enabled indefinitely for a sensitive service.

## 12. Operational Errors and Scenarios

### Client Sends No Certificate

In mandatory mode, reject the connection and log that client authentication proof was missing. In optional mode, allow only functional scopes not requiring mTLS identity.

### Client Sends an Untrusted Certificate

Check the issuing CA, intermediate chain, trust store, and certificate purpose. Do not automatically add new CAs to the trust set just to make connections succeed. Expanding trust requires approval.

### Client Sends an Expired or Revoked Certificate

Reject the certificate per policy. Require reissuance or key replacement if needed. Do not fall back to an anonymous state to bypass certificate errors if the client attempted certificate authentication.

### Client Lacks the Private Key

A copy of the certificate can be publicly distributed, yet cannot complete proof of private key control. Reissue or recover keys per approved procedures; sending a certificate must never be treated as sufficient.

### Server Changes Trusted CAs

Changing the CA set can cause valid clients to be rejected or expand the scope of accepted clients. Test paths, roll out changes under control, and monitor affected client groups.

### Session Resumption After Revocation

Resumed sessions may not re-execute the full certificate exchange. If a client certificate is revoked or permissions change, review session ticket lifetimes, ticket key rotation, session invalidation, and application-layer permission checks. Do not assume certificate revocation automatically terminates every established session.

## 13. Logging, Monitoring, and Testing

To operate both modes properly, the system must record authentication status clearly:

- Whether the server requested a certificate.
- Whether the client sent a certificate.
- Whether the certificate verified successfully.
- Which identity was mapped after authentication.
- Rejection reason: missing certificate, untrusted chain, wrong purpose, expired, revoked, or key-proof failure.
- Application authorization decision.
- Whether the session was newly established or resumed from a prior session.

Never log private keys, session secrets, or sensitive full certificate data unnecessarily. Logs must be protected and accessible only to authorized personnel.

### Testing Matrix

| Test Case | Mandatory Mode | Optional Mode |
|---|---|---|
| Client with valid certificate | Connection authenticated | Connection authenticated |
| Client without certificate | Rejected | Can connect with unauthenticated mTLS status |
| Certificate with wrong CA | Rejected | Certificate rejected |
| Expired certificate | Rejected | Certificate rejected |
| Revoked certificate | Rejected | Certificate rejected |
| Certificate with wrong EKU or Key Usage | Rejected | Certificate rejected |
| Fails to prove private key | Rejected | Authentication rejected |
| Valid certificate without app permissions | Application request denied | Application request denied |
| Resumed session after revocation or account lock | Verify session policy and block old permissions | Verify session policy and block old permissions |

Beyond these cases, test different clients, supported TLS versions, proxies/gateways, load balancers, certificate renewals, and behavior when revocation status services are unavailable.

## 14. Common Mistakes

- **Assuming sending CertificateRequest already requires the client to have a certificate:** the server still must decide whether to accept an empty response.
- **Using optional mode without checking authentication status in the application:** uncertificated clients may gain permissions of authenticated clients.
- **Treating an invalid certificate the same as no certificate:** this can let clients presenting bad certificates fall back to anonymous access paths.
- **Checking only the CA chain:** skipping EKU, Key Usage, validity, revocation, and proof of private key control.
- **Sharing overly broad trusted CAs:** many unrelated subjects could be accepted.
- **Not mapping certificate identity:** the server authenticates the key, yet the application does not know which permissions belong to that subject.
- **Enabling mandatory mode before issuing client certificates:** causes immediate outages as soon as policy takes effect.
- **Ignoring TLS-terminating proxies:** backends may misunderstand authentication status or trust client-spoofed headers.
- **Forgetting session resumption:** revoked certificates retain permissions via old sessions or tokens.
- **Not setting a deadline for optional mode:** transition periods become permanent exceptions.

## 15. Self-Check Exercises

1. A server sends a client certificate request but accepts a response without a certificate. Which mode is this? Is the client identity authenticated by mTLS?
2. A client sends an expired certificate to a server running in optional mode. Why should this case not be treated the same as a client sending no certificate?
3. Design a permission matrix for a service with mTLS clients and uncertificated clients. Define which functions are permitted for each group and how the application recognizes authentication status.
4. An organization wants to migrate an API from optional to mandatory over three months. Outline the observation, issuance, testing, and enforcement phases.
5. A proxy terminates TLS and authenticates the client, then forwards the request to the backend. What must the backend trust before using the client identity passed by the proxy?
6. A client certificate is revoked, yet the connection is resumed from an old session ticket. List measures to prevent old permissions from persisting.
7. A service allows access only to organization-owned devices. Propose reasons for choosing mandatory mTLS, the trusted CA set, and the revocation process if a device is lost.

## Conclusion

Mandatory mode requires clients to provide a valid certificate and prove private key control before the connection is accepted. Optional mode lets clients without certificates proceed per policy, but those connections lack mTLS identity and must receive corresponding permissions. In both modes, a presented certificate that is invalid must be handled as an authentication failure and never silently ignored. Mode selection must be paired with issuance, verification, authorization, revocation, and monitoring workflows. When migrating from optional to mandatory, prepare clients and audit all TLS termination points so no trust gaps or unexpected outages occur.
