# Public Key Certificate

A public key certificate is a digitally signed data structure used to bind a public key to an identity or a defined scope of use. In a PKI (Public Key Infrastructure), a certificate enables a recipient to verify that the public key being used belongs to the exact server, organization, user, or service with which they intend to communicate. The CA's (Certificate Authority) signature allows the verifier to check the origin and integrity of that binding.

A certificate does not make a public key inherently trustworthy. The verifier must still build and validate the certificate chain to a configured trust anchor, verify the required name or identity, validity period, intended usage, algorithm policy, and revocation status. Nor does a certificate contain the corresponding private key; the private key must be kept secret and managed under its own lifecycle, typically in a KMS/HSM or protected key store.

In cryptographic key management, a certificate is a signed metadata layer connecting an identity to a public key. It supports TLS, digital signatures, device authentication, user authentication, and internal PKI systems. Proper certificate management requires controlling the public key, private key, CA keys, trust stores, issuance, renewal, revocation processes, and audit evidence.

## 1. What Problem Does a Certificate Solve?

Public-key cryptography allows two parties to use a mathematically related key pair. A public key can be distributed widely, but the recipient needs to know who owns that public key and whether it is permitted for the current purpose. If an attacker replaces a server's public key with their own, encrypted communication may still work mathematically, but the user could be communicating with the wrong party.

A certificate solves the identity-binding problem by having a CA or authoritative organization sign details such as the subject, Subject Alternative Name (SAN), public key, validity period, and usage constraints. The verifier checks the CA signature and relevant conditions before accepting the public key.

For example, when a browser connects to `https://api.example.com`, the server sends a certificate whose SAN contains `api.example.com`. The browser verifies that the certificate can build a trust chain to a root CA in its trust store, the hostname matches the SAN, the current time falls within the validity period, the purpose permits server authentication, and other policy checks pass. Then the TLS handshake proves that the server possesses the private key corresponding to the public key in the certificate.

A certificate therefore supports two distinct questions:

- **Which identity is this public key bound to?** The certificate and the CA's identity verification process provide the answer.
- **Does the connecting party possess the corresponding private key?** Protocols like TLS require proof of possession during the handshake; merely sending a certificate does not prove the sender holds the private key.

## 2. Distinguishing Public Key, Private Key, Certificate, and CSR

These objects often appear together but serve different roles.

| Object | Contents | Is It a Secret? | Role |
|---|---|---|---|
| Public key | Public component of an asymmetric key pair | No | Verifies signatures or encrypts/establishes keys depending on the algorithm |
| Private key | Secret component corresponding to the public key | Yes | Signs, decrypts, or performs private operations according to the algorithm |
| Public key certificate | Public key plus identity details, validity, extensions, and issuer signature | The certificate itself is not a secret | Enables verification of identity-to-public-key binding and usage policy |
| CSR (Certificate Signing Request) | Certificate issuance request, usually containing public key, subject, proposed extensions, and requester signature | Usually no, though it may contain internal metadata | Submits the public key and request to a CA; proves the CSR creator controlled the corresponding private key at signing time |
| Trust store | List of trust anchors and trust configuration of an application/OS | Not secret key material; requires integrity protection | Defines which CAs are accepted as roots of trust |

A CSR is not a certificate. The subject or SAN in a CSR is data proposed by the requester; the CA must verify domain control, identity, or issuance authorization according to policy before placing them into a certificate. The CSR signature proves possession of the private key at request creation time, but does not prove the requester owns the domain or identity written in the CSR.

A certificate is also not a place to store a private key. A PEM file can contain a certificate, a public key, a private key, or multiple concatenated blocks; you must inspect the labels and format contents before classifying it. A file named `server.pem` does not by itself indicate whether it contains secrets.

## 3. Basic Structure of an X.509 Certificate

X.509 is the common certificate format in Internet PKI and many enterprise PKIs. An X.509 version 3 (v3) certificate consists of a `TBSCertificate` (to-be-signed certificate) section, a signature algorithm, and the issuer's signature. `TBSCertificate` contains the identifying fields and extensions signed by the CA.

