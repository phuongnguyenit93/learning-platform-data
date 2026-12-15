# What Is a Certificate

A **certificate (digital certificate)** is an electronic data structure digitally signed by an issuer to bind an identity or a subject to a specific public key, along with the attributes and usage constraints of that key. In a Public Key Infrastructure (PKI), a certificate enables a recipient to verify that the public key in use has been attested by a trusted issuing organization for the right subject and the right purpose.

Certificates are commonly used in HTTPS/TLS, software and document signing, device authentication, secure email, VPNs, and machine identity systems. A certificate **is not a private key** and does not normally contain a private key. It contains the public key, identifying information, validity period, issuer information, and the issuer's digital signature. The certificate holder must prove control over the corresponding private key when performing an operation that requires the private key.

This lesson belongs to **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, connecting certificates and public keys to the cryptographic key lifecycle: generation, issuance, storage, usage, rotation, revocation, and destruction. Understanding certificates requires grasping asymmetric cryptography, digital signatures, CA/PKI, KMS/HSM, access control, and auditing.

## 1. What Problem Does a Certificate Solve?

In asymmetric cryptography, a key pair consists of:

- **Public key:** can be distributed to other parties. Depending on the algorithm, it is used to verify signatures or participate in establishing/protecting secrets.
- **Private key:** must be kept secret by the subject. It is used to sign, decrypt in certain legacy systems, or perform the cryptographic operation corresponding to the algorithm.

If a server sends a public key to a browser, the browser can use that key according to the protocol. However, just seeing a public key does not tell the browser which server owns that key. An attacker could generate their own key pair and send their own public key, claiming to be the legitimate server.

A certificate solves the problem of binding an identity to a public key. A CA (Certificate Authority) verifies the request according to its policy and signs the certificate. The verifier can verify the CA's signature and build a trust chain to a configured trust anchor.

For example, a TLS certificate can bind the DNS name www.example.com to a public key. During an HTTPS connection, the browser checks the certificate and trust chain, verifies the hostname, validity period, and other conditions. Then, the TLS protocol also requires the server to prove control of the corresponding private key during the handshake.

A certificate therefore helps answer the question: **Which identity is this public key bound to, who attested it, for what time period, and for what purpose is it permitted to be used?**

## 2. A Certificate Is Not a Key Pair

The following concepts are often confused:

| Component | What Does It Contain? | Role |
|---|---|---|
| Key pair | Public key and corresponding private key | Performs asymmetric cryptographic operations. |
| Public key | The public part of a key pair | Verifies signatures or participates in cryptographic protocols. |
| Private key | The secret part of a key pair | Signs or performs private operations according to the algorithm. |
| CSR (Certificate Signing Request) | Public key, proposed subject information, and a signature proving private key possession | Submits a certificate issuance request to a CA. |
| Certificate | Public key, subject, issuer, validity period, extensions, and issuer signature | Binds the public key to an identity and usage policy. |
| CA certificate | A CA's certificate, typically with Basic Constraints permitting it to act as a CA | Enables verification of the CA's signature and building a trust chain. |

A certificate does not need to hold the private key inside it. If a private key were attached to a certificate and distributed to multiple parties, the secrecy of the key would be broken. In the standard workflow, the private key is generated and kept on the subject's side, while the CSR only sends the public key along with the request information.

A certificate can be published on a server, in a directory, or sent over the network. The fact that a certificate is public does not mean the corresponding private key is allowed to be public.

## 3. Who Issues Certificates?

A **Certificate Authority (CA)** is an entity responsible for issuing and signing certificates according to its verification and governance policies. A CA has its own signing key pair; the CA's signing private key must be strictly protected, typically with an HSM for critical CAs.

Common roles in a PKI:

- **Root CA:** the root CA of a trust hierarchy. The root certificate is typically pre-distributed or pre-installed as a trust anchor in an operating system, browser, device, or organization.
- **Intermediate CA:** an intermediate CA signed by a root CA or a higher-level CA. It issues certificates to subordinate CAs or end entities within its permitted scope.
- **Issuing CA:** a CA that directly issues certificates to servers, users, devices, or applications.
- **Registration Authority (RA):** a component that assists in receiving, verifying identity, and approving requests; an RA may not directly sign certificates.
- **Certificate holder/subject:** the entity named in the certificate, such as a domain name, user, server, or device.
- **Relying party:** the party receiving the certificate and deciding whether to trust the identity/public key based on validation policies.

