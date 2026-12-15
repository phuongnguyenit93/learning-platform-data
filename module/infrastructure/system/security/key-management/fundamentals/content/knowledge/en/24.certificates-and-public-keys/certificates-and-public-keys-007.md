# Certificate Issuance

Certificate issuance is the process by which a Certificate Authority (CA) verifies a request, enforces policy, and uses the CA's private key to sign a public key certificate. The issued certificate binds a public key to a specific identity, validity period, and scope of use. This workflow is a core part of PKI (Public Key Infrastructure), supporting TLS, device authentication, mTLS, code signing, document signing, and many identity management systems.

A certificate with a valid signature can still be misissued if the CA fails to properly verify identity, fails to check authorization to request a SAN, or copies extensions from a CSR without applying policy. Therefore, issuance must control three factors: **who is allowed to request**, **which public key is being certified**, and **what the certificate is allowed to be used for**. The subject's private key must be generated and protected under its own lifecycle; the CA only needs the public key and valid proof to issue the certificate.

Within the key management module, issuance connects key-pair generation, storing private keys in KMS/HSM, signing CSRs, governing CA private keys, issuing certificates, deployment, renewal, revocation, and auditing. If a CA signing key is exposed or a CA certifies the wrong identity, the impact can spread across many services and relying parties.

## 1. What Does Certificate Issuance Solve?

Asymmetric cryptography provides a mathematically related public key and private key. A public key can be distributed, yet recipients need to know which identity owns that public key and in what context it may be used. A CA-signed certificate establishes a verifiable binding between the public key and the subject, SAN, validity period, issuer, and extensions.

For example, a service `api.example.com` needs a TLS server certificate. Operations generates a key pair, keeps the private key in an HSM or appropriate key store, and builds a CSR containing the public key and requested domain name. The CA verifies control over `example.com`, confirms the request falls within permitted scope, applies the TLS server profile, creates a certificate with SAN `api.example.com`, and signs it with the intermediate CA private key. Clients can then validate the chain to a configured trust anchor and verify the hostname.

Issuance does not by itself prove that everything in a CSR is true. A signed CSR only proves the request creator controlled the corresponding private key at signing time. The CA must still verify identity and request authorization per policy. For instance, someone could construct a CSR containing `DNS:bank.example`, which does not prove they control that domain or are authorized to receive a certificate for that name.

## 2. Participants

| Component | Role in Issuance | What Must Be Protected |
|---|---|---|
| Subject/requester | Individual, server, workload, device, or organization requesting a certificate | Identity, request authorization, and corresponding private key |
| Key pair | Public key placed in the certificate; private key proves possession and performs operations | Confidentiality, integrity, usage permissions, and version |
| CSR | Contains public key, proposed subject/extensions, and requester signature | Integrity, provenance, and untrusted input handling |
| Registration Authority (RA) | Receives and verifies identity/authorization before the CA signs | Verification workflow, approvals, and audit trail |
| Certificate Authority (CA) | Applies policy, assigns serial, creates and signs certificate | CA signing key, certificate profile, and signing authority |
| HSM/KMS | Protects CA private key or subject private key, executes cryptographic operations | Security boundary, access policy, quorum, and auditing |
| Certificate repository | Distributes certificates, CRLs, or required metadata | Integrity, availability, and write permissions |
| Relying party | Client or service validating the certificate and using the public key | Trust store, path validation, hostname/identity, and revocation policy |
| Inventory/monitoring | Tracks certificates, key references, expiry, owners, and status | Accurate identifiers, auditing, and alerting |

In a small PKI, the RA and CA may be the same system. In enterprise PKIs or public CAs, roles are typically separated so one person cannot self-request, self-verify, self-approve, and self-sign a high-privilege certificate.

## 3. Distinguishing CSR, Certificate, and Private Key

| Object | Contents | Who Creates or Signs? | Security Meaning |
|---|---|---|---|
| Private key | Secret of the key pair | Subject generates inside HSM/KMS or controlled environment | Never sent to CA and never embedded in CSR |
| Public key | Public component of the key pair | Generated alongside the private key | CA certifies this public key after checking the request |
| CSR | Public key, proposed subject/extensions, and proof-of-possession signature | Requester signs with corresponding private key | Untrusted input requiring verification; not proof of CA-verified identity |
| Certificate | Public key, identity, issuer, validity, extensions, and CA signature | CA signs `TBSCertificate` | Verifiable evidence of identity-to-public-key binding under policy |

