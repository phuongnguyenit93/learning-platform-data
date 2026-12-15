# Service Identity Inventory in IAM: Visibility, Ownership, and Machine Identity Governance

**Service identity inventory** is the practice of **discovering, identifying, normalizing, correlating, and maintaining a trusted catalog of non-human identities** used by applications, services, servers, containers, pipelines, or automated tasks to authenticate and access resources. A useful inventory does not merely answer **"how many service accounts exist?"**—it also shows **which workload this identity belongs to, who is accountable, how it authenticates, what permissions it holds, where it runs, whether it is still needed, and when it must be revoked**.

For example, a reporting system has a `report-sync-prod` pipeline using a service principal to call the Reporting API. The pipeline also has a Kubernetes `ServiceAccount` and fetches secrets from a vault. If the inventory records only "one user named `report-sync`," the IAM team may miss **two technical identities, multiple credentials, and several grants** tied to that single workload. When the employee owning the pipeline resigns, the enterprise risks leaving an unowned API key behind or mistakenly deleting a principal and breaking production reporting. Proper inventory links these entities without conflating them.

This lesson belongs to the **Service identity** chapter of the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE` module. The module focuses on identity lifecycle management under **Joiner–Mover–Leaver (JML)**: verification, account creation, provisioning, review, and revocation upon role changes. Service identity inventory is the foundation connecting **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing**, and reducing residual access across automated systems.

After this lesson, you will be able to define machine-identity inventory scope; distinguish identity, account, credential, role, and workload; identify data sources and identifier keys; build owned inventory records; detect orphan principals, stale secrets, and broad privileges; reconcile desired–observed–effective permissions; organize registration, review, and decommission workflows; and enforce controls when human owners undergo Joiner–Mover–Leaver.

## 1. Why inventory service identities?

In many organizations, the number of **non-human identities (NHI)** can grow large because every app, job, environment, and integration needs to authenticate. Machine identities rarely appear in employee directories, lack a direct HR manager, and can be created via Terraform, CI/CD, cloud consoles, or manual target-side changes.

Typical risks:

- **Incomplete visibility:** local service accounts, application principals, API clients, or robot accounts sit outside the central IdP.
- **Unclear ownership:** the creator transferred teams or left; nobody knows what the principal still serves.
- **Long-lived credentials:** passwords/API keys/service principal secrets go unrotated, with nobody knowing where they are used.
- **Overly broad permissions:** a job needing only report writes holds tenant-wide admin roles.
- **Shared identities:** multiple workloads share one account/key, hindering attribution and revocation.
- **Drift:** IaC/policies declare one scope while direct target grants are wider.
- **No expiration:** PoC principals keep production access long after the project ends.
- **Hard offboarding:** an employee hits Leaver yet credentials they knew or owned keep working.
- **False sense of security:** an account shows no usage in logs, yet telemetry is missing or permissions remain exploitable.

**Inventory does not replace credential protection or authorization on its own.** It establishes **visibility and clear ownership** so provisioning, monitoring, key rotation, and revocation can execute accurately.

### 1.1. Questions an inventory must answer

| Question | Example verifiable answer |
| --- | --- |
| Which identity is this? | `spn-report-sync-prod`, immutable principal ID of the cloud tenant |
| Which workload does it serve? | `report-sync`, production deployment, approved runbook |
| Who is accountable? | Analytics Platform team; primary owner and backup |
| Where does it live? | Cloud account A, Kubernetes namespace `reporting` |
| How does it authenticate? | Workload federation or credential reference in vault |
| What permissions does it have? | `reports.write` for `org-17` only |
| Where do permissions come from? | IaC role assignment and approved service onboarding |
| Is it still used? | Last-seen API event with telemetry source and confidence |
| Does it follow least privilege? | Reconciled desired–observed–effective permissions |
| When must it be re-evaluated? | Review due date or owner/deployment change event |
| How is it revoked? | Target-specific deprovisioning + credential revoke + readback |

**A spreadsheet row containing only a name, a password, and a note saying "used in production" is not a proper inventory**. Never store raw passwords/secrets in inventory tables.

## 2. What is service identity? Do not conflate every entity

**Service identity** is an identity used to prove **who a service, workload, or automated program is** when calling another system. Names and mechanisms vary by platform.

| Concept | Meaning | Example |
| --- | --- | --- |
| **Workload** | Running software/task | `report-sync`, `payment-worker` |
| **Service identity / principal** | Subject identified by a trusted system | Cloud service principal, managed identity |
| **Service account** | Account dedicated to a program or service | DB/OS account, Kubernetes `ServiceAccount` |
| **Credential** | Means to prove identity | Password, secret, private key, certificate, token |
| **Session** | Active authentication or usage state at a point in time | Cloud STS session, DB connection, OAuth token |
| **Role/entitlement** | Granted capabilities | `storage.objectViewer`, `billing.read` |
| **Grant/assignment** | Provenanced permission relationship | Principal assigned a role on a resource |
| **Human owner** | Person accountable for governance | Engineer in a platform team |
| **Technical owner team** | Team managing service lifecycle | `platform-analytics` |
| **Resource/permission owner** | Party deciding permissions on resources | Data owner or API owner |

**One workload may use multiple service identities**, and one identity may be reused across multiple workloads (something generally worth restricting). A service identity can also have **multiple active credentials** during rotation. Therefore, never assume a 1:1 relationship across all cases.

### 2.1. Common identity categories

- **OS/domain service account:** Linux/Windows or directory account used by daemons, services, or scheduled tasks.
- **Directory/IdP application principal:** registered application or service principal authenticating, calling APIs, and receiving permissions.
- **OAuth/OIDC client:** client identity identified by `client_id`; depending on client type, may use secrets, private keys, mTLS, or other mechanisms.
- **Cloud workload identity:** service account, managed identity, or IAM principal attached to a workload.
- **Kubernetes `ServiceAccount`:** Kubernetes API identity for pods/workloads, often paired with audience- and lifetime-bound tokens per cluster mechanics.
- **CI/CD runner, automation bot, integration user:** principal serving builds, deployments, syncs, or SaaS connectors.
- **Application database user/role:** DB identity for connecting and accessing schemas.
- **Certificate-based identity:** workload authenticated via certificates, e.g., mTLS services.
- **Federated workload identity:** workload obtaining short-lived credentials via trust with an external issuer instead of holding long-lived secrets.
- **SaaS robot account:** integration account used when products lack dedicated machine principals.

**An ordinary human user account reused by scripts does not automatically become a well-designed service identity.** If automation uses an employee's username/password, inventory must flag it as an **attribution and credential-lifecycle risk** so it can migrate to a proper machine identity.

### 2.2. How do human identity and service identity differ?

| Comparison dimension | Human identity | Service/workload identity |
| --- | --- | --- |
| Subject | Employees, contractors, partners | Applications, jobs, machines, services |
| Lifecycle source | HRIS, contractor/partner registry | Service catalog, CMDB, IaC, deployment registry |
| Authentication | Passkey/MFA/SSO, per policy | Credentials, workload attestation, federation, mTLS |
| Access review | Manager + app/data owner | Workload owner + API/resource owner |
| Change cadence | Per JML, project, job role | Per deployment, service lifecycle, rotation, environment |
| Revocation | Offboarding and target deprovisioning | Decommission workload, revoke trust/credentials/grants |
| Audit | Who performed the action? | Which workload, which run, who initiated/approved? |
| Risk | Privilege creep after Mover | Orphan principals / long-lived secrets, reuse, and drift |

**Interactive SSO and human MFA are not a mandatory recipe for every workload**. Instead of forcing bots to enter OTPs, use appropriate machine authentication and avoid turning employee accounts into shared credentials.

## 3. Inventory scope: beyond principals in the IdP

A complete inventory must define **which systems serve as object sources** and **which systems serve as usage-evidence sources**.

| Surface | Discoverable items | Useful signals |
| --- | --- | --- |
| **IdP / directory** | Application registrations, service principals, domain service accounts, groups | Principal ID, grants, owner, status |
| **Cloud IAM** | Managed identities, IAM service accounts, roles, bindings, trust relationships | Resource scope, policies, last-used if available |
| **Kubernetes** | `ServiceAccount`s, `RoleBinding`s, `ClusterRoleBinding`s, token/secret references | Namespace, workload mapping, API rights |
| **OS / host** | Local/domain accounts running services, scheduled task identities | Service config, login policy, host owner |
| **Database** | Application users, database roles, credential mappings | Schema/table privileges, connection records |
| **CI/CD** | Runner identities, deployment service connections, environment credentials | Pipeline/repo/project, protected environments |
| **Secrets manager / PKI** | Secret/key/certificate metadata, leases, rotation state | Credential ref, issuer, expiry, consumers |
| **SaaS / integrations** | API clients, integration accounts, application permissions | App scope, owner, last activity |
| **Service catalog / CMDB** | Workloads, environments, business services, owners | Purpose and dependencies |
| **IaC / GitOps** | Desired principals, assignments, and trust policies | Configuration source of truth, drift |
| **Audit / SIEM / API gateway** | Authentication and API usage | Last observed use, actor, credential ID if present |
| **Network / service mesh** | Service-to-service identities and mTLS authorization | Workload-to-workload flows, certificate issuers |

Not all platforms expose identical discovery APIs. Nor is **every service identity managed by SCIM**: SCIM mainly provides user/group provisioning schemas and protocols depending on system support, rather than inventorying all cloud IAM, credentials, or workload runtimes.

### 3.1. Inventory coverage is a mandatory metric

An inventory is trustworthy only when it explicitly states:
- Which tenants, subscriptions, projects, accounts, clusters, namespaces, and databases were scanned.
- Which sources had **full** read access vs. partial read access.
- Collection timestamps and acceptable freshness.
- Sources lacking connectors.
- Pagination errors, rate limits, ACL blocks, timeouts, or missing read permissions.
- Principal types unsupported by a given source's listing APIs.

**Not seeing a principal does not mean it does not exist** if the connector lacked permission or failed to scan all resource scopes.

## 4. Data model: minimum inventory record

An identity record should separate **identity metadata** from credential secrets and runtime/session details.

| Group | Required fields | Meaning |
| --- | --- | --- |
| **Canonical identity** | `serviceIdentityId`, `principalType` | Stable internal key and classification |
| **Native identity** | `provider`, `tenant/account/project`, `nativePrincipalId` | Provider-side identifier |
| **Name and description** | `displayName`, `purpose` | Human-readable business mission |
| **Linked workload** | `workloadId`, `deploymentRef` | Which component the principal serves |
| **Environment** | dev/staging/prod, region/cluster/namespace | Actual operational scope |
| **Ownership** | `ownerTeamId`, `technicalOwnerId`, `backupOwnerId` | Accountability |
| **Governance source** | `createdBySource`, `managedBy`, `iacRef` | Who manages the lifecycle |
| **Status** | `lifecycleStatus`, `observedStatus` | Managed, orphan suspected, retired… |
| **Permissions** | `entitlementRefs`, `grantSources`, `resourceScopes` | Capabilities and grant basis |
| **Credential references** | `credentialIds`, `authMethod` | Existing credentials without storing secret values |
| **Trust configuration** | `issuer`, `audience`, `subjectConditions` | Workload federation boundaries |
| **Lifecycle** | `createdAt`, `lastReviewedAt`, `reviewDueAt`, `retireAfter` | Governance schedule |
| **Activity** | `lastObservedUseAt`, `telemetrySource`, `confidence` | When used and strength of evidence |
| **Collection** | `collectedAt`, `sourceVersion`, `completeness` | Data freshness and quality |
| **Audit** | `correlationId`, `policyVersion`, `changeRef` | Decision and change traceability |

**Never store raw passwords, access tokens, refresh tokens, private keys, or certificate private material in the inventory**. Storing access-controlled references to vault/PKI/credential metadata suffices for governance.

### 4.1. Never use `displayName` as a primary key

Names like `report-sync`, `svc-prod`, or `default` can collide across tenants/projects/namespaces. Email aliases or client display names can change. Stable keys should combine **native immutable ID + security boundary** suited to the principal type, alongside an inventory-managed canonical ID.

For example:
- Cloud principal: provider + tenant/account ID + object/principal ID.
- Kubernetes `ServiceAccount`: cluster identity + namespace + `ServiceAccount` name, plus **native UID** to distinguish recreated objects with the same name.
- Database account: database instance/cluster + native user identifier.
- OAuth client: authorization server/issuer + client ID per product model.

**Never assume client IDs or usernames are globally unique across an enterprise.**

## 5. Structured inventory record example

This is an **illustrative design YAML**, not a mandatory schema for cloud providers, SCIM, or any specific IAM product:

```yaml
serviceIdentityId: nhi-000842
principalType: CLOUD_SERVICE_PRINCIPAL
displayName: report-sync-prod
provider:
  name: example-cloud
  tenantId: tenant-17
  nativePrincipalId: principal-9bb1
