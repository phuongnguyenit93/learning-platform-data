# Distinguishing the Platform Control Plane from Where Applications Execute

## 1. Why Must the Two Planes Be Distinguished?

An **Internal Developer Platform (IDP)** enables developers to self-serve services, provision resources, and deploy through standardized *golden paths*. For an IDP to operate as a reliable internal product, it is necessary to distinguish two parts that have different responsibilities and operational rhythms:

- **Platform control plane**: receives developer intent, verifies permissions and policies, plans changes, orchestrates provisioning, and tracks desired state.
- **Application runtime** (often including the *data plane* or *workload plane*): runs application processes, serves user traffic, reads/writes business data, and uses provisioned resources.

Imagine a development team selects a template to create `orders-api`, provisions a PostgreSQL instance, and deploys to `staging`. At that time, the IDP must accept the request, create a repository, prepare configuration, evaluate policies, instruct Kubernetes/cloud to provision resources, and verify the outcome. After deployment, a customer sends `GET /orders/123`; that request flows through an ingress/load balancer to the application and database. **There is no need to pass through the IDP portal or self-service API** for every customer access.

This distinction determines how security boundaries are placed, APIs are designed, monitoring points are chosen, incidents are handled, and reliability targets are set. If confused, platform teams easily put management components into the customer traffic path or assume that because the portal is healthy, applications must also be healthy.

> **Terminology scope:** In this article, "control plane" is always written explicitly as **platform control plane** when referring to the IDP. Kubernetes, clouds, service meshes, and other systems also have their own control planes. "Where applications execute" is a broad term; "data plane" is more precise when referring to handling application requests, packets, messages, and data. A build job or migration job may be execution work orchestrated by the platform, though not necessarily a data plane serving end users.

## 2. The Two Planes Answer Different Sets of Questions

The platform control plane answers: **Who is allowed to request what change, how should that change proceed, what is its progress, and does it comply with policy?**

The application runtime answers: **Is the application running, serving requests correctly, reaching its dependencies, and meeting service quality targets?**

| Aspect | Platform Control Plane | Application Runtime / Data Plane |
| --- | --- | --- |
| Primary audience | Developers, product teams, platform engineers, automation tools | End customers, API callers, message queue consumers |
| Core activities | Creating services, requesting environments, approvals, deployments, config updates, resource teardown | Handling HTTP/gRPC requests, background jobs, messages, business data |
| Input types | Self-service intent, templates, policies, desired state, operational actions | Business requests/responses, events, streams, queries |
| Typical components | Developer portal, service catalog, template registry, self-service API, workflow engine, policy engine, GitOps/controllers | Load balancers, ingress, application pods/VMs, runtime processes, caches, databases, queue consumers |
| Operational cadence | Driven by change events and reconciliation loops; typically asynchronous | Continuous, traffic-driven; typically sensitive to per-request latency |
| State to persist | Operations, desired specs, versions, owners, policy decisions, resource bindings, audit logs | Business data, sessions, messages, runtime health, resource state |
| Definition of success | Requests applied according to policy; resources meet defined completion criteria | Transactions/requests succeed accurately within business SLOs |
| How it is measured | Provisioning lead time, action success rate, queue lag, steps requiring manual support | Availability, request latency, error rate, throughput, data correctness |
| Typical failures | Stuck workflows, policy denials, insufficient quota, expired provisioning credentials | 5xx errors, latency spikes, crash loops, lost database connections, message backlog |
| Access permissions | Metadata/config management permissions and scoped provisioning permissions | Least-privilege runtime permissions for the application to reach dependencies |

Architecturally, this is a **logical boundary of responsibility**, not necessarily two separate networks, clusters, or physical server groups. A platform controller may be installed inside a cluster running workloads; its function still belongs to the control plane. Conversely, an application can run across multiple clouds or clusters without carrying the IDP portal along with it.

## 3. Identifying Which Component Belongs to Which Plane

### 3.1. Inside the Platform Control Plane

A typical IDP organizes control capabilities as follows:

