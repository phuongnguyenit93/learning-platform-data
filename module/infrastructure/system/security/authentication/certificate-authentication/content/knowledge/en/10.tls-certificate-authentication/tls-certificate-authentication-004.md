# TLS Version Policy, Algorithms, and Authentication Configuration

TLS protects a communication channel by combining key agreement, authentication, and encryption with integrity verification. A secure TLS configuration needs to clearly define allowed protocol versions, accepted algorithm groups, certificate verification methods, and authentication requirements for each side. Simply enabling TLS or installing a valid certificate is not enough to ensure a secure connection if the system still permits legacy versions, weak algorithms, incomplete identity checks, or improper authentication settings.

Policy needs to balance three goals: protecting data and identities, maintaining compatibility with supported parties, and remaining operable, testable, and updatable across its lifecycle. A strict configuration incompatible with any legitimate client can cause outages; an overly permissive configuration to support every legacy client lowers overall protection.

This lesson presents TLS policy at a general system security level, independent of programming languages and deployment platforms.

## Objectives

After this lesson, learners will be able to:

- Distinguish the roles of TLS version, cipher suite, key exchange group, and signature algorithm.
- Design a policy that prioritizes TLS 1.3 and restricts TLS 1.2 to compatibility needs.
- Identify versions, algorithms, and configurations that should be retired.
- Configure server authentication and certificate-based mutual authentication as needed.
- Explain the roles of SAN, EKU, Key Usage, trust chain, validity period, and revocation status.
- Assess the impact of session resumption, 0-RTT, client configuration, and post-change testing.

## 1. What Components Does TLS Use to Protect a Connection?

TLS (Transport Layer Security) is a protocol that protects data in transit between two connection endpoints. In a TLS session, the parties negotiate parameters, establish session keys, authenticate identities per configuration, and then protect application data.

Key components include:

- **Protocol version:** defines the rule set and TLS capabilities used by both sides.
- **Key agreement:** enables both sides to establish a shared secret or session keys.
- **Cipher suite:** specifies data protection algorithms and associated hash functions per the TLS version.
- **Signature algorithm:** used to verify signatures during the handshake or on certificates.
- **Certificates and trust chain:** bind public keys to server or client identities.
- **Authentication policy:** defines which side must prove identity and the conditions for accepting proof.
- **Session management:** governs session lifetime, session resumption, and handling when policies or credentials change.

These components are related but cannot substitute for one another. For instance, choosing a strong cipher suite does not fix a hostname verification bug. A certificate with a valid signature also does not make a weak TLS version secure.

## 2. TLS Version Policy

### Prioritize TLS 1.3

TLS 1.3 is the modern version featuring a simplified handshake process and the removal of many legacy cryptographic mechanisms. When communicating parties support it, TLS 1.3 should be preferred for new connections.

TLS 1.3 only supports authenticated encryption (AEAD) cipher suites, uses modern key agreement mechanisms, and drops many legacy options that existed in TLS 1.2. Reducing the number of choices narrows the configuration surface and limits the risk of accidentally enabling weak algorithms.

### Retain TLS 1.2 When Compatibility Is Required

TLS 1.2 can still be configured securely if cipher suites, key exchange groups, signatures, and options are appropriately restricted. Some devices or partners that do not yet support TLS 1.3 may require TLS 1.2 during a transition period.

If TLS 1.2 must be supported, you should:

- Allow only suitable AEAD cipher suites.
- Prefer ephemeral key agreement such as ECDHE or DHE with sufficiently strong parameters.
- Eliminate static RSA key exchange and unauthenticated cipher suites.
- Restrict signature algorithms and certificates per current policy.
- Disable unnecessary legacy options and test downgrade behavior.
- Track clients still depending on TLS 1.2 to plan upgrades.

### Retire SSL and TLS 1.0/1.1

SSL is the predecessor protocol family to TLS and should not be enabled for new connections. TLS 1.0 and TLS 1.1 are deprecated, have cryptographic limitations, and are no longer suitable as default configurations. Modern policies should reject these versions.

Legacy versions should not be kept indefinitely just because a complete list of dependent clients is unavailable. Before retiring them, measure actual clients, identify legacy system owners, and set a migration deadline. If temporary exceptions exist, restrict their scope, duration, resources, and monitoring controls; never expand an exception into general policy.

### Reference Version Policy Profile

