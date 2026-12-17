# CertificateRequest and Placement of Client Certificate Request in the TLS Handshake

## Objectives

In TLS, the client typically verifies the server's certificate to know it is connecting to the right service. Some systems require mutual authentication: the server must also verify the client's identity before permitting a connection or granting access. This mechanism is commonly called client certificate authentication or mutual TLS (mTLS).

The **CertificateRequest** message is how the server requests the client to present a certificate during the TLS handshake. The placement of the message, request structure, and how the client responds differ between TLS 1.2 and TLS 1.3. Understanding the exact sequence helps avoid confusing CertificateRequest with a CSR, clarifies when the client certificate is sent, and identifies the checks the server must perform before trusting the identity.

This lesson falls within the scope of SECURITY_AUTHENTICATION_CERTIFICATE_AUTHENTICATION: understanding digital certificate authentication and related factors. The content focuses on protocol and general security principles, independent of programming languages or deployment platforms. After this lesson, you will be able to:

- Explain the purpose of CertificateRequest in TLS.
- Distinguish CertificateRequest from Certificate, CertificateVerify, and CSR.
- Identify the placement of CertificateRequest in TLS 1.2 and TLS 1.3 handshakes.
- Explain what information the server can include in the request to guide certificate selection.
- Describe how the client responds when it has or does not have a matching certificate.
- Distinguish initial-handshake client authentication from TLS 1.3 post-handshake authentication.
- State the steps the server must take to verify the certificate and proof of key possession.
- Separate certificate authentication from access authorization decisions.

## 1. What Is CertificateRequest Used For?

TLS supports server authentication and, when needed, client authentication. In a standard TLS connection with server authentication only, the client checks the server certificate and the server does not request a client certificate. With mTLS, both sides authenticate each other's identity using certificates or another authentication mechanism permitted by the protocol.

**CertificateRequest is a message sent by the server to ask the client to provide a certificate.** It appears in the handshake when the server wants to authenticate the client using a certificate. This message may indicate the signature algorithms, CAs, or certificate criteria the server accepts so the client can select an appropriate certificate.

CertificateRequest is not a certificate, does not contain the client's private key, and is not a certificate issuance request sent to a CA. It is simply part of the TLS exchange between two connection endpoints.

### Distinguishing Easily Confused Concepts

| Component | Who sends it? | Purpose |
|---|---|---|
| CertificateRequest | TLS server sends to client | Requests the client to present a certificate for authentication |
| Certificate | Server or client sends | Presents the certificate and potentially the necessary certificate chain |
| CertificateVerify | Party presenting the certificate sends when required | Proves ability to use the corresponding private key via a signature over the handshake transcript |
| CSR (Certificate Signing Request) | Subject applying for a certificate sends to CA | Requests the CA to issue a certificate for the requested public key and identifiers |

CSR belongs to the certificate enrollment and issuance workflow. CertificateRequest belongs to the TLS handshake workflow. A client may have been issued a certificate by a CA beforehand; when the server sends CertificateRequest, the client selects and presents an existing certificate if it meets the requirements.

### CertificateRequest Does Not by Itself Authenticate the Client

The server sending CertificateRequest does not mean the client has been authenticated. The server has only requested authentication credentials. The client must send a certificate and, in signature-based authentication mechanisms, generate CertificateVerify using the corresponding private key. Only then does the server verify the certificate chain, purpose, identifiers, signature, and policy.

If a client sends a certificate with a valid CA signature yet fails to prove the right to use the private key, the server cannot conclude the client controls the key. Similarly, if the client proves the private key yet the certificate is untrusted by the server or unsuitable for the purpose, authentication still fails.

## 2. Placement in the TLS 1.2 Handshake

In a typical TLS 1.2 handshake with certificate-based server authentication and a client authentication request, the server sends CertificateRequest after presenting the server certificate and related messages, but before ServerHelloDone.

High-level sequence:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server

    C->>S: ClientHello
    S-->>C: ServerHello
    S-->>C: Certificate (server certificate)
    S-->>C: ServerKeyExchange (if needed)
    S-->>C: CertificateRequest
    S-->>C: ServerHelloDone

    C->>S: Certificate (client certificate or empty list)
    C->>S: ClientKeyExchange
    C->>S: CertificateVerify (if presenting signing certificate)
    C->>S: ChangeCipherSpec
    C->>S: Finished

    S-->>C: ChangeCipherSpec
    S-->>C: Finished
~~~

