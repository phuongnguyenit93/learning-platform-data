# Requesting, Selecting, and Validating Client Certificates

In two-way TLS authentication (mutual TLS, mTLS), the server requires the client to present a certificate to prove its identity. The client must select a certificate that matches the request and prove control of the corresponding private key, while the server must verify the trust chain, purpose, identity, and status of the certificate before accepting the connection.

A client certificate can represent a user, a device, or a service. Selection and verification must be based on the system's security policy, not merely on whether a certificate is available in the keystore. This lesson covers the process at the protocol level and information security principles, independent of programming language, operating system, or deployment platform.

After this lesson, you can:

- Explain when a server requests a client certificate and what information may appear in the request.
- Select a certificate based on identity, issuer, purpose, algorithm, and key usability.
- Describe how the client proves control of the private key during a TLS session.
- Validate a client certificate against the trust chain, EKU, Key Usage, identity, and revocation status.
- Distinguish certificate authentication from identity mapping and application authorization.
- Handle cases where no suitable certificate is available or verification fails according to an explicit policy.

## 1. mTLS and the Role of Client Certificates

In a standard TLS connection, the client verifies the server certificate to ensure it is connecting to the expected endpoint. With mTLS, the server also requires the client to authenticate using a certificate. Thus, both parties can verify each other's identity.

| Side | Certificate Presented | Verifying Party | Purpose |
|---|---|---|---|
| Server | Server certificate | Client | Authenticate the endpoint the client is connecting to |
| Client | Client certificate | Server | Authenticate the user, device, or service connecting |

A client certificate typically contains a public key and identifiers in the Subject/SAN. The client holds the corresponding private key and uses it to generate cryptographic proof during the handshake. The private key is never sent to the server.

mTLS is appropriate when a system requires authentication at the connection layer, for example:

- A service calling an internal API that needs to prove its workload identity.
- A device that must authenticate before being allowed to connect to a network or management service.
- A user accessing a system that requires a personal certificate.
- Two systems belonging to different administrative domains that need to authenticate each other before exchanging data.

mTLS authenticates the identity of the connecting endpoint according to certificate policy. It does not by itself decide which APIs the connecting endpoint may call or which data it may access; authorization remains a separate step.

## 2. When Does the Server Request a Client Certificate?

A server can be configured with multiple levels of client authentication:

- **Required:** the connection proceeds only if the client presents a valid certificate and proves control of the private key.
- **Optional:** the server requests a certificate but may continue the session if the client does not present one, if policy permits.
- **Per-resource or staged:** some systems may require additional authentication before accessing a group of resources or performing a sensitive action.

Choosing the mode depends on the risk model. For an API reserved exclusively for registered workloads, mandatory mTLS may be a prerequisite for establishing a connection. For a system with multiple user groups and authentication methods, optional mode may exist, but it must clearly define which resources cannot be accessed without a certificate.

### Certificate Request During the Handshake

In TLS, the server can send a client certificate request message (commonly called `CertificateRequest`). Depending on the TLS version and configuration, the request may provide hints or constraints such as:

- Accepted CAs or issuers.
- Signature algorithms that the server can verify.
- Appropriate key types or certificate formats.
- Extensions or context information required by the protocol version.

These hints help the client choose a suitable certificate, but they do not replace the server's verification of the received certificate. The CA list sent in the request is not proof that every certificate issued by those CAs is permitted to access the system.

Message details and certificate request capabilities can vary across TLS versions. When designing, rely on the protocol specification and actual configuration rather than assuming all versions behave identically.

## 3. Client Selection of a Suitable Certificate

A client may hold multiple certificates: user certificates, device certificates, service certificates, expired certificates, or certificates issued for other purposes. A certificate should not be selected simply because it is the first one in the keystore.

The selection process should evaluate the following criteria:

| Criterion | What to Check |
|---|---|
| Identity | Does the Subject/SAN represent the exact user, device, or service needed for the connection? |
| Issuer | Was the certificate issued by a CA that the server is expected to accept? |
| Validity | Is the certificate currently valid and not yet expired? |
| EKU | Does it permit the client authentication purpose according to policy? |
| Key Usage | Does it permit the signature operation required by the protocol? |
| Algorithm | Do the public key and signature algorithm meet policy? |
| Private key | Does the client have permission to use the corresponding private key? |
| Status | Is the certificate revoked or disabled according to policy? |
| Scope | Does the certificate belong to the right organization, environment, or service domain? |

The client should select a certificate that matches the role and the principle of least privilege. For example, a device that has both a network authentication certificate and a data-signing certificate should not automatically use the data-signing certificate for every mTLS request.

