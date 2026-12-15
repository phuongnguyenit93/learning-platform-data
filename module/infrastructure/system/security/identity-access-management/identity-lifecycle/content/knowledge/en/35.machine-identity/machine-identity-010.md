# Machine Identity Inventory in IAM Identity Lifecycle Management

**Machine identity inventory** is the practice of **discovering, identifying, normalizing, correlating, and maintaining records** of the identities that machines, applications, services, and workloads use to authenticate or access resources. A strong inventory answers not just "how many service accounts exist," but also **which workload the identity represents, who is accountable, which credentials it holds, what it can do, where it runs, and whether it is still needed or residual**.

For example, an ordering platform has three microservices using workload identity federation, one legacy database service account, and two partner API keys. If an enterprise merely exports users from its Identity Provider (IdP), principals and keys living outside the IdP are missed. When engineers resign or integrations shut down, those credentials persist unreviewed.

Within the **Identity and Access Management (IAM)** module, inventory ties into **Joiner–Mover–Leaver (JML)**—from identity creation, task-based provisioning, and owner/scope changes through revocation and reconciliation. It connects **IdP/SSO, SCIM, RBAC/ABAC, service account governance, auditing, and reducing residual access**. Machine identities have their own lifecycle, so employee-lifecycle assumptions must never be copied mechanically.

## 1. What Is a Machine Identity?

A **machine identity** is an identity used to authenticate a technical entity or represent a workload. Depending on architecture, that entity may be a server, container, application, device, automated job, software bot, or execution-environment principal.

| Type | Example | Artifacts to Inventory |
|---|---|---|
| **Service account** | Account running ETL jobs | Principal ID, owner, database permissions |
| **OAuth client/service principal** | Client using `client_credentials` | Client ID, issuer, audience, scopes |
| **Managed identity** | Cloud identity attached to VM/app | Resource association, role assignments |
| **Workload identity federation** | CI job exchanging assertion for tokens | Issuer, subject, audience, trust binding |
| **Kubernetes ServiceAccount** | Pod calling internal APIs | Cluster, namespace, bindings, projected tokens |
| **TLS/mTLS identity** | Service holding X.509 cert | Subject/SAN, issuer, serial, expiry |
| **SSH identity** | Key running automation | Public-key fingerprint, where accepted |
| **API key** | Partner integration | Key ID, resource scope, owner, expiry |
| **Database technical account** | User in reporting jobs | Database, grants, consumers |
| **Device identity** | Network gear or IoT | Device ID, certificate/attestation, owner |

**Service identity** and **machine identity** overlap heavily yet are not strictly identical. Machine identity spans **devices, workloads, and machine-to-machine authentication protocols**; a service account is one specific representation.

## 2. Why Inventory Instead of Just Saving an Account List?

A valuable inventory links fragments no single system sees alone:

- **Identity:** who is the principal and which system issued it?
- **Workload:** which process, job, deployment, or device uses it?
- **Credential:** which secret, key, certificate, or federation trust allows authentication?
- **Authorization:** which roles, groups, ACLs, policies, and API scopes are effective?
- **Owner:** who is accountable for business need, changes, and incidents?
- **Lifecycle:** active, migrating, suspended, retiring, revoked, or orphaned?
- **Dependencies:** which services break if credentials expire or are revoked?
- **Evidence:** activity logs, approvals, review timestamps, and reconciliation results.

Incomplete inventories cripple **credential rotation**, leaked-key response, overprivilege detection, and safe technical-account cleanup.

## 3. Distinguishing Identity, Workload, Credential, and Entitlement

Four concepts frequently conflated:

| Concept | Represents | Possible Relationships |
|---|---|---|
| **Machine identity/principal** | Authenticated technical subject | One identity can hold many credentials |
| **Workload/resource** | Running service or process | One workload can use many identities |
| **Credential** | Proof or mechanism to authenticate | One secret may be copied to multiple locations |
| **Entitlement** | Permission on target resources | One identity can hold multiple direct/inherited grants |

For instance, an app has principal `orders-sync-prod`, two concurrently active certificates during rotation, and permissions `orders.read`, `queue.publish`. **Counting certificates as two identities is wrong**; counting only the principal without tracking certificates misses risk when an old key goes unrevoked.