| Version | Recommended policy | Notes |
|---|---|---|
| TLS 1.3 | Enable with priority | Default choice for modern clients and services |
| TLS 1.2 | Keep only when compatibility is needed | Restrict cipher suites and secure parameters |
| TLS 1.1 | Disable | Deprecated version |
| TLS 1.0 | Disable | Deprecated version |
| SSL 3.0 and older | Disable | Not for modern secure connections |

This is a directional profile. Organizations must determine minimum versions based on security requirements, industry standards, and actual system compatibility.

## 3. Distinguishing Cipher Suites, Key Exchange, and Signature Algorithms

These terms are often lumped together as "TLS algorithms," but they serve different parts of the connection.

### Cipher Suite

A cipher suite describes the set of algorithms used to protect data in a TLS session and, depending on the version, may also contain authentication or key exchange information.

In TLS 1.2, the cipher suite name typically indicates the key exchange method, authentication method, encryption algorithm, and hash function. For example, an ECDHE suite combined with RSA and AES-GCM indicates the main components used to establish and protect the session.

In TLS 1.3, the cipher suite name specifies only the AEAD algorithm and the hash function used in key derivation. The key exchange method and authentication signature algorithm are negotiated separately. Therefore, one cannot read a TLS 1.3 cipher suite name and conclude whether the connection uses an RSA or ECDSA certificate.

### Key Agreement

Key agreement produces a shared secret to derive session keys. Ephemeral key exchange mechanisms like ECDHE and DHE support forward secrecy when used properly: later compromise of a long-term key does not automatically expose past session keys established using ephemeral secrets.

Static RSA key exchange should not be used in new configurations. This mechanism does not provide forward secrecy in the way modern ephemeral key agreement does.

### Signature Algorithm

Signature algorithms are used to verify authentication proofs during the handshake and to check certificate signatures. Choices may include RSA-PSS, ECDSA, and EdDSA when properly supported by the protocol, certificate, and both sides.

The signature algorithm in the TLS handshake and the algorithm used by the CA to sign the certificate are two related but distinct matters. A certificate may be signed by a CA using one algorithm, while the server uses the subject's private key to sign handshake data with a negotiated algorithm.

### Comparison Table

| Component | Responsibility | Examples |
|---|---|---|
| TLS version | Defines protocol rule set | TLS 1.2, TLS 1.3 |
| Key agreement | Establishes shared secret | ECDHE, DHE |
| Cipher suite | Protects session data and associated hash function | AES-GCM, ChaCha20-Poly1305 with appropriate hash |
| Signature algorithm | Verifies signatures in handshake or certificates | RSA-PSS, ECDSA, EdDSA |
| Hash algorithm | Generates digest for signatures or key derivation | SHA-256, SHA-384 |

## 4. Encryption Algorithm Policy

### Prioritize AEAD

AEAD (Authenticated Encryption with Associated Data) combines confidentiality and integrity/authenticity checks for protected data. TLS 1.3 uses only AEAD cipher suites. For TLS 1.2, configurations should be restricted to supported and properly evaluated AEAD suites.

Common choices include:

- AES-GCM with appropriate key sizes.
- ChaCha20-Poly1305, useful in environments where hardware support for AES is unfavorable.

Algorithms should not be chosen solely based on speed measured on a single device. Support across parties, cryptographic implementation, key configuration, nonce management, and security evaluation results must be considered.

### Retire Deprecated Algorithms and Modes

Modern policies should eliminate weak or unsuitable options, such as:

- RC4.
- DES and 3DES.
- Export suites or weak key sizes.
- NULL cipher suites that do not encrypt data.
- Anonymous cipher suites that do not authenticate the peer.
- Legacy CBC modes when no clearly evaluated compatibility reason exists.
- MD5 and SHA-1 hash functions for new signatures.

Not every older-named algorithm is banned from every context identically; recommendations should be applied according to specific purpose and protocol profile. However, the options above should not appear in default lists for modern connections.

### Key Exchange Groups and Parameters

For TLS 1.2, if retained, ECDHE or DHE with securely evaluated groups and parameters should be preferred. In TLS 1.3, key exchange groups are negotiated separately. Systems need to restrict them to widely supported groups that meet the organization's cryptographic policy.

Weak parameters should not be manually chosen, nor should ephemeral secrets be reused outside protocol design. Strong random key generation, private secret protection, and evaluated cryptographic libraries are critical conditions.

## 5. Certificate Key and Signature Policy