1. **Developer portal / CLI / IDE integration:** enables exploring the service catalog, finding templates, triggering self-service actions, and viewing status. These are access channels into the control plane.
2. **Service catalog:** holds metadata about services, owners, repositories, documentation, environment links, dependencies, and lifecycle state. The catalog is a discovery map, not a substitute for actual runtime checks.
3. **Template registry and golden paths:** defines how services/environments are created with standard configurations, template versions, input schemas, and execution steps.
4. **Self-service API:** authenticates identity, checks authorization, validates inputs, enforces policies, persists operations, and provides a stable interface for all clients.
5. **Workflow/orchestration engine:** tracks multi-step flows, waits for approvals, handles retries/timeouts, records checkpoints, and coordinates multiple provisioning systems.
6. **Resource adapters/controllers:** calls cloud, Git, CI/CD, Terraform/OpenTofu, Kubernetes, or secret management APIs to apply changes; observes actual state.
7. **Audit, policy, and operation state:** retains sufficient evidence of who requested, who approved, which policy applied, what was actually sent, and the final state.

A small implementation can group several capabilities inside one backend with clear modules. Splitting into microservices should only be done when workload volume, ownership, fault isolation, or independent deployment needs require it.

### 3.2. Inside the Application Runtime

The application execution environment typically includes:

- **Compute:** pods/containers, VMs, serverless functions, or jobs executing application logic.
- **Traffic path:** DNS, load balancers, ingress, gateways, service mesh proxies, and inter-workload networking.
- **Data dependencies:** databases, caches, object storage, message brokers, and downstream services.
- **Runtime identity and configuration:** workload identities, secret references, and properly distributed configurations.
- **Operational safeguards:** health checks, runtime autoscaling, circuit breakers, business retries, telemetry, and appropriate backup/restore.

The execution environment does not need to reside in the same cluster as the IDP. For instance, the control plane can manage both Kubernetes applications across two regions and a managed database; business traffic still flows directly to the respective runtimes.

### 3.3. Components Near the Boundary

| Component | Classification by *Role Being Performed* | Accurate Understanding |
| --- | --- | --- |
| Kubernetes API server, scheduler, controller manager | **Kubernetes control plane** | Controls workload state within a cluster; not synonymous with the entire IDP platform control plane |
| Kubernetes kubelet / container runtime on worker nodes | **Workload execution** and node management agent | Runs containers, monitors local state; can continue operating to some extent when the API server is disrupted |
| GitOps controller | **Controller/reconciler** | Reads desired state from Git and applies it to the cluster; may be installed inside the cluster hosting applications |
| Service mesh control plane | **Mesh control plane** | Distributes routes/certificates/policies; proxies forwarding traffic belong to the mesh data plane |
| CI/CD runner | **Execution worker for build/deploy tasks** | Executes commands requested by workflows, though not inherently a data plane serving end customers |
| Terraform/OpenTofu runner | **Provisioning execution worker** | Runs infrastructure plans, manages state, and calls cloud APIs; part of the IDP control plane's execution path |
| Cloud resource management API | **Cloud control plane API** | Creates/modifies/deletes instances, databases, networks; distinct from data read/write endpoints of cloud services |
| Database service | **Part of the application data plane** when processing queries | Creating/backing up/scaling instances via the management API is control work |
| Monitoring agent | **Collection/observability** | Forwards telemetry to monitoring systems; does not turn all monitoring into application runtime |

**Classify based on function, not product name or server location.** This is the core principle when discussing IDP architecture with SRE and development teams.

## 4. Two Architectural Paths: Infrastructure Changes and Serving Traffic

### 4.1. Overview Diagram

```mermaid
flowchart TB
    subgraph CP["IDP Platform Control Plane"]
        Dev["Developers"] --> Portal["Portal / CLI"]
        Portal --> API["Self-service API + authz + policy"]
        Catalog["Service catalog & templates"] <--> API
        API --> State["Operation store / desired state"]
        State --> WF["Workflow engine / queue"]
        WF --> Adapter["Resource adapters / GitOps config"]
    end

    subgraph PlatformTarget["Target Platform"]
        Adapter --> CAPI["Cloud / Kubernetes management API"]
        Adapter --> Git["Git configuration / deployment pipeline"]
        Git --> Reconcile["GitOps / resource controller"]
        CAPI --> Resources["Actual resources"]
        Reconcile --> Resources
    end

    subgraph Runtime["Application Runtime / Data Plane"]
        Client["Customers / external systems"] --> LB["Load balancer / ingress"]
        LB --> App["orders-api replicas"]
        App --> DB["PostgreSQL / cache"]
        Resources -. "Provisions or configures" .-> App
        Resources -. "Provisions or configures" .-> DB
    end

    App -. "Health & metrics" .-> Obs["Observability"]
    DB -. "Health & metrics" .-> Obs
    Obs -. "Observed state" .-> State
```