Conversely, a workload may use a **managed identity in the cloud** while keeping an **old API key in a pipeline**. Link both paths so teams do not falsely assume static secrets are gone.

## 4. Minimal Inventory Schema

An inventory record needs a **stable ID**, links to authoritative sources, and verifiable attributes:

| Field | Role | Example Value |
|---|---|---|
| `machineIdentityId` | Normalized internal key | `mid-orders-prod-07` |
| `principalId` | Identifier at issuer/cloud/app | `spn-1984` |
| `identityType` | Service account, client, cert… | `workload-federation` |
| `issuerOrAuthority` | Authenticating system | `cloud-iam-prod` |
| `workloadId` | Link to service/job/device | `orders-worker` |
| `ownerTeamId` | Accountable team | `team-commerce` |
| `technicalContact` | Operational point of contact | `sre-oncall` |
| `businessPurpose` | Justification for existence | Sync order status |
| `environment` | Production, staging… | `production` |
| `tenantId` | Customer/organizational boundary | `tenant-a` |
| `resourceScopes` | Accessible resources | `orders-api`, `queue-a` |
| `credentialReferences` | Vault/issuer refs; never raw secrets | `vault://ref-123` |
| `entitlementRefs` | Roles, groups, ACLs, policy bindings | `orders-reader` |
| `lifecycleStatus` | Lifecycle status | `active` |
| `createdAt`, `lastReviewedAt` | Age and review evidence | Timestamp |
| `lastObservedUse` | Activity signal with source and freshness | Timestamp |
| `sourceOfTruth` | System owning the record | `workload-registry` |

This is an **illustrative conceptual schema**, not a mandatory SCIM or vendor structure. Additional fields may cover region, classification, SLA, incidents, credential expiry, and partners.

**Never store passwords, private keys, access tokens, refresh tokens, OTPs, or plaintext API keys in the inventory.** Keep only IDs, non-sensitive fingerprints/metadata, and RBAC-protected secret-store references.

## 5. Stable Identifiers and Multi-Source Correlation

Names like `prod-service`, account emails, or cert CNs can collide or change. Separate:

1. **Inventory ID:** durable key joining internal records.
2. **Provider principal ID:** ID issued by the issuer or target resource.
3. **Credential ID/fingerprint:** identifier for each individual key/certificate.
4. **Workload ID:** stable identifier for the app, job, device, or deployment.
5. **Resource/tenant/environment ID:** exact scope of identity and live permissions.

For instance, `payment-bot` in staging and production **are not the same identity**. Never merge solely by matching names; confirm issuer, tenant, principal ID, owner, and linked workload.

Specifically when **certificates renew**, one service acquires new certificate serials. Inventories must track which certificate **superseded** which, rather than treating every new serial as a brand-new application.

## 6. Discovery Sources for Machine Identities

| Source | Commonly Discovers | Limitations |
|---|---|---|
| **Cloud IAM** | Principals, managed identities, role bindings | Misses secrets stored in external apps |
| **IdP/Active Directory** | Service accounts, groups, SPNs | Misses many cloud-native workloads |
| **Authorization server** | OAuth clients, credentials, grant metadata | Often lacks workload owner |
| **Kubernetes** | ServiceAccounts, RBAC bindings, namespaces | Misses credentials outside cluster |
| **Certificate authority/PKI** | Cert issuance/revocation/expiry | Certs do not always map directly to workloads |
| **Secret manager/vault** | Secret references, versions, access metadata | Externally copied secrets are invisible |
| **CI/CD and IaC** | Runner identities, trust, declared roles/policies | Declarations may diverge from runtime |
| **Applications/databases** | Local technical accounts, ACLs, grants | Lack linkage to central identity |
| **API gateway/resource servers** | Key IDs, token subjects, API usage | Shows usage events, not full identity context |
| **CMDB/workload registry** | Business purpose, owner, dependencies | Goes stale without sync |
| **Partner register** | Contracts, sponsors, integration accounts | Does not show every active credential |

**Never treat one source as comprehensive.** Combine discovery across identity issuers and **target systems actually granting/enforcing access**.

## 7. Discovery → Correlation → Governance Flow

