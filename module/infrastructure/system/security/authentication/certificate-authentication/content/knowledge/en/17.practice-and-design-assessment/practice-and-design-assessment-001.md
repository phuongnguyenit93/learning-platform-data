# Designing an Internal PKI with Root CA, Intermediate CAs, and Certificate Roles

An internal Public Key Infrastructure (PKI) must provide a governable way to issue, verify, renew, and revoke certificates throughout their entire lifecycle. Designing a PKI is not merely creating a CA and issuing certificates to systems. It requires defining trust domains, CA hierarchy, certificate roles, signing key protection, identity verification workflows, revocation mechanisms, and operational responsibilities.

A common model uses a **Root CA** as the trust anchor, Intermediate CAs to separate policies and issuance scopes, and Issuing CAs to issue certificates for servers, clients, users, or devices. The Root CA is typically kept offline and only activated during controlled administrative ceremonies. Issuing CAs are operated online within a restricted scope to serve daily certificate issuance requests.

This lesson guides you through designing a general-purpose internal PKI: defining requirements, building the CA tree, separating certificate roles, protecting keys and operational privileges, creating issuance profiles, implementing revocation, planning lifecycle management, and testing the design. The content applies to certificate security and authentication in general, independent of programming language or deployment platform.

## 1. Defining Requirements and Trust Domains Before Creating a CA

Before choosing the number of CA tiers, you must determine which identities and purposes the PKI serves. An internal PKI may issue certificates for:

- Servers and services that require authentication over TLS.
- Clients, workloads, or services that require mutual authentication (mTLS).
- Users or administrators who authenticate with certificates.
- Devices, machines, or infrastructure components that require a cryptographic identity.
- Components that need to sign or verify data under a separate policy, if within the PKI scope.

You should not combine every identity type into the same profile or the same issuing CA if they have different risk levels, verification workflows, and revocation requirements.

### 1.1. Initial Design Questions

| Question | Decision to Document |
|---|---|
| Who does the PKI serve? | Servers, clients, users, devices, services, or managed groups |
| Which purposes are permitted? | Server authentication, client authentication, user authentication, or other approved purposes |
| Who is authorized to verify identity before issuance? | Registration Authority (RA), operations team, or approval workflow |
| Which domains are permitted to trust? | Organization, environment, tenant, network, partner, or deployment region |
| What is the risk level of the CA key? | Physical protection level, HSM, access control, backup, and recovery |
| How fast must revocation take effect? | CRL/OCSP update targets, caching, and handling of existing sessions |
| Who operates each CA tier? | Roles, responsibilities, and independent approvers |
| Does the system need to operate when the CA is offline? | Issuance, renewal, and recovery procedures when the Root CA is offline |

### 1.2. Distinguishing Trust Domains from Organizational Structure

An organizational unit does not necessarily correspond to a separate CA; conversely, a single trust domain may require multiple CAs to separate roles. Decisions should be based on risk level and authentication policy, not solely on an organizational chart.

For example, internal server certificates and mTLS client certificates for workloads may require separate issuing CAs because:

- Identities are verified through different workflows.
- Intended uses and EKUs differ.
- Access permissions and blast radius upon key compromise differ.
- Relying parties may not be the same.
- Renewal cycles, lifetimes, and revocation speeds differ.

Separating trust domains helps limit the impact if an issuing CA is compromised. However, too many CAs increase operational overhead, trust store updates, monitoring, and recovery complexity. You must balance the number of CAs against practical governability.

## 2. Root CA – Intermediate CA – Issuing CA Hierarchy Model

### 2.1. Root CA

The Root CA is the root of a PKI branch and is typically configured as the trust anchor in systems that verify certificates. The Root CA signs certificates for subordinate CAs and should not be used to directly issue ordinary server or client certificates.

Common design characteristics:

- The Root CA private key is protected at a high level, typically stored in an HSM or suitable cryptographic device.
- The Root CA is kept offline most of the time and is only activated during approved ceremonies, such as signing, renewing, or revoking an intermediate or subordinate CA.
- Physical and logical access are segregated; critical operations require multiple participants (quorum/dual control).
- The Root CA certificate has a longer lifetime than intermediate CAs, though the exact lifetime must be based on policy and replacement plans.
- Backup, recovery, and key destruction procedures must be controlled and audited.

The Root CA is a trust point with a broad blast radius. If the Root CA private key is compromised, an attacker can create fraudulent subordinate CAs accepted by relying parties. Therefore, minimizing usage frequency and protecting Root CA operational ceremonies are critical risk-reduction measures.

### 2.2. Intermediate CA

An Intermediate CA is signed by the Root CA or a higher-level CA. It creates a separation layer for policy and scope. Depending on the design, an Intermediate CA can act as a Policy CA or directly as an Issuing CA.

Benefits:

- The Root CA does not need to directly sign end-entity certificates.
- A CA branch can be scoped by domain, environment, or identity type.
- A compromised intermediate CA can be revoked without replacing the Root CA, although the incident still requires handling all subordinate certificates and trust policies.
- An individual issuing CA can be replaced without changing the root trust anchor.

An Intermediate CA must have `Basic Constraints` allowing CA status, a `pathLenConstraint` limit if appropriate, Key Usage with `keyCertSign`, and additional policy constraints. An intermediate CA should not be granted broader issuance authority than it needs.

### 2.3. Issuing CA

An Issuing CA directly issues end-entity certificates to servers, clients, users, or devices. An Issuing CA typically operates online to fulfill issuance and renewal requests, but its private key must still be protected by an HSM or equivalent mechanism commensurate with risk.

An Issuing CA must be restricted to:

- Issuing only approved profiles.
- Accepting requests only from authorized registration sources.
- Verifying that requests have been approved by an RA or governance workflow.
- Preventing requesters from arbitrarily choosing sensitive attributes such as CA flags, EKU, arbitrary SANs, or policy OIDs.
- Maintaining CRL/OCSP mechanisms and logging issuance, renewal, and revocation events.

### 2.4. Reference Hierarchy Diagram

```text
                    Root CA
              (offline, trust anchor)
                       │
             ┌─────────┴─────────┐
             │                   │
     Internal Policy CA   Device Policy CA
             │                   │
       ┌─────┴─────┐             │
       │           │             │
   Issuing CA  Issuing CA    Issuing CA
   TLS Server  TLS Client   Device Identity
       │           │             │
       ▼           ▼             ▼
     Server      Client        Device
  certificates certificates  certificates
```

This is an illustrative model, not a mandatory structure. For small systems, the Root CA can directly sign one or a few Issuing CAs. For environments with multiple trust domains, Policy CAs can be added to separate policies. The number of tiers should be sufficient to bound risk while remaining operable, auditable, and recoverable.

## 3. Choosing the Number of CA Tiers and Path Constraints

Adding CA tiers helps separate authority, but also lengthens certificate paths and increases the number of components to manage. You must choose the number of tiers based on actual needs.

| Model | Advantages | Cost or Limitations |
|---|---|---|
| Root CA directly signs Issuing CA | Simple, fewer tiers, easy to understand | Root must directly manage more issuing CAs |
| Root → Policy CA → Issuing CA | Separates policies and issuance domains | Adds another key tier, certificates, monitoring, and revocation procedures |
| Root → multiple domain-based Intermediate/Issuing CAs | Better isolation of roles or environments | More trust paths, CRL/OCSP endpoints, renewal schedules, and operations |

### 3.1. `pathLenConstraint`

`pathLenConstraint` in Basic Constraints can limit the number of intermediate CAs permitted beneath a CA in a certification path. The design must verify that this constraint matches the intended tier depth.

For example, if a CA is permitted to have Issuing CAs underneath it but no further intermediate CAs, the path length constraint must accurately reflect that structure. You should not set the limit higher than needed, as that increases the risk of unintended subordinate CA tiers.

