# Assigning Permissions to Services in IAM Identity Lifecycle Management

## 1. What is assigning permissions to a service?

**Assigning permissions to a service** (*service authorization/entitlement assignment*) is the process of defining, approving, provisioning, and verifying **which actions a service identity or workload may perform on specific resources**, within authorized scopes, durations, and conditions. Recipients can be backend APIs, batch jobs, CI/CD pipelines, containers, serverless functions, SaaS integrations, bots, or automated controllers, rather than an interactively signed-in human user.

For example, the `invoice-sync` service needs to **read an invoice queue** and **write processed results** to a project bucket. It does not need permission to delete all buckets, alter IAM policies, or view all organizational secrets. Conveniently assigning `storage-admin` to this service means a code bug or compromised credential can cause impact far beyond invoice synchronization.

Within the **`SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`** module, this topic belongs to the **Service identity** chapter and ties to **Joiner–Mover–Leaver (JML)** identity lifecycle management: verifying and registering subjects, creating accounts/workload identities, granting permissions, reviewing when functions or owners change, and revoking permissions when services stop or cease to qualify. Relevant mechanisms include **IdP, SSO, SCIM, RBAC/ABAC, policy-based authorization, IAM/IGA, service accounts, auditing, and reducing residual access**.

The goals of this lesson are to enable learners to:
- Distinguish service identity, credential, role, permission, and access token.
- Design **least privilege by action–resource–scope–condition**, rather than by account name alone.
- Select provisioning and authentication methods suitable for *machine-to-machine (M2M)* flows.
- Organize request/approval, ownership, SoD, provisioning, and runtime enforcement.
- Handle service onboarding, workload changes, owner transfers, service retirement, credential rotation, and residual access.
- Verify effective permissions via inventory, readback, negative tests, and auditing.

> **Principle:** a successfully authenticated service identity **does not automatically mean** it is allowed to perform any operation. To access a resource, the service must hold a **matching entitlement**, checked by a policy enforcement point and still valid at request time.

## 2. Distinguishing identity, principal, credential, role, and permission

These concepts often appear together in service configurations, yet serve distinct roles.

| Concept | Meaning | Example | Confusion to avoid |
| --- | --- | --- | --- |
| **Service/workload identity** | Logical identity of an app or task | `svc-invoice-sync` | Not an HRIS human user |
| **Principal** | Subject evaluated by the target system for permissions | Service principal, cloud workload principal | May have provider/tenant-specific IDs |
| **Service account** | Technical account representing a service on a platform | Kubernetes `ServiceAccount`, SaaS account | Not every workload uses the same account type |
| **Credential/authenticator** | Evidence used to authenticate a principal | Certificate, signed token, client secret, managed identity | Having a credential does not mean having all permissions |
| **Permission/privilege** | An allowed action on a resource/scope | `queue:consume`, `object:write` | Action names must match target semantics |
| **Role** | Governed collection of permissions | `INVOICE_QUEUE_CONSUMER` | A role may be overly broad or inherit extra rights |
| **Role assignment/binding** | Relationship between principal and role on a scope | `svc-a` assigned a role on queue X | Binding does not verify previously issued tokens/sessions |
| **Policy** | Permit/Deny rules and conditions | Allow only workloads in production namespace to write bucket A | Must be enforced, not merely declared |
| **Access token/session** | Proof or capability used at runtime per protocol | OAuth 2.0 access token, mTLS session | Tokens have expiry and audience; may stay alive after revocation |
| **Service owner** | Team/person accountable for business and operations | Billing Platform team | Owner is not the principal receiving runtime permissions |

One logical identity may manifest as **multiple technical principals** across cloud, Kubernetes, and SaaS. For instance, `invoice-sync` in Kubernetes uses service account `billing/invoice-sync` while mapping to a cloud storage principal. Store **identity bindings** across objects; never assume identical names mean the same identity.

### Authentication differs from authorization

**Authentication** answers: can the caller prove it is the claimed workload/principal? **Authorization** answers: may that principal execute `object:write` on which tenant's bucket, under what conditions?

**Provisioning** sets up accounts/roles/bindings; **runtime authorization** at the API/PEP decides each operation; **reconciliation** compares desired vs. actual permissions. These three steps must be designed separately.

## 3. Why must service permissions be governed as a lifecycle?

Services run continuously, automatically, and often access APIs, databases, secrets, or infrastructure resources. A misassigned permission can be exercised at high frequency without any human interaction.

Common risks:

1. **Overly broad initial permissions** granted for quick integration and never narrowed before production.
2. **Long-lived credentials** copied into CI logs, configs, or container images.
3. **Role accumulation after functional changes**: adding new permissions without removing old ones.
4. **Orphan service accounts** when the creator resigns while the service still runs, or the service stops while the account remains active.
5. **Unisolated environment scopes**: development workloads can act on production resources.
6. **Overly broad tokens or trust policies**: multiple unrelated workloads can assume the role.
7. **Delegation/impersonation** letting a service indirectly wield greater privileges than its visible role suggests.
8. **Lack of auditability** because multiple applications share a single account or API key.

A permission-assignment program must ensure **"who/which app can do what, where, and when?"** is answerable across **design**, **stored configuration**, and **runtime behavior**.

## 4. Service permission lifecycle and Joiner–Mover–Leaver mapping

The **JML** model typically describes employees, yet serves as a mental model for **workload lifecycles** using non-HRIS authoritative sources.

| Service stage | JML equivalent | Authoritative event | Permission action |
| --- | --- | --- | --- |
| Register new service | Joiner | Approved service registry/deployment | Create identity, minimal role, scope, owner |
| Introduce to new environment | Joiner or Mover | Effective release/change record | Provision environment-specific rights; verify trust |
| Change mission/API/tenant | Mover | Approved architecture, repo, or manifest change | Compute `toGrant/toRevoke/toKeep`, check SoD |
| Transfer owner/team | Mover | Service catalog ownership change | Reassign owner, audit permissions and credentials |
| Suspend or isolate workload | Suspension | Incident or policy risk | Block authentication/authorization as appropriate |
| Retire service | Leaver | Service registry marks retired | Revoke roles, trust, credentials, sessions |
| Relaunch service | Rejoin/restore | New workload approval | Recompute permissions from current policy; never restore all old grants |
| Human owner resigns | **Not automatically a service Leaver** | Human HRIS Leaver | Transfer owner, audit credentials; never blindly delete production |

**Sources of truth for workloads** can include a CMDB/service registry, deployment catalog, governed GitOps/IaC repositories, and the application owner. **HRIS** is authoritative for whether an accountable human still works here, but **does not directly decide** whether a batch job still needs to run.

### Role lifecycles must also be managed

Not only principals have lifecycles: **role definitions**, **bindings**, **policies**, **credentials**, and **federated trusts** all have versions, owners, effective dates, and expiration dates. An active role may have permissions added without creating a new binding; in that case, **the blast radius of every service holding that role expands**.

## 5. Inventorying the service before granting permissions

Never grant `admin` to a service based solely on a repository name or ticket requester. First establish **who operates the service and what mission it performs**.

A useful service identity registry can record:

| Field | Example | Used for |
| --- | --- | --- |
| `serviceId` | `svc-invoice-sync` | Stable logical key |
| `ownerTeam`, `backupOwner` | `billing-platform` | Reviews, escalation, handoff |
| `businessPurpose` | Sync invoices from queue to reporting | Business justification |
| `applicationId` / `repoId` | `billing-sync-repo` | Link to source/deployment |
| `environment` | `production` | Scope confinement |
| `workloadLocator` | Namespace/service account/job identity | Verify real workload |
| `cloudPrincipalId` / `clientId` | Provider-assigned ID | Link to target account |
| `trustIssuer`, `subjectPattern` | OIDC issuer and exact subject | Prevent spoofing or overly broad trust |
| `dataClassification` | Internal/Confidential | Determine control level |
| `targetResources` | Approved queue and bucket | Standardize scope |
| `riskTier` | Medium/High | Approval, review, and lifetime |
| `sourceVersion` | Version in service registry | Guard against stale events |
| `status` | Planned/Active/Suspended/Retired | Gate permissions by lifecycle |
| `reviewedAt`, `nextReviewAt` | Per policy | Prevent unowned services |

One service may have **multiple deployments** across dev/staging/prod. Never share one powerful principal across all environments merely because they share a codebase. Where appropriate, separate service identities to shrink blast radius and simplify auditing.

### Identity IDs vs. target IDs

Use a logical key like `serviceId` for orchestration; at targets, store **provider principal IDs, account IDs, role IDs, and resource IDs**. Never rely on display names or fake service emails as immutable keys.

## 6. Least privilege: action, resource, scope, condition, and time

**Least privilege** for a service means granting only **the set of necessary operations** on **specific resources**, under **appropriate conditions**, for **the required duration**.

A requirement can be expressed as:

```text
(subject, action, resource, scope, condition, validFrom, validUntil)

subject:    svc-invoice-sync@production
action:     queue:consume
resource:   invoice-events-prod
scope:      tenant=VN / billing
condition:  valid workload issuer/subject
validFrom:  When approved release is deployed
validUntil: When service or mission is retired
```

This pattern is a **conceptual model**, not official API syntax for any specific cloud.

| Service needs to | Overly broad approach | Least-privilege approach |
| --- | --- | --- |
| Read an invoice queue | Administer entire messaging service | Consume one queue, exact project/tenant |
| Write reports to a bucket | `storage-admin` across all buckets | `PutObject` on exact prefix/bucket; no delete unless needed |
| Read a connection secret | Permission to read all secrets | Read one secret ID in production environment |
| Read customer data for tenant A | `SELECT` across entire DB | Only tenant A schemas/tables/rows per DB capability |
| Deploy one application | Cloud org-wide admin | Deploy to exact namespace/project; cannot edit IAM policy |
| Read metrics | Production shell access | Read-only metrics API with restricted scope |
| Send notification emails | Administer entire mail domain | Only send API from approved sender/domain |

### Scoping to real resources

A policy permitting `report:read` is insufficient if it ignores which tenant/legal entity owns the report. When permissions depend on resources, the enforcement point must fetch **resource ownership/tenant from trusted server-side sources**, never just a client-asserted query string.

### Duration and purpose

A long-running service may need durable bindings, yet that does not mean **every dangerous permission must exist forever**. Migration, data backfill, or production deployment rights should carry expirations or be active only per job/release when supported by the platform.

## 7. RBAC, ABAC, and PBAC when assigning permissions to services

**RBAC (Role-Based Access Control)** groups permissions into roles; **ABAC (Attribute-Based Access Control)** constrains access by principal, resource, and environment attributes; **PBAC (Policy-Based Access Control)** organizes and evaluates those rules into enforceable authorization decisions.

```mermaid
flowchart LR
    REG["Service registry + owner"] --> IGA["IAM/IGA: request, approval, policy"]
    IGA --> B["Role / entitlement binding"]
    B --> ROLE["Role: allowed actions"]
    ATTR["Issuer, namespace, environment, tenant, resource"] --> PDP["Policy decision"]
    ROLE --> PDP
    C["Authenticated workload credential"] --> PEP["PEP: API / DB / cloud control plane"]
    PDP --> PEP
    PEP --> RES["Protected resource"]
    RES --> OBS["Audit + observed entitlement"]
    OBS --> IGA
```

For example, the role `INVOICE_EVENT_CONSUMER` holds `queue:read` and `queue:ack`. ABAC can require `environment=production`, `tenant=VN`, the queue belonging to Billing, and credentials from an approved trust issuer.

**Role bindings and policies may live in the same system**, yet simply committing a YAML file saying "allow" does not guarantee enforcement. You must know **which rules the target's PDP/PEP or engine actually evaluates**, its default behavior, and where resource scope is checked.

### Interaction of deny, allow, and inheritance

Platforms may support **explicit deny**, permissions boundaries, inherited roles, or resource policies. Effective access **is not always a simple union**. During reviews, read the provider's actual semantics and check inherited roles, direct grants, group memberships, and negative conditions.

## 8. Designing a role catalog for workloads

A **role catalog** for services should be approved by application or resource owners, never constructed by cloning production admin roles onto every service.

| Role field | Purpose |
| --- | --- |
| `roleId` / `version` | Stable key and version |
| `businessPurpose` | Which task requires the role |
| `ownerId` | Who controls the role definition |
| `permissions` | Actual actions, not just role display name |
| `eligibleServiceTypes` | API, batch, CI/CD, system connector… |
| `resourceScopes` | Project, tenant, namespace, prefix, schema |
| `environmentRestrictions` | Dev/staging/prod and valid deployment paths |
| `trustRequirements` | Issuer/subject/audience, mTLS, or credential |
| `riskTier` / `sodConstraints` | Risk level and conflicts |
| `maxGrantDuration` | Limit when temporary access applies |
| `targetMappings` | Cloud roles, Kubernetes Roles, DB grants, SaaS scopes |
| `lifecycleStatus` | Draft/Active/Deprecated/Retired |

### Avoiding two design pitfalls

**Role explosion:** creating thousands of indistinguishable roles so reviewers blindly approve by name. Use small business roles paired with resource scopes/ABAC instead of spawning a new role for every combination, **when supported by the platform**.

**Overly broad roles:** bundling `read-secret`, `delete-data`, and `grant-admin` into one `SERVICE_OPERATOR` role for convenience. Split roles along responsibility boundaries and dangerous capabilities, avoiding broad wildcards.

## 9. Permission assignment requests: who requests, who approves?

**A service permission request** needs clear accountability and enough data for risk analysis. Never treat a merged pull request as default security approval unless the workflow enforces corresponding controls.

A solid request includes:

- `requestId`, `serviceId`, technical principal, environment, tenant, and target system.
- Specific permissions/roles, resource IDs, scope, and duration.
- Business purpose, rationale for why weaker roles do not suffice, and ticket/change/release ref.
- Service owner, application/data owner, and cost owner if relevant.
- Data/production risk, privilege escalation paths, and SoD checks.
- Intended credential type and trust policy if federated.
- Step-up/JIT conditions for sensitive operations, if supported by the platform.
- Revocation plan upon job termination/retirement and readback method.
- Policy/role catalog version, requesting actor, and approval chain.

### Separation of stakeholder authorities

| Stakeholder | What they must confirm |
| --- | --- |
| **Service owner** | Workload is active and genuinely requires the capability |
| **Application owner** | Task, API, and application configuration are appropriate |
| **Data/resource owner** | Data scope, tenant, and security labels are appropriate |
| **Platform/IAM owner** | Permissions, trust, role limits, provisioning/revocation mechanics |
| **Security/SoD authority** | Conflicts, elevated privileges, exceptions, or risks |
| **Independent approver** | For sensitive rights, prevents requester self-granting admin |
| **Connector operator** | Executes accurately on target; does not decide on behalf of business owner |

**An engineer authorized to edit pipelines is not necessarily authorized to self-approve `cloud-admin` for that same pipeline.** Where systems support policy-as-code, require independent review for dangerous permission expansions.

