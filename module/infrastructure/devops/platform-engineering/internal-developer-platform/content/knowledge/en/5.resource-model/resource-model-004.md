# Separating User Intent from Provider Implementation Details

A developer creating a booking API usually only wants to say: “Create an HTTP service from our standardized template, provision PostgreSQL for staging, deploy the new build, and tell me when it is ready to test.” Meanwhile, to fulfill that request, the platform team may have to choose a cloud account, subnet, Kubernetes cluster, managed database, secret manager, network access rules, Terraform modules, pipelines, and monitoring policies.

If the self-service API forces users to fill in all those infrastructure parameters, the platform becomes just another wrapper around cloud tooling. The core value of an **Internal Developer Platform (IDP)** is letting users describe **what they want to achieve** while the platform decides and executes **how to fulfill it** within organizationally approved boundaries.

Within the **Resource Model** chapter of the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, this lesson explains how to design the boundary between **intent**, the **platform product contract**, and **provider implementation details**. This separation enables developers to self-create services, provision resources, and deploy along golden paths, while allowing the service catalog, templates, self-service APIs, guardrails, and operations to evolve without forcing every product team to relearn the underlying infrastructure.

> **Core idea:** Intent is a request for a capability and verifiable outcomes. Implementation details are the technical choices made to deliver that capability. A good abstraction does not hide important constraints; instead, it creates a **stable contract with transparent capabilities and status**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **intent**, **policy**, **placement**, **implementation plan**, **provider configuration**, and **observed state**.
2. Design a self-service request expressing requirements for a database, queue, runtime, or environment without coupling to provider-specific resource names.
3. Explain the roles of the product catalog, service class, capability, template, policy engine, planner, adapter, and reconciler.
4. Translate intent into a deployment plan that verifies permissions, quotas, data characteristics, provider capabilities, and rollback options.
5. Identify **non-equivalences** across providers; avoid promising illusory portability or availability.
6. Define asynchronous lifecycles, desired state, and observed state so developers know whether a request was merely accepted or the resource is truly ready.
7. Design controlled advanced/exception mechanisms instead of exposing raw cloud parameters in the standard API.
8. Evaluate success via self-service lead time, misconfiguration rates, golden path adoption, and reduced developer dependence on infrastructure expertise.

## 2. Starting from the Difference Between “What Is Wanted” and “How It Is Built”

Suppose the team building the **booking** service needs a staging database. There are two ways to write the request.

**Approach 1 — declaring provider details directly in the form:**

~~~yaml
# Illustrative example, not a real cloud configuration
provider: aws
service: rds
region: ap-southeast-1
subnetGroup: shared-private-subnets
securityGroupIds:
  - sg-example
instanceClass: db.example.medium
storageType: gp3
dbName: booking_staging
vpcId: vpc-example
backupRetentionDays: 7
~~~

This forces developers to understand networking, cloud primitives, region conventions, and SKUs. Whenever the provider changes or network topology evolves, forms and scripts referencing these fields directly may break.

**Approach 2 — declaring intent from the platform user's perspective:**

~~~yaml
# Example schema of a custom IDP, not a universal standard
apiVersion: platform.example/v1
kind: DatabaseClaim
metadata:
  name: booking-data
spec:
  serviceRef: service:org-rental/booking
  environmentRef: environment:org-rental/staging
  engine:
    family: postgresql
    majorVersion: "16"
  class: standard
  storage:
    minimumGiB: 20
  data:
    classification: internal
  access:
    consumerRefs:
      - component:org-rental/booking-api
~~~

In the second approach, the developer specifies the **capability** (PostgreSQL), **usage scope** (booking in staging), **service level** (standard), **minimum capacity**, and **authorized consumers**. The platform determines how to satisfy this using policies and actual backend capabilities.

The field <code>majorVersion: "16"</code> is kept because it can be an **application compatibility constraint**, not merely a “provider detail”. The boundary between intent and implementation is not “delete every technical parameter”; it is distinguishing **decisions the user must own** from **decisions the platform can optimize on their behalf**.

### 2.1. Four Questions to Classify Configuration Fields

When considering a new field in a self-service API, ask:

1. **Who has the best context to decide?** Developers know the PostgreSQL version or queue usage pattern; the platform knows approved subnets and IAM roles.
2. **Can the value change while preserving the application contract?** Swapping the underlying storage tier may not affect the application; changing queue delivery semantics can break processing logic.
3. **Does this field describe an outcome, a constraint, or a mechanism?** “Data must reside in an approved region” is a constraint; “subnet-123” is a mechanism.
4. **Can fulfillment of the requirement be verified?** “Needs backups restoring to a target recovery window” must map to verifiable capabilities/conditions, not just a vague “reliable” label.

Never use “abstraction” as an excuse to gloss over critical problem constraints—especially consistency, latency, recoverability, data residency, and safety limits.

## 3. Core Model Terminology

| Concept | Contents | Primary actor | Example |
| --- | --- | --- | --- |
| **Intent** | Desired capability and user constraints | Developer or service owner | “booking staging needs PostgreSQL 16” |
| **Platform product / class** | Productized capability tier with published limits, cost, and behavior | Platform product owner | Database <code>standard</code> |
| **Policy** | Mandatory rules on permissions, regions, security, quotas, and lifecycle | Security, platform, governance | “No production database access from preview” |
| **Capability** | Real capabilities of a provider/region/cluster | Platform inventory/adapter | “Supports engine version and backup mode X” |
| **Placement** | Decision on where to place a workload/resource | Platform scheduler/planner | Appropriate account, region, cluster, provider |
| **Implementation plan** | Concrete steps to achieve desired state | Planner/controller | Create database, network rules, secret reference |
| **Provider configuration** | Specific API/IaC parameters | Adapter, IaC module | SKU, subnet, IAM, storage class |
| **Observed state** | What has actually been provisioned/running | Provider/controller | Instance Ready, endpoint assigned |
| **Binding** | Authorized connection link between a workload and a resource instance | Platform controller | staging booking-api uses staging booking-db |