workload:
  workloadId: report-sync
  serviceCatalogRef: svc-reporting-29
  environment: production
  deploymentRef: reporting/prod/report-sync
ownership:
  ownerTeamId: analytics-platform
  technicalOwnerIdentityId: iam-user-1042
  backupOwnerIdentityId: iam-user-1175
  approvalOwnerTeamId: reporting-api
purpose: Synchronize approved monthly reports
auth:
  method: WORKLOAD_FEDERATION
  issuerRef: ci-issuer-prod
  subjectConditionRef: trust-rule-118
  allowedAudienceRef: reporting-api
credentials:
  - credentialId: federation-trust-118
    credentialType: FEDERATED_TRUST
    secretMaterialStoredHere: false
authorization:
  - grantId: grant-0901
    action: reports.write
    resourceScope: org-17
    source: infra-as-code
    approvalRef: AR-470
lifecycle:
  status: MANAGED
  registeredAt: "2026-10-15T08:00:00Z"
  lastReviewedAt: "2026-11-01T07:00:00Z"
  nextReviewDueAt: "2027-02-01T07:00:00Z"
observation:
  collectedAt: "2026-11-23T02:30:00Z"
  lastObservedUseAt: "2026-11-22T23:11:00Z"
  source: cloud-iam-and-api-audit
  completeness: VERIFIED_FOR_SCANNED_SCOPE
```

`auth.method=WORKLOAD_FEDERATION` does not mean the system has "no credentials": tokens and trust relationships still exist, though the organization **reduces static secrets requiring storage and rotation**. The inventory must track issuer, subject/audience constraints, and where the principal can use federation.

### 5.1. Store relationships separately

In large systems, a single flat table/collection struggles to represent many-to-many relationships. Model them explicitly:

```mermaid
flowchart LR
    HUMAN[Human owner / team] -->|owns| WORK[Workload]
    WORK -->|runs as| ID[Service identity]
    ID -->|authenticates with| AUTH[Credential / trust]
    ID -->|has| GRANT[Role / permission grant]
    GRANT -->|permits on| RES[Resource / API]
    WORK -->|deployed at| ENV[Environment / runtime]
    AUD[Audit events] -->|observes| ID
    AUD -->|traces| WORK
    APPROVAL[Access approval / policy] -->|authorizes| GRANT
```

By separating relationships, when one service principal serves two deployments, the inventory avoids duplicating it as "two different principals." Still, **sharing one principal** must be evaluated for least privilege and independent revocability.

## 6. Initial discovery workflow: picking authoritative sources

A trustworthy inventory should not merely import a CSV list of names. Combine:

1. **Service/workload catalog:** which identities do approved workloads require?
2. **Target discovery:** which principals actually exist in directories/clouds/DBs/SaaS/hosts?
3. **Metadata-only credential discovery:** which credentials in vaults/PKI/secret managers tie to principals?
4. **Authorization discovery:** which roles/permissions are assigned to principals on which resources?
5. **Runtime discovery:** which deployments, pods, jobs, tasks, or service connections use those identities?
6. **Audit discovery:** which principals appear in authentication/API events?
7. **Ownership reconciliation:** which service principals lack clear owner/workload links?

### 6.1. Authoritative sources differ by attribute

| Attribute | Preferred source by design | Reconciliation source |
| --- | --- | --- |
| Workload still approved | Service catalog/CMDB or owner registry | Deployment/IaC |
| Principal exists | Provider/directory/target native API | Inventory snapshot |
| Credential exists | Vault/PKI/credential metadata | Cloud/API settings |
| Active grants | Target IAM/role/ACL APIs | IaC, IGA desired state |
| Permitted rights | Policies, approved requests, and service baseline | Target grants |
| Last used | Audit/auth/API telemetry | Target last-used if available |
| Owner | Approved service registry/team assignment | IaC tags, repo metadata |
| Human owner still employed | HRIS/contractor registry | IAM identity data |
| Effective permissions | Target/PDP/PEP per environment | Policy simulation and safe negative tests |

**No single source is universally authoritative for every attribute.** If the service catalog marks a workload retired while cloud IAM still shows the principal, that is a **finding requiring remediation**, not a reason to delete either record blindly.

## 7. Discovery strategy: event-driven and periodic scans

Combine both streams:

| Mechanism | Trigger | Strong at detecting | Limitation |
| --- | --- | --- | --- |
| **Register on create** | IaC or deployment creates principal | Owner and purpose from day one | Misses manual creation |
| **Event-driven discovery** | Cloud audit, IAM events, registry changes | Near-real-time detection | Events can drop, lag, or duplicate |
| **Scheduled inventory scan** | Risk-based cadence | Shadow identities, drift, orphans | Latency and API quotas |
| **Credential metadata scan** | Vault/PKI rotation & expiry events | Stale or unowned secrets/certs | Does not prove principal is still used |
| **Access reconciliation** | Grant/role changes, review cycles | Overly broad or drifted rights | Requires permission mapping |
| **Runtime correlation** | CI/CD jobs, pods/deployments | Which workload actually uses a principal | Ephemeral runtimes shift fast |

**"Real-time inventory" is not automatically accurate just because an event stream exists.** Scheduled scans catch dropped events, out-of-band accounts, and changes made while connectors were down.

### 7.1. Scoped collection with explicit completeness

For a cloud tenant with many accounts/projects, connectors must enumerate authorized scopes, record per-scope success/failure, and handle pagination. If permission is missing to read a project, never record `0 service identities` for that project.

Useful scan-level fields:

```yaml
scanId: nhi-scan-20261123
source: cloud-iam
scope: tenant-17
startedAt: "2026-11-23T02:00:00Z"
finishedAt: "2026-11-23T02:08:00Z"
scannedProjects: 18
expectedProjects: 19
paginationComplete: true
failedScopeIds:
  - project-restricted-19