### When Multiple Certificates Match

If multiple certificates meet the technical requirements, the client needs to apply clear selection rules, such as prioritizing the certificate bound to the exact service or account identity, environment, and validity period. For personal certificates, user confirmation may be required before use if the operation has security or legal significance.

All available certificates should not be sent automatically. Presenting multiple unnecessary certificates can leak information about the user, device, organization, or trust domains in which the client participates.

### When No Suitable Certificate Is Available

If no suitable certificate is available, the client should report a meaningful error and stop or use a policy-approved alternative method. It must not automatically pick a certificate with the wrong purpose just to complete the connection. If the server requires mandatory mTLS, the absence of a suitable certificate must result in authentication rejection.

## 4. Checking the Certificate Before Presenting It

The client may perform several local checks before sending a certificate to avoid presenting the wrong or unusable certificate. However, client-side checks do not replace independent verification by the server.

Local checks should include:

- The certificate belongs to the expected user, device, or service.
- The certificate is within its validity window.
- EKU permits client authentication according to the profile.
- Key Usage is compatible with the key-proof operation in the protocol.
- Key algorithms and parameters meet the client's policy.
- The corresponding private key is usable and not locally disabled.
- The required certificate chain is available or can be supplied according to appropriate rules.

If the client knows a certificate has been revoked or its key is compromised, it should not continue presenting that certificate. Even so, local status may be stale; the server must still check status independently according to its own policy.

## 5. Presenting the Certificate and Proving Private Key Control

During the handshake, the client sends its certificate and any required intermediate certificates according to protocol rules. Next, the client must prove that it can use the private key corresponding to the public key in the certificate.

In modern TLS, this proof is typically performed via a signature message bound to the handshake transcript (for example, `CertificateVerify`). The server verifies the signature using the public key in the certificate. Signing data bound to the current session prevents capturing an old signature and replaying it in another connection.

```text
Client                                          Server
    |                                             |
    |<------ client certificate request ----------|
    |                                             |
    |------ client certificate and chain -------->|
    |                                             |
    |------ proof of private key control -------->|
    |                                             |
    |                              verify chain,
    |                              purpose, identity,
    |                              status, and signature
    |                                             |
    |<------ continue or reject handshake --------|
    |                                             |
    |------ authenticated application request --->|
```

The server does not need and must not receive the private key. It only receives the certificate, signature, and protocol data needed for verification. If the signature is invalid or not bound to the correct session, the server must reject authentication.

### Key Proof Does Not Mean the Identity Is Correct

A valid signature only proves that the participant can use the corresponding private key. To conclude which user, device, or service the key belongs to, the server must also verify the certificate and map the identity according to policy. If a key is copied to multiple parties, the signature alone does not distinguish the legitimate party from one using an unauthorized copy.

## 6. Server Verification of the Client Certificate

The server must perform independent verification, even if the client checked the certificate before presenting it. The steps typically include:

1. **Path building:** find a chain from the client certificate through intermediate CAs to a trust anchor accepted by the server.
2. **Signature verification:** check the signature on every certificate in the path.
3. **CA role verification:** check Basic Constraints, Key Usage, and required path constraints.
4. **Validity check:** confirm that the certificate and intermediate CAs are valid at the time of verification.
5. **Identity check:** read Subject/SAN according to the subject type and mapping policy.
6. **Purpose check:** EKU must permit client authentication; Key Usage must be compatible with the cryptographic operation.
7. **Algorithm check:** the public key and signature algorithm satisfy cryptographic policy.
8. **Status check:** verify CRL/OCSP or an accepted status mechanism.
9. **Key proof verification:** verify the client's signature and its binding to the TLS session.
10. **Identity mapping:** translate the verified identity into an internal principal, account, device, or workload.

The exact order may depend on the protocol version and verification library. However, the server must not skip a mandatory check just because another check succeeded.

### Trust Chain Verification

The server needs a clearly managed trust store. It should not accept every CA in a broad trust store if the service only needs to authenticate a group of internal subjects. A dedicated CA domain or an issuer-restriction policy can be used to reduce the trust scope, provided distribution and changes to trust anchors are managed securely.

### EKU and Key Usage Verification

Client certificates typically require an EKU matching `clientAuth` under policy. If EKU is absent, handling depends on the standard, profile, and relying party policy; do not guess. Key Usage must permit the cryptographic operation required by the protocol, usually involving digital signatures during key proof.

A server certificate with an EKU restricted to `serverAuth` should not be accepted as a client certificate if policy requires the `clientAuth` EKU. A certificate with a valid trust chain can still be for the wrong purpose.

## 7. Mapping Identity to an Account or Workload