These layers are **related but distinct**. Validated intent does not mean the provider has created the resource. A valid plan may still hit insufficient quota at execution time. A created resource that cannot yet be accessed does not fully satisfy intent.

### 3.1. Logical Entities and Actual Instances

The model should keep **System**, **Service**, **Component**, **Resource**, and **Environment** stable, alongside instance entities like **Deployment**, **ResourceInstance**, and **Binding**.

~~~mermaid
flowchart TD
    SYS["System: rental-core"] --> SVC["Service: booking"]
    SVC --> CMP["Component: booking-api"]
    SVC --> WANT["Logical resource: booking-data"]
    ENV["Environment: staging"] --> CLAIM["DatabaseClaim: booking-data@staging"]
    WANT --> CLAIM
    CLAIM --> PLAN["Placement + implementation plan"]
    PLAN --> ACTUAL["ResourceInstance: db-123"]
    CMP --> DEP["Deployment: booking-api@staging"]
    DEP --> ENV
    DEP --> BIND["Verified binding"]
    BIND --> ACTUAL
~~~

One **logical resource** can be fulfilled by different instances in staging and production. The same logical **Environment** can be mapped to different infrastructure as the platform team evolves its architecture. Those changes do not alter the service's identity or original intent.

## 4. Reference Architecture: Separating Three Planes

An evolvable IDP design separates the **developer-facing contract**, the **platform control plane**, and **provider execution**.

~~~mermaid
flowchart TB
    DEV["Developer / CI / Template"] --> PORTAL["Portal and Self-service API"]
    PORTAL --> CONTRACT["Intent Contract + Validation"]
    CONTRACT --> CAT["Catalog / Desired State"]
    CAT --> POLICY["Policy + Capability Discovery"]
    POLICY --> PLANNER["Planner / Placement"]
    PLANNER --> CTRL["Workflow / Reconciler"]
    CTRL --> AWS["Adapter: Cloud A"]
    CTRL --> GCP["Adapter: Cloud B"]
    CTRL --> ONPREM["Adapter: On-prem / Kubernetes"]
    AWS --> OBS["Inventory + Observed State"]
    GCP --> OBS
    ONPREM --> OBS
    OBS --> CAT
    CAT --> PORTAL
~~~

The **developer-facing plane** offers meaningful choices: product type, service class, environment, required capacity, compatible version, access permissions, and request status.

The **control plane** validates schemas, authenticates callers, enforces policies, selects placement, orchestrates steps, and reconciles actual state. It encapsulates the rules that evolve as infrastructure and the organization mature.

The **execution layer** runs API, IaC, and provider-specific operations. It turns an implementation plan into real resources, configures access, and observes outcomes.

Ideally, swapping a provider impacts only the **adapter**, **capability map**, and possibly policy/placement. If a new backend cannot match the published contract, the control plane must reject the operation or prompt users to pick another class—never silently alter guarantees.

## 5. Designing the Intent Contract in the User's Language

An intent contract should expose fields developers understand and are accountable for, rather than mirroring a raw cloud API.

### 5.1. Grouping Fields into Four Categories

| Field group | Should declare | Should not require in standard flow |
| --- | --- | --- |
| **Capability** | <code>engine=postgresql</code>, <code>type=queue</code>, <code>runtime=http-service</code> | Specific managed service product name if users need not choose |
| **Compatibility constraints** | Engine major version, protocol, ordering/delivery semantics, migration needs | Internal driver or platform-managed base image versions |
| **Service tier and scale** | <code>class=standard</code>, minimum storage, load profile, supported recovery targets | Raw instance size / provider SKU for all users |
| **Scope and governance** | Service owner, environment, data classification, consumers, TTL | Specific VPC ID, subnet, security group, IAM role |

Not everything should be abstracted away. If an application genuinely depends on a region for regulatory or latency reasons, express that requirement as a **semantic placement constraint** (e.g., <code>dataResidency=approved-country</code> or selecting from an approved region list). Do not bury a critical geographic requirement inside <code>class=standard</code>.

### 5.2. Choosing a “Service Class” Instead of an SKU

A service class is a productized bundle of behaviors. Example for databases:

| Class | Purpose | Capabilities/commitments to publish |
| --- | --- | --- |
| **sandbox** | Quick, disposable experimentation | Short TTL, small quota, no production data |
| **standard** | Development or general applications | Documented backups, quotas, and support workflow |
| **business-critical** | Flows requiring high protection | HA policy, monitoring, recovery plan, controlled changes |

These are **hypothetical class names**, not universal guarantees. A class is only meaningful if documentation specifies its **provisioned capabilities**, **limits**, **available regions**, **cost or pricing model**, **support**, and **change rules**.

Never describe <code>business-critical</code> with a single line saying “production ready”; users need to know supported versions, connection limits, backup/restore behavior, and verifiable recovery guarantees.

### 5.3. Designing Enums and Extension Fields

Fields with finite option sets, such as <code>class</code>, <code>engine.family</code>, or <code>data.classification</code>, should have consistent vocabularies and documentation. When adding new values, account for older clients and upgrade paths.

