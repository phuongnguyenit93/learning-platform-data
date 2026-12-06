# Defining Platform Tenancy by Team, Product, or Organization

## 1. Why Define a Tenant Before Building Multi-Team Policies?

An **Internal Developer Platform (IDP)** is an internal product that enables developers to self-create services, provision resources, and deploy through **golden paths**. When the user base grows from a single pilot group to multiple engineering teams, products, and business units, the platform must answer harder questions than "who can click the Create button?":

- In which environment can a member of the **checkout** team create a database?
- Should two teams building the same product share a quota or use separate quotas?
- Who is responsible for the cost of a test environment serving multiple teams?
- Can one team view another team's secrets, operation history, or resource IDs?
- If a product changes owners, do all resources and pipelines need to be migrated?
- If one tenant abuses its quota, do other tenants experience worker and cloud account congestion?
- Do organization-level policies automatically apply to subordinate products and teams?
- How does the service catalog represent the relationships among products, teams, systems, and resources?

To answer consistently, an IDP needs to define a **platform tenancy unit (tenant)** — the unit the platform uses to **establish boundaries for permissions, policies, quotas, observability, and operational responsibility**.

Within the **Multi-Team Policies** chapter of the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, this lesson focuses on selecting a tenant by **team**, **product**, or **organization**. This is a domain-modeling and governance decision, not merely choosing a `tenant_id` column name in a database.

**Learning objective:** Learners can distinguish a tenant from an owner/billing unit, evaluate models against practical criteria, design identifiers and relationships, apply multi-level permissions and quotas, handle multi-team collaboration, and plan migrations when organizational structures change.

> **Principle:** Choosing a tenant means choosing an **independently governed boundary**. Do not assume "one team = one tenant = one product = one cloud account" unless those boundaries truly align and the organization intends to maintain that uniformity.

## 2. Vocabulary: Tenant, Organization, Product, Team, Service, and Environment

Align on terminology before drawing diagrams.

| Concept | Meaning | Example | Is It a Tenant by Default? |
| --- | --- | --- | --- |
| **Organization** | Legal entity, business unit, or top-level governance scope | Retail Division | No; can be a parent tenant |
| **Product** | Product/capability with an owner, budget, and value lifecycle | Checkout Platform | No; can be a tenant |
| **Team** | Group of people performing and operating work | Checkout API Team | No; can be a tenant |
| **Service** | Software unit with a repository, runtime, and dependencies | checkout-api | Usually a resource belonging to a tenant, not a tenant |
| **Environment** | Deployment/control scope such as dev, staging, prod | checkout-prod | Usually an attribute/scope, not an independent tenant |
| **Tenant** | Logical governance principal with policy/quota/ownership scope | retail-checkout | The selected unit |
| **Member/actor** | Person or workload performing an action | developer user, CI bot | No; granted permissions within a tenant |
| **Cost center** | Unit for recording or allocating costs | RETAIL-042 | Not necessarily identical to a tenant |
| **Cloud account/project** | Provider technical boundary | prod-payments-account | Not a tenant by default definition |
| **Platform instance/cell** | An operational partition of the IDP | staging-cell-a | Not necessarily a tenant |

### 2.1. A Tenant Is a Governance Relationship, Not Just a Namespace Name

A Kubernetes namespace may be **where resources are deployed** for a tenant. However, a tenant also encompasses template permissions, cloud quotas, policy approvals, cost attribution, auditing, and the service catalog. Therefore, **a tenant is usually broader than a namespace**.

Conversely, one tenant can use multiple namespaces, multiple cloud projects, and multiple environments. Or multiple tenants can share the same cluster while still having clear permission and resource isolation rules.

### 2.2. Owner Is Not Identical to Tenant

A service has an **owner team** responsible for development, support, and on-call, while also belonging to a **tenant** that represents the product receiving quotas and costs. For example:

- Product tenant: **checkout**.
- Owner team of checkout-api: **checkout-backend**.
- Owner team of checkout-web: **checkout-frontend**.
- Cost center for both: **retail-commerce**.
- Production resources: placed in one or more accounts depending on security standards.

A service can change its owner team **without changing its tenant** if the product governance boundary has not changed.

### 2.3. "Internal Tenant" Differs from External SaaS Customers

This lesson discusses **IDP consumption units within an organization or enterprise group**, not unrelated external SaaS customers by default. Even so, if there are legal entities, subsidiaries, or partners with strict data/identity requirements, the IDP may need isolation levels comparable to external multi-tenancy.

Boundaries must be chosen based on **risk, permissions, and accountability**, not from the label "internal."

## 3. Three Common Approaches to Choosing a Tenant

### 3.1. Team-Based Tenancy

Each team has its own governance space for services, quotas, and IDP actions. Every request is evaluated based on the team for which the caller holds permissions.

**Suitable when:**

- Teams can make independent decisions about most resources.
- Quotas, cost responsibility, and on-call duties are primarily allocated by team.
- Teams rarely share resources with a common lifecycle.
- The platform wants small, easily delegated self-service boundaries.

**Advantages:** Simpler RBAC, quotas close to the people executing work, clear auditing, and easy containment of a single team's blast radius.

**Disadvantages:** A multi-team product may require splitting quotas/owners repeatedly; moving people between teams alters permissions; shared data and infrastructure easily end up without a clear owner.

### 3.2. Product-Based Tenancy

The tenant corresponds to a product or capability with a lifecycle, budget, and subordinate services. Multiple teams can work within the same tenant under different roles.

**Suitable when:**

- The product is the unit for long-term investment planning and operations.
- Multiple teams build one product together and share environments, databases, or pipelines.
- Teams may reorganize, while the product and its services continue to exist.
- Production/quota policies need to be controlled by the product owner.

**Advantages:** Ties resources to business value; fewer boundary changes when team membership shifts; fits product-based chargeback/showback.

**Disadvantages:** Permissions within the tenant must be granular; not every member of every team in the product can have production access; sharing resources can cause quota contention.

### 3.3. Organization-Based Tenancy

The tenant corresponds to a division, subsidiary, business unit, or legal entity with its own policies/quotas.

**Suitable when:**

- There are legal, data, budget, or IAM separation requirements per unit.
- Each sub-organization has multiple products/teams and wants self-governance.
- Organization-level region/data residency, network boundaries, or cloud accounts must be distinguished.
- Branch platform teams (delegated platform administrators) manage within their scope.

**Advantages:** Supports high-level governance and isolation, organizational budget allocation, and delegated administration.

**Disadvantages:** The tenant can become too large; authorizing only at the organization level loses team/product control; a misconfiguration has a large blast radius inside the organization.

### 3.4. Comparison Table of Options

| Criterion | Team Tenant | Product Tenant | Organization Tenant |
| --- | --- | --- | --- |
| Default permission boundary | Executing team | Product and participating roles | High-level governance unit |
| Closest quota/budget | By team | By product | By organization |
| Team reorganization | Often requires migrating tenant/resources | May have little impact if product is stable | Usually little impact |
| Multi-team product | Requires a sharing/cross-team model | Fits naturally | Requires hierarchical authorization |
| Shared resources | Hard to allocate if owned by one team | Easy to group by product | Can have organization-level shared resources |
| Policy incident scope | One or more teams | One product | Potentially multiple products |
| Audit granularity | By team | Product + acting team | Org + product + acting team |
| Typical example | Many independent squad-owned services | A platform/product with multiple squads | Enterprise with multiple business units |
| Primary risk | Over-fragmentation | Teams in a product get overly broad access | Scope too broad, lacking sub-policies |