## 10. Segregation of Duties (SoD) and self-escalation risks

**SoD** applies to services as well. Even though a workload lacks human intent, an identity can be configured to **grant itself extra privileges or disable controls**, causing severe impact if its code or credentials are compromised.

| Permission A | Permission B | Potential conflict |
| --- | --- | --- |
| Edit IAM policies | Self-assume/assign admin role | Self-privilege escalation |
| Deploy code to production | Self-approve pipeline/release | Bypasses change control |
| Write payment records | Modify transaction audit logs | Hides unauthorized changes |
| Read all service secrets | Execute arbitrary code across workloads | Easy lateral movement |
| Create service principals | Assign broad permissions to principals | Creates privileged "shadow" identities |
| Alter trust policies | Mint tokens from self-controlled issuer | Spoofs federation path |
| Delete backups | Delete audit logs and alerts | Destroys recovery/forensics |

**SoD is not checked by role names alone.** Evaluate effective permissions and **privilege chains**: a service allowed to edit CI configs can end up running deployments under a stronger principal; even if the initial role isn't named `admin`, the blast radius is large.

### Impersonation and pass-role permissions

Permissions letting a workload **act as another principal, sign tokens on an identity's behalf, assign roles to jobs, or pass credentials** must be classified as potential **privilege escalation** rights. Inspect **who can be impersonated**, **what permissions the target principal holds**, **resource/condition bounds**, and **who controls the executed code**.

## 11. Selecting M2M authentication before assigning permissions

Authorization and authentication are two independent axes, yet must be designed together. **Even a minimal role is unsafe if the credential representing that role is scattered too broadly**.

| Method | When suitable | Risks/controls |
| --- | --- | --- |
| **Managed identity** | Workload runs on a platform with integrated identity | Bind workload to resource/environment; avoid shared principals |
| **Workload identity federation** | CI/CD, Kubernetes, or workload crossing from one trust domain to another cloud | Check issuer, audience, subject, and specific trust policy |
| **mTLS with certificates** | Service-to-service over supporting meshes/APIs | Certificate identity, rotation, revocation, trust chain |
| **OAuth 2.0 client credentials** | Service calls APIs via an authorization server | Client authentication, scope, audience, token TTL |
| **Short-lived signed token** | Workload proves provenance within supporting systems | Signature, issuer, audience, expiry, replay protection |
| **Client secret/API key** | Legacy integrations lacking better alternatives | Vault, expiry, rotation, scoped permissions, auditing |
| **Static password** | Legacy product dependency | Protect and phase out when feasible |

Prefer **credentials requiring no long-lived stored secrets** when supported by the platform: managed identities, federation, or short-lived tokens. However, **never claim federation is automatically safe** if the trust policy lets every job in a repo/org assume a production role.

**Human SSO logins** are not mandatory for workloads; services may lack browser sessions. **SCIM** can sync certain identity objects, yet does not automatically configure all M2M permissions or replace token issuance mechanisms.

## 12. OAuth 2.0 client credentials: scope and audience

A service calling an API can use the **OAuth 2.0 Client Credentials Grant** as designed by the authorization server. The client authenticates with the authorization server and receives an **access token** for authorized resources. Distinguish:
- **Client credential** lets the authorization server authenticate the client.
- **Scope** is a requested/granted capability contract per the server, not automatic proof accepted by every API.
- **Access token** is validated by the resource server and used only for the designated audience/resource.
- **API authorization** must verify the actual action/resource/tenant, not just check for a generic scope string.
- **OIDC ID token** conveys identity authentication to the client under the appropriate protocol and **must never be substituted arbitrarily for an access token**.

**Illustrative** HTTP example with placeholder credentials:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=invoice.events.read
```

In a real configuration, the client must also **authenticate using a method allowed by the authorization server** (e.g., `private_key_jwt`, mTLS, or a protected client secret). The request above **is not a complete runnable token request**; it merely illustrates grant type and scope. Never hardcode client secrets into examples, source control, or logs.

When a resource server receives an access token, it must validate according to token format and contract: **issuer, audience, lifetime, signature if JWT, required scopes/roles, client/principal identity, and resource policies**. Opaque tokens may require introspection or another validation method specified by the authorization server.

### "Having scope" does not guarantee "resource permission"

A token containing `invoice.events.read` must still be denied from reading another tenant's queue when access depends on tenant. The PEP/API must verify **resource ownership, tenant, environment, and current policy**, rather than treating scope as a system-wide pass.

## 13. Workload identity federation: two steps of trust and authorization

**Federation** lets a workload from a source system present identity evidence accepted by a target system to obtain an appropriate credential/token, often reducing static key usage.

A typical model:

```mermaid
sequenceDiagram
    autonumber
    participant W as CI/CD workload
    participant S as Trusted workload issuer
    participant T as Cloud STS / Federation
    participant A as Cloud API / PEP
    participant R as Target resource
    W->>S: Obtain workload token per job identity
    S-->>W: Token with issuer, subject, audience, expiry
    W->>T: Request exchange/assume scoped principal
    T->>T: Verify issuer/audience/subject + trust policy
    T-->>W: Short-lived cloud credential per role binding
    W->>A: Call action on resource
    A->>A: Authorization per effective IAM/policy
    alt Permit matching scope
        A->>R: Execute operation
    else Deny
        A-->>W: Deny
    end
```

**Trust policy** answers: **which source workloads are allowed to assume the target principal**? **Permission policy** answers: **what can the target principal do**? Both layers must be narrow enough.

For example, a production pipeline trust policy should bind **issuer, audience, repository, branch/tag or environment, subject, and event type** depending on trusted claims supplied by the issuer. Avoid wildcards like "any repo/any branch may assume the production deploy role."

### Data you should not trust blindly

Never trust `branch=main` sent by the workload in an HTTP body. Trust conditions must attach to **signed assertions from a trusted issuer** validated per contract. One issuer may format subjects differently from another; never copy a policy between vendors without checking semantics.

## 14. Assigning permissions to services in cloud IAM

Cloud platforms vary in principals, roles, resource policies, and authorization conditions. General mindset:

1. Identify which environment the **actual workload identity** runs in.
2. Select the **resource/project/subscription/account** where permissions apply.
3. Define **minimum actions** per resource.
4. Check whether the **role allows escalation** or depends on another trust policy.
5. Create bindings per policy via approved IaC/APIs.
6. Test **Permit within scope** and **Deny outside scope**.
7. Read back roles/policies/permissions at the target; log the change and owner.
8. Review periodically and upon lifecycle events.

### Scoping by environment

A dev pipeline may need deploy access to a dev namespace, yet **must not inherit production permissions** by sharing a cloud principal. Separate IDs, trust conditions, and resource scopes for dev/staging/prod, avoiding tenant or subscription wildcards.

### Resource policies vs. principal policies

Permissions can arise from **principal-attached policies** or **resource-attached policies**. A service stripped of its direct role may still retain access via **resource shares, group memberships, or other policies**. Reconciliation must inspect every permission path supported by the target.

## 15. Assigning permissions to a Kubernetes ServiceAccount: practical example

In Kubernetes, a **ServiceAccount** is an identity for processes in a Pod. **Kubernetes RBAC** provides `Role`/`ClusterRole` and `RoleBinding`/`ClusterRoleBinding` objects to authorize operations against the Kubernetes API.

Suppose the `invoice-sync` workload in the `billing` namespace **only reads ConfigMaps** in that namespace. The configuration below **illustrates Kubernetes RBAC**:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: invoice-sync
  namespace: billing
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: invoice-config-reader
  namespace: billing
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: invoice-config-reader-binding
  namespace: billing
subjects:
  - kind: ServiceAccount
    name: invoice-sync
    namespace: billing
roleRef:
  kind: Role
  name: invoice-config-reader
  apiGroup: rbac.authorization.k8s.io
```