Server or client certificates need a public key suitable for their intended usage. When choosing a key type, security level, performance, compatibility, and verifier requirements must be weighed.

### RSA

RSA is widely supported across many systems. When using RSA, key size and signature algorithms must comply with current standards. In TLS 1.3, handshake signatures use RSA-PSS for RSA keys; this should not be confused with whether the CA signed the certificate using RSA-PSS or RSA PKCS#1.

### ECDSA and EdDSA

ECDSA can provide signatures with more compact keys and signatures than RSA at equivalent security levels using appropriate parameters. EdDSA is a modern signature family, though support depends on protocol version, libraries, and peer environments.

A key type should not be chosen merely because it is newer. It is necessary to verify that target clients can check the certificate, process the signature algorithm, and complete the handshake with that key type.

### CA Signature and Subject Signature

Distinguish between:

- CA signature on the certificate: protects the integrity of the certificate content and binds the certificate to the issuing CA.
- Subject signature in the TLS handshake: proves the connected party controls the private key corresponding to the certificate, per the negotiated protocol and algorithm.

A certificate may be signed by a trusted CA while the party presenting the certificate does not control the private key. Thus, verifying the certificate signature does not replace handshake authentication.

## 6. Server Authentication Configuration

In the common TLS model, the client verifies the server to ensure it is connecting to the right service.

### The Certificate Must Represent the Service Identity

The client needs to verify the server name or service identity based on Subject Alternative Name (SAN) per applicable name-matching rules. Common Name should not be relied upon as a general substitute for SAN.

Key conditions include:

- The service name requested by the client must match an appropriate SAN.
- The certificate falls within Not Before and Not After.
- The certificate chain leads to an accepted trust anchor.
- Intended usage matches, typically including EKU serverAuth when EKU is specified.
- Key Usage and key type permit required signing operations.
- Revocation status is checked per policy.
- CA constraints, Name Constraints, and critical extensions are enforced.

### SNI Does Not Replace Name Verification

Server Name Indication (SNI) allows the client to tell the server which service name it wants to access during the handshake. This helps the server choose the appropriate certificate when hosting multiple names on the same address.

SNI is solely routing/configuration-selection metadata on the server side. The client must still independently verify that the received certificate represents the name it requested. The server returning a certificate matching SNI must not be treated as proof of valid identity.

### Do Not Bypass Certificate Errors

If a certificate has the wrong name, is expired, has an untrusted chain, or has an invalid signature, the client must not proceed with the connection as though authentication succeeded. Mechanisms that bypass errors "to make it work" defeat server authentication and can open the door to man-in-the-middle attacks.

## 7. Client Authentication Configuration and Mutual TLS

In some systems, the server also needs to verify the client's identity. This mechanism is commonly called mutual TLS (mTLS).

### When Is mTLS Needed?

mTLS is appropriate when both endpoints are services, devices, or organizations that need to mutually identify each other using certificates. Examples:

- An internal service calling another service's API.
- Managed devices connecting to a service gateway.
- Enterprise partners connecting over a controlled channel.
- Automated jobs needing authentication without relying on interactive passwords.

Not every end-user connection needs mTLS. It is necessary to determine which identities must be proved and how client certificates are issued, protected, and revoked.

### Client Certificate Verification Conditions

A server authenticating a client must:

1. Request a certificate when policy requires certificate-based authentication.
2. Build and verify the chain to a CA or trust set designated for clients.
3. Check validity period, revocation status, and signatures.
4. Check EKU clientAuth when EKU is specified.
5. Check Key Usage and key type for authentication purpose.
6. Map the certificate identity to a managed identity or profile.
7. Apply separate authorization for the actions and resources requested by the client.

An overly broad shared set of trusted CAs should not be used for all client types if the system can scope them by partner, environment, or purpose.

### Required vs. Optional Requests

A server can be configured to require a client certificate mandatorily or allow the client to omit presenting a certificate in certain cases. The two modes have different implications:

- **Required:** the connection is not authenticated if the client fails to provide a valid certificate as requested.
- **Optional:** the server may continue the handshake when the client does not send a certificate; the application must distinguish connections authenticated with a certificate from connections lacking a verified client identity.

If an application treats a connection without a certificate as authenticated, an optional configuration can create an authorization vulnerability. TLS authentication state must be explicitly bound to application-layer access decisions.

## 8. TLS Authentication and Application Authorization