In a hierarchical system, the root CA is usually kept offline or restricted in use. Intermediate/issuing CAs handle the majority of day-to-day issuance operations to reduce the risk of exposing the root private key.

~~~mermaid
flowchart TD
    R["Root CA - Trust Anchor"] --> I["Intermediate CA"]
    I --> C["Issuing CA"]
    C --> E1["Server certificate"]
    C --> E2["User certificate"]
    C --> E3["Device certificate"]
    E1 --> V["Relying Party verifies chain"]
    E2 --> V
    E3 --> V
~~~

A root certificate may be self-signed, but self-signing does not automatically make it trusted. It is trusted because the relying party has installed or accepted it as a trust anchor through a trusted administrative channel.

## 4. Basic Structure of an X.509 Certificate

X.509 is the common certificate format in Internet PKI and many enterprise systems. An X.509 v3 certificate typically has a signed data section (TBSCertificate), a signature algorithm, and the issuer's digital signature.

Key fields:

| Field | Meaning |
|---|---|
| Version | X.509 structure version; v3 supports extensions. |
| Serial Number | Certificate identifier assigned by the issuer; usually required to be unique within the CA's scope. |
| Signature Algorithm | Algorithm the issuer used to sign the certificate, such as a combination of hash and signature algorithm. |
| Issuer | Identity of the CA that issued the certificate. |
| Validity | Start and end timestamps of validity (Not Before, Not After). |
| Subject | Identity of the entity described by the certificate. |
| Subject Public Key Info (SPKI) | Algorithm and public key of the subject. |
| Extensions | Attributes and constraints such as SAN, Key Usage, EKU, Basic Constraints, policies, and revocation information. |
| Signature Value | The issuer's signature over the TBSCertificate portion. |

The core point is that the issuer signs the certificate data, including the public key and related attributes. If anyone alters the public key, subject, or validity period without the issuer's signing private key, the certificate signature becomes invalid.

### High-Level Structure Example

~~~text
Certificate
  tbsCertificate
    version
    serialNumber
    signature
    issuer
    validity
      notBefore
      notAfter
    subject
    subjectPublicKeyInfo
    extensions
  signatureAlgorithm
  signatureValue
~~~

This is a logical description, not a complete certificate file. In DER, fields are encoded according to ASN.1 Distinguished Encoding Rules; PEM is typically DER Base64-encoded and wrapped in delimiter lines.

## 5. Subject, Issuer, and Subject Alternative Name

**Subject** describes the entity to which the certificate is issued. For user certificates or internal CAs, the subject may contain Common Name (CN), Organization (O), Organizational Unit (OU), Country (C), and other Distinguished Name components.

**Issuer** describes the CA that issued the certificate. The issuer of an end-entity certificate is typically the subject of the intermediate CA that signed it. The issuer of an intermediate CA certificate is typically the subject of the parent CA.

For TLS certificates for domain names, **Subject Alternative Name (SAN)** is a critical extension containing the list of protected identifiers, such as DNS names, IP addresses, or URIs depending on the certificate type. Modern browsers verify hostnames based on SAN; one should not rely on CN as legacy implementations did.

Example SAN:

~~~text
X509v3 Subject Alternative Name:
    DNS:api.example.com
    DNS:portal.example.com
    IP Address:192.0.2.10
~~~

A certificate with a SAN for api.example.com is not automatically valid for admin.example.com. The verifier must compare the requested hostname against the SAN according to the matching rules of the protocol and name type. Wildcards also have restrictive rules; one should not implement arbitrary string-based name comparisons.

## 6. How Is the Public Key Represented in a Certificate?

The Subject Public Key Info field contains the public key algorithm and the public key data. Common algorithms include:

- **RSA:** the public key contains a modulus and a public exponent. Key length and padding must comply with policy; modern RSA signatures typically use RSA-PSS or approved profiles.
- **Elliptic Curve Cryptography (ECC):** the public key is a point on a specified curve, such as P-256 or P-384. ECDSA is a signature algorithm commonly used with ECC.
- **EdDSA:** algorithms like Ed25519 have their own signature representation and usage and must be supported by the system and certificate profile.

