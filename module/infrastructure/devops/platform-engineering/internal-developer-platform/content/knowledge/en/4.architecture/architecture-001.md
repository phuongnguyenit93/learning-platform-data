# Layering Interface, API, Job Orchestration, and Resource Provisioning Systems

## 1. Context and Architectural Goals

An **Internal Developer Platform (IDP)** is an internal product that helps development teams perform common tasks—creating new services, provisioning environments, requesting databases, deploying, and observing services—through standardized *golden paths*. The goal is not merely to automate a few infrastructure commands, but to provide a consistent, controllable, and sustainably supportable self-service experience.

Within the scope of **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, the architecture must connect the **service catalog**, **templates**, **self-service API**, **guardrails**, **platform operations**, and **developer experience measurement**. One extensible way to organize this is to separate four main layers:

1. **Experience interface**: where developers discover services, select templates, and track requests.
2. **API and control plane**: where authentication, authorization, data contract validation, and user intent recording take place.
3. **Job orchestration**: where long-running, asynchronous, and failure-resumable workflows are executed.
4. **Resource provisioning system**: where adapters interact with Kubernetes, cloud, Git, CI/CD, databases, or secret management systems.

For example, a developer wants to create `payments-api` in the `staging` environment. The IDP can create a repository from a template, register the service in the catalog, provision a namespace, configure a pipeline, and grant database connection permissions. The user only needs to provide a few valid parameters; the rest is the platform's responsibility. Each layer must have clear boundaries so that adding a cloud provider, replacing the interface, or modifying a deployment workflow does not require rewriting the entire IDP.

### Overview Diagram

```mermaid
flowchart TB
    Dev["Developers / product teams"] --> UI["Developer Portal / CLI / IDE"]
    UI --> API["Self-service API"]
    API --> Auth["Authentication, authorization, policy"]
    API --> Catalog["Service catalog, templates, metadata"]
    API --> Store["Operation store / request state"]
    API --> Queue["Task queue"]
    Queue --> Workflow["Workflow engine / orchestrator"]
    Workflow --> Policy["Runtime policy checks"]
    Workflow --> Adapter["Resource provider adapters"]
    Adapter --> Git["Git / CI-CD / GitOps"]
    Adapter --> K8s["Kubernetes"]
    Adapter --> Cloud["Cloud / database / secrets / DNS"]
    Workflow --> Store
    Adapter --> Observe["Actual resource state"]
    Observe --> Workflow
    Store --> API
    API --> UI
```

The diagram illustrates the **control plane**, which does not mean every connection must live in separately deployed services. A small IDP can start with a cleanly modularized backend application, a queue, and a pool of workers. As scale, load, and operational needs grow, those logical boundaries become independent services only when there is a concrete benefit.

| Layer | Primary Responsibilities | Inputs | Typical Outputs | What This Layer Should Not Own |
| --- | --- | --- | --- | --- |
| Interface | Golden path discovery, parameter collection, progress display | Forms, CLI commands, template selections | Structured requests; status screens | Cloud credentials or resource creation logic |
| API / control plane | Data contracts, identity, permissions, limits, request persistence | HTTP/gRPC requests with caller context | `operationId`, validation errors, logical resources | Running long provisioning chains directly inside an HTTP request |
| Orchestration | State transitions, step dependencies, retries, timeouts, approvals | Accepted operations | Traceable provisioning commands and progress | Cloud-specific SDK details |
| Resource provisioning | Translating logical requests into target system changes, observing outcomes | Standardized resource spec, authorized workload identity | Resource IDs, status, categorized errors | Portal experience decisions or product-level access permissions |

**Overarching principle:** the interface expresses **intent**, the API verifies **permissions and validity**, the orchestrator manages **progress**, and the provider executes **controlled changes** on real resources.

## 2. Experience Interface Layer: Designing Around the Developer Journey

Common consumption channels include a **Developer Portal**, **CLI**, and sometimes IDE plugins or internal chat system workflows. They may differ in presentation, but they must use the same self-service API contract so outcomes do not depend on the invocation channel.

A useful IDP interface typically provides:

- **Service catalog**: looking up services, owners, repositories, documentation, environments, dashboards, runbooks, and lifecycle status.
- **Templates / golden paths**: forms for creating services or resources with safe defaults; exposing only choices that development teams actually need to make.
- **Self-service actions**: actions such as creating an environment, adding a database, requesting access permissions, deploying a version, or decommissioning trial resources.
- **Progress and outcomes**: which step is running, which step requires approval, where a failure occurred, links to logs or created resources, and how to retry with proper permissions.
- **Product feedback**: inline guidance, completion time, actionable error messages, and a channel to send feedback to the platform team.

For example, a **Create API Service** template might ask for `serviceName`, `ownerTeam`, `runtime`, `environment`, and `databaseProfile`. The template should not ask users to manually enter a cluster ID, IAM role name, or database connection string if those values can be derived from policy and platform configuration.

### Frontend Validation and Backend Guarantees

The interface can check naming formats, display quota limits, and estimate costs before submission. However, **frontend validation only improves user experience** and cannot replace API validation: a CLI or user can call the API without going through the portal. Authorization limits, budgets, and allowed environments must be re-verified on the server.

Interface design must embrace an **asynchronous** model: clicking "Create" may return an operation ID immediately while provisioning takes multiple steps. The interface should navigate the user to the operation page and update status via polling or events, rather than keeping an HTTP request open until Terraform or a pipeline finishes.

## 3. API Layer: Self-Service Contract and Control Plane

The API is the unified entry point for all clients. It receives requests in developer domain terms—for example, "create a Java service on staging with a small database profile"—and maps them into a validated **desired specification**.

Minimum responsibilities of this layer:

1. **Authentication**: verify identity using an organization-supported mechanism, such as OIDC/OAuth 2.0.
2. **Authorization**: evaluate whether the caller has permission to perform the action for the corresponding `ownerTeam`, environment, and resource type.
3. **Input validation**: check schema, template version, naming, environment type, resource profile, and cross-field constraints.
4. **Policy preflight**: check quotas, network rules, allowed resource types, mandatory owner/cost center, and approval conditions.
5. **Idempotency and deduplication**: protect against repeated clicks or client retries after connection drops.
6. **Operation lifecycle**: persist the request in a durable state store, dispatch work to the orchestrator, and return an ID for querying.
7. **Audit**: record the requester, timestamp, template/policy version, decision, and correlation ID links.

### An Illustrative API Contract

```http
POST /v1/services HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: create-payments-api-staging-001

{
  "name": "payments-api",
  "ownerTeam": "payments",
  "template": "web-api",
  "templateVersion": "2.1.0",
  "runtime": "java",
  "environment": "staging",
  "resources": {
    "databaseProfile": "small-postgres"
  }
}
```

This is a **hypothetical design contract**, not an out-of-the-box endpoint of a specific product. When a request is valid and persisted, the API may return:

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_7e42
Content-Type: application/json

