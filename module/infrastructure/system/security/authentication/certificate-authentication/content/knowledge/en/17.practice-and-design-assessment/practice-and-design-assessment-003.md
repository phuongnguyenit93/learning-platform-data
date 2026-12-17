# Observing and Comparing One-Way TLS and mTLS Handshakes

## Objectives

TLS protects the transport channel through encryption, integrity checking, and authenticating parties according to the negotiated mode. In the common deployment known as **one-way TLS**, the server presents a certificate so the client can verify the server's identity. The server does not request a client certificate during the handshake; the application may still authenticate the user or device via another mechanism after the connection is established.

With **mutual TLS (mTLS)**, both sides authenticate using certificates in TLS: the client verifies the server, and the server requests and verifies the client's certificate. mTLS is commonly used between services, workloads, gateways, devices, or systems requiring cryptographic identity at both ends of the connection.

This lesson belongs to the scope of SECURITY_AUTHENTICATION_CERTIFICATE_AUTHENTICATION: understanding certificate-based authentication and related factors. The content focuses on the TLS protocol and general security design, independent of programming language or deployment platform.

After this lesson, you will be able to:

- Distinguish server-authenticated TLS from mTLS that authenticates both server and client.
- Read the sequence of certificate authentication messages in TLS 1.2 and TLS 1.3 handshakes.
- Recognize the roles of CertificateRequest, Certificate, CertificateVerify, and Finished.
- Explain why requesting a certificate does not mean a certificate was sent or accepted.
- Observe handshake traces and identify the limits of packet analysis.
- Distinguish certificate verification, proof of private key possession, identity mapping, and authorization.
- Design mandatory or optional mTLS policies according to security boundaries.
- Build a test matrix for valid, wrong-purpose, wrong-CA, expired, and revoked certificates.

## 1. What Do One-Way TLS and mTLS Solve?

### Server-Authenticated TLS

In a TLS connection using certificate-based server authentication, the server sends its certificate during the handshake. The client checks the certificate and verifies the name of the service it intends to connect to. When verification succeeds, both sides complete the handshake and use session keys to protect data.

This model fits many public services. For example, a browser verifies a website's certificate to avoid sending data to an impostor server. The server does not necessarily need to know the cryptographic identity of each browser or user at the TLS layer.

After TLS completes, the application can authenticate the user via password, token, passkey, or another mechanism. Therefore, "one-way TLS" only describes certificate authentication at the TLS layer; it does not mean the application fails to authenticate the client at another layer.

### Mutual TLS

In mTLS, the server sends CertificateRequest to request a client certificate. The client selects an appropriate certificate and sends it back during the handshake. The client also generates cryptographic proof using the corresponding private key, typically via the CertificateVerify message. The server verifies the certificate chain, purpose, identifier, and proof of key possession before accepting the client identity.

Usage examples:

- A payment service accepts connections only from registered workloads.
- A gateway authenticates IoT devices before accepting data.
- Two internal services verify each other's identity before exchanging information.
- An administrative system accepts connections only from devices or agents holding certificates issued under a dedicated profile.

### Conceptual Comparison

| Attribute | Server-Authenticated TLS | mTLS |
|---|---|---|
| Client verifies server certificate | Yes | Yes |
| Server requests client certificate | No in typical initial handshake | Yes |
| Server verifies client certificate | Not at TLS layer | Yes |
| Client identity at TLS layer | Not established via client certificate | Established after checks succeed |
| User authentication in application | May be required | May still be required |
| Client certificate management | Not required | Requires issuance, renewal, revocation, and identity mapping |
| Access control decision | Belongs to application policy | Still belongs to application policy |

mTLS does not replace TLS encryption or create a stronger cipher. Both models use the same TLS protocol and negotiated cipher suite; the primary difference is whether the server requests and verifies client identity via a certificate.

## 2. Key Messages in Certificate Authentication

