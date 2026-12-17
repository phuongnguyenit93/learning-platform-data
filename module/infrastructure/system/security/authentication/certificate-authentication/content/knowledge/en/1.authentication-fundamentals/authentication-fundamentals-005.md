# Comparing Certificates with Passwords, Raw Public Keys, and Tokens

## Objectives

When designing authentication, multiple types of credentials appear together in a system: user passwords, digital certificates, public keys, and access tokens. They can all participate in an authentication workflow, yet they represent different things and have different ways of proving control.

For example, an X.509 certificate can bind a public key to a server or device identity via an issuer's signature. A password relies on a secret that a user knows. A raw public key can verify signatures but does not on its own say who that key belongs to. A token typically carries information about a session or granted access rights. Treating these types as directly interchangeable causes systems to authenticate the wrong identity, grant overly broad permissions, or accept stolen credentials.

This lesson falls within the scope of SECURITY_AUTHENTICATION_CERTIFICATE_AUTHENTICATION: understanding certificate-based authentication and related factors. The content presents general security principles, independent of any programming language or specific deployment platform. After this lesson, you will be able to:

- Explain how digital certificates bind identities to public keys.
- Distinguish certificates, passwords, raw public keys, and tokens.
- Identify the conditions required to prove that the connecting party possesses the corresponding private key.
- Distinguish identity authentication from granting access permissions.
- Choose the right credential type for users, servers, devices, or services.
- Evaluate the lifecycle, revocability, theft risks, and limitations of each type.

## 1. Four Credential Types Solve Different Problems

Before comparing, it is necessary to define what each type represents.

**A password** is a secret known by the user. During login, the user provides the password so the system can check whether the credential matches a stored verifier. A password does not carry on its own any proof confirmed by a trusted third party regarding the user's identity.

**A digital certificate** is a digitally signed data structure, typically in X.509 format. A certificate contains a public key and information binding that key to an identity or usage scope. The Certificate Authority (CA) signature enables the verifying party to verify the certificate content based on a trust chain. A certificate is public data; the secret that must be protected is the corresponding private key.

**A raw public key** is the public half of a cryptographic key pair. It can verify signatures created with the corresponding private key, but the key itself does not contain a CA-attested identity binding. The verifier must know which key is trusted through another mechanism, such as pre-configuration, out-of-band exchange, or key fingerprint pinning.

**A token** is a value representing a session, a subject, or a set of granted permissions. A token can be an opaque random string or a message with claims signed or protected by a Message Authentication Code (MAC). Many access tokens operate under the bearer model: any party holding a valid token can use it within the granted scope.

These concepts can coexist in a single system. A user can log in with a password and MFA, then receive an access token. A service can authenticate a partner server with a certificate in TLS and then use a token to call a specific API. They are not necessarily mutually exclusive choices.

## 2. What Does a Digital Certificate Add to a Public Key?

An asymmetric key pair consists of a private key and a public key. The private key is kept secret; the public key can be shared. A party holding the private key can sign data, while another party uses the corresponding public key to verify the signature.

However, a valid signature only indicates that the data was signed with the private key corresponding to the public key being checked. It does not by itself answer: which server, organization, or device does this public key belong to?

A digital certificate solves the identity-binding part by placing the public key together with identifying information and usage policies into a structure signed by a CA. For X.509 certificates, typically important fields and extensions include:

- **Subject:** the subject described in the certificate. Representation can vary by certificate type and issuance policy.
- **Subject Alternative Name (SAN):** alternative identifiers, typically used to specify DNS names, IP addresses, email addresses, or URI identifiers depending on purpose.
- **Subject Public Key Info:** the algorithm and public key contained in the certificate.
- **Issuer:** the organization or CA issuing the certificate.
- **Validity:** start and end times of validity.
- **Key Usage and Extended Key Usage (EKU):** restrict key usage purposes, such as TLS server authentication or TLS client authentication.
- **Basic Constraints:** indicates whether the certificate can represent a CA and related limits.
- **Issuer's signature:** protects the integrity of signed fields and allows verifying the certificate using the issuer's public key.