After the certificate and key proof are verified, the server must determine the corresponding internal principal. This is the identity mapping step and should not be confused with signature verification.

Identity sources may include:

- Subject Distinguished Name.
- DNS SAN for named devices or services.
- URI SAN for workloads or service identities within a namespace.
- Email SAN or user identifier according to policy.
- A custom organizational identifier recorded in an appropriate extension.

Mapping must ensure:

- The identifier is unique within the managed scope.
- It does not rely merely on a display name that can change or be reused.
- Account, device, or workload status is checked.
- An overly broad identifier is not allowed to represent multiple independent subjects without explicit controls.
- The principal can be traced back to the certificate, issuer, serial number, and issuance process.

If a certificate is valid but cannot be mapped to an accepted principal, the server must reject it or route it through a defined workflow. It must not create a new account or grant permissions automatically simply because the certificate was signed by a trusted CA.

## 8. Authentication and Authorization Are Two Separate Steps

mTLS confirms identity at the connection layer. After authentication succeeds, the application must still decide what the principal is allowed to do.

For example, two services may both authenticate successfully via mTLS:

- `inventory-api` is allowed to read inventory data.
- `billing-api` is allowed to create payment requests but must not access secret keys of other services.
- An authenticated device may only be allowed to send telemetry data, not access the administrative interface.

Broad permissions should not be granted solely because a certificate was issued by an internal CA. Permissions must be based on the mapped identity, resource, action, environment, and the principle of least privilege.

### Binding Certificates to Sessions and Application Sessions

An authenticated TLS session does not automatically mean every application session or reused connection shares the same policy. The system must define how the authenticated principal is bound to the application session and how to handle session resumption, account status changes, and certificate revocation. When critical changes occur, determine whether open sessions must be terminated or re-authenticated.

## 9. User, Device, and Service Certificates Have Different Requirements

Client certificates do not always represent an individual. Selection and verification policies must consider the subject type.

| Subject Type | Common Identifiers | Additional Verification Points |
|---|---|---|
| User | Subject, email SAN, or organizational ID | Account status, employment/personnel relationship, certificate usage rights, and whether user confirmation is required |
| Device | Asset tag, DNS SAN, device ID, or URI SAN | Whether the device is still managed, not lost, and meets compliance status |
| Service/workload | URI SAN or DNS SAN within a managed namespace | Whether the workload belongs to a registered service, the right environment, and the right owner |

For user certificates, keys may be protected by hardware or a personal keystore and usage may require user confirmation. For devices or services, keys may be generated and held in hardware or a workload-protected area. Each type requires its own issuance, renewal, replacement, and revocation processes.

## 10. Privacy When Presenting Client Certificates

A client certificate can reveal personal names, email addresses, device IDs, organization names, or internal structures. A client should not present a certificate to every server merely because the server sends a request.

Measures to consider:

- Present a certificate only after the client has verified the server's identity and policy permits it.
- Select a certificate scoped to the service; do not send an internal certificate to an unrelated public server.
- Limit Subject/SAN fields containing unnecessary personal information or internal data.
- Do not present multiple certificates when one suitable certificate suffices.
- For users, provide clear information and require confirmation when certificate selection has security significance.
- Assess whether a server can infer the organization, account, or device from the issuer and identifiers in the certificate.

The fact that a server requests a certificate does not mean the client must send just any certificate it holds. The client must apply selection and privacy policies before presenting one.

## 11. Common Errors and How to Handle Them

| Situation | Possible Cause | Appropriate Action |
|---|---|---|
| No certificate selected | No matching certificate or client is not permitted to use the key | Stop or use a policy-permitted alternative method |
| Certificate rejected by server | Issuer not in trust domain, missing chain, or wrong chain | Check trust store, chain, and CA policy |
| Unsuitable EKU | Certificate was issued for another purpose | Use a certificate with the right profile; do not bypass EKU |
| Invalid key-proof signature | Wrong key, inaccessible key, or signature not bound to the session | Reject handshake and investigate key/certificate |
| Certificate expired or revoked | Lifecycle unmanaged or key/subject no longer valid | Reissue per process and handle old certificate |
| Identity cannot be mapped | SAN/Subject does not match an account or workload | Reject or handle through identity registration workflow |
| Disallowed algorithm | Key or signature does not satisfy policy | Replace key/certificate according to current profile |
| Unable to check status | CRL/OCSP unavailable or data stale | Apply approved fail-closed/soft-fail policy |

Error messages shown to users should be clear enough for troubleshooting without revealing internal details, private CA names, or information that aids system reconnaissance. Operational logs may store more detailed error codes subject to access controls.