| Message | Role |
|---|---|
| ClientHello | Client proposes supported TLS versions, algorithms, and parameters |
| ServerHello | Server selects parameters for the TLS session |
| EncryptedExtensions | TLS 1.3: server sends negotiated extensions after handshake keys are established |
| CertificateRequest | Server asks the client to present a certificate |
| Certificate | Sender presents its certificate and required chain |
| CertificateVerify | Sender proves possession of the private key with a signature bound to the handshake transcript |
| Finished | Sender confirms transcript integrity and completes its side of the handshake |
| ChangeCipherSpec | In TLS 1.2, switches to protection with negotiated keys; TLS 1.3 retains this message mainly for compatibility in some flows |

### CertificateRequest

CertificateRequest is sent by the server when it wants to authenticate the client via certificate. It may list signature algorithms, CAs, or criteria to help the client select an appropriate certificate.

This message only expresses a request. It does not prove the client has a certificate, sent a certificate, or was successfully authenticated.

### Certificate

Certificate carries the sender's certificate. In mTLS, the client sends Certificate after the server requests it. If no suitable certificate is available, the client may send an empty Certificate list per the TLS version's rules.

A non-empty certificate list is also insufficient for authentication. The server must check the chain, purpose, identifier, validity, status, and proof of key possession.

### CertificateVerify

CertificateVerify proves the sender can use the private key corresponding to the public key in the certificate. The signature is bound to the current handshake transcript, preventing a signature captured from another session from being replayed as proof for this session.

In client authentication using a certificate with a signing key, the client sends CertificateVerify. The server verifies the signature using the public key in the client certificate. Certificates can be public; the private key is what must be protected.

### Finished

Finished protects the integrity of the preceding handshake and confirms the sender possesses the required session keys. Finished does not replace identity checks or authorization decisions. It confirms both sides agree on the same transcript and session keys according to the protocol.

## 3. TLS 1.2 Handshake with Server Authentication

A typical full TLS 1.2 handshake with certificate-based server authentication has the following general sequence:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server

    C->>S: ClientHello
    S-->>C: ServerHello
    S-->>C: Server Certificate
    S-->>C: ServerKeyExchange if required by cipher suite
    S-->>C: ServerHelloDone
    C->>S: ClientKeyExchange
    C->>S: ChangeCipherSpec
    C->>S: Finished
    S-->>C: ChangeCipherSpec
    S-->>C: Finished
    Note over C,S: TLS channel established
~~~

In this model, the server presents its certificate for the client to verify. There is no CertificateRequest, and the client does not send a certificate in the initial handshake.

Exact messages may vary by cipher suite and key exchange method. The diagram is a typical flow, not a mandatory list for every TLS 1.2 configuration.

### What Does the Client Verify?

The client typically checks:

1. Can a certificate path be built to an accepted trust anchor?
2. Are the signatures of the certificate and intermediate CAs valid?
3. Is the certificate within its validity period?
4. Does the service name expected by the client match the appropriate SAN?
5. Do Key Usage and Extended Key Usage match the server role?
6. Do the key algorithm and parameters meet policy?
7. Is revocation status checked according to policy?

A certificate with a valid CA signature whose SAN does not match the service name must still be rejected for that connection. Trusting a CA does not mean every certificate issued by that CA is valid for every name or purpose.

## 4. TLS 1.2 Handshake with mTLS

When the server requires client authentication, CertificateRequest appears in the server's messages before ServerHelloDone. The client responds with Certificate, then continues the handshake messages.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server

    C->>S: ClientHello
    S-->>C: ServerHello
    S-->>C: Server Certificate
    S-->>C: ServerKeyExchange if needed
    S-->>C: CertificateRequest
    S-->>C: ServerHelloDone

    C->>S: Client Certificate or empty list
    C->>S: ClientKeyExchange
    C->>S: CertificateVerify if needed
    C->>S: ChangeCipherSpec
    C->>S: Finished

    S-->>C: ChangeCipherSpec
    S-->>C: Finished
    Note over C,S: Server accepts identity only after verification succeeds
~~~

### CertificateRequest Contents in TLS 1.2

