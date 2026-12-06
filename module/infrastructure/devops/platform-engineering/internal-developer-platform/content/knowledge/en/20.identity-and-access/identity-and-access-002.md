# Mapping Users, Groups, and Roles to Platform Resources

> **Chapter:** Identity and Access  
> **Module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM  
> **Context:** Building an Internal Developer Platform (IDP) as an internal product so developers use the service catalog, templates, self-service APIs, and paved roads to create services, provision infrastructure, deploy, and operate. The platform team is responsible for authorization mechanisms, resource protection, and measuring developer experience.

## 1. From successful login to exact permissions on each resource

A developer has just signed in to the developer portal using their enterprise account. They see the `invoice-api` service in the service catalog and want to create a database for staging. A teammate wants to view deployment logs. A platform engineer wants to modify a shared template. A reviewer wants to approve a change that deletes production data.

Everyone has authenticated through SSO, yet **their required permissions are completely different**. Appearing in the `engineering` group does not mean someone may provision infrastructure across every cloud account. Being a service owner does not automatically permit reading raw Terraform state, fetching secrets, or deleting a database holding live data.

The challenge of this lesson is designing a verifiable mapping mechanism:

**Authenticated identity → group/organization → ownership relationship → granted role → resource scope → per-action decision.**

If the mapping is too coarse (for instance, “the developers group gets cloud admin”), the platform risks privilege escalation. If the mapping is overly complex, every self-service action reverts to manual tickets and developer experience fails.

### Learning objectives

After this lesson, learners will be able to:

1. Distinguish user principals, directory groups, catalog teams, roles, permissions, role bindings, and resource scopes.
2. Design RBAC combined with ABAC and ownership relationships across services, environments, capabilities, operations, and resources.
3. Build an authorization decision path with trusted data sources, handling scope inheritance, denials, approvals, and exceptions.
4. Map user permissions to platform APIs without handing out direct cloud admin credentials.
5. Maintain mappings as users join, switch teams, or leave, and as services change owners or environments are retired.
6. Govern access reviews, temporary privileges, separation of duties, auditing, and stale memberships.
7. Write contract/policy tests for user–group–role–resource permissions and provide clear denial explanations.

## 2. Six core objects of the authorization model

The terms “user,” “team,” “group,” and “role” are often used interchangeably. An IDP needs clear concepts and sources of truth.

| Object | Meaning | Illustrative example | Source of truth |
|---|---|---|---|
| **Principal** | Authenticated subject able to submit requests | `user://company/u-73` | Identity mapping from organizational IdP |
| **Directory group** | Membership set in the organization's identity system | `group://directory/team-billing-dev` | Authoritative IdP/directory/SCIM |
| **Platform team** | Group owning products, services, or platform capabilities | `team://billing` | Verified team registry/catalog |
| **Role** | Meaningful bundle of product permissions | `service-maintainer` | Platform authorization policy |
| **Role binding** | Assignment of a role to a principal/group at a scope | User u-73 is maintainer of invoice-api/staging | Controlled authorization store |
| **Resource** | Target object to which permissions apply | `service://billing/invoice-api`, `storage://...` | Trusted catalog and resource inventory |

A **permission** is an allowed action, such as `service.read`, `environment.update`, `resource.provision`, `deployment.rollback`, `secret.reference.read`, or `resource.delete`. A **role** groups several permissions; a **role binding** specifies *at which scope* the role applies.

For example, `service-maintainer` on service A does not necessarily grant permissions on service B. `environment-operator` in staging does not automatically become a production operator, even for the same person.

### A directory group is not a catalog team

An organization might have a directory group `grp-billing-eng` with 30 people. The service catalog has a team `billing` owning three services. The relationship between them must be declared and verified. Belonging to a directory group does not automatically make someone the owner of every service unless team ownership and policy specify it.

A team may comprise multiple groups—developers, on-call SREs, reviewers—each holding different permissions. Conversely, a special group like `platform-oncall` may be granted time-bound permissions across multiple services according to an on-call schedule. Do not equate membership with a single global role.

### A role is a “permission bundle,” not an identity

Principal `user://company/u-73` persists across role changes. Role `resource-approver` is a job-function privilege that can be granted or revoked. If someone stops serving as a reviewer, the audit trail must still show they approved prior operations, while the current role should no longer be active.

## 3. Platform resources and authorization scopes

An IDP's paved road spans different objects carrying varying levels of risk:

~~~mermaid
flowchart TB
    ORG["Organization / tenant"] --> TEAM["Team: billing"]
    TEAM --> SERVICE["Service: invoice-api"]
    SERVICE --> DEV["Environment: dev"]
    SERVICE --> STG["Environment: staging"]
    SERVICE --> PROD["Environment: production"]
    STG --> RES1["Resource: object storage"]
    PROD --> RES2["Resource: managed database"]
    PROD --> DEPLOY["Deployment"]
    SERVICE --> REPO["Repository / template reference"]
    OP["Platform operation"] -->|targets| RES2
    OWNER["Resource owner"] -->|governs| RES2
~~~

This is an **illustrative relationship structure**, not an automatic inheritance tree. A service belonging to a team does not prove all permissions on child environments are inherited, especially for production data or shared resources.

### Typical scopes

| Scope | Example | When used |
|---|---|---|
| Organization/tenant | `org://company-a` | Basic catalog viewing, organization-wide policies |
| Platform domain | `domain://shared-network` | Operators managing shared gateways/templates |
| Team | `team://billing` | Managing service lists or team quotas |
| Service | `service://billing/invoice-api` | Viewing, editing metadata, deploying applications |
| Environment | `environment://billing/invoice-api/staging` | Provisioning, scaling, rolling back within an environment |
| Resource | `database://billing/invoice-api/prod/orders` | Reading status, requesting backups, deleting per policy |
| Capability | `capability://managed-database/production` | Who can request specialized resource types |
| Operation | `operation://op-2981` | Who can view a plan, approve, or cancel a task |

**Scope and resource ownership are not the same thing.** Holding `resource.provision` on staging service A does not imply `iam.admin` in the cloud account. A shared resource owned by the platform team may be consumed by service A without team A having permission to delete that resource.

### Restricting permission inheritance

Some systems allow role bindings at team scope to inherit down to services. This is valid **only if policy explicitly defines which permissions are inherited**. For example:

- `catalog.read` may inherit from the organization for internally public entries.
- `environment.provision.dev` may inherit from the team to dev environments if ownership is verified.
- `resource.delete.production-data` might **not inherit** and require approval plus a dedicated entitlement.
- `secret.value.read` is typically a privileged action requiring explicit scope, not granted automatically by maintainer status.

Never implement inheritance by URI prefix string matching; someone scoped to `billing` must not accidentally gain access to `billing-legacy` due to similar names.

## 4. Combining RBAC, ABAC, and ReBAC instead of picking one extreme

### RBAC: easy to explain, prone to role explosion

**Role-Based Access Control (RBAC)** defines roles with permissions. Its strength is clarity—users understand “service viewer,” “maintainer,” and “reviewer”—making it easy to audit and reuse.

Its drawback: if distinct roles are needed for every team, environment, cloud provider, and resource type, the number of roles can grow uncontrollably. A global `admin` role also easily becomes a risky shortcut.

### ABAC: based on attributes and context

**Attribute-Based Access Control (ABAC)** evaluates verified attributes of the principal, resource, action, and environment:

- Principal: active status, team membership, employment type, MFA/step-up freshness.
- Resource: owner team, environment, data classification, capability, region, lifecycle status.
- Action: read, provision, update, approve, delete, restore.
- Context: change window, emergency reason, quota, policy version, source device/session if needed.

