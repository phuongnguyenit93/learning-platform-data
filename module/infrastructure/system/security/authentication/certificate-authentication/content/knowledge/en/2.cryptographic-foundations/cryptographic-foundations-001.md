# Asymmetric Key Pairs and the Binding Between Keys and Identity

Certificate-based authentication relies on public-key cryptography to prove that a public key belongs to the identity stated in the certificate. The foundation of this mechanism is a mathematically related pair of keys: the private key is kept secret, while the public key can be distributed to others. However, a key pair alone is not enough to identify a real-world entity or a system on a network. A trustworthy mechanism is needed to bind a public key to an identity, along with a certificate verification process and proof that the communicating party actually controls the corresponding private key.

This lesson presents cryptographic and security concepts at a general level. The principles apply to systems, devices, services, and organizations, independent of any specific programming language.

## 1. Asymmetric cryptography and key pairs

Asymmetric cryptography, also known as public-key cryptography, uses two keys that are mathematically related but serve different roles:

- **Private key:** must be protected and used only by the authorized subject. This key is used to create digital signatures or participate in cryptographic operations according to the algorithm's design.
- **Public key:** can be shared. Other parties use this key to verify signatures, encrypt data in mechanisms that support it, or participate in session key establishment depending on the algorithm.

The two keys are generated as a pair by a key generation algorithm. The public key is derived from the same key material or mathematical relationship as the private key. With properly designed algorithms and sufficiently strong parameters, knowing the public key does not allow computing the private key in reverse within current computational feasibility limits.

Not all asymmetric algorithms use a key pair in the same way. Some algorithms support digital signatures; some support key exchange or key agreement; some public-key encryption mechanisms have their own specific usage. Therefore, one should not assume that a private key always "decrypts" everything that a public key "encrypts." Specific roles depend on the algorithm and protocol.

### 1.1. Key pairs used for digital signatures

In a digital signature scheme, the subject uses the private key to create a signature for a message or data. The recipient uses the corresponding public key to verify the signature. If verification succeeds, the recipient has cryptographic evidence that the signature was created by a party controlling the corresponding private key and that the signed data has not been modified after signing, under the assumptions of the algorithm.

General workflow:

1. The sender prepares the data to be signed.
2. The signature mechanism computes a representation of the data and generates a signature using the private key.
3. The recipient obtains the data, the signature, and the corresponding public key.
4. The recipient runs signature verification using the public key.
5. A valid signature indicates that the data matches a signature created with the corresponding private key.

A digital signature does not by itself prove the real name of the signer. It binds data to a key. To interpret that key as belonging to a specific individual, organization, or service, the relationship between the public key and the identity must be verified.

### 1.2. Key pairs used in key establishment and encryption

Some public-key mechanisms help parties establish a shared secret or protect a session key. In many modern protocols, bulk data is encrypted using symmetric-key algorithms because their performance is more suitable; asymmetric mechanisms are used for authentication or session key establishment. The session key then protects data during the communication session.

Therefore, it is necessary to distinguish the following goals:

| Goal | Meaning |
| --- | --- |
| Confidentiality | Unauthorized parties cannot read the contents of the data. |
| Integrity | Unauthorized modification of data can be detected. |
| Authentication | Verifies the communicating party or data origin according to a trust mechanism. |
| Non-repudiation | Provides signature evidence within an appropriate process and legal/operational context; does not rely on the algorithm alone. |

Digital signatures primarily support origin authentication and integrity. Encryption primarily supports confidentiality. A protocol may combine multiple mechanisms to achieve multiple goals simultaneously.

## 2. Why a public key alone is not enough to establish identity

Suppose a service sends you a public key and claims that the key belongs to `portal.example.org`. You can use the key to verify signatures or establish a secure channel. But how do you know the key truly belongs to the stated service, rather than to an impersonator?

A public key by itself contains no trustworthy proof of the subject's name. An attacker can generate their own key pair and send that public key accompanied by a claim to another service's identity. If the recipient trusts the claim without verifying it, the connection can be redirected to the attacker.

For this reason, certificate-based authentication requires a verified binding between:

- a specific public key;
- the certified identity or subject name;
- an issuing authority under a trust policy;
- the validity period and scope of use of the certificate.

This binding is represented by a digital certificate and the issuer's signature. The verifier does not merely read the public key; it also checks whether the certificate was issued by an appropriate trust chain and whether it is still valid for the intended purpose.

## 3. How does a digital certificate bind a key to an identity?

A digital certificate is an electronic data structure digitally signed by an issuer. In a Public Key Infrastructure (PKI), certificates typically follow the X.509 format and contain information such as:

| Component | Role |
| --- | --- |
| Subject | The certified identity or entity, depending on certificate type and issuance policy. |
| Subject Public Key Info | The algorithm and the subject's public key. |
| Issuer | The name of the entity that issued the certificate. |
| Serial Number | The certificate identifier within the issuer's scope. |
| Validity | The time interval during which the certificate is valid, defined by start and end times. |
| Extensions | Constraints and usage purposes, such as Subject Alternative Name, Key Usage, Extended Key Usage, and Basic Constraints. |
| Signature | The issuer's digital signature over the protected portion of the certificate data. |

The issuer, typically a Certificate Authority (CA), verifies the subject's information according to its procedures and policies before signing the certificate. The CA's signature protects the certificate contents against undetected modification and allows verifiers to check that the certificate was signed by the corresponding CA's key.

A certificate normally contains the public key, not the private key. The private key must be kept at the subject or within a key-protection device/service. If a certificate becomes public, that does not mean the private key is compromised.

### 3.1. What can an identity in a certificate be?

The certified identity depends on the intended use:

- For server certificates, the DNS name of the service is typically represented in the Subject Alternative Name (SAN). The connecting party checks whether the name it intends to reach matches a certified name.
- For user certificates, the certificate may contain a personal identifier, email address, or identifier code according to the issuing organization's policy.
- For device or internal service certificates, the identifier may be a device name, asset tag, workload identity, or a name within a private administrative domain.
- For organization certificates, organizational information is verified according to the level and procedures applied by the CA.

Not all fields in the Subject are verified with the same level of assurance. It is necessary to understand the certificate policy and the type of validation the CA performs. A certificate attests to an identity binding under a published policy, not an unconditional guarantee of every attribute of the subject.

## 4. The trust chain and the role of the CA

A certificate is typically verified through a certificate chain. A subject's certificate may be signed by an intermediate CA; the intermediate CA is in turn signed by a higher-level CA. The chain usually terminates at a root certificate that is configured or trusted by the verifier through an administrative mechanism.

Example of a chain:

```text
Service certificate
        |
        v  signed by
Intermediate CA
        |
        v  signed by
Trusted Root CA
        |
        v
Verifier's trust store
```

A root certificate is typically a self-signed certificate. What makes it a trust anchor is not merely the self-signature, but the fact that the verifier has accepted the root public key via configuration, the operating system, the device, the organization, or a trusted distribution process.

When verifying a certificate, the system must check whether a certificate path can be constructed to an appropriate trust anchor. Verification typically includes the signature on each certificate in the chain, validity periods, CA constraints, usage purposes, algorithms, and relevant policies. A certificate with a valid signature that cannot be chained to a trust anchor accepted by the verifier is insufficient to authenticate an identity.

A CA is a component within a trust system, not an entity that every system must implicitly trust. Each organization or platform needs to manage its trust store, list of accepted CAs, and verification policies aligned with its risk profile.

## 5. Proving control of the private key

Even when a certificate is valid and binds a public key to an identity, the connecting party still needs proof that the communicating peer controls the corresponding private key. If only a public certificate is sent, someone else could copy that certificate and claim to be the subject.

A common approach is a challenge-response mechanism:

1. The verifier generates a fresh random value (nonce) or challenge data bound to the communication session.
2. The authenticating party uses its private key to sign the challenge data according to the protocol.
3. The verifier uses the public key in the certificate to check the signature.
4. If the signature is valid and the challenge is bound to the correct current session, the verifier has evidence that the peer controls the private key at the time of authentication.

The nonce must be sufficiently random, unpredictable, and never reused in a way that allows replay. Binding the signature to the session context, role, and handshake data helps prevent taking a valid signature from an old session to spoof a new session.

Proof of private key control does not necessarily mean a human directly enters or sees the key. The key may reside in a smart card, secure element, hardware device, key management service, or HSM. What needs to be verified is that the signing operation or corresponding cryptographic operation is performed by a component that has control over the private key.

## 6. Example: authenticating a server's identity

When a user connects to a web service, the browser or application must verify that the other end is the server for the intended domain name. At a high level, TLS with server authentication proceeds as follows:

1. The server sends its certificate and may also send any necessary intermediate CA certificates.
2. The client verifies the signatures and builds a chain to a trusted root CA.
3. The client checks the validity period, the server hostname in the SAN, the usage purpose, the algorithms, and the revocation status according to the applicable policy.
4. During the handshake, the server provides cryptographic proof of control of the private key corresponding to the public key in the certificate.
5. If the required verification steps succeed, the two parties complete establishing the secure channel, and the client can trust that it is communicating with the appropriate server under the configured trust policy.

A valid certificate for `api.example.org` does not automatically authenticate `admin.example.org`. The verifier must check that the actual target name matches the certified name. Similarly, a server certificate does not by itself authorize a user to access an API; it authenticates the server endpoint. User authorization is a separate decision.

## 7. Mutual authentication with certificates

In some systems, the server also requires the client to present a certificate. This mechanism is commonly called mutual TLS (mTLS):