TLS 1.2 CertificateRequest may contain:

- **certificate_types:** certificate or key/signature types the server accepts.
- **supported_signature_algorithms:** signature algorithms accepted for client authentication.
- **certificate_authorities:** list of CA names helping the client select a certificate with a matching path.

The client uses this information along with local policy to choose a certificate. The CA list in the request is a hint or selection criterion; the server must still verify the chain against its own trust anchors.

### Client Has No Suitable Certificate

The client may send an empty Certificate list if it lacks a matching certificate or cannot present one. The server decides the outcome per policy:

- If client authentication is required, the server refuses to complete the handshake.
- If client authentication is optional, the server may continue without a certificate-authenticated client identity.

Therefore, when observing traces, distinguish three events: server sends CertificateRequest, client sends Certificate, and server accepts that certificate. These are three distinct steps.

### CertificateVerify in TLS 1.2

For signature-based authentication mechanisms, the client sends CertificateVerify to prove private key possession. This message signs handshake data according to TLS 1.2 rules.

A client certificate with a valid chain that cannot produce the required signature proof does not prove the connecting party controls the private key. The server must not accept identity merely upon receiving a certificate file.

## 5. TLS 1.3 Handshake with Server Authentication

TLS 1.3 changes the handshake sequence and protects most messages after ServerHello using handshake traffic keys.

Typical full flow with server authentication:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server

    C->>S: ClientHello
    S-->>C: ServerHello
    Note over C,S: Both sides establish handshake traffic keys
    S-->>C: EncryptedExtensions
    S-->>C: Server Certificate
    S-->>C: Server CertificateVerify
    S-->>C: Server Finished
    C->>S: Client Finished
    Note over C,S: TLS channel established
~~~

The server's Certificate, CertificateVerify, and Finished are sent in the protected handshake portion. The client still checks the chain, SAN, validity, purpose, and certificate policy.

TLS 1.3 can use PSK or session resumption modes, which do not always resend the server certificate. When comparing certificate authentication handshakes, ensure you are observing a full certificate-based handshake, not a PSK-based resumption.

## 6. TLS 1.3 Handshake with mTLS

For client authentication during the initial handshake, the server sends CertificateRequest after EncryptedExtensions and before the server's Certificate. Messages after ServerHello are encrypted with handshake keys.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server

    C->>S: ClientHello
    S-->>C: ServerHello
    Note over C,S: Establish handshake traffic keys
    S-->>C: EncryptedExtensions
    S-->>C: CertificateRequest
    S-->>C: Server Certificate
    S-->>C: Server CertificateVerify
    S-->>C: Server Finished

    C->>S: Client Certificate or empty list
    C->>S: Client CertificateVerify if certificate provided
    C->>S: Client Finished
    Note over C,S: Server verifies certificate and private key proof
~~~

### CertificateRequest Structure in TLS 1.3

TLS 1.3 CertificateRequest contains:

- **certificate_request_context:** context binding the response to the request. This field is empty in the initial handshake.
- **extensions:** extensions describing algorithms and certificate selection criteria.

Extensions may include:

- **signature_algorithms:** signature algorithms accepted for CertificateVerify; this extension is mandatory in TLS 1.3 CertificateRequest.
- **signature_algorithms_cert:** signature algorithms accepted when verifying signatures on certificates, if used.
- **certificate_authorities:** CA names to help the client pick a matching chain.
- **oid_filters:** extension OID filters to narrow the requested certificate types.

Not every request contains all optional extensions. Client and server must process them according to TLS 1.3 rules and the configured profile.

### Response Without a Certificate

If the client has no matching certificate, it sends an empty Certificate list. If the server requires mandatory authentication, it may reject with an appropriate alert, such as certificate_required. If policy permits optional authentication, the connection may proceed without a certificate-authenticated client identity.

### CertificateVerify in TLS 1.3

The client's CertificateVerify signs the handshake transcript with the client authentication context specified by TLS 1.3. This binds private key proof to the exact session and role. The server verifies the signature using the public key in the client certificate.

