# Mapping Product Requests to IaC Modules or Resource Provisioning Services

> **Chapter:** Infrastructure Provisioning  
> **Module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM — designing an Internal Developer Platform (IDP) as an internal product so developers can self-create services, provision resources, and deploy along standardized golden paths.  
> **Focus:** Translating product-level self-service requests into controlled, auditable, repeatable, and safely changeable infrastructure operations.

## 1. Why Do We Need a Mapping Layer?

Suppose the **order-api** application team needs a staging environment:

- Run a web service with the **small** configuration, minimum two replicas.
- Expose an internal-only endpoint.
- Use a private object store to retain invoices for 90 days.
- Associate resources with the **commerce** team and track status and cost.

Developers can describe those needs in a developer portal or via a self-service API. Underneath, however, the platform may need to create a Kubernetes Deployment, Service, and network policy; request a cloud provider to provision a bucket; and configure workload identity, access permissions, and dashboards.

If the interface forces users to pick individual Terraform modules, subnet IDs, IAM policy formats, resource groups, or cloud CLI commands, the platform has failed to hide infrastructure complexity. Conversely, if the portal merely has a "Create" button with no structured way to determine *which request goes to which tool*, the platform will struggle to maintain consistency as the number of teams and environments grows.

The **mapping layer** (*capability mapping / provisioning resolution*) bridges two worlds:

1. **Product request:** the developer's goal — resource type, size, access scope, data, environment, owner.
2. **Capability contract:** the choices the platform team commits to supporting — profiles, guardrails, limits, status, and lifecycle behavior.
3. **Execution mechanism:** the appropriate Infrastructure as Code (IaC) module, Kubernetes operator, cloud API, or managed resource service.

Mapping must be **operationally transparent**, **stable at the user-experience level**, and **testable**. Developers need to know what capability they receive; the platform team needs to know exactly which backend was selected, at which version, and under which rules.

### Learning Objectives

After this lesson, learners can:

- Design a map from **product capability** to **provisioner** and actual resources.
- Distinguish when to use IaC modules, managed service APIs, controllers, or a combination.
- Model inputs, outputs, policies, compatibility conditions, and mapping versions.
- Organize the provisioning lifecycle from planning, creation, observation, and updates to retirement.
- Control permissions, status, errors, costs, and drift across multiple backends.
- Establish acceptance criteria, contract tests, and quality metrics for the mapping capability.

## 2. From "Intent" to Resource: Three Types of Contracts

Three layers should be distinguished rather than cramming everything into a single configuration file:

| Layer | Who Uses It | Question to Answer | Example |
|---|---|---|---|
| **Product request** | Developer or automation | What kind of capability do I need and at what tier? | object-storage, class: standard-private |
| **Capability contract** | Developer, platform product, policy engine | What does this choice mean; which conditions and outputs are guaranteed? | Private bucket, with versioning, authorized via workload identity |
| **Provisioner contract** | Platform API, resolver, controller | Which backend implements it; what are the parameters, status, and lifecycle operations? | Terraform module object-store@3.2.1 or managed object-storage service v2 |

The product request should depend on technology as little as possible. The capability contract defines **product semantics**; the provisioner contract defines **governed execution**. This allows the platform team to swap providers or upgrade modules while keeping its promise to developers, provided there is compatibility evidence.

For example, choosing **small** is not a vague number: the catalog can publish that `small` in a specific runtime corresponds to defined CPU/memory, limits, and autoscaling. When backend A does not support sufficient capability, the resolver must select another compatible backend or return a clear error; it must never silently downgrade the configuration while reporting success.

### Distinguishing Mapping from Provisioning

- **Mapping/resolution:** identifies the requested capability, target backend, implementation version, normalized parameters, and related constraints.
- **Planning:** computes expected changes, dependencies, cost/permission impacts, and cases requiring approval.
- **Provisioning:** executes changes via API/IaC/controller.
- **Reconciliation:** compares desired state with actual state, fixes deviations per policy, and reports progress.
- **Publication:** exports resource references, readiness conditions, connection guides, and ownership relationships to the service catalog.

A mapping can be computed **before** provisioning and must carry enough information to inspect, explain, and audit. It is not considered successful merely because a module name was found.

## 3. Recommended Architecture for an IDP