Solid arrows show control requests and tasks; customer traffic sits inside the runtime region. Observation arrows depict asynchronous feedback. The diagram is logical: it can be realized with queues, API polling, events, controllers, or a combination.

### 4.2. Flow A: Developer Creates a Service

For example, the `fulfillment` team wants to create `orders-api` in `staging`:

1. **Developer portal:** the developer selects the `java-web-api` template, specifies the owner team, environment, and database profile; the UI validates basic inputs.
2. **Self-service API:** authenticates the requester, checks team ownership, quota, policy, and input schema; records an operation with an ID and template version.
3. **Orchestrator:** pulls the operation from the queue, creates the repository, prepares the namespace, workload identity, GitOps config, and database in dependency order.
4. **Resource providers:** call management APIs or create configuration pull requests. Each step stores external resource IDs to avoid duplicates on retry.
5. **Observer/reconciler:** verifies that the deployment, database, and endpoints meet readiness conditions defined by the golden path.
6. **Control plane:** updates the operation, resource bindings, and catalog, and returns links to the dashboard, repository, and environment to the developer.

This flow typically lasts from several seconds to many minutes depending on the action, making an **asynchronous** API, idempotency, and a progress-tracking UI appropriate.

Illustrative API contract example:

```http
POST /v1/services HTTP/1.1
Authorization: Bearer <developer-token>
Content-Type: application/json
Idempotency-Key: fulfillment-orders-api-staging-v1

{
  "name": "orders-api",
  "ownerTeam": "fulfillment",
  "templateId": "java-web-api",
  "templateVersion": "3.0.0",
  "environment": "staging",
  "databaseProfile": "postgres-small"
}
```

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-5821
Content-Type: application/json

{
  "operationId": "op-5821",
  "status": "PENDING",
  "statusUrl": "/v1/operations/op-5821"
}
```

**`202 Accepted` means the request has been persisted, not that the service is Ready.** The API and workers must clarify when an operation is considered `SUCCEEDED`: after manifests are generated, after the pipeline completes, or after the application passes readiness checks. This definition must be published to users.

### 4.3. Flow B: Customer Calls the Application

Once `orders-api` is running, a customer accesses it:

```mermaid
sequenceDiagram
    actor Customer as Customer
    participant Edge as DNS / Load balancer
    participant App as orders-api
    participant Database as PostgreSQL

    Customer->>Edge: GET /orders/123
    Edge->>App: Forward request
    App->>Database: SELECT using application permissions
    Database-->>App: Order data
    App-->>Edge: 200 OK + response
    Edge-->>Customer: Result
```

This request path **does not call the service catalog, does not run a golden path, and does not query the workflow engine** to process each transaction. The IDP only supports it indirectly by having created and properly configured the workload. A new deployment or capacity change may reactivate the control plane, but that is an administrative change, not per-request business processing.

> **Note on dependencies:** An application may rely on shared services operated by the platform team such as an API gateway, identity provider, secret manager, or service mesh. Those runtime dependencies can still affect requests if they fail. The true boundary must be based on the actual call path, rather than assuming every service labeled "platform" sits outside the request-handling path.

## 5. Desired State and Observed State: The Bridge Between the Two Planes

An IDP typically persists **desired state**: which services should exist, which version is deployed, and what resources and limits apply. Controllers and adapters observe **observed state** in Kubernetes/cloud/GitOps and attempt to converge it toward the desired state.

Example of a logical intent, **not a built-in CRD**:

```yaml
# Illustrates an internal specification stored by the API and processed by workflows
apiVersion: idp.example.internal/v1
kind: ServiceRequest
metadata:
  name: orders-api-staging
spec:
  service: orders-api
  ownerTeam: fulfillment
  environment: staging
  runtime:
    image: registry.example.internal/orders-api:1.4.2
    replicas: 2
  database:
    profile: postgres-small
  policyProfile: standard-staging
