# Certificate Authority

## Learning Objectives

After this lesson, you will be able to:

- Explain what a Certificate Authority (CA) does in a Public Key Infrastructure (PKI) and distinguish a CA from a Registration Authority (RA), certificate repository, and relying party.
- Describe root CA, intermediate CA, and issuing CA architectures and how a certificate chain links to a trust anchor.
- Outline the workflow for receiving requests, verifying identity, checking issuance authorization, signing, and publishing X.509 certificates.
- Identify key extensions such as Basic Constraints, Key Usage, Extended Key Usage, Subject Alternative Name, and Name Constraints.
- Explain how a relying party builds and validates a certificate path, checks hostnames, and handles revocation status.
- Design controls for protecting CA private keys, operating HSMs, access separation, backups, rollovers, and incident response.

## 1. What Is a Certificate Authority?

A Certificate Authority (CA) is a trusted entity responsible for issuing and signing digital certificates. A CA uses its private key to sign X.509 certificate data, thereby attesting that a public key is bound to an identity or attributes described in the certificate according to a specific verification policy.

A digital certificate typically contains the subject's public key, identifying details, validity period, intended usage, issuer, serial number, and the CA's signature. When a relying party trusts the CA and verifies the signature along with other conditions, it has a basis to accept the binding between the public key and the identity in the certificate.

The CA does not observe or prove that the user always keeps their private key secure. Nor does the CA automatically guarantee that the server is uncompromised, the service operates properly, or content signed by the subject is honest. The CA attests the attributes checked under policy and signs that result using the CA's key.

In a key management system, the CA is a vital component of the asymmetric key lifecycle. The subject's key is generated and protected; the public key is placed in a CSR; the CA verifies the request and issues a certificate; relying parties use the certificate to verify identities or signatures; when keys or identities change, the certificate is renewed, replaced, or revoked.

## 2. Where Does the CA Sit in PKI?

PKI is the collection of people, processes, policies, software, hardware, and data that enables generating, distributing, validating, managing, and revoking digital certificates. The CA is only one component within that system.

A PKI typically includes the following components:

| Component | Responsibility |
|---|---|
| Root CA | Trust anchor of a hierarchical branch; typically signs certificates for intermediate CAs |
| Intermediate CA | Receives issuance authority from a higher-level CA and signs for subordinate CAs or end entities |
| Issuing CA | CA that directly issues certificates to servers, users, devices, or workloads |
| Registration Authority (RA) | Receives and verifies identity and request authorization; may approve requests before the CA signs |
| Repository | Publishes certificates, CRLs, metadata, and lookup data |
| OCSP responder | Answers certificate status queries via the Online Certificate Status Protocol |
| Subscriber / subject | Individual, organization, server, device, or workload issued a certificate |
| Relying party | Application or party validating a certificate and deciding whether to trust it |
| Policy authority | Defines issuance policies, verification levels, algorithms, validity periods, and responsibilities |

In small deployments, a single system may bundle RA and CA inside the same product. In large environments, roles are typically separated to reduce concentrated privilege and establish independent controls. Product naming does not define responsibility boundaries; you must identify who verifies identity, who approves, who controls the CA key, and who operates the issuing system.

## 3. CA, RA, and Relying Party Are Not One Role

The RA verifies certificate issuance requests against policy. For example, the RA may check DNS domain control, employee records, device IDs, service owner authorization, or proof of account ownership. The RA may approve, reject, or request additional information.

The CA performs certificate issuance and signing. The CA must restrict signed content according to the certificate profile and received approval. If the CA blindly trusts every field provided by the CSR submitter, an attacker could request certificates for identities outside their control.

The relying party verifies the certificate upon use. The fact that a CA issued a certificate does not force every application to accept it. The relying party must still verify the chain, validity, purpose, hostname or identity, revocation status, and local policy.

```mermaid
flowchart LR
    S[Subscriber generates key pair and CSR] --> R[RA verifies identity and authorization]
    R -->|Approved request| C[Issuing CA]
    R -->|Rejected| X[Reject / request additional info]
    C -->|Signs certificate| P[Repository]
    C --> L[CRL / OCSP status]
    P --> RP[Relying party]
    L --> RP
    RP --> D[Trust decision]
```

## 4. Digital Certificates Bind Identity to Public Key

An X.509 certificate does not contain the subject's private key. It contains the public key and information for the relying party to evaluate that binding.

For example, a TLS certificate may express:

- Subject or Subject Alternative Name (SAN) containing the service's DNS name.
- Subject Public Key Info containing the algorithm and public key.
- Issuer indicating the CA that signed the certificate.
- Validity specifying the start and end timestamps of validity.
- Key Usage and Extended Key Usage restricting usage purposes.
- Basic Constraints determining whether the certificate represents a CA.
- Serial Number distinguishing the certificate within the issuer's scope.
- Signature Algorithm and digital signature protecting the certificate's contents.

The relying party uses the issuer's public key to verify the signature. If the signature is valid, the certificate contents have not changed since signing. However, that alone does not prove the identity is accurate; trustworthiness depends on how the CA verified the subject before issuance and how the relying party trusts the CA.

## 5. Hierarchical Model: Root CA and Intermediate CA

PKIs commonly use a hierarchical model. The Root CA sits at the top of a trust branch. The Root CA typically self-signs its own certificate and is installed as a trust anchor in operating systems, browsers, applications, or devices. Intermediate CAs are signed by the root or a higher-level CA; issuing CAs may be placed beneath intermediates to issue end-entity certificates.

```mermaid
flowchart TD
    R[Root CA - Trust Anchor] --> I1[Intermediate CA - TLS]
    R --> I2[Intermediate CA - User / Device]
    I1 --> E1[Issuing CA - Production]
    I1 --> E2[Issuing CA - Test]
    E1 --> L1[Server certificate]
    E1 --> L2[Workload certificate]
    I2 --> L3[User certificate]
    I2 --> L4[Device certificate]
```