~~~mermaid
flowchart TD
    Developer["Developer: Portal / API / GitOps"] --> Intake["Platform API"]
    Catalog["Service Catalog: capability + profile + contract version"] --> Intake
    Intake --> Identity["AuthN / AuthZ + request normalization"]
    Identity --> Policy["Policy, quota, budget, data residency"]
    Policy -->|Denied| Reject["Rejected: reason + remediation"]
    Policy -->|Allowed| Resolver["Capability Resolver + Mapping Registry"]
    Registry["Implementation Registry: backend + version + constraints"] --> Resolver
    Resolver -->|No suitable option| Unsupported["Unsupported / mapping conflict"]
    Resolver --> Plan["Plan + dependency graph + operation ID"]
    Plan --> Workflow["Workflow / Reconciler"]
    Workflow --> IaC["IaC Adapter: Terraform / OpenTofu"]
    Workflow --> Service["Managed Service Adapter: cloud/provider API"]
    Workflow --> Controller["Controller / Operator: cluster resources"]
    IaC --> Observe["Observe actual state + compliance"]
    Service --> Observe
    Controller --> Observe
    Observe --> Status["Status + output references + audit"]
    Observe -->|Needs reconcile| Workflow
    Status --> Developer
~~~

In this architecture:

- **Service catalog** publishes supported capabilities such as compute, networking, storage, and service-creation templates.
- **Mapping registry** stores relationships from capabilities to versioned implementations and applicability rules.
- **Resolver** selects a valid implementation using verifiable rules.
- **Policy engine** owns permissions, quotas, data rules, and shared safety guardrails, and cannot be bypassed via direct API calls.
- **Provisioner adapter** isolates backend interfaces; the same workflow can interact with an IaC runner, a cloud API, or a controller.
- **Operation store** retains requests, mapping selections, states, events, and data needed for safe reprocessing.

Not every IDP needs to be deployed as six separate networked services. At smaller scale, these functions can be modules within a single control plane. **Contract and responsibility boundaries** matter more than microservice count.

## 4. Designing the Catalog of Provisionable Capabilities

Before writing module-selection algorithms, the platform team must publish the **set of valid capabilities**.

A catalog entry should contain the following attribute groups:

| Attribute Group | Example | Why |
|---|---|---|
| Name and version | object-storage / v1 | Identifies the public contract |
| Resource kind | object, block, network, compute, database | Prevents mapping to the wrong resource class |
| Profile | standard-private, archive-private | Bounds the set of supported choices |
| Environment | dev, staging, prod | Applies matching SLOs and policies |
| Location/compliance | allowed regions, data residency level | Avoids moving data to disallowed places |
| Required features | encryption, private access, versioning | Evaluates true compatibility |
| Inputs & defaults | retentionDays, size, capacity | Drives form generation and validation |
| Outputs | resourceRef, accessBindingRef, endpoint | Enables integration without exposing secrets |
| Lifecycle | create, update, resize, delete, retain | Avoids promising unsupported backend operations |
| Owner and support | team, docs, escalation path | Operates as an internal product |

The **contract version** does not have to match the **IaC module version**. Capability v1 can be served by module v3 or service adapter v2, as long as it still meets the contract. Conversely, bumping a module major version may alter semantics and require migration for existing resources.

### Example Developer Request

The following format is an **illustrative schema for learning**, not a standard of Kubernetes, Backstage, Terraform, or any provider:

~~~yaml
apiVersion: platform.example.org/v1
kind: ServiceEnvironment
metadata:
  name: order-api-staging
spec:
  ownerTeam: commerce
  environment: staging
  region: vn-zone-a
  template:
    name: web-api
    version: "2"
  resources:
    compute:
      capability: container-service
      profile: small
      replicas: 2
    network:
      capability: service-connectivity
      exposure: internal
      allowedCallers:
        - checkout-api
    storage:
      - name: invoices
        capability: object-storage
        profile: standard-private
        versioning: true
        retentionDays: 90
~~~

Users do not select a specific Terraform workspace, module source, cloud account, or subnet. Those details are governed by the platform team's catalog, regional configurations, policies, and implementation registry.

### Normalized Inputs

The resolver should receive a **validated and normalized** structure: valid owner ID, allowed region, catalog profile, applied defaults, requester identity, and pinned capability version. For example, a request omitting exposure can be normalized to **internal** if the contract states that as the default.

However, defaults must not make high-risk assumptions. The system must not guess a region for data subject to residency regulations, or guess a production data deletion policy when the user omits it.

## 5. Mapping Registry: Data for Backend Selection

The registry should store each **implementation** as an identifiable, versioned object rather than scattering if/else chains across portal, API, and workflows.

Illustrative internal configuration example:

~~~yaml
apiVersion: platform.example.org/v1
kind: CapabilityImplementation
metadata:
  name: object-storage-standard-private
  revision: "2026-11-15"