The diagram illustrates a common flow. Certain messages like ServerKeyExchange depend on the cipher suite and key exchange method; the exact sequence is also influenced by the negotiated handshake mode. The key takeaway is that CertificateRequest sits in the server's message flight, before ServerHelloDone, and the client responds with a Certificate message in its handshake flight.

### Contents of CertificateRequest in TLS 1.2

TLS 1.2 CertificateRequest may contain information such as:

- **certificate_types:** the certificate types or key/signature types the server accepts for client authentication.
- **supported_signature_algorithms:** signature algorithms accepted in TLS 1.2.
- **certificate_authorities:** a list of Distinguished Names of CAs the server accepts or wishes to use as hints for selecting a certificate chain.

The signature algorithms field was added in TLS 1.2; earlier TLS versions had different request structures. The TLS 1.2 structure should not be applied as-is to TLS 1.3.

### Client Response in TLS 1.2

After receiving CertificateRequest, the client searches for a certificate matching the requirements and its policy. If a matching certificate exists, the client sends a Certificate message containing the leaf certificate and any intermediate certificates required per protocol rules.

If no matching certificate exists or the client chooses not to present one per policy, the client may send a Certificate message with an empty certificate list. The server decides whether this requirement is mandatory or optional. If the certificate is mandatory, the server may terminate the handshake; if optional, the server may continue without a certificate-authenticated client identity.

When the client presents a signing-capable certificate, it sends CertificateVerify to prove the right to use the private key. This message signs handshake data per TLS 1.2 rules, binding the private key proof to the ongoing handshake session.

## 3. Placement in the TLS 1.3 Handshake

TLS 1.3 changes handshake structure and ordering. In an initial handshake requesting client authentication, CertificateRequest is sent by the server after EncryptedExtensions and before the server's Certificate.

High-level sequence:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server

    C->>S: ClientHello
    S-->>C: ServerHello
    Note over C,S: Both sides establish handshake traffic keys
    S-->>C: EncryptedExtensions
    S-->>C: CertificateRequest (if client authentication is required)
    S-->>C: Certificate (server certificate)
    S-->>C: CertificateVerify
    S-->>C: Finished

    C->>S: Certificate (client certificate or empty list)
    C->>S: CertificateVerify (if certificate is present)
    C->>S: Finished
~~~

In TLS 1.3, messages following ServerHello in the main handshake are protected by handshake traffic keys. Consequently, CertificateRequest at this position is encrypted and authenticated at the TLS layer. Protecting the message helps limit passive eavesdroppers on the wire from observing the request contents.

The server sends CertificateRequest before completing its server authentication flight. The client receives the request, selects a certificate if available, and sends its response after the server's messages. The client's CertificateVerify signs the handshake transcript under the context dedicated to client authentication, thereby proving the right to use the private key and binding the signature to the current TLS session.

### Structure of CertificateRequest in TLS 1.3

TLS 1.3 CertificateRequest has two main parts:

- **certificate_request_context:** a byte string identifying the context of the request. In the initial handshake, this field is empty. In post-handshake authentication, this field is non-empty and is used to correlate the response with the corresponding request.
- **extensions:** extensions describing criteria for selecting certificates and algorithms.

Extensions may include:

- **signature_algorithms:** list of signature algorithms accepted by the server for CertificateVerify; this is a mandatory extension in TLS 1.3 CertificateRequest.
- **signature_algorithms_cert:** when used, describes signature algorithms accepted for verifying signatures on certificates.
- **certificate_authorities:** list of CA names that can help the client pick an appropriate certificate and chain.
- **oid_filters:** extension OID filters helping restrict the kind of certificate the server wishes to receive.

Not every request contains all optional extensions. The client must process extensions according to TLS 1.3 rules and its own certificate policy.

### Why Does certificate_request_context Exist?

In the initial handshake, the context is empty because there is only one client authentication request belonging to that handshake flow. For post-handshake authentication, the context is used to distinguish requests and responses, avoiding mismatching a Certificate response with a different request. The client must echo the corresponding context in its response Certificate message.

The context is not a user identifier, not a nonce replacing full anti-replay mechanisms, and not proof of key ownership. It is a protocol element to properly correlate authentication messages.

## 4. How Does the Server Specify Certificate Selection Criteria?

CertificateRequest can provide information to help the client select a suitable certificate. The server must understand that this information assists selection, whereas final acceptance is still determined by the certificate verification procedure and server policy.

### Signature Algorithms

The server advertises the signature algorithms it accepts. The client needs to select a certificate with a compatible key and signing capability. If a certificate matches on identity yet the key cannot perform an accepted algorithm, the client cannot complete authentication under that request.