```

The controller can observe corresponding outcomes:

```yaml
# Illustrates a status projection, not standard Kubernetes output
operationId: op-5821
phase: WAITING_FOR_READY
desiredRevision: rev-17
observedRevision: rev-17
conditions:
  - type: NamespaceReady
    status: "True"
  - type: DatabaseReady
    status: "True"
  - type: WorkloadReady
    status: "False"
    reason: ReadinessProbeFailed
resources:
  namespace: fulfillment-staging
  deployment: orders-api
  databaseRef: db-6b1
```

At this point, **the API may have applied all configuration changes while the application is still not ready**. If the UI only reads "deploy job succeeded", it can easily misreport. It must distinguish *configuration applied*, *resource provisioned*, and *application ready* depending on the action's objective.

### 5.1. The Reconciliation Loop

```mermaid
flowchart LR
    Desired["Desired state / version"] --> Compare{"Differs from observed state?"}
    Observe["Observe actual state"] --> Compare
    Compare -->|"No"| Healthy["Record satisfied conditions"]
    Compare -->|"Yes"| Plan["Check policy and plan valid action"]
    Plan --> Apply["Call provider / apply manifest"]
    Apply --> Backoff["Wait for change or event"]
    Backoff --> Observe
    Compare -->|"Unrecoverable error"| Alert["Record error / require intervention"]
```

This loop should be designed with the following rules:

- **Idempotency:** processing the same desired state repeatedly does not create duplicate resources. Use stable names/IDs and query actual state when unsure whether a prior call succeeded.
- **Durability:** keep operations/checkpoints in durable storage; worker restarts should not cause the entire sequence to start over blindly.
- **Backoff and timeouts:** no continuous tight polling, and no infinite retries on policy or invalid-data errors.
- **Configuration field ownership:** specify which attributes GitOps, Terraform, Kubernetes controllers, and operators may modify to prevent controllers from continuously overwriting each other.
- **Eventual consistency:** states reported by providers, the catalog, and the UI may arrive at different times. Display the observation timestamp and in-progress states.
- **Drift detection:** detect manual or out-of-band changes; define when to self-heal, raise alerts, or require approval.

### 5.2. Control Plane Issues Commands, Runtime Provides Evidence

Never treat **the success of a control command** as **workload success**. For example, a cloud API returning a new database ID may only mean provisioning has started. A created Kubernetes Deployment does not prove all pods are healthy, and a Ready pod does not prove the full business transaction chain works.

Set *completion criteria* by level:

| Verification Level | Example Evidence | Appropriate for Which Action? |
| --- | --- | --- |
| Request accepted | Operation persisted in store | API intake of a task |
| Configuration accepted | PR merged or manifest accepted by API | Configuration update requests |
| Resource provisioned | Database/namespace/endpoint exists with stable ID | Resource provisioning requests |
| Runtime ready | Readiness checks and dependency conditions met | Golden path declaring an environment ready |
| Business healthy | Synthetic transactions and business SLOs met | Post-deployment quality verification, if defined by the action |

An IDP does not have to wait for every level in every workflow. What matters is **not collapsing these levels into a single ambiguous success label**.

## 6. Distinguishing the Platform Control Plane from the Kubernetes Control Plane

These two terms are easily conflated when applications run on Kubernetes.

- **IDP platform control plane** cares about "which team may create which service, under what template and policy, who approves, what is the request status, and what is the developer experience?"
- **Kubernetes control plane** consists of components like `kube-apiserver`, `etcd`, `kube-scheduler`, and `kube-controller-manager`; it manages object state and schedules workloads within a cluster.
- **Kubernetes worker nodes** run kubelet, container runtime, and application pods; they are where application processes consume CPU/memory and receive traffic.
- **GitOps/IDP controller** may send desired state via the Kubernetes API or sync from Git. It does not replace the Kubernetes scheduler and does not need to sit on the HTTP request path to pods.

Example of creating a deployment:

```text
Developer
   |
   v
IDP portal + API --- policy / template / operation
   |
   v
Workflow + GitOps change  (internal product control)
   |
   v
GitOps controller --> Kubernetes API server (cluster control)
   |                         |
   |                         v
   |                    Scheduler / controllers
   |                         |
   v                         v
Desired manifests        Worker nodes / pods
                              |
                              v
                    Business traffic to application