spec:
  capability: object-storage
  contractVersion: "v1"
  profile: standard-private
  supportedEnvironments:
    - dev
    - staging
    - prod
  supportedRegions:
    - vn-zone-a
  requiredFeatures:
    - private-access
    - encryption-at-rest
  supportedFeatures:
    - versioning
    - retention-days
  provisioner:
    kind: terraform-module
    source: git::https://git.example.org/platform/modules/object-store.git
    version: "v3.2.1"
    runner: platform-terraform
  parameterBindings:
    resourceName: generatedName
    region: request.spec.region
    owner: request.spec.ownerTeam
    versioning: request.spec.resources.storage.versioning
    retentionDays: request.spec.resources.storage.retentionDays
  outputBindings:
    storageRef: outputs.bucket_ref
    accessBindingRef: outputs.workload_access_ref
  ownerTeam: platform-storage
~~~

The example shows a mapping with enough information to select and invoke a module; paths like **request.spec.resources.storage.versioning** are illustrative convention syntax, not a built-in expression language. In a real system, the **binding language** must be defined, type-checked, and strictly bounded; never evaluate arbitrary user-supplied expressions.

**The registry does not replace the catalog.** The catalog publishes what developers may use. The registry records concrete implementations that fulfill that promise. A single profile can have multiple implementations for different regions or infrastructure generations.

### Selection Algorithm

A resolver can walk through deterministic steps:

1. Find implementations matching the **capability** and accepted **contractVersion**.
2. Filter by environment, region, runtime type, and required features.
3. Exclude deprecated implementations or those lacking permission in the target tenant/account.
4. Check quota, policy, and sensitive-data constraints before building a plan.
5. Select using **published, versioned priority rules**: e.g., region affinity, availability, service tier, and cost policy.
6. If no suitable option exists, return **CAPABILITY_UNAVAILABLE** with the missing conditions. If multiple tied options remain with no tie-breaker rule, return **MAPPING_AMBIGUOUS** and block provisioning.
7. Record **mappingRevision, implementation ID/version**, and selection rationale in the operation for reproducibility.

For production workloads, **do not automatically fail over to another region** just to make creation succeed when that change affects data residency, latency, or operational contracts. Fallback is only valid if documented and agreed to by the user in advance.

### Resolver Pseudocode

~~~text
resolve(request, catalog, registry, policy):
    normalized = validateAndNormalize(request, catalog)
    authorize(normalized.owner, normalized.environment)
    enforceProductPolicy(normalized, policy)

    candidates = registry.find(
        capability = normalized.capability,
        contractVersion = normalized.contractVersion
    )
    candidates = filterSupportedRegionAndEnvironment(candidates, normalized)
    candidates = filterRequiredFeatures(candidates, normalized)
    candidates = filterActiveImplementations(candidates)

    if candidates is empty:
        return error("CAPABILITY_UNAVAILABLE", missingRequirements)

    selection = chooseByVersionedPriorityRules(candidates, normalized)
    if selection is ambiguous:
        return error("MAPPING_AMBIGUOUS", candidateIds)

    bindings = typeCheckAndBind(selection, normalized)
    plan = buildDependencyPlan(selection, bindings)
    return persistResolvedPlan(
        normalizedRequest = normalized,
        selectedImplementation = selection.idAndVersion,
        mappingRevision = selection.mappingRevision,
        plan = plan
    )
~~~

The resolver must decide based on persisted input data and deterministic versioned rules. Capacity information changing between planning and apply can cause failures; that must be handled during provisioning, not used as a reason to hide a backend swap.

## 6. Choosing an IaC Module, Managed Service, or Controller?

No single backend is optimal for every capability. **IaC** manages infrastructure configuration and changes through desired state and state/plan. **Managed service APIs** fit when a resource product is already provider-managed with a dedicated interface. **Controllers/operators** fit when resources require continuous reconciliation inside a cluster or long-running control plane.

| Criterion | IaC Module | Managed Service API | Controller/Operator |
|---|---|---|---|
| Typical tasks | Buckets, VPCs, IAM, DNS, foundational clusters | Creating database instances, tenants, streams, namespaces via product API | Deployments, services, secret references, CRDs |
| State model | Runner state + plan/apply | Resource ID and status returned by API | Desired/observed state and reconcile loop |
| Change cadence | Typically per operation/batch | Asynchronous per API/provider | Frequent, event-driven or periodic |
| Control points | Locking, state, plan, provider version | API quotas, idempotency, eventual consistency | CRD/schema, reconciliation, controller permissions |
| Risk scenarios | State drift, module swaps, resource replacement | Rate limits, timeouts, partially created resources | Broken reconcile loops, stuck resource finalizers |
| Output style | Non-sensitive module outputs | Provider resource reference/endpoint | Conditions, references, observed generation |