| X.509 Field | Meaning | How It Is Used During Verification |
|---|---|---|
| Version | Structure version, usually v3 when extensions are present | Determines how fields and extensions are interpreted |
| Serial Number | Certificate identifier assigned by the issuer | Combined with issuer for lookup, revocation, and audit |
| Signature Algorithm | Algorithm used by the CA to sign the certificate | Checks whether the algorithm and parameters are allowed by policy |
| Issuer | Identity of the issuing CA | Builds the path to the matching issuer certificate |
| Validity | `notBefore` and `notAfter` | Checks whether the verification time falls within the validity period |
| Subject | Identity described by the certificate | Identifying info; for modern TLS, hostnames must be checked in SAN |
| Subject Public Key Info (SPKI) | Algorithm and public key | Extracts the public key for verification or protocol use |
| Extensions | CA constraints, purpose, SAN, policy, revocation info, and key relationships | Enforces usage conditions and builds paths |
| Signature Value | Issuer's signature over `TBSCertificate` | Verifies certificate contents were not altered and were signed by the issuer |

Certificates are encoded using ASN.1 DER; PEM is typically Base64-encoded DER wrapped in delimiter lines. PEM is a text representation, not a different certificate type or algorithm.

### 3.1. Essential Extensions

Extensions in X.509 v3 provide critical constraints. An extension marked with the critical flag that an application does not understand must cause the certificate to be rejected under processing rules; ignoring a critical constraint can lead to faulty trust decisions.

| Extension | Meaning | Usage Example |
|---|---|---|
| Basic Constraints | Indicates whether the certificate is a CA; may set `pathLenConstraint` | Intermediate CA has `CA:TRUE`; TLS leaf is usually `CA:FALSE` |
| Key Usage (KU) | Restricts permitted cryptographic operations | `digitalSignature`, `keyEncipherment`, `keyCertSign`, `cRLSign` depending on role |
| Extended Key Usage (EKU) | Application-level usage purpose | `serverAuth`, `clientAuth`, `codeSigning`, `emailProtection` |
| Subject Alternative Name (SAN) | DNS names, IPs, URIs, emails, or other identifiers | `DNS:api.example.com`, `IP:192.0.2.10` |
| Subject Key Identifier (SKI) | Identifies the public key in the certificate | Assists with key identification and path building |
| Authority Key Identifier (AKI) | Hints at the issuer's key identifier | Helps select the right issuer when multiple CAs share a name |
| Name Constraints | Restricts the namespaces a subordinate CA is allowed to issue for | Intermediate may only issue for a specific DNS domain or namespace |
| Certificate Policies | OIDs and applicable policy information | Distinguishes PKI policies or certificate assurance levels |
| CRL Distribution Points | Location to fetch the Certificate Revocation List | Downloads CRL to check revocation status |
| Authority Information Access (AIA) | Issuer or OCSP responder access information | Fetches intermediate or queries OCSP per configuration |

KU and EKU can appear together. Applications must check both according to policy, rather than seeing a matching EKU and ignoring KU. For example, a certificate intended for a TLS server must be issued with the proper server authentication EKU and a KU appropriate for the algorithm/protocol in use.

### 3.2. Subject and SAN

Subject typically represents identity as a Distinguished Name (DN), with components such as Common Name (CN), Organization (O), Organizational Unit (OU), Country (C), and other attributes. A DN is an identity structure; one should not infer that every field was verified by the CA to the same assurance level.

For TLS hostname verification, SAN is where the DNS or IP identifiers to match reside. One should not rely on CN fallback as a general rule. A wildcard SAN like `*.example.com` has a matching scope according to application hostname rules and does not represent arbitrary multi-level subdomains. IP addresses must be represented and verified as IP SANs; an IP-like string in a DNS SAN is not equivalent.

## 4. Roles of CA, Intermediate, and Trust Anchor

A Certificate Authority (CA) is an entity responsible for issuing certificates according to its policies and verification workflows. The CA uses its private key to sign certificates. The verifier uses the public key in the CA certificate or configured trust anchor to verify the signature.