Notes:
- A **Role** in the `billing` namespace does not grant permissions in other namespaces; `ClusterRoleBinding` has broader scope and must be reviewed separately.
- `get/list` here are **permissions to read Kubernetes ConfigMaps**, not cloud queues or buckets.
- When using a `ServiceAccount` in a Pod, reference the exact account; avoid relying on the `default` account, which easily accumulates uncontrolled permissions.
- Mount `ServiceAccount` tokens only when the workload needs to call the API; evaluate `automountServiceAccountToken` and projected/short-lived tokens based on platform version and capabilities.
- A Kubernetes `ServiceAccount` for calling the Kubernetes API **differs** from a cloud principal used to access storage. Bridging via workload identity/federation requires separate trust and role bindings.

**Never grant a cluster-wide admin `ClusterRoleBinding`** just so a Pod can read a `ConfigMap`. The example also omits access to `secrets`; secrets are sensitive resources requiring separate approval.

## 16. Assigning permissions for databases, queues, and object storage

A single service often accesses multiple targets with differing authorization models. **Never merge everything into one administrative credential**, because a single API vulnerability could lead to data loss or infrastructure tampering.

| Resource | Suitable permissions | Additional checks |
| --- | --- | --- |
| Database | `SELECT` on views/schemas, `INSERT` into allowed tables | Row-level security, tenant isolation, avoid DDL/admin |
| Message queue | Consume/ack on specific queue | Disallow publish/delete queue if unnecessary |
| Object storage | Read/put on one bucket/prefix | Avoid full list or unnecessary delete |
| Secrets manager | Read exact secret ID | Secrets may hold stronger credentials; rotation |
| KMS/encryption service | Decrypt/encrypt per key/condition | Block decrypting out-of-scope data |
| Metrics/logging | Publish metrics or read approved logs | Logs may contain PII/secrets |
| CI/CD artifacts | Read approved packages/attestations | Block writing forged artifacts/signatures |
| HTTP API | Endpoint/action/tenant scope | Token audience, PEP object-level authorization |

### Database: SQL grants are not the entire control

A DB role with only `SELECT` can still read **every row containing sensitive data** without schema/table/row restrictions. For multi-tenant databases, enforce **server/DB-level tenant isolation**, rather than trusting `WHERE tenant_id = ?` supplied by the client without binding to a trusted principal.

### Queue: separate producers and consumers

A service receiving invoice events may only need consume rights; an emitting service only needs publish rights. If both hold permission to create/delete queues or edit ACLs, blast radius grows sharply. Check **dead-letter queues, retry topics, and admin APIs** too, not just the primary queue.

### Object storage: distinguish read, write, list, and delete

`object:write` may not require `object:list` or `object:delete`. Prefix or resource path restrictions must be enforced by the target IAM, especially when multiple tenants share a bucket.

## 17. Multi-tenancy, environments, and data classification

**Tenant isolation** is a vital boundary when a service handles multi-customer data. A role granting `document:read` does not mean the service may read every document.

Example:

```text
serviceId: svc-report-generator
environment: production
allowedActions: report:read, report:render
tenantScope: tenant-vn
dataScope: legalEntity=VN
deniedActions: user:grant-admin, report:delete
```

These fields are a **conceptual description**; actual implementations must verify how targets support explicit deny, tenant conditions, and resource metadata.

### Trusted sources for attributes

- Tenant/resource ownership fetched from the **resource server or data catalog**.
- Workload environment fetched from **runtime/platform identity**.
- Service lifecycle/owner fetched from the **service registry**.
- Role assignments fetched from **IAM/IGA/target inventory**.
- Client scope/audience fetched from **verified tokens**, never untrusted headers.

An API request with body `{"tenantId":"tenant-vn"}` cannot self-prove the service holds tenant VN rights. The **PEP** must evaluate trusted identity and resource metadata.

## 18. Provisioning permissions via IaC/GitOps and policy-as-code

For workloads, **Infrastructure as Code (IaC)** or **GitOps** versions role bindings and curbs hard-to-audit manual changes. However, a commit to a repository **is not sufficient by itself** to consider a permission approved or enforced.

Sound workflow:

1. Service owner describes the action/resource/scope change and justification.
2. Pipeline checks syntax, policy lints, wildcards, escalation rights, and SoD.
3. Resource owner/Security reviews sensitive changes per policy.
4. Apply using a least-privilege deployment identity, never a standing `global-admin`.
5. Store commit/review/approval/change ID and policy version.
6. Read back permissions at the target; do not treat `terraform plan` or `kubectl apply` success alone as sufficient.
7. Alert on **drift** if someone grants manual direct access outside IaC.
8. When the service stops, produce a safe **revoke/deprovision plan**, verify dependencies, and close ownership.

**"Desired" Git configuration can diverge from actual permissions** due to manual changes, failed APIs, or eventual consistency. Observed state and reconciliation are essential.

### Illustrative conceptual permission manifest

```yaml
serviceId: svc-invoice-sync
ownerTeam: billing-platform
environment: production
target:
  type: object-storage
  resourceId: bucket-billing-reports
grant:
  actions:
    - object:put
  prefix: reports/processed/
  duration: service-lifecycle
approval:
  requiredOwners:
    - storage-resource-owner
    - service-owner
review:
  riskTier: medium
  reviewPolicyRef: workload-entitlement-v4
```

This is **not official syntax for any vendor**, rather a **proposed data model**. A field like `duration: service-lifecycle` is meaningful only if the provisioning orchestrator handles service retirement and triggers auto-revocation accordingly.

## 19. Provisioning permissions: desired state vs. observed state

After approval, the system must **create or update role bindings at the target**. It is critical to distinguish:

- **Desired entitlement:** permissions the service **should have** under current policy.
- **Declared configuration:** permissions declared/submitted via IaC, IAM API, or ticket.
- **Observed assignment:** roles/bindings existing at the target.
- **Effective access:** whether the service can actually perform that action/resource, factoring in denies, conditions, and tokens.

```mermaid
flowchart TD
    A["Approved service request / JML event"] --> B["Compute desired entitlements"]
    B --> C["Diff target observed bindings"]
    C --> D["Risk, SoD, dependency check"]
    D --> E["Plan: toGrant / toKeep / toRevoke"]
    E --> F["IAM / Cloud / Kubernetes / DB connector"]
    F --> G["Target role and policy state"]
    G --> H["Readback + effective access verification"]
    H --> I{"Desired state reached?"}
    I -->|Yes| J["VERIFIED + evidence"]
    I -->|No| K["PARTIAL/UNKNOWN + owner/deadline/retry"]
    K --> C
```

### Look beyond HTTP status codes

A cloud API returning success may only confirm **the binding was written**, while permissions update only after cache/replication finishes. If permissions are also granted via another path, effective results shift further. Identify **authoritative observation points and consistency SLAs**.

### Do not create roles when ID correlation is ambiguous

If a target has two principals sharing a display name, never pick the first record. Verify provider principal ID, tenant, issuer, and service binding before granting or revoking to prevent misassignment.

## 20. Permission duration: standing, time-bound, and JIT

**Long-running services** may need stable permissions for their mission lifecycle; however, **sensitive jobs** like migrations, backfills, or production deployments only need brief windows.