A certificate that is valid in terms of signature is not necessarily accepted for every purpose. The verifying party must also check the expected identity, validity period, intended usage, trust policy, and revocation status per system requirements.

### Trust Chain

In PKI, the verifying party typically already has one or more trust anchors, usually trusted root certificates. A server or device certificate may be signed by an intermediate CA; the intermediate certificate in turn is signed by a higher-level CA. The verifier validates the signature chain up to a trust anchor accepted by its policy.

~~~mermaid
flowchart TD
    Root["Trust anchor / Trusted Root CA"]
    Intermediate["Intermediate CA certificate"]
    Leaf["Server or device certificate"]
    Client["Verifying party"]

    Root -->|"signs certificate"| Intermediate
    Intermediate -->|"signs certificate"| Leaf
    Client -->|"builds and verifies chain"| Leaf
    Client -->|"matches against trust anchor"| Root
~~~

The diagram illustrates a simple chain. In practice, there may be multiple intermediate CAs, multiple certificate paths, or custom trust policies. The verifying party must validate the chain against its trust store and policy; merely seeing a certificate signed by some CA is not enough to conclude the certificate is trusted.

### A Certificate Is Not a Private Key

Certificates are typically sent to other parties and can be published. There is no need to keep a certificate secret to protect identity. What must be protected is the corresponding private key.

If an attacker only copies a public certificate, they cannot yet prove control of the private key. If they obtain the private key, they can forge proof of key possession in protocols that accept that certificate until the key is revoked, expires, or is removed from the trust policy.

Therefore, certificate-based authentication has two distinct parts:

1. Validating the certificate and the binding between the public key and an accepted identity.
2. Verifying that the connecting party actually controls the corresponding private key.

Skipping either part creates a flaw in the authentication conclusion.

## 3. Comparing Certificates, Passwords, Raw Public Keys, and Tokens

| Criterion | Password | Digital Certificate | Raw Public Key | Token |
|---|---|---|---|---|
| Represents | A secret the user knows | A public key bound to an identity/scope by a CA | A public key | Session, subject, or granted permissions |
| Typical proof | User supplies the right secret | Challenge signature with private key, plus certificate validation | Challenge signature with private key, plus trusted-key lookup | Presenting a valid token; token may be signed, MACed, or random value |
| Identity binding | Based on account and password management workflow | Can be confirmed by CA per issuance policy | Not built-in; must be configured or verified separately | Depends on issuer and claims or server-side records |
| Trust system | Account database and verification workflow | PKI, trust anchors, certificate chains, and policies | List of trusted keys, fingerprints, or key distribution channel | Issuer, signing/MAC keys, or server-side token store |
| Prominent risks | Phishing, reuse, password guessing, verifier leak | Loss or compromise of private key, misissued identity, faulty chain validation | Binding wrong key to identity, insecure key distribution | Theft and replay of bearer tokens, overly broad token scopes |
| Lifecycle | Create, reset, change, lock account | Enroll, issue, renew, revoke, rotate keys | Generate, distribute, pin, rotate, and retire keys | Issue, refresh, expire, revoke, or invalidate per mechanism |
| Suitable for | Interactive login when well protected | Servers, devices, users, or workloads needing PKI-based identity | Narrow trust relationships, out-of-band distributed or pre-pinned keys | Access delegation, sessions, and passing permissions across services |

This table describes common models. A system can add challenge-response, security hardware, MFA, binding tokens to devices, or key management mechanisms to reduce risk.

## 4. Comparing Certificates with Passwords

### Different Proof Mechanisms

With a password, the user typically enters a secret into a login interface. The server checks the password against a stored password verifier, usually the output of a password-specific hashing function with a unique salt and appropriate cost parameters. Plaintext passwords should not be stored.

