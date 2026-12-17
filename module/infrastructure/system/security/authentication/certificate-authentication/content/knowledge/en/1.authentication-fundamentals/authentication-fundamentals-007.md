# Distinguishing Subject Authentication from Transport Encryption and Access Authorization

In a security system, three questions are often conflated into one:

- **Who is connecting?** This is a question of subject authentication.
- **Is exchanged data protected while traversing the network?** This is a question of transport security, typically encompassing encryption and integrity checking.
- **What is the authenticated subject allowed to do?** This is a question of access authorization.

These three functions can work together within a single connection session, but they serve different purposes and produce different outcomes. Certificate-based authentication verifies the identity bound to a public key. Transport encryption protects data in transit. Authorization decides which resources or actions that identity is allowed to access. A secure system must design and test all three layers separately.

## 1. Subject Authentication: Verifying the Identity of the Connecting Party

Authentication is the process of verifying whether a subject truly holds the identity they claim. A subject can be a user, server, device, service, or system component. The authentication outcome is typically represented as an identity or principal for subsequent steps to use.

In certificate-based authentication, a public-key certificate (typically an X.509 certificate) binds a public key to subject identifying information according to the certification authority's policy. A certificate typically contains information such as:

- The Subject and appropriate identifiers, such as Subject Alternative Name (SAN).
- The corresponding public key.
- The Issuer, serial number, and validity period.
- Key Usage and Extended Key Usage, if present.
- The issuer's digital signature so the verifier can validate the certificate.

Certificates are public data. Sending a certificate file by itself does not prove the sender possesses the corresponding private key. To authenticate, the connecting party must also prove control of the private key, typically by creating a digital signature over challenge data or handshake data that the verifier can validate with the public key in the certificate.

The private key is not sent to the verifier. If another party only copies a public certificate without the corresponding private key, they cannot complete the proof-of-key-control step in a properly designed protocol.

### What Does Certificate Validation Include?

A verifying party should not check only whether the certificate has a valid signature. Validation typically needs to examine the full trust policy:

1. **Trust chain:** whether the certificate's signature can be traced through intermediate certificates to a configured trusted root CA.
2. **Validity period:** whether the current time falls within `Not Before` and `Not After`.
3. **Identity:** whether the name in the certificate matches the server or subject the verifier intends to connect to. For hostnames, appropriate DNS/IP names must be checked per protocol rules; do not rely solely on the certificate being signed by a trusted CA.
4. **Intended usage:** whether the certificate is permitted for the authentication purpose being performed, based on Key Usage, Extended Key Usage, and applicable policy.
5. **Revocation status:** whether the certificate was revoked prior to expiration, according to checking mechanisms and policies such as CRL or OCSP when used.
6. **Trust policy:** whether the CA, certificate type, algorithms, and key length meet the system's security requirements.

Certificate chain validation answers whether the certificate was issued under a trusted root. Checking name and intended usage answers whether that certificate matches the exact peer and role connecting. Both steps are necessary.

## 2. Transport Encryption: Protecting Data During Exchange

Encryption in transit prevents unauthorized parties from reading content while data traverses the network. A secure transport channel typically also provides detection of data modified in transit (integrity), allowing the receiver to recognize when messages are no longer intact.

TLS is a common example of a transport-channel protection protocol. After the handshake, both sides establish session keys to protect exchanged data. In a TLS configuration with server certificate authentication, the connecting party checks the server's certificate and proof of private key possession during the handshake. Thereafter, application data is protected using session keys.

What must be distinguished is that **encryption and authentication are two distinct properties**. A connection can encrypt data while the peer's identity remains unverified against the identity expected by the application. For example, if certificate verification is skipped or all certificates are accepted, the connection may be encrypted to an untrusted endpoint. In that case, an intermediary can establish two separate encrypted connections with both sides and relay data between them.

Conversely, authenticating identity at one layer does not automatically protect all transmitted data. If data after authentication continues over an unprotected channel, content can still be eavesdropped on or altered. Authentication and channel protection must be designed together.

### Server Certificates and Mutual Authentication

In a typical TLS connection with server authentication:

- The client validates the server certificate and proof that the server controls the corresponding private key.
- The server is authenticated to the client per configured identity and trust policy.
- Both sides establish session keys to protect exchanged data.

In mutual TLS (mTLS), the server also requires the client to provide a certificate and prove control of the corresponding private key. Thus, both sides can authenticate each other's identity. mTLS is commonly used in communication between services, devices, and internal systems.

Mutual authentication still does not decide whether the client is permitted to call every API or whether the server is permitted to access every client resource. It only provides an authenticated identity for authorization policy to use.

## 3. Access Authorization: Deciding Permitted Actions

Authorization occurs after the system has an authenticated identity, or after the system evaluates an access context against policy. It answers what a subject is allowed to do on which resource under which conditions.

An authorization decision can be based on:

- The authenticated principal identity.
- Roles, groups, or attributes assigned to the principal.
- The requested resource and specific action, such as read, create, update, or delete.
- Context such as environment, time, sensitivity level, or device status.
- Organizational and application access control policies.

For example, a payment service may authenticate a calling service with a valid client certificate. The certificate identity is mapped to principal `payment-reporting-service`. Policy may grant this principal permission to read transaction status, but not permission to issue refunds or modify account information. A valid certificate proves service identity per trust policy; it does not automatically grant all permissions to that service.

Authorization is typically enforced at the API gateway, application service, identity management system, or resource control layer. Permission checks must occur where sufficient info about principal, resource, and action is available. Establishing mTLS should not be treated as a reason to skip application-layer permission checks.

## 4. Coordinated Flow Among the Three Functions

A service connection flow can proceed as follows:

1. Service A initiates a connection to Service B.
2. B sends its server certificate. A verifies the trust chain, validity period, hostname, intended usage, and revocation status per policy.
3. B proves control of the private key corresponding to the certificate. If mTLS is used, B also asks A to provide a client certificate; A proves control of its private key, and B verifies that certificate and proof.
4. Both sides complete the handshake and establish session keys. The transport channel protects data confidentiality and integrity.
5. B maps A's authenticated identity to an internal principal.
6. When A requests an operation, B checks authorization policy for that principal, resource, and action.
7. B executes the operation only if the authorization decision permits it; decisions and security events must be logged per audit policy.

```text
Service A                 Secure Channel                 Service B
    |                          |                            |
    |---- connection req ----->|                            |
    |<--- B's certificate -----|                            |
    | verify CA, name, validity|                            |
    |---- prove key ---------->|                            |
    |<=== establish session keys and protect data =========>|
    |---- request protected action ------------------------>|
    |                          |           authenticate principal
    |                          |           check permissions
    |<---------------- allow / deny result -----------------|
```

In the diagram, certificate authentication verifies the peer, the secure channel protects exchanged data, and authorization decides whether the specific request is executed. These are related steps that do not substitute for one another.

## 5. Real-World Example: A Valid Certificate Yet the Request Is Denied

Suppose a platform has two services: `inventory-service` managing inventory and `report-service` generating reports. Both services use certificates issued by an internal CA.

`report-service` connects to `inventory-service` via mTLS. `report-service`'s client certificate has a valid trust chain, is unexpired, has the right client authentication purpose, and has valid private key proof. Therefore, `inventory-service` successfully authenticates the principal corresponding to `report-service`.

Next, `report-service` sends a request to delete an item. Policy only permits this principal to read inventory data. The right outcome is to deny the delete request, even though the mTLS connection succeeded. If `report-service` sends a request to read inventory, policy may allow it.

This scenario shows:

- A valid certificate does not mean every action is permitted.
- An encrypted transport channel does not mean the application verified the right identity if certificate checks were skipped.
- Successful authentication does not replace per-resource and per-action authorization checks.

## 6. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| Having a certificate means authentication succeeded | Trust chain, validity period, identity, intended usage, and proof of private key control must be verified per protocol. |
| A public certificate is a secret | Certificates and public keys can be shared; private keys must be protected. |
| An HTTPS connection means the application has authorized access | HTTPS/TLS protects the channel and can authenticate the server; the application must still check permissions for each operation. |
| Transport encryption proves the peer is the right server | The certificate must be verified against the target identity; if verification is skipped, the encrypted channel may terminate at a spoofed peer. |
| mTLS lets two services access all features of each other | mTLS authenticates both sides; specific permissions are still decided by authorization policy. |
| An unexpired certificate is always trustworthy | A certificate may have been revoked, have the wrong usage purpose, wrong identity, or no longer satisfy policy. |
| A trusted CA can grant permission to any resource | The CA helps establish identity trust per issuance policy; the application or resource system decides permissions. |

## 7. Secure Verification and Operation

When designing or reviewing a certificate-based authentication system, examine each layer separately.

**For subject authentication:**

- Trust only explicitly configured CAs and certificate chains.
- Verify peer name, validity period, intended usage, and revocation status per policy.
- Verify proof of private key possession; do not treat receiving a certificate as sufficient.
- Map certificate identity to a principal clearly, avoiding reliance on a name field that is not sufficiently unique.
- Manage the certificate lifecycle: issuance, distribution, renewal, rotation, revocation, and handling compromised keys.

**For transport encryption:**

- Enable protocols and cipher suites meeting current security policy.
- Never disable certificate verification to temporarily work around connection errors.
- Protect subsequent transmission hops too; a single TLS hop does not automatically protect data after leaving the TLS termination point.
- Do not log private keys, session secrets, or sensitive data.

**For access authorization:**

- Apply the principle of least privilege.
- Check permissions by principal, resource, and action rather than checking only that the connection is authenticated.
- Default to deny when no explicit allow policy exists.
- Review permissions when service identities, roles, or certificates change.
- Log allow/deny decisions and information needed for auditing, without logging authentication secrets.

## 8. Cases Required in Testing

| Scenario | Outcome to Verify |
| --- | --- |
| Valid certificate, right CA, right name, and unexpired | Subject authentication succeeds if private key proof is valid |
| Certificate issued by an untrusted CA | Reject authentication |
| Expired or not-yet-valid certificate | Reject per validity-checking policy |
| Hostname does not match identity in certificate | Do not accept peer as intended server |
| Certificate unsuitable for intended usage | Reject using certificate for that purpose |
| Revoked certificate | Reject per revocation status checking policy |
| Valid certificate but unable to prove private key control | Authentication fails |
| Encrypted connection but principal lacks permission to read resource | Reject request at authorization step |
| Principal has read permission but lacks delete permission | Allow read and deny delete |
| Renewed or rotated certificate | Verify system accepts new certificate and handles old certificate per policy |

Tests should separate authentication outcomes, channel state, and authorization decisions. For example, a test confirming a successful TLS handshake does not prove the principal has permission to read data. Likewise, testing that an API denies an action does not prove the certificate was checked properly.

## Takeaways

- Subject authentication answers **who is connecting**; certificates bind identity to a public key and protocols must verify private key control.
- Transport encryption protects **data in transit**; certificate validation identifies a trusted peer in protocols using certificate authentication.
- Authorization decides **what the subject is allowed to do** on specific resources.
- A valid certificate and a successful mTLS connection do not automatically grant application access permissions.
- Design, operations, and testing must separate these three layers to detect the right error types and apply the right protections.