PKIs are commonly organized into multiple tiers:

- **Root CA:** trust anchor distributed and configured independently as trusted. The root private key is typically protected very strictly and may only be activated during ceremonies or inside an HSM.
- **Intermediate CA:** a certificate signed by a higher-level CA; used to issue certificates to subordinate CAs or leaf certificates. Intermediates isolate the root key from routine issuance operations.
- **Leaf/end-entity certificate:** certificate of a server, user, device, application, or service; typically not allowed to sign other certificates.

```mermaid
flowchart TD
    R[Root CA certificate - trust anchor] -->|signs| I[Intermediate CA certificate]
    I -->|signs| L[Leaf certificate: api.example.com]
    L --> P[Server public key]
    P --> H[TLS handshake proves private key possession]
    R --> V[Verifier has root in trust store]
    I --> V
    L --> V
```

In practice, the transmitted chain typically includes the leaf and intermediate certificates; the root generally does not need to be sent because the verifier must already have an independent trust anchor. The fact that a certificate is self-signed does not make it trustworthy. A Root CA is usually self-signed, but it is trusted only because the trust anchor was installed or distributed via a trusted administrative channel.

An issuer name matching the subject name of the preceding certificate is not sufficient to prove a signing relationship. The verifier must verify the signature using the issuer's public key and enforce path constraints. AKI/SKI aid in locating the issuer but do not replace signature verification.

## 5. Certificate Chains and Path Validation

A certificate path is the route from a leaf certificate through one or more intermediates to an accepted trust anchor. Path validation is the process of checking whether that path is valid according to applicable standards and application policies.

A validation flow typically requires the following steps:

1. **Select trust anchor:** retrieve from a governed trust store or trust configuration; do not automatically trust a root merely because the server sent it.
2. **Build path:** find the matching issuer for each certificate, considering issuer/subject names, AKI/SKI, signatures, and cross-signing options if present.
3. **Verify signatures:** check each certificate's signature using the corresponding issuer's public key.
4. **Check validity:** verification time must satisfy `notBefore` and `notAfter`, while handling clock skew according to policy.
5. **Check Basic Constraints:** intermediate CAs must have CA authority; enforce path length and CA constraints.
6. **Check Name Constraints and policies:** ensure certificates fall within permitted namespaces and policies.
7. **Check KU/EKU:** certificate purpose must match the current operation.
8. **Check target identity:** for TLS, match expected hostname or IP against SAN; for client certificates, check identity mapping per application policy.
9. **Check algorithms and parameters:** reject disallowed algorithms, key sizes, or parameters.
10. **Check revocation status:** use CRL, OCSP, or a mechanism appropriate to policy and certificate type.
11. **Enforce application policies:** may include certificate pinning, policy OIDs, trust domains, tenants, or additional requirements.

The exact order may vary by library and applicable standard, but all conditions must be fully evaluated. A certificate with a valid signature can still be rejected due to expiration, mismatched SAN, wrong EKU, invalid CA constraints, weak algorithms, or revocation.

### 5.1. TLS Server Verification

When a client verifies a server certificate, it needs to know the exact name the application intends to connect to. Key steps include:

- Receive the certificate chain from the TLS handshake.
- Build a path to a trust anchor trusted by the client.
- Verify signatures and constraints for each certificate.
- Check validity and revocation status per policy.
- Compare the target hostname/IP against the leaf certificate's SAN.
- Check EKU/KU and algorithm policies.
- Verify that the handshake proves the peer controls the corresponding private key.

SNI (Server Name Indication) in TLS helps the server select the certificate matching the name requested by the client. SNI does not replace client-side hostname verification. The client must still verify that the certificate matches the target name the application intended to access.

### 5.2. Missing Intermediates or Incorrect Chains

A server might send the leaf certificate while forgetting to send intermediates. Some clients have caches or fetch intermediates via AIA so the connection still works, whereas other clients fail. One should not rely on AIA fetching as a universal assumption; servers should configure the proper chain and clients must handle path building safely.