CSRs commonly use PKCS#10 format. Fields such as Common Name, SAN, or extension requests can be supplied by the requester, yet the CA must enforce a profile and accept only verified values. Do not blindly copy every extension from a CSR into the certificate.

A certificate does not contain a private key. However, a container file may hold both a certificate and a private key, such as certain PKCS#12 files. Classify files by their actual contents, not by extension or filename.

## 4. End-to-End Issuance Workflow

A controlled workflow typically progresses through the following steps:

1. **Generate or select key pair:** determine algorithm, size/parameters, purpose, and where to store the private key.
2. **Generate CSR:** place public key and requested details into the CSR; sign CSR to prove possession.
3. **Intake request:** authenticate requester, generate request ID, and record requested profile.
4. **Verify identity/authorization:** check domain control, organization, user, device, or workload per policy.
5. **Validate CSR:** verify signature, algorithm, public key, subject, SAN, and extension requests.
6. **Approval:** apply RA workflow, dual control, or additional approval for sensitive certificates.
7. **Create certificate:** assign serial, issuer, validity, extensions, and sign `TBSCertificate` with CA private key.
8. **Post-issuance validation:** verify signature, profile, chain, SAN, KU/EKU, validity, and constraints.
9. **Distribution:** return certificate and chain to requester, publish per PKI mechanism, and update inventory.
10. **Deployment/monitoring:** bind certificate to the right private key, test handshake or signature, and track expiry/revocation.

```mermaid
flowchart TD
    A[Requester generates or selects key pair] --> B[Create CSR and sign proof-of-possession]
    B --> C[CA/RA intakes request]
    C --> D[Authenticate requester and request authorization]
    D --> E[Verify CSR signature, public key, and SAN]
    E --> F[Apply certificate profile and approval]
    F --> G[CA builds TBSCertificate]
    G --> H[HSM/KMS signs with CA private key]
    H --> I[Post-issuance certificate validation]
    I --> J[Distribute certificate and chain]
    J --> K[Deploy, inventory, and monitor]
```

If any step fails, the request must stop in the corresponding state and record the reason. Never issue a certificate merely because a requester has API access or the CSR has a valid signature.

## 5. Generating a Subject Key Pair

Before creating a CSR, determine the certificate purpose: TLS server, TLS client, code signing, email protection, document signing, device identity, or an internal use case. Purpose affects algorithm, key usage, extended key usage, validity period, private key protection, and revocation procedures.

### 5.1. Selecting Algorithm and Parameters

CA policy must define accepted algorithms and parameters. Common choices include RSA with adequate key size, ECDSA on approved curves, or EdDSA in environments where the entire CA, client, and protocol stack support it. Do not choose algorithms solely based on what the requester's library defaults to.

Factors to weigh:

- Cryptographic strength over the expected usage lifetime.
- Compatibility with TLS stacks, devices, operating systems, and applications.
- Support across CA, HSM, KMS, and signing libraries.
- Signing/verification performance and handshake or transaction volume.
- Organizational and ecosystem certificate algorithm policies.
- Rotation, backup, recovery, and destruction capabilities for the private key.

Do not use a single fixed size or curve for every use case. The CA profile must specify permitted parameters and timelines for retiring weak algorithms.

### 5.2. Where Should the Private Key Be Generated?

Private keys can be generated inside an HSM, KMS supporting asymmetric keys, TPM, secure element, or protected software depending on requirements. If the private key must be non-exportable, generate it directly inside the security boundary and export only the public key or CSR. Do not generate keys on an uncontrolled machine and import the private key into an HSM if doing so increases copies or violates policy.

For TLS workloads, an HSM/PKCS#11 or an integrated certificate management service can allow the TLS stack to invoke signing operations. Small devices may use a TPM or secure element. Certificate issuance must record the key reference and exportability attribute, never raw private keys in inventory.

### 5.3. Proof of Possession

A CSR typically carries a signature over the request structure using the corresponding private key. The CA verifies that signature to confirm the requester had access to use the private key at CSR generation time. If the signature is invalid, the public key was altered, or the algorithm is unsupported, the request must be rejected.

Proof-of-possession does not prove identity or authorization for a SAN. A valid CSR with `DNS:payments.example.com` still requires verifying domain control or requester authorization before the CA issues the certificate.

## 6. Generating and Validating CSRs

A CSR can contain subject, public key, attributes, and extension requests. Requester-proposed values are untrusted input. The CA must parse strictly per standard, enforce size limits, reject malformed structures, and include only policy-permitted extensions in the certificate.

Example CSR configuration for a TLS server:

```ini
[ req ]
prompt = no
distinguished_name = subject
req_extensions = requested_extensions

[ subject ]
CN = api.example.com
O = Example Services

[ requested_extensions ]
subjectAltName = @san

[ san ]
DNS.1 = api.example.com
DNS.2 = api.internal.example.com
```

If the private key is held in an HSM/KMS, the CSR must be generated using the corresponding provider or integrated tool. Do not export a private key to a file merely to run ordinary CSR commands. The following command assumes `server.key` is an already-protected private key file and the requester is authorized to use it:

```bash
openssl req -new \
  -key server.key \
  -config server-req.cnf \
  -out server.csr
```

Never place private keys or passwords in command lines, shell history, CI logs, or tickets. For production, prefer key handle/provider integration and appropriate secret input channels. A CSR is a public request object but may contain internal metadata; distribute only through controlled channels.

### 6.1. Validating the CSR

The CA/RA must verify:

- The CSR signature is valid and matches the public key inside the CSR.
- The public key algorithm and parameters are allowed by policy.
- Subject and SAN belong to a namespace/requester permitted by authorization.
- No prohibited extension requests, unsupported critical extensions, or conflicting values exist.
- Size and encoding are valid; no trailing garbage or parser-breaking structures.
- Requester is authenticated and authorized to request the exact certificate profile.
- Key pair has not been flagged as compromised or banned from use.

The CA should canonicalize hostnames, IDNs, wildcards, IPs, and URIs under explicit rules before comparing authorization. Do not use naive string matching if it could overlook trailing dots, case differences, Unicode normalization, or wildcard scope.

## 7. Verifying Identity and Request Authorization

This step separates a cryptographically valid CSR from a business-valid certificate request. Verification methods depend on certificate profile and assurance level.

| Certificate Type | Typical Evidence/Workflow | Risk If Misverified |
|---|---|---|
| TLS domain validation | DNS challenge, HTTP challenge, or CA-accepted domain control method | Issuing certificate for domains the requester does not control |
| Organization/enterprise | Legal entity records, representatives, contact checks, and RA workflows | Binding a public key to the wrong organization or individual |
| TLS client/user | Identity via IdP, HR, device management, or service owner approval | Forged user/service account certificate |
| Device identity | Enrollment token, device attestation, serial/asset identity, or bootstrap flow | Rogue device admitted onto the network |
| Code signing | Organization verification, signing roles, release approval, and key custody controls | Distributing malicious artifacts with seemingly valid signatures |
| CA/intermediate certificate | CA policy, key ceremony, multi-party approval, and hierarchy checks | Granting unauthorized certificate issuance authority to a CA |

### 7.1. Domain Validation

For public TLS certificates, the CA must verify the requester controls the domain according to applicable methods and rules. ACME commonly uses challenges like HTTP-01, DNS-01, or TLS-ALPN-01 depending on environment and CA. Each method has specific requirements:

- HTTP-01 requires the requester to prove ability to serve a challenge at the target domain/endpoint.
- DNS-01 requires creating a challenge record inside the controlled DNS zone; suitable for wildcard issuance and certain non-public HTTP environments.
- TLS-ALPN-01 uses a TLS endpoint configured for the challenge per protocol.

The CA must verify challenges strictly per standard and limit scope; proving control over `example.com` must not automatically grant issuance for unrelated domains. Wildcard certificates require appropriate verification mechanisms, typically relying on DNS challenges in the ACME ecosystem.

### 7.2. Tenant and Workload Authorization

In internal or multi-tenant PKIs, domain validation alone is insufficient. The CA must map the requester to an allowed tenant, application, environment, and namespace. For example, tenant A's workload must not request a certificate for `service.tenant-b.internal`. Authorization must rely on identity authenticated from a trusted control plane, not on self-declared subject/SAN fields from the requester.

## 8. Certificate Profiles and Policies

A certificate profile defines the structure and constraints for a certificate type. The CA uses the profile to determine subject, SAN, validity, algorithm, KU/EKU, Basic Constraints, policies, name constraints, and other extensions.

| Profile Component | Required Decisions |
|---|---|
| Profile ID/version | Profile identifier and applied policy version |
| Subject/SAN policy | Namespace, identifier types, wildcards, and canonicalization rules |
| Public key algorithm | Accepted algorithms, sizes/curves, and parameters |
| Signature algorithm | Algorithm the CA uses to sign the certificate |
| Validity | Lifetime, notBefore, notAfter, and renewal rules |
| Basic Constraints | CA or end-entity, path length if any |
| Key Usage | Permitted cryptographic operations |
| Extended Key Usage | Permitted application purposes |
| Certificate Policies | OIDs and applicable conditions if any |
| Name Constraints | Namespaces the CA is allowed to issue for |
| Revocation | CRL/OCSP profile, reason codes, and publication windows |
| Approval | Cases requiring RA or multi-party approval |