### 3.2. Name Constraints and Policy Constraints

Name Constraints can restrict the namespace a subordinate CA is permitted to issue for, such as a DNS namespace or appropriate identifier type. Policy Constraints and Certificate Policies can help distinguish certificate policies across branches.

These constraints are only useful if:

- They are configured properly according to X.509 profiles.
- Verifying parties support and enforce them according to standard.
- Identities in certificates are checked using the correct GeneralName type.
- Testing proves that out-of-scope certificates are rejected.

You should not rely on Name Constraints as the sole mechanism for separating trust domains if verifying systems do not fully support them. Combine trust stores, issuance profiles, RA policies, and access controls.

## 4. Separating CAs by Certificate Role

An important design principle is distinguishing the **certificate role** from the **CA authorized to issue that role**. Not every certificate signed by the same CA should be usable for every purpose.

### 4.1. CA Issuing Server Certificates

Server certificates are typically used to authenticate a TLS endpoint to clients. The profile should specify:

- SAN containing DNS names or IPs of the right type and matching the reference identity.
- Appropriate EKU for `serverAuth` when the profile uses EKU.
- Key Usage matching permitted TLS algorithms and mechanisms.
- A lifetime short enough to reduce key compromise impact, yet long enough for renewal operations.
- Subject and SAN containing only verified identifiers.
- No CA privileges granted to end-entity certificates.

A server Issuing CA should only issue server profiles. Do not allow requests to add `clientAuth`, `keyCertSign`, or CA attributes unless explicitly permitted by policy.

### 4.2. CA Issuing Client/mTLS Certificates

Client certificates authenticate workloads, services, devices, or users on the client side. The profile must define:

- Client identifier in SAN URI, `otherName`, or a governed namespace.
- Appropriate EKU for `clientAuth` when used.
- Key Usage suitable for the proof-of-possession mechanism.
- Trust anchors accepted by mTLS servers.
- Lifetime, renewal workflow, and revocation speed aligned with risk level.
- Rules for mapping the certificate to an internal principal.

You should not assume every CA trusted for servers is also trusted for clients. Servers can use a separate trust store restricting which CAs are permitted to issue client identities.

### 4.3. CA Issuing User or Device Certificates

If the PKI serves users or devices, you must define how proof of identity ownership is established before issuance. A device profile may require asset IDs, serial/management numbers, or a device namespace; a user profile may require verified personnel or account identifiers.

Do not use arbitrary CN values as account keys. Map verified identifiers to stable principals and enforce authorization in a dedicated identity management system.

### 4.4. Avoiding a Single All-Purpose Issuing CA

A single shared Issuing CA for servers, clients, devices, and other purposes may simplify initial administration, but increases blast radius if the CA key is compromised or an issuance policy is misconfigured. Separating CAs by role helps:

- Restrict EKU and Key Usage per profile.
- Use separate trust stores for each group of relying parties.
- Apply different lifetimes and revocation procedures.
- Segregate RA and operator permissions by identity group.
- Revoke or replace one CA branch without impacting all certificate types.

Separation must have a concrete risk justification; avoid creating multiple CAs just to mirror department names if there is no difference in trust policy or operations.

## 5. Designing Certificate Profiles

A profile is the rule set defining the contents and purpose of a certificate type. Profiles help an Issuing CA issue certificates consistently and prevent requesters from arbitrarily choosing sensitive attributes.

A profile must specify:

| Component | Content to Define |
|---|---|
| Subject type | Server, client, user, device, or CA |
| Subject | Permitted and required attributes, and how they are verified |
| SAN | GeneralName type, namespace, and uniqueness rules |
| Basic Constraints | End-entity or CA; path length constraint |
| Key Usage | Permitted bits by role and algorithm |
| Extended Key Usage | Permitted application purposes |
| Certificate Policies | Policy OIDs and applicability conditions, if any |
| Lifetime | Maximum validity period and renewal schedule |
| Revocation | CRL/OCSP, update intervals, and policy when unreachable |
| Algorithms | Accepted key algorithms, key sizes, and signature algorithms |
| Issuance workflow | RA, approval, identity evidence, and request source |