Fields not guaranteed to be supported by every provider should have:

- **Capability discovery** so APIs/portals display valid choices per environment.
- **Validation** returning errors on incompatible requests instead of silently falling back.
- **Schema versioning** for controlled evolution.
- **Extension / escape hatch** for special cases with managed permissions and risks.

## 6. Example: Same Intent, Multiple Implementations

Suppose an organization operates two independent environments:

- **staging** uses provider A and shared infrastructure.
- **production** uses provider B or isolated infrastructure accounts per policy.

Developers simply submit logical intent for <code>booking-data</code> with the target environment. The platform selects the appropriate implementation.

### 6.1. Relatively Stable Intent

~~~yaml
# Hypothetical contract platform.example/v1
apiVersion: platform.example/v1
kind: DatabaseClaim
metadata:
  name: booking-data
  tenant: org-rental
spec:
  serviceRef: service:org-rental/booking
  environmentRef: environment:org-rental/production
  engine:
    family: postgresql
    majorVersion: "16"
  class: business-critical
  capacity:
    minStorageGiB: 100
  data:
    classification: confidential
    residency: approved-region-group
  access:
    consumerRefs:
      - component:org-rental/booking-api
  deletionPolicy: retain-until-approved
~~~

The developer does not specify <code>VPC</code>, <code>subnet</code>, provider account, or backup job IDs—those are **platform implementation choices**. At the same time, compatibility, data classification, and deletion policy requirements remain explicit for platform verification.

### 6.2. Implementation Mapping Table

| Intent | Provider A implementation (example) | Provider B implementation (example) | Equivalence verification |
| --- | --- | --- | --- |
| PostgreSQL major version 16 | Select managed PostgreSQL supporting version 16 | Select equivalent managed PostgreSQL | Actual engine/version, extensions, and limits |
| Class <code>business-critical</code> | Configure HA/backup/monitoring per platform bundle | Configure equivalent HA/backup/monitoring | Recovery tests, failover behavior, SLO, and support |
| 100 GiB minimum | Select allocatable and scalable storage tier per policy | Select configuration meeting storage capacity | Observed capacity, quotas, cost |
| <code>confidential</code> | Configure encryption, network, access policies | Configure equivalent controls | Access permissions and compliance checks |
| <code>approved-region-group</code> | Select organization-approved region | Select compliant location | Actual location and data residency |
| Only booking-api allowed | Create identity/secret ref and network rule | Create equivalent identity/secret ref and rule | Verify live binding and least privilege |

This table **does not claim** services from two clouds are completely identical. Differences can exist in PostgreSQL extensions, replication, connection limits, failover, APIs, backup types, costs, latency, and maintenance behavior. Each class must define the **lowest common guaranteed contract**, or split classes when semantics cannot match.

### 6.3. When Can a Provider Not Fulfill Intent?

Suppose a provider does not support the requested PostgreSQL major version in a compliant region. The platform has three defensible options:

1. **Reject with explanation:** “production in the approved region does not yet support PostgreSQL 16; choose a supported version or request an exception.”
2. **Suggest another valid class/placement:** only if the developer is authorized to choose and understands the impact.
3. **Require exception approval:** when crossing boundaries, changing versions, or using a special provider is genuinely needed with documented rationale and accountability.

The platform **must never silently downgrade the version** or move data outside residency constraints. Similarly, if a class promises recoverability that the provider cannot verify, the workflow must report **unsatisfiable intent**.

## 7. Provider Capabilities: Catalog Capabilities Before Planning

A common mistake is assuming “any database = any managed database service” and jumping straight to provisioning. That ignores differences in features, quotas, and regional availability.

The platform should maintain a **capability catalog** per backend and environment:

~~~yaml
# Hypothetical capability record; not a cloud provider schema
apiVersion: platform.example/v1
kind: ProviderCapability
metadata:
  name: database-backend-a
spec:
  workloadType: relational-database
  engines:
    postgresql:
      majorVersions: ["15", "16"]
  serviceClasses:
    - standard
    - business-critical
  allowedEnvironmentClasses:
    - non-production
    - production
  supportFlags:
    automatedBackup: true
    highAvailability: true
    privateNetworking: true
  regions:
    - region-approved-a
  status:
    observedAt: "2026-11-20T00:00:00Z"
~~~

In practice, capabilities vary by provider account, region, API version, quota, or rollout stage. A **capability flag** is an input to the planner, not sufficient proof that commitments are met. For instance, <code>automatedBackup: true</code> must be backed by actual configuration and appropriate restore testing.

### 7.1. Classifying Support Levels

- **Supported:** tested and accepted by the platform for operation under the published class.
- **Preview/limited:** has restrictions, usable only within specific scopes.
- **Unsupported:** the provider may offer the feature, but the IDP cannot yet provision or govern it safely.
- **Unavailable now:** normally supported, but currently out of quota, regionally restricted, or experiencing a provider outage.

Separating **certified capabilities** from **real-time provisioning availability** lets the portal show accurate choices rather than sending developers into workflows guaranteed to fail.

### 7.2. Placement Is a Constrained Decision

The planner chooses an execution target based on:

- Request environment and tenant.
- Data classification, data residency, network policies, and IAM.
- Version/semantics compatibility.
- Current capabilities and available quotas.
- Operational characteristics: latency, availability, recoverability, observability.
- Budget, cost center, and usage limits.
- Placement preferences if permitted, along with decision rationale.

When multiple valid placements exist, the planner can optimize for cost or latency. However, **it must never optimize by violating mandatory constraints**. Every placement decision should record a reason code and metadata for explainability and audits.