completeness: PARTIAL
nextAction: REQUEST_READ_ACCESS_AND_RESCAN
```

A **`PARTIAL`** scan result must raise a coverage finding, never be used to conclude that principals in unread projects were deleted.

## 8. Identifier normalization and deduplication

The same entity can appear across:
- Cloud IAM with a native principal ID.
- IaC with a resource name.
- CI/CD service connections.
- Audit logs with a credential key ID.
- Vault secret metadata.
- Service catalogs with a workload ID.

Never merge solely on name. Sound workflow:

1. Assign an inventory-managed **canonical service identity ID**.
2. Attach native immutable IDs and **security boundaries** (tenant/account/cluster).
3. Link aliases and historical names.
4. Link **credential IDs** to principals using trusted sources, never string similarity.
5. Separate **workload ID** from principal ID.
6. Preserve versions/history when a principal is deleted and recreated with the same name.
7. Flag `MAPPING_AMBIGUOUS` when correlation evidence is insufficient.

### 8.1. Name reuse example

A Kubernetes `ServiceAccount` named `deploy-bot` in namespace `ci` is deleted and later recreated with the same name. If inventory stores only `cluster/ci/deploy-bot`, it can confuse the new object with the old object's token/grant history. Store **platform-supplied UID/generation or version** alongside accurate lineage links.

### 8.2. Multiple principals for one workload

A `payment-api` workload may use:
- A Kubernetes `ServiceAccount` to call the Kubernetes API.
- A federated cloud principal to read secrets.
- A database user to write transactions.
- A certificate identity for mTLS communication.

Those are **four principal/credential types in one workload graph**, not a single account. Each needs its own owner, scope, revocation path, and permission checks.

### 8.3. One principal used by multiple workloads

If `shared-prod-admin` is used by multiple jobs, the inventory must show **multiple consumers pointing to one principal**. This is a risk signal: compromising one job exposes all of the principal's privileges, and rotating keys can break every job. Plan to **split principals by workload and environment**.

## 9. Ownership: without an owner, lifecycle cannot be governed

Service identities usually lack an HR manager. Therefore, inventory must identify the **accountable person/team per system**, not merely whoever clicked "create account."

| Role | Responsibility |
| --- | --- |
| **Service/workload owner** | Confirms workload still exists and needs the identity |
| **Technical owner** | Deploys, rotates credentials, monitors activity, and troubleshoots |
| **Backup owner** | Steps in when primary owner is absent or hits Leaver |
| **API/resource owner** | Approves resource scopes and permissions |
| **IAM/Security** | Policy, review cadence, least privilege, exceptions, auditing |
| **Platform/target owner** | Executes revoke/disable/readback at targets |
| **Business owner** | Confirms business purpose and decommissioning impact |

**`CreatedBy` is not `Owner`.** The original creator may have been a contractor or an engineer from another team. Ownership must be a **confirmed relationship** backed by a team and transfer workflow.

### 9.1. Criteria for a valid owner

An owner record should meet:
- Identity or team remains active and authorized.
- Reachable contact/assignment channel in operational systems.
- Owner understands what the workload and principal serve.
- Backup/rotation plan exists for high-risk identities.
- Someone holds authority to approve **keep or revoke**.
- Review deadline and audit trail on ownership transfers.

Never treat `ownerEmail=unknown@example.invalid` or stale names as valid accountability.

### 9.2. When an owner resigns

HR emitting a Leaver event for a technical owner **must not automatically delete the service principal**, because the workload may be running production. However, it must trigger:
1. Finding service identities created or owned by that person.
2. Transferring ownership to a confirmed team/backup.
3. Assessing passwords/keys/secrets that person could have known.
4. Rotating/revoking credentials based on risk.
5. Checking whether the user held direct admin grants on the principal, vault, or pipeline.
6. Confirming inventory and approval authorities are updated.

**Human offboarding and workload decommissioning are two linked lifecycles, not one shared delete switch.**

## 10. Credential inventory: manage metadata, never store secrets

The same principal can authenticate in multiple ways:

| Type | What to inventory | Risks/controls |
| --- | --- | --- |
| Password for OS/DB account | Credential ID, target, vault ref, rotation status | Shared, hardcoded, non-expiring |
| OAuth client secret | Client/principal ref, issuer, expiry, vault ref | Long-lived secret, leaked in CI logs |
| X.509 certificate | Issuer, subject/SAN, serial/credential ref, expiry | Copied private keys, stale trusted certs |
| SSH key | Public-key fingerprint/key ID, account/host bindings | Authorized keys lingering on old hosts |
| Cloud access key | Key ID, principal ref, creation/last-used metadata | Unowned keys, broad scopes |
| Federated trust | Issuer, subject conditions, audience, token exchange config | Overly broad trust, issuer/branch spoofing from buggy rules |
| Managed identity | Provider resource link, principal ID, allowed scopes | Misassigned target/tenant rights |
| Short-lived token/session | Relevant issuer/audience/time/trace metadata | Tokens still valid after role revocation |
| Vault dynamic credential | Lease/ref, TTL, and consumers | Unrevoked leases, missing owners |

**Never ingest secret values or private keys into a central inventory**. Retrieving raw credentials, if truly required for an authorized operation, must occur through a secrets management system with separate audit controls.

### 10.1. Credential is not identity

When rotating a client secret, **the service principal may stay unchanged** while credential IDs and lifetimes change. If inventory treats secret IDs as `serviceIdentityId`, every rotation spawns a "new" identity, breaking lineage and access reviews.

Conversely, when a principal is deleted/recreated with the same name, **never automatically carry over old credentials and grants to the new principal**.

### 10.2. Tracking multiple concurrent credentials

During safe rotation, new and old credentials can **coexist for a transition window**. Inventory must know:
- When the new credential was issued.
- Which consumers have switched.
- When the old credential was disabled/revoked.
- Whether API evidence confirms the old credential is rejected.
- Whether an approved exception explains why an old credential still exists.

**`Rotation completed` in a vault is insufficient** if the target still accepts the old credential or consumers haven't cut over.

## 11. Federation, managed identity, and identity trust

Secretless models reduce certain risks, yet inventory must still track **trust relationships**.

For example, CI/CD using OIDC workload federation:
- Token issuer is the CI provider.
- Subject claim represents the right repo/branch/environment.
- Audience is restricted to cloud token exchange.
- Cloud principal is authorized to accept tokens and holds narrow permissions.
- The pipeline deploys only to the intended environment.

An overly broad trust rule (e.g., letting any branch/repo in an org assume a production role) can let unrelated workloads impersonate authorized scopes under issuer rules. Inventory should capture **issuer + subject/audience constraints + workload/owner + target role**.

### 11.1. OAuth clients may have no secret

An OAuth *public client* may have a client ID without a client secret. Service/backend workloads are typically *confidential clients* or properly attested workloads, yet never infer from `client_id` alone that a password exists to rotate. Inventory actual **auth methods** and **credential/trust objects**.

### 11.2. Certificates and SPIFFE-like workload identities

A service mesh may issue workload identities and short-lived certificates. Inventory does not need to store every ephemeral certificate as a standalone long-lived service account. Instead:
- Record the **durable workload identifier** and trust domain.
- Record issuer/control plane and certificate lifecycle policy.
- Track active credentials by batch/lease when needed for investigation.
- Govern allowed callers/callees and identity-bound policies.

**Short credential lifetimes do not guarantee least privilege** if the principal's policy permits calling every service.

## 12. Permission inventory: assigned, inherited, and effective permissions

A service principal may receive permissions:
- Directly on a resource.
- Via IAM roles or group/role hierarchies.
- Via cloud resource policies or trust relationships.
- Via Kubernetes `RoleBinding`/`ClusterRoleBinding`.
- Via database roles/grants.
- Via OAuth scopes or application permissions.
- Via read access to a secret/path in a vault.
- Via network/ACL rules or API gateway policies.

| Layer | Question | Example |
| --- | --- | --- |
| **Desired** | Per catalog/policy, what rights should the principal have? | Only `reports.write` on `org-17` |
| **Assigned** | Which grants did systems issue? | Cloud role `storage-admin` on project A |
| **Inherited** | Are permissions pulled in via roles/groups? | `admin` includes delete rights |
| **Observed** | Which accounts/roles/policies exist at the target? | Role still active outside IaC |
| **Effective** | Which actions does the API/PEP actually permit? | Can it delete production data or not? |

**Never assess least privilege by role name alone**. A role named `reader` might span an entire tenant or have had permissions expanded after initial approval.

### 12.1. Grant provenance

An entitlement record should include:
- `grantId`/policy assignment ID.
- Native role/policy and resource scope.
- Source: IaC, access request, application admin, auto-provisioning.
- Approval/ticket/owner.
- Effective time and expiry.
- Direct vs. inherited.
- Target observation and version.

When a target holds a grant with no catalog basis, flag **`UNMANAGED_DIRECT_GRANT`** or similar rather than erasing traces.

### 12.2. Multiple grant sources

A single permission can come from both a baseline workload role and a JIT grant. Revoking JIT must not drop required baseline rights; conversely, if final permissions remain overly broad via another path, inventory must reveal **all grant paths**.

## 13. Dedicated lifecycle for service identities

Service identities do not follow HR Joiner–Mover–Leaver strictly, yet need a **service lifecycle** with clear states and owners.

| Reference state | Meaning | Action |
| --- | --- | --- |
| `DISCOVERED` | Principal seen at target without complete metadata | Investigate mapping/owner |
| `REGISTRATION_PENDING` | Verifying workload, purpose, owner | Validate source and approval |
| `REGISTERED` | Trusted inventory record exists | Configure review and lifecycle policy |
| `MANAGED_ACTIVE` | Principal serves an approved workload | Monitor grants/credentials/usage |
| `REVIEW_REQUIRED` | Due for review or major change occurred | Owner attestation and scope evaluation |
| `ORPHAN_SUSPECTED` | Lacks valid owner/workload | Investigate; contain based on risk |
| `DECOMMISSION_PLANNED` | Workload/principal scheduled to retire | Check dependencies and revocation plan |
| `DISABLING` | Blocking auth / revoking permissions | Target operations and auditing |
| `VERIFYING_REVOKE` | Reconciling target-side permissions | Readback/effective checks |
| `RETIRED_VERIFIED` | Confirmed principal has zero paths needing revocation | Keep tombstone history; block auto-restore |
| `EXCEPTION_MANAGED` | Non-standard permission/lifecycle accepted with time limit | Owner, expiry, compensating controls |

These states are a **reference model**. Never equate `ORPHAN_SUSPECTED` with "delete immediately"; a principal carrying real production traffic may lack an owner due to a registry bug.

### 13.1. Separate lifecycle status from observed status

An identity marked `DECOMMISSION_PLANNED` in the service catalog can still be `ACTIVE` in the cloud; never use business planning status to claim it is already revoked.

```text
inventory.lifecycleStatus = DECOMMISSION_PLANNED
target.principalStatus    = ENABLED
target.credentialStatus   = VALID
target.authorization     = PRESENT