**No model is always right.** An IDP can choose **organization as the parent**, **product as the default operational tenant**, and **team as the owner or delegated member**. However, it must clearly specify which level is the actual tenant for each capability, rather than changing arbitrarily from screen to screen.

## 4. Choosing a Tenant via Questions on Permissions, Quotas, and Lifecycle

A practical evaluation method is to interview the stakeholders who use and operate the IDP, rather than starting with a database schema.

### 4.1. Questions on Authority

- Who has the right to **approve** a production deployment or a large resource profile?
- Who has the right to **delete** an environment or transfer service ownership?
- Are a developer's permissions tied to the **team they belong to**, the **product they support**, or the **organizational unit**?
- Can one member belong to multiple teams and multiple products?
- Should platform admins see everything or only a delegated scope?
- During a security incident, which unit has the authority to block a set of resources?

### 4.2. Questions on Quotas and Costs

- Is the budget controlled by the team, product, or organization?
- Where do resource quotas live: database count, CPU, environment count, cloud spend?
- Are quotas subdivided from parent to child?
- Who resolves contention when two teams compete for the last quota slot?
- Who is billed for shared resources such as a shared message broker?

### 4.3. Questions on Lifecycle

- When a team is dissolved, does the product still exist?
- When a product changes divisions, do resources need to move accounts/regions or only change cost attribution?
- Can a team hand over a service to another team without downtime?
- When a tenant is suspended or decommissioned, which resources must be kept under retention?
- How long do permissions and approvals remain valid after a structural change?

### 4.4. Questions on Isolation

- Is there a requirement to separate cloud accounts, clusters, or networks?
- Can one tenant view the logs, secrets, or costs of another tenant?
- If one tenant creates many preview environments, will it affect the remaining tenants?
- Does the blast radius need to be contained at the team, product, or organization level?
- Are there specific regional/country data residency requirements per organizational unit?

### 4.5. Conceptual Decision Tree

~~~mermaid
flowchart TD
    A["Choose IDP tenant boundary"] --> B{"Mandatory governance/legal/isolation requirements by organization?"}
    B -->|"Yes"| O["Organization as high-level boundary"]
    B -->|"No"| C{"Do teams share resources, budgets, and lifecycles by product?"}
    C -->|"Yes"| P["Product tenant"]
    C -->|"No"| T["Team tenant"]
    O --> D{"Do multiple products need independent quotas/roles?"}
    D -->|"Yes"| OP["Org parent + product child tenancy"]
    D -->|"No"| OR["Org tenant + internal roles/scopes"]
    P --> E["Team membership + delegated roles"]
    T --> F["Cross-team sharing policy and service owner"]
    OP --> E
    OR --> G["Environment/action-level policy"]
~~~

This tree is a **decision framework**, not a substitute for evaluating security/compliance, budgets, data interactions, and operational workflows. If a single product requires special isolation, it can be given its own boundary even when most products use organization-level tenancy.

## 5. A Hybrid Model: Organization, Product, Team, and Service

Many enterprises need **hierarchical relationships** for policy inheritance and **many-to-many relationships** to express cross-team collaboration. Do not force every relationship into a single simple tree.

Suppose:

- Organization: **retail**.
- Products: **checkout** and **fulfillment**.
- Teams: **checkout-backend**, **checkout-frontend**, **shared-sre**.
- Services: **checkout-api**, **checkout-web**, **order-worker**.

You can design it as:

~~~mermaid
flowchart TB
    Org["Organization: retail"] --> ProductA["Product tenant: checkout"]
    Org --> ProductB["Product tenant: fulfillment"]
    ProductA --> Api["Service: checkout-api"]
    ProductA --> Web["Service: checkout-web"]
    ProductB --> Worker["Service: order-worker"]
    Backend["Team: checkout-backend"] -. "owns" .-> Api
    Frontend["Team: checkout-frontend"] -. "owns" .-> Web
    SRE["Team: shared-sre"] -. "delegated support" .-> Api
    SRE -. "delegated support" .-> Worker
    Budget["Org-level guardrails and budget"] -. "inherit" .-> ProductA
    Budget -. "inherit" .-> ProductB
~~~

In this model, the **operational tenant can be the product**, while the organization serves as the **policy/quota parent** and teams serve as **membership/ownership principals**. Shared SRE has operational permissions on specific services, **not automatic permissions on all resources** of every product.

### 5.1. One Entity Can Have Multiple Relationships

Instead of using a single owner field to express everything, you can have:

- **BelongsToTenant:** which tenant a service belongs to for policy/quota enforcement.
- **OwnedByTeam:** which team directly maintains the service.
- **SponsoredByCostCenter:** where the funding budget comes from.
- **OperatedBy:** delegated on-call or SRE team.
- **ContributesToProduct:** a service may serve multiple products from a business standpoint.
- **DependsOn:** technical dependencies between services.

A service may **serve multiple products**, but there must be a way to determine the **primary governing tenant** or a shared-resource mechanism with clear terms. Never use dependency relationships to implicitly grant modify/delete permissions.

### 5.2. Choosing Parent and Scope

If the organization is the parent, policies can set data residency limits and security standards. Product children manage environment quotas and approvals. Teams receive roles at the product level or on a specific set of resources. Parent-child relationships must be **approved relationships**, not inferred solely from name strings.

**Display names are not relationship identifiers.** When a team is renamed or a product changes owners, stable IDs and permission histories must be preserved.

## 6. Stable Tenant IDs: The Foundation of Every Multi-Team Policy

### 6.1. Do Not Use Display Names as Unique Keys

Names like **Checkout Team** or **Retail Platform** can change, collide across units, or be reused after a group is dissolved. Generate an **immutable tenant ID** and separate:

- Tenant ID used in databases, token scopes, operations, and resource bindings.
- Display name and slug used for UX or friendly URLs.
- Parent tenant ID (if any).
- Controlled tenant type (team/product/organization).
- Lifecycle status: ACTIVE, SUSPENDED, DECOMMISSIONING, ARCHIVED.
- Policies/quotas bound to the tenant ID rather than the name.
- Historical aliases, owner contacts, and metadata for migration.

### 6.2. Illustrative Schema

~~~yaml
# Sample tenant registry design; not an out-of-the-box product configuration.
tenant:
  id: tnt-5f62
  kind: product
  slug: checkout
  displayName: Checkout Platform
  parentTenantId: tnt-retail
  status: ACTIVE
  owningOrganizationId: org-retail
  costCenterId: cc-retail-042
  defaultEnvironmentPolicy: policy-staging-standard
  labels:
    businessDomain: commerce
    dataClassification: internal
  contacts:
    primaryTeamId: team-checkout-backend
    escalationGroupId: team-platform-oncall
  createdAt: "2026-12-01T03:00:00Z"
~~~

The example above **does not imply that costCenter and team are always one-to-one**. One tenant can have multiple teams, and one cost center can fund multiple tenants.

### 6.3. Separating Membership from the Tenant Record