The certificate describes the public key, while the corresponding private key is stored on the subject's side. To prove control of the private key, the subject must perform an operation requiring a signature or appropriate private operation. Merely sending a certificate does not prove the sender possesses the private key.

The public key algorithm in SPKI and the algorithm the issuer uses to sign the certificate are two different attributes. For example, a certificate may contain a server's ECDSA public key while being signed by a CA using RSA. Do not confuse the subject key algorithm with the certificate signing algorithm.

## 7. How Does the CA's Signature Protect the Certificate?

When issuing a certificate, the CA constructs the TBSCertificate with the approved subject, public key, validity period, and extensions. The CA then uses its signing private key to generate a signature over this data.

When validating a certificate, the relying party uses the issuer's public key to verify the signature. If the data was modified, the signature will not match. However, a valid signature only proves the certificate was signed by the private key corresponding to the issuer public key; it does not prove that the issuer is trusted by the relying party or that the certificate is still suitable for the intended purpose.

The verification process requires multiple steps:

1. Verify the certificate signature using the issuer's public key.
2. Build a path from the target certificate through intermediate CAs.
3. Terminate at a trust anchor accepted by the relying party.
4. Check the validity periods of the certificates according to policy.
5. Check Basic Constraints, Key Usage, EKU, name constraints, and certificate policies if applicable.
6. Verify the requested identity, such as hostname or user identifier.
7. Apply the appropriate revocation/status policy.
8. Confirm the certificate is suitable for the permitted purpose and algorithms.

~~~mermaid
flowchart TD
    A["End-entity certificate"] --> B["Verify signature with Intermediate public key"]
    B --> C["Intermediate certificate"]
    C --> D["Verify with Root public key"]
    D --> E["Root is a configured trust anchor"]
    E --> F["Check validity, purpose, name, and status"]
    F --> G["Accept or reject"]
~~~

A valid signature does not mean a certificate is always accepted. For example, a certificate could be expired, have a mismatched hostname, be revoked, or lack the appropriate EKU.

## 8. Certificate Chain and Trust Anchor

A **certificate chain** is a verification path consisting of the subject certificate and one or more parent CA certificates. The chain is usually described in the direction from end entity up through intermediates to the root.

Example:

~~~text
api.example.com certificate
        |
        v
Example Issuing CA certificate
        |
        v
Example Intermediate CA certificate
        |
        v
Example Root CA (trust anchor)
~~~

A server usually sends the end-entity certificate and the required intermediate certificates. The root certificate is typically already present in the client's trust store and does not need to be sent as a mandatory part of the chain. Failing to send intermediates can prevent some clients from building the path, even if the root is already trusted.

An intermediate CA certificate must be validated against policy: Basic Constraints must permit CA usage, Key Usage must be appropriate for signing certificates, and any path length or name constraints must be respected.

Multiple valid paths to different trust anchors may exist due to cross-signing or multiple CA chains. Path building is the process of selecting and validating a path; applications should not assume a chain always consists of a single fixed sequence.

## 9. Important X.509 v3 Extensions

Extensions help restrict the purpose and scope of certificate usage. Common extensions include:

| Extension | Role | Example |
|---|---|---|
| Basic Constraints | Indicates whether the certificate represents a CA; can limit subordinate CA depth | CA:TRUE, pathLenConstraint |
| Key Usage | Restricts permitted key operations | digitalSignature, keyEncipherment, keyCertSign, cRLSign |
| Extended Key Usage (EKU) | Restricts high-level purpose of the certificate | serverAuth, clientAuth, codeSigning, emailProtection |
| Subject Alternative Name | Contains alternative identifiers for the subject | DNS name, IP address, URI |
| Subject Key Identifier (SKI) | Identifies the subject's public key in the certificate | key identifier |
| Authority Key Identifier (AKI) | Assists in identifying the corresponding issuer key | key identifier, issuer/serial |
| CRL Distribution Points | Specifies where to retrieve the CRL | CRL URI |
| Authority Information Access (AIA) | Can contain OCSP or CA Issuers access information | OCSP URI, issuer certificate URI |
| Certificate Policies | References issuance/usage policies | policy OID |