The advantage of hierarchy is that the root key can be kept offline and used only during rare ceremonies. Intermediate CAs handle most daily issuance requests. If an issuing CA is compromised, the organization can isolate or replace that branch without necessarily replacing the root, provided scope and trustability are properly controlled.

An intermediate CA remains a high-privilege asset. It can issue certificates for subjects within the scope allowed by constraints and policy. Placing an intermediate beneath a root does not make it harmless; purpose, namespace, path length, operational privileges, and certificate lifetimes must still be restricted.

## 6. Why Is the Root CA Usually Kept Offline?

The Root CA is the root of the trust chain. If the root's private key is exposed, an attacker can create CA certificates or forged certificates that appear valid to relying parties trusting that root, depending on scope and policy. Recovering trust after a root compromise is typically costly because the trust anchor must be replaced across dependent systems.

Therefore, root keys are typically:

- Generated inside an HSM or controlled ceremony environment.
- Kept offline or connected only during approved operational windows.
- Protected with dual control or quorum, such as M-of-N custodians.
- Used primarily to sign intermediate CAs, sign CRLs, or execute approved administrative tasks.
- Not used for routine issuance of end-entity certificates.
- Backed up under controlled HSM backup procedures with tested recovery.

Offline does not mean zero risk. Devices, backups, smart cards, tokens, physical copies, ceremony documentation, and custodian privileges all need protection. An offline root CA whose backup key is uncontrolled can still be compromised.

## 7. Intermediate CAs and Constraining Issuance Authority

Intermediate CAs help separate purposes, environments, regions, organizations, or subject types. For example, separate intermediates can exist for TLS servers, client authentication, user identities, code signing, and IoT devices.

Separating CAs reduces blast radius. If a CA dedicated to issuing IoT device certificates is compromised, the organization can focus remediation on that branch. However, if the same root trusts all branches, relying parties must still verify purpose and policy to prevent certificates from an inappropriate branch from being misused.

Key extensions for constraining a CA include:

- `basicConstraints` with `CA:TRUE` to identify a CA certificate.
- `pathLenConstraint` to limit the number of intermediate CAs allowed beneath that CA.
- `keyUsage` containing `keyCertSign` and typically `cRLSign` for a CA signing key.
- `nameConstraints` to limit the subject namespaces or names permitted for issuance.
- Certificate Policies to express policy OIDs and certificate scope.

Relying parties must actually enforce the constraints. A CA issuing a certificate with an extension does not mean every client handles that extension identically. Compatibility and target platform requirements must be verified.

## 8. Cross-Signing and Multiple Trust Anchors

Cross-signing occurs when a CA certificate is signed by another CA, typically to extend trust-path construction across systems with different trust anchors. A CA may have multiple certificates representing the same public key or subject but with different issuers and chain paths.

Cross-signing is useful during root transitions, bridging two PKIs, or supporting devices with differing trust stores. However, it complicates path building: clients may select different chains depending on trust stores, available certificates, and path-building algorithms.

When designing cross-signing, clearly define:

- Which trust anchors are supported and for how long.
- Which chains relying parties may build.
- Whether constraints and policies of both branches are compatible.
- When to stop issuing or serving cross-certificates.
- How to phase out old trust and handle un-updated clients.

Cross-signing should not be viewed as a simple way to "extend" an old root. A trust anchor transition plan and path-validation testing across representative clients are required.

## 9. CA Private Keys vs. Subject Private Keys

These two types of private keys differ in purpose and impact scope.

| Attribute | CA Private Key | Subject Private Key |
|---|---|---|
| Purpose | Signs certificates or CRLs per granted authority | TLS, digital signing, client authentication, encryption, or profile-permitted purpose |
| Impact scope | Can affect many certificates and many subjects | Usually affects one subject or a group of workloads |
| Where protected | HSM/CA service with high-privilege controls | HSM, TPM, secure enclave, keystore, or appropriate secret store |
| Key generation | Typically inside an HSM via ceremony | Should be generated near the subject or inside a key-protecting device |
| Export | Typically prohibited or requires strict backup ceremony | Depends on use case; prefer non-exportable if export is unnecessary |
| On compromise | May require suspending CA, revoking CA certificate, and replacing entire branch | Revoke subject certificate and issue new key pair/certificate |

A CSR contains the subject's public key and a signature generated with the corresponding private key to prove possession. A CSR does not send the private key to the CA. If a workflow asks the sender to upload a private key to the CA to obtain a certificate, that is a high-risk design that needs review.

## 10. Managing CA Signing Keys in an HSM

A CA's private key is a high-value asset because it can create certificates accepted by relying parties. Organizations typically place CA signing keys inside an HSM to perform signing within a hardware protection boundary, reduce the possibility of exporting key bytes, and enforce independent access controls.

Controls typically include:

- Generating key pairs inside the HSM; private keys never leave the protected boundary.
- Role-based access separation: CA operator, security officer, auditor, and custodian.
- Dual control or quorum for sensitive actions like activate, backup, restore, and destroy.
- PINs, tokens, smart cards, or shares distributed under custody procedures.
- Restricting permitted key usage and signing algorithms.
- Controlling network connectivity, HSM administration, firmware, and configuration updates.
- Auditing each signing operation, login, policy change, and backup.
- Testing DR and recovery in a controlled environment.

An HSM does not automatically guarantee the entire CA is secure. If the CA application can ask the HSM to sign arbitrary content without checking approvals, an attacker could abuse it as a signing oracle even without extracting the private key. Therefore, protect the policy engine, RA, CA database, templates, APIs, and approval workflows as well.