{
  "operationId": "op_7e42",
  "status": "PENDING",
  "serviceRef": "payments/payments-api",
  "statusUrl": "/v1/operations/op_7e42"
}
```

`202 Accepted` only confirms **the system has accepted the request for processing**; it does not guarantee that resources have been created successfully. The client reads `GET /v1/operations/op_7e42` to obtain status and structured error messages. `GET /v1/services/{id}` can be used to view the service record after creation; a succeeded operation should not be equated with the long-term runtime health of the service.

**Idempotency** must be concretely defined: the key is typically scoped to the caller or tenant, the action, and a retention window; the same key with the same payload returns the same logical result, whereas the same key with a different payload must be rejected. Inside the orchestrator and providers, duplicate command tolerance is still required because queue mechanisms often provide *at-least-once* delivery. Having an idempotent API does not mean downstream steps automatically execute exactly once.

### Catalog, Templates, and Data Ownership

- **Template registry** owns golden path definitions, parameter schemas, and approved versions. Workflows must store the **selected template version** so a later template update does not alter an in-flight task.
- **Service catalog** owns metadata for discovery: name, owner, repository, environments, dependencies, documentation, and operational links. The catalog can be synchronized from Git, APIs, or other systems.
- **Operation store** owns self-service progress: status, steps, errors, retry history, requester, and resource bindings. It does not replace the catalog.
- **Target systems** (Kubernetes, cloud, databases, etc.) are the source of truth for actual resource state. Data in the catalog or operation store can lag during synchronization.

Some implementations choose a portal like Backstage or build a custom portal. Tool selection does not change the principle: **the catalog helps find and understand services; the orchestrator and providers are responsible for executing the work**.

## 4. Job Orchestration Layer: Turning Requests into Reliable Workflows

A self-service action rarely consists of a single step. Creating a service may depend on creating a repository, registering a workload identity, provisioning a namespace, configuring a database, generating manifests, opening a GitOps pull request, and waiting for the target system to reconcile. If an HTTP controller executes these sequentially in memory, a timeout, backend redeployment, or mid-flight worker crash can leave resources half-created with no way to know how to proceed.

A **Workflow engine / orchestrator** manages a *durable operation*: each step has inputs, preconditions, outputs, retry policies, and deadlines. Depending on scale, this can be implemented with a dedicated workflow engine, a job queue with a state machine, or a Kubernetes controller. More important than the tool name is the ability to **recover after restarts, prevent duplicate execution, and observe progress**.

### Example Dependency Chain

```mermaid
flowchart TD
    Start([Request accepted]) --> Validate["Recheck policy and execution preconditions"]
    Validate --> Repo["Create repository from template"]
    Repo --> Identity["Create workload identity / secret reference"]
    Identity --> Space["Prepare namespace and quota"]
    Space --> DB["Provision approved database profile"]
    DB --> GitOps["Generate config and GitOps changes"]
    GitOps --> Ready{"Readiness conditions met?"}
    Ready -->|Yes| Register["Update catalog and outputs"]
    Register --> Done([SUCCEEDED])
    Ready -->|Not yet, within deadline| Ready
    Ready -->|Expired or permanent error| Fail([FAILED / NEEDS_ATTENTION])
```

The diagram simplifies the retry branch. In production implementations, **do not create a busy loop** to check `Ready`: schedule the next check with backoff intervals and timeouts, or listen for events from the target system. Workflows can have parallel steps, approval conditions, and multiple branches depending on the template.

### Operation States and Corresponding Behavior

| State | Meaning | Platform Behavior |
| --- | --- | --- |
| `PENDING` | Received, not yet started | Enqueue, display tracking ID |
| `RUNNING` | One or more steps executing | Record checkpoints, step status, resource IDs, and linked logs |
| `WAITING_APPROVAL` | Requires decision from an authorized person | Display approver/group and deadline; do not hold a worker blocked indefinitely |
| `WAITING_EXTERNAL` | Waiting on pipeline, cloud API, or GitOps reconciliation | Schedule re-check or accept authenticated callback |
| `SUCCEEDED` | All completion conditions of the operation are met | Publish outputs and resource links; write audit log |
| `FAILED` | Cannot complete under defined policy | Classify error, show failed step and state of partially created work |
| `CANCELLED` | Request cancelled under valid rules | Stop unstarted steps, decide which resources need cleanup |
| `NEEDS_ATTENTION` | Requires manual intervention or resolving inconsistent state | Emit operational signal, provide runbook and responsible owner |

Not every IDP needs these exact state names. However, **state definitions and transitions must be consistent across the API, workers, and portal**. Saving `SUCCEEDED` is only valid after completion conditions have been verified, not immediately after sending a request to the cloud.

### Retries, Timeouts, and Recovery

- **Transient errors**: overloaded provider APIs, dropped connections, network timeouts. Retry with limits using exponential backoff and jitter; keep the idempotency key stable on provider calls.
- **Permanent errors**: policy denial, invalid resource name, insufficient quota with no automatic remediation path. Fail fast and return a clear reason.
- **Unknown-state errors**: request was sent but the client timed out, leaving it unknown whether the cloud created the resource. Before creating again, query by external resource ID, tags, or stable identifier.
- **Partial failure**: repository created but database provisioning failed. Record each step's outputs explicitly and perform *compensation* where safe; some resources holding data or external state cannot be rolled back automatically.
- **Worker restart**: when a new worker takes over, it must reconstruct state from the operation store/checkpoint rather than assuming previous steps never ran.

Every operation must carry a **correlation ID**, **step ID**, **resource binding**, and start/end timestamps. These values allow linking a user request to jobs, provider commands, and audit events.

### Distinguishing Orchestration and Reconciliation

**Orchestration** answers "which steps make up the workflow, in what order, and under what conditions?" **Reconciliation** answers "does the actual state match the desired state, and how do we converge it?" An environment creation workflow may finish when a configuration pull request is merged, while a GitOps or cloud controller continues reconciling throughout the environment's lifecycle. The IDP must clearly define which steps wait for **resource ready** versus **configuration submitted**, and communicate that exact level of completion to users.

## 5. Resource Provisioning Layer: Adapters and Target Systems

The provider layer hides differences among external systems. The orchestrator should invoke actions using **stable logical contracts**, such as `EnsureNamespace`, `EnsureDatabase`, `CreateRepository`, or `SubmitDeploymentChange`. Concrete adapters map these to the Kubernetes API, Terraform/OpenTofu, cloud APIs, Git providers, CI/CD systems, or GitOps controllers.

An adapter interface at the design level can be expressed as follows:

```ts
// Pseudo-code illustrating contract boundaries, independent of any specific SDK.
type ResourceSpec = {
  logicalId: string;
  environment: string;
  ownerTeam: string;
  profile: string;
};

