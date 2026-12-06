# Providing Compute, Network, and Storage Request Capabilities Under a Platform Contract

> **Chapter:** Infrastructure Provisioning  
> **Scope:** Internal Developer Platform (IDP) — designing self-service infrastructure resource capabilities using versioned, governed, and operable contracts.

## 1. The Problem to Solve

A development team wants to bring the **invoice-api** service into a testing environment. The service needs two continuously running replicas, must only accept requests from one internal service, must be able to call another API, and must store invoices in a private object store. If developers have to open multiple tickets, ask for subnet names, manually choose machine types, configure IAM, and wait for operators to create buckets, the service provisioning process will depend on infrastructure knowledge and the schedules of multiple teams.

An Internal Developer Platform solves this by turning the development team's needs into a **structured request**. Users declare *what they need*, and the platform validates the request, applies policies, provisions resources, and returns the status and outputs required to deploy the application.

A good infrastructure request answers three questions:

1. **What can be requested?** Which compute, network, and storage configurations are supported by the platform?
2. **What does the platform commit to?** What limits, access permissions, data protection measures, processing times, and operational responsibilities come with it?
3. **How do we know it is ready?** How do users view progress, failure reasons, provisioning results, and how to modify or retire resources?

That is the meaning of a **platform contract**: a stable interface between application-building teams and the IDP operations team. This is a technical and operational contract, not necessarily a legal contract.

### Learning Objectives

After this lesson, learners can:

- Distinguish application-capability resource requests from infrastructure-provider-dependent parameters.
- Design a self-service contract for compute, network connectivity, and storage.
- Describe the flow from request through policy checks and asynchronous provisioning to status publication.
- Place limits, access permissions, auditing, lifecycle, and error handling mechanisms in the right places.
- Build acceptance criteria and developer experience metrics for infrastructure provisioning capabilities.

## 2. What Is a Platform Contract?

A platform contract is a declarative interface, often represented as a form, API, or YAML/JSON file, describing the **capabilities available in the service catalog**. The contract abstracts away repetitive infrastructure decisions such as subnets, cloud resource names, Terraform modules, or Kubernetes configuration details, while making clear the distinctions that matter to the application.

For example, a user selects the **small** compute profile; the platform defines that this profile provides a specific CPU/memory level, autoscaling limits, and an appropriate support tier. The user selects **internal** for network access; the platform provides internal DNS, routing, and service-identity-based access policies. The user selects the **standard-private** storage class; the platform creates a non-public, encrypted object store and binds permissions to the service's workload identity.

A complete contract covers several facets:

| Contract Component | Question It Must Answer | Example |
|---|---|---|
| **Inputs** | What can users choose and declare? | Compute profile, replica count, allowed connection sources/targets, storage class |
| **Conditions & limits** | Which configurations are valid in a specific environment? | Production requires at least two replicas, team resource quotas |
| **Safe defaults** | What happens when users do not specify something? | Private network, deny undeclared egress, encrypted storage |
| **Outputs** | How are provisioned resources referenced? | Service endpoint, bucket reference name, workload identity |
| **Lifecycle** | What do create, modify, upgrade, and delete mean? | Capacity changes per policy; data deletion requires a separate policy |
| **Quality of service** | What can users expect? | Provisioning time targets, support scope, recovery mechanisms |
| **Status & errors** | How to track progress and self-remediate failures? | Ready, Rejected, Failed; error codes and remediation guidance |
| **Ownership & cost** | Who is responsible and who is charged for the resources? | Owner, team, environment, cost-allocation tags |

**Responsibility boundaries** must be clear: the platform is responsible for provisioning mechanisms, shared policies, pipeline observability, and published commitments; the application team is responsible for selecting appropriate requirements, deploying code, testing, and managing data according to regulations. If the platform only provisions a bucket without managing backups or recovery, the contract must state that explicitly.

### Designing Around Capabilities, Not Cloud Consoles

Needs should be modeled as internal products:

- **Compute profile:** small, medium, compute-optimized, memory-optimized; with clear bounds on CPU, memory, and scaling capability.
- **Network exposure:** internal, public via a managed gateway; accompanied by ingress/egress permissions by service, port, or allowed destination.
- **Storage class:** ephemeral, block-persistent, object-private, database-managed; each class has distinct durability, access, and recovery characteristics.

General users should not be forced to provide arbitrary subnet IDs, security group IDs, or custom IAM policies for a standard flow. Advanced options can exist as a **governed exception path**, with published approval and support responsibilities.

## 3. Modeling Compute, Network, and Storage

These three capability groups interact with one another. Simply providing resource-creation forms without defining compatibility between them produces configurations that are difficult to run or difficult to secure.

### 3.1. Compute: Where Workloads Execute

For a containerized API service, a compute request typically requires:

- **Profile:** CPU/memory tier and resource limits; profile definitions must be versioned or clearly documented.
- **Replicas and autoscaling:** minimum/maximum replica counts, scaling conditions, and quota-based limits.
- **Runtime:** container, job, worker, or corresponding execution platform; do not assume every workload is a web service.
- **Environment and location:** dev, staging, prod; deployment region or data residency requirements if applicable.
- **Availability:** number of fault zones, pod placement policies, update strategy, and recovery targets when appropriate.

For example, **small = 1 vCPU and 2 GiB RAM per replica** is purely an illustrative definition. Actual values must be standardized in the catalog, accounting for runtime overhead and cluster limits. Two replicas improve availability, but do not automatically guarantee zone fault tolerance or data consistency.

Distinguish **request** (expected reserved resources), **limit** (consumption ceiling), **quota** (team/environment allowance), and **capacity** (currently available headroom). A syntactically valid request can still fail if the cluster lacks sufficient capacity.

### 3.2. Network: Who Can Access Whom?

A network contract needs to express **connection intent** rather than merely opening arbitrary ports:

| Capability | Use Case | What Must Be Constrained |
|---|---|---|
| Internal access | Services within the same system calling each other | Source identity, target service name, allowed ports |
| Public ingress | APIs that need to serve the Internet | Gateway/WAF, TLS, domain name, authentication, and approval if needed |
| Controlled egress | Calling partner APIs or external dependencies | Destination, protocol, DNS, access control policy |
| Service discovery | Services locating current endpoints | DNS/service discovery, health checks, resolution rules |
| Cross-region/environment connectivity | Services needing access to another system | Trust boundaries, per-environment permissions, exception process |

The typical default for a standard flow is **private ingress and deny-by-default for undeclared connections**. This can be enforced using network policies, firewalls, service meshes, or cloud networking depending on the architecture; the resulting protection is what must be expressed in the contract.

Both network permissions and application permissions must be checked. A network policy allowing a connection does not mean the caller is authenticated or authorized to read data. TLS, workload identity, and authorization may be needed as additional layers.

### 3.3. Storage: Where Data Lives and When It Is Lost

Not every storage type fits the same need:

| Type | Suitable For | What the Contract Must State |
|---|---|---|
| Ephemeral | Caches, regenerable temporary files | No commitment to retain data when the workload is replaced |
| Block persistent | Data bound to a stateful process | Capacity, volume attach mode, expandability, snapshots |
| Object storage | Images, documents, artifacts, invoices | Private bucket, access policy, versioning, lifecycle |
| Managed database | Transactional data requiring queries and recovery | Engine/version, HA, backups, maintenance, connection reference |

For **ReadWriteOnce volumes**, one must not assume by default that multiple replicas on different nodes can write concurrently to the same volume. The contract must limit the number of attachments, provision a separate volume per replica, or guide users toward a suitable storage type. Similarly, volume expansion may be supported while shrinking may not be feasible.

Parameters that must be published include encryption, retention period, backups, snapshots, recovery targets (RPO/RTO if committed), behavior upon environment deletion, and access permissions. **An environment's TTL does not equate to permission to delete critical data**: a separate data policy is required, especially in production.

## 4. Example Declarative Contract from the Developer Perspective

Suppose the catalog has the **web-api** template, the **small** compute profile, and the **standard-private** object storage class. The billing team needs a dev environment for **invoice-api**. The following manifest describes a *sample contract for learning design*; its syntax and field names are not a built-in standard of any specific IDP.