## 11. Certificate Signing Request (CSR)

A CSR is a certificate issuance request, typically in PKCS #10 format. It contains the subject name, public key, and optionally requested attributes or extensions. The CSR is signed using the private key corresponding to the public key in the request.

The CSR signature allows the CA to verify that the requester had permission to use the corresponding private key when generating the CSR. It does not prove that the requester owns the domain, is an employee of the organization, or is authorized to receive a certificate for the requested name.

The CA must validate CSR contents against the profile. Requester-supplied fields such as Subject, SAN, EKU, Basic Constraints, or policy OIDs must not be accepted automatically. The CA needs to apply centrally governed profiles and place only verified, permitted attributes into the certificate.

For example, a CSR for `api.example.internal` may contain that SAN. The RA must verify that the requester has authority to manage that domain or corresponding service. Otherwise, an attacker could generate a cryptographically valid CSR requesting a certificate for a hostname outside their control.

## 12. Verifying Identity and Request Authorization

Verification depth depends on certificate type. A public CA issuing TLS for domains may need to verify domain control under current rules. An enterprise CA issuing certificates to employees must verify identity via HR/IAM and employment status. A device CA may rely on manufacturing workflows, device attestation, or enrollment tokens.

Questions an RA must answer:

1. Who is the requester and by what mechanism were they authenticated?
2. Is the requester authorized to request a certificate for this subject/SAN/serial/asset?
3. Is the verification evidence still valid and auditable?
4. Does the requested profile match the intended usage?
5. Is there approval from the owner or security approver?
6. Does the request show anomalies such as wildcards, out-of-namespace SANs, overly long validity, or weak keys?

Do not use a single verification level for every certificate. Internal server certificates, mTLS clients, code signing, and user authentication have different threat models.

## 13. End-to-End Issuance Workflow

```mermaid
sequenceDiagram
    participant S as Subscriber
    participant RA as RA / Enrollment
    participant CA as Issuing CA
    participant H as HSM
    participant Repo as Repository
    participant RP as Relying Party
    S->>S: Generate key pair and CSR
    S->>RA: Submit CSR + enrollment info
    RA->>RA: Authenticate requester, check authorization and profile
    RA-->>CA: Approved request
    CA->>CA: Check policy, template, serial, and extensions
    CA->>H: Request signing of TBSCertificate
    H-->>CA: CA signature
    CA->>Repo: Publish certificate
    CA->>Repo: Publish CRL / OCSP info
    Repo-->>S: Return certificate and chain
    S->>RP: Present certificate in protocol
    RP->>RP: Build chain and check policy
```

The workflow can be automated or require manual approval. Even when automated, identity verification, authorization, profile selection, and issuance policy steps must still be enforced. Automation only reduces manual effort; it does not reduce the CA's responsibility.

### Step 1: Generate Key Pair and CSR

The subject generates a key pair in a suitable environment. For TLS servers, the private key may reside in an HSM, TPM, keystore, or workload platform. The CSR contains the public key and proposed issuance details.

### Step 2: Authenticate the Requester

The enrollment endpoint authenticates the requester's identity via account, workload identity, device identity, or policy-defined mechanism. Do not treat knowing an enrollment URL as proof of authorization to issue certificates.

### Step 3: Verify Subject and Namespace

The RA checks authorization to use the requested DNS name, user identity, device ID, email, or attribute. For multi-valued SANs, verify each value or apply a policy proving the requester controls the entire namespace.

### Step 4: Select Certificate Profile

The CA selects a profile based on purpose, subject type, algorithm, key size, validity period, and extensions. The requester must not self-escalate privileges by requesting `CA:TRUE`, `codeSigning`, or another EKU.

### Step 5: Validate and Sign

The CA checks approval, serial number, validity, issuer, extensions, and algorithm. The CA constructs TBSCertificate and requests the HSM to sign with the CA private key.

### Step 6: Store and Publish

The CA stores the certificate and metadata in its database/repository, updates serial state, and provides the chain, CRL distribution point, or OCSP responder URL per profile.

### Step 7: Return Result and Audit

The subscriber receives the certificate, chain, and required details. The CA logs an audit event linking request ID, requester, approver, profile, serial, issuer, timestamp, and signing outcome.

## 14. Basic Structure of an X.509 Certificate

An X.509 v3 certificate consists of `TBSCertificate` (to-be-signed certificate), signature algorithm, and digital signature. Key fields:

| Field | Meaning |
|---|---|
| Version | Structure version; certificates with extensions typically use v3 |
| Serial Number | Unique identifier within the issuer's scope per applicable profile/standard requirements |
| Signature Algorithm | Algorithm used by the CA to sign the certificate |
| Issuer | Distinguished Name of the issuing CA |
| Validity | Not Before and Not After |
| Subject | Distinguished Name of the subject; for TLS, SAN is the key place to determine hostname |
| Subject Public Key Info | Algorithm and public key of the subject |
| Extensions | Basic Constraints, Key Usage, EKU, SAN, policies, AIA, CRL DP, and other extensions |
| Signature Value | CA's signature over TBSCertificate |

The relying party verifies the signature over TBSCertificate using the issuer's public key. Extensions or certificate fields must not be modified after signing; changing contents requires issuing a new certificate.

## 15. Basic Constraints and Distinguishing CA Certificates from Leaf Certificates

`Basic Constraints` is an essential extension determining whether a certificate can be used as a CA.

- `CA:TRUE`: the certificate can represent a CA, and the subject key may be allowed to sign other certificates if other conditions permit.
- `CA:FALSE` or lacking CA capability per profile: an end-entity certificate not permitted to act as a CA.
- `pathLenConstraint`: limits the number of intermediate CA certificates allowed to appear beneath that CA in a certification path.