For example, a TLS server profile may require `CA:FALSE`, EKU `serverAuth`, valid DNS/IP SANs, and KU matching the chosen algorithm. A code signing profile needs a dedicated EKU, release approval workflow, and stricter key custody. A CA certificate requires `CA:TRUE`, `keyCertSign`, and appropriate path constraints. Do not use one overly broad profile for every purpose.

### 8.1. Do Not Trust Requester-Selected Extensions

A CSR might request `CA:TRUE`, `keyCertSign`, `anyExtendedKeyUsage`, arbitrary SANs, or excessive validity. The CA must build the certificate from an approved profile and verified data. Extension requests are merely proposals; never copy them verbatim.

A severe flaw is issuing an end-entity certificate while leaving `CA:TRUE` or granting out-of-scope SANs. Such a certificate could enable downstream issuance or impersonation of other services. Post-issuance checks must verify the actual extensions match the profile, not merely validate the initial CSR.

## 9. Constructing the X.509 Certificate and Signing with the CA

Once the request is verified and approved, the CA builds `TBSCertificate`. Main fields include:

- Version, usually X.509 v3 to support extensions.
- Serial number unique within the issuer's scope per applicable policy and standards.
- Appropriate signature algorithm and parameters.
- Issuer name of the issuing CA.
- Validity (`notBefore`, `notAfter`).
- Subject and Subject Public Key Info from the verified request.
- Extensions built from the certificate profile.

The CA signs the byte encoding of `TBSCertificate` with the CA private key. The signature is attached to the certificate alongside algorithm details. Relying parties later use the issuer's public key from the certificate chain to verify the signature. Certificates must be re-checked after signing to catch encoding bugs, wrong extensions, wrong issuers, or wrong key references.

Serial numbers must be uniquely managed per issuer and searchable across inventory, CRL/OCSP, and audits. For public TLS CAs, industry rules may mandate additional requirements regarding serials and randomness; CAs must enforce the corresponding current baseline rather than choosing a weak rule.

## 10. Protecting CA Signing Keys with KMS/HSM

A CA private key is a high-impact asset. Anyone controlling an issuing CA's private key can create certificates trusted by relying parties within that CA's scope. Therefore, signing operations must occur inside a protected security boundary with strict policies.

Key controls include:

- Generate CA keys inside an HSM commensurate with protection requirements; restrict or prohibit private key export.
- Separate root CA and issuing/intermediate CAs; roots can remain offline and be activated only during ceremonies.
- RBAC and separation of duties across requester, RA, approver, CA operator, and auditor.
- Dual control or quorum for sensitive operations like activating CA keys, backup/restore, and policy changes.
- Restrict signing operations by CA profile, workload, rate, and time window.
- Audit all signing operations, config changes, logins, backups, restores, and trust changes.
- Back up CA keys using HSM/provider-supported mechanisms, independent security domains, and tested restore procedures.
- Monitor anomalies in certificate counts, SANs, issuers, requesters, and issuance times.

Never keep a CA private key in a PEM file on a web server simply because the CA needs fast signing. If high availability is required, design HA HSMs or signing services using supported mechanisms with equivalent failover controls and auditing.

### 10.1. Root CA and Intermediate CA

The Root CA is the trust anchor; its private key is rarely used and requires high protection. Intermediate CAs handle more frequent issuance and may reside in online HSMs with restricted signing authority. When an intermediate is compromised, the revocation and replacement scope differs from a root compromise. CA hierarchies need dedicated plans for reissuing intermediates, updating trust chains, and notifying relying parties.

### 10.2. Do Not Use CA Keys for Other Purposes

A CA signing key should only be used to sign objects belonging to its CA role under policy. Do not use the same key to sign artifacts, JWTs, documents, backup manifests, or application data. Key separation limits blast radius if a workload or credential is compromised and clarifies usage authority in audits.

## 11. Issuance Approvals and Controls

Not every certificate requires manual approval. Issuance can be automated for workloads with trusted identities and narrow profiles. However, high-privilege certificates such as CAs, code signing, privileged client authentication, or critical domains may require multi-party approval.