Conceptual profile example:

```text
Profile: Internal TLS Server
  Subject: organizational fields per convention
  SAN: verified dNSName/IP
  Basic Constraints: CA = FALSE
  EKU: serverAuth
  Key Usage: aligned with algorithm and TLS policy
  Lifetime: per server policy
  Issuer: Issuing CA for TLS Server
  Revocation: OCSP/CRL per internal policy

Profile: Internal mTLS Client
  Subject: minimal descriptive attributes
  SAN: URI or client identifier per namespace
  Basic Constraints: CA = FALSE
  EKU: clientAuth
  Key Usage: aligned with authentication mechanism
  Lifetime: per workload risk level
  Issuer: Issuing CA for TLS Client
  Revocation: OCSP/CRL per internal policy
```

These values are illustrative only. Actual profiles must be based on protocols, algorithms, applicable standards, and verifying party capabilities. Do not copy sample configurations without verifying compatibility and security requirements.

## 6. Separation of Duties Across CA, RA, and Operators

A PKI must separate duties so that a single individual or compromised account cannot unilaterally verify identity, approve, issue, and alter CA configurations without oversight.

Common roles:

| Role | Responsibility |
|---|---|
| Policy owner | Approves Certificate Policy (CP), trust scope, and assurance level |
| Certification Authority operator | Operates the CA service, manages signing requests, and issues per profile |
| Registration Authority (RA) | Verifies identity, request authority, and attributes before issuance |
| Security approver | Approves sensitive operations such as CA creation, profile changes, or emergency revocation |
| HSM/security custodian | Manages devices, access control, and key access ceremonies |
| Auditor | Reviews logs, approval evidence, and policy compliance |
| Service owner | Owns the service identity, renewal requests, and revocation requests |

Smaller organizations do not necessarily need a separate person for every role, but sensitive operations should have separation of duties and dual control. A certificate requester should not self-approve their own identity or grant CA privileges to their own certificate.

## 7. Protecting CA Private Keys

CA keys are critical assets. If a Root CA or Issuing CA key is exposed, an attacker can issue fraudulent certificates accepted within the scope trusted by relying parties.

### 7.1. Using an HSM or Equivalent Protection Mechanism

An HSM can protect private keys and perform signing operations without exporting the key outside the device. When selecting a key protection solution, evaluate:

- Assurance level and certifications appropriate to organizational requirements.
- Role-based access control and multi-person authentication capabilities.
- Device backup, recovery, and replacement mechanisms.
- Logging and operation auditing capabilities.
- Rotation, destruction, and device-compromise handling procedures.
- High availability and disaster recovery capabilities.

### 7.2. Root CA Key Generation and Usage Ceremonies

Generating a Root CA key requires an approved and documented ceremony. It may require multiple custodians holding control shares or jointly approving operations. The procedure must define who participates, which devices are used, what artifacts are produced, and how outputs are verified.

The Root CA should be powered off or network-isolated when not in use. When signing an intermediate CA certificate, verify the request, public key fingerprint, Subject, Basic Constraints, path length, policy, and validity period before signing.

### 7.3. Backup and Recovery

CA key backups must be encrypted, access-controlled, stored at separate locations, and tested for recoverability. A backup that has never been restore-tested is not proof that the system can recover.

The plan must cover:

- Key backup using mechanisms supported by the HSM or vendor.
- Physical and logical protection of backup media.
- Segregation among backup creator, custodian, and recovery approver.
- Periodic restore testing in a controlled environment.
- Device replacement plans and loss-of-access handling.
- Key destruction procedures when a CA reaches end-of-life.

Never export or store CA private keys in unprotected form merely for deployment convenience. A CA private key must never be sent to an RA, certificate requester, or consuming service.

## 8. Protecting Subject Private Keys