With a certificate, the connecting party presents the public certificate and proves control of the private key via a cryptographic operation defined by the protocol. In TLS, this proof is bound to the handshake session so the other side can verify the proof belongs to the current session, reducing the risk of replaying an old signature in another session.

A public certificate is not something a user types in like a password. Authentication relies on the private key kept in a device, key store, or security hardware.

### Strengths and Limitations

**Passwords** are easy to deploy for general users and can be changed when compromise is suspected. However, users can be tricked into entering passwords on spoofed pages, reuse passwords across multiple services, or choose weak passwords. If the server stores verifiers insecurely, attackers can attempt offline cracking after stealing the database.

**Certificates** can support automated machine authentication and reduce sending shared secrets on every login. Private keys can be stored in hardware or protected enclaves to make extraction difficult. However, certificates do not by themselves guarantee the user is a real person, do not prevent device hijacking, and do not eliminate the need for identity management, issuance, renewal, revocation, and private key protection.

Certificates also do not inherently prevent phishing in every workflow. Server certificate validation in TLS helps clients verify the right server by name and trust chain, yet a weak client-certificate issuance process or a compromised device can still lead to wrong authentication.

### When to Use Each Type?

Passwords fit when users need interactive login and the system can enforce password policies, store verifiers properly, rate-limit brute-force attempts, provide phishing resistance at the interface layer, and add MFA.

Certificates fit when authenticating servers, devices, managed users, or workloads in an environment with PKI and key lifecycle management capabilities. Certificate-based authentication is especially useful for machine-to-machine connections, where manual password entry is unsuitable.

The two types can work together. For example, a user logs in with a password plus a second factor, and the system then issues a token for the session; or a device uses a certificate to prove device identity before allowing the user to log in.

## 5. Comparing Certificates with Raw Public Keys

### A Public Key Verifies Signatures, Not Identity by Itself

Suppose a client receives a public key K. The client can use K to verify a signature. If the signature is valid, the client knows the signer controls the corresponding private key. But if the client has no mechanism binding K to an identity, it does not know which service the signer is.

This is the main difference between a raw public key and a certificate:

- A public key provides the cryptographic material for verification.
- A certificate adds an identity binding and attributes signed and confirmed by an issuer.
- Both require the verifying party to have a basis for trusting the public key.

A public key can be trusted through a secure distribution channel, pre-configuration, out-of-band verified fingerprint, or a key-pinning mechanism. For example, an internal system can pre-install device key fingerprints during device provisioning. Within a narrow, controlled scope, this approach can be simpler than operating a full PKI.

### Trade-offs Between PKI and Key Pinning

| Aspect | Certificates and PKI | Pre-Pinned Public Keys |
|---|---|---|
| Identity binding | CA issues per policy and verifies identity | System directly maps fingerprint/key to entity |
| Scalability | Can manage many identities via CA and issuance workflows | Must distribute and update keys across relevant parties |
| Trust basis | Based on trust anchors, certificate chains, and policies | Based on security of initial key distribution channel |
| Renewal | Can issue new certificates while maintaining trust chain | Requires key replacement plan and updating every pinned location |
| Revocation | Can use CRL, OCSP, short lifetimes, and CA policies | Usually requires a blocklist of removed keys or config updates |
| Operational risk | Misconfigured CA, trust store, or certificate validation | Loss of connectivity on unsynchronized key rotation; pinning wrong key |

Key pinning is not a way to skip identity verification. It shifts the responsibility of identity binding to another process: who installs the key, how fingerprints are verified, and how keys are updated when replacing devices or when a key is compromised.

### Avoid Trusting a Key Solely Because It Came from the Current Connection

If a client receives a public key for the first time over an unauthenticated connection and automatically trusts it, a man-in-the-middle attacker can supply their own key. Thereafter, the client will trust the wrong key in subsequent connections. Trust-on-first-use can be useful in certain environments, but requires warnings when keys change and out-of-band change-verification procedures. It is not equivalent to CA-verified identity authentication.

## 6. Comparing Certificates with Tokens