TLS authenticates one or both endpoints as configured, but it does not by itself decide what a user or service is allowed to do inside the application.

For example, a client with a valid certificate is allowed to establish mTLS to an API gateway. That does not mean the client is permitted to read every record or call every administrative function. The application still needs to map the authenticated identity to specific permissions.

Authorization policies may be based on:

- Client identity or group.
- Role and scope of responsibility.
- Requested resource and action.
- Environment, device posture, and risk level.
- Session duration or purpose.

A Subject name or an arbitrary string in a certificate should not be used directly as access permission. Identity needs to be verified, mapped according to clear rules, and lifecycle-managed.

## 9. Session Resumption and 0-RTT

TLS supports session resumption to reduce handshake overhead when both sides have established a prior connection. Session resumption may use a session ticket or a pre-shared key (PSK) established from a previous session.

### Impact on Authentication

When resuming a session, some steps of a full handshake may be skipped, including re-sending the certificate and repeating full certificate validation. Therefore, the system needs to understand which identity and policy the resumed session is bound to, how long tickets live, and when full re-authentication must be required again.

When a certificate is revoked, an account disabled, or permissions change, simply revoking the certificate does not necessarily terminate all previously established sessions. Mechanisms are needed to cap session ticket lifetimes, revoke or rotate ticket keys per deployment capabilities, and block sessions at the application layer when needed.

### 0-RTT in TLS 1.3

TLS 1.3 may allow early data (0-RTT) to be sent during session resumption before the new handshake completes. 0-RTT data carries replay risk: an attacker can cause an early request to be sent again under certain conditions.

Side-effecting operations or sensitive transactions should not be allowed over 0-RTT unless the application has adequate anti-replay protections. Organizations may disable 0-RTT or permit only safe, controlled idempotent requests. Capabilities and policies of both sides need separate evaluation.

## 10. Layered Secure TLS Configuration

A policy can be organized into the following layers:

| Layer | Configuration to define | Goal |
|---|---|---|
| Version | Prioritize TLS 1.3, retain TLS 1.2 only when needed | Eliminate deprecated protocols |
| Cipher suite | Permit only approved AEAD and cipher suites | Protect data confidentiality and integrity |
| Key exchange | Prefer ephemeral mechanisms and secure groups | Support forward secrecy |
| Signatures | Restrict algorithms and parameters per current standards | Authenticate handshakes and certificates |
| Certificates | Appropriate SAN, EKU, Key Usage, validity, and chain | Bind key to exact identity and purpose |
| Trust | Scope trust store and CAs | Avoid accepting unnecessary CAs |
| Revocation | Define OCSP, stapling, CRL, or other policies | Detect certificates no longer trusted |
| Client authentication | Determine whether mTLS and dedicated client CAs are needed | Authenticate the connecting entity |
| Session | Limit resumption, tickets, and 0-RTT | Control authentication lifecycle |
| Operations | Monitoring, testing, and review schedule | Maintain configuration over time |

### Example Reference Policy Profile

A policy profile for a modern service might set the following requirements:

- Enable TLS 1.3; retain TLS 1.2 if supported clients cannot yet upgrade.
- Disallow SSL, TLS 1.0, or TLS 1.1.
- For TLS 1.2, enable only approved AEAD cipher suites and ephemeral key exchange.
- For TLS 1.3, restrict to organization-approved AEAD cipher suites and key exchange groups.
- Accept only certificate signatures and keys meeting current standards.
- Always verify SAN, certificate chain, validity period, intended usage, and revocation status per policy.
- Enable mTLS for service or device connections requiring explicit client identity.
- Never bypass certificate validation errors.
- Limit resumed session lifetimes and evaluate 0-RTT risks.

This is a conceptual profile, not a copy-paste configuration list for every environment. Organizations must consult applicable cryptographic standards and configuration guidelines, then test against real clients and infrastructure.

## 11. Testing Before and After Policy Changes

Changing TLS versions, algorithms, or authentication requirements can impact clients, partners, and dependent services. Before broad rollout, both success and failure conditions must be tested.

### Version and Algorithm Testing

- Confirm new connections negotiate TLS 1.3 when both sides support it.
- Confirm TLS 1.2 is only used when policy permits and the cipher suite is on the approved list.
- Confirm SSL, TLS 1.0, and TLS 1.1 are rejected.
- Confirm weak cipher suites, key exchange groups, and signatures are not negotiated.
- Test behavior when a client only supports disallowed options.
- Check that no fallback configuration inadvertently lowers protection.

