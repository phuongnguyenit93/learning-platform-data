# Designing Certificate Lifecycle

This case study designs the digital certificate lifecycle for a platform consisting of an API gateway, backend services, workloads running on Kubernetes, internal administrative systems, and clients integrating via mutual TLS. The goal is to build a consistent certificate management process from request, identity verification, key generation, issuance, distribution, activation, renewal, rotation, and revocation through decommissioning.

A digital certificate binds an identity to a public key via the signature of a Certificate Authority (CA). The corresponding private key proves possession of the key and must be protected throughout its lifecycle. Consequently, certificate lifecycle design is part of cryptographic key management: it requires defining where private keys are generated and stored, who may use the keys, how keys are replaced, how certificate status is checked, and how to respond if a key or certificate is compromised.

## 1. Objectives of the Case Study

After completing this case study, you will be able to:

- Analyze requirements and the threat model for a system using digital certificates.
- Design a PKI hierarchy, trust boundaries, and certificate profiles.
- Build an inventory and ownership model for certificates, keys, and endpoints.
- Design processes for enrollment, issuance, deployment, renewal, rotation, revocation, and decommissioning.
- Select enrollment methods such as ACME, EST, or internal PKI workflows.
- Combine a CA with KMS/HSM, secret managers, workload identity, and automation.
- Establish access controls, auditing, monitoring, and incident response.
- Propose a test strategy and acceptance criteria for the entire lifecycle.

## 2. Enterprise Context

An enterprise operates an e-commerce platform with the following components:

- A public API gateway accepting HTTPS connections from browsers and mobile apps.
- Backend services such as Order, Payment, Inventory, and Customer Profile.
- Workloads running across multiple Kubernetes clusters in two deployment regions.
- A service mesh using mTLS for service-to-service authentication.
- Operations staff accessing an internal administrative portal.
- Partners calling B2B APIs with client certificates.
- CI/CD pipelines deploying services, ingress, and certificate configurations.

The current state has several problems: some certificates are issued manually, owners are unclear, expiration dates are tracked in spreadsheets, private keys are stored in differing secrets across clusters, several services share a single certificate, and there is no unified revocation process. When a certificate nears expiration, operations must coordinate multiple teams to locate endpoints and deploy manually.

The enterprise wants to standardize the certificate lifecycle to reduce expiration risks, limit private key duplication, trace every issuance and change, and respond rapidly when a certificate or private key is compromised.

## 3. Scope and Design Assumptions

This case study focuses on X.509 certificates used for TLS server authentication, TLS client authentication, and internal workload identities. Code-signing or document-signing certificates can share the PKI platform but require separate certificate profiles and approval workflows.

Assumptions:

- Public endpoints use a public CA trusted by common clients.
- Internal workloads and mTLS use an enterprise-managed private PKI.
- The Root CA is kept offline or inside a high-control boundary.
- Issuing CAs are protected by HSMs or CA services with equivalent key protection.
- Workloads can authenticate via workload identity for automated enrollment.
- Private keys are generated where they are used or inside an HSM/KMS; private keys are never sent to the CA.
- Certificates have finite validity periods and renewal is automated.
- Every certificate must have an owner, purpose, environment, and consuming endpoint.

The design must validate these assumptions against real-world requirements prior to deployment. If a platform does not support a mechanism such as workload identity, an alternative approach and separate risk assessment are required.

## 4. Business and Security Requirements

### 4.1. Functional Requirements

The system must:

1. Register and manage identities for services, workloads, endpoints, and partners.
2. Issue certificates according to profiles and verified identities.
3. Distribute certificate chains and private key references to the right consumers.
4. Track start dates, expiration dates, status, and usage locations.
5. Automatically renew certificates before expiration.
6. Support private key rotation when required by policy or risk.
7. Revoke certificates when private keys are exposed, identities become invalid, or services are decommissioned.
8. Check certificate status and trust chains according to client policies.
9. Maintain an audit trail for enrollment, issuance, deployment, renewal, revocation, and policy changes.
10. Provide dashboards and alerts for owners, operations, and security.