| Issuance Type | Appropriate Controls |
|---|---|
| Ephemeral workload in a namespace | Workload identity, short-lived certificates, fixed profile, and automated audit |
| Internal TLS server | Owner approval, domain/namespace authorization, and automated renewal |
| Public TLS | Domain validation and applicable public CA rules |
| User/client certificate | Identity proofing, manager/owner approval depending on access rights |
| Code signing | Release approval, dual control, HSM signing policy, and artifact audit |
| Intermediate CA | Key ceremony, multi-party approval, policy checks, and HSM custody |
| Root CA | Offline ceremony, quorum, inventory, and independent minutes |

Automation must limit certificate counts, SAN scope, validity, requester identity, and profile. If an enrollment token is stolen, an attacker must not be able to use it to request arbitrary certificates or issue for another tenant.

## 12. Issuance Protocols and APIs

PKI systems may expose issuance over various protocols or APIs:

- **ACME:** automates issuance and renewal, commonly used for TLS certificates; flow includes order, authorization, challenge, finalize, and certificate retrieval.
- **EST (Enrollment over Secure Transport):** supports certificate enrollment in enterprise/device environments, typically using TLS to protect the enrollment channel.
- **SCEP:** older enrollment protocol still encountered in some device and network management systems.
- **CMP:** certificate management protocol capable of supporting more complex PKI operations.
- **Internal CA portal/API:** workflows integrating RA, identity providers, approvals, and organizational inventory.

Choose a protocol based on subject type, device capabilities, identity model, security requirements, and governance capabilities. Enrollment protocols protect the transport channel and message structure, yet do not replace identity verification or authorization.

### 12.1. ACME Issuance Flow

An ACME client creates an account key, creates an order for an identifier, completes authorization challenges, finalizes the order with a CSR, and downloads the certificate once issued by the CA. The account key authenticates ACME messages; the certificate key is the key pair the certificate will contain. These two keys serve different purposes and should not be arbitrarily reused.

```mermaid
sequenceDiagram
    participant Client as ACME Client
    participant CA as ACME CA
    participant DNS as DNS/HTTP Challenge
    Client->>CA: NewOrder(identifier)
    CA-->>Client: Order + authorization URL
    Client->>CA: Read authorization
    CA-->>Client: Challenge token
    Client->>DNS: Publish challenge proof
    Client->>CA: Acknowledge challenge
    CA->>DNS: Verify domain control
    CA-->>Client: Authorization valid
    Client->>CA: Finalize with signed CSR
    CA->>CA: Validate CSR and issue certificate
    CA-->>Client: Certificate URL
    Client->>CA: Download certificate chain
    CA-->>Client: Leaf certificate + chain
```

The ACME client must protect the account key, the certificate's private key, and DNS/web challenge update credentials. Overly broad DNS API credentials could allow an attacker to complete challenges for many domains; scope credentials to the exact zone, record, and lifetime.

## 13. Checking Certificates After Signing

Do not distribute a certificate immediately after CA signing without verifying the output. Post-issuance validation should verify:

- The certificate parses cleanly and the CA signature is valid.
- Serial, issuer, subject, public key, and validity match the approved request.
- SAN matches the exact verified list; no extra SANs exist.
- Basic Constraints, KU, EKU, Name Constraints, and Certificate Policies match the profile.
- Signature algorithm, public key algorithm, and parameters are still permitted.
- Chain builds to the right trust anchor and does not form paths outside policy.
- Certificate was not inadvertently granted `CA:TRUE` or CA signing authority.
- Key reference matches the public key inside the certificate.
- Validity times align with clocks, policy, and deployment timing.
- For public TLS issuance, satisfy Certificate Transparency/SCT requirements and applicable publication obligations.

If post-issuance checks fail, the certificate must be quarantined from deployment; the CA must revoke it if it has already been published or distributed and relying party non-use cannot be guaranteed. Log an incident or issuance error to investigate root cause.

## 14. Certificate Distribution and Deployment

After checks pass, the CA or repository returns the certificate and chain to the requester over an authenticated channel. The requester must bind the certificate to the exact private key that generated the CSR. If the public key in the certificate does not match the key object used by the workload, TLS handshakes or signatures will fail; never resolve this by exporting random private keys to test.

Deployment steps typically include:

1. Store the certificate and intermediate chain in a managed location.
2. Bind the certificate to the corresponding key reference or private key entry.
3. Update TLS listener, service mesh, gateway, device, or application configuration.
4. Verify certificate chain, SAN, validity, EKU, and private-key possession.
5. Reload/restart safely; avoid downtime using overlap where possible.
6. Verify from the client side and monitor handshake errors.
7. Record endpoint, owner, serial, key version, and expiration date in inventory.