ABAC avoids proliferating narrow roles, but risks becoming hard to verify if attribute provenance and evaluation order are unclear.

### ReBAC: decisions based on graph relationships

**Relationship-Based Access Control (ReBAC)** evaluates verified graph edges such as:

- User is a member of team.
- Team owns service.
- Service has environment.
- Workload consumes shared database.
- Principal delegated review for an operation with explicit scope and expiration.

ReBAC fits a service catalog well, yet **a catalog holding metadata is not automatically a trustworthy authorization database**. Ownership or delegation edges affecting permissions must be created and updated through controlled workflows.

### Combined model

A decision rule can be expressed as:

> Allow the user to update staging compute if the user is active, holds the `environment-maintainer` role on the corresponding service/environment, the user's team actually owns the service, the profile fits within quota, and the change violates no policies; if it impacts sensitive data or is destructive, transition to `ApprovalRequired`.

This combines **RBAC (role)** + **ReBAC (owner)** + **ABAC (environment, data class, quota, risk)**. These layers solve different problems; there is no need to pick one and discard the rest.

## 5. Designing the role catalog around job functions, not cloud APIs

Roles should describe the tasks of IDP users. The following is an **illustrative role catalog**:

| Product role | Typical permissions | Appropriate scope | Excluded by default |
|---|---|---|---|
| `catalog-viewer` | Read permitted metadata/services | Org/team | Secrets, raw provider config |
| `service-developer` | Create services from templates, view environments | Team/service | Prod delete, cloud admin |
| `environment-maintainer` | Preview, update/scale/rollback app config | Service/environment | Arbitrary IAM policies |
| `infrastructure-requester` | Request resources from approved capabilities | Service/environment | Apply outside policy/quota |
| `production-deployer` | Submit deploys via approved pipelines | Prod service | Self-approving policy exceptions |
| `resource-owner` | Manage owned resource lifecycle per policy | Resource/service | Overriding retention/legal hold |
| `change-approver` | Approve plans within assigned scope | Capability/env/operation | Self-executing or self-granting admin |
| `platform-operator` | Operate provisioners, handle incidents with audit | Platform domain | All business data |
| `security-auditor` | View scoped audit/policy evidence | Org/tenant | Making cloud changes |
| `emergency-operator` | Temporary elevated privileges for an incident | Resource/environment + TTL | Permanent admin privileges |

**The list above is not an industry standard.** The platform team should adapt roles to its responsibility model and actual capabilities. A single permission may appear in multiple roles, but must retain **consistent naming and semantics** across the portal, API, CLI, and policy tests.

### Avoiding role explosion

Instead of creating `billing-staging-database-editor`, `billing-prod-database-editor`, and `payments-staging-database-editor`, use:

- A generic `resource-editor` role.
- Bindings at the service/environment/resource scope.
- ABAC conditions on data classification, provider, lifecycle, and approvals.
- Specialized entitlements only when justified and genuinely rare.

A role with few permissions bound at an overly broad scope remains dangerous. **Effective access = role permissions × scope × conditions × relationships.**

## 6. Role bindings as contracts with subject, scope, and lifecycle

Illustrative internal model, **not a standard format of Kubernetes or any specific IAM product**:

~~~yaml
apiVersion: platform.example.org/v1
kind: PlatformRoleBinding
metadata:
  bindingRef: binding://billing/invoice-api/staging-maintainers
spec:
  subject:
    type: group
    ref: group://directory/billing-developers
    issuerRef: directory://company
  roleRef: role://platform/environment-maintainer/v2
  scope:
    resourceRef: environment://billing/invoice-api/staging
  conditions:
    subjectMustBeActive: true
    requireVerifiedServiceOwnership: true
    maxDataClassification: internal
  lifecycle:
    source: team-onboarding-policy
    validUntil: null
status:
  phase: Active
  lastVerifiedAt: "2026-12-01T08:00:00Z"
~~~

This model embodies several deliberate choices:

1. **Subject** uses a stable group ID with an issuer, not merely a display name.
2. **RoleRef** carries a controlled version/source rather than accepting arbitrary raw IAM policies.
3. **Scope** points to a stable environment `resourceRef` resolved through a trusted registry.
4. **Conditions** constrain data sensitivity and user status, avoiding blanket access across all resources solely from membership.
5. **Lifecycle** documents where the privilege originated and when it must be re-evaluated.
6. **Status** captures verification evidence; storing a record does not prove downstream policies have been enforced.

### Individual vs. group bindings

Group bindings streamline onboarding, though effective access depends on directory membership. Direct user bindings can be used for narrow exceptions—such as an independent reviewer for an operation—but widespread use easily leaves orphaned permissions when someone switches teams.

**The default policy should favor job-function groups/roles and scoped bindings**, combined with time-bound direct entitlements only when genuinely needed.

### Deny and approve are not permissions

Having `resource.delete` in a role does not mean deletion will always be Allowed. A resource under retention or legal hold may be Denied regardless of role. A production network change plan may return `ApprovalRequired` even when the requester is permitted to submit requests.

## 7. Decision flow: from authenticated principal to policy gate

An authorization decision requires consulting multiple data sources; it must never be reduced to `if (email.endsWith("@company")) allow`.

~~~mermaid
sequenceDiagram
    participant User as Developer/CLI
    participant API as Platform API
    participant ID as Identity Registry
    participant DIR as Group/Team Authority
    participant INV as Catalog/Resource Inventory
    participant PDP as Policy Decision Point
    participant OPS as Operation Engine
    User->>API: Action + target resourceRef
    API->>API: Verify session/token issuer, audience, expiry
    API->>ID: Resolve stable principalRef + active status
    ID-->>API: PrincipalRef + provenance
    API->>DIR: Resolve fresh verified memberships
    DIR-->>API: Groups/teams, version, freshness
    API->>INV: Resolve resource owner, env, data class
    INV-->>API: Verified resource attributes
    API->>PDP: Principal + action + resource + context
    PDP-->>API: Allow / Deny / ApprovalRequired + reason
    API->>OPS: Create operation only if request authorized
    OPS-->>API: OperationRef / status
    API-->>User: Result + permitted explanation
~~~

These components may reside in one service or separate systems; the diagram depicts **logical responsibilities and trust boundaries**, not a mandate for one microservice per box.

### Recommended steps

1. **Authentication:** the API accepts only principals authenticated by a trusted organizational IdP/token source for the right audience.
2. **Identity mapping:** map issuer+subject or equivalent identity to a stable internal principal and verify active status.
3. **Membership:** retrieve verified groups/teams fresh enough for the action.
4. **Resource resolution:** resolve the exact resource from the authoritative IDP inventory/catalog; verify tenant, owner, and scope.
5. **Role bindings:** enumerate matching bindings and policy-permitted inheritance scopes.
6. **Policy evaluation:** evaluate environment, data class, quota, approvals, legal holds, and mandatory denials.
7. **Decision:** return a specific decision along with reason code, policy version, and evidence freshness.
8. **Enforcement:** the server blocks Denied actions and executes only approved operations meeting all conditions.
9. **Audit:** record principal, target, decision, policy version, and execution identity (without recording secrets).
10. **Revalidation:** high-risk actions are rechecked prior to apply when context may have shifted.

**Never let the frontend make the final decision.** Hiding a Delete button in the portal only improves UX; the API and runner must still enforce permissions when requests are sent directly.

## 8. Policy Decision Point and Policy Enforcement Point

It helps to distinguish:

- **PDP (Policy Decision Point):** the component evaluating policies and returning Allow/Deny/ApprovalRequired plus contextual reasons.
- **PEP (Policy Enforcement Point):** the enforcement gate, typically at the platform API, gateway, operation orchestrator, or runner.
- **PIP (Policy Information Point):** sources of required attributes such as the directory, service catalog ownership, resource inventory, and quota.
- **PAP (Policy Administration Point):** where policies and role definitions are managed, reviewed, and versioned.