A PKI does not only protect CA keys. Private keys of servers, clients, users, and devices must also be protected according to risk level.

Principles:

- Private keys should be generated in an environment controlled by the subject or management system.
- Prefer generating keys on-device or in an HSM when keys must never leave a protected boundary.
- A CSR contains only the public key and request details; never send the private key to the CA.
- Restrict read, copy, and usage permissions on private keys.
- Have key replacement procedures for suspected exposure, lost devices, or deauthorized subjects.
- Do not share a single private key across unrelated subjects.

A certificate can be copied publicly; control over the private key is what must be protected. If multiple services share one key, pinpointing the source of an incident and revoking individually becomes harder.

## 9. Certificate Registration and Issuance Workflow

An internal certificate issuance workflow should separate request, verification, approval, and signing/issuance steps.

```text
Subject / Service Owner
        │
        │ Generate key and submit CSR
        ▼
Registration Authority
        │
        │ Verify identity and request authority
        ▼
Policy / Approval
        │
        │ Select approved profile
        ▼
Issuing CA
        │
        │ Validate request and sign certificate
        ▼
Distribute certificate + required chain
        │
        ▼
Subject installs and verifies
```

### 9.1. Request Verification

The RA must verify that the subject has authority to request the identifiers listed in the certificate. For DNS names, verify namespace control or delegation from the name owner. For internal services, verify the relationship between workload, environment, and principal. For devices, verify the device belongs to the valid inventory and enrollment workflow.

### 9.2. CSR Controls

A CSR can contain a Subject and public key, but not all attributes supplied by the requester should be trusted. The Issuing CA must apply the profile and filter or override attributes based on RA verification results. Do not allow a CSR to arbitrarily request:

- `CA = TRUE` or `keyCertSign` if the subject is not an approved CA.
- EKU broader than the permitted role.
- SANs outside the namespace or resources controlled by the subject.
- Policy OIDs or Name Constraints outside the profile.
- A lifetime longer than the issuance limit.

### 9.3. Pre-Issuance Checks

Before signing, the CA or control process must confirm:

- The request came from a valid source.
- The identity has been verified and approved.
- The public key and algorithm meet policy.
- The selected profile matches the role.
- SAN, KU, EKU, Basic Constraints, and lifetime are within limits.
- No arbitrary attributes expand issuance authority.
- The operation is logged and linked to the approver.

## 10. Designing Trust Stores for Verifying Parties

A trust store defines which trust anchors a component accepts. Not every component needs to trust every Root CA in the organization.

Examples:

| Component | CAs That May Be Trusted |
|---|---|
| Client verifying internal servers | Root/CA branch issuing server certificates |
| Server verifying mTLS clients | Root/CA branch issuing authorized client certificates |
| Device management system | CA issuing device identities |
| Administrative system | Dedicated CA and profile for administrators |

Separating trust stores by role reduces risk if a CA trusted in another domain is compromised. If a shared Root CA is used, you can still restrict trust anchors or policies per application and profile, provided you verify that libraries enforce those constraints properly.

Do not install every intermediate as an independent trust anchor if the goal is to force certification paths through the Root CA and higher-level policies. A trust anchor is a trust configuration decision; installing an intermediate as a trust anchor can alter verification scope.

## 11. Certificate Revocation and Status Distribution

A PKI must have a way to invalidate certificates before expiration. Two common mechanisms are CRL and OCSP.

### 11.1. CRL

The CA issues a signed CRL listing revoked serial numbers. The design must define:

- CRL Distribution Points (CDP) and reachability from verifying parties.
- Issuance cycle and `nextUpdate` interval.
- CRL size and distribution across multi-region environments.
- Support for delta CRLs or indirect CRLs if needed.
- Caching behavior and handling when a CRL is expired or fails to download.

### 11.2. OCSP

OCSP allows verifying parties to query certificate status. You must define the responder, availability, response signature verification, CertID, `thisUpdate`/`nextUpdate`, and handling of `good`, `revoked`, and `unknown`.