~~~yaml
# Permission grant relationship, which can originate from a directory and access governance system.
grant:
  grantId: grant-102
  subjectType: team
  subjectId: team-checkout-backend
  tenantId: tnt-5f62
  role: developer
  scope:
    environments: [development, staging]
    capabilities: [service.create, deployment.request, operation.read]
  validUntil: "2027-06-01T00:00:00Z"
  grantedBy: identity-access-admin
~~~

The authoritative source for **human membership** is usually the directory/identity provider; the IDP's grant system manages **roles on the tenant**. When a user leaves a team, their permissions must be revoked even if a catalog projection still holds stale information.

## 7. Choosing a Data Model: Hierarchy for Governance, Graph for Collaboration

### 7.1. Avoid a Single Tree Managing Both Tenants and Teams

An org chart is usually a tree, but engineering reality involves many intersecting relationships:

- One developer belongs to two teams.
- One team supports two products.
- One shared database serves multiple services.
- One product uses shared platform services.
- SRE has scoped support permissions across multiple tenants.
- One cloud project contains resources from multiple tenants in a sandbox.

Forcing everything into a single parent field makes the system prone to **misassigning permissions** or arbitrarily allocating costs.

### 7.2. Separating Relationship Types

| Relationship | Type | Used For | Not Used to Automatically Infer |
| --- | --- | --- | --- |
| TenantParent | Approved tree/hierarchy rules | Inheriting guardrails, budget caps | User membership |
| TeamMembership | Many-to-many | Verifying which teams an actor belongs to | Automatic production permissions |
| TenantRoleGrant | Principal → tenant/scope | RBAC/ABAC for IDP actions | Infrastructure ownership |
| ResourceOwnership | Resource → tenant | Quotas, billing, cleanup, audit | All user permissions |
| ServiceMaintainer | Service → team(s) | On-call, code review, support | Permission to delete production data |
| CostAllocation | Resource/usage → cost center(s) | Showback/chargeback | Secret access permissions |
| ResourceSharing | Tenant/resource → allowed tenants | Conditional sharing | Ownership transfer |
| Dependency | Service → service | Service graph, impact analysis | Granting write permissions between teams |

Separating relationships clarifies policy: **being allowed to call an API** does not mean **being allowed to modify that API's configuration**, and **paying the bill** does not mean **owning deletion rights**.

### 7.3. When Is a True Tenant Hierarchy Needed?

A hierarchy is useful when you need to inherit **restrictive policies, upper-level quotas, audit scopes, or delegated administration**. If an organization only has five independent teams and does not need parent constraints, a flat tenant registry may be simpler. Do not build a complex hierarchy just because there might be more units in the future.

## 8. Tying the Tenant Model to Environments and Resource Classification

**Environment** affects permissions and isolation, yet it is **not necessarily a tenant**.

For example, the checkout tenant may be allowed:

- Development: small databases, TTL-based deletion, no approval required.
- Staging: medium databases, limit on number of environments, CI automation permitted.
- Production: only approved profiles, special approvals, strict backups and retention.

A complete resource context should contain at least:

~~~json
{
  "tenantId": "tnt-5f62",
  "serviceId": "checkout/checkout-api",
  "ownerTeamId": "team-checkout-backend",
  "environment": "production",
  "resourceKind": "ManagedPostgres",
  "profile": "postgres-medium",
  "region": "approved-region-1",
  "logicalResourceId": "tnt-5f62/checkout-api/production/postgres"
}
~~~

The IDP must not trust `tenantId`, `ownerTeamId`, or `environment` merely because the client sent them. It must verify that the **actor has permissions on the tenant**, the service actually belongs to the tenant, and the resource action falls within the allowed scope.

### 8.1. Tenant Context Across Workflows

An asynchronous workflow may run long after the API receives a request. When recording an operation, store:

- Verified actor identity and principal type.
- Verified tenant ID, logical resource ID, and environment.
- Selected template/profile version.
- Policy decision/version and approval references.
- Quota reservation ID and scope.
- Resource ownership binding and expected revision.
- External run IDs and audit trail.

At sensitive steps after a wait period, policy may need to **recheck** permissions/quotas or apply rules regarding permissions approved at request time. Handling behavior must be documented; do not assume a decision made hours earlier remains valid indefinitely.

## 9. Identity, RBAC, and ABAC by Tenant

### 9.1. AuthN Differs from AuthZ

- **Authentication (AuthN):** verifies who is making the request, via SSO/OIDC or workload identity.
- **Authorization (AuthZ):** decides whether that principal is allowed to perform the action on the **specific tenant and target resource**.

A user belonging to the checkout-backend team is not automatically allowed to modify every resource of the checkout product if the product spans multiple teams and production boundaries.

### 9.2. A Policy Input Model

~~~json
{
  "subject": {
    "id": "user-741",
    "type": "human",
    "verifiedTeams": ["team-checkout-backend"]
  },
  "action": "database.create",
  "resource": {
    "tenantId": "tnt-5f62",
    "serviceId": "checkout/checkout-api",
    "environment": "staging",
    "profile": "postgres-small"
  },
  "context": {
    "requestedVia": "portal",
    "approvalId": null
  }
}
~~~

The control result should include a reason code, policy version, and applicable constraints:

~~~json
{
  "decision": "PERMIT",
  "reason": "TENANT_ROLE_AND_PROFILE_ALLOWED",
  "policyVersion": "tenant-access-v7",
  "constraints": {
    "maxTtlHours": 168,
    "requiresQuotaReservation": true
  }
}
~~~

This is a **conceptual schema** for policy evaluation, not an endpoint of a specific policy engine.

### 9.3. RBAC + ABAC

**RBAC** is useful for roles such as viewer, developer, maintainer, tenant-admin, and platform-operator. **ABAC** adds conditions based on tenant ID, owner team, environment, data classification, resource profile, time, or approval.

For example:

- Viewer can inspect tenant catalog metadata if the data is authorized for exposure.
- Developer can create staging services using profiles on the allowlist.
- Maintainer can trigger deployments on assigned services.
- Tenant-admin manages role grants within the tenant scope but **cannot bypass organization guardrails**.
- Production-delete requires a specific action and approval, not simply inherited from the developer role.
- Platform-operator has support permissions within an assigned and audited scope, without automatically owning business data.

### 9.4. Policy Enforcement Point at Every Entry Path

Portal, CLI, CI bots, and API automation must all pass through backend permission checks. **Hiding the Create Production button** in the UI is only UX. A CI bot must not be able to bypass quotas or create secrets in another tenant by modifying a JSON payload.

At the provider level, worker/service accounts also need **least-privilege IAM** scoped by account/project/namespace to limit impact if an IDP policy fails. That is defense in depth.

## 10. Policy Inheritance: Organization – Product – Team

A multi-level model often requires **organization guardrails** applied across many products, while products are allowed to set stricter policies.

### 10.1. Organization-Level Policies

For example, the retail organization stipulates:

- Production resources may only be placed in approved regions.
- Production databases must have backups and encryption.
- Secrets must not be stored directly in repositories.
- All resources must have tenant ID/cost labels.
- Production deletion requires special permissions and approval.
- Total spending is controlled by cost center/organization.

These are **safety constraints that children cannot arbitrarily relax**.

### 10.2. Product-Level Policies

The checkout product can choose:

- Only two PostgreSQL profiles are supported in staging.
- A maximum of five active preview environments.
- Production deployments require approval by a maintainer and SRE.
- A monthly staging budget.
- Certain teams may only create resources within services they own.