type ApplyResult = {
  externalId: string;
  phase: "PENDING" | "READY";
  observedVersion?: string;
};

interface ResourceProvider {
  plan(spec: ResourceSpec): Promise<{ summary: string; requiresApproval: boolean }>;
  ensure(spec: ResourceSpec, operationId: string): Promise<ApplyResult>;
  observe(externalId: string): Promise<{ phase: "PENDING" | "READY" | "ERROR" }>;
  remove(externalId: string, operationId: string): Promise<void>;
}
```

This contract clarifies **responsibilities and safe repeatability**, without forcing every provider to support `plan` or `remove` identically. Deleting a database containing data, revoking secrets, or modifying IAM may require approval procedures and dedicated policies. In real systems, adapters must handle typed errors, rate limits, asynchronous state observation, versioning, and trace metadata without exposing credentials.

| Target System | Common Integration Pattern | Design Considerations |
| --- | --- | --- |
| Git and template engine | Create repository, render skeleton, open pull request | Template versioning, repository permissions, avoid committing secrets to Git |
| CI/CD | Trigger pipeline, pass artifact references, retrieve results | Verify callbacks, avoid running pipelines with overly broad permissions |
| Kubernetes | API/controller or manifests via GitOps | Namespace, quota, RBAC, health/readiness, ownership labels |
| Cloud/IaC | Terraform/OpenTofu runner, standard modules, cloud APIs | State locking, drift, cost, concurrency limits, and cloud permissions |
| Database / messaging | Operator or managed service API | Storage capacity, backups, data lifecycle, secret references |
| Secret / identity | Secret manager, workload identity, IAM policies | Never return secret values to the portal; prefer short-lived identities |
| DNS / network | DNS API, ingress, certificate manager | Unique names, certificates, public domain approval flows |

### Separating User Permissions and Execution Permissions

A developer may be allowed to request a `staging` database without needing cloud database admin permissions. The API evaluates the requester's business permissions; workers use a scoped **workload identity** or service account to perform operations. Each adapter receives only the permissions required for its assigned resource scope. Tokens and secrets must never enter API response payloads, logs, or public manifests.

### Desired State, Drift, and Resource Lifecycle

The mapping between `logicalId` (e.g., `payments-api/staging/database`) and the actual `externalId` (database instance, resource ARN, or Kubernetes UID) must be persisted. This identifier enables accurate retries, lookups, decommissioning, and inventory tracking. Attach owner, environment, cost center, and operation reference via metadata/tags/labels on the target system where supported.

After initial provisioning, resources can **drift** due to manual changes or reconciliation failures. The IDP must choose the source of truth and drift detection mechanism for each resource type: GitOps pull requests, periodic Terraform plans, cloud events, or controllers. Never allow both the portal and GitOps to overwrite the same configuration field arbitrarily without clear ownership rules.

## 6. End-to-End Flow: From the "Create Service" Button to Ready State

Suppose the `payments` team needs to create `payments-api` from the `web-api` golden path in the `staging` environment with a small PostgreSQL profile. A reference flow:

| Step | Executing Layer | Verifiable Outcome |
| --- | --- | --- |
| 1. Select template and fill form | Portal | Schema-valid payload; displays description, estimated cost, and limits |
| 2. Submit request | API | Authenticates, checks permissions/quota, persists operation, and returns `202` |
| 3. Plan workflow | Orchestrator | Snapshots template version, step list, correlation ID |
| 4. Create repository and base config | Git/template adapter | Repository ID, commit/PR, and source link |
| 5. Provision environment and dependencies | Kubernetes/cloud/database adapters | External resource IDs, secret references, safe outputs |
| 6. Wait on target systems | Orchestrator + observer | Confirms readiness conditions or records specific error/timeout |
| 7. Register metadata and finalize | Catalog adapter + orchestrator | Owner, repository, resources, runbook, operation `SUCCEEDED` |
| 8. Display results | Portal/CLI | Links to service catalog, pipeline, dashboard, deployment guide |

A subsequent ``deploy`` operation can be a **separate workflow**, using the existing service and enforcing its own deployment permissions. Creating a new service does not necessarily release code to production.

### Sequence Diagram for an Asynchronous Request

```mermaid
sequenceDiagram
    actor Dev as Developer
    participant Portal
    participant API
    participant Policy
    participant Store as Operation Store
    participant WF as Orchestrator
    participant Provider as Resource Adapter
    participant Target as Target System

    Dev->>Portal: Select template and submit request
    Portal->>API: POST /v1/services + Idempotency-Key
    API->>Policy: Check identity, quota, permissions
    Policy-->>API: Permit / deny
    API->>Store: Persist PENDING operation
    API-->>Portal: 202 Accepted + operationId
    API-)WF: Dispatch persisted job
    WF->>Store: RUNNING + checkpoint
    WF->>Policy: Check policy at execution time
    WF->>Provider: ensure(resourceSpec, operationId)
    Provider->>Target: API / GitOps / IaC
    Target-->>Provider: Resource reference or pending status
    Provider-->>WF: External ID + phase
    loop Until outcome or deadline
        WF->>Provider: observe(externalId)
        Provider-->>WF: PENDING / READY / ERROR
    end
    WF->>Store: SUCCEEDED or FAILED + outcome
    Portal->>API: GET /v1/operations/{id}
    API->>Store: Read status
    Store-->>API: Current steps and outcome
    API-->>Portal: Operation status
    Portal-->>Dev: Resource links or actionable errors