Certificates may be public, yet deployment metadata such as internal hostnames, admin endpoints, key references, and topology must be classified appropriately. Never allow certificate deployment to expose private keys or keystore passwords.

## 15. Renewal and Rotation

Renewal is issuing a new certificate when an old certificate nears expiration or needs metadata updates. Renewal may reuse the old key pair or generate a new key pair. Rotation is replacing the key pair and updating dependent components. The two operations often go together but are not synonymous.

| Scenario | Handling |
|---|---|
| Certificate nearing expiry, private key remains safe, and policy allows reuse | Issue new certificate per renewal policy; monitor deployment and old expiry |
| Certificate nearing expiry and policy mandates key rotation | Generate new key pair, new CSR, issue new certificate, and cut over |
| Private key compromised | Block usage, generate new key pair, issue new certificate, and revoke old certificate per incident response |
| SAN or identity changed | Re-verify authorization, create new CSR/request, and issue certificate per profile |
| CA/intermediate key changed | Reissue chain or migrate issuer, update trust path, and notify relying parties |

To prevent outages, deploy the new certificate before the old one expires, verify the endpoint, then shift traffic and retire/revoke the old certificate per policy. With certificate pinning, plan pin updates and overlap windows accordingly.

## 16. Revocation After Issuance

An issued certificate may need revocation prior to `notAfter`. Common causes include private key compromise, wrong identity/SAN issuance, privilege changes, requester invalidation, or CA errors. The CA must update revocation status through its published mechanisms, typically CRL and/or OCSP.

Revocation does not erase issued certificates from every client machine. Relying parties must check revocation status per policy and freshness. If a certificate was issued with the wrong SAN, deleting the deployed copy on one server is insufficient; system-wide trust status must be updated.

Certificate revocation and private key destruction are two distinct actions. Revoking a certificate causes relying parties to reject the certificate per policy; destroying a private key removes the capability to continue performing private-key operations. Both may be required, yet evidence and states must be managed separately.

## 17. Issuance Inventory and Auditing

Each issuance must create a traceable record linking request to certificate, CA signing operation, and key reference. Suggested fields:

| Group | Fields |
|---|---|
| Request | Request ID, requester identity, tenant/workload, timestamp, and request source |
| Authorization | Domain/identity proof, challenge outcome, owner approval, RA decision |
| CSR | CSR fingerprint, public key fingerprint, algorithm, and proposed subject/SAN |
| Profile | Profile ID/version, validity policy, KU/EKU, and extension policy |
| Certificate | Serial, issuer, subject, SAN, validity, certificate fingerprint, and chain reference |
| CA signing | CA key ID/version, HSM/KMS operation reference, actor/service identity, and audit event |
| Deployment | Endpoint, environment, service owner, key reference, and deployment timestamp |
| Lifecycle | Issued, active, renewal, expired, revoked, retired, and destruction linkage |
| Evidence | Approval reference, validation result, SCT/CT reference if applicable, and audit log pointer |

Do not store private keys, passwords, tokens, or recovery shares in inventory. Certificates and CSRs are generally not cryptographic secrets, yet may contain internal info; control access permissions and classify data appropriately.

### 17.1. Monitoring and Alerting

Useful metrics include:

- Volume of certificates issued by CA, profile, tenant, requester, and time.
- CSR rejection rate and reasons: proof-of-possession, SAN, algorithm, authorization, or profile.
- Certificates nearing expiration by alert threshold and endpoints pending renewal.
- Certificates issued with unusual SANs or new requesters.
- Spikes in CA signing operations or out-of-schedule issuance.
- CRL/OCSP publication delay and responder health.
- Certificates lacking owners, key references, or known deployment endpoints.
- Drift between inventory and certificates actually served by endpoints.

Alerts should drive specific action: owner, certificate serial, endpoint, expiry, profile, and remediation deadline. Do not include private keys or tokens in alert payloads.

## 18. Controls Against Issuance Abuse

A CA is a trust point authorized to attest identity. If an attacker captures enrollment credentials, an RA account, or a CA signing key, they can obtain certificates for identities outside their control. The following measures mitigate risk:

- Authenticate requesters using workload identity, MFA, or credentials suited to the use case.
- Authorize by tenant, namespace, domain, and certificate profile.
- Validate SANs server-side; do not trust client-supplied CSR fields.
- Enforce proof-of-possession and public key parameter checks.
- Enforce rate limits, certificate quotas, validity caps, and wildcard issuance limits.
- Require multi-party approval for CAs, code signing, and high-privilege identities.
- HSM/KMS policies restricting the CA signing key to the exact signing service.
- Append-only audits, separation of operator/auditor, and alerts on anomalous issuance.
- Short-lived, narrowly scoped, revocable enrollment tokens.
- Fuzz and test CSR parsers, policy engines, SAN canonicalization, and authorization boundaries.