### 4.2. Security Requirements

- Only authorized CAs may issue certificates within their namespace.
- CSRs must be bound to verified identities and allowed SANs.
- Private keys must not appear in CA requests, logs, source code, or container images.
- A workload may only read or use its own private key.
- CA administration, approval, and workload operation privileges must be separated.
- Certificate profiles must restrict key usage, EKU, algorithms, and validity.
- Revoked certificates must be handled per the system's revocation policy.
- Root CA and issuing CAs must have dedicated protection, backup, and recovery procedures.
- It must be possible to detect ownerless certificates or endpoints presenting out-of-inventory certificates.

### 4.3. Operational Requirements

The system must scale across multiple clusters and endpoints, tolerate transient CA or DNS provider failures, support rolling deployments, alert ahead of expiry, and allow recovery when renewal or deployment fails.

## 5. Classifying Certificates and Identities

Do not use a single shared certificate profile for every type of consumer.

| Certificate Type | Typical Subject/SAN | EKU | Owner |
|---|---|---|---|
| Public TLS server | DNS name of API or website | serverAuth | API/platform team |
| Internal service identity | DNS/SPIFFE URI or workload identity per PKI profile | serverAuth and/or clientAuth per design | Service owner |
| mTLS client | Service or partner identity | clientAuth | Client/application owner |
| Admin endpoint | Administrative portal name or endpoint | serverAuth | Platform/security team |
| Device/workload certificate | Device ID or workload identity | Per dedicated profile | Device/platform owner |

A certificate profile must specify:

- Allowed Subject and SANs.
- Authorized CA or issuing CA.
- Public key algorithm, key size, or curve.
- Key Usage and Extended Key Usage.
- Maximum validity period.
- Private key policy: generation location, exportability, backup, and rotation.
- Enrollment and challenge mechanisms.
- Renewal and revocation permissions.
- Naming conventions, owner, and metadata.

Do not rely on Common Name in place of SAN in modern TLS deployments. Clients must verify hostnames or identities using SANs and appropriate verification policies.

## 6. Designing the PKI Hierarchy

A reference architecture includes:

1. **Offline Root CA:** trust anchor for the private PKI; activated only during special procedures.
2. **Policy or Intermediate CA:** separates issuing domains if needed, such as production and non-production.
3. **Issuing CA:** issues leaf certificates to services, workloads, or clients per profile.
4. **Registration Authority (RA):** verifies identity, owner, and request authorization before CA issuance.
5. **Certificate repository:** stores certificates, chains, metadata, and status.
6. **Revocation service:** provides CRL or OCSP according to supported models.
7. **Enrollment agents:** ACME clients, EST clients, or agents integrated with the workload platform.

~~~mermaid
flowchart TD
    A[Offline Root CA] --> B[Intermediate CA]
    B --> C[Production Issuing CA]
    B --> D[Non-production Issuing CA]
    E[Workload identity / RA] --> C
    E --> D
    C --> F[Certificate repository]
    D --> F
    C --> G[CRL / OCSP]
    D --> G
    F --> H[Deployment controller]
    H --> I[Gateway, services, clients]
    I --> J[Monitoring and audit]
    C --> J
    D --> J
~~~

The Root CA should not be used to issue leaf certificates day-to-day. Separating issuing CAs by environment or trust domain limits blast radius if an issuing CA is compromised. Balance the number of CAs against operational complexity and trust store manageability.

Public TLS certificates may be issued by a public CA and do not necessarily traverse the private PKI hierarchy. The inventory must still manage both public and private certificates uniformly.

## 7. Trust Boundaries and Trust Flows

The design must specify who trusts which CA and why:

- Browsers and mobile clients trust public root CAs in their platform trust stores.
- Internal workloads trust only private root/intermediate CAs distributed through configuration management channels.
- B2B partners may need to trust a private CA or public CA depending on contract.
- A CA issues certificates only for identities verified by the RA or enrollment policy.
- Deployment controllers distribute artifacts only to workloads with matching owners and identities.

Do not place a private root CA into every device's trust store merely to fix a single internal connection. Scope trust anchors by domain, environment, and consumer. When replacing a CA or intermediate, plan trust chain distribution and an overlap period.

## 8. Certificate Inventory and Ownership

Inventory is the foundation of the lifecycle. Without knowing which certificates exist and where they are used, renewal and revocation cannot complete reliably.

Each record should contain:

| Field | Purpose |
|---|---|
| Certificate ID | Record identifier in the inventory |
| Serial number | Identifies the certificate issued by the issuer |
| Fingerprint | Matches a specific certificate |
| Subject and SAN | Identities protected by the certificate |
| Issuer and chain | Issuing CA and trust path |
| Public key algorithm | RSA, EC, or policy-approved algorithm |
| Key Usage/EKU | Intended usage |
| Not Before/Not After | Validity period |
| Private key reference | Reference to KMS/HSM/secret store; never stores key material |
| Owner/service/environment | Accountability and scope |
| Deployment targets | Endpoints, clusters, nodes, or clients using it |
| Renewal method | ACME, EST, CA API, or enrollment agent |
| Revocation status | Good, revoked, unknown, or corresponding internal status |
| Lifecycle state | Pending, active, renewing, retiring, revoked, expired |

The inventory should synchronize with CAs, Kubernetes secret metadata, load balancers, ingress, service mesh, and endpoint scans. Detect certificates deployed outside the inventory and records with no remaining active endpoints.

The private key reference is solely an identifier or path to where the key is managed. Never store private keys or credentials in the inventory.

## 9. Enrollment and Issuance Design

Enrollment is the process by which a principal requests a certificate. Issuance is the step where the CA issues it after verifying the request.

Proposed flow:

1. A workload is created in the deployment system and receives a workload identity.
2. The owner registers the service, environment, SANs, and certificate profile.
3. The RA checks the principal, owner, namespace, DNS ownership, and request permissions.
4. The workload or HSM generates a key pair inside a protected boundary.
5. A CSR is generated and signed with the corresponding private key.
6. The enrollment agent sends the CSR and identity proof to the CA.
7. The CA validates profile, SANs, algorithm, key usage, and policy.
8. The CA issues the leaf certificate and returns the certificate chain.
9. The agent verifies the certificate's public key matches the generated private key.
10. The certificate is recorded in inventory and passed to the deployment workflow.

Private keys must never be sent to the CA. The CSR contains only the public key and requested attributes. The CA must not trust requester-declared SANs if the identity is not authorized to claim those SANs.

## 10. Selecting an Enrollment Protocol

The enrollment method depends on consumer type and CA capabilities:

| Method | Suitable Use Cases | Controls Required |
|---|---|---|
| ACME | Public TLS or workloads able to prove identifier control | Account keys, challenges, DNS/API credentials, rate limits |
| EST | Enterprise devices or workloads needing enrollment over TLS | Bootstrap identity, CA trust, and client authentication |
| SCEP | Certain network devices or legacy systems | Challenge passwords, profiles, and protocol capability limits |
| Internal CA API | Systems deeply integrated with IAM/workload identity | Authentication, authorization, schema, and auditing |
| Manual CSR approval | Special cases or non-automatable devices | Approvals, CSR validation, and operational procedures |

Do not pick a protocol merely because a client supports it. Evaluate identity verification strength, credential protection, SAN restrictions, retry handling, and revocation. For ACME DNS-01, DNS credentials must be scoped to the required zone and record permissions.

## 11. Generating and Protecting Private Keys

Private keys should be generated close to where they are used or inside a key protection device. Reference options:

- Public web endpoints: key pairs generated on protected hosts or secret/certificate controllers.
- Critical workloads: key pairs generated in HSM/KMS if integration supports TLS signing or key operations.
- Kubernetes workloads: use a CSI driver or certificate agent to fetch private keys from the provider and mount them into pods per policy.
- B2B clients: private keys generated inside the partner's client keystore, HSM, or device.

Requirements:

1. Use a CSPRNG or the KMS/HSM key generation function.
2. Choose RSA/EC per policy and compatibility.
3. Restrict exportability; prefer non-exportable keys where platform-supported.
4. Never commit keys to Git, bake them into container images, or send them in tickets.
5. Grant key read permissions only to the exact process or workload.
6. Protect backups and recovery under a dedicated policy.
7. Record metadata: key ID, algorithm, purpose, owner, and version.

Certificates may be public, but private keys must always be treated as highly sensitive secrets.

## 12. Validating Certificates Before Activation

New certificates must be verified prior to deployment:

- The issuer is on the approved CA list.
- A chain can be built to the proper trust anchor.
- SANs match the endpoint's exact identity.
- Not Before/Not After are valid and system clocks are synchronized.
- Key Usage and EKU conform to the certificate profile.
- Algorithm and key size/curve meet policy.
- The public key in the certificate matches the held key pair.
- Basic Constraints and related extensions match a leaf certificate role.
- Serial number and fingerprint are recorded in inventory.
- Revocation status and checking policy match the certificate type.

If any mandatory check fails, do not replace the active certificate. Hold the new artifact in a rejected or quarantined state, log the reason, and notify the owner.

## 13. Distribution and Deployment

After validation, the certificate chain and private key reference are distributed securely to endpoints.

A deployment workflow:

1. Create a new versioned secret or certificate bundle.
2. Verify owner, file permissions, format, and key/certificate match.
3. Update references in ingress, gateway, service mesh, or servers.
4. Use rolling deployment or canary for multi-replica systems.
5. Perform graceful reload or restart per consumer mechanism.
6. Verify the live certificate fingerprint presented at endpoints.
7. Run TLS handshakes and health checks.
8. Confirm all endpoints/regions transitioned to the new version.
9. Update inventory and audit state to active.

Never mark a certificate active solely because a file was written to a secret store. Probe from a client or live endpoint to confirm the certificate is loaded and served.

## 14. Renewal and Renewal Scheduling

Renewal creates a new certificate to maintain identity and service continuity. A scheduler tracks `Not After` and initiates renewal prior to expiration.

Renewal timing needs buffer for:

- CA order processing or approvals.
- DNS propagation or challenges.
- Retries during network or provider failures.
- Distribution across multiple clusters and endpoints.
- Service reloads and verification.
- Exception handling or owner intervention.

Do not use one uniform threshold for all certificates. Public certificates, internal service certificates, and device certificates differ in lifetime, enrollment mechanism, and availability sensitivity. Policies may use remaining days or a fraction of lifetime.

Schedulers must be idempotent, avoid creating duplicate orders for the same certificate, and apply jitter so renewals do not spike simultaneously.

## 15. Should Renewal Keep the Private Key or Generate a New Key Pair?

Renewal can reuse the existing key pair or generate a new key pair. This decision must be stated explicitly in the certificate profile.

| Option | Benefits | Risks / Costs |
|---|---|---|
| Keep key pair | Fewer changes, less coordination with consumers | Private key lives longer; if already exposed, renewal does not remediate compromise |
| Generate new key pair | Performs key rotation simultaneously, limits old key exposure window | Requires distributing new private key, updating pinning/trust, and testing consumers |

If private key exposure is suspected, a new key pair must be generated. Issuing a new certificate while continuing to use the old private key does not remediate the compromise.

## 16. Rotation and Cutover

Rotation replaces the private key or switches to a new key version. Cutover is the moment endpoints begin serving the new certificate/private key.

A low-disruption workflow:

1. Generate a new key pair.
2. Generate a CSR and obtain a new certificate.
3. Validate the certificate, chain, and key match.
4. Distribute the new bundle to a canary group.
5. Verify handshakes, mTLS, and health.
6. Expand deployment to remaining endpoints.
7. Verify fingerprints across all targets.
8. Update inventory and record the cutover timestamp.
9. Revoke or retire the old certificate per policy.

During transition, some consumers may need to accept both old and new trust chains. Overlaps must be time-bound and monitored; never leave old trust active indefinitely.

## 17. Revocation and Status Checking

A certificate must be revoked when:

- The private key is exposed or suspected exposed.
- The certificate was issued with wrong SANs, purpose, or identity.
- The owner or workload is no longer valid.
- Control over a device or client is lost.
- The issuing CA or trust relationship is compromised.
- The certificate is no longer needed and policy requires revocation.

Two common mechanisms:

- **CRL:** the CA publishes a list of revoked serial numbers. Clients download and check the list per supported mechanisms.
- **OCSP:** clients or responders query the status of a specific certificate.

Do not assume every client checks revocation identically. Some clients soft-fail when OCSP is unavailable; some environments use stapling or caches. The design must define behavior when status is revoked, unknown, or responder unavailable.

Revocation does not erase private keys from all locations and does not guarantee every client immediately stops trusting the certificate. Combine it with deploying a new certificate, removing the old certificate from endpoints, updating trust, and clearing caches.

## 18. Decommissioning and Resource Cleanup

When a service or endpoint is retired:

1. The owner confirms the service has stopped and no consumers remain dependent.
2. Stop automated renewals and enrollment bindings.
3. Remove certificates from endpoints, load balancers, secret stores, or trust configurations.
4. Revoke the certificate if required by policy or risk.
5. Revoke workload identity and private key read permissions.
6. Dispose of private keys per retention and destruction policy.
7. Update inventory to retired/revoked/destroyed reflecting actual state.
8. Archive audit records and change references.

Do not delete inventory records immediately when a service is removed. Historical records must be kept for the audit retention period to investigate and prove certificates were properly handled.

## 19. KMS/HSM and CA Key Protection

CA private keys are ultra-high-impact assets: if an issuing CA key is exposed, an attacker can mint fraudulent certificates within that CA's scope. The Root CA key is even more sensitive because it affects the entire trust hierarchy.

Protection design:

- Keep the Root CA key offline or inside an HSM with special activation procedures.
- Protect issuing CA keys inside an HSM or CA service with an appropriate security boundary.
- Restrict CA signing operations by role and certificate policy.
- Require dual control or quorum for CA key backup/restore where demanded.
- Audit every signing operation, CA config change, backup, restore, and administrator access.
- Separate CA administration privileges from host administration and enrollment approval.

KMS can manage certain key operations or related secrets, though not every KMS provides full CA capabilities. Define clear boundaries across CA software, HSM, KMS, and enrollment services.

## 20. RBAC and Separation of Duties

Reference roles:

| Role | Primary Permissions | Restrictions |
|---|---|---|
| PKI Administrator | Manages CA hierarchy, profiles, and configuration | Cannot self-approve all enrollments or export CA keys |
| Registration Authority | Verifies owners, identities, and SAN requests | No direct access to CA private keys |
| Certificate Operator | Monitors issuance, renewal, and deployment | Cannot modify root trust or grant out-of-scope permissions |
| Workload Identity | Requests and uses only its own workload certificate | Cannot request arbitrary SANs or read other workloads' private keys |
| Security Approver | Approves sensitive changes and exceptions | Cannot self-approve requests they initiated |
| Auditor | Reads inventory, policies, and audit logs | Cannot sign, revoke, or modify policies |
| Incident Responder | Restricts access, revokes, or triggers emergency flows | Time-bound privileges with alerts and post-review |

Apply least privilege by CA, profile, namespace, environment, and operation. Trust anchor changes, wildcard SAN issuance, CA key exports, or broad revocations require dedicated approval workflows.