```mermaid
flowchart TD
    A[Cloud, IdP, PKI, Vault, Kubernetes, SaaS, CI/CD] --> B[Collect metadata with source and timestamp]
    B --> C[Normalize principal, credential, workload, resource IDs]
    C --> D[Multi-source correlation]
    D --> E{Valid owner and purpose?}
    E -->|No| F[Orphan / investigate with SLA]
    E -->|Yes| G[Classify risk and effective permissions]
    F --> H[Assign owner, verify dependencies]
    H --> G
    G --> I[Joiner / Mover / Leaver governance]
    I --> J[Review and reconciliation]
    J --> K[Remediate, rotate, reduce scope, revoke]
    K --> L[Readback, audit, update inventory]
```

An inventory program must not stop at **CSV exports**. Records must update on creation, credential rotation, workload migration, owner changes, or service retirement, while flagging out-of-band provisioning drift.

## 8. Agent-Based and Agentless Discovery

Multiple discovery techniques can combine:

- **API-first/agentless:** reading metadata from cloud IAM, vaults, directories, certificate managers, and app APIs.
- **Agent-based:** least-privilege host software observing local service identities and credential references.
- **Configuration/IaC analysis:** scanning manifests, policy-as-code, deployments, and pipelines.
- **Log analytics:** correlating token subjects, certificate fingerprints, or API key IDs from auth events.
- **Attestation/owner surveys:** having operations teams claim uncorrelated identities.

No single tool guarantees finding every identity; local secrets, offline devices, or third-party SaaS may require owner attestation and manual checks.

**Discovery must never turn into mass collection of plaintext secrets.** Request read-only metadata permissions and protect sensitive topology, service names, subjects, and policies.

## 9. Inventorying Effective Access, Not Just Declared Entitlements

A machine identity can gain permissions via **RBAC**, **ABAC**, resource ACLs, or inheritance. Inventories must trace **grant paths**:

```text
Machine identity
   -> direct cloud role
   -> group membership
   -> inherited project/organization policy
   -> resource ACL
   -> conditional ABAC rule
   -> API token scope/audience
   -> effective access at target resource
```

For example, `invoice-exporter` needs to read one view, yet inherits `database-owner` from a parent project. Listing only the direct `report-reader` role hides inherited admin privileges.

With ABAC, access also depends on **time, environment, tenant, resource attributes, and runtime context**, which static role sets cannot fully capture. Store **policy references, conditions, and authorization test evidence** where needed.

## 10. Risk-Based Classification

| Criterion | High-Risk Indicator |
|---|---|
| **Privilege** | Can grant roles, edit IAM policies, delete logs |
| **Data sensitivity** | Reads/writes PII, financial data, or secrets |
| **Credential type** | Long-lived, shared, or unrotated secrets |
| **Environment** | Production, critical infrastructure, or cross-tenant |
| **Trust boundary** | External partners, third-party federation issuers |
| **Owner/purpose** | Unowned or unclear purpose |
| **Exposure** | Secrets in source code, pipelines, images, or logs |
| **Reachability** | Tokens accepted across many APIs/resources |
| **Lifecycle** | Expired, retired, unreviewed, or lacking expiration |
| **Detection** | Lacks auditing or anomaly detection |

Never equate **rarely used identity** with **unneeded identity**. A disaster-recovery workload may run only during crises; confirm purpose and runbooks rather than deleting on low `lastUsed`.

## 11. Machine Identity and the Joiner Lifecycle

Machine Joiner is when a new workload or trust path is created:

1. **Workload owner registers purpose**, environment, and required resources.
2. System assigns a clear **machine identity ID** and owner.
3. Evaluate entitlements under **least privilege/Just Enough Access**.
4. Choose auth mechanism: managed identity, federation, or platform-managed credentials where suitable.
5. Configure roles, resource scopes, audiences, and effective dates.
6. Store credential metadata/references and rotation/revocation procedures.
7. Provision via corresponding APIs/cloud IAM/connectors.
8. **Read back and run positive/negative authorization tests.**
9. Update inventory and set risk-based review schedules.

**A human IdP/SSO is not always where machine identities are provisioned.** A workload can obtain tokens via federation without existing as a SCIM user in SaaS.