If the PDP returns Deny yet a runner still accepts a raw `terraform apply` through a path bypassing the PEP, the system has an **authorization bypass**. All write paths—including CLI, GitOps, internal APIs, and emergency tools—must be protected.

### Decision pseudocode

~~~text
authorize(principal, action, target, requestContext):
    assert verifyIdentity(principal)
    if not principal.active:
        return DENY("PRINCIPAL_INACTIVE")

    resource = inventory.getVerified(target)
    if resource is missing or resource.tenant != principal.allowedTenant:
        return DENY("RESOURCE_NOT_ACCESSIBLE")

    memberships = directory.getVerifiedMemberships(principal)
    if memberships.isStaleFor(action):
        return DENY("IDENTITY_ATTRIBUTES_STALE")

    bindings = authorizationStore.findEffectiveBindings(
        principal, memberships, resource
    )

    allowedByRole = bindings.any(
        binding -> binding.role.grants(action)
                   and binding.scopeMatches(resource)
                   and binding.conditionsSatisfied(requestContext)
    )
    if not allowedByRole:
        return DENY("ROLE_OR_SCOPE_MISSING")

    guardrails = policy.evaluateMandatoryRules(
        principal, action, resource, requestContext
    )
    if guardrails.deny:
        return DENY(guardrails.reason)

    if guardrails.approvalRequired:
        return APPROVAL_REQUIRED(guardrails.approvalPolicy)

    return ALLOW("AUTHORIZED")
~~~

This pseudocode is educational; a real implementation must define **deny/allow precedence, missing data handling, exceptions, caching, scope resolution, and concurrency**. Client-facing error codes must not reveal the existence of resources the requester is not even permitted to know about.

### Deny-overrides for mandatory guardrails

A practical principle: role-derived permissions cannot override guardrails such as legal holds, data residency, access boundaries, or rules prohibiting production database deletion. That does not mean every policy must use the exact same combining algorithm; **priority, conflict resolution, and audit** must be explicitly defined.

## 9. Environment-based authorization: dev, staging, and production

The same service can exist across multiple environments with different requirements and risk profiles.

| Action | Dev | Staging | Production |
|---|---|---|---|
| View environment metadata | Per team/catalog | Per team/catalog | Per corresponding permissions |
| Create standard compute profile | Can auto-apply | Per quota/policy | May require approval |
| Change image/rollback | Developer role permitted | Maintainer permitted | Release/deploy role, change policy |
| Create managed database | Per capability quota | Per team policy | Approval and data policy |
| Change network exposure | Guardrail | Stricter guardrail | Security/owner review |
| Read secrets | Not by default | Not by default | Specialized permission, audited |
| Delete data-bearing object storage | Preflight/retention | Preflight/retention | Data owner approval + retention |
| Force-unlock IaC state | Operator with runbook | Operator with runbook | Privileged operator, incident control |

This table is a **sample policy**, not universal law. The core point is that a `maintainer` role does not automatically confer unlimited rights across all environments.

### Never use “prod” in a name as proof

A string like `invoice-api-prod` is not a trustworthy source of environment classification. Resources need an `environmentRef` and inventory metadata created and versioned by the IDP—never rely on client-supplied names or editable tags.

### Actions apply via product logic

If a user is permitted to create a staging database through the IDP, the backend can use an IaC runner credential scoped to the right cloud account/namespace. The user **does not thereby receive direct** IAM roles allowing create/delete across all databases in the account. This is a critical protective boundary between **product authorization** and **cloud execution authority**.

## 10. Service ownership and teams: a governed relationship

An IDP often has a service catalog stating `owner: team-billing`. If that field sits in a repository YAML file that any contributor can edit, using it as the sole source to grant admin permissions creates a vulnerability.

### Safe owner-change workflow

1. An ownership transfer request is submitted by an authorized user on the service.
2. Verify the source team, target team, and requester permissions.
3. The target team or authorized delegate accepts responsibility.
4. Update the owner relationship in the registry/catalog through an audited workflow.
5. Re-evaluate role bindings and rights across the service, environments, and resources.
6. Clean up user permissions, automation pipelines, and access bindings that are no longer appropriate.
7. Update cost center, runbooks, on-call schedules, and approval routing.
8. Record transfer history for investigations.
9. Verify the old team's rights are revoked per policy and the new team's rights match the right scope.
10. Reconcile resources subject to retention and other consumers.

**Changing owners does not automatically move cloud accounts, regions, or data.** If migration is required, that is a separate operation with its own plan and policy.

### Ownership is not the same as consumer

Team A may manage a shared database; team B's service holds an access grant to read one schema. Team B is a **consumer**, not the database owner. Do not infer they may back up, restore, or delete the database simply because they use it.

### One user, multiple relationships

A single person can be a developer in billing, an independent reviewer in security, and on-call for the platform during a rotation shift. Effective permissions are the set of **scoped, conditional** role bindings; never take the “highest role” and apply it across all resources.

## 11. From user/group roles to cloud IAM and runtime identities

A pivotal question: **“If a developer holds a provisioner role in the IDP, who actually calls the cloud API?”**

On a paved road, individual developers typically do not receive cloud admin credentials. Instead:

1. The developer authenticates via SSO and maps to a principal.
2. The platform API checks roles/scopes and capability eligibility.
3. The operation engine builds a plan, checks quota/policy, and requests approval if needed.
4. An **IaC runner identity** receives backend permissions strictly for that operation.
5. The resource is created and tagged with a stable `resourceRef`, owner, and environment.
6. A separate **runtime workload identity** is bound to the resource according to a permission profile.
7. Inventory and catalog update status after verification.

~~~mermaid
flowchart TB
    USER["Human user principal"] -->|request + authorization| API["Platform API"]
    API --> POLICY["RBAC + ABAC + resource ownership"]
    POLICY --> OP["Approved operation"]
    OP --> RUNNER["Scoped IaC runner identity"]
    RUNNER --> CLOUD["Cloud resource / Kubernetes"]
    SERVICE["Service workload"] --> WID["Runtime workload principal"]
    WID --> BINDING["Resource access binding"]
    BINDING --> CLOUD
    OP --> AUDIT["Requester / approver / executor audit"]
~~~

**Three distinct types of permission**:

- **Human request permission:** the user is permitted to *request* operations on a resource through the IDP.
- **Automation execution permission:** the runner holds technical rights to execute an approved operation.
- **Runtime access permission:** the workload is permitted to read/write the resource while running.

Merging all three into one IAM role can inadvertently allow developers to read application data or allow applications to manage networks and accounts.

### Do not map every platform role 1:1 to a cloud role

A `service-maintainer` role may span actions across multiple cloud providers, whereas each provider's cloud IAM differs. Mapping should happen inside adapters/the control plane while maintaining least privilege. Some platform-level permissions—such as approving a plan or viewing the service catalog—have no direct cloud equivalent.

Never use cloud admin rights as a “catch-all role” because a provider lacks an equivalent primitive. When fine-grained permissions are unsupported on the backend, the platform must narrow capabilities or enforce controlled workflows.

## 12. Approvals, separation of duties, and temporary privileges

Holding a `resource-editor` role is insufficient for changes affecting sensitive data or security. An independent **approval policy** layer is required.

### Scenarios to consider

