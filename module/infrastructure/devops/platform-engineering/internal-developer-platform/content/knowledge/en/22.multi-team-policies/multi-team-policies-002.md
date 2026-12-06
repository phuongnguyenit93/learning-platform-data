# Isolating Resources, Data, and Permissions Across Teams

## 1. Why Is Multi-Team Isolation a Core IDP Capability?

An **Internal Developer Platform (IDP)** is an internal product that helps developers self-create services, provision resources, and deploy via **golden paths**. When serving just one pilot team, many operations seem simple: everyone shares a cluster, views the same resource list, uses one CI runner, and relies on one administrative service account. When the IDP serves dozens or hundreds of teams, that design becomes a source of risk.

For example, a developer on the **checkout** team creates a staging PostgreSQL database from the portal. The **fulfillment** team also uses the IDP on the same Kubernetes cluster and cloud account. Failures that can occur include:

- Checkout views fulfillment's logs or secrets because a query API omits tenant filtering.
- A worker running with cloud admin credentials deletes a database outside the requesting team.
- Kubernetes namespaces are separated, yet missing network policies allow pods to connect directly to another team's internal services.
- An untrusted CI job reads another team's production deployment token.
- Operations share one queue; checkout runs thousands of previews, blocking fulfillment from deploying.
- Terraform state for multiple teams is stored together, so one module or state lock affects many resources.
- The service catalog lists the correct owner, but the delete action relies on a client-supplied `ownerTeam`.
- A shared resource like a message broker is owned by one team, while consumer teams hold cluster-wide admin privileges.

Therefore, in the **Multi-Team Policies** chapter of the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, the question is not just "which team owns the service?", but **"what can one team read, modify, congest, or damage outside its granted scope?"**

This lesson focuses on three related yet non-equivalent forms of isolation:

1. **Resource isolation:** scopes for compute, network, namespaces, cloud accounts, IaC state, runners, quotas, and resource lifecycles.
2. **Data isolation:** partitioning of business data, catalog, operations, logs, secrets, object storage, caches, and search indices.
3. **Authorization/identity isolation:** who can read, create, update, delete, deploy, approve, or operate resources within which tenant scope.

The goal is to **prevent unauthorized access, limit blast radius, and reduce noisy-neighbor impact**, while keeping the self-service experience streamlined and cost-effective.

> **Principle:** Team names, tenant IDs, namespaces, repositories, and cloud accounts are **distinct layers of identity and boundaries**. You cannot conclude a system is "isolated" merely because resources carry a tenant label or sit in separate namespaces.

## 2. Start with Protection Goals and a Threat Model

Before choosing dedicated Kubernetes clusters or separate database schemas, identify **assets, actors, potential abuse paths, and consequences**.

### 2.1. Assets to Protect

| Asset | Examples | Risk If Boundaries Are Crossed |
| --- | --- | --- |
| Infrastructure resources | DBs, VPCs, node pools, object buckets | Unauthorized deletion/modification, cost spikes, downtime |
| Application data | Customer profiles, orders, transactions | Cross-product data leakage or tampering |
| IDP metadata | Service owners, repos, dependencies, resource IDs | Exposure of internal topology and org info |
| Operation history | Who created/deleted what, approvals, partial outputs | Activity leakage, re-running jobs under wrong owner |
| Secrets and credentials | API keys, workload tokens, DB passwords | Compromise of another team's resources |
| CI/CD and IaC | Artifacts, deployment configs, state | Supply-chain compromise, mis-deployments |
| Network and APIs | Service endpoints, management plane | Cross-access, lateral movement |
| Shared capacity | Queues, workers, provider quotas, registries | Noisy neighbor halting other teams' operations |
| Audit and billing | Approvals, cost centers, usage attribution | Inability to investigate and misallocated costs |

### 2.2. Actors in the Threat Model

- **Legitimate team developer:** may accidentally or intentionally submit another `tenantId`, calling APIs directly instead of using the portal.
- **CI bot/service account:** runs automatically and can be abused via untrusted repositories or pull requests.
- **IDP workflow worker:** holds higher technical privileges than developers to provision resources, but must act strictly within scope.
- **Tenant admin:** manages a product/team but must not escalate privileges to the organization level.
- **Platform operator/SRE:** may support multiple teams, subject to explicit grants and auditing.
- **Providers/controllers:** cloud APIs, Kubernetes, GitOps, and IaC each have their own IAM models.
- **External dependencies:** SaaS services/webhooks may fail, send stale data, or be spoofed.

A critical trust boundary is **where users supply `tenantId`, `teamId`, `resourceId`, or `environment`**. These values only select a target; the backend must **verify permissions against authoritative sources**, never trusting client-supplied scope.

### 2.3. Three Protection Axes

**Confidentiality:** unauthorized principals cannot view another team's data, including via search snippets, logs, metrics, or verbose errors.

**Integrity:** a request or workflow from Tenant A cannot modify/delete Tenant B's resources; policies, quotas, and lifecycles cannot be altered outside authorized scope.

**Availability:** failures or heavy load from A must not consume resources to the point of halting B beyond agreed limits.

These three axes may require different solutions. Namespace RBAC may protect integrity at the Kubernetes API, yet it does not prevent A from exhausting cloud quotas or reading data from an unfiltered search index.

## 3. Tenant Context: The Common Thread Across All Layers

A multi-team IDP needs a **verified tenant context** flowing consistently from the API to workflows, adapters, and resource management systems.

### 3.1. A Standardized Context Model

~~~json
{
  "principal": {
    "id": "user-741",
    "kind": "human",
    "authenticatedBy": "company-identity"
  },
  "tenant": {
    "id": "tnt-checkout",
    "kind": "product",
    "organizationId": "org-retail"
  },
  "resource": {
    "logicalId": "tnt-checkout/checkout-api/staging/postgres",
    "ownerTeamId": "team-checkout-backend",
    "environment": "staging",
    "kind": "ManagedPostgres"
  },
  "action": "database.create",
  "contextVersion": "tenant-context-v3",
  "policyVersion": "tenant-guardrails-v7"
}
~~~

This is an **internal structural example**, not an actual JWT or API payload. The tenant ID should be a **persistent identifier**, not hardcoded to a mutable display name.

### 3.2. How to Construct Context Properly

1. Authenticate the user or workload using an appropriate identity provider.
2. Retrieve memberships, role grants, and org/product relationships from authoritative sources.
3. Treat caller-supplied tenant/target **as a request**, not as proof of authorization.
4. Verify the chain **principal → tenant → service/resource → action/environment**.
5. Apply policies, quotas, approvals, and additional obligations.
6. Persist the operation with **validated tenant context**, policy version, and logical resource ID.
7. When a worker executes, use the stored context alongside appropriate **recheck** logic before sensitive steps.
8. Adapters must verify tenant/account/resource bindings before calling target systems.

### 3.3. Preventing Tenant Context Spoofing

Never let clients freely edit a header like `X-Tenant-Id` and use it directly as a database filter or cloud credential scope. If a tenant selection header exists, validate it against tokens/ACLs on the backend. For service-to-service calls, propagate identity and context **over trusted channels** with audience, scope, and anti-spoofing protections.

If a workflow consumes queue messages containing a `tenantId` field, the queue message is **not inherently trustworthy** either. Workers should look up the confirmed operation from a durable source and verify state and bindings rather than acting solely on unverified event payloads.

### 3.4. Distinguishing Action Tenant from Target Resource Tenant

An admin granted access to two products may send operations to either `checkout` or `fulfillment`. Thus, the system must not assume a "user's default tenant" scopes every request. Every action must resolve the **tenant owning the target** and authorize against that specific target.

## 4. Multi-Layer Map of Isolation