Relying parties must check Basic Constraints when building paths. A leaf certificate must not become a CA simply because a requester placed `CA:TRUE` in a CSR. The CA profile must control this field and not let the subject choose it.

Illustrative example of an intermediate CA certificate:

```text
X509v3 Basic Constraints: critical
    CA:TRUE, pathlen:0
X509v3 Key Usage: critical
    Certificate Sign, CRL Sign
```

`pathlen:0` restricts having additional non-self-issued intermediate CAs beneath that CA under path validation rules. Read the exact semantics of pathLenConstraint in the standard and library being used; do not oversimplify it as "cannot sign leaf certificates."

## 16. Key Usage and Extended Key Usage

`Key Usage` restricts the cryptographic operations the public key in the certificate may perform. Common bits include `digitalSignature`, `contentCommitment` (historically often seen as nonRepudiation), `keyEncipherment`, `dataEncipherment`, `keyAgreement`, `keyCertSign`, and `cRLSign`.

`Extended Key Usage` (EKU) specifies higher-level purposes, such as:

- `serverAuth`: TLS server authentication.
- `clientAuth`: TLS client authentication.
- `codeSigning`: code signing.
- `emailProtection`: email protection.
- `timeStamping`: timestamp service signing.
- `OCSPSigning`: OCSP response signing under corresponding conditions.

CA certificates typically require `keyCertSign`, and may require `cRLSign` if the same key signs CRLs. A TLS server leaf certificate typically has `digitalSignature` and EKU `serverAuth`; exact choices depend on TLS version, cipher suite, profile, and platform. Do not grant overly broad EKUs if a subject only needs one purpose.

Relying parties must verify certificate purpose. A certificate valid for `clientAuth` is not implicitly accepted for `serverAuth`. A certificate with a valid CA signature but the wrong EKU must still be rejected for that use case.

## 17. Subject Alternative Name and TLS Identity

`Subject Alternative Name` (SAN) holds subject identifiers such as DNS names, IP addresses, URIs, or emails depending on profile. For modern TLS, clients verify hostnames based on SAN according to protocol and platform rules; one should not rely on Common Name as a fallback.

Example SAN:

```text
X509v3 Subject Alternative Name:
    DNS:api.example.internal,
    DNS:api-v2.example.internal
```

Wildcards like `*.example.com` only satisfy specific hostname rules and do not mean representing arbitrary subdomains at any depth. The CA must verify domain control and restrict wildcards per policy. URI or IP SANs also require verification according to the respective identifier type.

Hostname validation is a separate step from certificate path validation. A chain may be valid while the certificate does not contain the hostname the client is accessing. The relying party must check both.

## 18. Name Constraints and Certificate Policies

`Name Constraints` allows a CA to restrict the namespaces a subordinate CA or subject may use—for instance, restricting a branch to issuing only for an internal DNS suffix or a set of email domains. This is an important restriction layer in hierarchical PKIs.

`Certificate Policies` holds policy identifiers (OIDs) expressing the conditions or type of certificate issued. Policies can distinguish certificates for users, servers, devices, or assurance levels. Relying parties need appropriate policy logic; simply seeing an OID does not automatically mean full checks were performed.

Some extensions can be marked critical. If a relying party does not understand or cannot process a critical extension, it must reject the certificate under X.509/PKIX rules. CAs should avoid issuing critical extensions beyond what target clients support.

## 19. Serial Number, Validity, and Signing Algorithms

Serial numbers distinguish certificates within an issuer's scope. The CA must manage serials to avoid duplicates, prevent rollback upon restore, and satisfy applicable profile/standard rules. Serials should not contain personal information or sensitive business data.

Validity consists of `Not Before` and `Not After`. Lifetimes should match purpose, risk, automated renewal capability, and policy. Overly long certificates extend how long a key or identity can be abused; overly short certificates can cause outages if automation or renewal is unreliable.

Signature algorithms and key sizes must meet current baselines. Avoid deprecated algorithms or weak parameters; algorithm agility plans must account for CA keys, subject keys, client compatibility, HSM support, and transition time. Do not update algorithms only on leaf certificates while overlooking the CA chain or trust stores.

## 20. Building and Validating Certificate Paths

A relying party typically receives a leaf certificate and may receive several intermediate certificates. It builds a certification path from the leaf to a trust anchor it already trusts. Trust anchors are normally configured out-of-band via trust stores, MDM, OS images, firmware, or application configuration.

```mermaid
flowchart TD
    L[Leaf certificate] --> I[Intermediate certificate]
    I --> R[Root certificate]
    R --> T[Trust anchor installed in trust store]
    L --> V[Path validation]
    I --> V
    T --> V
    V --> C{Signatures, validity, constraints,\npurpose, and policy valid?}
    C -->|Yes| A[Proceed to hostname / identity check]
    C -->|No| D[Reject]
```

The path validation process typically checks:

1. Signature of every certificate in the path.
2. Validity periods of certificates.
3. Basic Constraints and path length of CA certificates.
4. Key Usage, EKU, and purpose of the target certificate.
5. Name Constraints and Certificate Policies if applicable.
6. Whether critical extensions are processed.
7. Whether algorithms and key strengths meet security policy.
8. Revocation status per relying party policy and capability.
9. Whether the final trust anchor is in an accepted trust store.

A trust anchor is a local trust configuration; a root certificate's self-signature does not by itself create trust. A self-signed root certificate that is not installed as a trust anchor will not be automatically trusted by clients.

## 21. Path Building vs. Path Validation

Path building is the process of finding a chain of certificates connecting the leaf to a trust anchor. Path validation is the process of checking the discovered chain against PKIX rules and policy.