A valid CertificateVerify is still insufficient to accept identity if the certificate lacks a trust path, has the wrong purpose, is expired, is revoked, or maps to an unauthorized subject.

## 7. Comparing TLS 1.2 and TLS 1.3 Sequences

| Aspect | TLS 1.2 | TLS 1.3 |
|---|---|---|
| Position of CertificateRequest | Before ServerHelloDone in a typical full handshake | After EncryptedExtensions and before server Certificate |
| Request structure | certificate_types, signature algorithms, and CA list | certificate_request_context and extensions |
| Message protection | Initial messages typically visible before ChangeCipherSpec in a full handshake | Messages after ServerHello protected by handshake keys |
| Client Certificate | Sent after ServerHelloDone if requested | Sent after server Finished in the initial handshake |
| CertificateVerify | Proves key usage per TLS 1.2 transcript | Transcript signature with dedicated context per TLS 1.3 |
| Post-handshake authentication | May involve renegotiation per TLS 1.2 rules | Supports post-handshake authentication if negotiated |
| Session resumption | Abbreviated handshake may not resend all certificates | PSK resumption may not resend certificates in resumed handshakes |

### What Not to Infer

- Not seeing CertificateRequest in a trace does not prove the server never uses mTLS. You might be observing a resumed session, a different endpoint, or post-handshake authentication.
- Not seeing a client Certificate does not automatically prove the server did not request it; check TLS version, decryption capability, and handshake outcome.
- An undecrypted TLS 1.3 trace may only show encrypted records without revealing internal handshake messages.
- A successful TLS connection does not prove the client was authenticated by certificate if the application uses one-way TLS and token authentication at the application layer.

## 8. Practicing TLS Trace Observation

The goal of this exercise is to collect two comparable traces: one server-authenticated-only connection and one mTLS connection. Use a controlled test environment, test certificates, and non-sensitive data.

### Prepare Two Endpoints

Create or select two endpoints:

- Endpoint A uses server-authenticated TLS and does not send CertificateRequest in the initial handshake.
- Endpoint B requests a client certificate; its required or optional policy setting is clearly documented.

Both endpoints should have valid server certificates for the names used in the lab. The client needs the appropriate trust anchor to verify the server. The mTLS endpoint needs a trust store and profile for client certificates.

### Establish Fresh Connections

Each test should open a new connection to minimize confusion from session resumption. Record:

- Start timestamp.
- Addresses and ports of both ends.
- Target service name.
- Negotiated TLS version.
- ALPN if present.
- Whether the session is a full handshake or resumed handshake.
- Final outcome: completed, rejected, or closed.

If the goal is to observe all certificate messages, control or disable session resumption in the test environment. Do not change production configurations solely for this exercise.

### Markers to Flag in a Trace

1. ClientHello and negotiated TLS version.
2. ServerHello.
3. Does CertificateRequest appear?
4. Does the server Certificate appear?
5. Does the client Certificate appear?
6. Does CertificateVerify appear for each side?
7. Does Finished complete for both sides?
8. Is there an alert or connection close before handshake completion?
9. Does application data start after handshake completion?

### TLS 1.2 Observation Limits

In a typical full TLS 1.2 handshake, CertificateRequest and the client's Certificate are sent before ChangeCipherSpec. Therefore, contents of these messages are normally observable in an unencrypted packet capture.

However, session resumption, renegotiation, cipher suites, and capture placement can alter the trace. Always record the session type and context before drawing conclusions.

### TLS 1.3 Observation Limits

In TLS 1.3, handshake messages after ServerHello are protected by handshake traffic keys. An ordinary packet capture may show encrypted records without showing whether CertificateRequest or Certificate is inside.

To inspect TLS 1.3 contents, you need an authorized decryption source in the test environment, such as session secrets exported from the test endpoint or diagnostic logs on both ends. Protect files containing session secrets as sensitive data and delete them per procedure after the lab. Do not share them alongside traces outside the controlled environment.