Distinguish between:

- The algorithm used to sign CertificateVerify in the TLS session.
- The algorithm used to sign certificates in the CA chain.
- The public key algorithm and parameters of the key in the certificate.

These algorithm sets may have different policies. TLS 1.3 can use `signature_algorithms` and `signature_algorithms_cert` to express the relevant requirements.

### List of Accepted CAs

The `certificate_authorities` extension may contain Distinguished Names of CAs accepted by the server. The client can use this list as a hint to select a certificate with a suitable path.

For instance, an organization has multiple internal CAs and a server only accepts certificates from certain CAs. The CA list helps the client avoid presenting a certificate incapable of forming a path accepted by the server.

However, the CA list in CertificateRequest does not by itself create trust. The server must still build and verify the path to a configured trust anchor. A CA name appearing in the request does not prove that CA's signature is valid, does not prove the certificate has not been revoked, and does not grant access.

### OID Filters

In TLS 1.3, `oid_filters` can be used to indicate extension OIDs and values the server requires the certificate to satisfy. This mechanism is useful in environments with specialized certificate profiles. The client should treat filters as certificate selection criteria; the server still verifies the actual extensions in the submitted certificate.

### CertificateRequest Does Not Specify Full Application Identity

CertificateRequest does not necessarily state that the server wants a specific username or a specific application role. It primarily requests a certificate meeting cryptographic and PKI criteria. Once the certificate is verified, the application needs to map identifiers in SAN, Subject, or specialized extensions to an identity and access permissions per policy.

## 5. How the Client Selects a Certificate to Send

Upon receiving CertificateRequest, the client needs to find a certificate that simultaneously meets technical conditions and policy.

A selection workflow may include:

1. Determine whether the request belongs to the initial handshake or post-handshake authentication.
2. Read the provided list of signature algorithms and filters.
3. Find certificates with compatible public keys and signature types.
4. Check whether the certificate has a suitable client authentication purpose.
5. Check whether the certificate and chain can build a path to a CA the server can accept.
6. Check whether the corresponding private key is available and permitted for use.
7. Apply local policy to select the certificate representing the right user, device, or workload.
8. Send the certificate and proof of key possession in TLS sequence.

### Certificate Intended Usage

If the certificate has Extended Key Usage, it must allow the client authentication purpose when required by profile and policy. If EKU is absent, interpretation follows certificate rules and the verifier's policy; it should not be assumed every certificate works for every purpose.

If Key Usage is present, it must allow the signing operation needed for CertificateVerify. For signature-based TLS authentication, the `digitalSignature` bit is typically a relevant requirement. A certificate permitted only for encryption or key agreement is not automatically suitable for signing client authentication proofs.

### Identity and Scope

The client should select a certificate representing the right identity and allowed scope. For example, a device certificate should not be chosen in place of a personal certificate merely because both were signed by the same CA. A workload certificate from a staging environment should not be presented to a production service unless environment isolation policy allows it.

A certificate might satisfy algorithm conditions yet have the wrong subject or wrong purpose. The client needs an explicit selection policy to avoid sending the wrong certificate.

### The Private Key Must Be Usable

Having a certificate in a store does not mean the client can prove control of the key. The private key may reside in a hardware security module, keystore, or signing service. The client needs permission to use the key per policy and be able to generate the CertificateVerify signature. The key does not need to be exported in raw form to perform the signing operation.

## 6. Client Lacks a Matching Certificate

CertificateRequest may be sent in an environment where not every client has a certificate. The protocol allows the client to respond with a Certificate message containing an empty certificate list when no matching certificate exists or none is presented.

The server must determine beforehand whether the requirement is mandatory or optional:

- **Required:** if the client fails to provide a valid certificate, the server terminates the handshake or rejects the connection per protocol rules.
- **Optional:** the server may continue the connection without a certificate-authenticated client identity; the application must decide whether to permit subsequent functionality.

"The client sent a Certificate message" should not be confused with "the client has been authenticated." An empty certificate list provides no identity. A non-empty list is still insufficient until the server verifies the chain and CertificateVerify.

### Why Should Not Every Client Be Assumed to Have a Certificate?

In open systems or services serving multiple user groups, client certificates may not be installed for every subject. The server may need alternative authentication mechanisms or separate endpoints for mTLS-enabled groups.

For internal systems requiring mandatory mTLS, client certificate issuance, renewal, and revocation workflows must be operational before enabling a required policy. Otherwise, legitimate clients may be locked out of the service due to missing certificates or inability to use private keys.