**Key Usage** and **EKU** cannot be arbitrarily substituted for each other. Key Usage restricts the type of key operations, while EKU describes the application-level purpose of the certificate. A certificate with digitalSignature is not automatically allowed to act as a TLS server if EKU or policy requires serverAuth and the certificate does not satisfy it.

If an extension is marked critical, the relying party must understand and process that extension; if it does not understand a critical extension, under X.509 rules the certificate must be rejected. Non-critical extensions may be ignored by a party that does not use them, depending on the profile.

## 10. Certificates for TLS/HTTPS

In HTTPS, a TLS certificate typically identifies the server's hostname and contains the server's public key. When a client connects, TLS uses the certificate chain to verify the server's identity and uses the corresponding private key to prove key control during the handshake.

At a high level, the TLS 1.3 flow:

1. Client and server negotiate the TLS version, cipher suite, and handshake parameters.
2. Server sends Certificate containing the end-entity certificate and required intermediates.
3. Server sends CertificateVerify, using the corresponding private key to sign the handshake transcript.
4. Client verifies the CertificateVerify signature using the public key in the certificate, after checking the certificate chain, hostname, validity, and policy.
5. Both parties complete the handshake and establish symmetric session keys.

CertificateVerify in TLS 1.3 is a signature over the handshake transcript, distinct from the CA's signature on the certificate. Separating these two signatures distinguishes:

- The CA attests the identity-to-public-key binding in the certificate.
- The server proves it currently controls the corresponding private key in that specific connection session.

In TLS 1.3, certificates are typically used for authentication and signing the handshake; session key exchange is performed using mechanisms such as (EC)DHE or PSK depending on the cipher suite and configuration. Modern TLS certificates should not be described as if they are always used to directly encrypt session data.

## 11. Certificates for Digital Signing and Device Authentication

Certificates are not used solely for HTTPS:

- **Code signing:** a certificate binds a signing public key to a software publisher. Operating systems or tools verify the signature and trust policy to assess artifact origin.
- **Document signing:** a certificate supports verifying the signer's identity and the public key used to check the document signature.
- **Client authentication:** a certificate can authenticate a user, workload, or device in mutual TLS.
- **Email protection:** a certificate can support S/MIME to sign or encrypt email according to a profile.
- **Device identity:** a certificate issued to an IoT device, gateway, or industrial machine to authenticate the device on a network.
- **Enterprise VPN and Wi-Fi:** a certificate can be used for machine or user authentication according to policy.

Each purpose needs an appropriate profile for Subject/SAN, Key Usage, EKU, validity period, algorithms, and issuance workflow. Do not use a single certificate for every purpose merely to reduce certificate count, as compromise scope and usage permissions become hard to control.

## 12. CSR and the Certificate Issuance Process

Certificates are typically issued through a request and verification workflow:

1. **Generate key pair:** the subject generates a private/public key using a cryptographic library, KMS, or HSM. For critical keys, the private key should be generated and kept within an appropriate protection boundary.
2. **Generate CSR:** the subject creates a Certificate Signing Request containing the public key and proposed subject information. The CSR is signed with the corresponding private key to prove key control at the time of request.
3. **Submit request:** the CSR is sent to an RA or CA over a controlled channel.
4. **Verify identity/authorization:** the CA checks domain control, organization identity, user, or device according to policy.
5. **Approve profile:** determines SAN, Key Usage, EKU, validity, algorithm, and required extensions.
6. **Issue:** the CA constructs TBSCertificate and signs it with the CA's private key.
7. **Distribute and install:** the subject installs the certificate along with the required chain; the private key remains within the subject's management boundary.
8. **Operational verification:** verify chain, hostname/identity, validity, purpose, and ability to use the private key.

A CSR is not a certificate. The CSR signature proves the requester has access to use the private key corresponding to the proposed public key, but the CA must still independently verify the identity and authorization to be issued the certificate.

## 13. Self-Signed Certificates vs. CA-Signed Certificates

A **self-signed certificate** is a certificate whose signature was generated by the private key corresponding to the public key inside that very certificate. It can be useful in labs, small internal systems, or as a trust anchor when distributed and installed through a trusted channel.