| Scenario | Who can submit request? | Who approves? | Additional safeguards |
|---|---|---|---|
| Scale staging within quota | Appropriate maintainer | Can auto-allow | SLO and quota |
| Open public ingress | Authorized requester role | Network/security reviewer per policy | Exposure analysis |
| Change production DB tier | Service/data owner per policy | Independent approver if needed | Backup, downtime, preview |
| Delete data-bearing storage | Resource owner per policy | Data owner + retention workflow | Legal hold and restore evidence |
| Force-unlock state | Platform operator | Incident/break-glass authority | Verify prior writer has stopped |
| Change service owner | Current owner/delegated unit | New owner acceptance | Old/new role reconciliation |
| Grant emergency role | Valid operator | Incident manager/security per policy | TTL, alerts, post-incident review |

**Separation of duties (SoD)** may prohibit the requester from self-approving a sensitive destructive change. Not every system needs two-person approval for every action; evaluate risk, resource type, and organizational rules.

### Temporary privileges and Just-in-Time elevation

Instead of granting permanently elevated rights to an account, use **time-bounded entitlements**:

~~~yaml
apiVersion: platform.example.org/v1
kind: TemporaryRoleGrant
metadata:
  grantId: grant-incident-184
spec:
  principalRef: user://company/u-73
  roleRef: role://platform/emergency-operator
  scopeRef: environment://billing/invoice-api/production
  reason: INC-2026-014
  approvedBy: user://company/u-41
  validFrom: "2026-12-01T10:00:00Z"
  validUntil: "2026-12-01T11:00:00Z"
  constraints:
    allowedActions: [operation.inspect, operation.recover]
status:
  phase: Active
~~~

Note: this is a **hypothetical contract example**; the `approvedBy` field must never be editable by the requester to forge approval. It must be populated by a verified approval workflow with audit logging and anti-self-approval checks.

Upon expiration, the PDP/PEP must deny new actions and revoke remaining upstream/downstream privileges per supported mechanisms. **A TTL on a record does not automatically revoke already-issued IAM tokens** unless the backend rechecks permissions or enforces matching expiration.

## 13. Fresh group membership matters more than group names

Identity sources change as users join, switch teams, or leave the company. If the IDP caches group membership for too long, someone who left a team could still modify old resources.

### Two mapping patterns

**Group claims in tokens:** captures membership at token issuance time; convenient for fast checks, but can go stale. Some IdPs cap the number of groups in a token or emit overage indicators; never assume all groups are present.

**Directory/SCIM synchronized membership:** syncs user–group lists from the organizational source; can approach real-time updates, yet still has latency, dropped events, or conflicts. Requires freshness tracking, versioning, and resyncs.

### Choosing freshness policies by risk

| Action | Acceptable data source | When data is missing |
|---|---|---|
| Read low-sensitivity catalog | Session + permitted cached read rights | Respond within scope, indicate limitations |
| View staging preview | Membership cache with clear TTL/provenance | Do not widen permissions; attempt revalidation |
| Apply production change | Sufficiently fresh membership/roles + valid approval | Block / `ReviewRequired` until verified |
| Delete data-bearing database | Verified entitlement + owner/retention/approval | Fail safe; do not destroy |
| View/read secrets | Matching entitlement and session freshness | Do not disclose secrets |
| Emergency recovery | Time-bound JIT grant with dedicated audit | Do not bypass via self-declared group names |

Specific time thresholds are **product and security decisions**, with no single TTL fitting all organizations. Design for eventual consistency and resilience during temporary directory outages.

### Joiner, mover, leaver

- **Joiner:** active user mapped via stable identity receives minimal roles from attested groups/teams.
- **Mover:** old memberships removed, team-based role bindings invalidated; service owners/approvers re-evaluated.
- **Leaver:** account disabled; new operations blocked, pending sessions/approvals handled, grants revoked, and automation ownership transferred as needed.

**Successful SSO login does not prove current membership or permissions.** The platform API must perform contextual authorization at use time, especially prior to apply.

## 14. Mapping roles and permissions to the service catalog, templates, and paved roads

The service catalog helps developers discover services and owners, yet **the catalog editor mechanism** is not an authorization engine for provisioning operations. Define where roles are checked at each touchpoint.

### Reading, creating, and administering are three different actions

A user may view the `web-api` template without being allowed to create a new service in another team's namespace. They may create a service repository inside their own team without being allowed to assign ownership to the platform team or alter approval policies.

| Touchpoint | Permission to check | Additional data sources |
|---|---|---|
| View catalog entry | `catalog.entity.read` | Visibility, team/tenant, data classification |
| Create service from template | `service.create`, `template.instantiate` | Namespace/team owner, template maturity |
| Edit service metadata | `service.metadata.update` | Verified owner, field ownership |
| Assign new owner | `service.ownership.transfer` | Current/new owner, acceptance workflow |
| Open self-service environment | `environment.create` | ServiceRef, quota, capability, and environment |
| Request storage/network | `resource.request` | Capability policy, data class, region |
| Run deployment pipeline | `deployment.request` or equivalent role | Repository/ref, environment, release policy |
| View logs or plans | `operation.read` / `plan.preview.read` | Operation target and sensitive data |
| Approve plan | `operation.approve` | Approval scope, separation of duties |
| Delete database | `resource.delete.request` | Resource owner, retention, risk, data owner |

Some views should **filter by permission** so users are not overwhelmed by irrelevant resources. However, hiding buttons or entries never replaces API-level authorization.

### Templates must not self-grant permissions

When instantiating a service from a template, a manifest file might contain `owner: team://billing`. The platform must verify the requester is authorized to create services for that team—never accept a user-edited form or commit value to claim permissions in another group's namespace.

Similarly, a template may declare **required roles** for deployment, yet must never directly mint IAM administrator credentials. If the template needs a workload identity, the request goes through the identity controller and binding policy.

### Permissions to modify shared templates

Users may execute an approved template version without having rights to edit template code shared across hundreds of teams. Permissions such as `template.publish` and `template.approve` require dedicated scope, review, versioning, and pipeline integrity.

## 15. Resource-specific permissions and shared resources

A service may own its own storage while also accessing a shared database owned by the data team. These two relationships mean very different things:

- **Owner** is responsible for resource lifecycle, cost, policy, and support.
- **Consumer** holds permission to use a granted capability or permission profile.
- **Approver** is authorized to decide on an operation type within scope.
- **Operator** executes, observes, or recovers resources per assigned duty.

Example:

~~~mermaid
flowchart LR
    DBTEAM["Team: data-platform"] -->|owns| DB["Shared database"]
    BILLING["Team: billing"] -->|owns| APP["invoice-api"]
    APP -->|consumes| DB
    USER["Billing developer"] -->|member-of| BILLING
    ROLE["Role: service-maintainer"] -->|bound to| APP
    USER --> ROLE
    BIND["Runtime access binding"] -->|authorizes read| DB
    APP --> BIND
~~~

**The `service-maintainer` role on `invoice-api` does not automatically confer `resource.delete` on the shared database.** Developers can request an access binding approved by the data owner, but must not treat the database as their own.

### Operations to distinguish

| Operation | Source service permission | Target shared resource permission |
|---|---|---|
| Request read-only connection | `service.dependency.request` | Target policy/owner permits the binding |
| View `connectionRef` | `service.connection.read` | Return permitted reference; never emit raw secret |
| Increase shared DB quota | Proposal permission or ticket | Shared resource operator/owner approval |
| Revoke own service binding | `service.dependency.remove` | Verify scope and binding lifecycle |
| Delete shared DB | Never inferred from consumer role | Resource owner + data policy + approval |
| Transfer DB owner | Transfer permission per policy | Source/target owners and audit |

For a resource serving multiple consumers, deleting one consumer should primarily revoke **that consumer's binding**, not delete the entire resource. Final decisions depend on the dependency graph, retention, and owner policy.