Cross-signed certificates can create multiple paths to different trust anchors. A path valid on one operating system might be rejected by another trust store due to differences in roots, policies, clocks, or algorithms. When investigating errors, record the actual chain, trust store, and verification library of the client.

## 6. Certificate Revocation: CRL and OCSP

A certificate may still be within its validity period yet no longer be trusted before its expiration date. A CA may revoke a certificate due to private key compromise, misissued identity, privilege changes, decommissioning, or other policy reasons.

### 6.1. Certificate Revocation List (CRL)

A CRL is a CA-signed list containing serial numbers of revoked certificates along with timestamps and formatted reasons. A client downloads the CRL from the published location, verifies its signature, issuer, and update validity window, and looks up the serial number of the certificate being checked.

CRLs can become large and do not update instantaneously. Delta CRLs or suitable distribution mechanisms can reduce data transfer volume. Clients must check freshness per policy; a stale CRL does not prove a certificate is still valid.

### 6.2. Online Certificate Status Protocol (OCSP)

OCSP allows a client to query the status of a specific certificate via a responder. The responder typically returns `good`, `revoked`, or `unknown`, accompanied by timestamps and a response signature. The client must verify the responder's signature, responder authorization, response timestamps, and relationship to the CA.

`good` means the responder has no record of the certificate being revoked in the data it holds at the response time; it is not a guarantee that the certificate is valid in all respects. The client must still check path, name, validity, EKU, and policy.

### 6.3. Soft-Fail and Hard-Fail

When unable to query CRL/OCSP, an application may choose soft-fail (proceed under certain conditions) or hard-fail (reject if status cannot be checked). This is a trade-off between availability and risk, and must be based on transaction type and threat model. High-risk authentication systems may require hard-fail or a controlled caching/status distribution mechanism. A network timeout must not automatically be turned into a `good` status.

OCSP stapling allows a server to attach a signed OCSP response during the handshake, reducing the need for clients to query the responder themselves. Clients must still verify the signature and freshness of the response per policy. Stapling does not eliminate all revocation issues, especially if the response is stale or the server fails to refresh it.

## 7. Public Key Certificate Lifecycle

A certificate has its own lifecycle, closely linked to the private key lifecycle. Typical stages include:

1. **Key generation:** generate a key pair in appropriate hardware or software. If the private key must be non-exportable, generate it directly in an HSM or supporting KMS service.
2. **CSR creation:** create a request containing the public key, subject, and proposed extensions; sign the CSR with the corresponding private key.
3. **Identity validation:** the CA verifies control of the domain, organization, user, device, or workload per policy.
4. **Issuance:** the CA issues the certificate, assigning serial, validity, extensions, and signing with the CA private key.
5. **Deployment:** install the certificate chain at the right endpoint or trust store; link with the corresponding private key without unnecessarily exporting secrets.
6. **Monitoring:** track expiry, revocation status, CA changes, algorithms, and endpoint configuration.
7. **Renewal/rotation:** renew the certificate; either keep the same key pair or generate a new key pair depending on policy and risk.
8. **Revocation:** revoke the certificate when needed, update CRL/OCSP, and distribute status.
9. **Key retirement/destruction:** handle the private key according to lifecycle, dependencies, backups, and retention requirements; certificate metadata may still be retained for historical verification.

Certificate renewal does not necessarily imply key rotation. If a new certificate is issued for the same public key, the new certificate has a new serial and validity, while the private key remains unchanged. Key rotation generates a new key pair and requires updating certificates, configurations, trust mappings, and workloads. When a private key is compromised, merely renewing the certificate on the same key pair does not resolve the compromise; a new key pair must be generated and the old certificate revoked.

### 7.1. Suggested Inventory Statuses