### 11.3. Policy When Status Sources Are Unavailable

Inability to reach OCSP/CRL does not mean a certificate is good. The PKI must specify fail-closed behavior or bounded fail-open exceptions when status sources are unavailable. A `revoked` result must be treated as revoked, never ignored as a network error.

During emergency revocation, also account for open connections, session tickets, status caches, and internal assertions. Publishing a new CRL does not automatically close already-established TLS sessions.

## 12. CA and Certificate Lifecycle Management

### 12.1. CA Lifecycle

A CA has its own lifecycle, distinct from end-entity certificates:

1. Approve policy, scope, and responsibilities.
2. Generate keys in a controlled ceremony.
3. Generate and sign the CA certificate.
4. Distribute the trust anchor or subordinate CA certificates per plan.
5. Operate issuance, revocation, monitoring, and auditing.
6. Renew or rotate the CA key before scheduled expiration.
7. Revoke a subordinate CA if compromised or no longer authorized.
8. Retire the CA, archive records, and destroy keys per procedure.

### 12.2. End-Entity Certificate Lifecycle

Server, client, user, or device certificates require a workflow covering:

- Request and identity verification.
- Key generation and issuance per profile.
- Distribution of certificate and required intermediates.
- Installation, verification, and activation.
- Expiration tracking and renewal.
- Key rotation when needed.
- Revocation upon device loss, key compromise, identity change, or termination of access.
- Old key removal and principal mapping updates.

### 12.3. Rollover Planning

Replacing a CA or CA key requires a compatibility plan:

- Create the new CA and new CA certificate under an approved ceremony.
- Distribute the new trust anchor to verifying parties before switching issuance.
- Include a transition period if policy allows, without extending acceptance of the old CA longer than necessary.
- Transition Issuing CAs and profiles in a controlled order.
- Monitor selected paths and verification results across all regions.
- Revoke or stop trusting the old CA as scheduled.
- Handle old sessions, tickets, and caches if changes must take effect immediately.

Cross-signing can assist transitions between trust domains, but makes paths more complex. Test path building, selected trust anchors, and each verifier's policy before rollout.

## 13. PKI Monitoring and Auditing

A well-operated PKI must detect anomalous activity early and provide evidence for investigations.

Events to monitor:

- CA creation, modification, revocation, and retirement.
- Key generation, CA certificate signing, profile changes, and issuance configuration changes.
- Certificate requests, RA verification outcomes, approvals, and rejections.
- Certificate issuance volume by profile, issuer, and principal.
- Expiring certificates, renewal failures, and unused certificates.
- CRL/OCSP publication, update errors, unknown responses, and distribution latency.
- Trust store changes and verification outcomes across nodes.
- HSM operations, key access, administrative authentication failures, and recovery actions.
- Anomalous issuance, out-of-namespace SANs, or sudden spikes in certificate counts.

Logs must be protected against tampering and unauthorized access. Do not log private keys, HSM secrets, or reusable authentication credentials. When referencing a certificate, fingerprint, issuer, and serial are usually more useful than copying the entire certificate into every log entry.

## 14. Threat Model for an Internal PKI

The design must consider key threat scenarios:

| Threat | Impact | Controls |
|---|---|---|
| Root CA key compromise | Attacker can create fraudulent subordinate CAs within trust domain | Offline root, HSM, dual control, physical isolation, and auditing |
| Issuing CA key compromise | Issuance of fraudulent certificates within that CA's scope | HSM, profile limits, issuance monitoring, CA revocation, and subordinate certificate handling |
| Incorrect RA identity verification | Certificate issued to unauthorized subject | Verification evidence, independent approval, audit, and RA privilege limits |
| CSR containing malicious attributes | Over-privileged EKU/SAN/CA flags issued | CA enforces profile, filters attributes, and rejects disallowed extensions |
| Unauthorized trust store modification | Systems trust unapproved CAs | Configuration management, change approval, and integrity checks |
| Stale OCSP/CRL | Revoked certificates continue to be accepted | Freshness monitoring, HA, cache policy, and incident handling |
| Subject key compromise | Attacker impersonates principal | Key protection, rapid revocation, key rotation, and session/ticket inspection |
| Wrong profile issuance | Certificate used for wrong role or privilege | Separate profiles, policy testing, and periodic reviews |
| Unrecoverable CA backup | PKI loses ability to issue or revoke | Restore testing, separated backups, and DR plan |