A CA-signed certificate is verified through the CA's public key and a trust path. In the public Internet environment, browsers typically rely on root CAs present in the platform's trust store.

| Criterion | Self-signed | CA-signed |
|---|---|---|
| Who signs | The subject or organization generating the self-signed certificate | The CA issuing according to policy |
| Trust | Must securely distribute the trust anchor or configure custom trust | Can build a chain to an existing trust anchor |
| Identity verification | Performed and managed internally by the organization | Based on the CA's verification process and relying party policy |
| Suitable for | Labs, managed internal environments, private trust anchors | Public websites, enterprise systems, and governed PKIs |
| Risk | Accidental installation or insecure distribution of the trust anchor | Depends on CA security, issuance procedures, and trust store |

One should not warn that every self-signed certificate is insecure. The issue is whether the relying party properly establishes the trust anchor and controls its distribution. Conversely, a publicly CA-signed certificate must not be automatically accepted if it has a mismatched hostname, is expired, revoked, or used for the wrong purpose.

## 14. Validity Period and Renewal

A certificate has Not Before and Not After timestamps defining its validity interval. During validation, systems must use a trustworthy time source and account for clock skew according to policy.

An expired certificate does not mean the private key is automatically deleted. The private key may still exist in an HSM/KMS or backup, but that certificate is no longer valid for the requested purpose based on its validity period. Conversely, a valid-period certificate does not mean the private key has not been compromised or the certificate has not been revoked.

Renewal can:

- Issue a new certificate for the same public key if policy allows and the key remains secure.
- Generate a new key pair and issue a new certificate to reduce reliance on the old key or satisfy the cryptoperiod.
- Change SAN, EKU, profile, or validity according to new requirements.

For long-lived keys, generating a new key pair upon renewal generally improves lifecycle management and reduces the risk of using a single private key for too long. However, the decision must consider dependent systems, pinning, ability to distribute the new certificate, and transition time.

## 15. Certificate Revocation: CRL and OCSP

A certificate may need to be revoked before Not After—for example, when the private key is exposed, subject information is incorrect, a device is lost, or a trust relationship is no longer valid.

Two common mechanisms:

- **Certificate Revocation List (CRL):** the CA publishes a list of serial numbers of revoked certificates. Relying parties download the CRL and check whether the certificate serial is in the list. A CRL has an issuance and expiration time; clients must update it according to policy.
- **Online Certificate Status Protocol (OCSP):** a client or intermediary queries the status of a specific certificate from an OCSP responder. The response typically indicates good, revoked, or unknown, along with a signature and validity window.

CRL and OCSP differ in performance, availability, privacy, and how clients behave when the status service is unreachable. Some systems use OCSP stapling so the server attaches a valid OCSP response during the TLS handshake.

An OCSP status of **good** is not a guarantee that the certificate is completely safe in every respect; it is only the status reported by the responder within its scope and point in time. Similarly, failing to reach OCSP/CRL does not mean the certificate has been revoked. Clients must apply a fail-open/fail-closed policy appropriate to the risk and protocol.

## 16. Certificate Revocation Is Not Key Destruction

Revoking a certificate informs relying parties that the certificate is no longer accepted according to the status mechanism. This action does not automatically delete the private key from an HSM, KMS, backup, or device.

If a private key is compromised, the response procedure typically includes:

1. Isolate key usage and assess the scope of impact.
2. Request the CA to revoke the associated certificate.
3. Generate a new key pair within an appropriate protection boundary.
4. Submit a new CSR and re-verify identity/authorization.
5. Install the new certificate, update trust/configuration, and test dependent systems.
6. Handle the old private key, backups, wrapped copies, and duplicates according to the key destruction procedure.
7. Retain audit logs, revocation evidence, and key material disposal evidence.

If you only revoke the certificate while the old private key remains in a restorable backup, an operator might accidentally reintroduce the compromised key into operation. Therefore, certificate status management must be linked to the private key inventory and lifecycle.

## 17. Protecting the Private Key Corresponding to a Certificate

Certificates are often distributed publicly; the corresponding private key must be protected. The level of protection depends on the value of the identity and scope of use:

- Generate keys using a secure randomness source and approved algorithms/lengths.
- For CAs, code signing, transaction signing keys, or high-value identities, consider generating and keeping the private key in an HSM.
- For workloads, use KMS/HSM or a managed secret/key store; restrict private key export.
- Grant permissions according to least privilege; separate key usage permissions from key administration permissions.
- Use MFA, dual control, or quorum for sensitive administrative and recovery operations.
- Do not log private keys, passphrases, or PKCS#12 contents into logs, tickets, source code, or images.
- Back up according to policy if recovery of the same identity is needed; protect backups with independent fault domains and keys.
- Inventory the certificate, key ID, fingerprint, owner, version, storage location, and expiration date.

A certificate and private key can be stored in the same container such as PKCS#12/PFX, but that container may hold secrets as well. When distributing or backing it up, treat it as an asset containing a private key, not as a plain public certificate.

## 18. PEM, DER, and PKCS#12 Formats

X.509 certificates can be stored in different formats:

| Format | Description | Common Indicators |
|---|---|---|
| DER | Binary ASN.1 DER encoding | Binary file, often with `.der` or `.cer` extension |
| PEM | Base64 of DER, with BEGIN/END lines | BEGIN CERTIFICATE |
| PKCS#7/P7B | Container that can hold certificates/chains, typically without private keys | BEGIN PKCS7 or BEGIN CMS |
| PKCS#12/PFX | Container that can hold a certificate, chain, and private key, typically password-protected | `.p12` or `.pfx` file |

A file extension is not definitive proof of content. A `.cer` file can be DER or PEM; a `.pem` file can also contain a certificate, a private key, or multiple objects. You must inspect the data type and access permissions before processing.

A PEM certificate typically looks like:

~~~text
-----BEGIN CERTIFICATE-----
... Base64-encoded DER ...
-----END CERTIFICATE-----
~~~

A PEM certificate can be distributed publicly. If the file contains PRIVATE KEY or ENCRYPTED PRIVATE KEY, it is secret material and must be protected accordingly.

## 19. Inspecting Certificates with OpenSSL

OpenSSL can help inspect certificate information and verify chains in testing or operations environments. The following commands only illustrate inspection operations:

~~~bash
# Read PEM certificate information
openssl x509 -in server.crt -noout -text

# Read DER certificate
openssl x509 -inform DER -in server.cer -noout -text

# Compute SHA-256 fingerprint
openssl x509 -in server.crt -noout -fingerprint -sha256

# Verify certificate against a CA bundle
openssl verify -CAfile trusted-roots.pem -untrusted intermediates.pem server.crt

# Inspect the certificate returned by a TLS endpoint
openssl s_client -connect api.example.com:443 -servername api.example.com -showcerts
~~~

The verify command is only reliable when the CA bundle matches the trust store the organization intends to use, the intermediates are appropriate, and necessary validation conditions are enabled. Check results on one machine do not represent all clients because trust stores, system clocks, revocation policies, and accepted algorithms may differ.

Do not run commands that display private keys in logged or recorded terminal sessions. When inspecting containers with private keys, avoid putting passwords or key contents into command history.

## 20. Certificate Pinning and Trust Stores

A **trust store** is the collection of trust anchors or certificates accepted by a platform/application. Operating systems, browsers, Java runtimes, and custom applications may each have different trust stores.

**Certificate pinning** or public key pinning is a technique where an application restricts the accepted certificates or public keys for a service. Pinning can reduce certain risks when a CA is abused, but increases operational complexity during certificate/key rotation. Without a pin update plan, the application may reject valid new certificates and cause an outage.

When implementing pinning, you must:

- Decide whether to pin the certificate fingerprint or the SPKI/public key fingerprint.
- Have at least one backup pin if the model allows.
- Plan updates before certificates or keys expire/change.
- Distribute pins via a trusted channel and provide a rollback mechanism.
- Test across supported application versions.

Pinning does not replace hostname verification, chain validation, validity checks, and other certificate checks unless a special design is explicitly approved. Nor is pinning a safe way to bypass all PKI rules.

## 21. Certificate Lifecycle and Key Lifecycle Management

A certificate has its own lifecycle but is tightly coupled with the public/private key lifecycle:

~~~mermaid
flowchart TD
    A["Identify needs and profile"] --> B["Generate key pair"]
    B --> C["Create and sign CSR"]
    C --> D["CA verifies identity and approves"]
    D --> E["Issue certificate"]
    E --> F["Distribute and use"]
    F --> G{"Change or incident?"}
    G -- "Renewal/rotation" --> B
    G -- "Expired" --> H["Retire certificate"]
    G -- "Compromise or incorrect info" --> I["Revoke certificate"]
    H --> J["Retain or destroy private key per policy"]
    I --> K["Replace key, issue new certificate, and handle old key"]
~~~

Lifecycle management requires automated inventory or reliable update processes to avoid unexpected certificate expirations, outdated SANs, ownerless keys, or revoked certificates remaining deployed.

A useful inventory record can include:

- Certificate fingerprint and serial number.
- Subject, SAN, issuer, and chain.
- Public key algorithm, key size/curve, and signature algorithm.
- Key ID or reference to the private key in KMS/HSM.
- Owner, application, environment, and purpose.
- Not Before, Not After, and revocation status.
- Key Usage, EKU, and policy.
- Deployment location, backup location, and authorized managers.

Do not store private key bytes in the inventory. Store only the key reference and metadata sufficient for traceability.

## 22. Common Mistakes When Using Certificates

- Trusting a certificate solely because its signature is valid without checking a trust anchor.
- Skipping hostname/SAN checks and only verifying the certificate chain.
- Confusing the public key in the certificate with the private key that must remain secret.
- Using a certificate with the wrong EKU or Key Usage.
- Failing to send required intermediate certificates to clients.
- Using an expired certificate or failing to check system time.
- Assuming revoking a certificate automatically deletes the private key from backups.
- Using one certificate for multiple purposes, expanding the blast radius of a compromise.
- Failing to manage versions, fingerprints, owners, and deployment locations.
- Using self-signed certificates without distributing the trust anchor over a secure channel.
- Renewing a certificate while forgetting to update pinning or custom trust stores.
- Treating unreachable OCSP/CRL as good or revoked without following policy.
- Failing to verify that the private key matches the public key in the certificate.
- Leaving PKCS#12/PFX files containing private keys in storage with overly broad access permissions.

## 23. Practical Example: Issuing a TLS Certificate for an API

A platform team needs to issue a certificate for api.example.com:

1. Generate a key pair on the server or in an HSM/KMS according to policy.
2. Keep the private key within the protection boundary; allow only the required service identity to use it.
3. Generate a CSR containing the public key and SAN api.example.com.
4. Submit the CSR to the CA after verifying domain control.
5. The CA issues a certificate with EKU serverAuth, appropriate Key Usage, and validity per profile.
6. Install the certificate along with the intermediate chain on the load balancer or TLS endpoint.
7. Verify the chain to the trust anchor, hostname/SAN, validity, and status.
8. Perform a test TLS handshake and verify the server proves control of the private key.
9. Monitor the expiration date and plan certificate/key rotation.

If the private key is exposed, operations must revoke the certificate, generate a new key pair, issue a new certificate, and handle copies of the old private key in backups. Simply replacing the certificate while continuing to use the exposed old private key will not resolve the incident.

## 24. Certificate Verification Checklist

Before accepting a certificate, check:

- [ ] The certificate has a valid X.509 format and structure.
- [ ] The issuer's signature is verified with the appropriate public key.
- [ ] The chain builds to a configured trusted anchor.
- [ ] Subject/SAN matches the identity or hostname being verified.
- [ ] Not Before and Not After align with the current time.
- [ ] Basic Constraints, Key Usage, and EKU match the intended purpose.
- [ ] Algorithm, key length, or curve are permitted by policy.
- [ ] Revocation status is handled according to CRL/OCSP policy.
- [ ] No name constraints or certificate policies are violated.
- [ ] The corresponding private key is kept secure and can perform the required operations.
- [ ] The certificate is deployed with the required intermediate chain.
- [ ] Inventory accurately records serial, fingerprint, issuer, owner, key reference, and expiration date.

A certificate is signed evidence of a binding between an identity and a public key, evaluated within a specific trust system. Only by checking the chain, identity, validity, purpose, status, and private key control does a system have a sound basis to accept a certificate for a cryptographic operation.