## 12. Testing mTLS Deployments

Testing must cover both success and failure cases on both sides.

### Success Cases

- Client presents a certificate issued by a trusted CA with the correct purpose.
- Certificate chain is complete or can be constructed according to policy.
- Certificate is currently valid and revocation status meets requirements.
- SAN/Subject maps to the right principal.
- Client proves control of the private key in the session.
- Server grants the appropriate application permissions after authentication.

### Failure Cases

- Failing to present a certificate when mTLS is required.
- Certificate issued by an untrusted CA.
- Certificate with wrong EKU or Key Usage.
- Certificate expired, not yet valid, or revoked.
- Incorrect or unmappable SAN/Subject.
- Private key unavailable or invalid key-proof signature.
- Key algorithm or parameters do not meet policy.
- Unable to retrieve revocation status or status data is too stale.
- Client certificate presented to a server not permitted to receive that information.
- Session resumption or long-lived connections mishandled when identity is disabled.

### Post-Authentication Authorization Tests

- A valid certificate without permissions must be denied resource access.
- Two different identities must receive permissions according to their separate policies.
- A device certificate must not automatically map to a user identity.
- A disabled subject must be unable to continue access under session policy.
- Logs must correlate the authenticated identity with the access decision.

## 13. Deployment and Operations Checklist

### Server Side

- [ ] Clearly define whether mTLS is required, optional, or applied per resource.
- [ ] Trust store contains only CAs appropriate for the expected client group.
- [ ] Certificate request policy explicitly specifies accepted purposes, issuers, and algorithms.
- [ ] Fully verify chain, validity, SAN/Subject, EKU, KU, and status.
- [ ] Verify proof of private key control bound to the session.
- [ ] Map identity to a stable principal and enforce authorization separately.
- [ ] Maintain procedures to update trust anchors, revoke certificates, and invalidate sessions when needed.

### Client Side

- [ ] Only select a certificate matching the identity, purpose, and environment.
- [ ] Do not present a certificate to an unverified or out-of-scope server.
- [ ] Private key is protected and never transmitted over the network.
- [ ] Handle cases cleanly when no suitable certificate exists or the user declines to select one.
- [ ] Maintain processes for renewal, key replacement, and revocation.
- [ ] Minimize exposure of unnecessary identifying information.

### General Operations

- [ ] Logs record authentication outcome, principal, and rejection reason at an appropriate level.
- [ ] Never log private keys, passwords, or session secrets.
- [ ] Monitor expiring certificates and unusual spikes in verification failures.
- [ ] Periodically test invalid certificates, revoked certificates, and disallowed algorithms.
- [ ] Legacy compatibility policies have defined scope, expiration, and risk owners.

## 14. Self-Assessment Scenarios

**Scenario 1: The server sends a certificate request, but the client only has a `serverAuth` certificate.** Should it present that certificate for client authentication?

No, if policy requires the `clientAuth` EKU. The client needs to select a certificate for the right purpose or stop the connection; the server must also independently check EKU.

**Scenario 2: The client presents a certificate issued by a trusted internal CA and the key-proof signature is valid.** Can the server immediately grant administrative privileges?

No. The server must map the identity to a principal and apply authorization policy. Successful authentication does not automatically grant administrative privileges.

**Scenario 3: A client has multiple valid certificates for multiple services.** Should it send all of them for the server to choose?

No. The client should select the certificate matching the request and proper scope, avoiding unnecessary identity disclosure.

**Scenario 4: A certificate is within its validity period but was revoked because the private key was compromised.** The key-proof signature may still be mathematically valid; should the server accept it?

No. The server must check revocation status and reject the certificate according to policy. A valid signature does not make a revoked certificate trustworthy again.

**Scenario 5: The server cannot map the certificate's SAN to an account or workload.** Should it automatically create a principal based on the name in the certificate?

No. Mapping must rely on registration workflows and stable identifiers. If an accepted principal cannot be determined, the server must reject the connection or require registration per procedure.

## 15. Conclusion

In mTLS, the server requests a client certificate when it needs to authenticate a user, device, or service at the connecting endpoint. The client must select a certificate matching the identity and purpose, protect the private key, and prove control of the key in the session. The server must independently verify the trust chain, validity, identity, EKU, Key Usage, algorithms, revocation status, and session-bound signature.

After authentication, the system must map the identity to a principal and perform authorization separately. Good design also restricts which certificates are presented, protects privacy, cleanly handles missing suitable certificates, and tests both authentication failures and authorization failures. When both sides fulfill their responsibilities, mTLS provides verifiable two-way proof of identity that can be audited and managed across the certificate lifecycle.