These technologies are **not mutually exclusive**. A workflow can use IaC to create a bucket, a service API to register access permissions, and a controller to generate application connection configs. In such designs, each resource must have **one clear desired-state owner**; if two mechanisms edit properties of the same resource, they can continuously overwrite each other.

### When to Prefer IaC Modules

Use IaC modules when managing foundational infrastructure with declarative configuration, plan-based changes, dependency-graph resources, and standard change review/control processes—for example, buckets or private networks with relatively stable configurations.

IaC modules **do not automatically solve** quotas, permissions, state storage, concurrency locking, drift, policies, version upgrades, or data deletion. Those belong to the orchestration and operations platform.

### When to Prefer a Resource Provisioning Service

Use an adapter to a managed service API when that service has its own lifecycle contract, observability, SLA, and business logic beyond IaC configuration scope—for example, an internal database tenant provisioning system, shared Kafka topics, or a specialized data service with specific policies.

The platform team must verify whether the API creates asynchronously, how idempotency actually behaves, whether update/delete are supported, and how status is returned. **An API returning 202 Accepted only confirms request acceptance**, not that the resource is ready.

### When to Prefer a Controller/Operator

Use a controller when resources must be continuously maintained inside a system with a control loop, such as a Kubernetes Deployment or Custom Resource. Controllers must have least-privilege RBAC, clear status rules, finalizer/deletion handling, and bounded reconciliation scope.

For a controller, **reconcile** does not mean simply "re-run IaC on every event." It must compare observed state against desired state, act safely, and publish conditions users can understand.

## 7. Mapping Three Capabilities: Compute, Network, and Storage

To avoid generic registry designs, let's examine three scenarios requiring multiple backend types.

### 7.1. Compute: Small Profile to Running Workload

**Request:** `container-service`, profile `small`, two replicas, staging environment.

**Mapping rules:**

- If the environment runs on a platform-supported container cluster and the `small` profile exists, map to the platform-managed workload template.
- The `small` profile is bound in the catalog to CPU and RAM requests/limits, autoscaling policy, and update schedule; developers are not asked to pick a node group.
- The adapter uses a platform controller or chart/module to create/adjust the Deployment, ServiceAccount, service discovery, and telemetry.
- Report Ready only when the controller has observed the new spec and met committed resource conditions; distinguish **workload Ready** from **apply command accepted**.

**Do not assume:** Kubernetes is always the answer; if the product also includes serverless, the resolver must inspect published runtime/capability rules and constraints on timeouts, concurrency, and scale-to-zero.

### 7.2. Network: Access Intent to Connectivity Policy

**Request:** `order-api` has an internal endpoint; `checkout-api` is allowed to call it; no public access.

**Mapping rules:**

- The source identifier is a **service identity**, not just a static IP or display name.
- The resolver chooses a valid networking implementation for the active region and runtime.
- The adapter configures an internal Service/DNS, network policy, firewall rules, or service mesh authorization depending on the backend.
- If creating a policy requires an endpoint or identity to exist first, the workflow must represent that dependency.
- Test traffic from an allowed caller and a disallowed caller to verify effective policy.

**Do not assume:** permitted network connectivity equals permission to read data. Many systems also require mTLS, tokens, or application-level authorization checks.

### 7.3. Storage: "Private" Profile to Secure Data Store

**Request:** `object-storage` `standard-private`, versioning, 90-day retention.

**Mapping rules:**

- The resolver picks an implementation satisfying the region and required features: private access, encryption, and compatible lifecycle policies.
- An IaC adapter can create the bucket and policy; a managed service adapter can create a storage namespace and issue a private access binding.
- Outputs return **storageRef** and **accessBindingRef**, never static access keys directly.
- Retention must be interpreted accurately: **lifecycle expiration, object lock/immutable retention, and backups are distinct capabilities**. If the product promises data cannot be deleted for 90 days, the mapping must select a backend and configuration that truly enforce that commitment; setting `expirationDays=90` is not enough.

**Risks to block:** silently switching from private to public when a backend lacks private permissions, disabling encryption to save cost, or deleting a populated bucket due to a resource name change.

## 8. Implementation Example: IaC Adapter

Suppose the object-storage implementation uses Terraform. A **platform-managed root module** can invoke an approved module:

~~~hcl
terraform {
  required_version = ">= 1.6.0"
}

module "object_store" {
  source = "git::https://git.example.org/platform/modules/object-store.git?ref=v3.2.1"

  resource_name  = var.generated_resource_name
  region         = var.region
  owner_team     = var.owner_team
  versioning     = var.versioning
  retention_days = var.retention_days
}

output "storage_ref" {
  value = module.object_store.storage_ref
}

output "access_binding_ref" {
  value = module.object_store.access_binding_ref
}
~~~