### 10.3. Team-Level Policies

The checkout-backend team can have:

- Permission to create certain development/staging environments.
- A separate preview quota to prevent noisy neighbors.
- A list of maintainers authorized to approve staging deployments.
- Resources tagged with `ownerTeamId` for auditing.

### 10.4. Policy Evaluation Model

A sound approach is that **parent constraints always remain in effect**, and then more specific rules are applied at the product/team level. However, how **permit, deny, and exception** are combined depends on the chosen policy engine and governance model; there is no default algorithm that fits every organization.

You can establish design principles:

1. Authenticate actor/tenant/target from trusted sources.
2. Check **organization-level invariants** (data residency, encryption, forbidden dangerous profiles).
3. Check product policies and team/resource grants.
4. Check quotas/budgets and approvals.
5. Ensure a permit decision cannot be overridden by a higher-priority deny rule.
6. Log policy version, reason, effective constraints, and actor to the audit trail.
7. If a critical authority is unavailable, **fail safely** for actions with sensitive side effects.

### 10.5. Exceptions Are Not Hidden Permissions

If a product needs to exceed normal limits, there should be an approved **exception** with a tenant/resource scope, approver, reason, expiration, and post-review. Do not alter organization-wide policies just to accommodate one case.

## 11. Multi-Level Quotas: Team, Product, and Organization Coexisting

Quotas are a core part of multi-team policies. Relying solely on quota numbers displayed on the portal allows two concurrent requests to exceed the limit.

### 11.1. Quota Levels

Suppose the retail organization is allowed a maximum of 50 preview environments, the checkout product up to 12, and the checkout-backend team up to 5.

A request from checkout-backend is valid when **all three relevant scopes** have remaining quota and profile/environment limits are satisfied.

| Quota Scope | Example Value | Why Needed |
| --- | --- | --- |
| Organization retail | 50 active previews | Protect accounts/cost and overall capacity |
| Product checkout | 12 active previews | Allocate budgets by product |
| Team checkout-backend | 5 active previews | Fairness across teams |
| Environment production | No preview profiles | Protect the environment |
| Cloud provider account | Real API/resource limits | Prevent errors from exceeding provider limits |

These numbers are **design examples**, not default recommendations.

### 11.2. Reservations Must Be Atomic

Suppose only one checkout slot remains; the portal and a CI bot submit create requests simultaneously. If both requests **read remaining quota as 1 and then increment the counter**, both may be wrongly accepted.

A quota ledger needs a strong **reserve-if-capacity** primitive using appropriate transactions/locking/compare-and-swap. When quotas exist at multiple levels, **reservations across the involved scopes must be consistent**. If quota stores reside in independent systems without shared transactions, a coordinator/escrow or pre-allocated budget model with rollback policies is required — never assume two sequential API calls are atomic.

~~~mermaid
sequenceDiagram
    actor Dev as Developer / CI bot
    participant API as IDP API
    participant Auth as Identity + policy
    participant Ledger as Quota reservation ledger
    participant Ops as Operation store
    participant WF as Workflow / provider

    Dev->>API: Create preview for checkout
    API->>Auth: Verify actor, tenant, action, profile
    Auth-->>API: Effective constraints + permit
    API->>Ledger: Atomic reserve org + product + team quota
    alt Capacity available
        Ledger-->>API: Reservation ID
        API->>Ops: Persist operation + outbox
        Ops-->>API: Durable operation ID
        API-->>Dev: 202 + operation ID
        Ops-->>WF: Start workflow
        WF->>WF: Create and verify resources
        WF->>Ledger: Convert/release reservation per lifecycle rule
    else Quota exhausted
        Ledger-->>API: QUOTA_EXCEEDED
        API-->>Dev: 409/422 contract error + reason
    end
~~~

**Design point to address:** if a quota reservation succeeds but the API fails to commit the operation, compensation or a reservation TTL with reconciliation is needed. If the operation is accepted but the worker dies, the reservation must remain bound to the operation so it is not wrongly reused.

### 11.3. Quota Usage and Budget Are Not the Same

Quotas can track **resource counts/CPU/storage**, whereas budgets track **incurred spending**, often with delayed billing data. Cost forecasts should not be used as the sole atomic check replacing technical quotas. You can combine:

- Hard quotas by resource.
- Budget caps by product/organization.
- Soft limits that warn when approaching thresholds.
- Approvals for quota increases.
- Confirmed cost allocation/sharing.

### 11.4. Avoid Double-Counting the Same Resource

If a resource belongs to the checkout product and the backend team, the organization can count **the same resource toward inherited quota levels** while counting it **only once per scope**. Never double-count simply because the catalog lists multiple team maintainers or shared-service dependencies. Prorating costs is a separate **allocation** problem.

## 12. Resources and Isolation Levels: Logical Tenancy Is Not Physical Isolation

A tenant is a logical governance unit, whereas deployment isolation has multiple levels.

| Isolation Level | Example | Advantages | What Still Must Be Controlled |
| --- | --- | --- | --- |
| Row-level / logical namespace | Tenant ID in operation DB/catalog | Cost-effective, easy to share infra | Query authorization, tenant filter, IDOR |
| Dedicated quota/pool | Worker pool or queue partition per tenant | Prevents noisy neighbors | Shared broker/database remains a SPOF |
| Kubernetes namespace | Namespace/RBAC/quota/network policy | Resource boundary within a cluster | Shared cluster API, nodes, and controllers |
| Dedicated cluster | Cluster per tier/product | Reduces cluster blast radius | Cost, shared network/control dependencies |
| Dedicated cloud account/project | Account per org/product/production | Clear IAM, billing, quotas, and lifecycle | Identity/cross-account management |
| Dedicated region | Region with data residency or DR | Location boundary | Consistency, cost, and global dependencies |
| Dedicated platform cell | API/workers/state partitioned by cell | Isolates control-plane load/failures | Shared identity/policy may remain common |

**The right isolation level depends on risk and cost.** Not every team needs a dedicated cluster; nor should sensitive resources from multiple organizations with different legal requirements share one account just for provisioning convenience.

### 12.1. Safety Boundaries Should Span All Layers

- **IDP API:** verify tenant access on every request; do not trust `tenantId` sent by the frontend.
- **Operation database:** scope every query/update by tenant and permissions; consider row-level security/tests.
- **Queue/workflow:** operations carry validated tenant context and guard against cross-tenant replay.
- **Git/provider adapters:** repositories, workspaces, and projects have explicit owner bindings.
- **IaC:** states/workspaces/credentials are appropriately partitioned; no uncontrolled shared state.
- **Kubernetes:** RBAC, network policies, quotas, secrets, and admission policies.
- **Cloud:** IAM account/project roles, tagging, and billing boundaries.
- **Observability:** logs, metrics, traces, and dashboards have tenant-scoped read permissions when containing sensitive data.

A UI filter bug that displays another tenant's resources is a privacy breach; a workflow using shared credentials can **modify** the wrong resources, causing far greater impact. **Defense in depth** is mandatory.

### 12.2. Noisy Neighbor

Tenant A creates thousands of operations and saturates the entire worker queue, preventing Tenant B from deploying. **Tenant-level quotas** prevent excessive resource creation but do not necessarily stop a **request flood**. Additional controls are needed:

- Rate limits by tenant/principal/action.
- Fair queue scheduling or partitioning.
- Worker concurrency caps by provider and environment.
- Connection pool budgets.
- Circuit breakers/backpressure for failing dependencies.
- Alerts on queue age, waiting operations, and share of capacity.

## 13. Identifiers and Binding Tenants to External Resources

After the IDP provisions resources via CI/CD, IaC, GitOps, or cloud, it must track **which tenant owns which resource** for decommissioning, auditing, and quota accounting.

### 13.1. Resource Binding

~~~json
{
  "logicalResourceId": "tnt-5f62/checkout-api/staging/postgres",
  "tenantId": "tnt-5f62",
  "serviceId": "checkout/checkout-api",
  "ownerTeamId": "team-checkout-backend",
  "environment": "staging",
  "provider": "cloud-database",
  "providerAccountRef": "acct-retail-staging",
  "externalResourceId": "db-734",
  "operationId": "op-452",
  "desiredState": "PRESENT",
  "lifecycleState": "PROVISIONING"
}
~~~

A resource binding needs a **stable logical ID**, external ID, provider/account/region, and source-of-truth/version. This is vital recovery data when a provider times out or a worker restarts. Never rely solely on resource names because names can collide across accounts/regions.

### 13.2. Tags/Labels Are Not Sole Proof of Ownership

A resource tagged with `tenantId` helps with inventory/chargeback, but if users have permission to edit tags, tags are insufficient to prove ownership. Combine:

- Audited IDP resource bindings.
- Policy-managed account/workspace ownership.
- Consistent tags/labels with admission or permission controls.
- Provider lookups by external ID and proper scope.
- Procedures for handling untagged resources or conflicting tags.

Never automatically **delete all resources missing tags**: they could be legacy infrastructure or resources undergoing migration. Before cleanup, prove ownership, retention, and actual status.

## 14. Self-Service APIs with Verified Tenant Context

For the portal, CLI, and automation to share capabilities, the IDP should expose an **API contract** that separates actor identity from tenant context in requests.

### 14.1. Service Creation Example

~~~http
POST /v1/tenants/tnt-5f62/services HTTP/1.1
Authorization: Bearer <verified-access-token>
Idempotency-Key: checkout-api-staging-v1
Content-Type: application/json

{
  "serviceName": "checkout-api",
  "ownerTeamId": "team-checkout-backend",
  "templateId": "http-api",
  "templateVersion": "2.3.0",
  "environment": "staging",
  "databaseProfile": "postgres-small"
}
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-452
Content-Type: application/json

{
  "operationId": "op-452",
  "tenantId": "tnt-5f62",
  "target": "checkout/checkout-api",
  "status": "PENDING",
  "statusUrl": "/v1/operations/op-452"
}
~~~

This is an **illustrative** API. The tenant ID in the URL only **selects the target** for backend verification; it does not grant permission. The backend must verify subject/team membership, tenant role grants, service ownership, policies, quotas, and provider resource limits.

### 14.2. Operation Identification

An idempotency key should be scoped by actor/client or tenant and action/target, along with a payload hash. If two channels submit the **same target resource** with different keys, a unique logical resource ID or conflict resolution is also needed. Do not use short global keys lacking tenant scope.

~~~json
{
  "operationId": "op-452",
  "tenantId": "tnt-5f62",
  "requestedBy": {
    "principalId": "user-741",
    "principalType": "human"
  },
  "target": {
    "serviceId": "checkout/checkout-api",
    "environment": "staging"
  },
  "status": "WAITING_EXTERNAL",
  "currentStep": "wait-database-ready",
  "policyVersion": "tenant-access-v7",
  "quotaReservationId": "res-883",
  "resourceRefs": ["tnt-5f62/checkout-api/staging/postgres"]
}
~~~

### 14.3. Every Read API Must Also Check Tenant Scope

Knowing an operation URL's ID does not mean every user can view it. You must:

- Authorize the tenant ID from the operation's authoritative record, not from a client-supplied `tenantId`.
- Check row-/field-level permissions for logs, provider IDs, and outputs.
- Prevent search/autocomplete/facet counts from leaking sensitive entities of other tenants.
- Return errors using a strategy that avoids leaking resource existence when required.
- Enforce pagination/filtering on the backend; hiding elements in the frontend is not a security boundary.

## 15. Service Catalog: Modeling Tenants, Owners, and Sharing Relationships

In an IDP, the service catalog is the surface that helps developers find resources and identify accountable owners. Because the tenant model affects permissions, the catalog must **not conflate roles**.

### 15.1. Suggested Entity

~~~yaml
# Sample catalog metadata, not a default schema for any specific product.
apiVersion: idp.example.internal/v1
kind: Service
metadata:
  id: checkout/checkout-api
  name: checkout-api
spec:
  tenantId: tnt-5f62
  owningTeamId: team-checkout-backend
  operatingTeams:
    - team-checkout-backend
    - team-shared-sre
  productId: product-checkout
  organizationId: org-retail
  repositoryRef: git/payments/checkout-api
  lifecycle: production
  dependsOn:
    - service/shared-event-bus
~~~

The catalog can hold a **projection** of tenant/team/product data, while membership and policy authorities may live in other systems. If the catalog importer lags, the backend must not rely on `ownerTeam` from a stale search index to authorize deleting a production database.

### 15.2. Effective Status and Freshness

If the checkout product just moved organizations from retail to digital, a migration window may exist during which:

- Authoritative metadata already reflects the new owner.
- The search index still shows the retail label.
- Policy grants have not yet been transferred.
- Cloud resources still reside in the retail account.
- Cost allocation has already started charging digital.

Interfaces should distinguish **metadata in transition**, **effective ownership**, and **resource placement**. Never assume editing a catalog field completes IAM/data migration.

## 16. Multi-Team Collaboration and Shared Resources

Many IDPs fail not because they lack policies, but because policies assume **each resource is used by only one team**. In practice, platforms have shared message brokers, Kafka topics, observability tenants, CI runners, networks, artifact registries, and internal APIs.

### 16.1. Three Questions for Shared Resources

1. **Who is the authoritative owner** allowed to change configuration, quotas, and lifecycle?
2. **Who are the consumers** and which actions are they permitted to perform?
3. **How are costs/quotas allocated**, especially when usage differs?

For example, `shared-event-bus` is owned by **core-platform** and used by the checkout and fulfillment products. Checkout may create topics within an approved namespace/tier, **not delete the cluster**. Cost centers may charge back by topic count/storage or simply show back proportionally; that is a financial decision and does not automatically confer infrastructure permissions.

### 16.2. Cross-Tenant Access Is a Conditional Grant

A grant model can include:

~~~yaml
# Illustrative resource sharing grant.
share:
  resourceId: service/shared-event-bus
  owningTenantId: tnt-platform-core
  consumingTenantId: tnt-5f62
  allowedActions:
    - topic.create
    - topic.read
  constraints:
    topicPrefix: checkout-
    maxTopics: 20
    environment: staging
  approvedBy: platform-resource-owner
  expiresAt: "2027-03-01T00:00:00Z"
~~~

Do not permit cross-tenant operations merely because service A declares **dependsOn** service B. A dependency is an **architectural relationship**, whereas a permission is a **controlled grant**.

### 16.3. Shared Support Teams

