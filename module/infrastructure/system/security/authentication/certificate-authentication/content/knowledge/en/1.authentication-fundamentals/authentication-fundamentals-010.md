# Relationships Among Certificates, Public Keys, Private Keys, CAs, and Relying Parties

Certificate-based authentication relies on a verifiable relationship among an identity, a cryptographic key pair, and a certificate issuing authority trusted by the verifier. A digital certificate carries a public key along with identifying information and is signed by a CA to confirm that the public key is bound to the identity under a specific policy. The corresponding private key is protected by the subject and used to prove key control. The relying party checks the certificate, trust chain, and proof of key possession before deciding whether the peer's identity is accepted.

These components each have distinct roles. A certificate does not contain a private key; a CA's signature does not by itself prove that the connecting party holds the private key; and a valid certificate does not automatically grant access to resources. Understanding the relationships among these components helps design authentication workflows that are verifiable, operable, and revocable when incidents occur.

## 1. Five Components and the Role of Each

| Component | Role | What That Component Proves or Provides |
|---|---|---|
| Public and private key pair | Provides cryptographic foundation for signing and signature verification, or other appropriate cryptographic mechanisms | A valid signature shows the message was produced by a party controlling the corresponding private key, provided algorithms and workflows are used properly |
| Digital certificate | Binds a public key to a subject's identity or attributes | A CA signed confirming the certificate content per the CA's issuance policy |
| CA (Certificate Authority) | Verifies information per policy and signs issued certificates; can be organized into multiple tiers | CA signature protects certificate integrity and allows the verifier to confirm the certificate was issued by the corresponding CA key |
| Relying party | Receives certificates, builds and checks trust chains, verifies identity, and decides whether to accept | Trust decision based on trust anchor config, policies, intended usage, and validation results |
| Certificate subject | Individual, server, device, service, or organization whose identity is recorded in the certificate | Provides proof of possession or control of the corresponding private key in the authentication session |

Within a single authentication session, one entity can play multiple roles at different points. For example, a server is the certificate subject when clients authenticate the server; the server can also be the relying party when authenticating a client's certificate in mutual authentication.

## 2. Public and Private Keys Form a Cryptographic Relationship

An asymmetric key pair consists of two mathematically related keys:

- **The private key** must be kept secret and used only by the subject or a system authorized to control that key. The private key is typically used to create digital signatures or perform cryptographic operations required by protocol design.
- **The public key** can be distributed to parties needing to verify signatures or perform appropriate cryptographic operations. This key does not need to be kept secret.

When a subject signs a message with the private key, the receiver uses the corresponding public key to verify the signature. If the signature is valid, the receiver has cryptographic evidence that the message was created by whoever or whatever controls the corresponding private key and that the verified content has not been altered since signing. This conclusion depends on algorithm strength, key generation and protection, and proper execution of verification.

Do not confuse digital signatures with encryption. Digital signatures support verifying data integrity and origin. Encryption protects confidentiality; in some mechanisms, data is encrypted with the recipient's public key and only the corresponding private key can decrypt it. Certificate authentication can use signatures to prove key control without needing to encrypt data with the certificate's own key. Many modern protocols also use ephemeral keys for key exchange, while the private key tied to the certificate only signs session proofs.

**The private key is never sent with the certificate.** If another party obtains the subject's private key, they can forge signatures under the identity bound to the certificate until the key is revoked or no longer accepted. Therefore, generating, storing, backing up, restricting usage of, and replacing private keys are core parts of the authentication workflow.

## 3. Digital Certificates Bind Public Keys to Identities

A digital certificate is a digitally signed data structure. In common certificate ecosystems, X.509 certificates typically contain information such as:

- Subject: name or identifier of a person, server, device, or organization.
- Subject Public Key Info: algorithm and public key value.
- Issuer: CA that issued the certificate.
- Serial Number: value identifying the certificate within the issuing CA's scope.
- Validity: start and end times of validity.
- Extensions: key usage, extended key usage, subject alternative names, CA constraints, path length limits, and other policy info.
- Issuer signature: the CA's digital signature over the certificate body.