### Avoiding confused deputy

If a platform runner holds broad cloud permissions and lets users supply arbitrary resource IDs, an attacker could ask a controller to grant access to another team's resource. **Before the runner uses privileged credentials**, the PEP must verify the source principal, target resource owner, action, permission profile, and tenant/environment.

This is why platform-level permissions typically mean “permitted to request capability X via policy,” rather than “holds cloud admin APIs.”

## 16. Multi-tenancy, colliding group names, and organizational boundaries

If the platform serves multiple business units, partners, or subsidiaries, tenants may have identically named groups. The `developers` group in tenant A must never be confused with `developers` in tenant B.

### Identity namespacing principles

- Users from OIDC/SAML map by **issuer/tenant + stable subject**, not email alone.
- Directory groups are identified by **stable group ID + source/tenant**, not display name alone.
- Role binding scopes carry `resourceRef` values with explicit namespaces/tenants.
- A principal must never arbitrarily swap `tenantId` in a request to access another tenant.
- Shared platform operator roles require domain/tenant allowlists, TTLs, and appropriate approvals.
- Cloud account/cluster resources must also carry tenant scope in inventory rather than inferring it from names.

A common mistake is writing lookups like `groups.findByName("platform-admins")` without distinguishing the source. If an external tenant creates a group with the same name, the system may inadvertently grant excessive privileges.

### Proper denial contracts

Not every resource's existence should be disclosed. For a resource belonging to another tenant, the API can return a non-disclosing code such as `RESOURCE_NOT_ACCESSIBLE`. Ensure UX remains helpful for resources the requester is allowed to know about and request access to.

**Never expose lists of all teams, resource IDs, or policy bindings through a shared admin endpoint accessible to everyone** just to make frontend rendering easier.

## 17. Designing APIs that explain authorization decisions

When a request is denied, a generic “Forbidden” message does not help developers self-remediate. Yet overly detailed reasons can leak information about resources they are not allowed to see. Balance **explainability with information minimization**.

### Illustrative response pattern

~~~http
POST /v1/services/invoice-api/environments/production/resources
Authorization: Bearer <access-token-for-platform-api>
Content-Type: application/json

{
  "capability": "managed-database",
  "profile": "production-standard"
}
~~~

~~~json
{
  "code": "APPROVAL_REQUIRED",
  "decisionId": "authz-dec-491",
  "requestId": "req-2026-114",
  "resourceRef": "service://billing/invoice-api",
  "action": "resource.request",
  "scope": "production",
  "reason": "Production database requests require data-owner approval",
  "nextAction": "request-approval",
  "policyRef": "policy://platform/production-database/v3"
}
~~~

This is a **hypothetical API**, not an existing endpoint. The token in the example is a placeholder; real APIs must verify issuer, signature, audience, token type, and expiry before evaluating permissions.

### Distinguishing status and decision codes

| Outcome | Scenario | Suggested response |
|---|---|---|
| **Unauthenticated** | No valid session/token | HTTP 401 and login guidance; do not disclose identity |
| **Unauthorized for action** | Logged in, missing role/scope | HTTP 403 with reason tailored to viewing rights |
| **Approval required** | Permitted to request, missing approval | Workflow/operation status and approval request path |
| **Resource not accessible** | Not permitted to know target exists | 403/404 per disclosure policy; do not list owner |
| **Identity data stale** | Unable to verify critical memberships | Temporarily block risky action and guide refresh/support |
| **Policy conflict** | Role grants access, but retention/guardrail forbids it | Deny and state safe preconditions |
| **Rate/quota exceeded** | Valid request exceeds quota | Do not equate with login failure |

Exact HTTP status codes depend on the API contract; **most important is separating authentication, authorization, approval, and policy validation**, enabling accurate support and metrics.

### API consistency with UI and CLI

Portal, CLI, and GitOps should understand the same decision codes. If the portal says “approval required” while the CLI returns an opaque “permission denied,” developers will look for ways to bypass via the cloud console.

## 18. Caching, change events, and permission consistency

A PDP may need to read user status, group memberships, role bindings, service ownership, and policy versions. Querying every source on every request adds latency; caching indefinitely delays permission revocation.

### Different data types have different properties

| Data | When must it be fresh? | Mechanisms to consider |
|---|---|---|
| User active/disabled | Especially critical for privileged actions | Deprovisioning events + risk-based verification |
| Group membership | When teams/roles change or actions are sensitive | SCIM sync, short TTL, direct lookup when needed |
| Role bindings | On grants/revocations and high-risk scopes | Versioned store + invalidation events |
| Service ownership | When ownership transfers or service lifecycle changes | Registry revisions and catalog reconciliation |
| Resource attributes | Before apply/delete when data class/state changes | Inventory snapshots + observed state |
| Policy definitions | During policy rollouts or rollbacks | Policy version/digest in decisions |
| Approval state | Immediately before approved execution | Revalidate plan digest and approver status |

### Stale privilege scenario

1. User `u-73` belongs to the billing group.
2. They transfer to the analytics team; the directory removes the membership.
3. Their portal session remains active; the role claim in an old access token has not yet expired.
4. The user submits a request to delete a billing resource.
5. If the API trusts the stale token without checking current entitlements, old privileges can be abused.

To prevent this, high-risk actions must verify sufficiently fresh user status and membership/role data. If policy relies on issued tokens, enforce short TTLs, revocation/introspection, or an authorization source capable of rejecting revoked privileges.

**Changing membership in the directory does not necessarily revoke every issued token or cloud credential immediately.** Publish propagation delays and enforce final revocation checks at the PEP/runner.

### Time-of-check/time-of-use (TOCTOU)

A user held rights when creating a plan, yet lost their role before apply. A service changed owners while awaiting approval. Bind authorization decisions to the request/plan/state context and **revalidate right before execution**.

A cached decision must never be reused indefinitely just because the request ID stays the same. For destructive operations, related permissions and data can change while the operation waits.

## 19. Access request flows and self-service access requests

A good IDP does not force developers to know internal group names to request access. They should see the **action they need**, **scope**, **why access is needed**, **who can approve**, and **duration**.

### Access request contract

~~~yaml
apiVersion: platform.example.org/v1
kind: AccessRequest
metadata:
  requestId: access-req-1042
spec:
  requesterRef: user://company/u-73
  requestedRoleRef: role://platform/environment-maintainer/v2
  targetScopeRef: environment://billing/invoice-api/staging
  reason: Support deployment incident troubleshooting
  requestedDuration: PT4H
status:
  phase: AwaitingOwnerApproval
  approverPolicyRef: policy://platform/access-grant/v3
  createdAt: "2026-12-01T08:00:00Z"
~~~

This is an **illustrative model**, not a ready-made IAM schema. `requesterRef` must be derived from or matched against the authenticated session—never trust a caller filling in someone else's ID. `requestedDuration` is a proposal; the system may cap it lower and require step-up auth where appropriate.

### Controlled pathway

1. The user selects the needed service/resource/action rather than typing a raw cloud role.
2. The API checks that the requester is active, the target is valid, and request permissions hold.
3. The PDP identifies the minimal role, scope, and required conditions.
4. Access approval routing finds owners/approvers from a trusted source.
5. Reviewers verify scope, business reason, duration, and risk.
6. The authorization store creates a grant/binding with provenance and expiration.
7. Decision caches/PEPs are updated or invalidated appropriately.
8. The user retries the action; the API checks effective permissions.
9. When expired, when the user leaves the team, or upon revocation, the binding ceases to be valid.
10. Audits record who requested, who approved, what rights were granted, and when they were revoked.

### Never grant broad rights just to reduce ticket counts