## 8. Executing from Intent to Resource Instance

A database provisioning workflow typically spans multiple asynchronous steps:

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant API as Self-service API
    participant Catalog as Catalog
    participant Policy as Policy Engine
    participant Planner as Planner
    participant Control as Reconciler
    participant Provider as Provider Adapter
    Dev->>API: Submit DatabaseClaim + Idempotency-Key
    API->>Policy: Check permissions, data, quota, environment
    Policy-->>API: Allowed
    API->>Catalog: Save desired state and operationId
    API-->>Dev: 202 Accepted + operationId
    Catalog->>Planner: Request valid placement plan
    Planner->>Provider: Check capabilities/quotas
    Provider-->>Planner: Eligible options
    Planner-->>Control: Implementation plan
    Control->>Provider: Provision resource + IAM/network
    Provider-->>Control: External ID and progress
    Control->>Catalog: Save instance ID, observed status
    Control->>Provider: Check readiness and binding
    Provider-->>Control: Result
    Control->>Catalog: Ready or Failed + reason
    Dev->>API: Query operationId
    API-->>Dev: Status, result, endpoint/ref
~~~

This flow illustrates one architecture; real systems may merge steps or use event buses, GitOps, Kubernetes controllers, Terraform, or workflow engines. What matters is **distinguishing when the API accepts intent from when the backend finishes fulfilling it**.

### 8.1. Consistent State Modeling

A straightforward state model for operations:

| Phase | Meaning | What developers need to see |
| --- | --- | --- |
| <code>Accepted</code> | Request is valid and recorded | Request ID, how to track it |
| <code>Planning</code> | Selecting a compliant implementation plan | Evaluated constraints, reason for waiting |
| <code>Provisioning</code> | Provider is allocating resources | Progress and last updated timestamp |
| <code>Configuring</code> | Applying permissions, network, bindings, checks | Not yet usable by workloads |
| <code>Ready</code> | Usage preconditions verified | Instance ID, bindings, permitted connection info |
| <code>Failed</code> | Cannot fulfill, concrete error recorded | Reason code, remediation/retry steps |
| <code>Deleting</code> | Deprovisioning per policy | Impact and data retention status |
| <code>Deleted</code> | Deprovisioning complete or marked per retention | Evidence, audit/tombstone |

Do not assume every failure can be cleanly rolled back. For instance, the provider may create the database but fail while configuring access permissions; the resource exists, yet the intent is **not Ready**. The controller must compensate, continue reconciling, or escalate per policy—never spawn endless duplicate instances on retries.

### 8.2. Desired, Planned, and Observed

A sample status response:

~~~yaml
apiVersion: platform.example/v1
kind: DatabaseClaim
metadata:
  id: claim-7f2a
  name: booking-data
  generation: 3
spec:
  environmentRef: environment:org-rental/staging
  engine:
    family: postgresql
    majorVersion: "16"
  class: standard
status:
  observedGeneration: 3
  phase: Ready
  resourceInstanceRef: resource-instance:org-rental/ri-a125
  placement:
    backendRef: provider-backend:db-a
    region: region-approved-a
  conditions:
    - type: Provisioned
      status: "True"
      reason: ProviderConfirmed
    - type: Bound
      status: "True"
      reason: ConsumerAccessVerified
~~~

This is an **illustrative snapshot** after the controller finishes. The <code>status</code> block is not user-editable input to declare readiness; actual data must come from authoritative controllers/providers. When checks run asynchronously, record observation timestamps and sources to detect stale status.

## 9. Adapters: Where Provider Details Are Allowed to Live

A **provider adapter** translates an implementation plan into concrete actions: calling cloud APIs, applying IaC modules, invoking Kubernetes operators, or configuring managed services.

A conceptual adapter interface:

~~~typescript
// Pseudocode illustrating an adapter contract, not an existing SDK
type Plan = {
  claimId: string;
  backendId: string;
  engine: "postgresql";
  class: "standard" | "business-critical";
  requiredVersion: string;
  placement: { region: string; networkProfile: string };
};

type ProvisionResult = {
  externalResourceId: string;
  phase: "Provisioning" | "Ready" | "Failed";
  reasonCode?: string;
};

interface DatabaseAdapter {
  checkCapabilities(plan: Plan): Promise<{ supported: boolean; reasons: string[] }>;
  provision(plan: Plan, operationId: string): Promise<ProvisionResult>;
  observe(externalResourceId: string): Promise<ProvisionResult>;
  reconcile(plan: Plan, externalResourceId: string): Promise<ProvisionResult>;
  deprovision(externalResourceId: string, policy: string): Promise<ProvisionResult>;
}
~~~

This contract intentionally **does not assume every provider behaves identically**. Standardize reason codes and lifecycles at the platform layer while encapsulating provider specifics inside adapters.

### 9.1. Responsibilities of an Adapter

1. Map plan parameters to provider API/schema inputs.
2. Verify capabilities and versions on the selected backend.
3. Attach tags/labels for tracing <code>claimId</code>, service, environment, owner, and cost center.
4. Create or update idempotently to prevent duplicate resources on retry.
5. Observe state and return categorized errors.
6. Protect credentials via proper identity/secret management without storing them in the catalog.
7. Support deprovisioning in line with retention policies and real constraints.

### 9.2. Do Not Leak Implementation Details into High-Level APIs

If the portal presents every developer with 30 fields like <code>subnetGroup</code>, <code>instanceClass</code>, <code>iamPolicyArn</code>, <code>machineType</code>, and <code>clusterContext</code>, the abstraction has failed.