This is an **illustrative root-module structure snippet**. It assumes the internal module exposes those variables and outputs; it cannot run standalone without defining variables, providers, backend state, and an actual module. The example Git source is not a real public module repository.

A standard platform flow should include:

1. **Generate a plan from the resolved mapping:** attach request ID, resource ID, owner, implementation version, and normalized variables.
2. **Inspect the plan:** detect create/modify/replace/delete; block dangerous actions such as replacing a production bucket without appropriate approval policies.
3. **Run apply via a least-privilege runner:** the execution environment is scoped per account/tenant, records audit information, and controls concurrency.
4. **Store state safely:** encrypted state backend, access control, versioning/backups per operational requirements, and concurrency locking or equivalent protection.
5. **Observe outcomes:** verify the actual resource exists, compliance passes, and links are established; handle provider eventual consistency.
6. **Publish output references:** map module outputs to the capability's output contract; keep credentials out of APIs, portals, or logs.

**Note on state:** state locking prevents two concurrent applies from modifying the same state, but does not by itself prevent two different states from managing the same resource. Unified resource IDs and ownership rules in the registry/service catalog are required.

**Note on secrets:** marking a Terraform output as sensitive only restricts display in certain interfaces; the value can still exist in state. Prefer **identity-based access** and references to a secret manager instead of passing raw secrets through outputs.

### Output Mapping at the Product Level

~~~yaml
status:
  phase: Ready
  implementation:
    id: object-storage-standard-private
    revision: "2026-11-15"
    provisionerVersion: "v3.2.1"
  resources:
    - capability: object-storage
      name: invoices
      resourceRef: storage://commerce/order-api-staging/invoices
      accessBindingRef: identity://commerce/order-api-staging/storage
  conditions:
    - type: Configured
      status: "True"
    - type: AccessPolicyVerified
      status: "True"
~~~

URIs and status fields are illustrative only. They must be **durable platform-level references**, capable of authorization checks upon lookup; do not force consumers to depend on cloud bucket names or cluster addresses unless the product contract requires it.

## 9. Implementation Example: Managed Service Adapter

Suppose the IDP uses an internal database service with an API to provision database tenants. A developer requests **managed-postgres / small / private**. The resolver picks adapter **db-service-v2** if the service's region, backups, and SLA satisfy the capability contract.

An adapter can follow a business interface like this:

~~~text
interface Provisioner {
    validate(resolvedRequest) -> ValidationResult
    plan(resolvedRequest) -> PlannedChanges
    apply(operationId, desiredState) -> ProvisioningReference
    observe(provisioningReference) -> ObservedState
    update(operationId, desiredState) -> ProvisioningReference
    delete(operationId, resourceRef, deletionPolicy) -> ProvisioningReference
}
~~~

This is pseudocode for an **adapter contract**, not a standard product API. An implementation may fold apply/update into reconcile, or may not support exact plans. If a backend cannot return a detailed plan, the interface must state the limits of change estimation rather than fabricating certainty.

Suppose the database service receives:

~~~http
POST /internal/v2/database-tenants
Idempotency-Key: env-order-api-staging-db-v1
Content-Type: application/json

{
  "resourceId": "commerce/order-api-staging/orders",
  "profile": "small",
  "region": "vn-zone-a",
  "privateOnly": true,
  "backupPolicy": "daily-7d"
}

HTTP/1.1 202 Accepted
Location: /internal/v2/operations/db-381

{ "operationId": "db-381", "state": "Provisioning" }
~~~

The platform workflow must poll or listen for events until the resource is **Ready**, then verify the endpoint, access permissions, and applied policies. **Location** holds the operation path for tracking; a 202 status does not mean the database can serve the application yet.

On timeout, the adapter must not blindly fire multiple POST requests without idempotency and risk creating duplicate tenants. It must query by **resourceId** or idempotency key if supported by the service, then reconcile the outcome.

A stateful resource with data requires different **update/delete** handling than ephemeral compute. The adapter must honor backup rules, retention windows, deletion confirmations, and data handover workflows; never perform a blind "rollback = delete."

## 10. Dependency Planning and Multi-Resource Lifecycles

A `ServiceEnvironment` request typically maps to **multiple interdependent operations**, not a single standalone call:

~~~mermaid
flowchart LR
    A["Validate / authorize"] --> B["Resolve mapping versions"]
    B --> C["Provision workload identity"]
    C --> D["Provision object storage"]
    C --> E["Provision internal networking"]
    D --> F["Bind storage access"]
    E --> G["Publish internal DNS"]
    F --> H["Create / update workload"]
    G --> H
    H --> I["Observe conditions + publish Ready"]
~~~