## 7. CertificateVerify Proves the Right to Use the Private Key

Certificate contains a public key and identifiers signed by a CA. It does not by itself prove the current sender controls the corresponding private key. CertificateVerify provides cryptographic proof within the TLS session.

In TLS 1.3, the certificate sender generates a signature over the handshake transcript with an input structure and context defined by the protocol. This signature binds proof of key possession to the exact session and exact role. The server verifies the signature using the public key in the client certificate.

In TLS 1.2, CertificateVerify also proves the right to use the private key by signing defined handshake data. Structure and computation details differ from TLS 1.3; one version's formula must not be used for the other.

### Why Is Sending Only a Certificate Insufficient?

If a client only sends a public certificate without proving the right to use the private key, any party that copied the certificate could present it. Certificates can be public and are generally not secrets.

CertificateVerify helps prove the sender is able to use the corresponding private key in the current session. The server still needs to verify the signature, chain, and policy before accepting the identity.

### Binding to the Transcript

The CertificateVerify signature is bound to the handshake transcript, so a signature generated for another session cannot be arbitrarily reused as proof for the current session. This is part of TLS's handshake integrity and session binding protections.

CertificateVerify does not replace certificate validation. If the certificate is untrusted, expired, wrong purpose, or has an unacceptable identifier, a valid signature still does not make the certificate valid.

## 8. Server Verification of the Client Certificate

After receiving the response, the server must perform verification according to its configuration and policy. Checks can be grouped as follows:

### Certificate Structure and Chain Checks

- Parse the submitted certificate and chain.
- Verify each certificate's signature using the appropriate issuer public key.
- Build a path to a trust anchor accepted by the server.
- Check Basic Constraints of intermediate CAs.
- Check path length, name constraints, and certificate policies if applicable.
- Process critical extensions per rules.

The server should not trust a chain simply because the client sent it. The client may supply intermediate certificates to assist path building, but trust anchors and trust policies belong to the server's configuration.

### Validity and Status Checks

- The certificate must fall within `notBefore` and `notAfter` per time policy.
- The server clock must be sufficiently trustworthy for validity checks.
- Revocation status must be handled per CRL, OCSP, or organizational status mechanism policies.
- Status responses must be evaluated for signature and freshness.

An unexpired certificate must not be assumed to be unrevoked. Validity and revocation status are two separate checks.

### Purpose and Identifier Checks

- EKU must be suitable for client authentication if required.
- Key Usage must permit the required signing operation.
- SAN, Subject, or identifying extensions must be mapped per profile.
- The certificate must belong to a namespace, organization, or device type accepted by the service.
- CA constraints and internal policies must be followed.

If the application expects a specific identity, the server needs to check that exact identifier. A certificate signed by a trusted CA does not prove it represents any specific account the application expects.

### Verifying CertificateVerify

The server verifies the CertificateVerify signature using the public key in the client certificate and checks that it was created over the exact transcript of the current TLS session. If the signature is invalid, the server lacks proof of private key usage rights and must reject authentication per rules.

### Separating Authentication and Authorization

Once the certificate and proof of key possession are verified, the application can identify the client. The next step is deciding what that identity is permitted to do.

For example, a certificate identifies a workload belonging to the payments service. That does not automatically allow the workload to access all financial resources. The application needs to check roles, tenant, scopes, account status, and authorization policies.

## 9. Initial-Handshake vs. Post-Handshake Client Authentication

TLS 1.3 supports client authentication during the initial handshake and, when negotiated, post-handshake authentication. These two approaches have different positions and conditions.

### Initial-Handshake Authentication

The server sends CertificateRequest during the handshake before completing the server's Finished. The client sends Certificate and CertificateVerify in its response flight, then completes Finished.

The advantage of this approach is that client identity is verified before the handshake completes and before the application begins exchanging application data under an authenticated session. This fits when the server needs to know the client identity from the start of the connection.

### Post-Handshake Authentication in TLS 1.3

TLS 1.3 allows the server to request a client certificate after the main handshake has completed, but only if the client signaled support via the `post_handshake_auth` extension in ClientHello. Without this capability negotiated, the server cannot arbitrarily send an authentication request after the handshake via this mechanism.

High-level flow:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server

    C->>S: ClientHello (with post_handshake_auth)
    S-->>C: Server handshake messages
    C->>S: Finished
    Note over C,S: Main handshake completes
    S-->>C: CertificateRequest (non-empty context)
    C->>S: Certificate (matching context)
    C->>S: CertificateVerify (if certificate present)
    C->>S: Finished
    Note over C,S: Server verifies additional identity