~~~mermaid
flowchart TB
    DevA["Developer team A"] --> API["IDP API + authenticated tenant context"]
    DevB["Developer team B"] --> API
    API --> Policy["Policy / AuthZ / quota reservation"]
    Policy --> Op["Operation store with tenant-scoped access"]
    Op --> Queues["Tenant-aware queue / scheduler"]
    Queues --> Workers["Workers with bounded provider identities"]
    Workers --> CloudA["Tenant A cloud account / resources"]
    Workers --> CloudB["Tenant B cloud account / resources"]
    Workers --> Cluster["Kubernetes cluster or cells"]
    subgraph Data["Data and secrets boundaries"]
        Dba["Tenant A data / secrets"]
        Dbb["Tenant B data / secrets"]
    end
    CloudA --> Dba
    CloudB --> Dbb
    Cluster --> NsA["Namespace A + RBAC + network/quotas"]
    Cluster --> NsB["Namespace B + RBAC + network/quotas"]
    NsA --> Dba
    NsB --> Dbb
    Audit["Audit, inventory, telemetry by verified tenant"] -.-> API
    Audit -.-> Workers
~~~

This diagram only illustrates layered controls. Two tenants can share a cluster or database if risk permits and proper safeguards exist. **Drawing two separate boxes does not make them independent failure domains**: they may still share control planes, storage, cloud account quotas, or credentials.

### 4.1. Layers to Review

| Layer | Core Control | Typical Failure |
| --- | --- | --- |
| Portal/CLI/CI | Authenticated principal, do not trust forms | Hiding a button while backend still permits it |
| Self-service API | Tenant + target AuthZ, schema, idempotency | IDOR via operation/resource ID |
| Policy/quotas | Hierarchy, atomic reservation | Two teams concurrently exceeding quota |
| Operation DB | Row/field security, audit | Queries missing tenant filter |
| Queue/worker | Tenant scope, lease, fair scheduling | Worker processes another tenant's job |
| IaC/cloud adapter | Account/workspace/IAM boundaries | Single admin token managing all tenants |
| Kubernetes/GitOps | RBAC, namespaces, admission, network policy | Separate namespaces yet cross-pod access |
| Data stores | DB tenant partition/RLS, buckets, caches | Team A's data appearing in Team B |
| Secrets | Paths, encryption, runtime identity | CI token reading production secrets |
| Observability/catalog | Field permissions, query scoping | Search and logs leaking metadata |

## 5. Classifying Isolation Levels Before Choosing Technology

You can apply a spectrum from **logical** to **physical** isolation.

| Level | Model | What You Gain | What It Does Not Automatically Provide |
| --- | --- | --- | --- |
| L1 | Shared system, `tenantId` on records | Low cost; easy sharing | Protection against query bugs, noisy neighbors |
| L2 | Per-tenant policy + RBAC/ABAC + quotas | Action permissions and resource caps | DB/cluster data isolation if unenforced |
| L3 | Per-tenant namespace/schema/queue partition | Narrower management scope | Shared cluster/broker/DB remains a failure domain |
| L4 | Dedicated DB, worker pool, cloud project, or account | Stronger perf/permission/billing isolation | Shared IAM, DNS, control plane, rollout |
| L5 | Independent cluster/cell/region by security tier | Major blast-radius containment | Global config errors, shared org policies |
| L6 | Dedicated org/legal boundary with strict governance | Meets specialized compliance requirements | High cost/complexity, cross-boundary integration |

This is an **internal comparison framework**, not a mandatory standard. A higher level is not automatically "better" if IAM, data, and operation designs are flawed. Choices should rely on:

- Data sensitivity and compliance requirements.
- Team autonomy, scale, and workload characteristics.
- Risk of production modification/deletion, customer impact, and legal boundaries.
- Need for resource sharing.
- Operational cost, onboarding speed, and self-service capability.
- RTO/RPO, recovery capability, and blast-radius containment goals.

A real-world IDP often combines levels: a shared-infra read catalog, cluster-shared staging namespaces, production databases in separate accounts, and workload-scoped secret managers.

## 6. Action Authorization: RBAC, ABAC, and Ownership Relationships

### 6.1. Role-Based Access Control (RBAC)

A baseline set of roles:

- **Viewer:** views permitted metadata and status.
- **Developer:** creates dev/staging resources within allowed profiles and quotas.
- **Maintainer:** manages releases/specific services within scope.
- **Tenant administrator:** manages internal tenant grants/quotas under parent guardrails.
- **Platform operator:** investigates/operates assigned resources.
- **Approver:** approves specific actions, without automatically holding rights to create or read secrets.

**Role names are only suggestions.** What matters is binding roles to **tenant, resource, and action scopes**, rather than treating them as global labels.

### 6.2. ABAC and ReBAC Add Precision

**Attribute-Based Access Control (ABAC)** evaluates environment, profile, data sensitivity, classification, expiry, and approval. **Relationship-Based Access Control (ReBAC)** expresses `member-of-team`, `owns-service`, `operates-resource`, or `has-grant-to-tenant`.

For example, a user may create a staging PostgreSQL database when:

- They are a verified member of a team granted access to the tenant.
- The target service belongs to the authorized tenant.
- The profile is on the staging allowlist.
- The parent organization does not prohibit that region/resource kind.
- Quota reservation has capacity.
- No deny rule or incident freeze is active.

### 6.3. Standardized Decision

~~~json
{
  "input": {
    "principalId": "user-741",
    "tenantId": "tnt-checkout",
    "action": "database.create",
    "resourceId": "tnt-checkout/checkout-api/staging/postgres",
    "environment": "staging",
    "profile": "postgres-small"
  },
  "result": {
    "decision": "PERMIT",
    "policyVersion": "tenant-guardrails-v7",
    "reason": "OWNER_ROLE_PROFILE_ALLOWED",
    "obligations": ["RESERVE_QUOTA", "TAG_TENANT", "AUDIT_OPERATION"]
  }
}
~~~

This example is not the direct output of any specific policy engine. In real deployments, subject/membership inputs must be verified by the backend, never accepted as self-asserted JSON from a browser.

### 6.4. Where Policies Are Enforced

- **API ingress:** blocks cross-tenant requests before creating operations.
- **Workflow steps:** re-verifies permissions/approvals if jobs wait; validates resource bindings.
- **Adapter/provider IAM:** technical enforcement directly inside cloud/Kubernetes/Git.
- **Read APIs:** checks read permissions on operations, resource links, logs, and data.
- **Deletion:** checks retention, ownership, and destructive-action approvals.

A rule existing only in the portal frontend **is not a security mechanism**. CI automation and CLI tools must pass through the same policy boundaries via the self-service API.

## 7. Avoiding Confused Deputy: High-Privilege Workers Must Not Act Out of Scope

A **confused deputy** occurs when a highly privileged component is tricked by a lower-privileged caller into exercising its authority on an unauthorized target.

For example, a workflow worker holds rights to create/delete DBs across all cloud accounts. A caller from the `checkout` tenant sends a payload containing `fulfillment`'s `externalResourceId`; the worker trusts the ID and deletes that resource.

### 7.1. Control Layers

1. API verifies **actor → tenant → target** permissions.
2. Operation persists tenant context, logical resource ID, and policy decision with integrity.
3. Worker fetches resource bindings from a trusted store, never accepting arbitrary client-supplied external IDs as authorization to delete.
4. Provider adapter cross-checks **account, region, owner, and resource tags/bindings**.
5. Worker IAM roles have bounded scope; production and staging should be separated where needed.
6. Delete/permission-change actions require approval/retention rules and auditing.
7. If bindings conflict or ownership cannot be verified, halt safely for investigation.

### 7.2. Pre-Delete Check Pseudocode Example

~~~ts
type DeleteRequest = {
  tenantId: string;
  logicalResourceId: string;
};