Specifically, the CA must never allow requesters to self-assign `CA:TRUE`, `keyCertSign`, broad EKUs, or out-of-bounds SANs simply by placing those extensions in a CSR. Certificate profiles must be controlled by the CA.

## 19. Certificate Profile Example

YAML example describing a TLS server profile. Values are illustrative; organizations must tailor algorithms, lifetimes, SAN policies, and extensions to applicable standards.

```yaml
certificate_profile:
  profile_id: internal-tls-server-v3
  subject_policy:
    dns_suffixes:
      - "svc.example.internal"
    san_types:
      - DNS
    wildcard_allowed: false
  public_key_policy:
    algorithms:
      - RSA
      - EC
    minimum_rsa_bits: 2048
    allowed_curves:
      - P-256
      - P-384
  validity:
    max_days: 90
    backdate_minutes: 5
  extensions:
    basic_constraints: "CA:FALSE"
    key_usage:
      - digitalSignature
    extended_key_usage:
      - serverAuth
  issuance:
    require_csr_signature: true
    require_identity_authorization: true
    require_owner_approval: true
    ca_key_reference: issuing-ca-02
```

The example above is not a drop-in standard configuration. Parameters like `minimum_rsa_bits` or `max_days` must be chosen according to the active baseline; public CAs have distinct requirements. `dns_suffixes` must be matched on DNS label boundaries combined with requester-bound authorization, not merely substrings or simple regexes.

## 20. Post-Issuance Inventory Example

```yaml
certificate:
  request_id: CERT-REQ-2026-0217
  certificate_id: api-orders-2026-01
  serial_number: "04B2917AC2"
  issuer: "CN=Example Issuing CA 02,O=Example PKI"
  subject: "CN=orders.svc.example.internal"
  san:
    - "DNS:orders.svc.example.internal"
  public_key:
    algorithm: EC
    curve: P-256
    spki_fingerprint: "SHA256:example-spki-fingerprint"
  private_key_reference:
    provider: hsm-cluster-a
    key_id: orders-tls
    version: "v5"
    exportable: false
  profile:
    id: internal-tls-server-v3
    version: "3"
  validity:
    not_before: "2026-11-28T00:00:00Z"
    not_after: "2027-02-26T00:00:00Z"
  lifecycle:
    status: ISSUED
    owner: orders-platform
    deployment_status: PENDING
```

`private_key_reference` is only a reference to the key object. Never place private keys in inventory or certificate repositories. After deployment and endpoint testing, update `deployment_status` and retain testing evidence.

## 21. CA Issuance Logic Example

The pseudocode below illustrates that the CA must check authorization and policy prior to signing. This is a conceptual flow, not the API of a specific CA.

```text
function issueCertificate(request):
    requester = authenticate(request.identity)
    profile = loadApprovedProfile(request.profileId)

    csr = parseCsrStrictly(request.csr)
    if not verifyCsrSignature(csr):
        reject("invalid-proof-of-possession")

    if not profile.allowsPublicKey(csr.publicKey):
        reject("public-key-policy-violation")

    requestedNames = normalizeIdentifiers(csr.requestedNames)
    if not authorizeNames(requester, requestedNames, profile):
        reject("identifier-not-authorized")

    if not approvalSatisfied(request, profile):
        reject("approval-required")

    extensions = profile.buildExtensions(requestedNames)
    tbs = buildTbsCertificate(
        serial = allocateUniqueSerial(),
        issuer = profile.issuer,
        subject = profile.subjectFor(requester),
        publicKey = csr.publicKey,
        validity = profile.validity,
        extensions = extensions
    )

    certificate = caSigner.sign(tbs, profile.caKeyReference)
    validateIssuedCertificate(certificate, profile, requester)
    recordIssuanceAudit(request, certificate)
    publishCertificate(certificate)
    return certificate
```

In real systems, `allocateUniqueSerial` must prevent race conditions and collisions; `normalizeIdentifiers` must handle IDNs, wildcards, and IPs per standard; `caSigner` must enforce permission to call HSM/KMS; `recordIssuanceAudit` must log the event before returning the result per system consistency requirements. If post-issuance validation or auditing fails, the CA must have handling procedures so an unchecked certificate is never released.

## 22. Practical Scenario: Issuing a Certificate for a New Workload