| Status | Meaning |
|---|---|
| `REQUESTED` | New issuance or renewal request received |
| `PENDING_VALIDATION` | Identity/control validation in progress |
| `ISSUED` | CA has issued the certificate |
| `ACTIVE` | Certificate is deployed and accepted per policy |
| `RENEWAL_PENDING` | Replacement certificate is being prepared |
| `EXPIRED` | Past `notAfter` |
| `REVOKED` | CA has revoked the certificate |
| `RETIRED` | Decommissioned as planned, not necessarily revoked |
| `KEY_COMPROMISED` | Corresponding private key exposed or suspected exposed; requires containment and certificate evaluation |

This is a reference vocabulary. It is advisable to separate `certificate_status`, `private_key_status`, `deployment_status`, and `revocation_status` instead of collapsing everything into one field. A certificate can be within validity while its private key is compromised; a retired certificate may not need CRL revocation if not required and policy does not mandate it, though deployment must cease.

## 8. Relating Certificates to KMS and HSM

A certificate is signed public metadata; the corresponding private key is a secret that requires protection. In a key management architecture, a key pair can be generated directly inside an HSM, keeping the private key non-exportable and exporting only the public key to create a CSR. The CA issues a certificate for that public key. The application or TLS endpoint calls the HSM/KMS to sign the handshake or perform operations requiring the private key.

A typical workflow:

```mermaid
sequenceDiagram
    participant App as Workload
    participant HSM as HSM/KMS
    participant CA as Certificate Authority
    participant Client as Client
    App->>HSM: Generate key pair inside security boundary
    HSM-->>App: Public key / key reference
    App->>HSM: Sign CSR with private key
    HSM-->>App: CSR signature
    App->>CA: Submit CSR and identity proof
    CA->>CA: Verify domain/identity/policy
    CA-->>App: Leaf certificate and chain
    Client->>App: ClientHello with SNI
    App->>HSM: Sign CertificateVerify data
    HSM-->>App: Signature
    App->>Client: Certificate chain and CertificateVerify
    Client->>Client: Verify path, SAN, validity, policy, and signature
```

Not all KMS offerings manage certificates or support all signing algorithms directly. You must verify provider capabilities, HSM interfaces, TLS libraries, and integration mechanisms. Some TLS stacks require a private key handle or PKCS#11 provider; some managed TLS services handle key material within the service boundary. Do not assume an arbitrary key reference can be used by every application like a private key file.

### 8.1. Protecting CA Private Keys

A CA private key has authority to sign certificates for many identities, so a compromise can have broader impact than a leaf key compromise. Root CAs are usually kept offline or activated only during ceremonies; intermediate CAs are protected by HSMs, dual control, separation of duties, auditing, and restricted signing permissions. Backing up CA keys requires independent security domains, quorum, and tested restore procedures.

Do not use a CA private key for signing application documents, artifacts, or other purposes. Separate keys by role, algorithm, CA hierarchy, and environment. Every CA must have a clear policy defining who may request issuance, who may approve, who may sign, validity limits, profiles, and compromise handling.

### 8.2. Private Keys and Certificates in File Stores

Some common formats and storage mechanisms:

| Format | Typical Contents | Management Notes |
|---|---|---|
| PEM | Base64 text with markers; can contain certificate, public key, or private key | Check markers; protect the file if a private key is present |
| DER | ASN.1 binary encoding of a certificate or key structure | Not a secret format by itself; contents determine sensitivity |
| PKCS#12 (`.p12`, `.pfx`) | Can bundle certificate chain and private key, typically password-protected | Treat as secret if containing a private key; protect password and backups |
| JKS | Java KeyStore; can contain private key entries and trusted certificate entries | Distinguish key entries from trusted certificates; manage passwords and access |
| PKCS#11 object | Key/certificate object accessed via token/HSM interface | Object permissions and attributes are managed by token/HSM; private key can be non-extractable |

Public certificates can usually be distributed publicly. However, their integrity and provenance are crucial: a forged or substituted certificate can redirect trust. Keystores holding private keys must be protected as secret assets; do not commit `.p12`, `.pfx`, keystore passwords, or private keys into source control.

## 9. Certificate Pinning and Trust Stores