If a user regularly needs to deploy a service to staging, a long-lived service-specific role via a group may fit. If they only need to fix production once during an incident, **JIT access with a TTL** fits far better than permanent membership in a cloud admin group.

Access request mechanisms should have clear SLAs, statuses, and support paths, without bypassing mandatory policies like data residency or retention.

## 20. Access reviews, recertification, and eliminating privilege creep

Permissions tend to accumulate over time as users switch projects, teams add services, and emergency exceptions are never revoked. This is **privilege creep**.

### What needs periodic review

- Platform-wide roles and emergency/break-glass privileges.
- Direct user role bindings rather than group-based ones.
- Production resource owners and data approvers.
- Cross-team access to shared databases/networks.
- Services whose ownership transferred while old grants lingered.
- CI/automation identities and cloud execution permissions.
- Inactive users, contractors, and overdue temporary grants.
- Access to raw state, plans, secrets, and sensitive audit data.

### A recertification cycle

~~~mermaid
flowchart TD
    A["Schedule access review"] --> B["Inventory principals, role bindings, scopes"]
    B --> C["Verify owners + current membership"]
    C --> D["Classify privileged / stale / shared"]
    D --> E["Send scope-aware review to owner"]
    E --> F{"Decision"}
    F -->|Keep| G["Confirm business need + review date"]
    F -->|Reduce| H["Narrow permissions or scope"]
    F -->|Revoke| I["Remove grant + invalidate cache"]
    G --> J["Audit evidence + next review"]
    H --> J
    I --> J
~~~

A review sheet merely stating “user belongs to engineering” is inadequate. Reviewers need to see **effective permissions on which resources and environments**, grant provenance, who granted it, last-used data if available, risk class, and data boundaries.

### Finding redundant privileges

Someone may hold `environment-maintainer` from a team binding while simultaneously holding an org-wide direct `platform-operator` role. Removing the small binding **does not reduce effective permissions** if the broader role remains. Audits must compute **effective permissions** across combined roles and scopes, not merely count bindings.

**Last-used data alone does not prove a privilege can be safely deleted** when backup or on-call duties exist. It is a review signal combined with business owners and operational needs.

## 21. Policy-as-code, versioning, and role change control

Permission, role, and policy definitions are part of the **control plane's security configuration**. Production policies must never be modified directly via unreviewed files or arbitrary repository pushes.

### Hypothetical policy model

~~~yaml
apiVersion: platform.example.org/v1
kind: PlatformRole
metadata:
  name: environment-maintainer
  version: "v2"
spec:
  permissions:
    - environment.read
    - environment.preview
    - deployment.request
    - compute.update
  constraints:
    scopes:
      - environment
    excludes:
      - resource.delete.production-data
      - iam.policy.write
      - secret.value.read
~~~

This example illustrates role semantics. Adding `excludes` does not make an arbitrary engine support deny-overrides automatically; the implementation must define how bindings and policies combine.

### Policy change workflow

1. Define permissions and scopes, documenting the impact of the change.
2. Snapshot the current policy version for comparison.
3. Run unit tests, property-based tests, or critical scenario checks.
4. Run **shadow evaluation** across sample requests where suitable to observe who gains or loses access.
5. Obtain review from authorized owners, especially for broad privileges or production resources.
6. Deploy by version, canary, and rollback mechanisms where supported.
7. Log the policy version/digest used for every decision.
8. Verify that role bindings did not unexpectedly widen after the change.
9. Communicate impacts and access-remediation paths to owners/developers.
10. Conduct post-release checks if denial rates or effective permissions shift abnormally.

### When policy versions change between plan and apply

A change plan is approved under policy v2, yet before apply, security rolls out v3 blocking public access. **An already-approved plan must not be applied in violation of new mandatory policies.** The operation must be re-evaluated under the effective policy; if the plan must change, its approval must be revisited.

### Default principles

- Default deny when required entitlements are missing.
- Separate request submission, approval, and execution privileges.
- Never allow clients to author role definitions or override scopes.
- Verify attribute provenance and policy versions.
- Prevent unintended inheritance via names or paths.
- Maintain *negative authorization tests*, not only tests showing valid users are allowed.

## 22. Audit, provenance, and explainability of effective permissions

Someone asks: “Why am I allowed to create a staging database, yet blocked from deleting production object storage?” The system needs an evidence-backed answer that does not leak unauthorized information.

### Recommended audit fields

| Audit field | Meaning |
|---|---|
| `principalRef` | Verified stable internal identity |
| `identitySource` | Issuer/tenant or workload identity source |
| `action` | Requested permission, not just HTTP endpoint |
| `resourceRef` | Verified stable target and scope |
| `roleBindingRefs` | Which grants contributed to the decision |
| `membershipVersion` | Evidence of group/team membership and freshness |
| `policyVersion` | Rules evaluated |
| `decision` / `reasonCode` | Allow, Deny, ApprovalRequired, and reason |
| `requestId` / `operationRef` | Correlation to plan/apply/approval |
| `approverRef` | Authorized reviewer and timestamp |
| `executorRef` | Executing runner/automation identity |
| `observedOutcome` | Whether the backend succeeded |
| `time` | Decision timestamp and credential state |

Logs must not contain raw ID/access tokens, secret values, full Terraform state, or sensitive attributes beyond investigation needs. Audit records require **separate authorization** so users cannot browse resource histories across other teams.

### Permission provenance

When a user holds a permission, the system must know where it originated: SCIM group sync, approved team membership, direct role binding, JIT grant, or emergency workflow. When a permission is mis-issued, **removing the root grant source** is far better than manually patching UI states.

### Separating decisions from execution outcomes

An `Allow` decision does not prove cloud apply succeeded. An operation failing due to quota is not an authorization denial. Audits must link principal → policy → operation → runner → provider → catalog while keeping statuses distinct for accurate root-cause analysis.

## 23. Threat model for user/group/role mapping

An authorization model can be attacked via forged metadata, group sync manipulation, ownership spoofing, and paths bypassing the primary API.

| Risk | Scenario | Essential mitigation |
|---|---|---|
| **Group spoofing** | User sends `groups: ["admins"]` in payload | Ignore client groups; fetch from trusted directory/IdP |
| **Role escalation** | User edits role bindings or policies in repo | Protected role store/PAP with independent review |
| **Service owner spoofing** | PR changes `owner: platform-admins` | Verified transfer and owner acceptance |
| **Cross-tenant collision** | Identical group name in another tenant | Stable issuer+group ID, tenant scope |
| **Privilege inheritance bug** | Team-scoped role accidentally grants prod delete | Explicit inheritance rules + tests |
| **Stale membership** | User switches teams, old session retains rights | Freshness, revocation, and revalidation |
| **Self-approval** | Requester writes `approvedBy` themselves | Identity-bound approval workflow, SoD |
| **Confused deputy** | Broad-IAM platform runner creates resources for another team | Authorize target before invoking runner |
| **Direct provider bypass** | User calls cloud API outside IDP to alter resources | Cloud IAM least privilege, drift detection |
| **Shared resource takeover** | Consumer deletes another owner's resource | Distinguish consumer from owner, target policy |
| **Secret leakage** | Viewer role reads raw state/secrets | Separate metadata and sensitive data permissions |
| **TOCTOU** | Role revoked while operation is waiting | Revalidate prior to apply |
| **Emergency grant abuse** | JIT role never expires on backend | TTL, revocation, access review, alerts |
| **SCIM compromise** | Connector spoofs operator group membership | Scoped credentials, audit, change validation |
| **Cache poisoning** | Cached policy/membership from wrong source | Trust provenance, versioning, invalidation |
| **IDOR** | Client swaps resource ID in API path | Per-resource authorization after resolution |