## 21. Monitoring and Alerting

Signals to monitor:

| Metric / Signal | Purpose | Alert Condition |
|---|---|---|
| Certificate remaining lifetime | Detect approaching expiration | Enters renewal window with no active order |
| Renewal success rate | Assess automation health | Drops below operational threshold |
| Pending order age | Detect stalled enrollments | Exceeds expected processing time |
| Deployment coverage | Confirm all targets updated | One or more targets still serve the old certificate |
| Endpoint fingerprint drift | Detect endpoints serving wrong certificate | Fingerprint differs from inventory post-cutover |
| Revocation status | Track certificate status | A revoked certificate is still served by an endpoint |
| Unknown certificate | Detect out-of-inventory certificates | Endpoint presents an unregistered certificate |
| CA signing activity | Track issuance activity | Unexpected spikes or anomalous profiles/SANs |
| Private key access | Track key access | Unusual principals or access sources |
| CA/HSM health | Ensure issuance and signing availability | HSM unavailable, audit gaps, or quorum issues |

Alerts must include certificate ID, SAN, issuer, owner, environment, endpoint, and remaining lifetime. Link each alert to a runbook and responsible owner.

## 22. Audit Trail

The audit trail must capture:

- Which user or workload requested enrollment.
- Requested identity, SANs, profile, and selected CA.
- CSR fingerprint and public key metadata; never log private keys.
- Who approved and the approval basis.
- Which serial number and fingerprint the CA issued.
- When the certificate was distributed, activated, and verified.
- Who executed renewal, rotation, revocation, and decommissioning.
- Related key ID/version or HSM references.
- Failures, retries, rollbacks, and final state.

Audit stores should be permission-separated from CA administration, access-controlled, integrity-protected, and appropriately retained. Never log private keys, ACME account secrets, DNS tokens, or credentials.

## 23. Threat Model and Incident Scenarios

| Threat | Impact | Controls |
|---|---|---|
| Leaf certificate private key exposed | Server/client impersonation within certificate scope | Key rotation, certificate revocation, endpoint investigation |
| Issuing CA key exposed | Fraudulent certificate issuance | Isolate CA, revoke/replace CA chain, update trust |
| Root CA key exposed | Entire trust hierarchy severely compromised | High-severity incident, build new trust anchor and migrate trust |
| Forged SAN request | Certificate issued for unauthorized identity | RA, workload identity, and SAN allowlists |
| DNS challenge credential exposed | Domain validation hijacked or DNS altered | Revoke token, scope to zone, audit DNS |
| Renewal automation hijacked | Unauthorized certificate issuance or deployment | Workload identity, RBAC, approvals, and auditing |
| Certificate expired | TLS/mTLS outage | Inventory, renewal automation, and alerts |
| Revocation unchecked by clients | Revoked certificates still accepted | Client policies, OCSP/CRL testing, and emergency blocks |
| Out-of-inventory certificate | Ownerless and unmonitored | Endpoint discovery, inventory reconciliation |

### 23.1. Scenario: API Gateway Private Key Exposed

An alert detects a production TLS private key in an artifact registry with overly broad read permissions.

Response:

1. Open an incident and identify certificate serial, SANs, fingerprint, owner, and endpoints.
2. Preserve evidence regarding the artifact, access permissions, and discovery time.
3. Revoke related credentials or registry permissions.
4. Generate a new key pair in a protected environment, create a CSR, and obtain a new certificate.
5. Validate the certificate and deploy via canary/rolling rollout.
6. Verify every gateway endpoint presents the new fingerprint.
7. Revoke the old certificate and check revocation status per client policies.
8. Trace where the artifact was downloaded and assess whether the key was used.
9. Update inventory, audit records, and remediate the pipeline that leaked the private key.

Issuing a new certificate alone without replacing the private key fails to resolve the incident.

### 23.2. Scenario: Signs of Issuing CA Compromise