- The client verifies the server certificate to avoid connecting to the wrong service.
- The server verifies the client certificate against allowed CAs, identifiers, and policies.
- The client proves control of the corresponding private key using cryptographic mechanisms during the handshake.
- The server maps the verified identity to an account, device, or workload in its system.

mTLS is useful for service-to-service communication, managed devices, internal APIs, or systems requiring connection-layer authentication. Nevertheless, a valid certificate only answers the question of who the authenticated identity is under policy. The system must still check that identity's permissions for each resource and operation.

## 8. Certificate verification steps to consider

One should not conclude that a certificate is valid simply because the CA signature verifies successfully. A verification process typically needs to evaluate the following conditions:

| Check | Question to answer |
| --- | --- |
| Trust chain | Can a valid chain be built to an accepted trust anchor? |
| Signatures | Is the issuer's signature on each certificate valid? |
| Validity period | Is the current time within the validity interval? Is the system clock accurate? |
| Identity | Does the hostname, user identifier, or device identifier match the authentication target? |
| Key Usage and Extended Key Usage | Is the certificate permitted for the operation being performed? |
| Basic Constraints and CA policies | Is an intermediate certificate authorized to issue other certificates and does it comply with path length constraints? |
| Revocation | Has the certificate been revoked, according to the checking mechanism and policy in effect? |
| Algorithms and key strength | Are the algorithms, key sizes, and parameters still acceptable? |

Common mechanisms for distributing revocation information include Certificate Revocation Lists (CRLs) and the Online Certificate Status Protocol (OCSP). An environment may choose how to handle cases where revocation status cannot be queried, such as rejecting the connection or applying a controlled fallback policy. This decision should be based on the sensitivity of the resource and the risk of accepting a certificate whose status has not been verified.

An expired, revoked, misnamed, or mispurposed certificate, or one with an untrusted chain, can all cause authentication to fail even when the signature on the certificate remains mathematically valid.

## 9. Protecting the private key and managing the key lifecycle

The private key is the most sensitive asset in public-key authentication. If an attacker obtains the private key, they can forge signatures or impersonate the subject within the scope where systems accept that key, until the key/certificate is invalidated or other measures block it.

Important protection principles:

- **Restrict access:** only necessary people, processes, or devices should be permitted to use the key.
- **Secure storage:** use protected key stores, hardware devices, smart cards, or HSMs when risk levels require it; avoid storing private keys in plaintext in unprotected locations.
- **Avoid arbitrary sharing:** each subject or workload should have a key appropriate to its identity and scope of use; sharing a single private key across multiple systems weakens traceability and revocation.
- **Controlled backups:** back up only when necessary, protect backup copies, and restrict who has restore privileges.
- **Key rotation:** generate new keys periodically or when policy requires, update certificates, and retire old keys safely.
- **Incident response:** if private key compromise is suspected, stop using it, revoke the associated certificates, issue new keys/certificates, and assess the scope of impact.

Shorter certificate lifetimes can reduce the window during which a compromised certificate remains accepted, but they also increase the need to automate certificate reissuance and distribution. Organizations must balance risk levels, operational capability, and monitoring capacity.

## 10. Common misconceptions

| Misconception | Correct understanding |
| --- | --- |
| Having a public key tells you the owner's identity. | A public key only identifies a key; a certificate and trust chain bind the key to an identity under policy. |
| Having a certificate proves possession of the private key. | A certificate can be copied; the communicating party must prove control of the private key during the authentication session. |
| A valid CA signature means the certificate is always accepted. | The chain, validity period, name, purpose, revocation, and policies must also be checked. |
| A certificate contains both the public key and the private key. | A certificate normally contains the public key; the private key must be protected separately. |
| Certificate authentication means access is granted. | Authentication determines identity under policy; authorization determines what that identity is allowed to do. |
| Every asymmetric key pair is used for both signing and encryption. | Capabilities depend on the algorithm; the appropriate algorithm and protocol must be used for each goal. |

## 11. Summary of the key-to-identity binding process

Certificate-based authentication can be remembered across four layers:

1. **Key generation:** the subject possesses a key pair suitable for the algorithm and intended purpose.
2. **Certification:** a CA or authorized issuer verifies information according to policy, then signs a certificate containing the public key and certified identity.
3. **Identity verification:** the recipient checks the certificate, trust chain, name or identifier, validity period, intended purpose, and revocation status.
4. **Proof of key control:** the subject performs an operation with the private key during the authentication session to prove control over the corresponding key.

After these four layers, the system has a basis to associate the communication session with an identity verified under its trust policy. The system must still perform appropriate authorization, logging, and monitoring. The key pair provides the cryptographic foundation; the certificate establishes the binding to an identity; verification procedures and key management turn that binding into an authentication mechanism that can be operated securely.