~~~yaml
apiVersion: platform.example.org/v1
kind: ServiceEnvironment
metadata:
  name: invoice-api-dev
spec:
  ownerTeam: billing
  environment: dev
  template:
    name: web-api
    version: "2.1"
  compute:
    profile: small
    replicas:
      min: 2
      max: 4
  network:
    exposure: internal
    ingress:
      - fromService: checkout-api
        port: 8080
    egress:
      - toService: pricing-api
        port: 443
  storage:
    objects:
      - name: invoices
        class: standard-private
        versioning: true
        retentionDays: 30
  observability:
    profile: standard
  lifecycle:
    ttlDays: 30
~~~

Reading the manifest in product terms:

- **ownerTeam, environment:** determine permissions, quotas, costs, protection requirements, and lifecycle.
- **template:** selects a standardized golden path tested by the IDP, which may include a repository template, pipeline, runtime, and monitoring.
- **compute:** requests resource tiers and autoscaling bounds by profile; the platform checks quota, headroom, and environment rules.
- **network:** only allows checkout-api to call port 8080, and invoice-api to call pricing-api over port 443; actual enforcement must also bind identity.
- **storage:** creates an internal document store with versioning and a 30-day retention rule; this policy alone does not equal full backup.
- **observability:** standardizes logs, metrics, traces, and support contact information.
- **lifecycle:** requests automatic retirement of the dev environment after 30 days per policy; if data must be kept longer, the platform must have an extension/handover process.

Crucial point: **developers do not declare access keys, passwords, or system-generated cloud resource names**. The platform can return a **reference** to the bucket and grant permissions to the workload identity; the application uses a short-lived credential mechanism or an approved secret manager. Sensitive outputs do not appear in logs or public status fields.

The contract above also **does not describe the deployed container image**. Software versions can be managed by a separate CD flow. When an IDP combines infrastructure provisioning and application deployment, it must clearly define which concerns belong to the environment contract and which belong to the release contract so two controllers do not fight over state.

### 4.1. Post-Provisioning Feedback

The platform should add a **system-managed status** section, independent from the **user-declared spec**:

~~~yaml
status:
  phase: Ready
  observedGeneration: 3
  conditions:
    - type: PolicyAccepted
      status: "True"
    - type: ResourcesReady
      status: "True"
  outputs:
    internalEndpoint: invoice-api-dev.svc.internal.example
    objectStoreRef: objectstore://billing/invoice-api-dev/invoices
  lastReconciledAt: "2026-12-01T08:00:00Z"
~~~

Endpoint names and references here are purely illustrative. **Ready** must have a verifiable definition—for example, infrastructure created, required permissions bound, DNS resolving, and platform health checks passing. Ready does not automatically mean the application's business logic is working properly.

**observedGeneration** helps users distinguish which version of the request the status reflects. When the spec changes while the system is still processing an earlier version, the UI must clearly show an in-progress state rather than falsely reporting readiness.

### 4.2. One Contract, Multiple Interfaces

Three parallel channels can be provided:

- **Developer portal:** forms with explanations, default values, cost estimates, and documentation links.
- **Self-service API/CLI:** same schema and same validation; enables automation and reuse.
- **GitOps:** stores declarations in a repository, reviews changes, and syncs desired state via a controller.

All three channels must call the same **authentication, authorization, policy, and reconciler mechanisms**. If the portal blocks public buckets while the API allows them, the platform has a policy gap.

## 5. End-to-End Request Processing Flow

~~~mermaid
flowchart TD
    A["Developer: portal / CLI / Git"] --> B["Platform API: authentication and authorization"]
    B --> C["Validate schema, catalog, quota, and policy"]
    C -->|Invalid| X["Rejected: error code and remediation"]
    C -->|Valid| D["Record desired state and operation ID"]
    D --> E["Reconciler / workflow engine"]
    E --> F["Compute provider"]
    E --> G["Network provider"]
    E --> H["Storage provider"]
    F --> I["Observe actual state"]
    G --> I
    H --> I
    I -->|Not met| E
    I -->|Ready conditions met| J["Publish outputs, status, and events"]
    J --> K["Service catalog / portal / API / alerts"]