Conclusion: NOT_RETIRED
```

### 13.2. Preserve history after decommissioning

Once a principal retires, retain sufficient **tombstone/lineage** to recognize old events, audits, revoked keys, and name reuse. Retention duration follows policy and legal requirements without necessarily keeping all secrets/PII.

## 14. Registering a new service identity (*service Joiner*)

A standard workflow can start from service onboarding:

1. Register the workload with the service catalog, owner, and purpose.
2. Identify target environments and required APIs/resources.
3. Select an authentication mechanism: managed identity, workload federation, mTLS, or protected secret.
4. Create the principal **via governed IaC/APIs** wherever possible.
5. Define grants following **least privilege, action–resource–scope**.
6. Require API/resource owner approval for sensitive permissions.
7. Record canonical/native IDs and credential metadata references.
8. Verify owner/team remain valid, plus policies and SoD if needed.
9. Verify from targets that the principal operates **strictly within permitted scope**.
10. Schedule reviews, rotation/expiry, and a decommission plan.

**Never pre-create a `global-admin` service principal expecting developers to "narrow it down later."** Proper scoping up front avoids the cost of stripping excess privileges later.

### 14.1. Minimum registration schema

```yaml
registrationRequestId: SRV-ID-0042
workloadId: report-sync
environment: production
ownerTeam: analytics-platform
purpose: Update approved reports for one tenant
principalKind: WORKLOAD_FEDERATION
targetResources:
  - reporting-api/org-17
requestedActions:
  - reports.write
credentialPlan: SHORT_LIVED_FEDERATED
reviewPlan:
  triggerOnOwnerChange: true
  triggerOnPermissionChange: true
approval:
  requiredOwners:
    - reporting-api-owner
    - platform-security