A `shared-SRE` team may hold permissions to:

- View health/incidents across multiple products.
- Perform rollbacks or read deployment logs within an assigned scope.
- Not view business data or production secrets unless explicitly authorized.
- Use operator actions with auditing, reasons, and expiration.

This is why **scoped principal-to-tenant grants** are needed, rather than simply matching `user.team == resource.ownerTeam`.

## 17. Delegated Administration: Autonomy Without Breaking Guardrails

A central platform team cannot approve every minor resource for hundreds of teams. The tenant model should support **delegated administration**.

### 17.1. Permissions That Can Be Delegated

A product `tenant-admin` may be allowed to:

- Invite or grant developer roles within the product according to the identity source.
- Choose templates/profiles from the organization allowlist.
- Allocate product quotas to subordinate teams.
- Set approved default labels/cost centers.
- Approve certain staging or non-sensitive actions.
- View product usage, audits, and operations.
- Initiate service ownership transfers via formal workflows.

But must not be allowed to:

- Relax data residency or waive organization encryption requirements.
- Grant themselves platform super-admin rights.
- Raise quotas above parent limits or cloud budgets without approval.
- Move another product's production resources into their own tenant by editing `tenantId`.
- Read secrets or customer data outside their scope.
- Delete audits or tamper with policy decision history.

### 17.2. Bounded Delegation

Every delegated permission needs a **scope, allowed actions, constraints, issuer, expiry, and audit**. You can design child permissions to be a **subset** of what the delegating admin is authorized to delegate, while never violating parent guardrails. Do not grant tenant-admins permission to modify the global policy engine by default.

## 18. Tenant Lifecycle: Onboarding, Suspension, Transfer, and Deletion

A tenant is not merely created once. It can change owners, merge/split, be suspended, or reach end-of-life when a product retires.

### 18.1. Recommended Lifecycle States

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> ACTIVE: Approved + provisioned
    REQUESTED --> REJECTED: Policy denied
    ACTIVE --> SUSPENDED: Policy or incident
    SUSPENDED --> ACTIVE: Revalidated
    ACTIVE --> DECOMMISSIONING: Retirement approved
    SUSPENDED --> DECOMMISSIONING: Retirement approved
    DECOMMISSIONING --> ARCHIVED: Resources verified and retention handled
    ARCHIVED --> [*]
    REJECTED --> [*]
~~~

These states are **logical suggestions**; implementations may vary. More important than state names is the **contract defining which actions are allowed/disallowed**.

### 18.2. Onboarding

When creating a new tenant:

1. Select the tenant kind and parent from the authoritative source.
2. Verify the requesting person/department and cost center.
3. Approve the product/team owner, support contacts, and escalation paths.
4. Attach baseline policies, quotas/budgets, and environment profiles.
5. Configure role grants with expiry/reviews.
6. Provision resource scopes such as a Git org/project, cloud account, or namespace if needed.
7. Enable templates/catalog items and provide documentation.
8. Test a small self-service action with policy and audit checks.
9. Record the immutable tenant ID, contacts, and lifecycle status.

### 18.3. Suspending a Tenant

A tenant may be suspended due to budget overruns, a security incident, or unapproved ownership changes. Suspension must define:

- Which **write actions** stop: create, deploy, delete?
- Are catalog/operation reads still allowed?
- Does the running runtime continue, and are there other restrictions?
- Will already accepted workflows pause, cancel, or complete safely?
- Who can reactivate it and what evidence is required?
- How do TTL cleanup and retention continue to operate?

Do not turn suspension into unconditional resource deletion. Halting provisioning permissions differs from shutting down production applications.

### 18.4. Decommissioning

Before archiving a tenant:

- Inventory services, repos, DBs, cloud resources, secrets, active operations, and costs/quotas.
- Verify ownership and dependencies from other tenants.
- Transfer shared resources still in use.
- Apply backup/retention procedures, deletion approvals, and compliance checks as needed.
- Clean up provider resources with proof, rather than merely deleting catalog entities.
- Revoke grants/tokens, close quota reservations, and update billing and audits.
- Retain minimum history per retention policy, and avoid reusing old tenant IDs.

## 19. Team Reorganization or Product Transfer: The Migration Problem

A **team-based** tenant model experiences churn when a team splits in two or merges. A **product-based** tenant is usually more stable when team membership changes, though if the product changes organizations/cost centers, migration is still required.

### 19.1. Distinguishing Four Types of Change

| Change | Is Tenant Migration Needed? | Actions Required |
| --- | --- | --- |
| Developer moves from team A to B | Usually no | Revoke/grant memberships and grants |
| Team takes over a service in the same product tenant | Not necessarily | Update maintainer, on-call, repo ownership, and audit |
| Service moves from product X to Y | Possibly yes | Ownership, policies/quotas, resource bindings, costs, and approvals |
| Product changes organization | May change parent or tenant boundary | Legal/budget/data residency/IAM and account placement |
| Team is renamed | Never change immutable tenant ID | Update slug/display name and aliases |
| Tenant split for compliance requirements | Usually requires strict migration | Data/resources/secrets/access and cutover |

### 19.2. Migration Is More Than Editing `tenantId`

If a resource resides in a cloud account owned by the old organization, changing `tenantId` in the catalog **does not move the database** and **does not change IAM permissions**. A migration workflow requires:

1. Full inventory of resources, provider scopes, secrets, operations, and dependencies.
2. Assessment of data residency, encryption, ownership, downtime, and risks.
3. Approval of the new tenant model, grants, quotas/budgets, and parent policies.
4. Creation of a **migration plan** for Git, CI/CD, IaC state, GitOps, cloud IAM, and resource IDs.
5. Recording the handover state so two workflows do not modify the resource concurrently.
6. Moving or transferring ownership using provider-supported mechanisms.
7. Verifying readiness, permissions, quotas, costs, and audits at the destination.
8. Revoking old permissions upon completion per policy.
9. Reconciling catalog/indices and preserving aliases/old tenant history.
10. Having appropriate rollback/compensation, especially for databases holding real data.

### 19.3. Caution with Data-Bearing Resource Changes

A production managed database often cannot switch accounts or regions simply by renaming. Data copying, replication, credential rotation, networking, and cutover must be evaluated. **Tenant migration** must be treated as a controlled workflow, not an arbitrary field edit.

## 20. Multi-Tenant Incidents and Blast Radius

The tenant model also dictates **blast radius**. Shared permissions, quotas, and worker pools can let one team affect the entire platform.

| Incident | If Tenant Boundary Is Weak | Mitigation |
| --- | --- | --- |
| Team A creates thousands of previews | Queues and cloud quotas for all teams are exhausted | Quotas/rate limits by team/product, fair scheduling |
| Bot token leaked | Grants access across multiple products/production | Workload identity scoped by repo/tenant/environment |
| Admin breaks a global policy | Every product loses access or becomes over-privileged | Hierarchical policy guardrails, canary/version pinning |
| Resource tagged with wrong tenant | Billing and cleanup target the wrong tenant | Resource binding authority + provider lookup |
| Query API forgets tenant filter | Metadata/logs leaked across tenants | Backend AuthZ, row/field filtering, and tests |
| Provider 429 on a cloud account | Multiple tenants sharing the account experience delays | Provider/account bulkheads, backoff, capacity budgets |
| Team deletes shared DB | Multiple products go down | Explicit owner, deletion approval, dependency analysis |
| Parent tenant suspended | Child tenants affected ambiguously | Clear inheritance and runtime policy semantics |
| Incomplete tenant migration | Permissions/costs/resources mismatched | Migration state machine, reconciliation, audit |