If an issuing CA key or signing system is suspected compromised, the blast radius may encompass every certificate issued by that CA. Responders must isolate the issuing CA, halt issuance, preserve audits, and determine the earliest possible compromise timestamp.

Following assessment, the organization may have to stand up a new issuing CA, sign a new chain from a trusted intermediate/root, reissue leaf certificates, update trust bundles, and revoke certificates issued by the old CA. Transitions require coordinated client/server planning because trust stores may cache chains and status.

## 24. Phased Implementation Plan

Do not migrate all certificates at once before inventory and automation are proven.

| Phase | Scope | Outcome |
|---|---|---|
| 1. Discover | Collect certificates from CAs, endpoints, clusters, gateways, and secret stores | Initial inventory, owners, and gaps |
| 2. Standardize | Define CA hierarchy, profiles, naming, owners, and policies | Issuance standards and trust boundaries |
| 3. Protect | Move CA keys and critical private keys into HSM/KMS or appropriate stores | Key protection and RBAC |
| 4. Automate pilot | Select low-risk services and integrate enrollment and renewal | Proven automated workflow |
| 5. Expand | Extend to production, mTLS, and partner certificates | Full inventory and automation coverage |
| 6. Enforce | Enforce policies, revoke legacy certificates, and address exceptions | Unified operational standards |
| 7. Optimize | Tune alerts, latency, quotas, renewal windows, and recovery | Continuously monitored lifecycle |

During the pilot, test both happy paths and failure paths: CA unavailable, slow DNS challenges, secret store errors, offline nodes, wrong SAN certificates, failed reloads, and unavailable revocation responders.

## 25. Test Strategy and Acceptance Criteria

### 25.1. Functional Testing

- Enrollment produces CSRs and certificates with accurate SANs/profiles.
- Certificate chains validate to the intended trust anchor.
- Certificates deploy and endpoints present the expected fingerprint.
- Renewals execute ahead of expiry without creating duplicate orders.
- Rotation replaces private keys when required by policy.
- Revocation updates status and is honored by clients per policy.
- Decommissioning removes certificates, revokes identities, and updates inventory.

### 25.2. Security Testing

- Unauthorized principals cannot request out-of-scope SANs.
- Workload A cannot retrieve workload B's private key or certificate.
- CA private keys cannot be exported when policy mandates non-exportable.
- DNS credentials hold permissions only on required zones.
- Certificates with wrong EKU, issuer, SAN, or key algorithm are rejected.
- Revoked or expired certificates are handled properly per client policy.
- Audit logs contain no private keys or enrollment credentials.

### 25.3. Resilience Testing

- Renewals resume after controller restarts.
- Retries do not issue or deploy duplicate certificates.
- An offline node does not cause the overall deployment to report success.
- Rollback never reverts to compromised/revoked certificates/private keys.
- CA/HSM outages trigger alerts and recovery procedures.
- CA/key backups restore under dual control with verified audits.

### 25.4. Acceptance Criteria

The design is considered ready when:

1. All production certificates have an owner, purpose, expiry, and deployment targets.
2. The CA hierarchy and certificate profiles are approved.
3. Private keys are generated/stored per policy and never appear in logs or repositories.
4. Enrollment verifies identities and SANs.
5. Renewals complete prior to expiry with sufficient buffer.
6. All endpoints are verified post-deployment.
7. Revocation behavior is tested against real clients.
8. Rotation and incident runbooks have been rehearsed.
9. The audit trail is queryable by certificate ID, serial, fingerprint, principal, and timestamp.
10. Zero ownerless production certificates or unmanaged endpoints remain, barring approved time-bound exceptions.

## 26. Certificate Profile Policy Example

An illustrative profile for internal service TLS:

~~~yaml
profile:
  name: internal-service-tls
  issuer: internal-production-issuing-ca
  identifiers:
    allowed_types:
      - dns
      - uri
    dns_scope:
      - svc.cluster.local
  key:
    algorithms:
      - ECDSA
    curves:
      - P-256
    exportable: false
    provider: approved-hsm-or-workload-key-provider
  usage:
    key_usage:
      - digitalSignature
    extended_key_usage:
      - serverAuth
      - clientAuth
  validity:
    maximum: 30d
  renewal:
    before_expiry: 10d
    rotate_key: true
  authorization:
    require_workload_identity: true
    require_owner: true
    san_from_identity: true
~~~

This is a conceptual policy, not a configuration ready for direct import into a specific CA or ACME client. Map it to the certificate template, profile, or policy syntax of the chosen platform. Lifetimes and algorithms must align with current standards, compatibility, and internal policies.

## 27. Design Decisions and Trade-Offs

| Decision | Recommended Approach | Accepted Trade-off |
|---|---|---|
| CA hierarchy | Offline root and issuing CAs split by trust domain | More operational work, but bounds blast radius |
| Enrollment | Automated for workloads, approval-gated for special cases | Requires managing identities and automation credentials |
| Private keys | Generated at consumer/HSM, non-exportable where feasible | Can raise integration and recovery complexity |
| Renewal | Automated, early start, with retries and alerts | Requires accurate inventory and CA quota management |
| Key rotation | Generate new key pairs per profile or risk trigger | Requires coordinating endpoints and trust caches |
| Revocation | CRL/OCSP per client capability, paired with emergency controls | Client behavior varies; requires real-world testing |
| Deployment | Versioned secrets and rolling rollouts | Requires tracking per-node status |
| Auditing | Centralized in a separate integrity-protected domain | Increases storage and operational costs |

No single configuration suits every environment. The design must balance protection strength, compatibility, availability, cost, and organizational operational capacity.

## 28. Certificate Lifecycle Design Checklist

- [ ] Public, internal, mTLS, device, and special certificates classified.
- [ ] PKI hierarchy, trust boundaries, and owners defined for each CA.
- [ ] Root CA protected separately; issuing CA keys inside appropriate protection boundaries.
- [ ] Each certificate profile defines SANs, EKU, Key Usage, algorithm, and validity.
- [ ] Enrollment verifies workload/user identity and SAN authorization.
- [ ] Private keys generated securely, separated from CSRs, and never sent to CAs.
- [ ] Certificates validated for chain, SANs, key match, and validity before deployment.
- [ ] Inventory captures serial, fingerprint, issuer, owner, expiry, and deployment targets.
- [ ] Automated renewal includes buffers, idempotency, retries, and jitter.
- [ ] Rotation explicitly specifies whether private keys are replaced.
- [ ] Deployments use rolling/canary rollouts and verify live endpoint fingerprints.
- [ ] Revocation behavior tested with real clients.
- [ ] Decommissioning revokes identities, certificates, and key access permissions.
- [ ] RBAC separates CA administration, RA, operators, workloads, and auditors.
- [ ] Auditing and monitoring track issuance, renewal, rotation, revocation, and CA activity.
- [ ] Runbooks exist for leaf key compromise and CA compromise.
- [ ] CA key backup/restore and trust migrations are rehearsed.
- [ ] Tests cover CA, DNS, HSM, secret store failures, offline nodes, and rollouts.

## Conclusion

Certificate lifecycle design must simultaneously manage identities, certificates, private keys, CAs, endpoints, and operational processes. A sound architecture features a clear PKI hierarchy and trust boundaries, certificate profiles scoped to exact SANs and purposes, identity-verifying enrollment, private keys protected in KMS/HSM or suitable key providers, and a complete inventory with owners and endpoints. Renewal, rotation, revocation, and decommissioning must be orchestrated states verified all the way to consumers. Monitoring, auditing, testing, and incident runbooks detect anomalous certificates, contain compromises, and restore services. When every step is linked by metadata and evidence, certificates stop being manually renewed config files and become governed assets across their entire lifecycle.