The threat model must identify assets, adversaries, attack paths, impact, and control owners. The table above is a starting point; each organization must add risks specific to its architecture, workflows, and requirements.

## 15. Example Internal PKI Design

Suppose an organization needs internal server authentication, service-to-service mTLS, and managed device identities. A design could look like:

### 15.1. CA Structure

```text
Root CA (offline)
   │
   ├── Internal Policy CA
   │      ├── Issuing CA: TLS Server
   │      └── Issuing CA: TLS Client / Workload
   │
   └── Device Policy CA
          └── Issuing CA: Managed Device
```

The Root CA only signs subordinate CAs. The Internal Policy CA separates server and client certificates. The Device Policy CA governs device identities in a separate trust domain. Organizations may choose fewer tiers if separate Policy CAs are unnecessary, while still separating profiles and issuance permissions.

### 15.2. Trust Policy

- Internal clients only trust the TLS Server branch for internal server authentication.
- Services requiring mTLS only trust the TLS Client/Workload branch for client identities.
- Device management systems only trust the Device CA branch.
- Do not automatically trust every certificate signed by any CA under the same Root if the profile and role do not match.

### 15.3. Issuance Workflow

1. Service owner registers the service and desired identifier.
2. RA verifies ownership of the namespace or workload.
3. Subject generates a key pair and submits a CSR.
4. Issuing CA applies the role profile, checks SAN/KU/EKU, and signs.
5. Certificate and required intermediates are distributed.
6. Service verifies the certificate, key, and path before deployment.
7. Monitoring tracks expiration and revocation status.

### 15.4. Handling a Compromised Client Key Incident

1. Identify the affected certificate, issuer, serial, principal, and service scope.
2. Revoke the certificate via the emergency procedure.
3. Update CRL/OCSP and confirm verifying parties receive the new status.
4. Invalidate session tickets, caches, or existing connections based on risk level.
5. Generate a new key in a secure environment and request a new certificate.
6. Verify principal mapping and permissions before allowing connections again.
7. Investigate key usage and archive incident records.

## 16. Design Decisions to Document

At minimum, a PKI design should document the following decisions and artifacts:

- **Certificate Policy (CP):** goals, audience, assurance levels, responsibilities, and conditions of certificate use.
- **Certification Practice Statement (CPS):** how the CA performs verification, issuance, key protection, revocation, and auditing.
- **CA hierarchy diagram:** Root, Intermediate, Issuing CAs, scope, and path length.
- **Profile catalog:** Subject/SAN, KU/EKU, Basic Constraints, policy OIDs, algorithms, and lifetimes.
- **Trust store matrix:** which verifying party trusts which CA and for what role.
- **RA procedures:** identity evidence, approvals, and exception handling.
- **Key management procedures:** generation, protection, backup, recovery, rollover, and destruction.
- **Revocation procedures:** OCSP, CRL, update intervals, caching, and fail policy.
- **Monitoring and audit plan:** events, alerts, owners, and retention.
- **Incident response and DR plan:** handling key compromise, CA compromise, lost devices, or status service outages.

Documents must be consistent. For example, if the CP specifies a maximum lifetime for client certificates, the profile and Issuing CA configuration must enforce that exact limit. The CPS must describe how RA identity verification is evidenced before issuance.

## 17. PKI Design Test Matrix

Testing must not only prove that valid certificates are accepted. It must prove that certificates with the wrong role, wrong domain, or out-of-policy attributes are rejected.