Path building may use issuer/subject names, Authority Key Identifier (AKI), Subject Key Identifier (SKI), AIA issuer URLs, caches, or supplied intermediates. A leaf may have multiple possible chains due to cross-signing or multiple trust anchors.

Do not confuse "a chain was found" with "the chain is valid." A path can be built yet fail due to expired certificates, CA constraints, EKU, policy, or an unaccepted trust anchor. Conversely, missing intermediates can prevent clients from building a chain even when the right root is already in the trust store.

## 22. Certificate Revocation: CRL and OCSP

A certificate can be revoked before `Not After` if its private key is compromised, the subject loses authorization, domain ownership changes, a device is lost, or the certificate was misissued. The CA must publish revocation status per profile and relying party capabilities.

**Certificate Revocation List (CRL)** is a CA-signed list containing serial numbers of revoked certificates along with timestamps and formatted reasons. A CRL has an update window and may have delta CRLs to reduce transfer size. Relying parties download the CRL and verify its signature, validity, and issuer before use.

**Online Certificate Status Protocol (OCSP)** allows a client to query the status of a specific certificate. The responder returns values such as `good`, `revoked`, or `unknown` per protocol semantics. Responses must be checked for signature and freshness; `good` should not be construed as certifying that all other certificate attributes are valid.

| Mechanism | Advantages | Limitations |
|---|---|---|
| CRL | Can be cached and checked offline within validity | Large lists, update latency, requires downloading and managing freshness |
| Delta CRL | Reduces transfer when only changes occur | Clients and CAs must properly support base/delta relationship |
| OCSP | Per-certificate status lookup | Depends on responder, latency, privacy, and caching |
| OCSP stapling | Server attaches OCSP response in TLS handshake | Must refresh responses on time; clients still enforce their own policy |

Handling revocation errors must be explicitly decided. Fail-open can maintain availability when a responder fails but risks accepting revoked certificates. Fail-closed reduces the risk of accepting revoked certificates but can cause outages when CRL/OCSP is unreachable. Policy must reflect risk level, certificate type, and caching capabilities.

## 23. Revocation Reasons and Revocation Workflow

Common reasons include:

- Private key compromised or suspected exposed.
- Subject no longer controls the domain, account, device, or asset.
- Certificate issued with wrong subject, SAN, EKU, or policy.
- Device lost, employee departed, or workload decommissioned.
- CA key or intermediate CA compromised.
- Algorithm, policy, or compliance requirement changes.

The revocation workflow must verify requester authorization, confirm serial/issuer, classify reason, update the CA database, issue a new CRL/OCSP status, publish status, notify owners, and monitor critical relying parties. For key compromise, handle a new key and reissue the certificate; merely revoking the certificate does not delete copies of the private key that were copied.

Do not use the exact same simple workflow for leaf certificates and CA certificates. Revoking an intermediate can affect all certificates beneath it. Revoking a root or changing trust anchors requires a plan to distribute new trust to relying parties.

## 24. CA Key Compromise

If an issuing CA's private key is compromised, an attacker can sign forged certificates within the scope accepted from that CA by relying parties. Treat this as a severe PKI incident, even before forged certificates are observed.

General response steps:

1. Activate incident response and isolate the at-risk CA service, HSM session, or management path.
2. Halt automated issuance; preserve audit logs, CA database, HSM events, and system evidence.
3. Identify the CA's key ID, certificate, time of compromise, affected namespace scope, and relying parties.
4. Revoke the intermediate/issuing CA certificate through the parent CA and publish appropriate status.
5. Generate a new CA key inside an HSM, approve ceremony, and issue a new CA certificate.
6. Reissue legitimate leaf certificates; eliminate forged or potentially affected certificates.
7. Update trust stores, chains, CRL/OCSP, monitoring, and automation.
8. Evaluate signatures or authentications that occurred during the compromise window.

If a root key is compromised, the remediation scope is far larger: the organization must establish a new root trust, distribute the new trust anchor via trusted channels, migrate intermediate and leaf certificates, and remove the old root from trust stores per plan. One cannot simply issue a new root certificate and assume all clients will automatically trust it.

## 25. Rollover of CA Certificates and CA Signing Keys

Rollover may replace the CA's certificate, replace the CA's key pair, or both. These are distinct scenarios:

- **Renew CA certificate with same key pair:** public key does not change; issuer or validity of the CA certificate may change. Must check chain, serial, constraints, and policy.
- **Replace CA key pair:** both public key and private key change; requires creating a new CA certificate, updating chains, and handling dependent certificates.
- **Cross-signing:** a new CA or new key may be signed by the old root during a transition phase to support clients that have not yet updated trust.
- **Root rollover:** requires updating trust anchors across devices, operating systems, browsers, applications, and embedded devices.

A rollover plan should include a controlled overlap period, distributing the new chain, testing path building, switching the issuing CA, halting issuance with the old key, handling still-valid certificates, and finally removing old trust. Do not destroy the old CA key while it is still needed to sign CRLs, support old chains, or cover still-dependent certificates.

## 26. CA Database, Backup, and Recovery

The CA database typically stores serial numbers, issued certificates, revocation status, requests, templates/profiles, audit logs, and operational info. The CA private key may reside in a separate HSM while the database resides on another server or storage system.

Recovering a CA requires consistency across the CA key, database, serial state, CRL/OCSP state, policy config, and certificate chains. If an old database is restored, the CA could reuse serials, forget revoked states, or issue certificates under altered profiles.

Backup controls should include:

- Encrypting backups and separating read, write, delete, and restore permissions.
- HSM backup or key wrapping per vendor procedures.
- Quorum/split knowledge for sensitive material or recovery tokens.
- Copies independent from production CAs and production administrative privileges.
- Manifest, integrity checks, timestamps, software versions, and configuration.
- Periodic restore drills in isolated environments.
- Anti-rollback protection for serials, revocation state, and policies.
- Controlled backup destruction when a CA key reaches end-of-life.