### Observation Log Template

| Indicator | One-Way TLS Endpoint | mTLS Endpoint |
|---|---|---|
| ServerHello | Recorded | Recorded |
| CertificateRequest | Absent in typical initial handshake | Present if client authentication requested |
| Server Certificate | Present in full certificate handshake | Present in full certificate handshake |
| Client Certificate | Absent in initial handshake | Present or empty depending on response |
| Client CertificateVerify | Absent | Present when client presents signing certificate |
| Client TLS authentication result | Not established via certificate | Established if verification succeeds |
| Finished | Confirms handshake completion | Confirms handshake completion if not rejected |

## 9. How to Interpret Observation Results

### Case A: Successful One-Way TLS

The trace shows client and server completing the handshake, the client verifying the server certificate, and no CertificateRequest in the initial handshake.

Appropriate conclusion: the connection established TLS with server authentication per the observed configuration. You cannot conclude the user or client is unauthenticated at the application layer; the application might use tokens, cookies, or another mechanism.

### Case B: Successful mTLS

The trace shows the server requesting a certificate, the client presenting a certificate and private key proof, the server accepting, and both sides completing the handshake.

Appropriate conclusion: the server authenticated the client via certificate in that session, according to the applicable trust store and policy. Inspect server-side logs to see which Device ID, workload, or principal the certificate mapped to.

### Case C: Server Requests Certificate, Client Sends None

The trace or decrypted logs show CertificateRequest, but the Certificate response is empty.

- If policy is required, the server rejects the handshake.
- If policy is optional, the server may continue without certificate-based client identity authentication.

Do not call an optional connection "mTLS-authenticated" simply because the server sent CertificateRequest.

### Case D: Client Sends Certificate, but It Is Rejected

Possible causes include:

- Chain does not lead to an accepted trust anchor.
- Certificate is expired or not yet valid.
- Certificate is revoked or status could not be checked per policy.
- EKU or Key Usage is unsuitable.
- Algorithm or signature is unacceptable.
- SAN does not map to a registered device/workload identity.
- CertificateVerify is invalid.
- Principal is locked or no longer permitted to connect.

The trace typically only shows handshake failure or an alert; server-side and CA logs are needed to distinguish the specific root cause.

## 10. Server-Side Client Certificate Verification

mTLS is only meaningful when the server checks the certificate against profile and policy. The process can be divided into layers.

### Path Verification

- Parse the certificate and provided intermediate certificates.
- Build a path to a permitted trust anchor.
- Verify signatures on every certificate.
- Check Basic Constraints, path length, Name Constraints, and critical extensions where applicable.
- Never trust a trust anchor merely because the client sent it in the chain.

### Validity and Status Verification

- Check notBefore and notAfter.
- Use a sufficiently trustworthy time source.
- Check revocation status via CRL, OCSP, or internal mechanism per policy.
- Verify freshness and signature of status information.
- Define behavior when status cannot be queried.

An unexpired certificate can still be revoked. These two checks are independent.

### Purpose and Key Verification

- EKU must suit client authentication if required by profile.
- Key Usage must permit the required signing operation.
- Key algorithms and parameters must be accepted.
- CertificateVerify must be valid for the certificate's public key and the current session transcript.

### Identity Mapping

After PKI verification, the server must determine which subject the certificate represents. This can use URI SAN, otherName, or a profile-governed attribute. Mapping rules must consider trust domain, SAN type, namespace, tenant, and principal status.

Do not default to taking Subject CN or the first SAN as the identity. Do not map purely by string if multiple CAs or tenants could issue the same value.

## 11. Client-Side Server Authentication Remains Mandatory

mTLS does not eliminate the requirement for the client to verify the server. In a normal mTLS connection, both sides must authenticate each other's identity.

The client should check:

- Server chain terminates at a configured trust anchor.
- Endpoint name matches the appropriate SAN for the name the client intends to access.
- Certificate is valid and revocation status satisfies policy.
- EKU and Key Usage suit server authentication.
- Key algorithm and parameters are accepted.
- Server CertificateVerify proves possession of the corresponding private key in the session.