| Test Case | Expected Result |
|---|---|
| Server certificate issued by TLS Server Issuing CA, valid SAN and profile | Accepted if all other checks pass |
| Client certificate issued by TLS Client Issuing CA with valid identifier | Accepted within authorized mTLS domain |
| Client certificate issued by server-only CA | Rejected per trust policy or purpose policy |
| End-entity certificate with `CA = TRUE` or unauthorized CA signing rights | Not issued, or rejected per policy |
| CSR requesting SAN outside namespace | RA/CA rejects or issues only verified attributes |
| CSR requesting EKU or Key Usage exceeding profile | CA strips or rejects disallowed attributes |
| Intermediate exceeding `pathLenConstraint` | Path rejected |
| Subordinate CA issuing names outside Name Constraints | Constraint-aware verifier must reject |
| Revoked Issuing CA | Subordinate certificates no longer accepted per path policy |
| Revoked end-entity certificate | OCSP/CRL reflects status and verifier rejects per policy |
| OCSP/CRL unavailable | Approved fail policy applied; network error not treated as `good` |
| Offline Root CA needing to sign intermediate | Performed only via controlled ceremony with approval evidence |
| CA key recovery required | Backup/restore procedure works and is audited |
| Trust store missing new Root CA during rollover | Connections rejected cleanly until trust is distributed |
| Nodes have inconsistent trust stores | Drift detected and synchronized per change process |
| Subject key compromised | Can revoke, rotate key, and handle existing sessions within target time |

## 18. Design Review Checklist

Before putting an internal PKI into production, review:

- Purposes, subjects, and trust domains are clearly defined.
- Root/Intermediate/Issuing CA structure matches risk level and operational capacity.
- Root CA is protected, restricted in operation, and governed by controlled ceremonies.
- Each intermediate CA has appropriate scope, Basic Constraints, path length, and authority.
- Issuing CAs issue only approved profiles.
- Server, client, user, and device roles are separated by trust policy and profile.
- Subject/SAN are verified and follow clear namespaces.
- KU, EKU, Basic Constraints, policy OIDs, and lifetimes fit each role.
- CSRs cannot self-escalate privileges or inject unverified attributes into certificates.
- RA, CA operator, approver, HSM custodian, and auditor have clear responsibilities.
- CA keys and subject keys are protected, backed up, and recovered under control.
- Trust stores are scoped by role and authentication domain.
- CRL/OCSP have clear sources, availability, freshness, and failure policies.
- Renewal, key rotation, rollover, revocation, and key destruction procedures exist.
- Monitoring covers issuance, revocation, HSM, trust stores, and anomalies.
- Threat model, incident response plan, and disaster recovery plan are in place.
- Test matrix covers both acceptance and rejection paths.

## 19. Key Principles to Remember

An internal PKI must be designed as a lifecycle governance system for cryptographic identities. The Root CA provides the trust anchor and should be strictly protected; Intermediate CAs separate policies and scopes; Issuing CAs issue end-entity certificates according to specific profiles. A hierarchy is only effective when each tier is constrained by Basic Constraints, path length, issuance policies, and appropriate trust stores.

Certificate roles such as server, client, user, and device must be distinguished via verified identifiers, KU/EKU, lifetimes, and issuance workflows. CA keys must be protected, RA/CA privileges separated, and CRL/OCSP must support timely revocation. Finally, a trustworthy PKI requires CP/CPS documentation, monitoring, auditing, rollover plans, incident response, and testing that proves both valid cases and cases that must be rejected.

## Standard References

- RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and Certificate Revocation List (CRL) Profile.
- RFC 3647 — Internet X.509 Public Key Infrastructure Certificate Policy and Certification Practices Framework.
- RFC 6960 — X.509 Internet Public Key Infrastructure Online Certificate Status Protocol (OCSP).
- NIST SP 800-57 Part 1 — Recommendation for Key Management: General.
- NIST SP 800-53 — Security and Privacy Controls for Information Systems and Organizations.