```

If the IDP itself is deployed **on Kubernetes**, the portal and orchestrator pods are also workloads running on the cluster from Kubernetes's perspective. However, in terms of **role within the IDP architecture**, they remain control plane components of the platform product. Therefore, one must clearly state **which system's boundary is being drawn**.

## 7. Deployment Architecture: Centralized, Distributed, or Hybrid?

### 7.1. Centralized Control Plane

An IDP has a centralized portal, API, catalog, workflow, and policy managing multiple clusters/environments. This model offers a consistent interface, centralized template management, and centralized auditing, but requires handling multi-tenancy, permission isolation, and impact if a central component fails.

**Suitable when:** a unified entry point is needed for many teams and service-creation paths are relatively uniform.

### 7.2. Controllers/Agents Near Runtime

The central control plane issues desired state or requests, while agents/controllers in each cluster or account apply changes locally. Agents can **pull** configuration from Git or authorized queues, reducing the need to open direct management connections from the center to every cluster.

**Suitable when:** managing many clusters, multiple regions, isolated network environments, or needing to limit blast radius per account/cluster.

### 7.3. Hybrid Model

A common pattern in principle:

- **Centralized:** service catalog, interface, API contracts, template versions, requester identity, product-level policies, and operation history.
- **Distributed:** provider adapters, GitOps reconcilers, cluster-level controllers, and workload runtimes in each environment.
- **Cross-boundary sync:** events, Git commits/PRs, resource references, status reports, and telemetry; all authenticated, versioned, and deduplicated.

There is no single default best model for every organization. Consider **autonomy during network partitions**, regulatory/data-residency requirements, per-cluster administrative authority, change latency, and agent operational overhead.

### 7.4. Network and Permission Boundaries

When the control plane manages resources in target environments, restrict the management paths:

1. Portal and CLI call the API only with user identity, never receiving cloud admin tokens.
2. API enforces RBAC/ABAC and policies for team, environment, resource profile, and action.
3. Workflows use dedicated service identities; each provider adapter holds least-privilege permissions for its target scope.
4. Agents/controllers receive configuration from trusted channels; verify source, signatures, or system-appropriate authentication.
5. The runtime identity of `orders-api` holds only the permissions needed to access its application data and dependencies.
6. Secrets are delivered via secret managers/workload identity; never embedded in template outputs, the catalog, or operation logs.

**Separate resource-control permissions from business data read/write permissions.** Permission to create a database instance must not simultaneously grant permission to read all customer data tables. Similarly, a developer's permission to create `staging` does not mean they are authorized to deploy to production.

## 8. What Happens When One Plane Fails?

One benefit of separation is keeping the **traffic-serving path** appropriately independent from the **change-management path**. However, one must not claim that applications always run normally when the control plane breaks: that depends on actual dependencies and infrastructure state.

| Incident | Control Impact | Runtime Impact to Evaluate | Appropriate Response |
| --- | --- | --- | --- |
| Developer portal unreachable | Developers struggle to create environments and track operations | In-flight business requests usually do not traverse the portal | Monitor and restore portal; provide controlled operational access paths |
| Self-service API fails | Cannot accept new actions; CLI/portal disrupted | Running workloads can continue if they do not depend on the IDP API | Restore API; keep IDP API out of application hot paths |
| Workflow queue/worker stops | New or in-progress operations slow/stall | Running applications can still serve traffic; new rollouts are affected | Recover from checkpoints; handle duplicate messages safely |
| GitOps controller stops | New configs are not reconciled; drift may go uncorrected | Existing workloads can run; changes/recovery are delayed | Check sync and health; re-run reconciliation safely |
| Kubernetes API server fails | Hard to deploy/scale or adjust cluster state | Existing pods may continue serving under certain conditions; scheduling and controllers may be affected | Recover cluster control plane and assess dependent runtimes |
| Application worker node/ingress fails | IDP may still accept requests | Customers may see errors/timeouts; capacity lost | Prioritize runtime recovery, traffic rerouting, and HA handling |
| Application database fails | IDP catalog may still work | Business transactions fail even though the provisioning API is healthy | Run database runbooks, failover/restore as designed |
| Runtime secret/identity provider disrupted | Control plane may fail to rotate/issue new credentials | Applications may continue or fail when needing new tokens/secrets | Check cache/TTL and access-refresh paths |

The design goal is to **reduce unnecessary synchronous dependencies**, preventing a portal or workflow outage from halting all customer requests. Do not rely solely on network or cluster separation to assume this goal is met by default. Audit actual runtime dependencies: does the application call a centralized policy service on every request? Does it need tokens from a failing system? Are DNS endpoints and proxies available? Does the autoscaler work when the Kubernetes API has issues?

### 8.1. Blast Radius and Isolation Levels

A bug in a template or provider adapter can impact multiple teams simultaneously if the control plane is shared. Mitigations may include:

- Partitioning queues/workers and concurrency limits by tenant, environment, or provider.
- Using least privilege, scoped resource boundaries, and dedicated policies for production.
- Versioning templates, rolling out gradually to pilot groups, and maintaining config rollback/recovery paths.
- Setting quotas, rate limits, and circuit breakers per provider.
- Isolating a localized workflow failure from an entire control API outage.
- Maintaining controlled resource lookup, runbooks, and incident remediation access even when the portal is down.

Infrastructure rollback operations must account for data safety. Never automatically delete a database containing data just because a deploy step failed; record **partial success**, identify which resources were provisioned, and require an appropriate cleanup process.

## 9. Policies, Audits, and Security Along Both Paths

The difference between **configuration changes** and **business transactions** demands two types of controls:

| Question | Primary Decision Point | Example |
| --- | --- | --- |
| Who may create an environment? | IDP API/policy | Team A can provision resources in `staging`; production requires approval |
| Does the deployment pass testing and review? | CI/CD gate, workflow policy checks | Image must meet release criteria |
| Which worker may create databases? | Cloud IAM / workload identity / provider policy | Service account may only manage approved profiles |
| Which application may query data tables? | Database IAM/ACLs and workload identity | `orders-api` accesses only its required schema |
| Who may call business endpoints? | API gateway, application authN/authZ | Users only view orders within their access rights |
| When can a resource be deleted? | IDP policy, approval, retention rules | Confirmation required for production databases holding data |

The IDP cannot replace all runtime security mechanisms. A self-service API accepting a request does not mean the application automatically gains permission to access all data. Conversely, a healthy running service does not prove its creation process complied with policy.

Control plane audits should record: actor, team, action, timestamp, target resource, template version, policy decision, approver, operation ID, and provider outcome. Runtime audits should focus on business access operations, permissions, and regulatory data compliance. **Never pass secrets or sensitive data through events and logs** just to link the two audit sources conveniently.

## 10. Monitoring and SLOs: Two Different Kinds of "Success"

If the platform team only monitors portal HTTP 200 responses, they may miss a queue stuck for hours. If they only watch application CPU and latency, they may miss a terrible service-creation experience.

### 10.1. Measuring Control Plane Health

Metrics to consider:

- **Self-service completion rate:** percentage of actions completing per definition, segmented by template, environment, team, and failure cause.
- **Provisioning lead time:** time from request acceptance to resource meeting usable conditions; report percentiles rather than averages alone.
- **Queue age / workflow stuck duration:** oldest unstarted task, steps waiting longer than expected, retry or dead-letter rates.
- **Policy rejections and approval wait time:** types of blocked requests, reasons, wait duration; distinguish system errors from intentional denials.
- **Catalog freshness / drift:** metadata sync lag, percentage of resources missing owners or deviating from desired config.
- **Developer experience:** golden path adoption rate, time to first deploy, number of tickets requiring platform intervention, journey satisfaction.

### 10.2. Measuring Runtime Health

Common metrics include:

- **Availability and error rate:** percentage of successful requests/transactions from the user's perspective.
- **Latency:** p50/p95/p99 by endpoint or critical transaction.
- **Traffic and saturation:** request rate, queue backlog, CPU/memory, connection pools.
- **Data correctness and dependency health:** database connection errors, queue lag, transaction outcomes, recovery speed after errors.
- **Recoverability:** time to detect, recover, failover, restore, and re-verify.

For example, a control plane **target** might be "at least 95% of preview environment creation requests complete under 10 minutes" under defined conditions. An application **target** might be "99.9% of order-read requests succeed within an agreed measurement window." These are only illustrative examples to show how SLOs are separated; real thresholds must be chosen from user expectations, system capacity, and operational data.

### 10.3. Connecting Both Observability Streams Without Mixing Responsibilities

Attach `operationId`, `serviceId`, `environment`, `deploymentRevision`, and `resourceId` to logs and telemetry **at the appropriate scope**. From an operation page, a developer can navigate to pipelines, manifests, deployments, runtime dashboards, and runbooks. From a runtime error, an SRE can determine which version was deployed and by which operation, without customer requests needing to pass or call the IDP to query that history.

## 11. Architectural Decisions to Align On

Before building an IDP or adding a new golden path, platform and product teams must answer:

1. **Logical boundaries:** which component receives intent, which manages state, which runs applications, and which only observes?
2. **Data path:** which dependencies does a business request traverse? Does it accidentally call the IDP control plane API?
3. **Source of truth:** is Git, the operation store, the service catalog, or cloud/Kubernetes authoritative for each attribute type?
4. **Success contract:** request accepted, configuration applied, resource ready, or business healthy? Which level does the UI show?
5. **Execution mechanism:** central push, agent pull, GitOps reconciliation, or pipeline? Where are retries, timeouts, and external resource IDs managed?
6. **Fault isolation:** how do portal/workflow/cluster failures impact existing workloads and new deployment tasks? Are blast radius limits in place?
7. **Permission boundaries:** which identities do requesters, provisioning workers, and runtime applications use? Is least privilege violated anywhere?
8. **Operations:** who handles stuck workflows, who handles application 5xx errors, and who handles drift and stale metadata?
9. **Measurement:** track both IDP self-service effectiveness and application service quality with purpose-built metrics.

### Mistakes to Avoid

- **Using machine/cluster names to define planes:** control plane and runtime are role-based separations of responsibility; they can coexist physically.
- **Using the control plane as a mandatory proxy for every customer request:** increases latency and unnecessarily widens failure scope.
- **Equating all control planes:** the Kubernetes API server differs from the IDP's service catalog/control API; a mesh control plane differs from mesh data plane proxies.
- **Treating a sent provisioning command as a healthy resource:** actual state and completion criteria must be observed.
- **Consolidating all permissions into one IDP service account:** lets a single adapter bug impact a wide blast radius.
- **Measuring only portal uptime or only application uptime:** overlooks the quality and reliability of the provisioning process.
- **Assuming applications are always independent when the control plane fails:** real runtime dependencies, token rotation, DNS, scaling, and policies must be audited.

## 12. Case Study Exercise

**Context:** A company has three development teams sharing an IDP. The platform provides a golden path to create applications on Kubernetes with cache and database. One morning, the portal goes down for 30 minutes; simultaneously, a cluster running `checkout-api` experiences an ingress failure. Operations receives two types of reports: "cannot create new services" and "customers cannot complete payments."

**Practice requirements:**

1. Trace the path for a **developer self-service request** and the path for a **customer payment request**. Identify which components belong to the platform control plane, Kubernetes control plane, and application runtime.
2. Classify the incidents and list minimum signals to inspect: API error rate, queue age, ingress 5xx, application health, database connectivity.
3. Propose impact-based remediation priority: how to restore payments without waiting for the portal to come back up, if actual dependencies allow?
4. Design recovery for in-flight operations when the portal/API returns. Explain deduplication if developers clicked "Create" multiple times.
5. Specify permission policies for three identities: developer, workflow worker, and the `checkout-api` application.
6. Choose one SLO for the provisioning experience and one SLO for payment requests; explain why a single shared metric cannot be used.

**Reference solution hints:** the portal outage belongs to the self-service control path, whereas the ingress failure sits on the transaction-serving path. The two incidents must be tracked and prioritized by their separate impacts. Verify shared dependencies (such as identity, network, secret manager) before concluding they are completely independent. Workflows should have durable operation IDs and resource bindings to resume safely. Users must not hold cloud admin credentials, and workloads must not hold infrastructure provisioning permissions.

## 13. Knowledge Summary

Within the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** architecture, the IDP control plane receives and orchestrates developer intent through the **service catalog, templates, self-service API, workflows, and policies**. The application runtime executes workloads, serves traffic, and operates on business data using provisioned resources. The two sides interact through desired state, providers, controllers, and outcome observation; they have distinct operational goals, permissions, and SLOs.

Clean boundaries allow platform workflows to evolve without forcing every customer transaction to depend on the portal, while enabling developers to self-serve along golden paths and platform teams to maintain traceable control over infrastructure. In practical design, always verify **request paths, state sources, execution permissions, and fault isolation** rather than relying solely on physical deployment diagrams.