A trust store holds the trust anchors accepted by an application. On common operating systems and browsers, trust stores are updated through software distribution or device management mechanisms. In internal PKIs, organizations can distribute private root CAs via MDM, configuration management, or controlled images. Modifying a trust store alters a trust boundary; it requires approval, integrity controls, and a plan to revoke untrusted roots.

Certificate/public key pinning is a policy requiring a peer's certificate or public key to match a configured value. Pinning can reduce the risk of CA mis-issuance or trust store abuse, but introduces availability risk if certificates or keys rotate before the application updates its pins. If pinning is used, backup pins, update procedures, overlap windows, and recovery plans are mandatory. Do not deploy pinning without a key replacement and configuration distribution plan.

For public services, Certificate Transparency (CT) helps detect certificates issued for domains in publicly auditable logs. CT aids in monitoring anomalous issuance; it does not replace path validation, hostname validation, or revocation. Nor does CT apply in the same way to all private PKIs or all certificate types.

## 10. Tools for Inspecting Certificates

OpenSSL can help read certificate details, CSRs, and verify chains. The commands below are examples; options may vary across OpenSSL versions and environments. Run them on public certificates/CSRs authorized for inspection, and do not print private keys or passwords to terminals or logs.

Read certificate contents:

```bash
openssl x509 -in server.crt -noout -text
```

Read a CSR and check the proposed public key/extensions:

```bash
openssl req -in server.csr -noout -text -verify
```

Verify a certificate chain against a root CA and separately supplied intermediate:

```bash
openssl verify \
  -CAfile root-ca.pem \
  -untrusted intermediate-ca.pem \
  -verify_hostname api.example.com \
  server.crt
```

An `OK` result from verify is meaningful only within the scope of the trust anchor, intermediates, clock, and options supplied to the command. Real applications may also need to check revocation, EKU, policy OIDs, custom trust stores, or algorithm configurations. Do not treat a single verify command as full testing of all production client behaviors.

When checking fingerprints, clarify whether the fingerprint is computed over the entire certificate or the SPKI public key. The two values serve different purposes: the certificate fingerprint changes when the certificate is reissued, whereas the SPKI fingerprint can remain unchanged if the public key stays the same.

## 11. Inventory Metadata Example

An inventory should link certificates to key versions, CAs, deployments, owners, and lifecycle milestones. Do not store private keys in metadata records.

```yaml
certificate:
  certificate_id: api-example-com-2026-02
  serial_number: "04A18F29C3"
  subject: "CN=api.example.com,O=Example Services"
  san:
    - "DNS:api.example.com"
    - "DNS:api.internal.example.com"
  issuer: "CN=Example Issuing CA 02,O=Example PKI"
  validity:
    not_before: "2026-11-01T00:00:00Z"
    not_after: "2027-02-01T00:00:00Z"
  public_key:
    algorithm: EC
    curve: P-256
    spki_fingerprint: "SHA256:example-public-key-fingerprint"
  private_key_reference:
    provider: hsm-cluster-a
    key_id: api-example-com-tls
    version: "v6"
    exportable: false
  extensions:
    basic_constraints: "CA:FALSE"
    key_usage:
      - digitalSignature
    extended_key_usage:
      - serverAuth
  lifecycle:
    certificate_status: ACTIVE
    private_key_status: ACTIVE
    renewal_owner: platform-security
  revocation:
    crl_distribution_point: "https://pki.example.com/crl/issuing-ca-02.crl"
    ocsp_responder: "https://ocsp.example.com"
```

This is illustrative data. `private_key_reference` is a reference to a key object, not key material. In real systems, limit exposure of internal details in the inventory if readers do not need to know; protect endpoints, resource IDs, and policy metadata according to organizational classification.

## 12. Common Mistakes When Using Certificates