```

This is illustrative data, not a mandatory SCIM or cloud IAM schema.

## 15. Service Mover: changing workload, scope, or environment

A workload may switch teams, move repositories, promote from staging to production, change cloud accounts, or swap authentication methods.

When that happens, **re-evaluate inventory and grants**:

| Change | Risk if un-updated | Control |
| --- | --- | --- |
| Change owner team | No one reviews or rotates on time | Confirmed ownership transfer |
| Change repo/CI branch | Old OIDC issuer/subject trust stays valid | Narrow trust, verify branch/environment |
| Staging → production | Test scopes/secrets leak into prod | Environment-separated principals, re-approval |
| Add new tenant | Access exceeds original data scope | API/data owner approves scope |
| Change service architecture | Old identity lingers | Dependency analysis and decommission |
| Migrate to managed identity | Old client secret stays active | Rotate/revoke secret, readback |
| Change business process | Obsolete permissions unneeded | Review and revoke per least privilege |

### 15.1. Do not only add new permissions

If `report-sync` stops writing to project A and switches to project B, never simply grant B while leaving A forever. **Remove scope A**, audit tokens/secrets, and verify before closing the change.

### 15.2. Ordered permission transitions

Some changes require granting new permissions first to avoid outages; others involving SoD or sensitive data require **revoke-before-grant** to avoid overlapping privileges. Ordering must reflect risk, with rollback/verification—no single recipe fits all workloads.

## 16. Service Leaver: safe decommissioning

When a workload is removed, its service identity should not remain active with live rights. Yet verify **dependencies and shared usage** before revoking.

Workflow:

1. Confirm service retirement from an authoritative source.
2. Gather actual **principal/credential/grant consumers**.
3. Check whether any job, deployment, timer, or automation still uses the identity.
4. Block new session/token creation per policy.
5. Revoke assignments, direct grants, and obsolete trust relationships.
6. Invalidate/rotate credentials and revoke certificates/keys/secrets per mechanism.
7. Terminate active sessions/leases as needed.
8. Remove or disable the principal at the target per platform capabilities and policy.
9. Reconcile observed/effective access on critical resources.
10. Save audit/tombstone records and set inventory status to `RETIRED_VERIFIED`.

**Deleting a resource in IaC does not guarantee all credentials/sessions are dead**, especially when direct grants, out-of-band accounts, or unexpired tokens exist.

### 16.1. Shared principals

If two jobs still share one principal, you cannot retire the principal when only one job stops. Use this as an opportunity to **split identities per workload** prior to decommissioning so the remaining job stays unaffected.

## 17. Connecting with human Joiner–Mover–Leaver

Human JML and service lifecycles intersect through **ownership, credential knowledge, approvals, runtime access, and administrative privileges**.

| JML event | What to check in service identity inventory |
| --- | --- |
| **Joiner into ops team** | Which principals can the new hire manage; do they need vault/API access? |
| **Mover changing teams** | Do they still hold owner, rotate, deploy, or grant rights on old workloads? |
| **Leaver** | Did they know passwords/keys, hold approval/owner roles, repo/CI access, or shared tokens? |
| **Rehire** | Never auto-restore legacy secrets, approvals, or admin rights |
| **Contractor end** | Remove human access, transfer workload ownership, evaluate known credentials |
| **Owner handover** | Is there an authorized successor owner and transfer audit trail? |

For example, Binh created service principal `billing-batch-prod` while in Platform. After Binh moves to Finance, the principal still needs to run nightly batches. Correct handling:
- **Keep the principal** if the workload remains valid.
- Remove Binh's admin rights over the principal/vault/pipeline if no longer needed.
- Transfer ownership to the Platform team and a backup owner.
- Evaluate and rotate credentials Binh could have known.
- Review the principal's app-only permissions against current scope.

**Never automatically delete a service identity just because its creator left the company**, nor leave principal ownership orphaned because the creator hit Leaver.

## 18. Detecting orphan, shadow, and dormant service identities

Labels to distinguish:

| Category | Indicator | Notes |
| --- | --- | --- |
| **Orphaned identity** | No confirmed owner/workload | May still serve production |
| **Shadow identity** | Exists at target without catalog/IaC governance | Often created manually during incidents |
| **Dormant identity** | No observed usage in observation window | Telemetry may be missing or job runs rarely |
| **Overprivileged identity** | Grants exceed functional need | Analyze actual actions/resources |
| **Expired credential** | Expired certificate/key/secret record still exists | May be unused, yet still verify |
| **Orphan credential** | Credential cannot map to principal/consumer | Investigate leaks/scope before deleting |
| **Unmanaged direct grant** | Assignment lacking approval/catalog basis | Drift risk; hard to revoke durably |
| **Cross-environment identity** | One principal/key used across dev and prod | Privilege propagation risk |

### 18.1. Do not delete merely because "`last used = never`"

An identity may serve **disaster recovery**, quarterly batches, or emergency tasks. "Never used" can reflect missing telemetry, APIs lacking last-used tracking, or recovery-only accounts. You must:
1. Verify log sources and coverage.
2. Identify real owners and dependencies.
3. Inspect schedules and DR runbooks.
4. Plan safe trial disablement, monitoring, and rollback if needed.
5. Decommission only after proving no justification remains.

### 18.2. High-risk unowned principals

Do not leave them in `ORPHAN_SUSPECTED` indefinitely. Assign a **case, severity, investigating owner, and SLA**, applying risk-aligned containment to block dangerous actions while avoiding disruption to essential recovery paths.

## 19. Reconciling inventory: Desired, Observed, and Effective

Inventory must be sustained via **reconciliation** rather than built as a one-off list.

```mermaid
flowchart TD
    A[Service catalog + policy + approved grants] --> DES[Desired inventory]
    B[IdP/cloud/DB/K8s/SaaS native APIs] --> OBS[Observed principals and grants]
    C[API/PEP authz & runtime evidence] --> EFF[Effective access observations]
    DES --> REC[Reconciliation engine]
    OBS --> REC
    EFF --> REC
    REC --> F{Drift / ownership gap?}
    F -- No --> OK[Confirm managed state]
    F -- Yes --> CASE[Finding: scope, owner, risk]
    CASE --> TRI[Investigate / revalidate policy]
    TRI --> ACT[Revoke / modify / register exception]
    ACT --> VER[Target readback + effective check]
    VER --> REC
```

Drift patterns:

| Desired | Observed | Preliminary interpretation |
| --- | --- | --- |
| Approved principal and grant | Exact match | No drift detected in checked scope |
| No principal | Exists at target | Shadow/orphan or incomplete decommission |
| Read permission only | Target holds admin role | Excess privilege |
| Principal `ACTIVE` | Target disabled | Possible ops/config issue; never auto-re-enable |
| Credential rotated | Target still accepts old credential | Rotation incomplete |
| Grant revoked | Old token/session still permits action | Residual effective access |
| Catalog owner A | Registry owner B | Ownership drift needing verification |

**Never auto-fix every drift**. For instance, an observed account was disabled during incident response; if desired state still shows `ACTIVE` in the catalog, reckless reconciliation could **re-enable access that was intentionally locked**. Always check current policies, JML, and incident/security holds before issuing any grants.

### 19.1. Unknown differs from absent

If a connector times out, drops pages, or lacks read permissions, never infer `ABSENT`. Record `UNKNOWN`/`INCOMPLETE` and restore observability before altering permissions.

## 20. Inventorying effective permissions and API boundaries

An identity may hold an assigned role yet be restricted by ABAC/deny policies; conversely, a narrow-looking role may be widened by resource policies or trust relationships.

In inventory, understand:

- **RBAC:** role/permission assignments, inheritance, and scope.
- **ABAC:** attributes of subject, resource, and environment such as tenant, classification, time.
- **PBAC/PDP:** how policies evaluate to Permit/Deny decisions.
- **PEP/API:** enforcement points blocking/allowing calls.
- **Trust relationships:** who can obtain tokens, assume roles, or call as this principal.
- **Resource policies:** whether resources permit access from external principals/issuers.

### 20.1. Effective permissions are hard to enumerate exhaustively

Not every system provides an API to "list every effective action" because outcomes depend on resources, transactions, and time. Inventory should store:
- Observed grants.
- Policy simulations/evaluations where supported.
- Safe **critical action checks** or scoped negative tests.
- Confidence levels and limitations of conclusions.

Never state "the identity definitely lacks write permission" simply because one tool saw no write role while resource-level sharing exists outside that source.

## 21. Inventorying service identities in Kubernetes

Kubernetes typically layers identities:

1. `ServiceAccount` objects within a namespace.
2. `RoleBinding`/`ClusterRoleBinding` and API server permissions.
3. Pods/deployments/jobs referencing the `ServiceAccount`.
4. Token projections/leases, issuers, and audiences.
5. Related workload federation or cloud IAM bindings.
6. Network/service mesh identities if deployed.

Example:

```yaml
workloadId: order-worker
clusterRef: prod-cluster-02
namespace: orders
serviceAccountName: order-worker
serviceAccountUid: k8s-uid-82f2
podWorkloads:
  - deployment/order-worker
kubernetesPermissions:
  - verb: get
    resource: configmaps
    scope: namespace/orders