~~~

A typical implementation flow includes:

1. **Discover:** developers browse capabilities in the catalog, learning profile descriptions, limits, estimated pricing, allowed environments, and platform service owners.
2. **Request:** submit a manifest via portal, API, or Git; the system identifies the requester, ownerTeam, and environment.
3. **Validate:** verify schema/version, access permissions, template, quota, network/storage policies, and compatibility across choices. Fixable errors must receive early feedback.
4. **Authorize:** apply automated rules. Policy-compliant requests go straight to provisioning; exceptions may require approval with justification and an expiration date.
5. **Provision:** a workflow or controller applies the platform's IaC/modules; creates resources in dependency order, sets up identities and permissions, and registers DNS/service catalog entries.
6. **Verify:** check required conditions: compute ready, endpoint reachable from allowed sources, non-compliant connections blocked, storage permissions configured properly.
7. **Publish:** return status, outputs, estimated cost, deployment instructions, and links to logs/events for the request.
8. **Operate:** maintain desired/actual state reconciliation, handle drift, scaling, modifications, retirement, provisioning errors, and support.

### Status and Asynchronous APIs

Resource provisioning can span multiple steps. The API should not hold an HTTP connection open waiting for every resource to finish. An illustrative pattern:

~~~http
POST /v1/environments
Idempotency-Key: request-invoice-dev-001
Content-Type: application/json

{ "name": "invoice-api-dev", "specRef": "git://platform-configs/billing/invoice-api-dev" }

HTTP/1.1 202 Accepted
Location: /v1/operations/op-381
Content-Type: application/json

{ "operationId": "op-381", "phase": "Validating" }
~~~

~~~http
GET /v1/operations/op-381

HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId": "op-381",
  "phase": "Ready",
  "resourceRef": "environments/invoice-api-dev"
}
~~~

Paths, headers, and identifiers in this example are illustrative only. The API must publish a clear contract: **when 201 vs. 202 is returned**, operation retention period, how to inspect results, actionable error fields, and retry capabilities.

An easy-to-understand lifecycle might look like:

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Validating
    Validating --> Rejected: Contract violation
    Validating --> Provisioning: Policy passed
    Provisioning --> Ready: Readiness conditions met
    Provisioning --> Failed: Unrecoverable error
    Provisioning --> Provisioning: Retry / reconcile
    Ready --> Updating: Spec changed
    Updating --> Ready: Update complete
    Updating --> Failed: Update failed
    Ready --> Deleting: Retirement requested
    Failed --> Deleting: Retire
    Deleting --> Deleted: Data and resources handled
    Rejected --> [*]
    Deleted --> [*]
~~~

These states do not have to apply verbatim to every controller. What matters is that **semantics**, transition conditions, and observability are consistent. For example, "Failed" must indicate which resources remain, whether automatic retry is possible, and what the user should do.

### Avoiding Duplicate Resources on Repeated Requests

The API and reconciler must be **idempotent**. If a client resends a request due to a dropped connection, the same idempotency key or the same desired state must never silently create a second environment or bucket. The controller should compare the requested spec against the current state, apply only necessary changes, and handle cases where resources already exist.

Multi-resource operations cannot be assumed to be an atomic transaction. If compute is created but storage creation fails, the workflow must have a policy for **retry, rollback/compensation, or preserving a repairable partial state**. Never delete user data just to achieve a "clean" rollback if the contract does not permit it.

## 6. Guardrails: Self-Service Within Safe Boundaries

Guardrails are a testable part of the contract, not notes for users to remember manually. Core protection layers include:

| Group | Common Rules | Enforcement Point |
|---|---|---|
| Permissions | Only authorized members/automation may create or modify a team's environments | On request intake and on every change |
| Compute | Limit profiles, replicas, CPU/memory, deployment regions, quotas | Before provisioning and during scaling |
| Network | Private-by-default; opening public ingress requires an appropriate profile; deny undeclared egress | Validation and runtime policies |
| Storage | Encryption, non-public, least privilege, retention, and deletion behavior | On creation, modification, and periodic checks |
| Identity security | Workload identity, short-lived credentials, secrets via dedicated vault | Provisioning and runtime |
| Cost | Owner/cost center, budgets, threshold alerts, TTL for test resources | Before creation and continuous monitoring |
| Auditing | Record who requested what, contract version, policy outcome, changes, and approvals | Throughout the lifecycle |

Avoid both extremes: requiring an approval ticket for every request, or allowing every operation to edit raw cloud configs. The **golden path** should handle the majority of standard requests automatically; exceptions are handled via a separate path with an owner, justification, expiration date, and tracking.

### Distinguishing Fixable Errors from System Errors

Good error messages help developers self-remediate immediately:

| Illustrative Error Code | Cause | Helpful Feedback |
|---|---|---|
| PROFILE_NOT_ALLOWED | Profile is not allowed in dev | List allowed alternative profiles |
| QUOTA_EXCEEDED | CPU/memory exceeds team allowance | Show quota, current usage, and how to request an increase |
| EGRESS_DESTINATION_DENIED | Outbound destination is not approved | Point out the violating field and the exception channel |
| STORAGE_POLICY_CONFLICT | Storage request conflicts with retention | State the minimum enforced retention level |
| CAPACITY_UNAVAILABLE | Backend lacks sufficient capacity | Note retry status or suggest changing region/profile |
| PROVIDER_TIMEOUT | Provider response timed out | Operation ID, retry policy, and support event link |

An error code is an **API contract**; it must be documented and not changed arbitrarily. Never expose sensitive details such as internal permissions, tokens, passwords, or restricted network topology in error details.

## 7. Post-Creation Operations: Changes, Drift, and Retirement

Successful provisioning is the beginning of the lifecycle, not the end. The following operations must be defined alongside the contract:

**Configuration changes.** Increasing replicas may be applied directly; changing profiles may require a rolling update; changing storage types or moving regions may require migration. The contract should classify which changes are online, which are disruptive, and which require owner confirmation.

**Version management.** Schemas may be upgraded from v1 to v2, profile definitions may change, or template versions may advance. The platform needs backward-compatibility principles, deprecation warnings before removing fields, migration plans, and the ability to query resources running older versions. Do not silently alter CPU/memory of a profile already in use in production if the change affects behavior or cost.

**Drift detection.** An administrator modifies a network rule directly in the cloud, causing actual state to diverge from the declared manifest. The controller must detect this and follow a policy to remediate, alert, or escalate for review. Distinguish unauthorized drift from approved emergency changes to avoid a "remediation" loop that disrupts incident response.

**Orphaned resources.** If an application is deleted in the catalog while its bucket still exists, tooling must detect it and verify ownership, retention, backups, and legal obligations before cleanup.

**Deletion and retirement.** Creating a dev environment with a TTL does not automatically mean all data should be deleted upon TTL expiry. These can be separated:
- Compute and routing: retired following the environment lifecycle.
- Object storage holding data: subject to independent retention and deletion/hold rules.
- Backups/snapshots: retained according to policy and validity period.
- Identities and permissions: revoked immediately when resources no longer serve the application.

For production, deletion typically requires permission verification, dependency evaluation, and accidental-deletion protection. The **Deleted** state is confirmed only when committed actions complete or any retained data portions are clearly reported.

## 8. Implementation Architecture and Responsibility Boundaries

An IDP can use a portal and service catalog as the **product surface**, an API/workflow as the **control plane**, and Kubernetes/cloud/IaC as the **execution plane**. This separation enables backend changes while keeping the developer interface reasonably stable.