- **Checking only the CA signature:** the certificate can still have the wrong hostname, be expired, have the wrong EKU, or be revoked.
- **Trusting self-signed certificates by default:** self-signed does not mean trusted; trust must come from an independent trust anchor configuration.
- **Checking only the CN:** verify TLS hostnames via SAN and modern client rules.
- **Confusing a CSR with a certificate:** a CSR has not been issued by a CA and does not prove the CA verified the identity.
- **Not checking KU/EKU:** a certificate could be misused, e.g., using a client certificate for server authentication.
- **Not sending intermediates:** some clients cannot build the chain and will reject the connection.
- **Treating `OCSP good` as everything being valid:** you must still validate path, name, validity, policy, and response freshness.
- **Soft-fail without risk assessment:** revocation query failures could allow revoked certificates to be accepted.
- **Renewing without rotating keys on compromise:** issuing a new certificate on the same exposed private key does not eliminate the risk.
- **Deleting a private key while forgetting backups:** old backups or exports may still allow using the key pair.
- **Not monitoring expiry:** expired certificates can disrupt TLS, APIs, mTLS, code signing, or device authentication.
- **Installing root trusts without control:** adding a new root CA alters the trust boundary and can allow that CA to issue forged identities within the trusted scope.
- **Pinning without a rotation plan:** legitimate key/certificate changes can lock out old clients.
- **Putting a private key into PEM/PFX and treating the file as public:** file format does not dictate secrecy; you must inspect the exact entries inside.

## 13. Practical Scenario: Replacing a TLS Certificate After Private Key Compromise

An API service uses the certificate `api.example.com` issued by the organization's intermediate CA. The leaf certificate's private key is stored in an HSM and the workload references it via a key handle. Monitoring detects that an administrative account's credentials may have been exposed, and investigation indicates the attacker likely gained permission to use the private key.

The incident response team does not merely renew the certificate. They identify the exact key version and certificate serial, block signing/handshake permissions for the old key handle, generate a new key pair in the HSM, create a new CSR, and verify domain control. The CA issues a new certificate for the new public key; the team deploys the new chain to the endpoints and verifies hostname, validity, EKU, path, and handshake. The old certificate is revoked via the CA workflow, CRL/OCSP status is verified, and clients are monitored to confirm they no longer use the old version.

The inventory links the old certificate to the old private key version, the new certificate to the new key version, the incident event, provider audit logs, and cutover timestamp. Backups, replicas, and exports of the old private key are reviewed; copies must not be reused. If the old key must be preserved for investigation, it must be quarantined per incident response decisions with restricted access. Upon completion, the team retains the public certificate and audit metadata per policy, while the old private key follows a separate destruction workflow.

## 14. Certificate Operations Checklist

- [ ] Certificates are matched against the correct `key_id`, version, and public key fingerprint.
- [ ] CSRs are created from the right key pair and CSR signatures are valid.
- [ ] The CA has verified domain/identity and issuance authorization per policy.
- [ ] Subject and SAN match the hostname, IP, or identity requiring authentication.
- [ ] Issuer, serial, validity, signature algorithm, and public key parameters are verified.
- [ ] Basic Constraints, KU, EKU, Name Constraints, and policy extensions are appropriate.
- [ ] Path builds to a configured and protected trust anchor.
- [ ] Intermediate chain is fully deployed; root trust does not rely on certificates sent by peers.
- [ ] Revocation status is checked per CRL/OCSP policy; freshness and query errors are handled explicitly.
- [ ] TLS clients perform hostname verification and handshake proof-of-possession.
- [ ] Private keys are protected in KMS/HSM or an appropriate store; usage permissions are restricted.
- [ ] Certificate expiry, renewal, revocation, and CA changes have monitoring/alerting.
- [ ] Renewal and key rotation are distinguished; key compromise leads to a new key pair.
- [ ] Trust stores, pinning, and CT monitoring (if applicable) have change procedures.
- [ ] Certificate inventory does not contain private keys, passwords, tokens, or recovery shares.
- [ ] Old certificates, old private keys, backups, and audit evidence are handled according to lifecycle policy.

A public key certificate creates a verifiable binding between a public key and an identity, yet ultimate trustworthiness depends on the CA, trust anchors, path validation, policies, and how the private key is protected. When certificate inventory is linked to key versions and lifecycle events, an organization can issue, deploy, renew, revoke, and replace certificates while maintaining end-to-end auditability and key control.