However, **this does not mean hiding everything**: developers and operators still need visibility into **chosen placement**, estimated costs if sourced reliably, actual status, provider-specific docs during incident debugging, and class limits. Those belong in an **observability/advanced view** or admin pages, not as mandatory fields in standard intent requests.

## 10. Policies and Guardrails: Self-Service Within Approved Boundaries

Separating intent from provider configuration only works when **policies are enforced before and during provisioning**.

| Rule | Logical enforcement point | Example |
| --- | --- | --- |
| Who can request | API/authz | Developers can only create resources for authorized services |
| Which resources are allowed | Catalog + policy | Production only allows certified classes |
| Where data resides | Policy + planner | Confidential data only in approved region groups |
| Quotas and budgets | Policy + inventory | Total storage or instance count caps per team |
| Authorized consumers | Binding policy | Staging workloads cannot bind to production databases |
| Secrets and encryption | Adapter + security controls | Enforce secret manager and encryption profiles |
| Resource retirement | Lifecycle policy | Production databases require retention and deletion approval |

Guardrails must be **verifiable conditions**, not just wiki guidelines. Self-service APIs should return **blocking reasons and remediation paths** so developers can fix requests themselves.

### 10.1. Example Semantic Policy

~~~text
ALLOW creating DatabaseClaim when:
  - requester is authorized to act on serviceRef and environmentRef;
  - service lifecycle permits resource creation;
  - class is in the environment's supported class set;
  - engine/version is supported by a backend at a valid placement;
  - data classification and data residency constraints are satisfied;
  - quotas and budgets permit the allocation;
  - consumerRefs are valid and do not violate environment boundaries.

If denied:
  - create no resources;
  - return a specific code, offending field, and permitted options;
  - record appropriate audit logs without leaking other tenants' data.
~~~

In particular, possessing a **valid resource ID does not imply access permission**. The platform must enforce authorization on claim creation, status queries, binding creation, class changes, and deletion.

### 10.2. Fail Fast Early and Re-verify at Execution Time

Validating once at the portal is insufficient. Between planning and execution, quotas, policies, pricing, capabilities, or caller permissions can change. High-risk steps must re-evaluate rules accordingly.

For example:

- The planner saw version 16 supported, but by execution time the region ran out of quota.
- The user had permission to create staging resources at submission time, but the service was retired before provisioning finished.
- Data classification was elevated, invalidating the previously selected placement.

Controllers need ways to **halt, replan, compensate, or request intervention**. Never treat a stale planning decision as an eternal permit.

## 11. Service Creation and Deployment Are Also Intent Problems

Intent separation applies beyond databases. For runtime workloads, a developer may want “an HTTP service receiving traffic from the gateway and running in staging.”

~~~yaml
# Example service deployment intent
apiVersion: platform.example/v1
kind: ApplicationDeployment
metadata:
  name: booking-api-staging
spec:
  componentRef: component:org-rental/booking-api
  environmentRef: environment:org-rental/staging
  artifact:
    imageDigest: sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
  workloadClass: standard-http
  replicas:
    minimum: 2
  exposure:
    visibility: internal
    protocol: https
  resources:
    databaseClaimRef: claim:booking-data
~~~

The developer does not submit Helm charts, namespaces, ingress controllers, pod security profiles, or cloud load balancer SKUs. The golden path and control plane handle deployment mechanics.

Even so, the **HTTP service contract** must state its guarantees: health checks, graceful shutdown, readiness, rollback, TLS, version rollouts, and traffic handling. Workloads needing GPUs, low-latency networking, or custom topologies may require a different **workload class** or documented advanced features.

### 11.1. Separating Templates from the Runtime Contract

**Templates** generate initial scaffolding: source code, tests, CI config, manifests, and docs. The **runtime contract** is the long-term deployment environment contract. A service scaffolded from a template today may keep running for years while underlying infrastructure changes.

Do not let template names or repository layouts become runtime identities. Likewise, avoid forcing every backend change to re-render templates and manually patch hundreds of repositories; the control plane should handle standardizable changes transparently while preserving compatibility.

## 12. What Should Not Be Over-Abstracted

An abstraction succeeds when it lowers cognitive load while still letting users understand real consequences. The following differences can alter application logic:

| Difference | Why it matters | How to represent it |
| --- | --- | --- |
| Queue delivery semantics | At-least-once can cause duplicate processing, requiring idempotency | Explicit delivery capability/contract |
| Message ordering | Some business flows require per-key ordering; providers differ | Required attribute or specialized class |
| Transactions/isolation | Affects data correctness | Published engine/version/capabilities |
| Engine extensions | Migrations may fail if extensions are missing | Compatibility constraints and validation |
| Network latency/location | Affects UX, deadlines, residency | Explicit placement constraints |
| Backup/restore semantics | “Has backups” does not guarantee arbitrary RPO/RTO | Recovery class and verification tests |
| Storage consistency | Affects read/write behavior and consistency | Per-workload contract |
| Limits and throttling | Applications fail when thresholds are hit | Visible quotas/limits |
| Cost model | Same class may cost differently across regions/providers | Sourced estimates with dates |

No universal database abstraction erases every difference. The practical goal is to **standardize common needs**, **publish impactful limits**, and **route special cases through controlled paths**.

### 12.1. Three Levels of Portability

Distinguish:

1. **Portable intent:** the same request can be parsed and evaluated by multiple backends.
2. **Portable deployment workflow:** backends can be fulfilled via the same API with consistent progress tracking.
3. **Portable data/application:** data, behavior, extensions, topology, and migration downtime meet real requirements when switching providers.