### A critical security invariant

**Never grant permissions based solely on data the requesting principal can control.** This applies to team names, owner labels, role claims, environment names, resource metadata, and approval status. Every decision-influencing attribute must have trusted provenance, appropriate freshness, and modification controls.

### Valid token group claims

Even when a claim is signed by a trusted IdP, it can still be stale or incomplete. For high-risk changes, check current active/membership status and active policy. Never equate “valid signature” with “unrevoked permission.”

## 24. Testing permissions: from policy unit tests to end-to-end scenarios

To verify correct mapping, test both **allow cases** and **deny cases**, membership changes over time, and post-approval events.

### Scenario matrix

| Case | User / role / scope | Target | Expected |
|---|---|---|---|
| A | Billing developer, staging maintainer | Billing staging compute | Allow if quota/policy pass |
| B | Billing developer, staging maintainer | Billing production compute | Deny/ApprovalRequired per policy; never auto-Allow |
| C | Analytics developer, no billing binding | Billing storage | Deny |
| D | Billing member, catalog viewer | Permitted service metadata | Allow read-only |
| E | Catalog viewer | Secret-bearing Terraform state | Deny |
| F | Billing service maintainer | Data-platform shared database | No delete rights |
| G | Shared DB consumer | Own service's binding | Request/revoke only per owner policy |
| H | Authorized change requester | Self-approve protected deletion | Deny per SoD |
| I | Valid approver, old plan digest | Superseded plan | Reject stale approval |
| J | User transferred out of billing | Pending apply for billing | Revalidate; do not use old role |
| K | User disabled in directory | Any new request | Deny action, handle session |
| L | Expired temporary grant | Recovery operation | Deny after expiration |
| M | Colliding display-name group ID in other tenant | Original tenant resource | Deny cross-tenant |
| N | Missing or stale SCIM membership data | Delete production DB | Fail-safe / `ReviewRequired` |
| O | User edits owner field in template | Create service in another team | Reject ownership spoof |
| P | CI token for right repo, wrong branch/env | Prod deployment | Deny per workload policy |
| Q | IaC runner executes unapproved plan | Cloud write | Blocked by broker/runner controls |
| R | Domain-valid platform operator | Stuck force-unlock | Allowed only under incident/runbook constraints |
| S | Team owner transfers to new team | Existing bindings/team rights | Revoke/update per exact scope |
| T | Multiple concurrent roles | High-risk resource | Deny guardrail still overrides role allow |

### Test layering

1. **Schema/contract:** role definitions, permission names, `resourceRef`, issuer/group identity, grant TTL.
2. **Unit policy tests:** allow/deny/approval tables, precedence rules, and inheritance.
3. **Relationship graph tests:** ownership, consumers, team transfers, aliases, and cross-tenant isolation.
4. **Integration tests:** IdP/SCIM, catalog/inventory, PDP/PEP, and runners against sandbox resources.
5. **Negative security tests:** group spoofing, IDOR, direct API calls, forged approvals, stale plans.
6. **Lifecycle tests:** joiner/mover/leaver, deprovisioning, JIT expiry, team transfers, resource retention.
7. **Failure-injection:** directory outage, missed cache invalidation, duplicate/late SCIM events, provider timeouts.
8. **End-to-end:** user requests a resource via portal/CLI, reviewer approves, runner applies; permissions rechecked after context shifts.

Never attempt to delete real production data to test permissions. Use sandbox resources, test principals, and recoverable policy fixtures.

### Property-based invariant testing

Beyond static cases, assert invariants such as:

- A user without a valid binding in tenant B **cannot** manage tenant B resources.
- No role or service ownership allows bypassing a legal hold.
- Once a grant is revoked and no other grant source remains, the corresponding permission ceases within the committed window.
- Changing a group's display name does not alter permissions if the group ID is unchanged.
- When someone transfers teams, old team roles do not apply merely because an old token still carries the claim.
- A user with catalog read access cannot read secret values unless holding a separate entitlement.
- A shared resource cannot be deleted by a consumer role without policy-compliant owner authorization.

These are **design invariants** to implement in policy and test against the real system.

## 25. Developer experience: discovering permissions without learning IAM internals

Users ask practical questions: “What can I do on this service?”, “Why is the Create button disabled?”, “Who can approve?”, and “Do I need a ticket?”

### Suggested experience on a service page

> **invoice-api — Your permissions**  
> You can: view the service, create previews, update staging compute within quota.  
> You need approval to: create a production database or alter ingress security profiles.  
> You are not permitted to: delete production storage or access secrets.  
> **Permission source:** `environment-maintainer` role on staging managed by team billing.  
> **Actions:** View policy, request scoped access, or contact owner.

Permission sources should be clear enough for users to understand without exposing sensitive policies, other people's memberships, or the existence of hidden resources.

### Illustrative effective-permissions API

~~~http
GET /v1/services/invoice-api/my-permissions?environment=staging

HTTP/1.1 200 OK
Content-Type: application/json

{
  "serviceRef": "service://billing/invoice-api",
  "environmentRef": "environment://billing/invoice-api/staging",
  "permissions": {
    "catalog.read": "allow",
    "environment.preview": "allow",
    "compute.update": "allow",
    "resource.delete.production-data": "deny"
  },
  "evaluatedAt": "2026-12-01T08:20:00Z",
  "policyVersion": "v3"
}
~~~

This is an **example endpoint and response**, not an existing API. A `my-permissions` check helps the UI, yet **never replaces authorization when mutations occur**: permissions may change immediately afterward.

### Errors should offer remediation paths

| Reason code | Helpful message |
|---|---|
| `ROLE_OR_SCOPE_MISSING` | “You lack permission for this action in the selected environment; submit an access request to the owner.” |
| `APPROVAL_REQUIRED` | “This action requires review; inspect the preview and submit an approval request.” |
| `IDENTITY_ATTRIBUTES_STALE` | “Unable to verify current groups/permissions; retry or contact support.” |
| `RESOURCE_NOT_ACCESSIBLE` | “You cannot access this resource within your current scope.” |
| `POLICY_RETENTION_BLOCK` | “Data is not yet eligible for retirement; review the retention policy and next eligible date.” |
| `QUOTA_EXCEEDED` | “Request exceeds quota; review team quota or request an increase via workflow.” |

Do not encourage developers to bypass role gates via the cloud console; improve self-service access requests and properly scoped roles instead.

## 26. Measuring authorization quality and product health

A sound authorization model blocks unauthorized actions without creating unnecessary developer friction.

| Metric | Suggested definition | Meaning |
|---|---|---|
| **Time to authorized action** | From valid user need until permitted execution | Measures self-service friction |
| **Access request cycle time** | Time from request to reasoned grant/deny | Pinpoints owner/approval bottlenecks |
| **Authorization denial breakdown** | Share of missing role, wrong scope, policy block, stale attributes | Separates UX friction from guardrails |
| **Privilege review coverage** | Share of privileged role bindings reviewed on schedule | Reduces privilege creep |
| **Grant expiry/revocation latency** | From revocation decision until PEP blocks action | Evaluates propagation/TTLs |
| **Stale membership incidents** | Incidents where old rights persisted after group/team changes | Improves SCIM and caching |
| **Unowned resource/role binding count** | Grants or resources lacking valid owners | Improves governance |
| **Self-approval attempts blocked** | Actions stopped by SoD | Evaluates enforcement and training |
| **Policy decision latency p50/p95** | Time for PDP/PEP to return decisions | Identifies cache and directory bottlenecks |
| **Effective-permission mismatch** | Gap between expected policy and runtime/cloud rights | Detects confused deputy / mapping bugs |
| **Break-glass grants by cause** | Count and causes of emergency access | Spots gaps in paved roads |
| **Developer satisfaction** | Clarity of permissions, denials, and access requests | Measures internal product quality |