Do not back up CA private keys by exporting plaintext files. If architecture requires key backup/restore, use HSM-supported secure backup functions and govern ceremonies by policy.

## 27. Certificate Lifecycle and Automation

Certificates must be managed from request through expiration or revocation. A sound inventory must know which certificates exist, who the owner is, which endpoint they sit on, which CA issued them, which key they use, when they expire, and their revocation status.

Automation may use ACME for certain TLS use cases, SCEP or EST for device enrollment, internal APIs, or specialized enrollment protocols. A protocol is only a request channel; authorization and validation must still be governed by policy.

Helpful practices:

- Prefer short certificate lifetimes matching automation capabilities.
- Automate alerts ahead of expiry by owner and service.
- Renew sufficiently ahead of expiry to handle failures, without granting enrollment credentials unlimited permissions.
- Generate new private keys when required by policy or suspected compromise.
- Track ownerless certificates, orphaned certificates, and certificates using wrong profiles.
- Automatically revoke when an identity or asset is decommissioned per policy.
- Never write private keys, enrollment secrets, or tokens into logs.

ACME does not mean anyone can obtain a certificate. The CA must verify domain control or corresponding authorization, and enforce order, rate, account, and challenge limits per policy.

## 28. Certificate Transparency and Public CAs

Certificate Transparency (CT) is a mechanism for publicly recording issued TLS certificates in append-only logs to help detect misissuance or unexpected issuance. In the Web PKI ecosystem, an SCT (Signed Certificate Timestamp) is proof that a log accepted the certificate under applicable CT rules.

CT increases observability and detection of anomalous issuance. Domain owners can monitor certificates containing their domains and investigate unexpected certificates.

CT does not replace identity verification, path validation, or revocation. A certificate with a valid SCT must still be checked for chain, hostname, validity, EKU, and revocation status. Nor is CT a mechanism for protecting a CA's private key.

Public CAs operate under applicable baseline requirements, root program requirements, and ecosystem rules. Internal CAs are not implicitly bound to the exact same rulebook, yet still require clear policies, audits, security controls, and trust governance.

## 29. Public PKI vs. Private PKI

| Criterion | Public PKI | Private / Enterprise PKI |
|---|---|---|
| Trust anchor | Distributed via root programs, OS, or browsers | Installed via MDM, images, agents, or application config |
| Audience | Websites/services needing trust from broad public clients | Internal employees, workloads, devices, and services |
| Verification | Per public CA requirements and certificate type | Per internal policy, identity sources, and asset inventory |
| Revocation | CRL/OCSP/CT and public client behaviors | May use CRL/OCSP or internal mechanisms; clients must be configured |
| Risk | Broad blast radius, diverse ecosystem | Trust distribution and operations depend on the organization |
| Governance | Root programs, audits, and industry requirements | Internal policies, owners, security/compliance, and auditing |

Private PKI does not mean skipping security. If an internal root certificate is widely installed on workstations, it could allow TLS inspection or issuing certificates for internal namespaces. Root keys and intermediate keys must be protected commensurate with their impact.

## 30. Example: Deploying an Internal CA for mTLS

An enterprise wants microservices to mutually authenticate using mutual TLS. Each workload needs a certificate with a URI SAN representing service identity, `clientAuth` and `serverAuth` EKUs as required, and a short lifetime.

A reasonable architecture might be:

1. Offline Root CA kept in an HSM and signing only intermediates.
2. Intermediate CA dedicated to workload identity.
3. Enrollment service authenticating workloads via cloud/workload identity or orchestrator identity.
4. RA verifying service namespace, environment, owner, and workload authorization.
5. CA profile setting URI SAN, EKU, Key Usage, and validity centrally; requesters cannot self-elevate via CSR extensions.
6. Private keys generated inside the workload or an appropriate TPM/HSM, never sent to the CA.
7. Certificates distributed to workloads and automatically renewed prior to expiry.
8. Service mesh or application verifying chain, URI SAN, EKU, expiry, and peer policy.
9. When a workload is decommissioned or identity is compromised, the certificate is revoked or blocked via supported mechanisms.

The key point is that certificates are only one part of authentication. Service authorization must still check identity and business permissions. A valid certificate should not automatically allow a service to call every API.

## 31. Example Certificate Inspection with OpenSSL

The following commands inspect certificate, CSR, and CRL details and verify chains. Replace paths and hostnames with data from your test environment.

```bash
# View CSR contents and requested public key
openssl req -in service.csr -noout -text -verify

# View subject, issuer, serial, validity, and extensions of a certificate
openssl x509 -in service.pem -noout -subject -issuer -serial -dates -text

# Verify a leaf certificate against a supplied root CA and intermediate
openssl verify -CAfile root-ca.pem -untrusted intermediate-ca.pem service.pem

# View a CRL and update timestamps
openssl crl -in issuer.crl -noout -issuer -lastupdate -nextupdate -text
```

`openssl verify` validates the path per the provided configuration; the command does not replace hostname verification in TLS applications. Use hostname/purpose flags appropriate to your OpenSSL version or perform hostname verification in the actual client. When testing production, use the same trust store and revocation policy as the application environment.

## 32. Java 17 Example: Validating a Certification Path

The following example illustrates validating an X.509 path containing a leaf and an intermediate certificate against a root certificate configured as a trust anchor. The trust anchor must not be included in the certification path list.

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.cert.CertPath;
import java.security.cert.CertPathValidator;
import java.security.cert.CertificateFactory;
import java.security.cert.PKIXParameters;
import java.security.cert.TrustAnchor;
import java.security.cert.X509Certificate;
import java.util.List;
import java.util.Set;