The order above is illustrative only. Depending on the backend, the workload may be created first and policies finalized later, or multiple branches may run in parallel once identity exists. The resolver/workflow must build a **dependency graph** from real constraints rather than ordering resources alphabetically or by YAML key order.

### Operation State vs. Resource State

Record separately:

- **Operation state:** Pending, Validating, Planned, Applying, Verifying, Succeeded, Failed, Cancelled.
- **Resource state:** Pending, Reconciling, Ready, Degraded, Deleting, Deleted, or corresponding contract-defined states.
- **Conditions:** e.g., PolicyAccepted, NetworkReady, StorageAccessReady; each condition carries an observation timestamp, reason, and helpful details.

An update operation can be **Failed** while the previous version of the workload remains **Ready**. Returning a single generic "Failed" label without distinction can mislead developers into thinking their application is down.

### Operational Invariants

| Invariant | How to Achieve It |
|---|---|
| Every resource has one clear owner | Stable resource ID, team metadata, and resource inventory |
| Repeated requests do not create duplicate resources | Idempotency keys, state lookup, reconciliation |
| Re-provisioning after failure does not destroy data | Separate create/update/delete; data-aware compensation |
| Changes cannot escalate privileges | RBAC/ABAC at the platform API and least privilege at the runner |
| Never mark Ready prematurely | Verify conditions and `observedGeneration` |
| Never silently swap backends | Pin mapping revisions, record selection, intentional migrations |
| Decision-makers are traceable | Audit request, policy decision, plan, adapter, operation |

**Rollback** across multiple systems is not an atomic transaction. If networking succeeds but storage fails, the workflow should report clear partial state, retry the failed step according to rules, or execute defined compensation. Never automatically delete user data just to make things "look clean."

## 11. Where Do Policy Guardrails Sit in the Mapping Pipeline?

Selecting an implementation is a policy-enforced decision, but not the only control point.

| Layer | Typical Policies | Desired Outcome |
|---|---|---|
| Product contract | Capability types, defaults, allowed features | Developers only see platform-supported choices |
| Admission | Schema validation, team/environment permissions, quotas | Early rejection of invalid requests |
| Resolver | Valid regions, mandatory encryption, private/public, supported versions | Never choose a backend that violates the contract |
| Plan review | Destroy/replace warnings, high cost, permission changes | Appropriate approval before apply |
| Provisioner runtime | Least-privilege cloud permissions, network boundaries, secret management | Blast-radius containment if an adapter fails |
| Continuous compliance | Drift, public buckets, out-of-band policy edits | Detect and remediate/escalate deviations |

**Check at two layers:** policy at admission/resolution for fast, understandable errors; and real constraints at the backend/runtime to guard against bugs or upper-layer bypasses. Never trust a UI form that only renders valid options to block all API calls.

For instance, the **standard-private** contract requires a non-public bucket. The registry may only select modules capable of private access; the runner must also enforce policies blocking public access; and compliance checks verify the provisioned resource stays private.

Be especially careful when mappings use **shared cloud accounts or clusters**. The platform team holds broad privileges, whereas developers may only request resources within their team scope. Adapters should receive an authorized *resolved operation* with owner, environment, and resource ID—never arbitrary raw provider configurations from the client.

## 12. Versioning, Backend Swaps, and Migrations

Mapping schemas are not immutable. Backends can change due to cost, operational incidents, compliance needs, or module end-of-life. At least three version types must be managed:

1. **Capability contract version:** the developer-facing interface and promise.
2. **Mapping revision:** conditions and rules for selecting implementations.
3. **Implementation version:** IaC module code, adapter, or executing controller.

For example, developers continue using **object-storage/v1** while a new mapping revision selects module v3.3.0 for **new** resources. Existing resources can remain pinned to v3.2.1 until an appropriate upgrade workflow runs.

### Safe Rollout Practices

- **Validate with contract tests:** identical standard requests must produce equivalent outcomes and policies across old and new implementations.
- **Canary by team/region:** limit the number of operations using a new mapping revision; monitor errors, latency, and unexpected replace actions.
- **Separate new creation from migration:** changing the mapping for new requests does not mean automatically migrating existing resources to another provider.
- **Approve destructive changes:** moving databases, changing data storage regions, or altering volume types requires backup, data transfer, recovery testing, and cutover workflows.
- **Valid rollback path:** rolling back a mapping revision works for unprovisioned requests; resources already created on a new backend may require a dedicated plan rather than simply changing a version number.
- **Version observability:** the catalog and operations record implementation ID/revision; teams can count how many resources remain on deprecated versions.

Never promise **zero downtime** or **portability** across providers solely because two adapters return the same output schema. Data characteristics, performance, HA, consistency, backups, and networking can differ. Contract tests must cover everything promised by the product.