### Certificate Authentication Testing

- Certificates with matching names and trusted chains are accepted.
- Certificates with wrong SANs are rejected.
- Expired or not-yet-valid (pre-Not Before) certificates are rejected.
- Certificates with improper usage purpose are rejected.
- Revoked certificates are handled per policy.
- Certificates lacking proof of private key control are not treated as authenticated.
- Clients without certificates are rejected when mTLS is required.
- Clients with certificates from unpermitted CAs are rejected.

### Operational Testing

- Verify certificate renewal and key rotation cause no unplanned outages.
- Verify all TLS termination nodes share the same policy.
- Verify session resumption behavior after certificate or permission changes.
- Verify behavior when tickets expire or are invalidated.
- Verify 0-RTT does not allow replay of sensitive operations.
- Log errors by cause to assist troubleshooting.

## 12. Monitoring and Exception Management

TLS policy needs continuous monitoring. Useful metrics include:

- Connection distribution by TLS version.
- Negotiated cipher suites and key exchange groups.
- Certificate verification errors by cause: wrong name, expired, untrusted chain, revoked, or wrong purpose.
- Successful and failed mTLS connections by client group.
- Count of clients still depending on TLS 1.2 or legacy configurations.
- Status of certificate renewals, CA updates, and key rotations.
- Session resumption rate and 0-RTT usage if enabled.

Compatibility exceptions need an owner, justification, scope, mitigating controls, and an expiration date. There should be no indefinite exceptions, nor should weak algorithms be re-enabled across the entire service to accommodate one un-upgraded client.

When an exception expires, verify that the client has been upgraded or removed from access scope, then remove the exception configuration and re-verify the effective policy.

## 13. Common Mistakes

- **Enabling TLS without restricting versions:** the system may still accept deprecated protocols.
- **Confusing cipher suites with signature algorithms:** TLS 1.3 negotiates these components separately.
- **Keeping weak cipher suites indefinitely for compatibility:** exceptions become defaults and weaken overall security.
- **Choosing modern algorithms while ignoring clients:** unsupported clients may fail to connect; time-bound migration must be managed.
- **Verifying certificate signatures without checking SAN:** connections may reach the wrong identity.
- **Treating SNI as authentication proof:** SNI helps select a certificate; the client must still verify the name.
- **Enabling optional mTLS while treating every connection as authenticated:** connections without a certificate may enter the application if state is not checked.
- **Using an overly broad trusted CA for all clients:** expands the scope of certificates that may be accepted.
- **Forgetting to revoke sessions after an incident:** session tickets or tokens can continue representing the old identity.
- **Allowing 0-RTT for sensitive operations:** can create replay risks.
- **Bypassing certificate errors in production:** defeats peer authentication and creates man-in-the-middle risk.

## 14. Self-Check Exercises

1. A system supports TLS 1.3 but keeps TLS 1.0 enabled for compatibility with an older device. Propose how to evaluate, scope the exception, and plan retirement.
2. Explain why a TLS 1.3 cipher suite name does not indicate whether the certificate uses RSA or ECDSA.
3. A service uses TLS 1.2. List the required conditions to retain this version under a modern policy.
4. A client receives a certificate with a valid CA signature, but the SAN does not match the service name. Should the connection be accepted? Why?
5. An API requires mTLS, but client certificate configuration is set to optional. Analyze the risk if the application layer does not distinguish clients with and without a certificate.
6. A client certificate is revoked, yet a session ticket remains valid. List the mechanisms to consider to prevent the old session from continuing to be used.
7. A service wants to enable 0-RTT to reduce latency. Identify types of operations that may be safer and types requiring anti-replay or that should not be allowed over 0-RTT.
8. Design a post-policy-change test matrix for TLS covering version, cipher suite, server authentication, mTLS, revocation, session resumption, and monitoring.

## Conclusion

A secure TLS policy needs to coordinate protocol versions, cipher suites, key exchange, signature algorithms, certificates, and authentication requirements. TLS 1.3 should be prioritized, TLS 1.2 retained only when compatibility requires it, and deprecated versions and algorithms eliminated. Server authentication must check identity, trust chain, validity, purpose, and certificate status; mTLS should be enabled when the system requires client verification. Session resumption and 0-RTT must also be included in the authentication management model. Testing, monitoring, and expiration dates on exceptions help ensure the policy remains effective as systems evolve.