cloudFederationRef: trust-order-worker-prod
ownerTeam: order-platform
```

**This is an illustrative inventory record, not an applyable Kubernetes API object.**

### 21.1. Do not treat every pod token as a standalone service identity

Short-lived tokens can be minted continuously per pod and audience. Durable inventory should anchor on **workload/service-account identity and trust relationships**, storing token/lease metadata for investigations rather than spawning millions of fake principals per token.

### 21.2. Do not forget the `default` `ServiceAccount`

Pods without an explicit `ServiceAccount` may fall back to the namespace's `default` `ServiceAccount`. Inventory must check **which identity workloads actually run under** and that identity's RBAC; never assume `default` is always harmless or always all-powerful.

## 22. Inventorying CI/CD, robot accounts, and automation

A deployment pipeline may involve multiple authentication paths:
- CI service connections.
- OIDC trust to cloud.
- Registry credentials to pull images.
- Vault access to read secrets.
- Kubernetes `ServiceAccount`s or deploy tokens.
- SaaS API keys for notifications.

| Field | Inventory question |
| --- | --- |
| Repository/project | Which project does the pipeline belong to? |
| Branch/environment | Who/what can mint production tokens? |
| Human approver | Who approves sensitive deploy steps? |
| Principal ID | Which identity does the CI job use in cloud/APIs? |
| Credential/trust | Static secret or federation? |
| Privileged actions | Can it deploy, edit IAM policies, or delete resources? |
| Rotation/review | When were secrets/trust last reviewed? |
| Job run correlation | Can actions trace back to run/commit/artifact? |

**Never use a CI robot name as proof of a human's authorization**. When backends use app-only tokens on users' behalf, separate **workload principal**, **human initiator**, and **approver** to prevent *confused deputy* and SoD violations.

### 22.1. Over-expanded trust

A staging workflow sharing a production principal lets test code reach sensitive resources. Inventory must detect **cross-environment reuse** and overly broad trust conditions, favoring separated principals and policies whenever feasible.

## 23. Inventorying OS and database service accounts

Not every machine runs modern cloud identity. Daemons still use domain/local service accounts, scheduled tasks hold passwords, and apps connect to DBs via shared users.

### 23.1. OS/domain accounts

Collect:
- Native account ID, domain/host, and status.
- Services/tasks running under the account.
- Whether interactive login is allowed.
- Group memberships, local admin, sudo/privileges.
- Host scope and network reachability.
- Credential management/rotation plan.
- Application/host owner.

**A domain service account attached to 200 servers** creates massive blast radius if its credential leaks. Inventory must identify all consumers before rotation.

### 23.2. Database accounts

Understand which apps use the account, which instances/schemas it reaches, actual `SELECT`/`INSERT`/`UPDATE`/DDL rights, role inheritance, connection pools, and credential storage.

During decommissioning, deleting a DB user before confirming no service uses it causes outages. Conversely, removing the user from IaC while the DB account stays alive leaves unmanaged permissions.

### 23.3. Shared account usage

If multiple apps share `db_app_admin`, inventory must flag **`SHARED_PRINCIPAL`** and list all consumers. These are prime candidates to split into **one scoped principal per workload**.

## 24. Risk scoring and remediation prioritization

Not all inventory findings warrant equal urgency. A prioritization model considers:

| Signal | Question |
| --- | --- |
| Privilege level | Holds admin, user creation, IAM edit, or data export rights? |
| Resource sensitivity | Production, PII/financial data, secret vault? |
| Credential type | Long-lived password/key or short-lived federation? |
| Credential exposure | Stored in code, config files, tickets, or logs? |
| Owner status | Does an authorized owner exist? |
| Usage | Recently active? Is telemetry reliable? |
| Blast radius | How many accounts, projects, or environments does it span? |
| Grant provenance | Direct/unmanaged or policy/IaC approved? |
| Token/trust scope | Are issuer, subject/audience overly broad? |
| Lifecycle mismatch | Workload retired while principal stays enabled? |
| Review freshness | Past recertification due date? |
| SoD risk | Can it create and self-approve the same action? |

`LOW`/`MEDIUM`/`HIGH`/`CRITICAL` labels are **organizational governance definitions**, not rigid universal standards to apply blindly.

### 24.1. Practical priorities

- **High priority:** unowned production admin principals, long-lived static keys, permissions outside IaC.
- **High priority:** retired identities still enabled at targets or holding active tokens.
- **High priority:** trust rules allowing untrusted pipelines to impersonate production principals.
- **Medium priority:** expiring certificates with an owner and rotation plan.
- **Monitor:** unused read-only principals with owners and retirement plans.

A principal "unused for 90 days" is not automatically Critical; severity depends on **permissions, risk, and evidence**.

## 25. Workflow for detecting and handling orphan principals

A reference remediation loop:

```mermaid
flowchart TD
    A[Discover native principal] --> B[Canonicalize + map workload]
    B --> C{Owner / purpose verified?}
    C -- Yes --> D[Managed inventory]
    C -- No --> E[ORPHAN_SUSPECTED finding]
    E --> F[Collect evidence: usage, grants, dependencies]
    F --> G{Still required?}
    G -- Yes --> H[Assign confirmed owner + least privilege review]
    H --> D
    G -- No --> I[Plan safe decommission]
    G -- Unknown --> J[Escalate, contain by risk, gather data]
    J --> F
    I --> K[Block new use / revoke / rotate]
    K --> L[Readback and effective verification]
    L --> M{Revocation verified?}
    M -- Yes --> N[RETIRED_VERIFIED + audit tombstone]
    M -- No --> O[PARTIAL / UNKNOWN / FAILED]
    O --> K