~~~mermaid
flowchart LR
    subgraph DX["Developer Experience"]
        Portal["Developer Portal"]
        CLI["CLI / GitOps"]
        Catalog["Service Catalog"]
    end
    subgraph CP["Platform Control Plane"]
        API["Platform API + AuthN/AuthZ"]
        Policy["Schema + Policy + Quota"]
        Workflow["Workflow / Reconciler"]
        State["Desired & Observed State"]
    end
    subgraph DP["Execution / Data Plane"]
        Compute["Compute: cluster / jobs"]
        Network["Network: gateway / policy / DNS"]
        Storage["Storage: volume / object / DB"]
        Telemetry["Telemetry / audit"]
    end
    Portal --> API
    CLI --> API
    Catalog --> Portal
    API --> Policy --> Workflow
    Workflow <--> State
    Workflow --> Compute
    Workflow --> Network
    Workflow --> Storage
    Compute --> Telemetry
    Network --> Telemetry
    Storage --> Telemetry
    Telemetry --> State
    State --> API
~~~

The **service catalog** must clearly indicate which service/team each resource belongs to, its environment, type, owner, dashboard/runbook links, and status. Templates are the starting point for applications to follow the golden path; the contract API allows adjustments within bounds; guardrails ensure these paths remain consistent.

Several architectural decisions must be finalized before implementation:

1. **Source of truth:** Does Git or a database hold desired state? If both exist, what mechanism prevents conflicts?
2. **Resource identification:** A stable ID across portal/API/IaC, along with owner and traceability labels.
3. **Duplicate operation prevention:** Operation IDs, idempotency keys, queues, reconcile locks, and dependency ordering.
4. **Backend limits:** Which configurations does the platform guarantee uniformly across clusters/clouds, and which must be conditional capabilities?
5. **Operational ownership:** The platform team handles provisioning and control-plane incidents; application teams handle application behavior and data as assigned.
6. **Observability and support:** Operation logs, change events, per-step latency, errors by backend, runbooks, and escalation paths.

An IaC tool by itself does not make an IDP. An IDP adds a **usable product with contracts**, self-service workflows, a catalog, safety standards, lifecycle governance, support, and experience measurement.

## 9. Illustrative Scenario: Scaling invoice-api

Suppose `invoice-api-dev` is currently running two small-profile replicas, has permission to read data from `pricing-api`, and writes to private object storage. The billing team runs a load test and wants to increase the maximum to six replicas.

**New request:** change `compute.replicas.max` from 4 to 6, keeping network and storage unchanged.

**Platform checks:** the schema accepts the value 6; edit permissions belong to billing; total projected resources do not exceed team quota; the autoscaler and cluster support it. If quota only allows up to four replicas, the API returns **QUOTA_EXCEEDED** with the allowed resources and how to request a quota increase.

**When valid:** the reconciler updates autoscaling, returns `Updating` while applying, and then confirms `Ready` once conditions are satisfied. The catalog records the new spec version, the owner remains billing, and the event history shows who made the change.

**What does not change:** no bucket is recreated, no egress permissions are widened, and no new service is created. Unrelated resources remain intact thanks to desired-state reconciliation.

**When an error occurs:** if the cluster lacks capacity, the result may be `Updating` with a `Degraded` condition or `Failed` depending on platform conventions; developers see the actual running state (e.g., two replicas still running) and can decide to downsize the profile or request support. The status of the *request* and the serving status of the *workload* must be represented separately when needed.

This scenario shows that self-service does not mean provisioning operations always succeed; what matters is a **predictable and observable contract**.

## 10. Measuring Developer Experience and Platform Quality

An IDP operated as an internal product must measure both **user outcomes** and **process reliability**. Metrics should be segmented by environment, request type, and profile so aggregate numbers do not hide problematic flows.

| Metric | How to Understand/Measure | Decision Value |
|---|---|---|
| **Time to ready (p50/p95)** | From valid request receipt to Ready status | Identify provisioning bottlenecks |
| **Success rate** | Percentage of valid operations completing per contract | Track control-plane reliability |
| **Self-service completion rate** | Percentage of standard requests completed without manual tickets | Measure reduced dependency on operations teams |
| **Time to first successful deployment** | From starting service creation to first successful running deployment | Evaluate the full golden path, not just infra creation |
| **Policy rejection rate** | Percentage of requests rejected by each error code | Improve forms, docs, and defaults |
| **Unowned/expired resources** | Resources missing an owner or past policy expiration | Improve lifecycle and cost hygiene |
| **Developer satisfaction** | Survey on discoverability, clarity, error self-remediation, and reliability | Add qualitative perspective |