Certificates and tokens are typically used in different phases of a system.

Certificates typically help answer: "Does the connecting party control the private key bound to this trusted identity?"

Tokens typically help answer: "Does this request carry authentication info or access rights accepted by the issuer?"

### Bearer Tokens

A valid bearer token can typically be used by any party that possesses it. If a token is copied from logs, memory, URLs, browsers, or a compromised machine, an attacker can replay the token while it remains valid and within the scope the token permits.

Therefore, bearer tokens must be protected as secrets. Do not log tokens or place them in URLs or error messages; transmit over secure channels; limit lifetime, audience, and scope; and have mechanisms to revoke or mitigate impact if a token is leaked.

### A Signed Token Does Not Mean an Encrypted Token

A signed JWT can protect the integrity of the header and payload: the recipient detects tampering if the signature is no longer valid. Signing does not make the payload confidential. In standard compact JWS, the header and payload are Base64url-encoded for representation; anyone holding the token can still decode the payload and read the claims.

If data inside a token is sensitive, do not put it in the payload merely because the token is signed. Encryption is a different property from signing. Moreover, a signed token does not by itself prove the presenter controls the private key of the subject named in the claims; with bearer tokens, right of use comes primarily from possessing the token string.

### Binding Tokens to Keys or Certificates

The replay risk of bearer tokens can be reduced by binding a token to a key that the client must prove it controls. Some mechanisms use client certificates or per-request proof of possession. In that case, an attacker who steals only the token will struggle to use it without the corresponding key.

Distinguish between:

- **Bearer token:** right of use is based on possessing the token.
- **Proof-of-possession token:** the caller must prove control of the key bound to the token.
- **Certificate-bound token:** the token is bound to a client certificate per policy; the caller must use the corresponding private key in an authenticated connection.

Binding mechanisms increase implementation and operational complexity. They require checking the right key, right audience, right request, and replay protection per specification. Merely adding a fingerprint field to a token without enforcing proof of key possession does not create proof-of-possession.

### Authentication and Authorization

Certificates typically help authenticate an identity or device. Tokens typically carry access permissions granted to a subject and a resource. These are two related but distinct goals.

For example, a service may:

1. Authenticate a partner workload using a client certificate in a mutual TLS (mTLS) connection.
2. Map the authenticated workload identity to a policy.
3. Issue or accept an access token with restricted audience and scope.
4. Validate the token on each API request to decide access permissions.

A valid certificate does not mean the subject is allowed to call every API. A valid token also does not mean the identity in the token is accepted by every system. The recipient needs to check issuer, audience, expiration, signature or token status, scope, and authorization policy.

## 7. Certificates in TLS Authentication

TLS is a common example showing how certificates and proof of key possession work together.

In TLS server authentication, the client receives the server certificate and checks:

- The certificate chain leads to a trust anchor trusted by the client.
- The current time falls within the validity period.
- The hostname the client intends to access matches an appropriate identifier in SAN.
- Key Usage, EKU, and algorithm policy fit server authentication purpose.
- Revocation status per the client's policy and checking capability.
- Cryptographic proof in the handshake demonstrating the server controls the corresponding private key.

TLS 1.3 uses the CertificateVerify message to prove private key control via a signature over handshake data. Tying the signature to the handshake session helps prevent reusing an independent signature from another session as proof for the current session.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: ClientHello
    S->>C: ServerHello and session parameters
    S->>C: Certificate and certificate chain
    S->>C: CertificateVerify
    S->>C: Finished
    Note over C: Verify chain, hostname, validity, policy, and signature
    C->>S: Finished
    Note over C,S: TLS channel established if required checks succeed
~~~

The diagram shows only the main steps related to certificate authentication in TLS 1.3; messages and details may vary by TLS version, handshake mode, and PSK usage.

### Server Authentication and Client Authentication

In standard TLS, the server presents a certificate for the client to verify the server. That does not by itself authenticate the user or device on the client side.