If the client skips server verification while still sending its own certificate, it may expose its identity and provide authentication proof to a rogue endpoint. Therefore, mTLS must protect both directions per policy.

## 12. Distinguishing TLS Authentication from Application Authorization

A client certificate identifies which subject can connect. It does not automatically grant access to every resource.

For example, a workload has a valid certificate mapped to principal inventory-reader. The application may allow reading inventory data while denying price updates or account management.

After authentication, the application must decide:

- Which tenants may the principal access?
- Which APIs or functions may it call?
- Which resources can it read, write, or control?
- Do permissions depend on device or workload status?
- When a certificate is revoked or principal locked, are active sessions terminated?

A valid certificate should never become broad administrative privilege merely because it was signed by an internal CA.

### TLS Connection vs. Application Request

TLS authenticates at the connection level. One connection may be reused for multiple application requests. Therefore, if a proxy or service handles multiple requests on the same connection, ensure TLS identity is properly bound to each request and never mixed across tenants or users.

If the application needs to authenticate individual end users, workload or gateway mTLS can serve as a machine identity layer; end users may still need separate authentication.

## 13. TLS Termination at a Proxy or Gateway

In architectures with load balancers, API gateways, or service meshes, TLS may terminate at the proxy. In that case, the proxy directly verifies the client certificate. Downstream services may see only connections from the proxy.

If the proxy forwards verified identity to downstream services, you must:

- Use a protected, authenticated internal channel between proxy and service.
- Trust identity metadata only when generated by an authorized proxy.
- Strip or overwrite identity headers sent by the client.
- Bind identity information to the exact connection or request.
- Log issuer, serial, or fingerprint as needed for auditing.
- Restrict which tenants and workload groups a proxy is allowed to represent.

Never trust a field like X-Client-Certificate or X-Device-ID simply because it appears in a request. If a client can set that header itself and the backend fails to verify provenance, an attacker can self-assert a different identity.

## 14. Deciding Between Mandatory and Optional mTLS

### Use Mandatory mTLS

Appropriate when every legitimate client can be issued a certificate and client identity is a prerequisite to opening connections or invoking functions.

Examples:

- Connections between registered internal workloads.
- Managed industrial devices.
- Administrative APIs restricted to certificate-bearing clients.
- Channels between gateways within the same trust domain.

Issuance, renewal, key rotation, revocation, and device support workflows must exist before enabling a required policy. Lacking the ability to issue certificates to all valid clients can cause widespread outages.

### Use Optional mTLS

Appropriate when the same endpoint serves both certificate-bearing and non-certificate clients, or extra identity is only needed for certain operations.

However, the application must maintain clear authentication state. Connections without certificates must never inherit the same permissions as mTLS-authenticated connections. Sensitive endpoints or functions must check for a verified principal.

### Choose Separate Endpoints

In some architectures, separating mTLS endpoints from regular TLS endpoints makes policies easier to reason about. For instance, a public endpoint serves users and an internal endpoint accepts only registered workloads.

This approach may increase endpoint count and require managing separate configurations, DNS, server certificates, and monitoring. The decision should reflect trust boundaries and operational needs.

## 15. Performance, Compatibility, and Identity Privacy

### Handshake Overhead

mTLS adds the server sending a request, the client sending a certificate chain, and generating a verification signature. This can increase handshake data size, signature processing cost, and chain verification work.

In typical initial TLS 1.2 or TLS 1.3 handshakes, the client certificate is exchanged within existing handshake flights; mTLS does not necessarily add an extra round trip solely for the client certificate. Post-handshake authentication may introduce extra exchanges after the main handshake completes.

Long certificate chains, constrained devices, or remote revocation queries can noticeably increase latency. Measure in realistic environments rather than inferring purely from message counts.

### Compatibility

Clients need a suitable certificate, usable private key, and proper trust store. Legacy devices, browsers, gateways, or TLS libraries may vary in support for algorithms, profiles, and post-handshake authentication.