### 20.1. Cells and Namespaces Do Not Replace Policies

A team with its own namespace but a shared CI runner holding cluster-admin permissions still has a wide blast radius if credentials are compromised. An organization with a separate cloud account but an IDP search API missing authz can still leak metadata. **Technical boundaries and governance boundaries must complement each other.**

### 20.2. Selecting Isolation by Risk

Ephemeral sandbox resources can tolerate a shared worker pool with tight quotas. Production databases holding sensitive data may require dedicated accounts, credentials, and approvals. Crucially, **the same tenant model can map to different isolation levels depending on resource type and environment**, rather than forcing one physical rule on everything.

## 21. Source of Truth, Projections, and Tenant Context Consistency

An IDP typically reads tenant metadata from multiple sources: organization directory, team membership, product registry, service catalog, cost ledger, and cloud inventory. **Authoritative data** must be separated from UI projections.

| Attribute | Suggested Source of Truth | IDP Projection | Consequence If Stale |
| --- | --- | --- | --- |
| Organization/product structure | Designated org/product governance registry | Tenant hierarchy view | Wrong parent policy or costs |
| Team membership | Identity directory | My teams list | Risk of granting stale access |
| Tenant grants | IAM/access-grant registry | Tenant role overview | Revoked permissions not yet reflected |
| Service tenant ownership | Catalog metadata authority / resource registry | Service detail/search | Owner and resource scope shown wrongly |
| Quota reservation | Transactional quota ledger | Quota dashboard | Limit exceeded if dashboard used for decisions |
| Cloud external resource state | Provider management API | Resource status widget | Duplicate creation or wrong cleanup |
| Cost actuals | Billing/cost source | Cost chart | Delayed figures, not real-time |
| Operation history | IDP operation store | Timeline | Developer unaware whether action actually ran |

**Never use stale projections for actions with sensitive side effects.** Search indices may lag; the backend must still verify tenant permissions/quotas against authoritative sources. For newly created operations, the status API should read from the authoritative store or guarantee read-your-writes, without waiting on a catalog importer.

### 21.1. Provenance and Revision

A policy decision can be audited with:

- Subject and verified membership at evaluation time.
- Tenant ID, parent lineage, and version.
- Resource logical ID, environment, and action.
- Policy version, effective constraints, and reason.
- Quota reservation ID and usage snapshot.
- Approval reference, issuer, and validity.
- Timestamp and correlation/operation ID.

If a parent policy changes while a workflow is in flight, there must be a rule for **re-evaluation** before steps with sensitive side effects.

## 22. Measuring Tenant Model Effectiveness as a Product

The goal is not merely generating many tenant IDs, but enabling developers to self-serve quickly **within safe and fair boundaries**.

| Metric | Question |
| --- | --- |
| Tenant onboarding lead time | How long does a new product/team take to start using the IDP? |
| Time-to-first-deploy | How fast can a new member deploy their first service? |
| Quota denial/review rate | Are guardrails too strict or are resources genuinely scarce? |
| Quota overrun/incidents | Are quota invariants holding? |
| Cross-tenant access violations | Are there cross-tenant leaks or unauthorized actions? |
| Resource ownership completeness | How many resources lack an identified owner/tenant? |
| Cost attribution coverage | What share of costs is accurately attributed to tenants/cost centers? |
| Noisy-neighbor impact | To what extent does one tenant delay another tenant's operations? |
| Tenant migration duration | Are ownership transfers/reorgs difficult or error-prone? |
| Shared-resource approval time | Are teams slowed down when requesting shared resources? |
| Submit-to-ready by tenant | Which golden path or tenant is lagging? |
| Policy-related support tickets | Do users understand permissions and how to request quota increases? |
| Authorization latency | Does multi-level authorization slow the API down too much? |
| Stale-membership denials/allowances | Are permissions updated promptly after team transfers? |

### 22.1. Do Not Punish Teams Based on Telemetry Alone

Quota and cost dashboards should help teams make decisions and submit valid increase requests. Measuring denials without distinguishing **valid policy denials**, **policy service errors**, and **lack of provider capacity** can lead the platform team to optimize the wrong thing.

### 22.2. Setting Tenant-Scoped SLOs

Illustrative examples:

- 95% of valid staging preview creation operations reach Ready within an agreed timeframe, measured by product tenant.
- 99% of role grant changes are reflected in the authorization path within a defined freshness bound.
- Zero create operations are accepted when the quota ledger cannot consistently hold a reservation.
- Other tenants are not impacted beyond threshold when one tenant sends burst requests.

Thresholds must be chosen from operational data, organizational needs, and capabilities; **there is no single default SLO applicable to every IDP**.

## 23. Common Pitfalls When Choosing a Tenancy Unit

### 23.1. Using Team Name as an Immutable Tenant ID

When a team is renamed, resources under the same name may be treated as a new tenant or orphaned. **Solution:** immutable tenant IDs, separate display names and aliases, and controlled migration.

### 23.2. Equating Tenant = Namespace and Assuming Safety

A namespace alone does not solve cloud account IAM, secrets, CI runners, database state, row-level access, or billing. **Solution:** end-to-end isolation by capability, resource type, and environment.

### 23.3. Giving Every Product Tenant Member Admin Rights

A product spans multiple teams; not everyone should deploy to production or delete databases. **Solution:** RBAC + ABAC, resource scoping, approvals, and least privilege.

### 23.4. Letting Clients Choose `tenantId` and Blindly Trusting It

A user modifies a request to send another `tenantId`, and a privileged workflow executes it. This is a **cross-tenant authorization bypass** risk. **Solution:** verify actor→tenant grants, service→tenant ownership, and targets on the backend.

### 23.5. Treating Quota as Just a Dashboard Number

Two operations both read remaining quota as 1 and both create resources. **Solution:** atomic reservations and audits across parent/product/team.

### 23.6. Charging Quotas/Costs by Team Maintainers

A shared service with multiple maintainers gets double-counted or lacks a clear payer. **Solution:** separate authoritative resource owners and cost allocation policies from operating teams.

### 23.7. Using Catalog Membership Cache as IAM Authority

A user's permissions were revoked, yet the search read model has not updated. **Solution:** backend rechecks directory/grants at a freshness level suitable for sensitive actions.

### 23.8. Moving a Service by Editing Only `tenantId`

IaC state, cloud accounts, secrets, quotas, and GitOps remain in the old tenant. **Solution:** controlled migration workflows, inventory, and verification.

### 23.9. One Global Policy/Credential for All Tenants

A faulty change or leaked token causes an organization-wide blast radius. **Solution:** segmented permissions/cells/accounts, versioning, and canary policy rollouts.

### 23.10. Letting Cross-Team Dependencies Grant Write Rights

Service A calling API B does not mean Team A can delete B's database. **Solution:** explicit resource-sharing grants and endpoint-level authorization.

### 23.11. Suspending a Tenant Means Immediately Deleting All Resources

Halting new provisioning differs from destroying runtimes and data. **Solution:** clear lifecycle states, retention/backups, and destruction approvals.