~~~

Post-handshake authentication can be useful when the application only needs client identity at a later stage after the connection is established. However, the server and application must clearly define what application data is allowed to be exchanged before the additional identity is verified.

A connection that completed its handshake without client authentication should not be treated as already having an mTLS identity. The application needs to maintain explicit authentication state and only unlock identity-requiring features after post-handshake verification succeeds.

### TLS 1.3 Does Not Use Renegotiation Like TLS 1.2

TLS 1.3 removes TLS 1.2's renegotiation mechanism. Post-handshake authentication is a distinct mechanism with its own context and sequence, not a full re-invocation of the old handshake.

In TLS 1.2, client authentication could appear in the initial handshake or during a protected renegotiation per version rules and relevant extensions. Renegotiation has a complex history and requires proper protection mechanisms. In new designs, prefer clear, controllable authentication models compatible with the TLS version in use.

## 10. CertificateRequest and mTLS in Service Architectures

mTLS is commonly used when both sides must authenticate identities with certificates, such as between internal services, devices with a gateway, or workloads with an API.

A high-level flow:

~~~mermaid
flowchart TD
    Start["Client connects to service"]
    Hello["TLS negotiation"]
    Request["Server sends CertificateRequest"]
    Select["Client selects matching certificate"]
    Cert["Client sends Certificate"]
    Verify["Client sends CertificateVerify"]
    Validate["Server verifies chain, purpose, and signature"]
    Identity["Map certificate to identity"]
    Authz["Apply authorization policy"]
    Allow["Permit granted function"]
    Deny["Reject connection or request"]

    Start --> Hello --> Request --> Select --> Cert --> Verify --> Validate
    Validate -->|"Valid"| Identity --> Authz
    Validate -->|"Invalid"| Deny
    Authz -->|"Permitted"| Allow
    Authz -->|"Denied"| Deny
~~~

### Choosing the Authentication Boundary

CertificateRequest should be sent at the place aligned with the security boundary. If every request to the service needs client identity, initial-handshake authentication is usually clearer. If only a subset of functions requires additional identity, a separate connection or endpoint, or post-handshake authentication when both sides support it and the application controls state, can be considered.

Authentication must not be deferred only to inadvertently allow sensitive data to be processed before identity is verified.

### Forwarding Identity Through a Proxy

In architectures where a proxy or gateway terminates TLS, the client certificate is typically verified at the TLS termination point. If the proxy forwards identity to a backend service, identity info must be transmitted over a protected internal channel and trusted only when arriving from an authenticated proxy.

Clients must not be allowed to send an arbitrary header or data field declaring they have been mTLS-authenticated. The gateway must strip client-supplied values, generate identity info after verification, and protect the forwarding channel. Backend services must restrict who is permitted to supply that information.

## 11. Common Mistakes When Handling CertificateRequest

**Confusing CertificateRequest with CSR.** CertificateRequest requests a client certificate in the TLS handshake; CSR requests a CA to issue a certificate. The two belong to different workflows.

**Assuming a client sending Certificate is authenticated.** The certificate must be verified and the client must prove the right to use the private key with CertificateVerify when required by the mechanism.

**Misunderstanding CA list checks.** The client might select a certificate lacking a path accepted by the server. However, the CA list in CertificateRequest is only a selection hint; the server must still verify the path against its trust store.

**Using a server certificate for client authentication.** A certificate must have purpose and identifiers appropriate for client authentication per profile. Being signed by the same trusted CA does not make the two roles interchangeable.

**Assuming CertificateRequest is mandatory in all cases.** Servers can configure requests as required or optional. Behavior when the client sends an empty certificate list must be defined.

**Failing to distinguish TLS 1.2 and TLS 1.3.** Message placement, request structure, and post-handshake authentication mechanisms differ. Applying assumptions from one version can break implementation.

**Sending post-handshake requests without negotiated support.** In TLS 1.3, the client must advertise `post_handshake_auth` support in ClientHello before the server uses that mechanism.

**Allowing the application to use identity before verification finishes.** With post-handshake authentication, the application must explicitly track state before and after certificate verification.

**Overly broad identity mapping.** Accepting a CA or certificate does not mean every Subject/SAN issued by that CA shares the same access permissions. Identifiers must be mapped to specific policies.

## 12. Review Procedure for CertificateRequest Configuration