```

### 25.1. Mechanisms to find owners

Evidence sources include:
- IaC repo owners and commit lineage.
- Service catalog associations.
- Deployment/job runtime references.
- Vault metadata owners.
- Billing/project owners.
- API access patterns.
- Change tickets that created the principal.
- Target-side owner confirmations.

Never rely solely on `createdByUser`; that person may have executed a ticket on behalf of another team and moved on.

### 25.2. Safe revocation

Before disabling, inspect dependencies, job schedules, DR runbooks, and rollback plans. For high-risk unowned principals, apply **temporary deny/containment** per policy while investigating, rather than leaving unlimited access open indefinitely.

## 26. Access reviews and recertification for service identities

Service identities need dedicated reviews because **HR managers do not know what applications do**. Reviewers should be service/workload owners alongside API/resource owners, supported by IAM/Security.

Review questions:

1. Does the workload still exist and remain approved?
2. Is the principal still needed, or replaced by managed identity/federation?
3. Do allowed resources and actions match current purpose?
4. Is the principal shared across workloads/tenants?
5. Which credentials stay active, and are any overdue, leaked, or unowned?
6. Are there direct/inherited permissions outside the catalog?
7. Is last observed use reliable? Are there rare jobs or DR needs?
8. Are trust audiences/subjects overly broad?
9. Are there SoD conflicts or privileged access requiring dual control?
10. Is there a privilege-reduction/decommission plan with owner and SLA?

### 26.1. Review outcomes

| Decision | Meaning | Follow-up work |
| --- | --- | --- |
| `KEEP` | Identity/grants still serve the mission in scope | Record evidence; does not auto-renew credentials |
| `MODIFY` | Scope/permissions/trust too broad | Narrow rights, test runtime |
| `ROTATE` | Credentials need swapping without changing identity | Rotate, migrate consumers, revoke old secret |
| `SPLIT` | One principal serves multiple workloads | Design separate identities and migrate |
| `REVOKE/RETIRE` | No longer justified | Deprovision + verify |
| `ESCALATE` | Missing owner/data | Finding with owner and SLA |
| `EXCEPTION` | Time-bound approved deviation | Approval, scope, expiry, and compensating controls |

**`KEEP` is neither a `GRANT` nor a `RENEW` command**. If a principal was disabled due to an incident, an old snapshot choosing `KEEP` must never re-enable permissions.

## 27. Securing the inventory: an identity map is sensitive data too

A centralized inventory reveals every principal, API, trust rule, scope, owner, and connection across the enterprise. If accessed unauthorizedly, it acts as **a blueprint helping attackers locate high-value targets**, even without raw secrets.

Essential controls:

- **RBAC/ABAC** governing read access, metadata edits, owner attestations, and revocation execution.
- **Least privilege** on discovery connectors; scans typically need read-only rights only.
- Separate **inventory read**, **policy edit**, **credential rotation**, and **grant administration**.
- Never store passwords/secrets/tokens/private keys in inventory, logs, or alerts.
- Encrypt and classify sensitive metadata; restrict bulk exports.
- Audit all owner/scope/trust changes and sensitive API reads.
- Authenticate ingestion sources so attackers cannot spoof owners and self-grant access.
- Protect webhooks/callbacks and event ingestion against spoofing/replay.
- Enforce retention limits and purge obsolete metadata.
- Never grant inventory connectors admin rights merely to count principals.

### 27.1. Inventory is not a vault

A field saying `vaultRef=secret/report-sync-prod` is purely a **governance pointer**. It does not replace secrets storage/rotation and grants zero secret-read permission to inventory viewers.

### 27.2. Segregation of duties

Whoever creates a principal should not self-approve admin grants and self-certify all its sensitive permissions when policy requires independence. API owners/Security may need to approve, with independent reviewers verifying.

## 28. Auditing and lineage for every identity

An inventory should preserve key milestones:

| Event | Evidence to retain |
| --- | --- |
| Principal created | Native ID, creator/service workflow, approval, timestamp |
| Principal discovered | Source, scope, `collectedAt`, confidence |
| Owner assigned/changed | Old/new owner, approver, reason |
| Credential issued/rotated/revoked | Credential ID, vault/PKI reference, outcome, `verifiedAt` |
| Role granted/removed | Entitlement, scope, provenance, policy version |
| Trust updated | Issuer, audience/subject policy version, approver |
| Workload moved | Old/new project/environment, dependencies |
| Review completed | Reviewer, decision, scope, reason code |
| Anomaly detected | Finding ID, source evidence, severity |
| Principal disabled/deleted | Operation, target response, readback evidence |
| Reappeared/recreated | New native ID/generation, lifecycle lineage |

An **audit event** example:

```json
{
  "eventId": "nhi-evt-5509",
  "serviceIdentityId": "nhi-000842",
  "nativePrincipalRef": "tenant-17/principal-9bb1",
  "eventType": "ENTITLEMENT_RECONCILIATION_FINDING",
  "findingType": "EXCESS_DIRECT_GRANT",
  "resourceScope": "org-17/reporting-api",
  "source": "cloud-iam-readback",
  "sourceObservedAt": "2026-11-23T02:30:00Z",
  "policyVersion": "nhi-policy-v7",
  "correlationId": "reconcile-118",
  "ownerTeamId": "analytics-platform"
}
```

Audits must record **events, executing humans/systems, and verified state**. Never store raw credentials, token-bearing payloads, or unnecessary employee records.

## 29. Service identity inventory KPIs

| Metric | Meaning |
| --- | --- |
| **Discovered principal count by type/env** | Machine identity distribution |
| **Inventory source coverage** | % of tenants/projects/clusters/DBs/SaaS scanned completely |
| **Verified ownership coverage** | How many principals have valid owners/teams |
| **Unknown/ambiguous mapping** | Confidence in principal–workload links |
| **Orphan/Shadow identities** | Identities lacking governance basis |
| **Overprivileged principals** | Roles/permissions exceeding baseline |
| **Credential expiry/rotation overdue** | Secrets/keys/certs needing action |
| **Long-lived static credential ratio** | Reliance on hard-to-revoke credentials |
| **Workload federation adoption** | Trend away from static secrets where fitting |
| **Cross-environment principal reuse** | Risk of cross-environment privilege bleed |
| **Direct grants outside IaC/catalog** | Governance drift |
| **Dormant identities pending decision** | Backlog of unused-access investigations |
| **Service identities without backup owner** | Continuity risk |
| **Post-Leaver owner transfer overdue** | Human owner departed yet principal unhanded |
| **Time to verified decommission** | From retire decision to target denial |
| **Retired-but-enabled findings** | Principals expected inactive yet still live |
| **Unverified token/session after revoke** | Residual access gaps |
| **Recertification completion** | Permissions reviewed on schedule |
| **High-risk exceptions overdue** | Expired exceptions lacking remediation |
| **Recreated principal outside workflow** | Deleted principals reappearing unapproved |

**Fewer principals is not automatically better** if multiple workloads share one admin key. **More principals is not automatically worse** if each workload has a dedicated, minimal-scope, lifecycle-controlled identity.

## 30. Scenario 1: CI/CD holding production rights with no owner

A `release-prod` pipeline uses cloud principal `deploy-admin-legacy`. Its creator hit Leaver; the IaC repository no longer defines this principal, yet the target still holds an admin role.

### Detection signals

| Source | Evidence |
| --- | --- |
| Cloud IAM | Native principal ID remains `ENABLED` |
| Audit | Token last used during a production deploy |
| IaC | Principal missing from desired resources |
| CI/CD | Service connection still points to its client ID |
| HR | Former owner hit Leaver |
| Vault | Client secret still active, rotation overdue |

### Analysis

Never delete immediately because the production pipeline relies on it. Yet never leave an unowned admin indefinitely. Workflow:
1. Open an `UNOWNED_PRIVILEGED_IDENTITY` finding with appropriate severity.
2. Identify the team currently operating the pipeline and confirm ownership.
3. Audit actual needed actions: does the pipeline only deploy one service or administer the whole tenant?
4. Create/split a narrowly scoped principal, preferring federation if appropriate.
5. Switch the service connection and test deployment during a change window.
6. Revoke the old admin grant and client secret; verify APIs reject them.
7. Decommission the legacy principal or bring it under controlled baseline governance.
8. Record audit trail, owner, and next review date.

**Key takeaway:** Owner Leaver is a **trigger for review and handoff**, not an excuse to break production; inventory lets you swap credentials/rights in safe order.

## 31. Scenario 2: One workload with three identities

The `order-worker` app runs in Kubernetes, writes to a database, and uses cloud object storage.

| Component | Principal | Permission |
| --- | --- | --- |
| Kubernetes API | ServiceAccount `orders/order-worker` | Read configs in namespace only |
| Cloud storage | Federated cloud principal `order-blob-writer` | Write to `order-events-prod` bucket |
| Database | DB user `order_ingest` | `INSERT` into specific tables |
| Deployment runner | CI principal `deploy-orders-prod` | Deploy only to app namespace |

Recording only "service account `order-worker`" misses permissions in cloud, DB, and CI. Link them via **workload ID + environment + native principal IDs**, while preserving **separate credential/grant lifecycles**.

When the app migrates storage buckets:
- Update the cloud principal's permissions.
- Remove permissions on the old bucket.
- Check whether DB/Kubernetes principals are affected.
- Read back target permissions.
- Record migration lineage.

**Key takeaway:** "One workload" does not mean "one identity"; inventory needs an identity graph and scope tracking.

## 32. Scenario 3: Ephemeral Kubernetes identities and owner team change

A `metrics-collector` deployment autoscales pods. Each pod receives short-lived tokens via `ServiceAccount` `monitoring/collector`. The Observability team owner moves to another group.

If inventory creates one identity row per pod token, rows multiply endlessly without reflecting real risk. Instead:
- Keep the **ServiceAccount/workload identity** as the durable entity.
- Link cluster, namespace, deployment, service-account UID, and issuer.
- Record token lifetime/audience policy; use session-level telemetry when investigating.
- Transfer owner team and backup; inspect RBAC grants.
- When the deployment retires, remove target bindings/trust/credentials and verify.
- Do not delete the whole namespace when only one deployment stops.

**Key takeaway:** Durable identity inventory and ephemeral event/token telemetry have **different granularities**.

## 33. Scenario 4: Service principal with a leaked secret

An API client uses a long-lived client secret to call Reporting API. The secret appears in CI logs; the principal also holds broad rights across two tenants.

Workflow:
1. Locate principal ID and credential ID in inventory without exposing the secret.
2. Identify all workloads/consumers and resource scopes.
3. Execute incident containment and revoke/rotate the credential.
4. Cut consumers over to the new credential or safe federation.
5. Revoke the old credential and verify the target rejects it.
6. Audit access logs for anomalous activity.
7. Reduce permissions from two tenants down to only the needed tenant.
8. Update owner, incident ref, `remediation verifiedAt`, and review schedule.

**Never merely fix the secret in the pipeline and consider it resolved**, because the old credential may stay valid at the API. Verify revocation and narrow scope.

## 34. Pseudocode for the inventory and reconciliation pipeline

The pseudocode below illustrates logic, **not production code**:

```text
runServiceIdentityInventory():
    scopes = loadAuthorizedDiscoveryScopes()

    for each scope in scopes:
        result = enumerateNativePrincipalsWithPagination(scope)
        recordScanCompleteness(scope, result)

        if not result.complete:
            openCoverageFinding(scope, result.reason)
            continue

        for each nativePrincipal in result.principals:
            canonicalId = resolveCanonicalIdentity(
                provider = scope.provider,
                securityBoundary = scope.boundaryId,
                nativeId = nativePrincipal.immutableId
            )

            if canonicalId is ambiguous:
                openMappingFinding(nativePrincipal)
                continue

            upsertIdentityObservation(
                canonicalId,
                nativePrincipal,
                source = scope,
                collectedAt = nowTrusted()
            )

            linkWorkloadsAndOwnersFromTrustedRegistry(canonicalId)
            linkCredentialMetadataReferences(canonicalId)
            linkTargetGrantsAndTrustPolicies(canonicalId)
            linkUsageEvidence(canonicalId)

    for each identity in identitiesWithFreshCompleteEvidence():
        desired = computeDesiredFromApprovedWorkloadsAndPolicy(identity)
        observed = readObservedPrincipalsAndPermissions(identity)
        effective = assessCriticalEffectiveAccessIfSupported(identity)

        if identity.ownerNotVerified:
            createOrUpdateFinding("OWNER_UNVERIFIED", identity)
        if desired != observed:
            createOrUpdateFinding("ACCESS_DRIFT", identity)
        if identity.secretOrCertificateOverdue:
            createOrUpdateFinding("CREDENTIAL_LIFECYCLE_GAP", identity)

        doNotAutoGrantOrDeleteFromSingleObservation()
        assignOwnerSeverityAndNextAction()