### Interpreting metrics accurately

A rising Deny count **does not automatically mean a broken system**: guardrails may have stopped risky requests. Conversely, a 100% Allow rate may signal overly broad roles. Combine **security outcomes, effective permissions, legitimate completions, support volume, and user feedback**.

An internal target might be “95% of valid staging access requests complete within the published SLO.” Exact thresholds must depend on permission tier, owner, workflow, and risk—never treat production data deletion like staging compute access.

### Critical alerts

- User/group newly granted a platform-wide privileged role.
- Direct user grant lacking an owner or expiration.
- Access request auto-approved in violation of separation of duties.
- Significant divergence between directory group membership and authorization cache.
- JIT role TTL expired while corresponding cloud permissions remain active.
- Unusual spikes in Deny/Allow actions for the same principal or resource.
- Bulk owner edits or unreviewed role definition changes.
- Archived services retaining active role bindings or automation grants.

Route alerts by risk and context; never publish lists of privileged users on public developer dashboards.

## 27. Scenario exercise: team transfer, shared database, and pending approvals

A company has:

- **Employee:** `user-73`, formerly in directory group `billing-developers`; just transferred to analytics.
- **Team billing:** owner of `service://billing/invoice-api`.
- **Team data-platform:** owner of `database://shared/customer-profile`.
- **Previous role:** `environment-maintainer` on `invoice-api/staging`, granted via the billing group.
- **Request 1:** update staging compute; plan created, not yet applied.
- **Request 2:** request read-only access from `invoice-api` to the shared database.
- **Request 3:** delete billing's production object storage, requiring data-owner approval.
- **Automation:** `invoice-api` CI workflow using workload federation separate from `user-73`.

The directory updated membership, yet `user-73`'s portal session remains active. The catalog has not yet synced the new team info. A manager suggests “temporarily giving `user-73` `platform-admin` because it's urgent.”

### Tasks

1. How do principal, directory group, team, role binding, and target resource differ?
2. Why can `user-73` still log in via SSO while no longer holding rights on `invoice-api`?
3. Can the old token's group claim be used to apply Request 1?
4. How must Request 2 check both the source service owner and the shared database owner?
5. Should Request 3 be allowed simply because the user was staging maintainer?
6. If Request 1 was approved before the team transfer, how should rights/plans be revalidated?
7. Must the CI workflow automatically stop alongside `user-73`'s account?
8. Why is granting a broad `platform-admin` role dangerous?
9. If genuine emergency action is required, what conditions apply to a minimal JIT grant?
10. Which audit fields support full investigation without storing secrets?
11. How should the developer portal explain denials and the path to request access?
12. Which tests prove old rights are inactive even when the session/token has not expired?

### Solution guide

**Identity and permissions:** SSO authenticates `user-73` as a valid principal, while directory/team membership governs scoped roles; upon moving to analytics, roles from the billing group cease to be valid entitlements. High-risk actions must check fresh entitlement data rather than honoring stale claims indefinitely.

**Request 1:** The staging compute plan may still exist, yet before apply the system must revalidate requester rights or transfer execution ownership per policy. Whether an existing approval survives a context shift must follow explicit policy—neither blindly kept nor blindly canceled without rules.

**Request 2:** A read-only access binding does not depend solely on team billing. It requires source service authorization to request access and conditions/consent from `data-platform` on the target shared database; runtime principal mapping and permission profile must be verified.

**Request 3:** Staging roles never inherit production deletion rights. Even with a production `resource-owner` role, retention and data-owner approvals can still block deletion. A user must not self-approve sensitive requests when policy forbids it.

**Automation:** CI workload identity is independent of employee identity; `user-73` switching teams does not automatically halt workloads, though repository/pipeline admin rights and automation ownership must be reviewed.

**JIT:** For a valid incident, grant a narrow role scoped to one environment/action, short TTL, independent approver, audit trail, MFA/step-up if required, and expiration revocation—never org-wide cloud admin to skip tickets.

**Testing:** After a membership change, backend APIs reject unauthorized updates even if the portal still displays an old button. Also test cross-team shared resources, stale approvals, group collisions, SCIM outages, and runner/automation revocation.

## 28. Acceptance checklist for user, group, role, and resource mapping

- [ ] Every principal has a stable internal identity from issuer+subject or a trusted authentication source.
- [ ] Directory groups, platform teams, roles, and role bindings are clearly distinguished with authoritative sources.
- [ ] Group IDs are namespaced by tenant/issuer; permissions are never mapped solely by display name.
- [ ] Role definitions describe product permissions rather than default raw cloud IAM admin rights.
- [ ] Role bindings always specify subject, `roleRef`, scope, provenance, and lifecycle.
- [ ] `ResourceRefs` carry stable identity, owner, and environment verified via registry/inventory.
- [ ] Scope inheritance is explicitly defined, never inferred from string prefixes or resource names.
- [ ] RBAC, ABAC, and ownership relationships combine consistently per action.
- [ ] Mandatory guardrails can block actions even when a role grants baseline permission.
- [ ] PEPs protect all mutation paths: portal, API, CLI, GitOps, and operation runners.
- [ ] Service catalog metadata is not used as the sole authorization source if editable by clients.
- [ ] Templates do not self-grant roles or owners without verifying team/namespace rights.
- [ ] Consumers of shared resources do not automatically gain rights to manage or delete those resources.
- [ ] Human request, automation execution, and runtime access permissions are separated.
- [ ] Runner cloud/provider credentials are short-lived and scoped; developers do not receive IAM admin via IDP roles.
- [ ] Production/environment/data class are evaluated in decisions, not membership alone.
- [ ] Approval and execution workflows enforce separation of duties when required by policy.
- [ ] JIT/emergency grants have owner, reason, scope, TTL, alerts, audit, and revocation.
- [ ] SCIM/directory group changes sync with freshness/versioning and a resync path.
- [ ] Joiner/mover/leaver events and owner transfers re-evaluate role bindings and effective permissions.
- [ ] High-risk actions never proceed on stale memberships or outdated approvals.
- [ ] APIs return distinct codes for Unauthenticated, Forbidden, ApprovalRequired, and PolicyBlocked.
- [ ] Access requests/recertification let developers request narrow permissions instead of admin tickets.
- [ ] Policy definitions are versioned, reviewed, and backed by regression and negative authorization tests.
- [ ] Audits capture principal, action, resource, binding, policy, decision, operation, and executor.
- [ ] Raw secrets, tokens, cloud IAM credentials, and Terraform state never leak via catalog or denial logs.
- [ ] Tests cover group spoofing, IDOR, cross-tenant isolation, stale membership, SoD, and confused deputy.
- [ ] Metrics track entitlement freshness, time-to-access, privilege reviews, revocation, and DX.
- [ ] Platform owners publish runbooks for directory or PDP/PEP outages; privileged rights never fail-open.

### Conclusion

**Mapping users, groups, and roles to platform resources** translates organizational identity into self-service permissions for **the right person, right action, right service/environment/resource, and right time**. SSO authenticates users; the directory supplies membership; the service catalog describes ownership; and the authorization engine combines verified signals with role bindings, scopes, conditions, and protective policies.

An Internal Developer Platform run as a product needs a **clear role catalog, precise scopes, ownership-based permissions, access request and revocation workflows, pre-execution checks, separation of human users from runners/workloads, auditing, and negative testing**. With those in place, developers can create services, provision resources, and deploy along paved roads without receiving overly broad cloud privileges or relying on ungoverned manual tickets.