| Grant model | When appropriate | Risks to manage |
| --- | --- | --- |
| **Long-lived binding** | Continuously running background services | Reviews, owner, versioning, revoke on mission change |
| **Time-bound assignment** | Batch jobs or fixed-term projects | Auto-expiry and post-expiry reconciliation |
| **JIT role activation** | Production deployments or sensitive operations | Approval/activation, audit, residual sessions/tokens |
| **Short-lived federated credentials** | CI/CD, containers from trusted issuers | Narrow trust policy, audience, token TTL |
| **Ephemeral service principal** | Fully governed short-lived jobs | Cleanup, correlation, preventing orphans |

**Credential lifetime differs from role lifetime.** A token may expire in 10 minutes, yet if any workload in a repo can keep exchanging for new tokens to assume an admin role, the long-lived permission sits in the **trust policy**. Conversely, deleting a role without blocking issued tokens leaves a residual access window.

### Do not apply JIT mechanically

A job processing continuous events should not wait for human approval on every request. Use pre-approved automated policies, short-lived tokens, and minimal roles. For abnormal/high-risk operations, require approvals or step-up controls suited to **machine workflow inputs**.

## 21. Service Mover: changing APIs, permissions, environment, or owner

**Mover** for a workload includes changing duties, splitting services, switching tenants, changing environments, changing repos/issuers/namespaces, or transferring ownership.

Example:

```text
Before:
  svc-invoice-sync -> queue:consume(invoice-prod)
  svc-invoice-sync -> object:put(reports-prod/*)
  svc-invoice-sync -> secret:read(legacy-db-password)

After migration to managed database:
  KEEP   queue:consume(invoice-prod)
  KEEP   object:put(reports-prod/processed/*)
  REVOKE secret:read(legacy-db-password)
  GRANT  database:write(invoice-processed-table, tenant=VN)
```

A change **is not just adding new permissions**. The system must compute `toRevoke`, `toGrant`, and `toKeep` from the approved service catalog/version; skipping revocation causes privilege creep over time.

### Changing identity source/trust

If CI/CD moves repositories or OIDC issuers, audit **trust conditions**. Never leave trust for the old issuer/repo enabled "just in case" indefinitely. If a transition window is needed, record scope, owner, and expiry, and verify neither trust path opens unexpected access.

### Transferring owner

When the engineer who created the service resigns or changes departments: update owner/backup owner, operational permissions, credential custody, and reviewer assignments. **Do not automatically shut down a production service** solely because the former owner hit Leaver, yet **never leave an unowned workload holding privileges**.

## 22. Service Leaver/retirement: revoking permissions and trust

When a service genuinely stops running, the goal is not merely deleting an account, but ensuring **no valid access path remains from that identity to resources**.

The workflow should:

1. Receive an authoritative `SERVICE_RETIRED`/workload decommission event from the **service registry**.
2. Check dependencies: jobs, consumers, queues, data, owners, and retention obligations.
3. Stop issuing new credentials/tokens: disable principal, remove trust, or block activation per platform.
4. Remove role/permission bindings across cloud, SaaS, DB, Kubernetes, APIs, and resource policies.
5. Revoke/rotate secrets, certificates, keys, and refresh tokens as appropriate; handle issued tokens per product capability.
6. Terminate sessions/JIT activations or lower TTLs for high-risk permissions.
7. Remove scheduled grants, pending access requests, and obsolete IaC/GitOps bindings to prevent **re-provisioning** after revocation.
8. Read back observed grants, test runtime denial, and record `VERIFIED`/`PARTIAL`.
9. Retain audit/evidence; handle data and account deletion per retention/backup policy.
10. Monitor for a period to catch roles/credentials reappearing from stale controllers.

**Never delete an account immediately before understanding dependencies**, because another valid workload might share that principal. However, unrevoked permissions must be **flagged with risk, remediation deadline, and compensating controls**, never left `PENDING` forever.

### Two distinct types of Leaver

- **Human owner Leaver:** requires transferring responsibility, evaluating credentials, and reviewing; the service may remain Active.
- **Service Leaver/retirement:** requires disabling the workload's principal, trust, and permissions per offboarding plan.

Conflating the two can cause outages or leave orphaned service accounts behind.

## 23. Residual access: access tokens, keys, sessions, and trust

One role change does not make all old credentials or authorization decisions vanish automatically.

| Residual path | Why is it dangerous? | Controls to consider |
| --- | --- | --- |
| **JWT access token** | May remain valid until `exp` if resource server skips current-state checks | Short-lived tokens, introspection/revocation if supported, runtime policy checks |
| **API key/PAT** | Exists independently of IdP/SSO | Inventory, revoke, and rotate |
| **mTLS certificate** | Issued certs may stay trusted until expiry/revocation mechanics | PKI revocation/trust updates, rotation |
| **Cloud role session** | Issued temporary credentials may persist within TTL | Session revoke/deny policies per platform |
| **Kubernetes token** | Pod keeps token or service account keeps bound role | Remove RBAC bindings and verify API access |
| **Direct resource policy** | Permissions sit outside primary principal roles | Inventory resource-side permissions |
| **Federation trust** | Old workload can still exchange for new credentials | Delete obsolete trust bindings/conditions |
| **Cached Permit** | PEP/PDP caches old authorization decisions | Invalidate, cap TTL, policy/entitlement versioning |

### Distinguish three milestones

```text
T0: IAM/IGA decides to REVOKE role
T1: Target deleted binding/trust and recorded observed state
T2: Resource server actually rejects the old action
T3: Reconciliation confirms no related grant path remains
```

**T0 does not equal T2/T3.** Revocation SLAs must measure what fits the risk and token/runtime mechanism, not merely connector HTTP responses.

### Rotation is not full permission revocation

Rotating a secret may invalidate the old credential when implemented properly, yet **the principal still retains its assigned roles**. If the workload is retired, remove **entitlements and trust**; key rotation alone is insufficient.

## 24. Runtime policy: PEP must enforce actual action–resource checks

**Policy Enforcement Point (PEP)** is where the API, cloud control plane, database, or proxy actually blocks requests lacking a valid Permit decision. A paper IAM policy is insufficient if endpoints can be reached via a bypass path.

General steps:

1. Verify workload identity from trusted mTLS/token/session.
2. Validate issuer, audience, expiry, subject/client, and required conditions.
3. Resolve the principal to a stable service identity and current lifecycle status when needed.
4. Determine the action from the server-side route/operation.
5. Load resource ID/tenant/classification from a trusted source.
6. Evaluate roles, direct grants, denies, ABAC conditions, SoD, and policy version.
7. Permit only exact scope; apply obligations such as auditing, masking, or rate limits if required by policy.
8. Log decision and enforcement trail without credentials.

```text
authorizeServiceRequest(principal, action, resourceId):
    service = registry.resolveTrustedPrincipal(principal)
    if service == UNKNOWN or service.status != ACTIVE:
        return DENY

    resource = resourceStore.load(resourceId)
    if resource == NOT_FOUND:
        return DENY_OR_NOT_FOUND

    context = trustedPolicyContext(
        subject=service.id,
        action=action,
        resource=resource.id,
        resourceTenant=resource.tenantId,
        serviceEnvironment=service.environment
    )
    decision = policyEngine.evaluate(context)

    if decision.effect != PERMIT:
        return DENY
    if not decision.matchesExactContext(context):
        return DENY
    if not enforceRequiredObligations(decision):
        return DENY

    return ALLOW_WITHIN(decision.scope)
```

Above is **pseudocode**. Real systems must define fail-safe behavior when PDP/PIP is unavailable, caching, TOCTOU, and token/session handling.