Verify compatibility across both connection endpoints and intermediate proxies.

### Identity Privacy

Client certificates can disclose organizational, device, or user identifiers.

In a typical full TLS 1.2 handshake, the client's Certificate is sent before ChangeCipherSpec, so contents can be observed on the wire. TLS 1.3 protects handshake messages after ServerHello, so the client's Certificate in this flow is encrypted.

Even when the protocol protects contents, logs, proxies, issuance systems, and certificate stores may still retain identity information. Limit SAN data to what is necessary and control log access.

### Session Resumption

Resumed sessions may not re-exchange all certificates. Therefore, do not assume every new connection re-runs full certificate authentication steps. Systems must define what authentication state is inherited on resumption, how long that state remains valid, and how revocation or principal locking applies.

## 16. Post-Handshake Authentication in TLS 1.3

TLS 1.3 supports requesting a client certificate after the main handshake completes, if that capability was negotiated. The client advertises `post_handshake_auth` support in ClientHello. Later, the server can send CertificateRequest with a non-empty context to ask for additional authentication.

This mechanism is useful when a service only needs client identity at a later stage. However:

- It is not TLS 1.2-style renegotiation.
- The application must control which functions are permitted prior to additional authentication.
- The response must be correlated to the exact request context.
- Support must be verified at both endpoints and intermediate components.
- Do not treat a connection that completed the main handshake as having an mTLS identity if the client certificate has not been verified.

For many systems, authenticating in the initial handshake or using separate endpoints is easier to operate and test.

## 17. Test Matrix Comparing One-Way TLS and mTLS

Use the same test client and change one condition at a time. Record results on both the client and server sides.

| Test Case | Configuration/Input | Expected Result |
|---|---|---|
| 1. Valid one-way TLS | Server cert matches name, trusted chain | Connection completes; server has no client identity from TLS cert |
| 2. Valid mTLS | Client cert matches profile, private key usable | Server verifies and maps to right principal |
| 3. Client cert omitted | Server configured as required | Handshake rejected |
| 4. Client cert omitted | Server configured as optional | Connection may complete, but no certificate-based client identity |
| 5. Client cert from unknown CA | Untrusted trust anchor | Server rejects authentication |
| 6. Expired client cert | notAfter in the past | Server rejects per time policy |
| 7. Not-yet-valid client cert | Before notBefore | Server rejects per time policy |
| 8. Wrong EKU | Unsuitable for client authentication | Server rejects per profile |
| 9. Wrong Key Usage | Does not allow required signing operation | Server rejects |
| 10. Unmapped SAN | Valid certificate but principal not registered | Server rejects or restricts per policy |
| 11. Invalid CertificateVerify | Invalid signature proof | Handshake fails |
| 12. Revoked certificate | Revocation status published and checked | Server rejects per status policy |
| 13. Server cert wrong name | SAN does not match endpoint | Client rejects |
| 14. Server cert from unknown CA | Untrusted trust anchor | Client rejects |
| 15. Undecrypted TLS 1.3 trace | Ordinary packet capture only | Do not conclude CertificateRequest is missing from encrypted records alone |
| 16. Session resumption | Resumed session instead of full handshake | Note that certificate may not be resent; check authentication inheritance policy |

### Recording Evidence

Each test case should archive:

- TLS version and handshake type.
- Required/optional configuration.
- Test certificate and profile.
- Chain and status verification outcomes.
- Server decision logs.
- Packet traces stripped of sensitive data.
- Expected result and actual result.
- Reason for acceptance or rejection.

Do not include private keys or session secrets in test reports. If trace decryption files are needed, store them in a controlled area and delete them per procedure.

## 18. Design Review Checklist

### Authentication Boundaries

- [ ] Is it decided whether the server authenticates clients at the TLS layer or application layer?
- [ ] Are endpoints requiring mTLS identified?
- [ ] Is required or optional policy clearly specified?
- [ ] Are connections without client certs restricted to appropriate functions?
- [ ] Is TLS identity distinguished from end-user identity?