```

In production systems, the "persist operation then dispatch job" step should use a **transactional outbox** or equivalent mechanism so work is not lost if the API commits to the database successfully but fails before publishing the event to the queue. Callbacks from external systems must be authenticated and matched against the operation; never treat callback payloads as trusted by default.

## 7. Data Boundaries and Consistency

A minimal data model can be divided into:

| Entity | Key Attributes | Why Separate It |
| --- | --- | --- |
| `TemplateDefinition` | `templateId`, `version`, schema, workflow definition, policy requirements | Can be version-upgraded independently of running operations |
| `Service` | `serviceId`, `ownerTeam`, repository, lifecycle, dependencies | Long-lived object in the catalog |
| `Environment` | `serviceId`, `environment`, desired configuration, resource refs | Allows a service to have multiple environments and distinct configs |
| `Operation` | `operationId`, actor, action, payload hash, status, timestamps | Represents a single request and its execution history |
| `OperationStep` | step ID, attempt, deadline, error code, checkpoint | Enables recovery after restarts and partial-failure investigation |
| `ResourceBinding` | logical ID, provider, external ID, owner, observed status | Maps logical resources to real resources |
| `AuditEvent` | actor, action, target, policy decision, correlation ID | Traces who requested, who approved, and what the system did |

Event contracts between layers must be versioned; events should carry stable reference IDs and essential data rather than copying full secrets or sensitive data. Consumers must tolerate duplicate messages, out-of-order delivery, and late-arriving states. Catalog synchronization can be **eventually consistent**: the UI must distinguish between "creating", "created but not yet in catalog", and "ready" when systems have not finished syncing.

**Ownership** must also be clear: who is allowed to modify resource configurations, whether the platform team or application team owns operations, who approves sensitive changes, and what the process is for ownership transfers. Without clear responsibility boundaries, even a polished service catalog will not resolve operational incidents.

## 8. Policies and Security Across All Four Layers

Guardrails should not be crammed solely into a form UI or a final workflow step. Controls typically need to be placed at multiple points:

| Control Point | Policy Example | Recommended Mechanism |
| --- | --- | --- |
| Template display | Show only profiles and environments valid for the team | UX filtering based on known permissions; always verify on the server |
| API preflight | Teams may only request their own resources; quota not exceeded | AuthZ, RBAC/ABAC, policy engine, quotas |
| Pre-execution step | Production approval still valid; estimated cost within limit | Policy recheck before sensitive actions |
| Provider boundary | Worker only granted permissions on required scope | Workload identity, least privilege, segmentation |
| Post-provisioning | Resource has owner/tags, encryption, backup policy, and proper TTL | Reconciliation, policy-as-code, drift scanning |
| Deletion or major changes | Prevent deleting critical data outside approval flows | Approval gates, dependency checks, retention policies |

These rules should be written as **testable, automatically evaluated policies** where appropriate, and denial reasons should be presented in user-understandable wording. For example: "The `production` environment requires approval from the operations team" is more helpful than a generic `403 Forbidden`. Sensitive infrastructure details or other identities must still remain hidden.

Never grant broad cloud tokens to the portal, store database passwords in the operation store, or place secret values in workflow outputs. The API can return **references** to a secret manager; workloads in target environments access them through appropriate identity mechanisms. Audit logs must redact secret fields and follow a retention policy.

## 9. Operability, Observability, and Incident Handling

The IDP itself is a production service: if the API accepts requests while workflows stop running, or providers hang indefinitely, development teams are blocked. Therefore, observability is needed for both the **user journey** and **technical health**.

| Observation Angle | Signals to Track | Questions It Helps Answer |
| --- | --- | --- |
| Experience | Time from submit to resource ready; time to first deploy | Are users getting results fast enough? |
| Self-service adoption | Percentage of requests without manual tickets/approvals; standard template usage rate | Are golden paths actually reducing toil? |
| Workflow quality | Success/failure rate by action, template version, and step; `WAITING_*` duration | Which step frequently fails or waits too long? |
| API | Request rate, latency, 4xx/5xx errors, retried idempotent requests | Is the entry point stable and easy to use? |
| Queue / workers | Queue age, backlog, retry count, dead-letter events, worker capacity | Is work getting stuck before reaching providers? |
| Provider | Provisioning time, rate limits, drift, permission errors by target system | Which provider is the bottleneck? |
| Platform product | Template abandonment rate, support tickets by step, feedback and satisfaction | Which part of the experience needs improvement first? |

SLOs can be defined per critical action, such as **percentage of staging environment creation requests succeeding within a defined time window**; specific thresholds must be chosen based on real data and the complexity of each resource type, rather than imposing a single arbitrary number across all workflows.

For tracing, propagate `traceId`/`correlationId` from the portal through the API, queue, orchestrator, and adapters. Structured logs should include `operationId`, `stepId`, `provider`, `resourceLogicalId`, `attempt`, and error code, while excluding sensitive data. Operational dashboards should allow navigating from a failed operation to the specific step, related provider logs, created resources, and remediation runbooks.

### Incident Handling Matrix

| Scenario | Symptoms | Controlled Handling |
| --- | --- | --- |
| Client resends request after disconnect | Same `Idempotency-Key` appears multiple times | Return existing operation if payload matches; do not create duplicate resources |
| Queue delivers duplicate job | `ensure` step invoked across multiple attempts | Use stable resource identifiers, existence checks, and checkpoints |
| Cloud returns `429` | Sudden spike in rate-limit errors | Apply backoff, concurrency limits, and per-provider throttling |
| GitOps manifest merged but pod not Ready | Operation stuck in `WAITING_EXTERNAL` | Observe health, enforce deadlines, distinguish deployment failure from provisioning failure |
| Repository created but database failed | Mixed succeeded/failed steps | Save resource bindings, mark partial failure, run compensation if safe |
| Catalog missing newly created resource | Target is Ready, catalog sync lagging | Retry sync, communicate clear status, do not recreate resources |
| Policy changes while awaiting approval | Previous permissions or quota no longer valid | Recheck at sensitive steps, deny with reason, and record audit event |

## 10. Key Design Decisions

### How Should Layered Architecture Be Chosen for Current Scale?

**Small stage:** a single backend with API, catalog, workflow, and provider modules separated by interfaces; one operation database and durable queue; integrating a few high-value golden paths. This reduces deployment complexity while preserving responsibility boundaries.

**Large stage:** as the number of actions, tenants, clusters, and clouds grows, workflow workers can be split by workload type, adapters split by technical domain, and a centralized policy service, event bus, and multi-tenant observability added. Split only when scaling needs, operational ownership, or release lifecycles clearly diverge.

Decisions to answer before implementation:

1. **Where are resources owned?** GitOps, Terraform state, cloud controllers, or direct APIs? Avoid having two mechanisms modify the same attribute.
2. **When is an action considered done?** After submitting config, after provider acknowledgment, or after actual readiness?
3. **Are retries safe?** Which steps require stable IDs, existence checks, or compensation?
4. **Who is responsible on failure?** Platform team, product team, or provider system; what information is surfaced to each party?
5. **Where are policies enforced?** How do user permissions, worker permissions, quotas, approvals, audits, and drift checks work together?
6. **How do we know the IDP is better?** Measure lead time, self-service completion rate, manual support load, and experience quality before and after launch.

### Common Architectural Pitfalls

- **Portal calling cloud APIs directly with user credentials:** makes it hard to control quotas, audit trails, workflow versioning, and shared logic across channels.
- **API waiting for all work to finish before responding:** prone to timeouts, hard to retry, and prevents users from tracking progress.
- **Workflow embedding provider-specific SDKs:** cloud changes ripple across all workflows; hard to test and swap adapters.
- **Storing only a final `success/fail` flag:** impossible to identify which step provisioned resources or recover safely after failures.
- **Treating the catalog as the sole source of runtime state:** users may see stale state and make wrong decisions.
- **Automatically rolling back all partial failures:** risks deleting data or resources still in active use.
- **Measuring template count instead of experience:** more templates do not equate to shorter service creation times or fewer support tickets.

## 11. Architecture Design Exercise

**Scenario:** A team wants to add a "Create pull request preview environment" golden path. The environment includes a Kubernetes namespace, trial database, dedicated URL, and automatic teardown after 72 hours; each team is limited to a maximum of three active environments.

Sketch a design across the four layers:

1. **Interface:** what data must users provide? How should cost, TTL, and status be displayed until the URL works?
2. **API:** what is the request schema, team-based authorization, quota check, idempotency, and how is the operation ID returned?
3. **Orchestrator:** how do steps depend on each other, how are database failures handled, what executes the 72-hour teardown, and what happens if a user requests recreation?
4. **Provider:** which adapters create the namespace, database, DNS, and GitOps config? Where are resource IDs/tags/owner/expiry stored?

**Self-check criteria:** the design must handle duplicate request submissions, worker restarts, database created while DNS fails, quota changing mid-flight, and scheduled environment cleanup continuing to work even when nobody has the portal open. Success can be verified via time from request to URL Ready, on-time auto-teardown rate, and number of cases requiring platform team intervention.

## 12. Takeaways

Layering an IDP establishes **clear responsibility boundaries** for a developer-facing product. The portal helps them understand and request services; the API verifies permissions, persists intent, and provides a stable contract; the orchestrator drives requests through recoverable steps; and providers turn specifications into real resources and observe outcomes. The service catalog, templates, policies, audits, and experience metrics connect these layers into an operable system. When boundaries are well designed, development teams get a consistent self-service path, while the platform team can evolve underlying infrastructure tools without breaking that experience.