## 13. Contract Testing from Request to Backend

Testing must prove **outcomes match product intent**, not merely that a module ran without errors.

### Minimum Test Matrix

| Scenario | Expected Verification |
|---|---|
| Catalog-compliant request | Resolver picks the right capability and implementation version |
| Unsupported region | No policy-violating fallback; error lists allowed regions |
| Profile needs unsupported feature | Implementation lacking corresponding encryption/backup/HA is excluded |
| Two equal-priority mappings | Ambiguity detected; no random choice |
| Repeated request after network timeout | No duplicate resource created; operation can resume |
| Quota/cost policy rejection | Apply never runs before policy passes |
| Storage created, access binding failed | Partial state recorded and safe retry/compensation runs |
| Provider returns 202 Accepted | Ready only after observe/verify steps |
| New mapping revision | Old requests remain traceable; migration does not run outside policy |
| Deleting environment with retention | Data retention and access rules are honored |
| Resource modified out-of-band | Drift detected and acted upon per policy |
| Output contains secret | Blocked from API/logs/catalog or converted to secret reference |

### Test Layering

- **Schema/unit tests:** validate requests, defaults, bindings, version policies, and selection algorithms.
- **Adapter contract tests:** verify inputs, outputs, idempotency, error states, and lifecycle in a test environment.
- **Integration tests:** run the flow from API to backend, verifying actual resources and access permissions.
- **Failure-injection tests:** simulate rate limits, timeouts, provider unavailability, partial failures, and mid-run worker loss.
- **Migration tests:** test upgrades/downgrades involving permission changes, resource replacement, and retained data.

Tests that only compare rendered YAML against expected YAML can miss serious bugs: a "private" bucket in the final YAML might still be exposed publicly by another policy. Effective backend state must be verified in appropriate integration tests.

## 14. Operating Mappings and Incident Handling

Treat mapping rules as **a running product component**. Every mapping entry needs an owner, reviewers, support tier, dashboards, and runbooks.

| Symptom | Likely Cause | Handling Approach |
|---|---|---|
| CAPABILITY_UNAVAILABLE | Region/profile/feature lacks an implementation | Suggest valid choices or open a capability request |
| MAPPING_AMBIGUOUS | Two rules match with no tie-breaker | Fix registry/priorities and test before release |
| PLAN_REQUIRES_REPLACEMENT | IaC plans to replace a data-bearing resource | Block apply, assess impact, and plan migration |
| PROVIDER_RATE_LIMIT | Backend API throttled | Retry with backoff and jitter; limit concurrency |
| OPERATION_TIMEOUT | Backend unfinished or event lost | Query by operation/resource ID; avoid non-idempotent re-creation |
| DRIFT_DETECTED | Out-of-control-plane change | Compare desired/actual, distinguish emergency changes, reconcile safely |
| OUTPUT_BINDING_FAILED | Backend omitted required output | Keep non-Ready status; fix adapter or contract |
| DELETE_BLOCKED_BY_RETENTION | Data retention period has not expired | Retire compute/permissions if possible; publish retained data and eligibility date |

A good error states a **searchable code**, resource/operation ID, failing condition, remaining resource state, and remediation guidance. Never surface raw stack traces, tokens, secrets, or internal cloud permissions in the portal.

**Traceability** must connect:

- Request ID and calling user/account.
- Team, environment, capability/profile, and contract version.
- Mapping revision, selected implementation, rationale, and operation ID.
- IaC run or provider operation, resource IDs, status, and per-step timestamps.
- Policy decisions, approvals, estimated cost, and support links.

During an incident, a platform engineer must be able to answer: "Why was staging created with module A while production uses service B?", "Which requests were affected by yesterday's rule change?", and "Is this resource allowed to be deleted yet?"

## 15. Evaluating Mapping Layer Quality

Metrics should not stop at the number of successful Terraform runs. Also measure the product capabilities developers actually receive.

| Metric | Calculation / Perspective | What It Reveals |
|---|---|---|
| **Mapping coverage** | Share of published capability/profile/region combos with at least one supported implementation | Gaps between catalog and infrastructure |
| **Resolution success rate** | Valid requests finding a unique, feature-compliant mapping | Registry quality and ability to meet demand |
| **Time to resolved plan** | Time from valid request to runnable plan | Latency across catalog, policy, and resolver |
| **Time to Ready p50/p95** | From valid request to resource meeting Ready conditions | End-to-end efficiency per backend |
| **Provisioning failure rate** | Operations failing at apply/verify, separated from policy rejections | Implementation and provider reliability |
| **Manual intervention rate** | Share of standard operations requiring human help | Self-service maturity |
| **Drift rate and MTTR** | Deviations detected and time to resolve | Ability to uphold post-creation commitments |
| **Developer satisfaction** | Ease of picking profiles, understanding errors, tracking status | Internal experience quality |