## 12. Machine Identity and the Mover Lifecycle

Machine Mover occurs when:

- A service promotes from staging to production.
- A job moves from project A to B.
- A workload migrates cloud accounts or tenants.
- API scopes or target resources change.
- Owner teams shift during reorganizations.
- Static secrets migrate to workload federation.
- Roles evolve or a service splits into multiple components.

Safe workflows must **recompute desired access, grant new scopes, and revoke old scopes**. Inventories should link predecessor/successor identities to catch lingering old credentials.

For instance, `analytics-batch` leaves project A yet retains a service principal holding permissions on A. That is **Mover residual access** requiring review and deprovisioning—not just updating architecture diagrams.

## 13. Machine Identity and the Leaver Lifecycle

When a workload retires, a partner contract ends, or a device is decommissioned:

1. Identify all consumers and dependencies of the identity.
2. Distinguish planned retirement from compromise requiring immediate blocking.
3. Stop task triggers or cut over to replacement identities where applicable.
4. Revoke credentials, OAuth client secrets/certificates, or unnecessary federation trust.
5. Remove direct and inherited roles, groups, ACLs, and policy bindings.
6. Check active access tokens/sessions and applicable termination steps.
7. Disable/delete principals per capability and evidence-retention rules.
8. Read back permissions at issuers and resource servers; run deny tests.
9. Update status to `revoked/retired`, owner, and completion time.
10. Watch for accidental re-provisioning by IaC/GitOps or connector retries.

**Deleting a secret from a vault does not prove credentials are blocked at the issuer.** **SCIM `active=false` is not a universal standard for revoking OAuth clients, tokens, or cloud roles.** Verify state where access is actually enforced.

## 14. Separating Workload Leaver From Human Owner Leaver

A common mistake: the engineer who created a service account leaves, so the org immediately deletes the technical account—causing outages for still-running workloads.

| Event | Priority Action |
|---|---|
| **Human Joiner** joins ops team | Grant personal access to workload admin tools per policy |
| **Human Mover** changes team | Remove old vault/CI/CD access; transfer approvals |
| **Human Leaver** resigns | Revoke human credentials and secret-edit/read access |
| **Machine Joiner** creates new service | Create principal, scope, owner, and lifecycle record |
| **Machine Mover** changes purpose/scope | Migrate access, rotate/cut over as needed |
| **Machine Leaver** retires workload | Block access paths and decommission |

**Owner change does not equal workload shutdown.** Inventories must enable controlled ownership handovers and flag workloads lacking accountable stewards.

## 15. Credential Inventory and Rotation Readiness

A principal can hold multiple keys, certs, or secrets concurrently for zero-downtime rotation. Record:

- Credential IDs or fingerprints **unusable as secrets**.
- Credential type and issuer/CA.
- Issuance time, expiry, algorithm/strength where relevant.
- Active, expiring, revoked, or expired status.
- Referencing workloads/consumers.
- Secrets manager or credential host.
- Rotation policy and owner.
- Most recent usage signal, with source and confidence level.
- Post-rotation or post-revocation test results.

For certificates, understand that **expiration and revocation status** are not enforced identically by every relying party; OCSP/CRL or trust checks depend on the application. Never claim CA revocation alone terminates every live connection instantly.

## 16. OAuth, Tokens, and Workload Federation in Inventory

For M2M OAuth, catalogs should separate:

| Component | Key Attributes |
|---|---|
| **OAuth client** | Client ID, authorization server, owner |
| **Client authentication** | Secret, certificate, private-key JWT, or other mechanism |
| **Access token** | Issuer, audience, scopes, TTL; **never store token values** |
| **Resource server** | Accepting APIs and validation policies |
| **Federated subject** | Issuer, subject, audience, and trust rules |
| **Principal mapping** | Which principal a workload assertion maps to |
| **Revocation design** | How new tokens are blocked and old tokens handled |

**OIDC ID tokens are not access tokens for calling APIs.** Inventories must trace access-token issuance paths and effective rights at resource servers. Revoking a trust binding stops fresh tokens while old tokens remain usable during their TTL—a risk that must be tracked.

## 17. SCIM, IdP, SSO, and Machine Identity