### Certificates and Keys

- [ ] Does the client certificate have a dedicated profile and governed SAN?
- [ ] Do EKU and Key Usage suit client authentication?
- [ ] Does the server check trust chain, validity, and revocation status?
- [ ] Is CertificateVerify checked to prove private key possession?
- [ ] Are renewal, rekey, and revocation workflows defined?
- [ ] Is there a policy for when revocation status cannot be checked?

### Observability and Operations

- [ ] Are traces classified as full handshake or resumed handshake?
- [ ] Are TLS 1.2 and TLS 1.3 distinguished when reading message positions?
- [ ] Are decryption sources or endpoint logs available when observing TLS 1.3?
- [ ] Are authentication failures tracked by issuer, profile, and cause?
- [ ] Are identity details and session secrets protected?
- [ ] If TLS terminates at a proxy, is identity forwarded over a trusted channel?

### Authorization and Incidents

- [ ] Are principals mapped to least-privilege permissions?
- [ ] Are there mechanisms to lock principals and terminate sessions when devices are revoked?
- [ ] Is there separate handling for tenants and trust domains?
- [ ] Are tests run for wrong CA, wrong EKU, expired, revoked, and bad signature certificates?
- [ ] Is there a transition plan if a CA or signing key is compromised?

## 19. Trace Analysis Exercise

An internal service has two endpoints. Endpoint A uses server-authenticated TLS and authenticates workloads via application-layer tokens. Endpoint B requires mTLS with client certificates issued from the internal PKI. An operations team captures two packet traces: trace A completes a TLS 1.3 handshake; trace B shows ServerHello followed by encrypted handshake records, and then the connection closes. No session secrets are available to decrypt trace B.

Analyze:

1. Why does trace A completing not prove the workload was authenticated by a client certificate?
2. For trace B, can you conclude whether CertificateRequest was sent solely from the undecrypted packet capture?
3. What data should be collected from the server to determine whether it requested a certificate and why the connection closed?
4. If logs show the client sent an empty Certificate, how do required and optional policies lead to different outcomes?
5. If the client sent a certificate with a valid chain but the SAN does not map to the registry, how should the server handle it?
6. Why is CertificateVerify necessary when a client presents a certificate with a signing key?
7. If trace B was actually a resumed session, why might all certificate messages not appear?
8. If a proxy terminates mTLS and forwards requests to a downstream service, how must the service protect principal information?
9. If a workload is revoked while a TLS connection is open, what actions should the system consider?
10. If TLS 1.3 handshake contents must be observed, how do you collect evidence without exposing session secrets?

**Self-Check Hints:**

- Endpoint A authenticates workloads using application-layer tokens; TLS only authenticates the server in the described model.
- Encrypted records after TLS 1.3 ServerHello do not reveal message contents without decryption.
- Use server TLS logs, certificate verification logs, application logs, and endpoint configuration to determine the cause.
- Required rejects when no suitable certificate is provided; optional may continue but without certificate-based client identity.
- An unmapped SAN must not be granted a principal or permissions based on that identity.
- CertificateVerify proves ability to use the private key and binds proof to the current session.
- Session resumption may omit resending all certificates; always note handshake type.
- Proxy must verify the client, strip client-asserted headers, and pass the principal over an authenticated internal channel.
- Revocation may require blocking new requests, closing or bounding active sessions, and updating principal state per policy.
- Decrypt only in a controlled test environment, restrict access, and delete session secrets after use.

One-way TLS authenticates the server using a certificate; mTLS adds certificate-based client authentication within the same TLS connection. When observing, look for CertificateRequest, Certificate, CertificateVerify, and Finished outcomes, while distinguishing full handshakes from resumed sessions. TLS 1.2 and TLS 1.3 differ in message placement and observability. Finally, a valid certificate only establishes PKI identity; the application must still map the principal, enforce authorization, and manage the certificate lifecycle.