In mutual TLS (mTLS), the server requires the client to present a certificate and prove control of the corresponding private key. The server must check trust chain, identity, intended usage, status, and authorization policy for the client. mTLS authenticates the client at the connection layer; it does not automatically decide every business action the client is permitted to perform.

### A Valid Certificate Does Not Mean the Connection Is Always Secure

Even when a certificate is validated properly, a system can still face risks if:

- The client ignores hostname errors or skips chain validation.
- The trust store contains an inappropriate or overly broad CA.
- The certificate was issued for the wrong identity or has an improperly scoped SAN.
- The private key is copied or used by malware.
- The application grants overly broad permissions based solely on a valid certificate.
- Revocation is not checked per policy, or clients continue accepting invalidated certificates.

Certificate authentication is one component of connection security. Systems also need proper TLS configuration, permission controls, endpoint protection, event logging, and incident response procedures.

## 8. Certificate Lifecycle and Key Management

A certificate is only secure when its entire lifecycle is managed. The lifecycle typically consists of these stages:

1. **Identity enrollment:** determine the subject, intended usage, responsible owner, and identity verification evidence.
2. **Key pair generation:** generate keys using appropriate algorithms and protection levels. When possible, generate the private key directly inside the device or security hardware to prevent key export.
3. **Certificate request:** submit a Certificate Signing Request (CSR) or equivalent enrollment workflow to the CA.
4. **Verification and issuance:** the CA checks identity, request authority, purpose, and policy before signing the certificate.
5. **Installation and usage:** deploy the certificate and private key on the right endpoint; restrict read and usage permissions for the key.
6. **Monitoring and renewal:** track validity windows, alert before expiration, and replace certificates on schedule.
7. **Revocation or decommissioning:** act when a key is compromised, device is lost, identity changes, certificate is misissued, or it is no longer needed.
8. **Key rotation:** generate a new key pair and transition trust in a controlled manner, then retire old keys per policy.

### Validity Period and Revocation

X.509 certificates have start and end times of validity. Checking the validity period is necessary, but insufficient to know whether the certificate is still accepted. A certificate can be revoked before its expiration date.

Two common mechanisms:

- **CRL (Certificate Revocation List):** a list of revoked certificates published by the CA. Clients download and check the list per policy.
- **OCSP (Online Certificate Status Protocol):** clients query a certificate status service for the reported status.

Revocation checking capability depends on the system, policy, connectivity, and handling when status cannot be queried. Some systems use short-lived certificates to reduce the risk window. It should not be assumed that every client checks revocation the same way or that a revoked certificate will be rejected everywhere immediately.

### Protecting the Private Key

The private key is the most sensitive asset in certificate-based authentication. Common protective measures include:

- Restricting access by service accounts and administrative roles.
- Encrypting key material at rest, managing encryption keys separately.
- Preferring OS key stores, TPM, HSM, or security hardware when appropriate.
- Restricting private key export and avoiding unnecessary copying across multiple machines.
- Monitoring key usage and detecting anomalous behavior.
- Having key replacement and revocation procedures when compromise is suspected.
- Protecting backups and recovery procedures at a level equivalent to active keys.

Using an HSM or TPM can reduce the ability to extract keys, but does not by itself stop an authorized process from misusing the key. It must be combined with access controls, administrator authentication, monitoring, and operational policies.

## 9. Choosing Credential Types by Scenario

| Scenario | Typically Appropriate Choice | Reasons and Conditions |
|---|---|---|
| User logging into a general application | Password combined with MFA or appropriate phishing-resistant method | Easy to use; requires verifier protection, brute-force resistance, and account management |
| Browser verifying a website server | TLS server certificate | Binds hostname to public key via trust chain |
| Enterprise device authenticating to a management portal | Enrolled client certificate or device key | Can be issued, renewed, and revoked by device identity |
| Internal service calling another service | mTLS, tokens, or a combination of both | Certificates authenticate workloads; tokens scope API permissions |
| Two small systems with pre-installed keys | Pre-pinned public keys | Can avoid operating a full PKI if key distribution and rotation are controlled |
| Application needing short-lived API access | Access token scoped by audience, scope, and lifetime | Decouples initial authentication from per-resource authorization decisions |
| Device or account at risk of compromise | Protected certificates/keys, key-bound tokens, and revocation mechanisms | Reduces reuse of stolen secrets; still requires endpoint controls |