When reviewing a service using certificate-based client authentication, follow these steps:

1. Identify the TLS versions and handshake modes permitted by the service.
2. Determine whether CertificateRequest is sent during the initial handshake or post-handshake.
3. If using TLS 1.3 post-handshake authentication, confirm the client negotiates `post_handshake_auth`.
4. Check the signature algorithms and certificate criteria included by the server in the request.
5. Determine whether `certificate_authorities` or OID filters are needed and aligned with the PKI.
6. Determine whether client authentication is required or optional.
7. Determine behavior when the client lacks a certificate or sends an empty Certificate.
8. Verify trust anchors, CA path, validity, revocation status, and purpose extensions.
9. Verify CertificateVerify is bound to the transcript of the exact session.
10. Check how SAN, Subject, or specialized identifiers map to application identity.
11. Check permissions granted after authentication and how access is revoked when certificates are revoked.
12. Test missing certificate, wrong CA, wrong purpose, expired, revoked, and invalid CertificateVerify signature cases.

Reviews must pinpoint which layer failed: TLS negotiation, certificate selection, chain validation, private key proof, identity mapping, or application authorization. This enables fixing the exact policy without loosening overall authentication.

## 13. Analysis Exercise

An internal API requires every workload to authenticate with a client certificate. The server sends CertificateRequest with an internal CA list and accepted signature algorithms. One workload sends a certificate with a valid signature chain, yet its EKU allows only server authentication. Another workload sends a valid `clientAuth` certificate yet fails to generate CertificateVerify.

Analyze:

1. Why is CertificateRequest sent from the server to the workload?
2. How does the CA list in the request help the workload choose a certificate?
3. Why is a certificate with EKU restricted to server authentication unsuitable for the client role?
4. What should the server conclude when CertificateVerify is invalid?
5. If a workload lacks a matching certificate, how does it respond and how must the server handle it when mTLS is required?
6. If the connection uses TLS 1.3 and the application wants to request a certificate after the handshake, what negotiation condition is needed?
7. After the certificate is verified, why does the API still need a separate authorization step?
8. If a proxy terminates TLS and then passes identity to a backend service, how must that identity information be protected?

**Self-Check Hints:**

- CertificateRequest is a client authentication request inside the TLS handshake, not a certificate issuance request.
- The CA list assists certificate selection but does not replace the server's trust store and path validation.
- EKU must match the client authentication purpose per profile.
- CertificateVerify failure means the server lacks valid proof of private key usage rights in the session.
- With required authentication, lacking a matching certificate results in rejecting the handshake or connection per protocol rules.
- TLS 1.3 post-handshake authentication requires the client to advertise `post_handshake_auth` in ClientHello.
- A certificate establishes identity; the application must still enforce permissions by role, scope, and policy.
- The proxy must strip client-asserted identity data and only forward identity it verified itself over a protected internal channel.

## 14. CertificateRequest and Client Authentication Review Checklist

Before deploying mTLS or certificate-based client authentication, check:

- [ ] Are TLS versions and corresponding handshake sequences clearly defined?
- [ ] Is CertificateRequest sent at the right position in TLS 1.2 or TLS 1.3?
- [ ] Is CertificateRequest distinguished from CSR and Certificate?
- [ ] Are signature algorithms in the request compatible with client certificates and keys?
- [ ] Do the CA list and OID filters (if any) accurately reflect the profile?
- [ ] Does the client have a certificate selection policy by identity, purpose, and environment?
- [ ] Has the server explicitly defined client authentication as required or optional?
- [ ] Has behavior when the client sends an empty Certificate been tested?
- [ ] Are certificate chain, trust anchor, validity, revocation, and extensions verified?
- [ ] Does CertificateVerify prove private key usage rights and bind to the exact transcript?
- [ ] Is TLS 1.3 post-handshake authentication used only when the client has negotiated support?
- [ ] Does the application refrain from granting permissions before authentication state completes?
- [ ] Is identity from a proxy or gateway forwarded over a protected channel?
- [ ] Is certificate authentication separated from authorization decisions?
- [ ] Are workflows in place for renewal, key rotation, revocation, and handling compromised client certificates?

CertificateRequest is the starting point for requesting certificate-based client authentication in TLS. Its position and structure differ between TLS 1.2 and TLS 1.3, yet the common purpose is guiding the client to present an appropriate certificate. The server can only trust the identity after verifying path, purpose, validity, status, and CertificateVerify. Afterward, the application still needs to map the identity to access permissions per its own policy.