## 24. Design Exercise: One Organization, Three Products, and Six Teams

**Context:** **Northstar Retail** operates an IDP for three products:

- **Checkout:** teams `checkout-api` and `checkout-web`.
- **Fulfillment:** teams `fulfillment-core` and `logistics-data`.
- **Customer Insights:** teams `analytics-platform` and `recommendations`.

Additionally, a `shared-sre` team supports production across all three products. A `data-platform` team owns a managed Kafka cluster used by both Checkout and Fulfillment. The organization has two cloud accounts (production and staging); each product has its own budget, while the organization enforces shared region/data protection limits.

New requirements:

1. Each team gets at most three active preview environments.
2. Each product has its own PostgreSQL budget and quota.
3. Every production database must have encryption, backups, and deployment approvals.
4. Team `checkout-web` can view the status of `checkout-api` but cannot delete `checkout-api`'s DB.
5. `Shared-SRE` can roll back certain production workloads under explicit grants.
6. `Data-platform` owns Kafka; consumers can create topics within granted quotas, not delete the cluster.
7. When a team is renamed or a person switches teams, resources do not lose ownership.
8. Product Fulfillment might move to a different organization next year.

### 24.1. Tasks

1. Choose the default tenant: team, product, or organization; justify based on governance and lifecycle.
2. Design the **tenant hierarchy + team membership + resource-sharing graph**.
3. Define **immutable tenant IDs**, owner teams, and cost centers for each service.
4. Draft suggested policies for developer, maintainer, product-admin, shared-SRE, and Kafka consumer.
5. Define parent guardrails for regions, encryption, and backups.
6. Design quota reservations across **org/product/team** and how to prevent concurrent requests from exceeding quotas.
7. Specify how tenants map to cloud accounts/clusters/namespaces in staging and production.
8. Show how the service catalog distinguishes product, owner team, operating team, and dependencies.
9. Design a staging database creation API where `tenantId` in the URL does not self-grant permissions.
10. Explain what happens when a `checkout-api` developer transfers to `logistics-data`.
11. Build a migration plan for Fulfillment if it moves organizations while running production DBs and GitOps deployments.
12. Choose telemetry to detect noisy neighbors, orphan resources, and cross-tenant permission errors.

### 24.2. Reference Solution

You can choose **product as the default tenant**, with organization as the policy/quota parent and team as the principal/owner:

- Checkout, Fulfillment, and Customer Insights each have an immutable tenant ID.
- Team membership is verified via the directory; role grants determine actions by product/environment/service.
- Product-admin has delegated permissions within organization guardrails and cannot relax data residency or delete audit logs.
- Preview quotas apply by team and product, PostgreSQL quotas by product; the organization enforces overall caps and cost policies.
- Resource bindings record tenant ID, owner team, environment, account, logical ID, and external ID.
- Shared-SRE holds grants on specific resources/actions, without default admin rights across all tenants.
- Kafka has `data-platform` as its owning tenant; Checkout/Fulfillment only hold grants to create topics within scoped usage quotas.
- The IDP verifies permissions and reserves quotas atomically before persisting operations, and workers use scoped service identities.
- When a person changes teams, permissions are re-evaluated from the directory; **the service's tenant does not change** just because an individual leaves a team.
- When Fulfillment changes organizations, run a migration workflow covering policies, grants, costs, accounts/IaC/GitOps, secrets, data residency, and audits — not merely editing the parent ID.

### 24.3. Stress-Testing the Model with Critical Questions

- If `checkout-web` can read `checkout-api`'s health, is there any path that accidentally exposes secrets?
- If two teams compete for the last preview slot, does the ledger enforce all parent constraints?
- If the Kafka cluster is deleted by `data-platform`, does the system detect dependent consumers?
- If Fulfillment moves organizations, do existing cloud resources violate new region/data policies?
- If a team is renamed, do tenant IDs and resource bindings remain stable?
- If an organization-level policy breaks, how many products are affected and are canary/rollback mechanisms available?

A design that only handles happy paths without answering these questions is not ready for production.

## 25. Checklist for Choosing a Tenant Model for a Real-World IDP

Before rolling out tenancy or onboarding additional teams/products, review:

1. **Primary unit:** Is the default tenant a team, product, or organization, and why?
2. **Permission boundaries:** Are users granted rights on tenants, services, or environments from an authoritative source?
3. **Immutable IDs:** Are tenant IDs independent of display names, slugs, and org charts?
4. **Hierarchy:** Do parents enforce guardrails/quotas, and are many-to-many relationships modeled separately?
5. **Ownership:** Are service owners, product owners, operators, and cost centers properly separated?
6. **Data authority:** Which source owns which attributes across directory, tenant registry, catalog, quota ledger, and providers?
7. **Policy evaluation:** Are actor/tenant/target verified and decisions/versions/reasons logged?
8. **Inheritance:** To what extent can children tighten/relax rules, and do exceptions have approvals and expirations?
9. **Quotas:** Are parent/product/team limits consistently enforced under concurrent requests?
10. **Isolation:** Are IAM, namespaces, accounts, storage, CI runners, IaC state, secrets, and logs matched to risk?
11. **Cross-team:** Are shared resources, delegated admins, and operator grants explicitly scoped?
12. **Self-service API:** Do portal, CLI, and CI bots share the same guardrails and idempotency?
13. **Resource binding:** Are logical/external IDs, owners, and lifecycles durably stored?
14. **Access review:** Are permissions promptly revoked when someone leaves a team/tenant?
15. **Reorganization:** Are tenant splits/merges/migrations planned without losing resources/data?
16. **Suspension/deletion:** Do runtime, retention, approval, and cleanup have clear semantics?
17. **Security testing:** Have cross-tenant read/write, IDOR, forged `tenantId`, and privilege escalation been tested?
18. **Noisy neighbor:** Are rate limits, queue/cell isolation, and tenant capacity monitored?
19. **Cost:** Do allocation, showback, and budgeting avoid automatically granting admin rights?
20. **DevEx:** Are tenant onboarding, time-to-ready, policy friction, and support tickets measured?
21. **Audit:** Does every operation link actor, tenant, resource, policy, quota, and provider references?
22. **Change governance:** Do global/parent policy changes have versioning, canaries, rollbacks, and owners?

## 26. Summary

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, choosing the platform tenancy unit is a foundational decision for **multi-team policies**. A **team tenant** is simple when teams are autonomous and own resources directly; a **product tenant** fits when multiple teams build a product with a shared lifecycle, quotas, and costs; an **organization tenant** is useful when governance, legal, data, and budget separation are needed at a higher unit level. A hybrid model can use **organization as parent**, **product as operational tenant**, and **team as principal/owner** via grants, provided boundaries are clearly published.

A reliable design progresses from **choosing scope by permissions and lifecycle → issuing immutable tenant IDs → separating tenant, owner, operator, and cost center → defining policy inheritance, quotas, and isolation → enforcing permissions at backend/providers → storing resource bindings and audits → managing sharing, reorganization, and decommissioning under control**.

When done right, an IDP enables teams to self-create services, provision resources, and deploy via golden paths while **containing blast radius, preventing cross-tenant access, transparently allocating quotas/costs, and preserving ownership accountability even when team structures change** — forming the basis for multi-team policies that are both secure and genuinely self-service for developers.