**Never write `if (token.valid) allowAll()`**: a valid token satisfies authentication only; resource permissions must still be evaluated.

## 25. Acting on behalf of users and confused deputy

A service can operate **on behalf of a user** (delegated access) or **under the application's own privileges** (application permissions). Never blur the two.

| Type | Subject and context | Authorization requirement |
| --- | --- | --- |
| **Application-only M2M** | Service calls API using its own principal | Only granted application permissions and matching scopes |
| **User-delegated request** | Service calls on behalf of an authenticated user | Verify both user/delegation rights and service/client rights per policy |
| **Service-to-service on-behalf-of** | API A calls API B carrying actor context | Appropriate audience, token exchange/delegation trust, and actor binding |
| **Impersonation** | Service permitted to act as another principal | Strict target, condition, lifetime, and audit controls; avoid casual use |

**Confused deputy** happens when a privileged service is asked to act on behalf of an unauthorized actor, yet the backend only checks the service's own rights. For example, a regular user calls an export API via a backend holding `data-export-admin`; if the backend skips user and tenant checks, it becomes a privilege bypass.

When granting application permissions, separate **services operating autonomously on approved missions** from **services acting per individual user**. Never use a full-privilege application access token as an excuse to skip user/resource checks at downstream APIs.

## 26. Canceling, modifying, and revoking grants with multiple sources

A single permission can have **multiple valid sources**: a baseline service-type role, a temporary request, a resource policy, or a technical group. Simply reversing the latest action can:

- Remove a permission **still required** by another policy.
- Retain a **no-longer-valid** permission from an overlooked IAM-external direct grant.
- Cause **drift** when GitOps/controllers re-assign roles after manual revocation.

Store `grantSource`, `grantRequestId`, `roleVersion`, and target IDs. Canceling a recent request does not imply deleting a shared account; service Leaver must address **all permission paths** belonging to the workload, including out-of-band grants.

### Desired-state diff pattern

```text
desired = computeApprovedEntitlements(service, currentPolicy)
observed = targetInventory.readAllRelevantGrants(service)

toGrant  = desired - observed (per target semantics)
toRevoke = observed - desired
toKeep   = desired ∩ observed

for each change:
  verify provenance, ownership, policy and affected dependencies
  execute safely
  read back target and effective access
```

Set difference/intersection is a **mental model**. Role hierarchies, explicit denies, policy conditions, and resource scopes are not simple string sets; specialized engines are needed to compute effective access accurately.

## 27. Race conditions, idempotency, and eventual consistency

In distributed systems, permission grants/revocations arrive asynchronously via queues, GitOps, IaC, or APIs. Scenarios to handle:

- An old grant retries after the service was Retired.
- A Mover event arrives late after a Leaver event.
- Connector times out while the target already added the role.
- Two controllers edit the same role binding concurrently.
- A pipeline reapplies an old manifest, restoring permissions Security just removed.
- Readback hits a stale replica before updates propagate.
- Display name reuse assigns permissions to the wrong new principal.

### Essential techniques

1. **Source event versioning and lifecycle generation:** determine the latest event from the authoritative source.
2. **Idempotency:** retrying an operation ID does not create duplicate roles/bindings.
3. **Optimistic concurrency/ETag or CAS:** prevent overwriting newer configs when targets support it.
4. **Execution ledger:** log request/operation ID, attempt, HTTP result, and target outcome.
5. **Readback before uncertain retries:** especially after post-commit timeouts.
6. **Desired-state reconciliation:** detect stale permissions remaining after eventual consistency.
7. **Revocation priority:** block stale grants from re-assigning roles to Retired services.
8. **Owner and deadline for `PARTIAL`:** never label unverified permissions as "completed."

**There is no automatic distributed transaction across IAM DB, cloud IAM, Kubernetes, and SaaS**. Design explicit `REQUESTED`, `RUNNING`, `UNKNOWN`, `PARTIAL`, `VERIFIED` states and target-specific remediation.

## 28. Pseudocode workflow for service permission assignment and reconciliation

This is **conceptual pseudocode**, not any vendor's API. Its aim is to show decision gates before deploying roles.

```text
reconcileServiceEntitlements(serviceEvent):
    require eventFromTrustedServiceRegistry(serviceEvent)
    require validLifecycleVersionAndEffectiveTime(serviceEvent)

    service = serviceRegistry.resolveStableServiceId(serviceEvent)
    if service == MISSING_OR_AMBIGUOUS:
        return BLOCKED_IDENTITY_CORRELATION

    policy = policyRegistry.loadApprovedVersion()
    requested = serviceAccessCatalog.load(service.id)

    if service.lifecycleStatus in [RETIRED, DISABLED]:
        desired = NONE
    else:
        require service.ownerIsActiveAndAuthorized()
        require requested.hasValidBusinessJustification()
        require approvedChangesMatchRoleAndResourcePolicy(requested)
        require noUnresolvedPrivilegedOrSoDConflict(requested)
        desired = policy.computeLeastPrivilegeForService(
            service=service,
            request=requested,
            environment=service.environment
        )

    observed = targetInventory.readEntitlementsAndTrust(
        service=service,
        includeDirectGrants=true,
        includeResourcePolicies=true,
        includeTemporaryGrants=true
    )

    plan = policyAwareDiff(desired, observed)
    plan = enforceRevocationBeforeConflictingGrant(plan)
    executionLedger.persistPlanWithVersionAndOperationIds(plan)

    for change in plan:
        require connectorIsLeastPrivilegedForTarget(change)
        current = serviceRegistry.loadCurrent(service.id)
        if current.lifecycleVersion != plan.lifecycleVersion:
            return REPLAN_WITH_CURRENT_SOURCE
        result = connector.executeIdempotently(change)
        executionLedger.recordOutcome(change, result)

    finalObserved = targetInventory.readBackAllRelevantScopes(service)
    effective = authorizationVerifier.evaluateSafeTests(service, finalObserved)

    if desiredEqualsVerifiedEffectiveState(desired, finalObserved, effective):
        audit.recordVerifiedServiceAccess(service.id, policy.version)
        return VERIFIED

    openPartialOrUnknownWithOwnerDeadline(service, finalObserved)
    return PARTIAL
```

Real implementations must also handle **races between final checks and grant APIs**, multi-system dependencies, live sessions/tokens, eventual consistency, and grants lacking observation APIs. For already-issued credentials, `desired=NONE` **does not prove all tokens are invalidated**.

### Never grant based on stale approvals

If a service's approval is from last month while the workload just switched tenants or Retired, the worker must **re-evaluate policy and lifecycle version**. Never use an old approval to bypass current state.

## 29. Auditing, ownership, and periodic review of service permissions

A service identity governance program must retain evidence of **who requested**, **who approved**, **what changed**, **current permissions**, and **when they were revoked**.

Audit records should include:

- `serviceId`, workload/principal ID, owner/backup owner, and environment.
- Role/permission/resource scope, grant source, risk tier, and role/policy versions.
- Request/approval IDs, actor, reason, and SoD/risk assessment.
- Credential type and trust issuer/subject/audience **in sanitized metadata form**.
- Connector operation IDs, target role bindings, grant/revoke timestamps.
- Readback and runtime verification results, status `VERIFIED`/`PARTIAL`/`UNKNOWN`.
- JML-equivalent events: service onboarding, owner transfer, environment migration, retirement.
- Incidents/exceptions, expiry, owner, and compensating controls.

**Never log raw client secrets, private keys, access tokens, session cookies, certificate private material, or passwords**. When referencing secrets, use protected secret manager IDs/metadata with dedicated retention and access control.

### Useful metrics