| Component | Contribution to Inventory | Do Not Assume |
|---|---|---|
| **IdP/Directory** | Supported accounts, groups, owners, or SPN metadata | Contains every machine identity |
| **SSO/OIDC/SAML** | Trust/federation details and corresponding sessions | SSO syncs all M2M credentials |
| **SCIM** | User/Group provisioning on supporting apps | Universal protocol for certificates/OAuth clients |
| **Cloud IAM** | Principals, role assignments, managed identities | Automatically captures complete business purpose/owner |
| **PKI** | Cert, issuer, expiry, revocation metadata | Knows which service uses every cert |
| **RBAC/ABAC/PBAC** | Permission models, conditions, effective policies | Role names reveal real scope |
| **PAM/Secrets manager** | Credential references, access/rotation metadata | Deleting vault record revokes at issuer |
| **Audit/reconciliation** | Tracks observable rights and drift | Replaces runtime authorization |

Inventories must **span diverse technologies** rather than relying on one human-oriented provisioning protocol.

## 18. Partner and Cross-Tenant Machine Identities

A B2B integration may use service principals, API keys, or certificates to read data under contract. Inventories must track:

- **Partner ID, sponsor, contract ID, and end date.**
- Permitted **tenant/resource scopes** and data classifications.
- Which partner workloads consume the principal/credential.
- Who holds rotate/revoke authority and emergency contacts.
- Trusted federation issuers or OAuth clients.
- All local tokens, roles, and ACLs within contract scope.
- **Cross-tenant deny** tests and contract-end revocation plans.

**Partners still authenticating humans via partner IdPs does not mean service integrations stay authorized.** Machine-to-machine permissions must be revoked independently when contracts expire.

## 19. Privileged Service Accounts and SoD

Machine identities sometimes carry elevated privileges for deployment automation, rotation, or recovery. Inventories should flag:

- Principals holding `owner` at cloud org, tenant, or cluster level.
- Identities able to grant roles, alter policies, erase logs, or read secrets.
- One workload that both **initiates** and **self-approves** business transactions.
- CI/CD pipelines able to edit code, approve changes, and deploy without independent gates.
- Credentials shared between production and staging.
- Break-glass rights embedded into routine jobs.

**Separation of Duties (SoD)** applies beyond human identities. Whenever a workload can execute an entire high-risk chain unchecked, assess separating identities, approvals, and transaction enforcement.

## 20. Inventorying Residual Access and Orphan Identities

An **orphan machine identity** lacks an identifiable owner, valid purpose, or verifiable workload. Still, low usage alone does not automatically mean orphaned.

Signals warranting investigation:

| Signal | Must Verify |
|---|---|
| Principal without owner | Is the workload running? Who is accountable? |
| API key with unclear consumer | Is there a periodic/offline consumer? |
| Service account in closed project | Was a job migrated without updating records? |
| Expired cert still bound to device | Is the device still trusted/active? |
| Two identities for one workload | Active rotation/cutover or duplicate access? |
| Long-lived unrotated credential | Is a better managed mechanism available? |
| Broad admin role on rarely used account | Does it serve disaster recovery? |
| Disabled IdP account yet API stays active | Are local keys, sessions/tokens, or direct ACLs present? |

Never auto-delete suspicious identities prior to dependency checks if outage risk is high. However, if compromise is indicated, **prioritize blocking access** per runbook while preserving service continuity safely.

## 21. Reconciling Desired State vs. Observed State

```text
desired = identities_and_permissions(
    active_workloads, approved_purpose, JML_state, policy
)
observed = discover(
    issuers, directories, cloud_iam, apps, groups, ACLs, trust_paths
)

unmanaged = observed.identity_ids - desired.identity_ids
excess_access = observed.effective_permissions - desired.permissions
missing_access = desired.permissions - observed.effective_permissions
```

Conceptual model. Simple set subtraction misses ABAC context, inherited roles, token caches, and explicit deny policies. Real systems must explain **grant sources and runtime conditions**.

Closed-loop workflow:

1. Read identities and entitlements from both issuers and target systems.
2. Correlate using stable IDs; never merge by name alone.
3. Link owners, workloads, environments, and relationship statuses.
4. Compute effective rights and active trust/credential paths.
5. Classify excess access, orphans, missing rights, and exceptions.
6. Assign owners and decide Keep/Reduce/Revoke per risk.
7. Execute via cloud APIs, issuers, directories, or appropriate connectors.
8. **Read back** and run negative authorization tests where risk dictates.
9. Track unresolved drift and continuously refresh the inventory.

**HTTP 200/204 from a provisioning connector is insufficient proof that entitlements ended.** Verify at enforcing systems or disclose verification limits.

## 22. Automating Inventory Updates

A living inventory should combine **event-driven updates** with periodic sweeps:

- Principal creation/deletion in cloud IAM.
- Certificate issuance/revocation in PKI.
- Secret and OAuth credential creation/rotation/revocation.
- Workload deployment/retirement in CI/CD or Kubernetes.
- Role/group, ABAC policy, or trust binding changes.
- Owner/team transfers and partner contract updates.
- Mover/Leaver events for staff holding secret-management rights.
- Alerts on credential exposure, token abuse, or out-of-band permissions.
- Access reviews, recertification, and reconciliation outcomes.

Handle **duplicate events, out-of-order delivery, eventual consistency, and retries**. A delayed `delete` arriving ahead of `create` must not corrupt records; apply versions/generations and authoritative readbacks.

Records can separate **observed timestamp** from **last confirmed timestamp** to distinguish fresh telemetry from owner-attested state.

## 23. Auditing and Protecting the Inventory Itself

Machine inventories reveal infrastructure topology, API lists, trust boundaries, and secret locations; **restrict read/write permissions** tightly.

Change logs should capture:

- Human or automation modifying inventory records.
- Data source, resource/principal ID, and timestamp.
- Changes to owner, purpose, environment, scope, and lifecycle.
- Policy versions and approvals for sensitive permissions.
- Credential metadata/fingerprints, **never raw secrets**.
- Discovery, exception, reconciliation, and readback results.
- Correlation IDs linking inventory, change requests, incidents, and provisioning.
- Reviewer evidence and exception expiration dates.

Never let a workload arbitrarily edit **its own roles and the audit logs proving what roles it holds**. Audits require integrity and independent administrative governance.

## 24. Inventory Quality Metrics

| Metric | Meaning |
|---|---|
| **Identity discovery coverage** | Share of in-scope systems/identity types collected |
| **Owner coverage** | Share of identities with valid active owners |
| **Workload correlation rate** | Share of principals linked to concrete workloads |
| **Orphan identities** | Principals missing owner/purpose/workload |
| **Stale inventory records** | Records unverified for an extended window |
| **Credential expiry risk** | Expiring credentials lacking rotation plans |
| **Long-lived secret count** | Count of aged/high-risk static secrets |
| **Excess privileged identities** | Principals holding permissions beyond duties |
| **Reconciliation coverage** | Share of identities/entitlements read back at targets |
| **Verified revoke rate** | Share of revocations backed by deny evidence |
| **Mover residual access** | Old resource/tenant access persisting post-change |
| **Leaver owner drift** | Departed employees retaining secret-management access |
| **Cross-tenant trust exposure** | Trust bindings outside tenant/contract bounds |

**Finding more machine identities does not automatically mean worse security**: it often reflects better inventory completeness. Pair counts with coverage, accuracy, risk, and remediation speed.

## 25. Practice Example: Inventorying a CI/CD Pipeline

Suppose a pipeline deploys an app to cloud production. Inventory collects:

| Object | Finding | Assessment |
|---|---|---|
| CI runner | Workload `deploy-orders` | Needs owner and project |
| Federated subject | Specific repo and branch | Verify issuer/audience/subject binding |
| Cloud principal | `orders-deployer` | Confirm tenant/environment |
| Role grant | Deploy and secret-read rights | Exceeds namespace scope? |
| Old secret | API key remains in vault | Are any consumers still using it? |
| Owner | Engineer Moved | Transfer owner and remove personal access |
| Deployment IaC | Role bindings in code | Check drift against cloud IAM |
| Audit | Token requests and deployments | Proof of legitimate usage |