Achieving level 1 **does not prove** level 3. For example, identical PostgreSQL claims on two clouds do not guarantee identical extension support or backup strategies. If portability is a product goal, invest in **contract tests**, migration procedures, and explicit documentation of capability gaps.

### 12.2. When Should Users Choose the Provider?

Some scenarios have clear business or technical justification:

- Customer contracts mandate specific infrastructure or regions.
- A service relies on provider-specific capabilities.
- Cost or latency differs significantly and users are authorized to decide.
- Experimenting with a new backend feature not yet on the main golden path.

In these cases, offer **placement preferences** or an **advanced class** from a policy-approved list. Letting users select a provider does not mean letting them bypass guardrails or pass raw parameters unchecked.

## 13. Escape Hatches and Time-Bound Exceptions

If every special request is forbidden, developers tend to build shadow infrastructure outside the IDP. If anyone can pass raw Terraform/cloud parameters, the resource model loses consistency. You need a **governed escape hatch**.

Example:

~~~yaml
# Illustrative exception request
apiVersion: platform.example/v1
kind: PlatformExceptionRequest
metadata:
  name: booking-db-extension
spec:
  claimRef: claim:org-rental/booking-data
  reason: "Can extension duoc business-critical class chua ho tro"
  requestedCapability: postgresql-extension-x
  requestedEnvironmentRef: environment:org-rental/production
  ownerTeamRef: team:org-rental/team-rentals
  expiresAt: "2027-03-31T00:00:00Z"
  fallbackPlanRef: docs:booking-db-extension-migration
~~~

The workflow should:

1. Capture the requirement and clear rationale.
2. Review security, data, cost, operations, and compatibility.
3. Route to an authorized approver.
4. Scope the exception to service/environment/capability and set an expiration if appropriate.
5. Link the exception to the resource instance, audit trail, and retirement/standardization plan.
6. Track exception volume to decide when to promote capabilities into the core platform product.

An exception requested repeatedly across teams is a **signal of a platform product gap**, not merely “developers straying off the golden path.” Platform teams should aggregate these requests to inform their roadmap.

## 14. API Design: Clear Responses When Intent Cannot Be Fulfilled

When a request is infeasible, developers need to know **where it is blocked** and **what can change**. Example:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/json

{
  "code": "CAPABILITY_UNAVAILABLE",
  "message": "No approved backend supports PostgreSQL 16 in the requested data residency region.",
  "field": "spec.engine.majorVersion",
  "requestId": "req-7f2a",
  "details": {
    "environment": "production",
    "requiredCapability": "postgresql-16",
    "constraint": "approved-region-group"
  },
  "nextActions": [
    "View supported versions for production",
    "Request an exception review if the application cannot change"
  ]
}
~~~

This is an **illustrative contract**, not a specific product's error schema. Verify caller authorization before returning infrastructure details. Machine-readable error codes enable portal guidance, while human-readable messages let developers self-remediate.

### 14.1. Idempotency and Preventing Duplicate Provisioning

When a developer retries after a timeout, the platform must not provision a second database just because the first HTTP response dropped. The API can accept an <code>Idempotency-Key</code> bound to caller, payload, and a published scope/TTL. Matching key and payload return the same operation or logical result; matching key with a different payload must return a conflict error.

In adapters, operation IDs / correlation IDs help locate already-created resources and avoid “blind” retries when a provider actually completed the request despite a dropped connection.

### 14.2. Changing Intent and Impact on Existing Resources

Some updates apply in place (increasing storage within limits, adjusting permitted parameters); others require migration or replacement (changing engine family, data residency region, or incompatible classes).

Before applying changes, the control plane should surface:

- **Change scope:** config update, restart, rollout, replacement, or data migration.
- **Expected impact:** downtime, duration, cost, access permission changes.
- **Required preconditions:** backups, approvals, change windows, tests.
- **Rollback/compensation:** what happens if one step succeeds and the next fails.

Never assume every <code>PATCH spec</code> is a harmless metadata tweak with zero data impact.

## 15. Drift, Lifecycle, and Avoiding Divergence Between Intent and Reality

A resource may be edited directly in the cloud console after the IDP provisions it. That creates **drift** between desired state and observed state.

For example, a developer requests class <code>standard</code> per policy, while an operator temporarily disables backups out-of-band during an incident. Without reconciliation, the catalog still shows <code>Ready</code> even though backup requirements are violated.

### 15.1. What Should the Controller Do?

- Read desired state along with its version/generation.
- Observe actual provider configuration and record timestamp/source.
- Compare verifiable attributes against the contract.
- On divergence, decide whether to **auto-remediate**, **alert**, **block new changes**, or **escalate to an operator** based on risk.
- Record conditions and reason codes, avoiding <code>Ready</code> while contract requirements remain unmet.
- Run reconciliation loops with bounded retries and backoff to avoid thrashing when a provider is unavailable.

**Do not blindly “auto-fix drift” in all cases.** Reverting an emergency mitigation mid-incident can worsen an outage. Changes affecting data, networking, or recovery require policies governing approvals and maintenance windows.

### 15.2. Deprovisioning Is Also Intent

A user may request “I no longer need the staging database.” The platform should not translate that directly into “immediately DELETE provider instance” if active bindings, retention rules, or shared resources exist.