No single credential type is best for all situations. The decision depends on the identity to authenticate, assurance level, number of devices, frequency of change, lifecycle management capability, user experience, and consequences if the credential is compromised.

## 10. Misconceptions to Avoid

**"Having a certificate proves identity."** A certificate is accepted only after the verifying party validates the trust chain, name or identifier, validity period, purpose, and policy. The connecting party must also prove control of the corresponding private key.

**"A certificate is a secret."** Certificates are usually public data. The private key is the secret that must be protected.

**"If a public key verifies a signature, the signer is known."** A valid signature only links to the public key. Identity must be verified through a certificate or another trusted mechanism.

**"A signed token is a confidential token."** A signature protects integrity and origin under a trusted key; it does not encrypt the token content.

**"Untrusted tokens only need expiration checks."** Recipients must also check signature or verification mechanism, issuer, audience, scope, token type, and applicable policy. Never use a token valid for one audience at another service.

**"Fail-fast guarantees thread safety."** ConcurrentModificationException only helps detect certain improper modifications. It does not replace locks or synchronization mechanisms.

**"Certificate revocation takes effect immediately everywhere."** Clients may have different policies and query capabilities; CRL, OCSP, caching, and certificate lifetimes affect when changes take effect.

**"mTLS automatically grants permission to every API."** mTLS authenticates the connecting party. Permission to perform each action still requires authorization policies.

## 11. Analysis Exercise

An organization has three needs:

- Employees logging into an internal portal.
- An application server calling an internal data service.
- A specialized device connecting periodically to a management system.

Propose an authentication approach for each need and explain:

1. Which identity needs to be verified: user, server, workload, or device?
2. Should a password, certificate, pre-pinned public key, or token be used?
3. Which trust anchor, key list, account, or issuer does the verifying party rely on?
4. What evidence shows that the connecting party truly controls the credential?
5. If the private key, password, or token is compromised, how are permissions restricted and revoked?
6. If a certificate expires or the status checking service is unreachable, how should the system handle it?
7. Do issued tokens have audience, scope, and lifetimes appropriate for the resources accessed?

Next, evaluate a design that uses both client certificates and access tokens simultaneously. Identify which identity the certificate authenticates, which permissions the token grants, and where each condition is checked.

## 12. Authentication Design Review Checklist

Before putting an authentication mechanism into operation, check:

- [ ] The identity to be authenticated is clearly defined and has a corresponding provisioning process.
- [ ] The verifying party has trust anchors or key lists distributed over a trusted channel.
- [ ] Certificates are verified for chain, expected identifier, validity period, and intended usage.
- [ ] The protocol proves control of the private key, not just receiving a public certificate.
- [ ] Private keys are protected, restricted in usage permissions, and have a key rotation plan.
- [ ] Policies for revoking or decommissioning credentials have been defined.
- [ ] Tokens are verified for issuer, audience, expiration, signature/status, and scope.
- [ ] Bearer tokens are protected from leakage and replay; if needed, key-binding mechanisms are used.
- [ ] Authentication and authorization are separated in the design.
- [ ] Expiration, device loss, key compromise, CA failure, and unavailable status services are handled.
- [ ] Logs capture necessary events without exposing passwords, private keys, or tokens.

Digital certificates, passwords, raw public keys, and tokens are components with distinct roles in an authentication system. Certificates add a CA-confirmed binding between an identity and a public key; private keys provide proof of control; passwords prove the user knows a secret; tokens represent sessions or granted permissions. A good design clearly defines what must be proven, the source of trust, the scope of permissions, and the lifecycle of each credential.