If federation is live while an old API key stays active, the inventory must record **both credential paths** for that workload—never declaring `"secrets eliminated"` simply because the new CI config stopped referencing the key.

## 26. Common Implementation Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Exporting only AD service accounts | Misses cloud/PKI/API keys | Multi-source discovery |
| Merging records by display name | Mixes staging/prod or tenants | Use principal IDs and issuers |
| Omitting owner/purpose | Unclear whether to keep or revoke | Ownership attestation |
| Storing plaintext keys in catalog | Leaks credentials via inventory tool | Store references/fingerprints only |
| Counting every certificate as a workload | Skewed metrics during rotation | Separate identity–credential mapping |
| Ignoring inherited permissions | Misses admin rights | Effective entitlement mapping |
| Relying purely on `last-used` | Breaks disaster-recovery identities | Verify owners and business purpose |
| Deleting key from vault without revoking issuer | Copied keys keep working | Revoke at authenticating source |
| Closing on SCIM success | App roles remain live | Readback and deny tests |
| Out-of-sync IaC/GitOps | Identities/roles get recreated | Fix desired state and reconcile |
| Not updating after Human Leaver | Former staff retain secret access | JML and credential custody |
| Letting workloads edit the catalog | Conceals excess privileges | Separate admin and audit rights |

## 27. Adoption Checklist

- [ ] Defined scope of systems and machine identity types to discover.
- [ ] Every principal carries stable ID, issuer, tenant, and environment.
- [ ] Identities map to concrete workloads or devices.
- [ ] Active owners and emergency contacts are assigned.
- [ ] Business purpose, resource scopes, and effective access are documented.
- [ ] Credentials store only metadata and references—zero secrets.
- [ ] Rotation, expiry, revocation, and cutover plans exist.
- [ ] Nested groups, inherited roles, and direct grants are identified.
- [ ] Federation trust specifies exact issuer, subject, and audience.
- [ ] Partner integrations track sponsors/contracts and end dates.
- [ ] Human Mover/Leaver triggers secret-management access reviews.
- [ ] Machine Mover/Leaver follows scope-reduction or retirement workflows.
- [ ] Periodic discovery, event-driven updates, and reconciliation operate.
- [ ] Deprovisioning evidence includes readback and deny tests where needed.
- [ ] Inventory enforces RBAC on viewers/editors, audits, and retention policies.
- [ ] Orphan identities and exceptions have owners and deadlines.

## 28. Self-Check Questions

**Scenario A:** Cloud has one principal with three keys during rotation. How many machine identities should be counted? **One principal** if all three keys belong to that principal; the inventory tracks each credential separately.

**Scenario B:** A technical account has shown zero activity for months. Can it be deleted automatically? **Not on `last-used` alone**; check owner, purpose, and consumers, especially standby/DR workloads.

**Scenario C:** The employee who built a pipeline leaves while deployments still run. Should the service principal be deleted immediately? **Not automatically**; revoke personal access, transfer ownership, and evaluate the workload.

**Scenario D:** A direct role was removed yet the workload retains access via inherited policy. Does listing only direct roles suffice for the inventory? **No.** Compute effective rights and inheritance paths.

**Scenario E:** CI config dropped an API key, yet the key remains active at the issuer. How should the inventory handle it? **Record the residual credential path**, verify consumers, and perform verified revocation.

**Scenario F:** A partner holds a federated subject covering multiple tenants despite contracting only for tenant A. What is the risk? **Overly broad trust**; constrain subject/audience/tenant and resource permissions.

**Scenario G:** A connector reported deprovisioning succeeded, yet the API still accepts old tokens. Can revocation be marked verified? **Not yet.** Inspect token technical bounds and actual target authorization behavior.

## Key Takeaways

**Machine identity inventory** governs **the map connecting principals, workloads, credentials, access rights, owners, and lifecycles**, rather than merely counting accounts. A trustworthy inventory must **discover across multiple sources, rely on stable IDs, correlate auth paths, understand effective entitlements, update via events, and reconcile live permissions**. Combine **Joiner–Mover–Leaver for both workloads and stewards, IdP/SSO, SCIM, RBAC/ABAC, service account governance, auditing, and reconciliation** to preserve operational continuity while **detecting and revoking residual machine credentials and privileges**.