async function requestDelete(actor: VerifiedActor, input: DeleteRequest) {
  const resource = await resourceRegistry.get(input.logicalResourceId);

  if (!resource || resource.tenantId !== input.tenantId) {
    throw new NotFoundOrForbidden();
  }

  await policy.requirePermission(actor, "resource.delete", {
    tenantId: resource.tenantId,
    environment: resource.environment,
    resourceKind: resource.kind,
    dataClassification: resource.dataClassification
  });

  await deletionGuard.requireRetentionAndApproval(resource);

  return operationStore.createDeleteOperation({
    actorId: actor.id,
    tenantId: resource.tenantId,
    targetLogicalId: resource.logicalId,
    bindingVersion: resource.version
  });
}
~~~

This is **pseudocode**. Transaction/concurrency guards are also required so the resource cannot change owner or version right before the worker executes. Simply having the backend "not return the resource" is insufficient if worker adapters retain broad, unchecked access paths.

## 8. Cloud Account/Project and IAM Isolation

### 8.1. Shared Account vs. Dedicated Account

**Shared account:** multiple tenants share a project/account, separated by IAM, tags, and resource names. Cost-effective, though blast radius from shared quotas, configurations, or credentials can be wide.

**Dedicated account/project:** tenants or environments have isolated scopes, simplifying cloud quotas, billing, auditing, and IAM separation. The trade-off is managing account proliferation, network peering, baseline policies, costs, and lifecycles.

A pragmatic strategy:

- Non-sensitive development/staging can share accounts with clear quotas and role separation.
- Production or sensitive data can use dedicated accounts/projects per product/organization.
- Accounts need environment-specific permissions; avoid one automation principal having full rights across all accounts.
- Organization-level shared resources (network gateways, DNS, artifact registries) must have dedicated owners and cross-account policies.

### 8.2. Least-Privilege IAM

Never deploy a single full-privilege cloud administrator API key under the IDP name. Use workload identity/federation with short-lived credentials scoped by:

- Provider account/project.
- Environment and resource type.
- Allowed regions.
- Specific create/read/update/delete API actions.
- Resource tags or paths where provider IAM supports them.
- Session duration and attribution.

A staging DB provisioning adapter does not need permission to delete production databases. A GitOps controller in one cluster does not need IAM permissions in another account without an approved function.

### 8.3. Tagging and Inventory

Each resource should carry **tenant ID, service ID, environment, owner, cost center, and operation ID** as permitted by provider/org rules. Tags aid inventory and chargeback, yet they are **not sole proof of authorization** because tags can be modified or missing on legacy resources.

A **resource binding authority** is needed to record the stable logical ID, provider account, external ID, owner, and lifecycle. When tags and bindings conflict, halt destructive actions to investigate.

### 8.4. A Cloud Account Is a Failure Domain

Placing a tenant in a separate account contains IAM/quota errors to that account, but it does not eliminate shared incidents such as global identity, DNS, organization policies, or cloud region outages. Evaluate **common dependencies** rather than claiming account-per-tenant guarantees complete independence.

## 9. Kubernetes: Namespaces Are One Layer, Not a Complete Guarantee

### 9.1. What Does Namespace Isolation Solve?

Namespaces are useful for partitioning:

- Scoped Kubernetes API resources.
- Roles/RoleBindings and read/write rights.
- ResourceQuotas and LimitRanges.
- NetworkPolicies if supported and enforced by the CNI.
- ServiceAccounts and secret references.
- GitOps application ownership.
- Service discovery/name scoping.

However, namespaces **are not an absolute security boundary** in every cluster configuration. Remaining shared elements include nodes, kernels, cluster-scoped resources, Admission Controllers, the API server, CSI/storage plugins, CNIs, container runtimes, and privileged workloads.

### 9.2. RBAC Example

~~~yaml
# Illustrative Role allowing only reading Deployments within a namespace.
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: deployment-reader
  namespace: checkout-staging
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch"]
~~~

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: checkout-deployment-reader
  namespace: checkout-staging
subjects:
  - kind: Group
    name: idp-checkout-readers
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: Role
  name: deployment-reader
  apiGroup: rbac.authorization.k8s.io
~~~

This is a **group-based RBAC example**. The `idp-checkout-readers` group must be mapped from a trusted identity source into Kubernetes authn, and other `ClusterRoleBindings` that might grant broader rights must also be audited. A restrictive `RoleBinding` **does not revoke** broader permissions granted elsewhere.

### 9.3. ResourceQuota/LimitRange

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: checkout-staging-quota
  namespace: checkout-staging
spec:
  hard:
    requests.cpu: "8"
    requests.memory: 16Gi
    limits.cpu: "16"
    limits.memory: 32Gi
    pods: "40"
~~~

Quotas cap total resource requests but must be paired with **LimitRanges**, scheduling capacity, priorities, and monitoring. They do not inherently stop an application from saturating network/storage IOPS or flooding external provider APIs.

### 9.4. NetworkPolicy Must Be Enforced and Verified

A default ingress/egress deny policy example:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: checkout-staging
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
~~~

You must add **explicit allow rules** for DNS, ingress, egress to dependencies, metrics, and required control endpoints. Policies only take effect if the deployed CNI enforces NetworkPolicy; applying YAML alone does not guarantee network isolation.

### 9.5. Privileged Workloads and Control Plane

- Block privileged containers, unauthorized `hostPath`/`hostNetwork`, host namespaces, and unnecessary Linux capabilities.
- Use Pod Security Admission or an equivalent policy engine.
- Restrict service account tokens, image provenance, and registry allowlists.
- Limit creation of cluster-scoped resources, CRDs, webhooks, and overly privileged controllers.
- Consider dedicated node pools or clusters when running untrusted workloads or high-isolation tiers.
- Control shared ingress, DNS, cert-manager, and storage classes.

A tenant allowed to run pods must not have rights to modify admission webhooks affecting the whole cluster.

## 10. GitOps and CI/CD: Isolating Deployment Paths

GitOps and CI/CD can be the fastest way for Tenant A to impact Tenant B's runtime if scopes are poorly designed.

### 10.1. GitOps Ownership

Each GitOps application/controller should constrain:

- Permitted repository/path/branch or config sources.
- Target Kubernetes cluster and namespace.
- Managed resource kinds.
- Service account/credentials used to apply.
- Project/team ownership and pre-merge approvals.
- Fields under the controller's management authority.

A single controller with `cluster-admin` privileges and one repository for all tenants gives any misconfiguration a wide blast radius. Use **project/tenant scoping**, namespace restrictions, and separate controllers/clusters where needed. Never allow a tenant to choose an arbitrary target namespace or cluster via a values file without policy evaluation.

### 10.2. Pipeline/Runner Isolation

| Risk | Control |
| --- | --- |
| Untrusted PR runs on runner holding deploy token | Runner/trigger separation; never expose tokens to untrusted forks |
| Two tenants share workspace/cache | Ephemeral workspaces, namespaced cache keys, filesystem permissions |
| A's artifact used for B | Immutable digests, artifact provenance, release policy |
| CI job reads secrets across environments | Secret scope by repo/job/environment, workload identity |
| Pipeline calls IaC on wrong account | Explicit target mapping, IAM conditions, approval |
| Compromised runner holds production rights | Segregated runners/identities, short-lived credentials |
| Direct deploy conflicts with GitOps | Single authoritative desired state/owner; CD updates only approved targets |
| Shared build queue flooded | Concurrency/rate limits and fair scheduling |

### 10.3. Source Code Access Is Not Deployment Authority

A developer may have permission to push code to a repo without automatically being allowed to deploy to production or provision databases. CI/CD release gates and IDP policies must **distinguish author, approve, deploy, and administer permissions**.

If a pipeline auto-deploys after merge, repository protections, reviews, and pipeline identity must be treated as part of the authorization path.

## 11. IaC: State, Workspaces, and Modules Are Security Boundaries

**Infrastructure as Code (IaC)** manages resources via modules, plans, applies, and state. If multiple teams share a single state file or an overly broad runner identity, one change plan can affect out-of-scope resources.

### 11.1. Partitioning State Properly

State can be partitioned by **organization/product/environment/resource group** depending on ownership. For example:

| Scope | Example State/Workspace | Advantages | Notes |
| --- | --- | --- | --- |
| Platform/shared level | `core-network-prod` | Governance of shared infrastructure | Needs strong approvals and IAM |
| Product production | `checkout-prod-db` | Blast radius contained by product | Increases number of state files |
| Product staging | `checkout-staging` | Fits resources sharing a lifecycle | Teams in same product may contend for locks |
| Service-specific | `checkout-api-db` | Isolates changes per service | Must manage dependencies/cross-state outputs |
| Tenant sandbox | `preview-checkout-*` | Easy TTL cleanup | Many small states, higher operational overhead |

Merely separating workspace names **does not guarantee** that the state backend, credentials, and apply permissions are isolated. State can contain sensitive data: enforce encryption, IAM, access audits, backups, and output controls.

### 11.2. Plan Before Apply, Especially for Destructive Changes

- Approved module/profile versions.
- State locks to avoid conflicting applies.
- Plan diffs evaluated by policy evaluation.
- Clear resource ownership and account/region scope.
- Changes capable of destroy/replace require appropriate approvals.
- Run IDs, state references, and external IDs linked to operations.
- Retries after timeouts must inspect provider/state, not assume no side effect occurred.

### 11.3. Shared Modules and Common-Mode Failure

A standardized module keeps golden paths consistent, yet a buggy update can impact **every tenant** if all point to a floating version. Pin module versions to operations, canary in staging, inspect plans, and maintain clear rollback/version deprecation procedures.

## 12. Isolating Data in Databases: Three Common Models

An IDP's internal applications may store catalog metadata, operation records, resource bindings, or quota reservations in a shared database. **Data isolation levels** must be decided separately from namespace/cloud account usage.

### 12.1. Shared Database, Shared Schema, and `tenant_id`

Every table includes `tenant_id`, and the backend enforces tenant scoping on all queries; **Row-Level Security (RLS)** can be added if supported by the database.

**Advantages:** simple operations, resource-efficient, centralized migrations, relatively straightforward governed cross-tenant queries.

**Risks:** a single query missing a filter or using a role that bypasses RLS leaks data across tenants; noisy neighbors on the same database; migrations/backups affect everyone; unique keys and indices must be scoped by tenant.

### 12.2. Shared Database, Schema per Tenant

Each tenant gets its own schema within the same DB instance.

**Advantages:** separates data namespaces, certain permissions, and individual migrations.

**Risks:** managing high numbers of schemas/migrations; misconfigured `search_path`/connections can mix up tenants; shared DB server, memory/IO/backups; cannot be considered full security isolation if sharing a privileged DB role.

### 12.3. Database per Tenant

Each tenant gets its own DB/logical database, either on the same server or on independent instances.

**Advantages:** clearer separation of schemas, migrations/retention/backups, and access rights; can scale/restore per tenant if topology allows.

**Risks:** connection overhead, lifecycle/secret management, fleet-wide migrations, coordinating cross-tenant queries, large DB counts. Separate databases on the **same server** still share compute/storage failure domains.

### 12.4. Model Selection Matrix

| Criterion | Shared Schema + `tenant_id` | Schema per Tenant | DB per Tenant |
| --- | --- | --- | --- |
| Initial cost/complexity | Low | Medium | Higher |
| Schema-level tenant isolation | Logical/RLS | Relatively clear | Clearer |
| Missing filter causes leak | High risk if enforcement missing | Risk via `search_path`/roles | Risk via routing/credentials |
| Migrations | Easy to centralize | Per schema | Across DB fleet |
| Per-tenant backup/restore | Harder | Requires design | Potentially easier |
| Noisy neighbor | High without quotas | Still shares DB | Reduced if instances/resources independent |
| Cross-tenant analytics | Relatively convenient | Requires aggregation | Needs separate ETL/analytics |
| When suitable | Many small tenants, strong guardrails | Want logical separation per tenant | High isolation requirements or independent ops |

**No single default model fits all data.** Operation metadata can use shared schema/RLS, while production customer data may reside in separate databases with stricter data and permission rules.

## 13. PostgreSQL RLS Example: An Extra Defense Layer, Not a Replacement for AuthZ

Example operations table using `tenant_id`:

~~~sql
-- Illustrative SQL. Requires proper roles/transactions/pooling in real operations.
CREATE TABLE idp_operations (
    operation_id UUID PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    action TEXT NOT NULL,
    target_resource_id TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_ops_tenant_created
    ON idp_operations (tenant_id, created_at DESC);

ALTER TABLE idp_operations ENABLE ROW LEVEL SECURITY;
ALTER TABLE idp_operations FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_select ON idp_operations
FOR SELECT
USING (tenant_id = current_setting('app.tenant_id', true));

CREATE POLICY tenant_insert ON idp_operations
FOR INSERT
WITH CHECK (tenant_id = current_setting('app.tenant_id', true));

CREATE POLICY tenant_update ON idp_operations
FOR UPDATE
USING (tenant_id = current_setting('app.tenant_id', true))
WITH CHECK (tenant_id = current_setting('app.tenant_id', true));

CREATE POLICY tenant_delete ON idp_operations
FOR DELETE
USING (tenant_id = current_setting('app.tenant_id', true));
~~~

### 13.1. Using Context in Queries

~~~sql
BEGIN;
-- Tenant value must be verified by the backend first, never taken directly from user input.
SELECT set_config('app.tenant_id', 'tnt-checkout', true);

SELECT operation_id, status
FROM idp_operations
ORDER BY created_at DESC
LIMIT 20;

COMMIT;
~~~

In PostgreSQL, passing `true` to `set_config` sets a **transaction-local setting**, which helps with connection pooling. However:

- An app role can set custom GUCs; RLS like this **does not replace** backend AuthZ, because the backend itself must verify the tenant before setting the context.
- Superusers, roles with `BYPASSRLS`, and certain privileged paths can bypass RLS. Use a **least-privilege DB role** for application traffic.
- With PgBouncer/pooling, ensure transaction-local context is set inside the same transaction as the query; never rely on session settings that are not reset between tenants.
- `SELECT`/`INSERT`/`UPDATE`/`DELETE` policies must all be thoroughly checked; avoid using the same role for migrations/admin and serving APIs.
- Unique constraints, foreign keys, joins, materialized views, and function security must be reviewed to prevent cross-tenant data leakage.
- DB-wide operations/analytics must go through separately governed and audited identities/roles.

**Mandatory test:** set Tenant A and attempt to read/modify Tenant B's operations via the API, queries with joins, pagination, and bulk endpoints. Expect zero leakage and zero updates to Tenant B's resources.

### 13.2. Tenant-Scoped Unique Keys

For service names that may repeat across tenants, uniqueness should be defined on `(tenant_id, service_name)` rather than globally. However, stable operation IDs, logical resource IDs, and provider resource bindings must be designed **not to collide** when the same name is used across different accounts.

### 13.3. Avoiding Side-Channel Leakage

Even when RLS blocks reading rows, endpoints can reveal resource existence via unique constraint errors, response timing, or unfiltered aggregate counts. Not every system needs to hide existence completely, but you must define **sensitivity and policies** for search, ID lookups, and error responses.

## 14. Beyond the Database: Object Storage, Search, Caches, and Event Buses

An IDP can protect SQL tables while still leaking data through auxiliary stores.

### 14.1. Object Storage

- Per-tenant buckets or prefixes with controlled read/write permissions.
- Never infer authorization solely from a user-requested path name.
- Short-lived, narrowly scoped signed URLs; do not store long-lived ones in the catalog.
- Encryption/retention matched to data classification.
- Lifecycle cleanup based on resource ownership, never blind sweeping/deletion across entire buckets.

### 14.2. Search Indices and Service Catalog

- Every entity carries a verified `tenantId`/source ownership.
- Query APIs enforce **row/field filtering**, including autocomplete, facets, exports, and snippets.
- Separate publishable metadata from logs, external IDs, and sensitive security policies.
- Catalog data is a projection and has freshness bounds; never use a stale cache to authorize deleting production resources.
- When a tenant transfers owners or is archived, handle de-indexing/tombstones and retention properly.

### 14.3. Caches

**Cache keys must include tenant scope and all required authorization dimensions.** A cache key containing only `serviceId` or path can serve a response filtered for Tenant A to Tenant B.

Conceptual example:

~~~text
Unsafe:
  service:checkout-api:summary

Safer:
  service-summary:v3:tenant=tnt-checkout:service=checkout-api:visibility=viewer
~~~

**Adding `tenantId` alone is not enough** if content also varies by role, resource ACL, data classification, or permission revision. You can cache **raw non-sensitive canonical data** and filter permissions on return, or cache per permission scope with explicit invalidation; choose appropriately.

### 14.4. Event Buses and Queues

- Events carry `tenantId` and resource IDs recorded from authoritative sources.
- Producers and consumers are authorized to publish/subscribe per topic/scope.
- Never let one tenant read a dead-letter queue containing payloads from other tenants.
- Deduplicate by event ID/source version to prevent cross-tenant message replay.
- Clear schema registries, payload classifications, and retention.
- Consumers must not treat `tenantId` inside a message as sole proof to call providers.

## 15. Secrets and Runtime Identity: Where Boundaries Break Most Easily

An overly privileged secret typically causes greater damage than a missing catalog filter.

### 15.1. Secret Classes

| Secret/Identity | Where Used | How to Isolate |
| --- | --- | --- |
| User session token | Portal/CLI | Audience and expiry; do not reuse for long-running provisioning |
| CI workload credential | Runner | Bound to repo/job/environment |
| IDP worker identity | Workflow | Scoped by provider/account/action; short-lived |
| Cloud provider credential | Adapter | Role with minimal resource scope |
| Kubernetes service account | Workload/controller | Namespace/cluster scope and bound tokens |
| DB runtime credentials | Application | Scoped by service/tenant/environment, rotated |
| Secret manager root/admin | Platform operation | Heavily restricted, separate break-glass |
| Webhook signing secret | Callback receiver | Per integration and rotated |

### 15.2. A Shared Service Account Is a Common-Mode Risk

If the same token has permission to create staging DBs, delete production DBs, modify GitOps, and read secrets for every tenant, a compromise from a CI bot or worker can spread widely. **Split identities** by function and environment, and monitor token usage, expiry, and unexpected API calls.

### 15.3. Never Store Secrets in Operations or Catalogs

Operation stores and catalogs should only hold **secret references**, never DB passwords/API keys inside workflow payloads, build logs, search query indices, or metrics. Runtime services fetch secrets using **their own workload identities**, rather than borrowing the IDP provisioning worker's permissions.

### 15.4. Secret Rotation and Isolation

- Identify the owner and scope of every secret.
- Verify application readiness for rotation.
- Have revocation plans when a developer leaves a team or a tenant is suspended.
- Keep rotation/invalidation latency aligned with requirements.
- Avoid letting a secret manager outage automatically strip all runtime access if safe caching/expiry and clear policies can be designed.
- Never treat indefinitely cached credentials as an availability solution.

## 16. Network Isolation: Not Just Blocking the Kubernetes API

If Team A's and Team B's workloads sit in different namespaces yet communicate freely over the network, a compromised application can call APIs or databases it should not access.

### 16.1. Defense Layers

- Kubernetes NetworkPolicy or equivalent CNI network policy tools.
- Service mesh authorization/mTLS where appropriate.
- VPC/subnets/security groups/firewalls by environment and data classification.
- Private endpoints and restricted egress to cloud management APIs.
- DNS policies, ingress routing, certificates, and host ownership.
- Authentication/authorization directly at the target application/API.
- Rate limits and L7 authorization for shared services.

**NetworkPolicy does not replace application-level AuthN/AuthZ.** A shared HTTP API must still verify caller/tenant/permissions even when pods reside on a private network.

### 16.2. Egress and SSRF

If the IDP lets users supply arbitrary URLs for webhooks/registries/provider adapters, a tenant could exploit a privileged worker to call metadata endpoints or another tenant's internal endpoints. Enforce endpoint allowlists, validate URLs/redirects/DNS, restrict outbound egress, and never forward secrets across redirects to untrusted hosts.

### 16.3. Testing Network Isolation in Both Directions

Do not only test that Pod A can reach Service A. You must also prove **A cannot reach B** at endpoints designated as isolated, while DNS, metrics, logging, and authorized shared dependencies still function. A default-deny policy lacking complete allow rules can break golden-path deployments.

## 17. Operations, Workflows, and Queues: Protecting Both Data and Availability

IDP self-service APIs commonly return `202` with an operation ID, after which workflow workers execute create/update/delete calls in the cloud. Here, **tenant context must be preserved** for both authorization and resilience.

### 17.1. Operation Data

An operation should persist:

- Operation ID, tenant ID, actor, action, and target logical resource ID.
- Verified owner/team/environment and policy/approval versions.
- Template version, resource profile, and idempotency key scope.
- Quota reservation and resource binding version.
- Step states, attempts, checkpoints, and external provider IDs.
- Error codes, retryability, partial outputs, and timestamps.
- Audit/correlation IDs, without storing secrets.

### 17.2. A Critical Vulnerability: IDOR via Operation ID

Suppose `GET /operations/op-123` only checks the ID and returns resource links. A Tenant B developer guesses or intercepts Tenant A's ID and views database external IDs and deployment logs.

**Solution:** the API reads the **actual operation to determine its `tenantId`**, then verifies whether the actor has permission to read it and which fields may be exposed. Never treat "hard-to-guess" IDs as authorization. Apply the same rule to CANCEL, RESUME, RETRY, and DELETE.

### 17.3. Safe Execution Workflow

~~~mermaid
sequenceDiagram
    actor User as Developer tenant A
    participant API as IDP API
    participant IAM as Identity / tenant policy
    participant Store as Operation + quota store
    participant Queue as Durable queue
    participant Worker as Tenant-scoped worker
    participant Provider as Scoped provider account
    participant Observe as Resource observer

    User->>API: Create DB in tenant A
    API->>IAM: Verify user and tenant ownership
    IAM-->>API: Permit + effective constraints
    API->>Store: Atomic quota reservation + operation
    Store-->>API: Operation ID
    API-->>User: 202 Accepted
    Store-->>Queue: Outbox event
    Queue->>Worker: Operation reference (may repeat)
    Worker->>Store: Load verified tenant/target + claim
    Worker->>Provider: Ensure by logical ID and scoped identity
    Provider-->>Worker: External ID or pending
    Worker->>Store: Checkpoint + binding
    Worker->>Observe: Verify resource state and owner
    Observe-->>Worker: Ready / degraded / unknown
    Worker->>Store: Update operation and quota lifecycle
    User->>API: GET operation status
    API->>IAM: Verify read permission on operation tenant
    IAM-->>API: Permit
    API-->>User: Authorized progress/result
~~~

### 17.4. Queue Fairness and Noisy Neighbors

A shared queue with an unbounded per-tenant worker pool can let one group monopolize every slot. You can enforce:

- Per-tenant request rate limits.
- Per-tenant active operation caps.
- Weighted fair scheduling or multiple queues by environment/tier.
- Worker concurrency caps by provider/account.
- Queue age SLOs by tenant and class.
- Backpressure during provider throttling.
- Reservations/TTLs with stateful cleanup.

Logical queue separation may still share a broker/DB, so failure domains and capacity budgets must be evaluated.

## 18. Quotas, Costs, and Cross-Resource Constraints

### 18.1. Multi-Level Quotas

An organization has a total quota, a product tenant has a child quota, and a team has a smaller quota. When creating resources, **consistent checks and reservations** are required across relevant scopes.

~~~mermaid
flowchart TD
    Request["Create preview tenant A"] --> Auth["Verify actor, owner, environment"]
    Auth --> Org["Organization guardrails"]
    Org --> Product["Product tenant quota"]
    Product --> Team["Team quota + class limits"]
    Team --> Atomic["Atomic reservation / ledger"]
    Atomic -->|"Reserved"| Op["Persist operation + durable handoff"]
    Atomic -->|"Exceeded"| Deny["Quota exceeded + actionable reason"]
    Op --> Worker["Provision resource"]
    Worker --> Verified{"Ready / deleted / failed?"}
    Verified -->|"Ready"| Commit["Record active usage"]
    Verified -->|"Failed or cleanup"| Release["Reconcile reservation/usage"]
~~~

For example, the `checkout` tenant has a quota of 10 previews, the backend team max 4, and the organization max 40. **One preview can consume one unit in each scope** without being double-counted in the same scope just because it has two maintainers.

### 18.2. Atomic Reservations

If only one slot remains and two concurrent requests arrive, only one may reserve successfully. Use appropriate transactions/locks/compare-and-swap. If quotas span independent systems, a coordinator/escrow or explicit budget distribution model is needed; two sequential HTTP calls do not automatically provide atomicity.

If a quota is reserved yet operation commit fails, compensation or TTL/reconciliation is required. If a resource was created yet operation state was lost, do not release the quota simply because no catalog entity is visible; inspect actual provider bindings.

### 18.3. Cost Attribution and Permissions Are Not the Same

A product's cost center may pay for a shared resource, yet **admin rights** remain with the owning tenant and granted operating teams. Do not use cost allocation as proof of secret ownership or deletion rights.

### 18.4. Cloud Quotas vs. IDP Quotas

The IDP may manage a logical quota of 10 databases while the cloud account has a shared quota of 20 instances. Another tenant might create resources outside the IDP if provider permissions are unrestricted, exhausting cloud quotas even while the IDP ledger shows available capacity. You need:

- Provider IAM blocking out-of-policy creation paths.
- Cloud inventory reconciliation.
- Monitoring of real capacity and quotas.
- Request throttling/blocking when provider capacity is insufficient.
- Never claiming 202 = resource Ready.

## 19. Shared Resources: Conditional Sharing Without Losing Ownership

A platform needs shared resources like artifact registries, CI runners, Kafka clusters, ingress, DNS zones, or observability pipelines. **A shared resource does not mean every tenant gets admin rights.**

### 19.1. Distinguishing Owner, Consumer, and Operator

Example Kafka cluster:

- Owning tenant: `data-platform`.
- Operating team: `platform-streaming/SRE`.
- Consumer tenants: `checkout` and `fulfillment`.
- Consumer grants: create topics by prefix, quota, ACL, and environment.
- Cost allocation: by usage or budget agreement.
- Destructive actions: restricted to owning tenant/operators with approval.

~~~yaml
# Sample resource sharing contract, not an out-of-the-box Kubernetes CRD.
resourceShare:
  resourceId: platform/kafka/staging
  owningTenantId: tnt-data-platform
  consumingTenantId: tnt-checkout
  allowedActions:
    - topic.create
    - topic.describe
    - topic.produce
  restrictions:
    topicPrefix: checkout-
    maxTopics: 15
    environment: staging
  approvedBy: platform-streaming-owner
  expiresAt: "2027-06-01T00:00:00Z"
~~~

### 19.2. Dependencies Do Not Grant Permissions

`checkout-api` calling `fulfillment-api` does not entitle checkout to modify fulfillment's deployments, secrets, or databases. A service graph represents **technical dependencies**; permissions must be **verified, scoped grants**.

### 19.3. Shared Services Must Prevent Tenant A from Harming Tenant B

- Tenant-aware API authentication.
- Per-tenant logical quotas and rate limits.
- Data partitioning/ACLs within the shared service.
- Isolation of naming/prefixes and resource ownership.
- Auditing of caller + tenant + action.
- SLOs and backpressure by priority/capacity.
- Shared usage procedures and escalation when a tenant exceeds limits.

Inspect the **shared-service failure domain**; a shared broker failure can affect every consumer even with perfect tenant ACLs.

## 20. Audits, Logs, Metrics, and Traces: Another Data Plane

Observability is easily overlooked in tenant isolation because platform teams treat logs/metrics as shared infrastructure. Yet logs can contain endpoints, IDs, queries, exception messages, and sometimes business data.

### 20.1. Log Policy

- Every operation/action carries a correlation ID, validated tenant ID, service ID, and environment.
- Never log raw access tokens, passwords, signed URLs, or unnecessary personal data.
- Redaction and retention matched to data classification.
- Query permissions scoped by tenant/resource, especially for production logs.
- Filter data at the source; do not return all logs to the browser and hide them in the UI.
- Operator cross-tenant access requires auditing and a recorded reason.

### 20.2. Metrics/Tracing

`tenantId` can be used **when the tenant set is bounded and cardinality is managed**, while avoiding unbounded-cardinality labels like `operationId`, `requestId`, or `externalResourceId`. Use traces/logs to investigate individual operations.

A "resource usage by tenant" dashboard must verify:
- Are users allowed to view other teams' costs/usage?
- Are metrics delayed or sampled?
- Are cross-tenant queries authorized?
- Does data retention differ by environment type?

### 20.3. Isolation SLOs

| Metric | Meaning |
| --- | --- |
| Cross-tenant authorization denials | Number of requests rejected due to invalid scope |
| Confirmed cross-tenant access incidents | Actual confidentiality/integrity breaches |
| Tenant quota overrun | Whether quota invariants were violated |
| Tenant p95 submit-to-ready | Whether one team faces abnormal wait times |
| Per-tenant queue oldest age | Noisy neighbor or worker starvation |
| Shared provider 429 by tenant | Which tenant's load causes provider throttling |
| Resource ownership completeness | How many resources lack an identified tenant/owner |
| Secrets access anomalies | Principals reading out-of-scope secrets |
| Data read-model staleness | Whether UI displays wrong/stale data |
| Tenant migration/cleanup backlog | Orphan resources or stale unrevoked permissions |

Do not treat a **spike in 403s** as sole proof of an attack: a policy rollout may be denying legacy clients. Distinguish legitimate denials, integration bugs, and security incidents.

## 21. Resource Lifecycle and Tenant Deletion: Isolation Must Hold Until the End

When a tenant is suspended, transferred, or decommissioned, the system must not simply delete the catalog record.

### 21.1. Suspension Does Not Mean Destruction

A tenant paused for quota overruns or security investigation may:

- Be blocked from creating new deployments/resources.
- Still read metadata and operation history per policy.
- Keep production runtimes running unless a shutdown decision is made.
- Pause/cancel/complete in-flight workflows based on side-effect state.
- Continue TTL cleanup or route it through an approved operator path.
- Require approval/auditing for permission restoration.

### 21.2. Inventory-Driven Decommissioning

Before deleting a tenant, inventory:

1. Services, repositories, pipelines, deployments, and environments.
2. Cloud account/project bindings, IaC states, provider resource IDs.
3. Database, bucket, backup, secret, and network dependencies.
4. Shared resources owned or consumed by the tenant.
5. Active operations, quota reservations, outstanding approvals.
6. Cost allocations, monitoring, alerts, and on-call ownership.
7. Data retention and privacy/legal holds.
8. Cross-tenant grants and external credentials requiring revocation.

**Never delete data-bearing resources merely because `tenantId` is absent from the catalog.** Verify resource ownership and retention at the authoritative source.

### 21.3. Transferring Tenant/Ownership

If `checkout-api` moves to a new product tenant, tasks do not necessarily happen atomically:

- Metadata and access grants transfer ownership.
- Git repo and CI/CD release permissions are adjusted.
- IaC state/cloud account/network/secret bindings may require migration.
- Provider billing/cost tags change.
- GitOps application scope changes if cluster/namespace changes.
- Runtime data migration or cutover may require downtime planning.
- User/team memberships are re-evaluated.
- Historical audits from the old tenant must remain accurately traceable.

Design a **migration operation/state machine** with checkpoints and rollback/compensation. Do not treat editing `tenantId` alone as sufficient.

## 22. Failure Modes and Impact When Isolation Is Insufficient

| Failure | Impact | Mitigation |
| --- | --- | --- |
| Query API missing tenant filter | Leaks other tenants' operation/catalog metadata | Backend AuthZ + RLS/field filters + tests |
| Worker trusts `externalResourceId` from request | Deletes/modifies out-of-scope resources | Bindings from authority, check account/owner |
| Shared CI runner holds prod token | Supply-chain compromise spreads across tenants | Segregated identities/runners/secrets |
| GitOps controller overly privileged | Faulty manifest impacts other clusters | Application scope, namespace allowlists, least privilege |
| Secret manager path ACL misconfigured | Tenant A reads Tenant B's secrets | Path policies, workload identity, audit |
| Cache key lacks tenant context | Serves A's data to B | Tenant-aware keys/permission versions or late filtering |
| Search snippets/facets omit authz filter | Reveals sensitive resource names | Row/field filtering in query service |
| Namespaces lack network isolation | Lateral movement across pod network | CNI policies + app-level AuthZ |
| Tenant A floods shared queue | Tenant B cannot deploy | Fair scheduling, concurrency/rate limits |
| Shared provider quota exhausted | Multiple tenants cannot provision | Capacity accounting, account/cell isolation |
| Shared IaC state lacks guardrails | Apply affects multiple products | State partitioning + plan policies + IAM |
| Quota race condition | Resources exceed budget | Atomic reservations + reconciliation |
| Spoofed ownership tag | Wrong cleanup/billing/permissions | Authoritative resource bindings |
| Tenant changes owner while old rights remain | Out-of-scope access persists | Grant revocation, migration gates, audit |
| Webhook/event replayed | Operation B receives A's event or regresses state | Verify source + target + revision + dedup |
| Shared admin script modifies fleet | Wide blast radius | Scoping, canaries, approvals, break-glass audits |

### 22.1. "Read Isolation" and "Write Isolation" Must Be Tested Separately

An API may block Tenant B's `GET` while still allowing a `POST` update using a guessed ID. Conversely, cloud IAM may block updates while logs/metrics still leak data. **Confidentiality and integrity are distinct test suites**; verify both read and write paths.

### 22.2. IDOR/BOLA Attacks

**Insecure Direct Object Reference / Broken Object Level Authorization** occurs when an API assumes knowing a resource ID proves authorization. Example:

~~~http
GET /v1/operations/op-other-tenant HTTP/1.1
Authorization: Bearer <tenant-a-token>
~~~

The backend must look up the resource owner from an authoritative source, verify the tenant grant, and respond according to an anti-disclosure strategy. Never rely on hard-to-guess IDs or the browser hiding links.

## 23. Automated Testing for Tenant Isolation

For a multi-team IDP, cross-tenant acceptance tests belong in CI pipelines and game days, not just as a one-time pre-launch check.

### 23.1. Principal × Resource × Action Matrix

| Principal | Checkout Staging Resource | Fulfillment Staging Resource | Checkout Production | Expected |
| --- | --- | --- | --- | --- |
| Checkout developer | Create/read within scope | Deny | Conditional read, write with approval | Only granted permissions |
| Fulfillment developer | Deny | Create/read within scope | Deny | No cross-product access |
| Checkout CI bot | Preview create per repo | Deny | Deny | CI token cannot reach production |
| Shared SRE | Read/operate granted subset | Read/operate granted subset | Rollback per approval and scope | Does not read secrets by default |
| Checkout tenant admin | Manage grants/quotas in checkout | Deny | Cannot exceed org guardrails | No global privilege escalation |
| Platform operator | Audited support role | Audited support role | Controlled sensitive actions | No shared global admin for routine tasks |

Test both **correct denials** and **permitted tasks continuing to work**; if default-deny blocks everyone, security looks strong on paper while the IDP becomes unusable.

### 23.2. Security Acceptance Test Suite

1. Tenant A sends a request with Tenant B's `tenantId`: rejected and **does not call the provider**.
2. A guesses B's operation ID to read/cancel/retry: no unauthorized data or side effects.
3. A swaps `externalResourceId` to B's DB: blocked by binding/owner checks.
4. Staging bot token submits a production action: denied at IDP and provider IAM.
5. Worker loses tenant context: does not execute under a default global admin scope.
6. RLS query missing a tenant filter: returns zero rows from other tenants.
7. Pg connection pool switches tenants: transaction-local context does not bleed across.
8. Search autocomplete/facets/exports containing Entity B: displays only authorized data.
9. Cache accessed by A then B with the same key: zero response leakage.
10. Tenant B's secret path is unreachable from Workload Identity A.
11. Pod A cannot reach policy-blocked endpoints of B, even via service/Pod IP.
12. Shared CI runner prevents workspace/cache/artifact credential leakage across repos.
13. Tenant A's GitOps app cannot apply into Namespace B or out-of-scope production clusters.
14. Staging IaC runner cannot plan/apply/destroy production resources.
15. Queue message replay or late events cannot modify another tenant's operations.
16. Last-slot quota contention does not issue two reservations simultaneously.
17. One tenant flooding requests does not breach other teams' committed SLOs.
18. A suspended tenant cannot create new resources, while reads/runtime follow the contract.
19. Service ownership transfer revokes old permissions on time and preserves audit history.
20. Orphan cleanup does not delete shared resources with active dependent consumers.
21. Per-tenant logs/traces/metrics queries do not expose sensitive IDs and secrets.
22. Break-glass access is auditable and revoked once concluded.

### 23.3. Cross-Layer Testing

A test that merely sees a policy endpoint return `DENY` is insufficient. Prove that **real resources remain unmodified** after a denied request by checking provider inventory, Kubernetes conditions, the operation store, and audit logs.

For RLS or IAM, run tests using **production-like roles/tokens**, not superuser/admin roles that mask real application permissions.

## 24. Game Day: A Tenant Generating Load and Out-of-Scope Requests

**Context:** The IDP serves `checkout` and `fulfillment` on a shared cluster. Each product has its own staging namespace, resource quotas, and logical worker group, yet they share a queue broker and cloud account. The platform team wants to prove that failures in `checkout` do not impact `fulfillment`.

### 24.1. Hypotheses

1. A burst of preview operations from `checkout` does not push `fulfillment` past its allowed submit-to-ready threshold.
2. A `checkout` request attempting to modify `fulfillment`'s external ID is blocked at both API and provider layers.
3. If `checkout`'s worker pool fails, accepted operations remain durable and resume without duplicates.
4. Logs and status APIs do not leak another tenant's operation details.

### 24.2. Safety Boundaries

- Use a staging/sandbox account with small resource profiles and capped budgets.
- Use test tenant identities; no production customer data.
- Cap operation count, duration, provider API calls, and cost.
- Have on-call owners, cancellation/recovery plans, and telemetry ready.
- Halt if production or out-of-scope tenants are affected, an access violation occurs, or ambiguous side effects appear.

### 24.3. Steps

1. Provision `checkout-test` and `fulfillment-test` tenants with proper roles, quotas, and resource bindings.
2. Submit a valid `fulfillment` operation to measure baseline.
3. From `checkout-test`, send a simulated burst of preview creates; record queue age and worker concurrency.
4. Attempt to read/cancel `fulfillment`'s operation using a `checkout` token; expect denial with zero output leakage.
5. Submit an over-quota create and a request targeting an out-of-scope namespace; expect zero provider side effects.
6. Pause `checkout` workers; observe queue partitioning and `fulfillment` operations.
7. Restore workers; verify checkpointing/idempotency and that each logical resource has no duplicates.
8. Reconcile cloud inventory, Kubernetes namespaces, logs, metrics, cost labels, and quota reservations.
9. Clean up test resources with verification; record pass/fail and remediation items.

### 24.4. Pass Criteria

| Criterion | Evidence |
| --- | --- |
| No cross-tenant read/write | API denials + unchanged provider state |
| No quota overrun | Atomic ledger and resource inventory |
| No duplicate resources | Logical/external ID mappings and provider inventory |
| Fulfillment meets SLO during burst | Per-tenant p95 queue wait and submit-to-ready |
| Safe worker recovery | Checkpoint/resume audit, no full re-execution |
| No secret/log data leaks | Security tests and telemetry access validation |
| Cleanup complete | Zero remaining test resources, reservations released |

A game day testing only namespace RBAC does not prove data isolation in the operation DB and search index. Likewise, testing only the policy API does not prove cloud IAM constrains workers.

## 25. Architecture Exercise: Two Teams, One Cluster, and One Shared Resource

### 25.1. Context

A company has two product tenants:

- **Checkout (`tnt-checkout`):** teams `checkout-backend`, `checkout-web`.
- **Fulfillment (`tnt-fulfillment`):** teams `fulfillment-api`, `logistics-data`.

They share an IDP, catalog, CI/CD, workflow queue, Kubernetes staging cluster, and observability platform. Each product has a staging namespace, yet cloud databases currently share one account and IaC state. A `data-platform` team owns a shared Kafka cluster used by both.

Requirements:

- Developers can create staging services/databases within their granted tenant.
- `Checkout-web` can only view `checkout-api` health and cannot delete backend databases.
- Fulfillment cannot read Checkout's logs, secrets, or operations.
- CI bots can only create previews for their own tenant's repositories, with no production roles.
- Each product is capped at eight previews, each team at three; the shared cluster has a total cap.
- Kafka consumers can create topics within their own prefix/quotas, not delete the cluster.
- SRE can assist with rolling back certain services under explicit grants and audits.
- When a tenant is suspended, running production resources are not unconditionally deleted.

### 25.2. Tasks

1. Diagram boundaries across identity, API, DB, queues, IaC, cloud IAM, GitOps, namespaces, and data stores.
2. Identify the **source of truth** for memberships, tenant grants, operation ownership, quotas, and cloud resource bindings.
3. Propose an RBAC/ABAC model for viewer, developer, maintainer, tenant-admin, and shared-SRE.
4. Draft an API contract for DB creation with `tenantId` in the URL and explain why it must be re-verified.
5. Choose database multi-tenancy for the operation store; describe RLS or equivalent partitioning and anti-leak tests.
6. Design a cache/search read model that never returns other tenants' metadata.
7. Decide how to separate IaC state, runner identities, and provider accounts to prevent accidental production deletion.
8. Define required Kubernetes RBAC, Pod Security, resource quotas, and network policies.
9. Design quota reservation when two teams compete for a product's last slot.
10. Write a resource-sharing grant for Kafka with prefix/quota and expiration.
11. Build a test matrix for cross-tenant read/write and noisy-neighbor bursts.
12. Propose a migration path from the current shared admin key/state to tighter boundaries without disrupting running resources.

### 25.3. Reference Solution Approach

**Tenant context:** API authenticates callers via the identity provider and looks up memberships and grants from authoritative sources; every operation carries an immutable tenant ID, logical target ID, policy version, and quota reservation.

**IDP data:** a shared operation DB is acceptable if query APIs enforce AuthZ and DB roles/RLS isolate tenants, alongside scoped logs/caches/search. If data classification/risk is higher, consider DB-per-tenant.

**Kubernetes:** separate namespaces are only a starting point; enforce RoleBindings tied to proper groups/service accounts, ResourceQuotas, LimitRanges, CNI-enforced NetworkPolicies, admission policies, and GitOps namespace/cluster restrictions.

**IaC/cloud:** partition state and runner roles by product/environment or resource group; isolate production permissions, enforce plan policies, and record external resource bindings. Eliminate any single global admin key shared across tenants.

**Quotas:** ledger atomically reserves at product and team levels, plus cluster/cloud caps if governed as an upper-level quota. Provider resource inventory reconciles usage.

**Kafka:** owned by `data-platform`; checkout/fulfillment only hold explicit grants for topic namespaces/ACLs and quotas; dependencies do not grant cluster deletion rights.

**Observability:** logs/metrics/status carry verified tenant context; APIs return only authorized data with source freshness. CI bots cannot pull production secrets from untrusted runners/forks.

**Recovery:** on worker timeout, look up resources by logical/external ID before retrying; on deletion or migration, check ownership/retention. Game days verify permissions, data, and performance — not merely config existence.

## 26. Multi-Team Isolation Design Checklist

Before shipping a golden path that can create, modify, or delete resources, review:

1. **Tenant definition:** Which team/product/organization is the governance unit, and does it have an immutable ID?
2. **Threat model:** Which actors are we protecting data, resources, permissions, and availability against?
3. **Authority:** Where are memberships, grants, owners, resource bindings, and quotas sourced from?
4. **Context:** Does the backend verify tenant scope without treating client headers/`tenantId` as proof?
5. **AuthN/AuthZ:** Is principal-to-tenant-to-resource-to-action checked on both read and write APIs?
6. **Policies:** Are parent guardrails, environments, profiles, and approvals consistently enforced?
7. **Confused deputy:** Can a caller trick a worker into targeting another account/resource?
8. **Provider IAM:** Are workload identities scoped, with no shared global admin token for routine actions?
9. **Cloud mapping:** Do accounts/projects/regions align with risk and data residency?
10. **Kubernetes:** Have RBAC, quotas, Pod Security, network policies, and cluster-scoped rights been reviewed?
11. **CI/CD:** Are untrusted PR jobs, caches, secrets, and runner pools properly separated?
12. **GitOps:** Does source/path/namespace/cluster ownership block cross-tenant applies?
13. **IaC:** Do state, plan, apply identities, and module versions bound the blast radius?
14. **Database:** Can schemas/RLS/tenant filters and DB roles prevent returning wrong-tenant rows?
15. **Other stores:** Are caches, indices, object buckets, event buses, and dead-letter queues scoped?
16. **Secrets:** Are secret manager access, runtime identities, rotation, and log redaction properly scoped?
17. **Network:** Are policies enforced, and has cross-namespace/cross-service traffic been tested?
18. **Queues:** Are tenant-level fair scheduling, backpressure, and provider concurrency budgets in place?
19. **Quotas:** Do multi-level atomic reservations, cleanup, and inventory reconciliation work?
20. **Shared resources:** Are owners, consumer grants, quotas/costs, expirations, and deletion protections defined?
21. **Observability:** Do logs, traces, metrics, and dashboards avoid cross-tenant leakage?
22. **Lifecycle:** Do suspension, migration, decommissioning, and retention avoid unconditional deletion?
23. **Testing:** Are negative cross-tenant read/write cases and provider state checks executed?
24. **Game day:** Have noisy-neighbor blast radius and duplicate-free recovery been measured?
25. **DevEx:** Does isolation avoid excessive manual approval tickets and return clear denial reasons?
26. **Governance:** Do global permission, policy, or shared module changes have canaries, audits, and rollbacks?

## 27. Summary

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, isolating resources, data, and permissions across teams is the foundation of **multi-team policies**. A trustworthy IDP lets developers self-create services, provision resources, and deploy via golden paths without turning one team's convenience into another team's unauthorized access or operational risk.

A sound defense architecture has no single "magic isolation layer." It combines **verified tenant context → RBAC/ABAC and scoped provider permissions → appropriate resource/IaC/Kubernetes partitioning → data protection across databases, caches, search, logs, and secrets → quota/queue fairness → auditing, cross-tenant testing, and controlled recovery**.

Separating **owner team, product tenant, cost center, and shared-resource consumer** allows policies to be enforced accurately without hindering collaboration. Combining multi-layer guardrails with self-service APIs, a service catalog, and durable workflows enables the platform team to govern safely, contain blast radius, and still measure developer experience from **request to Ready resource** — instead of choosing between speed and control.