A certificate is a signed assertion: under the CA's issuance policy, the public key recorded in the certificate is bound to the subject's identity or attributes. A certificate does not prove the subject is always secure, trustworthy in every situation, or authorized to perform every action. The scope of the assertion depends on certificate type, identity verification workflow, CA policy, and issued fields.

For example, a server certificate can bind the domain `portal.example.org` to a public key. The accessing party checks that the certificate was validly issued for the domain being connected to. Finding a certificate with a valid CA signature alone is insufficient if that certificate was issued for a different domain.

## 4. How Does a CA Attest a Certificate?

A CA is an entity with authority to issue certificates according to published policies and verification procedures. A typical issuance workflow consists of these steps:

1. The subject generates a key pair. The private key stays under the subject's control; the public key is prepared for submission in a certificate request.
2. The subject submits a Certificate Signing Request (CSR) or equivalent application containing the public key and identifying information for the CA to review.
3. The CA may verify the signature on the CSR to confirm the sender proves control of the private key corresponding to the public key in the request. This proof does not replace identity verification.
4. The CA verifies identity or identifier control according to certificate type. For instance, for domain certificates, the CA may require proof of domain control; for organization certificates, the process may require verifying legal entity and representative.
5. The CA checks whether the request conforms to issuance policy, intended usage, and CA constraints.
6. If requirements are met, the CA constructs a certificate containing the public key and approved information, then signs the certificate body with the CA's issuing private key.
7. The certificate is delivered to the subject and can be distributed to parties needing to authenticate that subject.

The CA signs the certificate with the CA's private key; the relying party verifies this signature with the CA's corresponding public key. The CA's private key and the subject's private key are two distinct keys serving two distinct roles. The CA does not need to know or hold the subject's private key in the model where the subject generates and manages its own key pair.

The CA signature protects the integrity of the certificate content. If someone alters the subject name, public key, validity period, or extensions after issuance, the signature will no longer be valid when verified. However, a valid signature only shows the certificate was signed by the corresponding issuing key; the relying party must still determine whether that CA key belongs to an accepted trust chain.

## 5. Root CAs, Intermediate CAs, and Trust Chains

In a Public Key Infrastructure (PKI), CAs can be organized hierarchically:

- **Root CA:** sits at the top of the trust chain. Root CA certificates are usually self-signed, yet self-signing does not create trust on its own. Relying parties accept the root CA because its public key has been placed in a trust store or configured as a trust anchor through a controlled channel.
- **Intermediate CA:** signed by a higher-level CA and can issue certificates to subjects or lower-tier CAs. The intermediate tier helps separate issuance authority, limit scope, and reduce the need to use the root key.
- **Issuing CA:** the CA that directly signs the subject's certificate. This role may belong to an intermediate CA in a deployment structure.

A certificate chain typically runs from the subject certificate (leaf/end-entity certificate), through one or more intermediate CA certificates, to a trust anchor configured by the relying party. Each certificate in the chain is signed by the private key of the CA above it; the verifier uses the public key in the higher-level CA certificate to verify the signature.

```text
Subject (server / user / device)
  ├─ holds subject's private key
  └─ presents certificate containing public key
             │ signed by
             ▼
        Issuing CA
             │ CA certificate signed by
             ▼
      Intermediate CA (if any)
             │ CA certificate signed by
             ▼
     Root CA / Trust Anchor
             ▲
             │ pre-configured as trusted
             │
   Relying party builds and validates path
```

A trust path is not merely linking CA names. The relying party must check each certificate's signature, validity period, CA constraints, intended usage, and related policies. An intermediate certificate may carry limits on how many CA tiers it can issue or be permitted to issue only for a specific namespace. If constraints are violated, the path is invalid even if mathematical signatures still verify.

A trust anchor is the starting point of the trust decision. It can be distributed via the OS, device, application, organizational administration, or a protected configuration mechanism. If an attacker can arbitrarily add a root CA to the trust store, they can forge certificates accepted by the device. Therefore, managing the trust anchor store is as critical as verifying certificate signatures.

## 6. What Does a Relying Party Check?