public final class CertificatePathCheck {
    private CertificatePathCheck() {}

    public static void main(String[] args) throws Exception {
        X509Certificate leaf = readCertificate(Path.of("service.pem"));
        X509Certificate intermediate = readCertificate(
                Path.of("intermediate-ca.pem"));
        X509Certificate root = readCertificate(Path.of("root-ca.pem"));

        CertificateFactory factory = CertificateFactory.getInstance("X.509");
        CertPath path = factory.generateCertPath(List.of(leaf, intermediate));

        TrustAnchor trustAnchor = new TrustAnchor(root, null);
        PKIXParameters parameters = new PKIXParameters(Set.of(trustAnchor));

        // Demo only: revocation is disabled here and must be configured separately.
        parameters.setRevocationEnabled(false);

        CertPathValidator validator = CertPathValidator.getInstance("PKIX");
        validator.validate(path, parameters);
        System.out.println("Certificate path passed PKIX validation");
    }

    private static X509Certificate readCertificate(Path path) throws Exception {
        CertificateFactory factory = CertificateFactory.getInstance("X.509");
        try (InputStream input = Files.newInputStream(path)) {
            return (X509Certificate) factory.generateCertificate(input);
        }
    }
}
```

This example demonstrates PKIX path validation only. Real applications must add:

- Revocation checking with CRL/OCSP and an appropriate fail-open/fail-closed policy.
- Hostname verification for TLS servers or URI SAN/identity checking for workloads.
- Purpose/EKU appropriate to the protocol.
- Algorithm constraints and governed, securely updated trust stores.
- Handling certificate chains missing intermediates or having multiple candidate paths.
- Checking CRL/OCSP freshness and handling network errors.

Do not disable revocation in production simply because the example uses `setRevocationEnabled(false)`. Configure `PKIXRevocationChecker` or the platform equivalent, and properly test behavior when responders are unavailable.

## 33. Protecting the CA Service and Enrollment Endpoint

The CA application has permission to ask the HSM to sign, so compromising the CA service can lead to unauthorized certificate issuance without extracting the private key. Protection must cover the entire control plane:

- Strong authentication for operators, RAs, and enrollment clients.
- Authorization by profile, namespace, tenant, environment, and owner.
- Independent approval for sensitive certificates such as code signing, user authentication, or CA certificates.
- Blocking CSRs from self-specifying privileged extensions or out-of-scope subjects.
- Rate limiting, anomaly detection, and replay protection on enrollment requests.
- Isolating the CA service, database, HSM network, and management plane.
- Hardening OS, runtime, dependencies, secrets, and deployment pipelines.
- Managing templates/profiles under change control and independent review.
- Never allowing developers or ordinary workloads permission to sign directly with CA keys.

A CA with an HSM whose enrollment API is compromised can still issue forged certificates. Therefore, input controls and policy enforcement are as important as cryptographic key protection.

## 34. Auditing, Monitoring, and Operations

The CA needs sufficient auditing to reconstruct an issuance or revocation decision. Events should include:

- Enrollment request ID, requester identity, and request source.
- Verification evidence and RA approval outcome.
- Certificate profile, subject/SAN, issuer, serial, validity, and fingerprint.
- HSM key ID, signing operation ID, and operator if manual action occurred.
- Certificate issue, renew, revoke, CRL publish, and OCSP responder events.
- Changes to templates, policies, trust stores, access policies, and CA configuration.
- Backup, restore, failover, rollover, and ceremony events.
- Anomalous, rejected, or rate-limited requests.

Do not log private keys, CSR secrets, enrollment tokens, passwords, or unnecessary sensitive data in audit logs. Logs must be protected from unauthorized modification/deletion, time-synchronized, and retained per policy. If the CA is compromised, the audit trail must remain independent of the affected system.

Useful metrics include certificates nearing expiry, issuance/revocation rates, rejected requests, CRL age, OCSP availability/latency, HSM signing failures, profile change counts, and ownerless certificate counts. Alerts should route to owners capable of acting, rather than sending generic warnings.

## 35. Common Mistakes

1. **Treating CSR signature as identity verification.** It only proves possession of the corresponding private key, not ownership of a domain or identity.
2. **Using a root CA to issue leaf certificates daily.** Increases exposure and risk to the trust anchor.
3. **Allowing requesters to freely choose extensions.** Can result in issuing wrong EKUs, SANs, or `CA:TRUE`.
4. **Not separating RA and CA when independent control is needed.** One person could self-verify and self-issue sensitive certificates.
5. **Believing an HSM alone prevents all unauthorized issuance.** The CA service can still be abused as a signing oracle.
6. **Checking only chain signatures.** You must also check validity, constraints, purpose, hostname, policy, and revocation.
7. **Confusing a self-signed root with a trust anchor.** A trust anchor must be configured as trusted by the relying party.
8. **Failing to manage intermediate certificates.** Forgotten intermediates might remain valid or hold unexpected issuance authority.
9. **Ignoring CRL/OCSP freshness.** Clients may use stale status or fail to handle unknown status.
10. **Not testing trust stores during rollover.** Some clients might keep choosing the old chain or fail to trust the new root.
11. **Restoring an old CA database without reconciling serials and revocation state.** Can issue duplicate serials or resurrect revoked certificates.
12. **Using long certificate lifetimes without an inventory.** The organization loses track of which certificates are active and who is accountable.
13. **Failing to distinguish revoking a leaf vs. a CA.** Revoking a CA can affect an entire certificate branch.
14. **Treating CT as a revocation mechanism.** CT helps detect issuance; it does not automatically invalidate certificates.

## 36. CA Design and Operations Checklist

### Architecture and Governance

- [ ] Clearly define root, intermediate, issuing CAs, and the purpose of each branch.
- [ ] Maintain a Certificate Policy (CP) and Certification Practice Statement (CPS) or equivalent documentation.
- [ ] Define roles for CA, RA, subscriber, owner, relying party, operator, and auditor.
- [ ] Constrain namespaces, purposes, path lengths, and certificate profiles.
- [ ] Separate production, test, and use cases with differing trust levels.

### Key Protection

- [ ] CA private keys are generated and protected in an HSM or appropriate boundary.
- [ ] Root key is kept offline or activated only per ceremony.
- [ ] Dual control/quorum is enforced for sensitive operations.
- [ ] Key backup/restore follows secure HSM procedures.
- [ ] Controls cover operators, custodians, firmware, networks, and the management plane.

### Issuance and Validation

- [ ] CSR signatures are verified but not treated as identity proof.
- [ ] RA verifies the requester and authorization for subject/SAN.
- [ ] Profiles centrally enforce extensions, EKU, Key Usage, validity, and algorithms.
- [ ] Serial numbers are unique and immune to rollback.
- [ ] Relying parties validate path, trust anchor, hostname/identity, purpose, and policy.
- [ ] Critical extensions and name constraints are handled properly.

### Revocation and Lifecycle

- [ ] Workflows exist for revocation, CRL, OCSP, and freshness monitoring.
- [ ] Plans exist for renewal, key rotation, CA rollover, and trust anchor distribution.
- [ ] Inventory tracks certificates, owners, endpoints, and expirations.
- [ ] Incident runbooks exist for leaf key, intermediate key, and root key compromises.
- [ ] Backup/restore drills, audit retention, and anti-rollback controls are in place.

## 37. Self-Check Questions

**1. What does a CA attest when signing a certificate?**

The CA signs to attest the certificate contents under its policy, binding the public key to the verified subject/attributes. The signature does not prove all behaviors of the subject are trustworthy.

**2. Does a CSR signature prove the requester owns the domain?**

No. It proves the requester can use the private key corresponding to the public key in the CSR. Domain control must be verified separately.

**3. Why is a root CA usually offline?**

The root key is the trust anchor of the PKI branch. Reducing usage frequency and keeping it offline shrinks the attack surface and impact of compromise.

**4. What benefits do intermediate CAs provide?**

They separate issuance purposes and scopes, enable daily operations without frequently touching the root key, and limit blast radius.

**5. Does an HSM guarantee the CA cannot issue unauthorized certificates?**

No. The HSM protects key material and cryptographic operations; enrollment, RA, authorization, and CA policies can still be abused.

**6. What does `Basic Constraints CA:TRUE` mean?**

It marks the certificate as having a CA role. Relying parties must still check key usage, path constraints, and other PKIX conditions.

**7. What does `pathLenConstraint:0` mean?**

It limits the number of non-self-issued intermediate CAs allowed beneath that CA in a certification path; the CA can still sign end-entity certificates.

**8. How do Key Usage and EKU differ?**

Key Usage restricts cryptographic operations at the bit level; EKU specifies application purposes such as serverAuth, clientAuth, or codeSigning.

**9. Why is SAN important for TLS?**

Clients use SAN to check hostnames or identifiers per current rules. A valid chain whose SAN does not match must still be rejected.

**10. Must a trust anchor be a self-signed root certificate?**

Not necessarily. A trust anchor is trust information configured out-of-band; self-signed roots are commonly used, yet self-signing does not create trust on its own.

**11. How do path building and path validation differ?**

Path building locates a certificate chain leading to a trust anchor. Path validation checks that chain for signatures, validity, constraints, purpose, policy, and other rules.

**12. How do CRL and OCSP differ?**

A CRL is a CA-signed list of revoked certificates; OCSP is a protocol for querying the status of a specific certificate.

**13. Does OCSP returning `good` guarantee the certificate is trusted?**

No. It only provides revocation status per responder semantics; clients must still check chain, hostname, purpose, and policy.

**14. If an intermediate CA is compromised, what must be done?**

Halt issuance, preserve evidence, revoke the intermediate via the parent CA, replace the key/CA certificate, reissue affected leaf certificates, and update relying parties.

**15. How does root key compromise differ from intermediate compromise?**

A root key can undermine the trust anchor of the entire branch. Recovery typically requires a new root and distributing the new trust anchor to dependent clients.

**16. What data must CA database backups protect?**

Serials, certificate issuance records, revocation states, requests, policies/profiles, audits, and operational metadata. Must prevent rollback and reconcile with HSM keys.

**17. What does cross-signing help with and what does it complicate?**

It helps bridge trust between PKIs or transition roots, but complicates path building and trust-store compatibility.

**18. Can Certificate Transparency replace revocation?**

No. CT helps detect issued certificates; CRL/OCSP and relying party policies handle revocation status.

**19. During CA rollover, why must clients be tested?**

Clients differ in trust stores, path building, and extension handling. Without testing, some clients may fail to build the new chain or continue trusting the old chain.

**20. Does a valid certificate mean a service is permitted to call every API?**

No. A certificate authenticates public key/identity per PKI. Business authorization must still check service identity, roles, scopes, and separate policies.

## 38. Conclusion

A Certificate Authority is the component that signs and issues certificates in a PKI, binding public keys to identities or attributes verified under policy. Certificate trustworthiness depends on how the CA verifies requests, how CA private keys are protected, how profiles are constrained, and how relying parties validate chains, purpose, identity, and revocation status.

A secure PKI requires properly tiered roots and intermediates, CA keys protected by HSMs and multi-person controls, clear RA workflows, inventoried certificate lifecycles, functional revocation, tested backups/rollovers, and controlled trust anchor distribution. When these pieces operate in sync, certificates form a reliable foundation for TLS, workload authentication, digital signatures, and public-key systems.