```

Production systems also require:
- Pagination/backoff and API rate limits.
- Identity mapping confidence, tombstones, and native ID histories.
- Idempotency, concurrency, and event reordering.
- Connector read permissions, token protection, and auditing.
- Scoped permission comparison including denies/ABAC.
- Processing fresh HR/Leaver or incident events before **any permission grant**.
- Reliable outboxes/queues for remediation work.
- Safe negative authorization tests where needed without destructive changes.

**Never turn an inventory scanner into an actor allowed to self-grant admin or auto-delete unowned principals** bypassing policy workflows and authorized approvals.

## 35. Inventory test matrix

| Test case | Expected outcome |
| --- | --- |
| Same `displayName` across two cloud tenants | Two distinct native principals; never merged |
| Principal deleted and recreated with same name | Lineage and new native generation preserved |
| Kubernetes `ServiceAccount` with same name in another namespace | Distinguished by cluster/namespace/UID |
| Workload uses two cloud principals | Both linked to the workload |
| One principal serves two jobs | Two consumer links; shared-identity alert if required |
| Secret rotation creates new credential ID | Does not spawn a fake new service identity |
| Principal has client ID yet uses federation | Does not assume a client secret exists |
| Credential exists in vault without matching principal | Orphan credential finding for investigation |
| Principal holds target role absent from catalog | Shadow/unmanaged grant finding |
| IdP group removed while direct SaaS grant remains | Reconciliation does not mark fully revoked |
| Create event dropped | Scheduled scan still discovers principal |
| Connector lacks permission on one project | Coverage `PARTIAL`; never reports project empty |
| API pagination incomplete | Detection incomplete; never concludes non-existence |
| Audit last-used blank due to missing log source | `UNKNOWN`; never auto-deletes |
| Long-unused DR account | Check runbook/owner before retiring |
| Workload owner Leaver | Transfer owner; evaluate known credentials |
| Workload decommissioned while principal stays enabled | Finding requiring revoke/verification |
| Principal disabled by incident while catalog says `ACTIVE` | Never auto-re-enabled by desired drift |
| Old token still calls API after role revocation | Effective revocation not yet verified |
| Overly broad OIDC trust rule | Finding on issuer/subject/audience scope |
| Principal holds production admin role outside IaC | High-risk unmanaged grant |
| Employee uses personal account inside script | Human credential misuse detected |
| Service principal shared across dev and prod | Cross-environment reuse flagged per policy |
| API client acts for user via app-only token | Records human initiator and enforces business authz |
| One permission from two sources | Accurate provenance; revoking one preserves the other |
| Reviewer chooses `KEEP` on retired principal | Never auto-re-grants from stale snapshot |
| Batch service needs database and cloud | Separate status per target grant/credential |
| Secret leaked via CI | Incident opened, rotated/revoked, and verified |
| Discovery source times out | Never infers account `ABSENT` |
| Owner email changes while immutable ID stays same | Ownership lineage preserved |
| Service name reused for a new workload | Does not inherit old approvals/grants |
| Certificate expires while runtime holds another credential | Does not collapse all auth states into one |
| Scanner attempts to store private key in inventory | Blocked/redacted per policy |
| Retired identity reappears outside workflow | Reopens finding and investigates root cause |

**Testing must not merely count principals**, but verify identity mapping, scope, ownership, credential lifecycle, permissions, discovery completeness, and target decommissioning outcomes.

## 36. Service identity inventory operations checklist

1. Have all **tenants, cloud accounts/projects, clusters, namespaces, hosts, DBs, SaaS, and CI/CD** in scope been mapped?
2. Are **principals, workloads, accounts, credentials, sessions, and grants** distinguished?
3. Does every identity have a **canonical ID** and native ID within the right security boundary?
4. Are merges prevented when based solely on display names/emails or insufficiently scoped client IDs?
5. Are owner teams, technical owners, backups, and resource owners verified?
6. Are workload purpose, business impact, and dependencies clearly documented?
7. Are **auth methods**, credential ID/vault refs, expiry, and rotation state captured without storing raw secrets?
8. Does federation trust bind accurate issuers, subject/audience constraints, and environments?
9. Are direct, inherited, resource-policy, group, and JIT permissions correlated?
10. Are **desired, observed, and effective access** evaluated/checked where feasible?
11. Does every source's data carry `collectedAt`, scope, completeness, and failure reasons?
12. Are event-driven ingestion and **scheduled full scans** combined?
13. Are pagination, rate limits, read-permission errors, and missing telemetry handled cleanly?
14. Do orphan or shadow identities carry investigating owners, severity, and SLAs?
15. Are principals/keys shared across workloads or environments detected?
16. Are overdue credentials, long-lived static secrets, and unrotated keys alerted on?
17. Do human owner Joiner/Mover/Leaver events trigger reassignments/reviews?
18. Does workload decommissioning cover consumer analysis, grant/credential revocation, and readback?
19. Are re-grants from stale events/snapshots blocked after incidents, Mover, or Leaver?
20. Do access reviews involve reviewers who understand technical and API/resource scopes?
21. Is the inventory protected by RBAC/ABAC, auditing, and data minimization?
22. Is there an exception process with owner, scope, expiry, and compensating controls?
23. Do KPIs measure coverage/quality rather than raw principal counts alone?
24. Are tombstones kept so new principals are never confused with retired identities?
25. When an account is disabled/revoked, are **targets verified** rather than trusting incomplete connector responses?

## 37. Self-check questions

**Question 1.** Are service identity and credential the same object?

**Answer:** No. **Identity/principal** represents the subject, while **credential** is the means to prove the subject. One principal can hold multiple credentials and rotate keys without changing its identity.

**Question 2.** A Kubernetes app has a `ServiceAccount`, a cloud principal, and a DB user. Is a single row with the app name enough for inventory?

**Answer:** No. Link **one workload to multiple principals and separate grants/credentials** so scope and revocation can be managed per type.

**Question 3.** Cloud IAM returns no principals for a project because the connector lacked permissions. Can we conclude the principal was deleted?

**Answer:** No. The accurate status is **`UNKNOWN`/`INCOMPLETE`** for that scope. Resolve read permissions and rescan.

**Question 4.** A service principal has gone unused for 120 days. Can it be deleted immediately?

**Answer:** Not automatically. Check **telemetry, owner, scheduled jobs/DR runbooks, dependencies, privileges, and risk** before decommissioning.

**Question 5.** The creator of an API client resigned while the nightly batch still runs production. Should the service principal be deleted immediately?

**Answer:** No. **Transfer ownership, assess/rotate secrets and personal admin rights**, then retain or retire the principal based on workload lifecycle—not solely the creator's Leaver event.

**Question 6.** Why is an OAuth client registration with `client_id` insufficient to conclude a client secret exists?

**Answer:** The client may use another authentication method or be a public client. Inventory actual **authentication methods and credentials/trust**, rather than inferring from object names.

**Question 7.** Inventory shows a `reader` role in the cloud. Does that prove the principal reads only one tenant?

**Answer:** Not yet. Check **resource scope, role permissions, inheritance/resource policies, and deny/ABAC constraints** where applicable.

**Question 8.** Why store `serviceIdentityId` separately from `displayName`?

**Answer:** `DisplayName` can change or collide; native principals can be deleted and recreated with the same name. A stable ID paired with native ID/security boundary enables **accurate correlation and lineage**.

**Question 9.** IaC reports a principal removed, yet old tokens still call the production API successfully. Is decommissioning complete?

**Answer:** No. **Desired state and effective access still diverge**; block tokens/sessions or API permissions as supported and verify at the target.

**Question 10.** Why is a principal shared across multiple pipelines harder to govern?

**Answer:** It expands blast radius, blurs per-job attribution, and risks breaking multiple consumers during rotation/revocation. Consider **splitting identities by workload/environment with minimal scope**.

**Question 11.** If using workload federation with no static secrets, is inventory still needed?

**Answer:** Yes. You must track **principals, issuers, subject/audience constraints, workload owners, target roles, and trust lifecycles**. Federation removes one class of risk, not permission governance.

**Question 12.** When should a service identity be marked `RETIRED_VERIFIED`?

**Answer:** When retirement is approved for closure, **grants, credentials/trust, sessions, and mandatory access paths** have been revoked or blocked, and risk-aligned readback/effective verification evidence exists—not merely because the record was removed from the catalog.

## Conclusion

**Service identity inventory is the foundation of machine identity governance in IAM.** A trustworthy inventory does not merely list accounts; it connects **`workload → principal → credential/trust → grant → resource → owner`**, separates **desired, observed, and effective access**, reports data coverage and freshness, and detects **orphan, shadow, dormant, and overprivileged identities**. It must stay current via registration, events, periodic scans, and reconciliation; store secrets by secure reference rather than raw values; and enforce authoritative reviews, rotation, and verified decommissioning. Connecting inventory to **Joiner–Mover–Leaver** enables transferring owners and revoking risky human privileges and credentials on staff changes without breaking valid services. Combining **IdP/SSO, SCIM where supported, RBAC/ABAC/PBAC, PAM/JIT, service catalogs, vaults, and auditing** reduces residual access while keeping operations controlled.