| KPI | Helps answer |
| --- | --- |
| **Service identity ownership coverage** | How many principals have valid owners? |
| **Over-privileged services** | How many services hold unjustified wildcards/admin roles? |
| **Standing privileged workload access** | Which standing high privileges can be reduced via JIT? |
| **Cross-environment grants** | Do dev/staging principals hold production rights? |
| **Credential age/rotation coverage** | Are static secrets overdue or forgotten? |
| **Workload trust breadth** | Do trust policies have overly broad repo/branch/namespace wildcards? |
| **Mover privilege creep** | How many old permissions remain after service role changes? |
| **Retired service active access** | Do stopped services still retain principals/roles/tokens? |
| **Revocation effective latency** | How long from revoke decision until the API actually denies access? |
| **Desired-vs-observed drift** | Are permissions granted outside IaC/IGA or resurrected? |
| **Service review completion vs remediation** | How many approved revocations remain unexecuted? |
| **Unknown/partial operations** | How many grants/revocations lack verification? |

Reviews should follow **risk tier and events**, rather than applying a single cadence to all services. Production admin, data export, KMS decrypt, or broad trust permissions demand tighter control and review than basic metrics publishing.

## 30. Threat model: common permission-assignment mistakes for services

| Scenario | Risk | Prevention |
| --- | --- | --- |
| **One shared API key across services** | No per-service attribution; hard to revoke selectively | Separate principals/credentials; short-lived where feasible |
| **Cloud admin instead of queue read** | One bug causes massive damage | Action/resource-minimal roles |
| **Wildcard trust subject** | Unexpected workloads assume production roles | Bind exact issuer/audience/subject/environment |
| **OIDC token wrong audience** | Credential for API A used on API B | Verify audience and token purpose |
| **Using ID token instead of access token** | Protocol semantics error; check bypass | Use the right token type and enforce contract |
| **Dev principal holds production role** | Test code alters real data | Separate principals and scopes by environment |
| **Client self-asserts tenant** | Cross-tenant data leak | Resource-side authorization and trusted context |
| **Overly broad impersonation rights** | Indirect privilege escalation | Limit target identities/roles and enforce SoD |
| **Secrets manager ReadAll** | Compromise of one service yields many credentials | Secret-ID scoping and dependency protection |
| **Role removed while federation trust remains** | Old workload still mints credentials via another path | Revoke roles and trust; inventory all paths |
| **Manual revoke, GitOps re-grants** | Residual access returns after remediation | Fix desired source then reconcile target |
| **Owner leaves without handoff** | Unowned service account with no reviews | Service registry/backup owners and alerts |
| **Trusting HTTP 200 blindly** | Target may retain direct grants or sessions | Readback/effective access tests |
| **Strong AuthN, API skips action checks** | Authenticated principal can do anything | PEP/PDP with default deny |
| **Audit logs contain access tokens** | Secrets harvested from logs | Redaction and log access control |
| **Grant retry after Leaver** | Re-assigns roles to a Retired service | Versioning/generation and idempotency |

### Transitive privileges

Suppose service A has `readSecret(A)`, and secret A contains credentials for service B, which holds `cloud-admin`. Service A's actual blast radius includes B's permissions. Likewise, permission to **attach roles to other workloads** lets a service launch jobs using stronger principals. Evaluate **privilege propagation paths**, not only principal A's direct permission table.

## 31. Service permission-assignment test matrix

Testing should use sandboxes and synthetic workloads/resources; never run destructive tests on production merely to prove a Deny.

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| SI-01 | Active service, valid scoped role, valid credential | Permits approved task |
| SI-02 | Service has no entitlement | Deny |
| SI-03 | Scoped to queue A only; tries queue B | Deny |
| SI-04 | Scoped to tenant VN; tries another tenant's resource | Deny |
| SI-05 | Token with valid signature but wrong audience | Deny |
| SI-06 | Expired token or untrusted issuer | Deny |
| SI-07 | OIDC federation subject from wrong branch/namespace | Denied cloud credential |
| SI-08 | Dev workload tries assuming prod role | Rejected |
| SI-09 | Client requests broader scope than granted | Authorization server/PEP does not exceed policy |
| SI-10 | Service principal has no owner | Block high-risk grants / triage owner |
| SI-11 | Owner hits Leaver while workload still runs | Transfer ownership; do not blindly delete workload |
| SI-12 | Service Retired | Revoke roles, trust, credentials, and verify denial |
| SI-13 | Mover changes mission | Remove old entitlements; no privilege creep |
| SI-14 | Role grant receives expanded permissions | Trigger impact review |
| SI-15 | Direct grant outside role catalog | Detected by reconciliation |
| SI-16 | Resource policy still Permits after removing principal role | Do not mark remediation verified |
| SI-17 | Kubernetes service account reads `ConfigMap` in right namespace | Permit per `RoleBinding` |
| SI-18 | Same SA tries reading out-of-scope Secrets | Deny |
| SI-19 | Worker granted admin impersonation | SoD/privilege review blocks or escalates |
| SI-20 | API key rotated; old key retried | Rejected per rotation policy |
| SI-21 | Old JWT retried after revocation | Blocked within SLA window per runtime policy |
| SI-22 | Cloud role session persists after assignment removal | Detect and address residual access |
| SI-23 | Connector times out after granting | Read back; do not duplicate principals/bindings |
| SI-24 | Stale grant event arrives after Retired | Version check blocks re-grant |
| SI-25 | Two controllers write competing policies | Concurrency control or evidenced reconciliation |
| SI-26 | Policy engine unavailable | Does not fail open on protected operations |
| SI-27 | Unauthorized person approves admin role for service | Rejected and audited |
| SI-28 | API calls on behalf of an unauthorized user | Confused deputy blocked |
| SI-29 | Credential shared across two environments | Detected and blocked per policy |
| SI-30 | Review decides `REVOKE` while target retains role | Remediation `PARTIAL`, not verified |
| SI-31 | Audit contains raw secret/token | Redaction/security check `FAIL` |
| SI-32 | SCIM Group removed while SaaS direct admin grant stays | Effective access reconciliation catches it |

### Three distinct PASS levels

1. **Policy test:** role design and allow/deny conditions are accurate.
2. **Provisioning test:** target receives exact bindings/roles without duplicates and handles errors cleanly.
3. **Runtime/JML test:** after grant/revoke/Mover/retire, the service actually gains or loses access matching desired state.

A unit test showing the PDP returns `Deny` does not prove the backend lacks a **bypass path**. When a test cannot run due to missing vendor APIs or environment constraints, mark **`SKIPPED`/`UNVERIFIED`**, never `PASS`.

## 32. End-to-end scenario: invoice-processing service changing data stores

An enterprise has `invoice-sync` running in Kubernetes, reading an invoice queue, processing metadata, and writing results to object storage. The app uses cloud workload federation, IAM/IGA, and a service registry; human operators log into consoles via IdP SSO, while the workload **never uses human SSO sessions** to call APIs.

### Phase A — Service Joiner

The Billing team registers `serviceId=svc-invoice-sync`, an owner, and a backup owner. Security classifies invoice resources as Confidential. Platform creates Kubernetes `ServiceAccount` `billing/invoice-sync` and configures trust to a cloud principal **only for workloads from the approved namespace/repo**.

The service requests:

```text
queue:consume  invoice-events-prod
object:put     billing-reports/processed/*
Not requested: iam:grant-admin, object:delete-all, secrets:read-all
```

The app/data owner confirms permissions and scope, and IAM checks SoD/privilege escalation. Roles and trust are applied via IaC, read back, and tested successfully for `consume`/`put` on exact resources, while returning **deny** on other queues/buckets.