For example, if the catalog advertises 12 capability × profile × region combinations but the registry only has working implementations for 9, then **coverage = 9/12 = 75%** if all 12 are genuinely published as supported. Combinations restricted by per-environment policies must be counted according to catalog definitions to avoid misleading numbers.

Do not lump **Rejected by policy**, **Unsupported by mapping**, and **Failed by provider** into a single generic failure. Each points to different improvements: form/policy design, adding backend capabilities, or improving provisioning reliability.

An SLO target such as "95% of standard staging requests reach Ready within 15 minutes" is only an **example of target setting**. Actual thresholds must be chosen based on resource type, measured data, backend dependencies, and internal commitments.

## 16. Practical Scenario: One Request, Two Ways to Provision Storage

The **analytics** team needs a private object store in staging with versioning and 30-day data retention. The IDP has two implementations:

- **Implementation A — Terraform module v3.2:** supports private access, encryption, versioning, and lifecycle expiration in region `vn-zone-a`.
- **Implementation B — Managed storage service v2:** supports private access, encryption, and versioning in `vn-zone-a`, but does not yet support automated lifecycle expiration configuration.

The capability contract allows users to declare **retentionDays** and commits the platform to enforcing the published rule. The request specifies `retentionDays: 30`.

### Mapping Outcome

A satisfies the mandatory features; B **does not satisfy** them without an additional component responsible for enforcing lifecycle expiration. The resolver selects A provided A passes policy, quota, and region checks. Do not choose B simply because B's API responds faster or costs less.

If a platform-operated lifecycle manager is added, B could become a new **composite implementation**. In that case, dependencies and owners must be documented: the storage API creates the namespace, the lifecycle manager configures retention rules, and the reconciler verifies all conditions before returning Ready.

The scenario changes if `retentionDays: 30` means data **cannot be deleted before 30 days** (immutable retention) rather than **automatically expiring after 30 days**. Both A and B must be re-evaluated under that new semantics. Mapping cannot be correct if the product contract uses an ambiguous field.

### Discussion Questions

1. If A supports the region but quota is exhausted, what error should the resolver return, and is failover to another region allowed?
2. If B returns 202 and then stops responding for 10 minutes, how does the adapter verify whether the resource already exists before retrying creation?
3. When switching the mapping revision for new storage, how are earlier buckets managed by A handled?
4. If a Terraform plan prepares to replace a bucket containing data, what conditions must block apply?
5. What backend information should the portal show developers without coupling them to provider details?

A solid solution features **explainable selection rules**, feature verification against actual state, pinned versions, specific error feedback, and data-handling workflows with clear owners.

## 17. Pre-Release Review Checklist for New Mappings

- [ ] Every capability has a clear schema, version, profiles, defaults, lifecycle behavior, and output contract.
- [ ] The mapping registry records implementation ID/version, owner, region/environment, feature set, and deterministic selection rules.
- [ ] The resolver does not pick randomly when multiple implementations match; unsupported/ambiguous errors have distinct codes.
- [ ] Policies for teams, quotas, networking, encryption, data, costs, and permissions are checked before execution.
- [ ] Parameter bindings validate types and values, and never execute arbitrary user-supplied expressions.
- [ ] IaC runners manage state, locking, versions, plan reviews, and least-privilege execution permissions.
- [ ] Managed service adapters handle idempotency, asynchronous status, timeouts, rate limits, and eventual consistency.
- [ ] Every resource has an owner, stable ID, mapping revision, and operation traceability.
- [ ] Workflows use a dependency graph and publish per-step status during partial failures.
- [ ] Output schemas are stable and do not leak credentials; Ready is published only when verifiable conditions are met.
- [ ] Updates, replacements, data retention, drift, deletion, and migration have dedicated policies.
- [ ] Contract/integration tests cover valid requests, policy violations, and backend failures.
- [ ] The service catalog points to documentation, owners, runbooks, dashboards, and support channels.
- [ ] Metrics for coverage, resolution, provisioning, time-to-ready, and developer experience drive periodic improvements.

### Conclusion

Mapping product requests to IaC or resource provisioning services is a core capability for operating an **Internal Developer Platform as an internal product**. Developers choose a capability described in the catalog and follow a consistent template or self-service API; the platform selects the backend based on support conditions, policies, versions, and actual state.

A well-designed mapping layer produces predictable self-service: **identical requests under the same conditions yield explainable decisions; backend changes stay controlled; failures are observable and actionable; and data and permissions remain protected throughout the lifecycle**.