~~~mermaid
flowchart TD
    REQ["Request to cancel DatabaseClaim"] --> OWN["Verify permissions and environment"]
    OWN --> DEPS["Check bindings/consumers"]
    DEPS --> ACTIVE{"Active consumers remaining?"}
    ACTIVE -->|"Yes"| BLOCK["Block and suggest unbinding/migration"]
    ACTIVE -->|"No"| KEEP["Check backups, retention, policy"]
    KEEP --> APPROVE{"Deletion conditions met?"}
    APPROVE -->|"No"| HOLD["Wait for approval or retention window"]
    APPROVE -->|"Yes"| EXEC["Adapter deprovisions by operationId"]
    EXEC --> VERIFY["Observe provider and record audit/tombstone"]
~~~

The service catalog must trace **Logical Resource → Claim → ResourceInstance → Binding → Deployment** to compute blast radius accurately. This is a major payoff of separating intent from instances: users cancel **usage need**, while the platform governs **whether teardown is safe**.

## 16. Operating the Platform Product and Managing Versions

An abstract contract becomes an **internal product** when backed by an accountable team, support SLAs, documentation, and upgrade policies.

### 16.1. Responsibility Assignment

| Role | Responsibility |
| --- | --- |
| **Developer / service owner** | Accurately declare application, data, and consumer requirements |
| **Platform product owner** | Define classes, limits, documentation, contract versions, and self-service UX |
| **Policy / security owner** | Define permission boundaries, residency, security baselines, and exceptions |
| **Platform operator** | Operate backends/adapters, capacity, backups, observability, and infra incidents |
| **Provider / vendor** | Deliver services/APIs within agreed contracts or support scopes |

If a provider fails, developers should reach the **platform product support route**, with the platform coordinating with the vendor as appropriate. Do not force every developer to decipher provider internals or manage vendor tickets themselves.

### 16.2. Versioning Contracts

The API can evolve from <code>platform.example/v1</code> to <code>v2</code> when field semantics change or legacy classes retire. Ensure you:

1. Publish the structure and semantics of each version.
2. Distinguish compatible changes from breaking contract changes.
3. Provide conversions/migrations or overlapping support windows.
4. Separate **internal adapter upgrades** from **developer-facing contract changes**.
5. Keep legacy manifests and templates working throughout published support windows.
6. Monitor which services still rely on older contracts/classes before sunsetting.

Do not bump the API major version solely because a provider changed underneath. If contract behavior stays intact, that is internal work. Conversely, changing queue or class semantics in ways that affect applications must be treated as a contract change even on the same provider.

### 16.3. Published Capability Limits

A database product should explicitly document:

- Available engines/versions and where they can be used.
- Resource tiers and scaling rules.
- Backup/restore mechanisms and tested recovery limits.
- How bindings, workload identities, and secret management work.
- Costs or viewable estimation methodologies.
- Conditions for deletion, retention, ownership transfer, and environment moves.
- Support routes, runbooks, and failure reporting when self-service fails.

Documentation must stay synchronized as adapters and providers evolve. Developers should observe **platform commitments** without having to learn every provider's internals for standard usage.

## 17. Measuring Effectiveness of Separating Intent from Providers

A successful abstraction reduces real-world lead time and risk, not just the number of form fields.

| Metric | Suggested measurement | What it reflects |
| --- | --- | --- |
| **Time to usable resource** | From request acceptance to usable resource | Self-service speed |
| **First-time success rate** | % of valid requests completing without manual intervention | Workflow reliability |
| **Provider-specific exposure** | Number of provider fields/concepts developers must know | Cognitive load |
| **Policy rejection clarity** | % of errors with actionable reason codes and remediation paths | Self-remediation capability |
| **Escape hatch rate** | % of requests using exceptions, broken down by cause | Gaps in platform products |
| **Backend migration effort** | Changes required in services/repos when swapping backends | Contract stability |
| **Resource drift rate** | % of instances diverging from active contract conditions | Reconciliation quality |
| **Orphan resource rate** | % of resources untraceable to a claim, owner, or consumer | Governance and cost control |
| **Developer satisfaction** | Feedback collected after create/provision/deploy journeys | Actual user experience |
| **Time to diagnose failure** | Time from failure to identifying root cause | Status/observability quality |

Never treat **number of provisioning requests** as the sole metric. A platform might process many requests while forcing developers to spend hours hunting subnets, roles, or cryptic errors. Combine metrics with workflow observation and interviews to refine golden paths.

## 18. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Renaming a cloud form as “self-service” | Developers still must understand provider internals | Design intent around capabilities and environments |
| Hiding every provider difference | Semantic bugs, unfulfilled promises | Publish capabilities, limits, and run contract tests |
| Stuffing every option into one <code>standard</code> class | Vague class, unpredictable behavior | Productize classes around real needs |
| Platform picks regions ignoring residency | Data compliance violations | Enforce placement constraints and verify actual locations |
| Treating API 202 as resource Ready | Pipelines/developers use unready resources | Operation IDs, desired/observed, conditions |
| Retrying creation without idempotency | Duplicate databases and extra cost | Request keys, operation IDs, external ID lookups |
| Allowing manual status edits in manifests | Catalog diverges from reality | Controllers own observed state |
| Binding via plain endpoint strings | Weak access control and lifecycle tracking | Bind to resource instance IDs under policy |
| Requiring open-ended tickets for all exceptions | Developers build shadow infrastructure | Scoped, approved, time-bound escape hatches |
| Auto-remediating all drift immediately | Can break active incident mitigations or migrations | Classify risk, support maintenance/approval windows |
| Lacking deletion or retention workflows | Orphaned resources, rising costs | Deprovision workflows with reverse dependency checks |
| Swapping backends without compatibility tests | Applications break after “transparent changes” | Conformance tests and migration plans |