A relying party is the party relying on a certificate to make an authentication decision. This party can be a browser, server, application, device, access gateway, or service. The relying party does not check only whether the certificate has a valid signature; it needs to evaluate the full set of conditions for using the certificate in the specific context.

The verification process typically includes:

1. **Build certificate path:** find a path from the subject certificate through intermediate CAs to an accepted trust anchor.
2. **Verify signatures:** verify the signature on the subject certificate using the issuing CA's public key; continue verifying intermediate CA certificates along the chain.
3. **Check validity period:** the current time must fall within the validity window of the certificate and related certificates. Inaccurate system clocks can cause rejecting valid certificates or accepting expired ones.
4. **Check expected identity:** the identity in the certificate must match the entity the relying party intends to authenticate. For servers, check the hostname being connected to, typically based on Subject Alternative Name (SAN) per protocol rules and current policy.
5. **Check intended usage:** Key Usage and Extended Key Usage (EKU) must permit the role being performed, such as server authentication, client authentication, or digital signing. A certificate valid for one purpose is not inherently valid for another.
6. **Check CA constraints and policies:** verify Basic Constraints, path length, name constraints, certificate policies, and limits applicable to the path.
7. **Check revocation status:** determine whether the certificate was revoked by the CA, using CRL, OCSP, or a status mechanism supported by the system; also evaluate freshness and reachability of status info.
8. **Enforce cryptographic policy:** reject algorithms, key lengths, or parameters deemed weak or no longer permitted in that environment.

The outcome must tie to the specific purpose. A certificate can be structurally and signature-wise valid yet still be rejected for wrong hostname, wrong intended usage, expiration, revocation, or inability to chain to an accepted trust anchor.

## 7. Proving Possession of the Private Key

A certificate contains a public key, so anyone receiving the certificate can read the public key. A peer sending a valid certificate does not prove that the peer controls the corresponding private key. An attacker can copy a public certificate from a legitimate server and resend it to another party.

To authenticate the subject participating in a session, protocols typically require proof of possession. A high-level workflow can proceed as follows:

1. The subject sends the certificate or certificate chain to the relying party.
2. The relying party checks the certificate path, identity, validity period, intended usage, and revocation status per policy.
3. The protocol generates fresh challenge data, a nonce, or session content to be signed to avoid reusing an old signature.
4. The subject generates a signature using the private key corresponding to the public key in the certificate.
5. The relying party verifies the signature using the public key in the certificate. If the signature is valid and bound to the right session, the relying party has evidence that the peer controls the private key at authentication time.

In modern TLS, for instance, the certificate provides identity and public key; the `CertificateVerify` message proves control of the private key by signing handshake data. The receiver verifies this signature using the public key in the certificate. Exact mechanics depend on protocol version, key type, and negotiated cipher suite; the general principle remains verifying proof of key possession in session context, not merely receiving a certificate file.

The challenge must be bound to the current session and fresh. If only signing a static value or replayable message, an attacker can harvest a valid signature and reuse it in another session. Good protocols typically bind the signature to a nonce, handshake transcript, or session data to mitigate replay and message substitution risks.

## 8. Distinguishing Authentication from Authorization

Authentication answers "who is the peer?" or "which identity's key does the peer control?". Authorization answers "what is that peer allowed to do?". A certificate can supply identity, roles, or attributes per policy, yet the application must still enforce separate authorization rules.

For example, a valid client certificate may confirm the identity `service-billing`. That does not automatically permit this service to read every customer's data or alter system configuration. The relying party must map the authenticated identity to appropriate permissions, resource scopes, roles, and business conditions.

Do not treat the presence of a certificate issued by a public CA as proof that the subject is permitted to access an internal system. Trust anchors, certificate types, and accepted policies must be selected for the right trust domain. Successful authentication is only one input to an authorization decision.

## 9. Managing Certificate and Key Lifecycles

The relationship among certificates, keys, and CAs must be maintained across the entire lifecycle, not only at issuance time:

| Stage | Subject's Responsibility | CA and Relying Party's Responsibility |
|---|---|---|
| Key generation | Generate keys with secure random source, choose appropriate parameters, protect private key | CA publishes requirements on algorithms, key lengths, and enrollment process |
| Issuance request | Submit public key and identifying info; prove key control or identifier control as required | CA verifies identity/control and decides issuance per policy |
| Issuance | Receive and inspect issued certificate content | CA signs certificate, retains issuance records, and publishes status info per policy |
| Usage | Protect private key and use only for intended purpose | Relying party validates chain, identity, purpose, validity, and revocation status |
| Renewal or key rotation | Submit new request before expiration; rotate keys if at risk or per policy | CA verifies and issues new certificate; relying party updates trust state |
| Revocation | Report when key is compromised, device is lost, or identity is no longer valid | CA processes revocation and publishes status; relying party checks status per policy |
| Decommissioning | Securely delete or disable private key when no longer needed | CA stops issuing or using related keys; systems update trust stores if needed |

Short-lived certificates help limit the window during which a compromised certificate can be used, yet do not replace revocation and incident response. If a private key is compromised, blast radius must be assessed, the related certificate revoked, a new key pair generated, and a new certificate issued. Simply renewing the old certificate while continuing to use the compromised key will not solve the problem.

CA keys carry high sensitivity because they can be used to sign many certificates. Root CA keys are typically tightly protected and may be kept offline; issuing CA keys may be protected by Hardware Security Modules (HSMs), multi-person authorization, and approval workflows. Losing control of a CA key can compromise all certificates signed by that key.

## 10. Common Mistakes from Misunderstanding Component Relationships

- **Trusting a certificate solely because the signature is valid:** the signature must be verified up to an accepted trust anchor. A self-signed certificate or one signed by an unfamiliar CA does not automatically become trustworthy.
- **Confusing the subject's private key with the CA's private key:** the two keys serve different roles. The CA key signs certificates; the subject key proves control of the identity bound to the certificate.
- **Assuming a certificate proves the sender holds the private key:** certificates can be copied. Protocols must require a signature or proof of key possession bound to the current session.
- **Assuming the CA verifies all behavior of the subject:** CAs verify information per certificate issuance policy; CAs do not guarantee the subject cannot be compromised or will always behave securely.
- **Skipping expected identity checks:** a certificate valid for another domain or device does not authenticate the entity currently being accessed.
- **Checking only the expiration date:** a certificate may have been revoked prior to expiration or may no longer fit the intended usage.
- **Ignoring Key Usage, EKU, and CA constraints:** certificates can be used in the wrong role or paths can exceed the CA's issuing authority.
- **Trusting every CA present in a peer-sent chain:** the peer may send intermediate certificates, yet authority to determine trust anchors belongs to the relying party and its configuration.
- **Failing to protect private keys:** malware, unencrypted backups, overly broad access permissions, or uncontrolled key-export processes can nullify the value of certificate authentication.
- **Treating authentication as authorization:** a valid identity does not equate to permission to perform all operations; separate authorization policy is required.

## 11. Process for Reviewing a Certificate-Based Authentication Design

When evaluating a system that uses certificates, trace the questions along the trust flow:

1. Which subject is being authenticated and which identity must be proven?
2. Who generates the key pair? Where is the private key stored, who can use it, and how is key compromise detected?
3. What identity or control does the CA verify before issuance? Are the certificate policy and certificate scope clear?
4. Where does the relying party obtain trust anchors? Are installing, updating, and removing trusted CAs controlled?
5. Does the relying party build and thoroughly verify certificate chains, validity periods, expected identities, intended usage, and constraints?
6. How does the protocol prove control of the private key? Is the proof bound to the current session and replay-resistant?
7. By which mechanism is revocation status checked? How does the system handle unreachable CRL/OCSP info or unknown status?
8. How is the post-authentication identity mapped to access permissions? Are scope restrictions and necessary event logging in place?
9. When a key or certificate is compromised, expired, or misissued, who is responsible for revoking, replacing, and updating trust stores?

A trustworthy certificate-based authentication design must connect four proofs: identity confirmed by a CA per policy; public key bound to that identity in the certificate; subject proving control of the corresponding private key; and relying party independently verifying the certificate chain and usage conditions before acceptance. When these steps are clearly delineated, certificates become part of a verifiable authentication workflow rather than a file accepted simply because it exists or carries a signature.