Distinguish **Rejected** due to policy-violating requests from **Failed** due to platform or backend failures. Merging them into a single failure rate prevents metrics from showing whether to improve form UX or control-plane engineering.

For example, the platform team might set an **illustrative internal target** for standard dev requests: 95% of valid operations reach Ready within 15 minutes. This is only an example of how to define an SLO; actual values must be grounded in real observations, backend configurations, service types, and business needs. Explicitly publish exceptions such as capacity shortages, approval-gated requests, or provisioning large databases.

Periodically review where users abandon forms, common error codes, approval wait times, "open port / create bucket" ticket counts, and application team feedback. Those data points guide adjustments to profiles, templates, docs, and guardrails.

## 11. Common Design Mistakes

- **Exposing too many cloud parameters in forms:** every developer is forced to become an infrastructure expert. The fix is grouping into documented capabilities/profiles while keeping a governed exception path.
- **Only having a Create button:** no visibility into status, failure reasons, or deletion. Design operations, Ready conditions, outputs, and lifecycle as mandatory components.
- **Policies only existing in the UI:** API/Git users can bypass rules. Enforce validation and authorization in the control plane, and reconcile at runtime as well.
- **Same field meaning different things across environments:** "medium" in dev and prod carries arbitrary resources or protection levels. Publish versioned definitions or per-environment capabilities.
- **Inferring data safety from the compute profile:** a larger profile does not mean better backups, HA, or recovery. Publish these properties independently.
- **Deleting everything when TTL expires:** risks losing data that must be retained. Separate infrastructure, data, and backup lifecycles.
- **Reporting Ready as soon as the cloud API returns success:** permissions, DNS, policies, or workloads may not yet be usable. Verify the actual output conditions users need.
- **Not tracking cost and owner:** orphaned resources accumulate over time. Mandate owner labels and build expiration/cost into the lifecycle.

## 12. Acceptance Criteria for an Infrastructure Provisioning Capability

Use the following checklist to review a design before rolling it out to multiple teams:

- [ ] Catalog describes each capability/profile, use case, limits, and support owner.
- [ ] Contract schema is versioned, with valid examples, defaults, validation, and backward-compatibility rules.
- [ ] A valid request can be submitted from portal, API, or Git using the same set of guardrails.
- [ ] Team/environment permissions are checked across all create, update, read, and delete operations.
- [ ] Compute has profiles, replicas, quota/capacity limits, and readiness conditions.
- [ ] Network defines exposure and ingress/egress permissions with testable policies.
- [ ] Storage defines durability, access mode, encryption, retention, backups, and deletion behavior.
- [ ] Operations are asynchronous, with idempotency, retry/compensation, status, and actionable error codes.
- [ ] Outputs are returned as safe references; credentials are never leaked in responses or logs.
- [ ] Changes, rollbacks, drift, expiration, and retirement have rules and clear owners.
- [ ] Events, audit trails, costs, telemetry, runbooks, and support channels are accessible from the catalog.
- [ ] Self-service metrics and time-to-Ready / first-deployment are measured per user flow.

### Practical Exercise

A team needs a **staging** environment for a file-processing application: running a worker that can scale from one to three replicas, reading from an internal queue, retaining output files for 90 days, and receiving no traffic from the Internet.

Design a contract manifest covering compute, network, storage, owner, and lifecycle; then explain:

1. Which catalog capabilities directly satisfy the requirements, and which are still missing?
2. Why is object storage a better fit than a shared volume across multiple workers in this scenario?
3. Which policy must block requests to open public ingress or create a public bucket?
4. Which conditions must be met before returning Ready, and how should quota/capacity errors be reported?
5. When staging is deleted, under what rules are the 90-day output files and the worker's access permissions handled?

A strong answer clearly describes *user-selectable inputs*, *platform commitments*, *limits and protections*, and *Ready-state evidence*. Readers can apply this mindset to Kubernetes, cloud VMs, serverless, or hybrid environments while keeping the self-service interface consistent.