## 19. Practice: Designing a Self-Service Database Product

**Context:** team <code>team-rentals</code> owns service <code>booking</code> consisting of <code>booking-api</code> and <code>booking-worker</code>. They want to self-provision PostgreSQL for staging and production. The platform team has two backends: a cloud managed database and an internally operated PostgreSQL service. Production enforces data residency restrictions; staging prioritizes low cost. The platform needs to support the service catalog, templates, self-service APIs, and safe deployments.

### 19.1. Tasks

1. Identify **intent fields** developers choose and **provider fields** the platform decides.
2. Define at least two **database classes** with documented behaviors, limits, and expectations.
3. Propose a **capability matrix** for the two backends: engines/versions, HA, backups, networking, regions, quotas.
4. Write a <code>DatabaseClaim</code> manifest for booking staging including serviceRef, environmentRef, class, storage, and consumers.
5. Explain how the planner picks a backend when staging prioritizes cost and production mandates data residency.
6. Diagram or describe the workflow from <code>Accepted</code> to <code>Ready</code>, covering validation, provisioning, binding, and observed state.
7. Design the response when the cloud provider lacks the application's required version in an approved region.
8. List the checks required before deleting a production database or migrating data to another backend.
9. Choose three metrics to monitor platform product quality and developer friction.

### 19.2. Reference Approach

**Intent boundary:** developers choose compatible engine/version, environment, service class, minimum storage, data classification, consumers, and deletion policy. The platform chooses backend, allowed cluster/region, network profile, identity, backup implementation, IaC module, and resource SKU.

**Classes:** <code>sandbox</code> for experimental data with TTL and small quotas; <code>business-critical</code> for critical apps with published HA, monitoring, backup/restore, and support commitments. Never imply SLO/RTO/RPO purely via labels; use quantified, organizationally approved and verified targets.

**Capability matrix:** each backend publishes PostgreSQL versions, certified classes, HA/backup support, networking, and permitted regions/clusters. The planner filters out backends violating constraints first, then optimizes among remaining candidates.

**Staging claim:**

~~~yaml
apiVersion: platform.example/v1
kind: DatabaseClaim
metadata:
  name: booking-data
  tenant: org-rental
spec:
  serviceRef: service:org-rental/booking
  environmentRef: environment:org-rental/staging
  engine:
    family: postgresql
    majorVersion: "16"
  class: sandbox
  capacity:
    minStorageGiB: 20
  data:
    classification: synthetic
  access:
    consumerRefs:
      - component:org-rental/booking-api
~~~

**Execution:** the API checks permissions/policy and returns an operation ID; the planner selects a compliant backend; the adapter provisions the resource; the controller observes the instance, sets up access, and verifies bindings; the catalog displays observed state. If no provider supports the version/residency, return a clear reason code and valid alternatives.

**Deletion and migration:** query active bindings, owners, retention, snapshots/backups, restore readiness, downtime window, and data impact. Provision new instances with new IDs when needed; never assume “transparent” database migration merely because both backends run PostgreSQL.

**Measurement:** time to usable resource, first-time success rate, and escape hatch rate form a solid starter set. Pair with developer satisfaction surveys to catch friction not visible in system telemetry.

### 19.3. Self-Check Questions

**Question 1.** A developer requests PostgreSQL 16. Is this a provider detail that should be hidden?  
**Hint:** Not necessarily. Version can be an application compatibility constraint that the platform must verify and satisfy.

**Question 2.** Both Providers A and B offer “automated backups”. Can you assume the same RPO?  
**Hint:** No. Check actual semantics, backup policies, restore capabilities, and test evidence.

**Question 3.** The API returns 202 Accepted after receiving a claim. Is the database ready to use?  
**Hint:** Not yet. Only once provisioning, configuration, and bindings satisfy the readiness contract.

**Question 4.** Does switching cloud providers require changing the service ID or logical resource ID?  
**Hint:** No, if the logical requirement remains unchanged. The new resource instance needs a new ID; data and bindings follow a migration workflow.

**Question 5.** If a staging deployment attempts to bind to a production resource instance, what must the system do?  
**Hint:** Evaluate policy, environment, and data classification, and reject unless an authorized exception applies.

**Question 6.** Why is exposing raw provider override fields to all users not ideal?  
**Hint:** It forces infrastructure knowledge onto users, complicates validation, raises operational cost, and erodes golden path consistency.

**Question 7.** If a provider runs out of quota after planning finishes, should the platform silently move to any arbitrary region?  
**Hint:** No. Only replan within permitted constraints, or surface a clear status/reason for resolution.

**Question 8.** What mechanisms prevent duplicate databases when users retry after network drops?  
**Hint:** Idempotency keys, operation IDs, and reconciliation matching external resource IDs.

## 20. Key Takeaways

Separating **user intent** from **provider implementation details** does not mean turning infrastructure into a black box. It establishes a **stable product contract** where developers declare capabilities, compatibility, service levels, and meaningful constraints, while the platform handles provider selection, safe execution, and verifiable status reporting.

This model succeeds when tied to **resource IDs and relationships**, a **capability catalog**, a **policy engine**, a **planner**, **adapters**, **desired/observed state**, **controlled bindings**, and **explicit lifecycle workflows**. As a result, the service catalog accurately reflects services and resources, templates generate compliant requests, self-service APIs automate provisioning and deployment, and golden paths reduce the infrastructure burden on every developer. At the same time, the platform team gains the telemetry to operate reliably, control costs, and measure whether developer experience is genuinely improving.