A team deploys the `orders` service in Kubernetes. The workload needs an internal TLS certificate for mTLS with a service mesh. The cluster provides workload identity via service accounts and an internal CA whose intermediate private key resides in an HSM.

When a pod starts, the enrollment agent authenticates the workload identity, retrieves the `internal-tls-server-v3` profile, and requests generating a key pair inside the appropriate security boundary. The agent builds a CSR with the public key and a SAN derived from the workload identity. The CA verifies the CSR signature, maps the service account to the `orders` namespace, confirms the SAN sits inside the permitted namespace, and applies EKU `serverAuth` plus the profile's extensions. The CA signing service invokes the HSM to sign the certificate.

The certificate is returned to the agent, linked to the key reference, and the service mesh validates chain, SAN, validity, and proof-of-possession during handshakes. Inventory records request ID, serial, key version, profile, owner, endpoint, and expiry. Monitoring alerts before expiration; renewal can be automated while workload identity remains valid. If the service account is revoked or the private key is compromised, the CA/RA can block new issuance, revoke the current certificate, and initiate rotation.

This design avoids baking a shared private key into every pod's image. Each workload has its own identity and key, limiting compromise scope and enabling auditing by service account.

## 23. Common Mistakes in Certificate Issuance

- **Treating a signed CSR as sufficient:** the signature only proves possession; the CA must still verify identity and authorization.
- **Copying SANs directly from the CSR:** can issue certificates for domains/tenants not owned by the requester.
- **Skipping proof-of-possession checks:** CSRs could be tampered with or carry public keys not belonging to the requester.
- **Allowing arbitrary extensions:** requesters could ask for `CA:TRUE`, `keyCertSign`, or overly broad EKUs.
- **Using a generic profile for all use cases:** TLS servers, client auth, code signing, and CAs require distinct constraints.
- **Failing to enforce unique serials:** makes lookup, revocation, and auditing difficult.
- **Keeping CA private keys outside HSMs without controls:** increases risk of export, copying, and signing abuse.
- **One person holding full issuance authority:** requester, approver, and signer are not separated when risk demands SoD.
- **Skipping post-signing certificate checks:** SAN, KU/EKU, validity, or issuer might violate policy.
- **Not monitoring expiry:** expired certificates break TLS or device authentication.
- **Confusing renewal with rotation:** new certificates reusing a compromised private key remain insecure.
- **Not logging inventory:** difficult to identify owners, endpoints, key versions, serials, and expiration dates.
- **Failing to revoke upon misissuance:** certificates may continue being accepted by relying parties until expiration.
- **Overly broad enrollment credentials:** exposed tokens could enable issuing certificates outside the intended namespace.
- **Not monitoring anomalous issuance:** attackers could abuse the CA before detection.

## 24. Certificate Issuance Operations Checklist

- [ ] Requester is authenticated using an appropriate identity.
- [ ] Request ID and certificate profile/version are recorded.
- [ ] Key pair is generated with permitted algorithms and parameters.
- [ ] Private key is protected in HSM/KMS/TPM or appropriate store; exportability is controlled.
- [ ] CSR parses cleanly and proof-of-possession signature is verified.
- [ ] Subject, SAN, and identifiers are canonicalized and authorized per requester/tenant.
- [ ] CA verifies domain/identity via policy-permitted methods.
- [ ] Extension requests in CSR are filtered; certificate receives only extensions from the approved profile.
- [ ] KU, EKU, Basic Constraints, Name Constraints, validity, and policy are appropriate.
- [ ] Serial number is allocated uniquely per issuer and is traceable.
- [ ] Signing with the CA private key occurs inside a security boundary with proper IAM, quorum, and auditing.
- [ ] Post-issuance validation confirms signature, chain, SAN, public key, and profile.
- [ ] Certificate and intermediate chain are distributed over an authenticated channel.
- [ ] Certificate is bound to the exact private key reference and endpoint.
- [ ] Inventory tracks owner, serial, key version, profile, validity, and deployment state.
- [ ] Monitoring alerts on expiry, anomalous issuance, revocation errors, and CA signing anomalies.
- [ ] Separate procedures exist for renewal, key rotation, revocation, and destruction.
- [ ] Audit evidence contains no private keys, passwords, tokens, or recovery shares.

Certificate issuance is a trust decision affecting every relying party that accepts the CA. When requester identity, proof-of-possession, authorization, certificate profiles, CA signing keys, and post-issuance validation are controlled end to end, newly issued certificates accurately reflect verified public keys and identities while remaining securely manageable throughout the key lifecycle.