### Phase B — Technical Mover

The project migrates from a legacy database connection to a managed DB. The service needs `database:insert` into a summary table and no longer needs to read `legacy-db-password`.

IAM computes:

```text
KEEP    queue:consume(invoice-events-prod)
KEEP    object:put(billing-reports/processed/*)
GRANT   database:insert(invoice_processed, tenant=VN)
REVOKE  secret:read(legacy-db-password)
```

An old `secret-reader` role still appears in cloud IAM due to a direct grant, even though IaC deleted the mapping. Reconciliation detects this and opens remediation for the application owner rather than marking completion merely because the merge request was approved.

### Phase C — Owner Leaver

The engineer who originally created the workload resigns. HRIS emits a **human Leaver** event, and the service registry transfers ownership to Billing Platform. IAM revokes the employee's accounts/permissions and checks ownership and service-related credentials; **it does not shut down the production queue consumer** simply because the creator left.

### Phase D — Service retirement

Months later, a new system replaces `invoice-sync`. The service registry confirms retirement. IAM stops trust so new credentials cannot be minted, removes cloud roles, Kubernetes `RoleBinding`s, and database grants, handles remaining live credentials/sessions, and reads back state. Safe tests attempt old actions and confirm **Deny** within verified scope. Components lacking runtime verification support record **observability limitations** with an owner and deadline.

### Phase E — Evidence and closure

Auditing links **`service ID → owner → request/approval → role/trust version → target bindings → observed access → revocation result`**. Status becomes `VERIFIED` only once all retirement-scoped permissions are handled and verified per policy. If old tokens stay valid until TTL, status reflects the **residual access window** until resolved.

**Lesson:** assigning permissions to services is an **owned, revocable lifecycle**, not a one-off setup of a broadly privileged "machine" account left untouched forever.

## 33. Common misconceptions

**1. "Services aren't human, so they don't need owners."** Precisely because they lack an HRIS manager, workloads need a service owner, backup owner, and lifecycle from the service registry.

**2. "A validly signed token can call any API."** Resource servers must check audience, scope/action, principal, and exact resource permissions.

**3. "A role named `reader` is harmless."** A reader across all secrets or customer data has a massive blast radius.

**4. "One client secret for all integrations is easier to manage."** Sharing credentials ruins accountability, selective revocation, and risk isolation.

**5. "Using workload federation means IAM roles aren't needed."** Federation proves the trust path; resource permissions still must be tightly bounded.

**6. "A Kubernetes ServiceAccount equals a cloud service account."** They are different entities; mapping requires explicit trust/role bindings.

**7. "SCIM syncing Users/Groups ensures all service principals have right permissions."** SCIM does not cover all M2M roles, trust policies, and credentials.

**8. "Removing a role in the IdP blocks all live tokens."** Sessions/tokens and runtime authorization must be handled per product.

**9. "Rotating an API key removes all permissions."** Credential rotation and entitlement revocation are two separate operations.

**10. "Owner Leaver means the service must Leaver."** The workload may still serve valid duties; transfer ownership and audit.

**11. "Just add new permissions when functionality changes."** Mover must remove obsolete permissions to prevent privilege creep.

**12. "CI/CD apply success proves permissions are safe."** Readback, effective access checks, and negative tests are still required.

**13. "An empty group is enough to conclude revocation."** Direct grants, resource policies, and live sessions may still permit access.

**14. "Internal service-to-service traffic needs no authorization."** Internal workloads must also carry identities and face PEPs at resources.

**15. "A timeout means the API did nothing."** The target may have applied the change; read back before retrying.

**16. "With IAM policies in place, database row-level checks aren't needed."** Resource/tenant-level authorization remains mandatory when permissions depend on data ownership.

## 34. Checklist for assigning permissions to services in IAM lifecycle

1. **Service registration:** Is there a stable `serviceId`, owner and backup owner, purpose, and environment?
2. **Identity mapping:** Are service account, cloud principal, OAuth client, Kubernetes SA, and target accounts clearly linked?
3. **Authentication:** Managed identity/federation/mTLS or suitable credential selected without hardcoded secrets?
4. **Token validation:** Are issuer, audience, subject, TTL, client, and scope validated per contract?
5. **Trust policy:** Are workload issuer, repo/branch/namespace/environment tightly bound without broad wildcards?
6. **Role catalog:** Do roles have approved permissions, owners, scopes, versions, and risk tiers?
7. **Least privilege:** Are actions/resources/tenants/prefixes/tables restricted to the task, avoiding `*` and admin?
8. **RBAC/ABAC/PBAC:** Are role hierarchies, resource policies, explicit denies, and conditions evaluated with accurate semantics?
9. **Privilege chaining:** Have impersonation, pass-role, secrets access, and permission-granting capabilities been reviewed?
10. **SoD:** Are requester, approver, pipeline, and IAM policy editor appropriately independent?
11. **Approval:** Are justification, role/resource owner, time window, ticket, and policy version captured?
12. **Separation:** Do dev/staging/prod have distinct principals, trust, and resource scopes preventing crossover?
13. **Kubernetes:** `Role`/`RoleBinding` in the right namespace, avoiding strong `ClusterRoleBinding`s unless necessary?
14. **Cloud/database/queue:** Permissions scoped to exact targets, row/tenant isolation, and API object-level authorization?
15. **Provisioning:** Are connectors/IaC idempotent, backed by an operation ledger and readback?
16. **Joiner:** Do accounts/bindings become active only after approval and when the service legitimately starts?
17. **Mover:** Computes `toKeep/toGrant/toRevoke`, revokes old rights, updates trust, and rechecks SoD?
18. **Owner change:** On human owner Leaver, hands off ownership and audits credentials without mistakenly deleting the workload?
19. **Service retirement:** Blocks new tokens, removes roles/resource policies, trust, sessions/credentials, and residual access?
20. **Rejoin:** Never restores historical roles from old identities/usernames without fresh review?
21. **Token/session:** Has a TTL/revocation strategy and measures effective revocation latency?
22. **Runtime PEP:** API validates principal, action, resource, tenant, and trusted state sources without failing open?
23. **Confused deputy:** Services acting for users check user/delegation scope as well, not just app permissions?
24. **Concurrency:** Event versioning, idempotency, post-timeout readback, and protection against stale grants after Retired?
25. **Reconciliation:** Detects direct grants, policy drift, and GitOps re-granting out-of-desired-state access?
26. **Evidence:** Clear requests/approvals, role versions, target IDs, readback, and verification?
27. **Privacy/secrets:** Audit excludes raw client secrets, tokens, private keys, cookies, and unnecessary sensitive data?
28. **Review:** Periodic owner recertification by risk and upon service function changes, especially admin/production?
29. **Monitoring:** Alerts on unowned, over-privileged, cross-tenant grants, residual access, and `PARTIAL` states?
30. **Testing:** Tests both in-scope `Permit` and out-of-scope `Deny`, plus Mover/Retire/credential revocation?

**Assigning permissions to a service combines a governed machine identity with the minimum permission set needed for its mission, within authorized scopes and lifetimes.** IAM systems must govern **service registration sources, approvals, RBAC/ABAC/PBAC, tokens/trust, provisioning, runtime authorization, and reconciliation**. When a workload changes functions or stops operating, obsolete permissions, credentials, federation trust, and sessions must be handled under a **Joiner–Mover–Leaver-equivalent lifecycle**, backed by readback and auditing. The ultimate goal is not "the service has an account so it runs," but rather **the service does only what is required and retains zero access paths once its mission ends**.
