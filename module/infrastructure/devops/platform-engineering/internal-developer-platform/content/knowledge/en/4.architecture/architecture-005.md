# Choosing Synchronous Processing, Asynchronous Jobs, or Reconciliation Loops

## 1. Why Does an IDP Need Multiple Execution Models?

An **Internal Developer Platform (IDP)** enables developers to self-serve services, provision resources, and deploy applications through **golden paths**. On the interface, users see familiar operations like **View**, **Create**, **Update**, and **Delete**. Yet these requests have vastly different characteristics: finding a template can finish in a single request; creating a database takes minutes and may await approval; keeping a deployment at three replicas is a continuous responsibility spanning the application's lifecycle.

Therefore, in the **Architecture** chapter of the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, the right control mechanism must be chosen:

1. **Synchronous processing**: the client calls an API and receives the final outcome of a short operation within the same request/response.
2. **Asynchronous job or workflow**: the API persists the request and returns an operation ID; workers execute subsequent steps and report the result of **a single execution**.
3. **Reconciliation loop**: a controller observes and converges resources toward **desired state** whenever changes or deviations occur throughout the object's lifecycle.

All three models **can collaborate within a single golden path**. For example, a synchronous API validates and persists an operation, an asynchronous workflow creates the repository and provisions the database, and a GitOps/Kubernetes controller reconciles the Deployment. Choosing the right model keeps the self-service API responsive and clear, enables failure recovery, enforces guardrails, and enables meaningful measurement of developer experience.

**Central principle:** know what final outcome the platform is promising the developer. **Request accepted**, **create command sent**, **resource exists**, and **resource verified Ready** are four distinct levels.

## 2. Three Models Answer Three Questions

- **Synchronous:** "Can I execute this and return the final result immediately within request limits?"
- **Asynchronous:** "Which steps must I complete for this request, even if the client leaves or a worker restarts?"
- **Reconciliation:** "Right now, does the resource state match the desired state, and what must be done to bring it back into alignment?"

| Aspect | Synchronous | Asynchronous Job / Workflow | Reconciliation Loop |
| --- | --- | --- | --- |
| Unit of work | HTTP/gRPC request | Job or operation ID | Resource ID with desired specification |
| Duration | Bounded by client/API timeouts | Seconds to hours, may wait on external systems | Repeats on events/schedule over resource lifecycle |
| Immediate result | Completed response or error | Acknowledgment + status URL | Spec persisted; actual state converges gradually |
| Key state | Request/result, transaction | Step, attempt, checkpoint, terminal status | Desired revision, observed revision, conditions |
| Retries | Client or API with bounds | Worker retries individual steps per policy | Requeue, backoff on drift/errors |
| Primary risks | Timeouts and unclear side effects | Lost messages, duplicate execution, partial failures | Non-convergence, thrashing, conflicting controllers |
| Metrics | Request latency and error rate | Completion rate, queue lag, time-to-ready | Reconciliation lag, drift age, condition health |
| Suitable scenarios | Catalog lookup, schema validation, simple single-record updates | Creating repo + DB + pipeline, waiting for approval, deployments | Maintaining replicas, GitOps state, long-lived config policies |

These are **logical responsibility boundaries**, not a mandate for three separate technologies or three microservices. A small IDP can share an API, database, and workers while still designing three distinct contracts.

## 3. Decision Tree: When to Choose Which Model?

Start from the **semantics of the work**, not from "are we using a queue or Kubernetes?"

~~~mermaid
flowchart TD
    Start["A self-service action"] --> State{"Need to continuously keep actual state matching desired state?"}
    State -->|"Yes"| Reconcile["Use reconciliation loop"]
    State -->|"No"| Short{"Short, bounded operation returning final result in one request?"}
    Short -->|"Yes"| Sync["Use synchronous processing"]
    Short -->|"No"| Async["Use async job/workflow"]
    Reconcile --> Provision{"Initial creation involves multiple steps or approval?"}
    Provision -->|"Yes"| Hybrid["Combine async workflow + controller"]
    Provision -->|"No"| Declarative["Persist desired spec, controller converges"]
    Async --> Long{"Need ongoing drift management after completion?"}
    Long -->|"Yes"| Hybrid
    Long -->|"No"| Terminal["End operation and persist outcome"]
~~~

### Questions to Ask Before Deciding

1. **How long must the result be maintained?** Schema validation is instantaneous; a staging environment must be maintained continuously.
2. **How many systems participate?** Git, cloud, databases, and Kubernetes do not share transactions.
3. **Can side effects occur after a timeout?** A cloud API may have accepted a DB creation command even if the client never received the response.
4. **Do users need step-by-step progress?** Service creation with approvals, provisioning, and smoke tests needs operation status.
5. **Can drift occur after completion?** Pods crash, configs get edited manually, certificates expire and need renewal.
6. **Who continues work if the client closes the browser?** Workers or controllers must rely on durably persisted data.
7. **Are failures self-recoverable or do they need human intervention?** Not all policy errors or data deletions can be automatically retried.

**Pragmatic rule:** synchronous for **short, certain outcomes**, asynchronous for **long-running processes with a terminal endpoint**, and reconciliation for **desired states that must be continuously upheld**. Combine them when an action has both an initial creation workflow and long-term maintenance responsibilities.

## 4. Synchronous Processing: Request/Response Contract

### 4.1. Appropriate Use Cases

A synchronous action should finish within a reasonable API timeout and return a **genuinely meaningful final result**. Examples:

- Listing services by owner in the **service catalog**.
- Reading templates, versions, input schemas, and allowed resource profiles.
- Validating names, environments, and form parameters.
- Evaluating permissions or policy preflight when data sources are available.
- Creating a draft record in an internal database when the sole goal is **creating a draft record**.
- Updating minor metadata within a controlled transaction and returning the new revision.

Example of a template lookup API:

~~~http
GET /v1/templates?environment=staging HTTP/1.1
Authorization: Bearer <access-token>
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [
    {
      "id": "http-api",
      "version": "2.3.0",
      "description": "Create an HTTP API following platform standards"
    }
  ]
}
~~~

Here **`200 OK`** is appropriate because the expected result is **the metadata list at read time**. If the API merely initiated database creation, returning `200` labeled "database Ready" would violate the contract.

### 4.2. Strengths and Limitations

**Strengths:** simple for callers, fewer infrastructure components, easy-to-understand errors, straightforward latency SLOs, and easy integration into portals/CLIs. When the entire operation sits inside a single database transaction, commit/rollback boundaries are crisp.

**Limitations:**

- API gateways, browsers, CLIs, and load balancers have timeouts; requests cannot wait indefinitely.
- Effects on cloud/Git outside the DB transaction cannot roll back atomically in the same way.
- Losing a response after the provider already acted leaves the client unsure whether side effects occurred.
- Long requests tie up connections and workers, raising system tail latency.
- Hard to track progress and resume after restarts if handlers keep state only in memory.

Therefore, never choose synchronous processing based solely on **average duration in a test environment**. Evaluate p95/p99, rate limits, network errors, provider variability, and retry impact.

### 4.3. Synchronous APIs Still Need Idempotency and Concurrency Control

Even a short record-creation API can receive duplicate requests when clients lose connectivity. Use unique IDs, scoped idempotency keys, versions/ETags, or optimistic concurrency as appropriate.

A solid synchronous contract must clarify:

1. Which condition confirms the action is **complete**?
2. Which error codes/timeouts are safe to retry?
3. If a client retries, how does the system distinguish an old request from a new one?
4. If two users edit the same object simultaneously, what are the precedence and overwrite-protection rules?
5. Are read and write permissions verified independently of the frontend?

**Note:** the HTTP method does not dictate the processing model. `POST` can complete synchronously or merely accept asynchronous work; what matters are the published semantics and responses.

## 5. Asynchronous Jobs: Accept Early, Process Durably

### 5.1. Sample Scenario: Creating a Service with Database and Pipeline

Suppose the **commerce** team wants to create **orders-api** on staging from the **http-api** template, including a repository, CI pipeline, Kubernetes namespace, and small PostgreSQL instance. Several steps call external providers that can be slow or enter pending states. An **operation** with an ID, status, and history should be created.

Proposed flow:

1. API verifies **caller identity** and owner team.
2. Validates template version, environment, resource profile, and policy/quota.
3. Persists **operation + payload/desired spec + idempotency key** to durable storage.
4. Dispatches work via queue/outbox.
5. Returns **`202 Accepted`**, operation ID, and status lookup URL.
6. Workflow executes steps in dependency order, saving checkpoints and external resource IDs.
7. Providers or observers verify readiness; workflow concludes with success or structured error.

Illustrative request:

~~~http
POST /v1/services HTTP/1.1
Authorization: Bearer <developer-token>
Idempotency-Key: commerce-orders-api-staging-v1
Content-Type: application/json

{
  "serviceName": "orders-api",
  "ownerTeam": "commerce",
  "templateId": "http-api",
  "templateVersion": "2.3.0",
  "environment": "staging",
  "databaseProfile": "postgres-small"
}
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-73b4
Content-Type: application/json

{
  "operationId": "op-73b4",
  "status": "PENDING",
  "statusUrl": "/v1/operations/op-73b4"
}
~~~

This is a **hypothetical contract for design study**, not a default product endpoint. **`202 Accepted` only confirms the request was persisted for processing**, not that the repository or database is ready.

### 5.2. Asynchronous Architecture

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant API as Self-service API
    participant DB as Operation DB + outbox
    participant Queue as Durable queue
    participant WF as Workflow worker
    participant Provider as Git / Cloud / Kubernetes

    Dev->>API: POST /services + Idempotency-Key
    API->>API: AuthN/AuthZ, validation, policy
    API->>DB: Commit operation PENDING + outbox
    API-->>Dev: 202 + operationId
    DB-->>Queue: Dispatcher sends durable event
    Queue->>WF: Deliver operation
    WF->>DB: Claim operation RUNNING
    WF->>Provider: Ensure by logical resource ID
    Provider-->>WF: Resource handle / pending / error
    WF->>DB: Save checkpoint + external ID
    WF->>Provider: Observe and continue steps
    Provider-->>WF: Verification result
    WF->>DB: SUCCEEDED or FAILED
    Dev->>API: GET /operations/{id}
    API->>DB: Read progress and safe outputs
    DB-->>API: Operation state
    API-->>Dev: Status + links + error reason
~~~

A classic failure mode: the API writes an operation to the database and crashes before sending the message. Without recovery, the user sees an operation whose job never runs. A **transactional outbox** or equivalent durable work-handoff mechanism resolves this gap.

However, an event can arrive **more than once**. An outbox does not guarantee every side effect runs exactly once; workers and provider adapters must be idempotent.

### 5.3. Operation Lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> RUNNING
    RUNNING --> WAITING_APPROVAL
    WAITING_APPROVAL --> RUNNING: Approved
    WAITING_APPROVAL --> FAILED: Denied / expired
    RUNNING --> WAITING_EXTERNAL
    WAITING_EXTERNAL --> RUNNING: Event / retry
    RUNNING --> SUCCEEDED
    RUNNING --> FAILED
    RUNNING --> NEEDS_ATTENTION
    PENDING --> CANCELLED
    RUNNING --> CANCELLED: Safe cancellation
    SUCCEEDED --> [*]
    FAILED --> [*]
    NEEDS_ATTENTION --> [*]
    CANCELLED --> [*]
~~~

This is an **illustrative** state machine. Some systems treat `NEEDS_ATTENTION` as intermediate, while others allow resuming after remediation. **Cancellation** does not necessarily delete all resources: ownership, side effects, and data-protection policies must be checked.

| Operation Field | Role |
| --- | --- |
| Operation ID, requester, team, action, target | Identifies who requested what |
| Template version, payload hash | Reproduces the selected golden path |
| Status, step, attempt, deadline | Tracks progress, bounds retries |
| Idempotency scope/key | Detects duplicate requests |
| Checkpoints and per-step results | Recovers after worker restarts |
| Logical ID, external resource ID | Prevents duplicates and inventories resources |
| Approval/policy version | Traces why execution was permitted |
| Error code, retryability, partial output | Assists developers and platform teams in troubleshooting |
| Correlation ID, timestamps | Links API, queue, workflow, and provider logs |

Never store access tokens, database passwords, or kubeconfigs in operation payloads/logs. Workers use identities and secret references scoped appropriately at execution time.

### 5.4. Single Job or Multi-Step Workflow?

A **single job** suffices for background tasks with one main effect, such as rendering documentation or running a check with a clear timeout. A **multi-step workflow** helps when there are dependencies, approvals, waiting states, compensation, and distinct providers.

| Task | Typical Mechanism | What to Verify |
| --- | --- | --- |
| Create repository from template | Job or small workflow | Repo owner, commit, no duplicates |
| Provision managed PostgreSQL instance | Async job + observer | External ID, available status |
| Create service with Git, K8s, DB, CI | Workflow/DAG | Per-step checkpoints, end-to-end outcome |
| Production deploy with approval | Workflow with `WAITING_APPROVAL` | Approver, latest policy, readiness |
| Run migration with multiple checkpoints | Conditional workflow with runbook | Data state, rollback constraints |
| Send post-deploy notification | Separate job with retry/dedup | Avoid making notification a Ready requirement unnecessarily |

### 5.5. When Is a Job Considered Complete?

An operation needs a **completion contract**. For example, creating a service might require the repository to exist with the right owner; creating a staging environment might require waiting for database Ready, Deployment Ready, and smoke tests passing.

An operation marked **`SUCCEEDED`** is **the history of a completed creation or change**. If the application errors out the next day, yesterday's operation does not automatically flip to `FAILED`. Current application health belongs to observed state and runtime monitoring.

## 6. Reconciliation Loops: Maintaining Desired State

### 6.1. Difference in Purpose

**Reconciliation** compares **desired state** against **observed state** and takes necessary actions to make them converge. This model fits resources with long lifecycles that may be changed by other systems or incidents.

For example, **orders-api** requires three replicas running image **`v1.4.2`**. When a pod dies, the Kubernetes controller works to restore the replica count to three. If a GitOps manifest declares `v1.4.2` but someone manually edits it to `v1.4.1`, the GitOps controller detects drift and reapplies the declared version per governance rules.

### 6.2. Five Logical Blocks of a Controller

1. **Desired state:** spec in Git, Kubernetes, or a recognized authoritative configuration store.
2. **Observe:** read actual objects and conditions from Kubernetes/cloud/providers.
3. **Compare:** detect discrepancies on attributes owned by the controller.
4. **Act:** perform create/update/delete when allowed by policy.
5. **Report/requeue:** update status and schedule re-observation via events or backoff.

~~~mermaid
flowchart LR
    Spec["Desired spec + revision"] --> Compare{"Desired and observed match?"}
    Target["Actual resource"] --> Observe["Observe provider state"]
    Observe --> Compare
    Compare -->|"Yes"| Ready["Ready + observed revision"]
    Compare -->|"No"| Policy["Ownership + policy gate"]
    Policy --> Apply["Ensure via provider"]
    Apply --> Wait["Backoff / wait for event"]
    Wait --> Target
    Compare -->|"Cannot auto-remediate"| Degraded["Degraded + alert / runbook"]
    Ready -. "Event / periodic resync" .-> Observe
    Degraded -. "Change event / bounded retry" .-> Observe
~~~

Controllers must not poll continuously without rest. Rate limits, retry/backoff, jitter, and event-driven or resync mechanisms are needed to reduce provider load.

### 6.3. Desired Generation and Observed Generation

Conceptual declarative object example, **not a built-in CRD**:

~~~yaml
apiVersion: idp.example.internal/v1
kind: ServiceEnvironment
metadata:
  name: orders-api-staging
  generation: 7
spec:
  serviceId: commerce/orders-api
  environment: staging
  runtime:
    image: registry.example.internal/orders-api:v1.4.2
    replicas: 3
  database:
    profile: postgres-small
status:
  observedGeneration: 6
  conditions:
    - type: Ready
      status: "False"
      reason: WaitingForDeployment
  lastObservedAt: "2026-12-01T03:15:00Z"
~~~

**`generation=7`** means the spec changed, while **`observedGeneration=6`** indicates the controller has not yet confirmed the latest version. Do not look only at the Ready flag and ignore revision. Only when `observedGeneration` catches up to `generation` and required conditions pass does the UI have proof the desired version was applied.

Other systems may use commit SHAs, ETags, or spec revisions instead of Kubernetes `generation`. The essence is always knowing **which version a Ready state corresponds to**.

### 6.4. Design Principles for a Reconciler

- **Idempotency:** running repeatedly with the same spec yields the same logical outcome without creating a new database on every loop.
- **Level-based reconciliation:** the controller derives decisions from desired and observed state rather than relying on receiving every single event.
- **Ownership:** define precisely which attributes/resources the controller may modify to avoid two controllers overwriting each other.
- **Rate limit/backoff:** prevent request storms when providers return `429` or `503`.
- **Convergence conditions:** specify which revision "Ready" applies to and which attributes have converged.
- **Lifecycle:** handle deletion/TTL via finalizers or equivalent cleanup mechanisms; do not leave orphaned resources.
- **Safe status updates:** updating conditions must not trigger infinite self-reconciliation loops.
- **Degraded/needs attention:** emit signals when self-healing fails or errors require human intervention.

**Do not auto-remediate at all costs.** For example, a data-bearing database should not be deleted and recreated just to apply a different profile without migration/backup/approval workflows.

## 7. Where Are Workflows and Reconciliation Similar, and Where Do They Differ?

Both run after an HTTP request finishes, yet their goals differ.

| Question | Async Workflow | Reconciliation Loop |
| --- | --- | --- |
| Unit of work | Operation ID | Resource ID + desired spec |
| Does it end? | Typically has terminal status | Continues across resource lifecycle |
| Trigger | Specific request or event | Spec change, state change, resync schedule |
| Goal | Complete the steps of one change | Keep actual state aligned with desired state |
| Errors | Retry steps within deadline/budget or fail | Retry/converge as conditions change; alert if unfixable |
| History | Attempts, steps, audit, operation outcome | Events/conditions, observed revision, drift |
| Drift weeks later | Old operation remains `SUCCEEDED` | Controller reconciles or flags conflict |
| Typical integrations | Templates, approvals, Git API, IaC, CI/CD | Kubernetes operators, GitOps, cloud controllers |

A workflow can invoke a controller and wait for a resource to become Ready. After the workflow becomes `SUCCEEDED`, the controller continues reconciling the resource. Conversely, a controller can spawn a short job to run a migration while retaining long-term spec/status tracking.

Never leave a job in `RUNNING` forever just to "keep replica counts right": that destroys the meaning of completion history. Likewise, do not stuff email approvals, ticket creation, and result reporting into a controller lacking an appropriate workflow model and operational ownership.

## 8. Hybrid Design: A Golden Path from API to Controller

Suppose a user wants to create **`orders-api` staging**. Hybrid architecture:

1. Synchronous API verifies caller, checks ownership, template, policy, and quota; persists durable operation/desired spec.
2. Asynchronous workflow creates repository, pipeline, workload identity, and infrastructure requests.
3. Workflow writes or updates immutable-versioned GitOps configuration.
4. GitOps/Kubernetes controller reconciles cluster objects.
5. Observer fetches conditions matching the exact desired revision.
6. Workflow verifies golden path criteria, such as Deployment Ready and smoke tests.
7. Operation transitions to `SUCCEEDED`; outputs show service catalog and resource links.
8. Controller continues monitoring drift after the operation concludes.

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant API as Self-service API
    participant DB as Operation + desired state
    participant WF as Workflow
    participant Git as Git / CI-CD
    participant CR as GitOps / K8s controller
    participant Target as Cloud / Kubernetes
    participant Obs as Observer

    Dev->>API: Create orders-api staging
    API->>API: AuthN/AuthZ/policy and validation
    API->>DB: Persist operation + pinned template version
    API-->>Dev: 202 Accepted + operationId
    DB-->>WF: Durable trigger
    WF->>Git: Create repository + pipeline
    Git-->>WF: Repo ID + commit
    WF->>DB: Checkpoint
    WF->>Git: Submit desired GitOps revision
    Git-->>CR: Desired revision changed
    CR->>Target: Ensure namespace / deployment
    Target-->>CR: Actual conditions
    CR-->>Obs: Ready / Degraded / observed revision
    Obs-->>WF: Verified conditions
    WF->>DB: SUCCEEDED + links + audit
    Dev->>API: GET /operations/{id}
    API-->>Dev: Status and outcomes
    Note over CR,Target: Controller continues after operation finishes
~~~

### Separating Management Paths from Customer Request Paths

Once the service is running, a business request flows from load balancer/ingress to workloads and databases. It **does not need to call the IDP developer portal or workflow engine** to process each transaction. Controllers may live on the same cluster while retaining a control role. Notably, self-service API SLOs, provisioning lead time, and application availability must be measured separately.

## 9. Choosing a Model for Each Action in the Service Catalog and Self-Service API

| Action | Appropriate Mechanism | What Must Be Proven |
| --- | --- | --- |
| List services by team | Synchronous | Authorized read, catalog freshness displayed |
| View template/profile details | Synchronous | Template version and valid input policies |
| Validate service name before creation | Synchronous | Preflight result, not treated as name reservation |
| Create draft metadata in a DB transaction | Synchronous | Record and version committed |
| Create Git repository and CI pipeline | Async if dependent on provider/wait states | Repo owner, commit, pipeline/config |
| Provision managed PostgreSQL | Async + observe; reconcile if long-lived | DB external ID, available status, and access policy |
| Create staging namespace + quotas | Async or desired spec + controller | Namespace UID, correct quotas/RBAC |
| Deploy service to Kubernetes | Async workflow + GitOps reconciliation | Commit, applied revision, Deployment Ready |
| Maintain replica count | Reconciliation | Desired and observed replicas converge |
| Ensure TLS certificate renewal | Reconciliation | Certificate validity and renewal conditions |
| Production deploy with approval | Async workflow combined with controller | Approval, policy, rollout, smoke test |
| Decommission preview environment on TTL | Scheduler/controller + async cleanup if multi-step | Zero leftover resources, quota properly released |
| Display operation status | Synchronous read API or stream | Authorized read, status and `lastUpdatedAt` |
| Run single post-deploy smoke test | Job/step inside async workflow | Result tied to exact deployment revision |

Not **every** Git repository must be created asynchronously. If a provider has a fast, bounded contract returning reliable final results, a synchronous endpoint can be acceptable. Still, timeouts and duplicate risks on network errors must be evaluated.

## 10. Idempotency, Retries, and Recovery: Shared Requirements, Different Application

### 10.1. A Lost Response Does Not Prove Nothing Happened

Suppose an HTTP request to create a database times out. Three possibilities exist:

- Cloud never received the command.
- Cloud received it and is still creating.
- Cloud finished creating it, but the response was lost.

If the client or worker immediately sends a fresh create without checking, duplicate resources and extra costs can result. The solution requires a **stable logical resource ID**, provider idempotency tokens where available, external resource IDs, ownership tags, and an **observe-before-create** step.

### 10.2. Three Layers of Idempotency

| Layer | Duplication Scenario | Mitigation |
| --- | --- | --- |
| API | User double-click, client retry after timeout | Scoped idempotency key per caller/action, payload hash |
| Workflow | Queue delivers duplicate message or worker restarts | Step IDs, checkpoints, operation claim/lease |
| Provider/controller | `Ensure` invoked repeatedly or reconciler reruns | Logical ID, external ID, desired/observed diff, provider idempotency |

Illustrative pseudo-code snippet:

~~~ts
type DatabaseSpec = {
  logicalId: string;
  ownerTeam: string;
  environment: string;
  profile: string;
};

async function ensureDatabase(spec: DatabaseSpec, operationId: string) {
  const binding = await bindingStore.find(spec.logicalId);
  if (binding?.externalId) {
    return provider.observe(binding.externalId);
  }

  const existing = await provider.findByLogicalIdAndOwner(
    spec.logicalId,
    spec.ownerTeam
  );
  if (existing) {
    await bindingStore.save(spec.logicalId, existing.id, operationId);
    return provider.observe(existing.id);
  }

  const requestToken = operationId + ":" + spec.logicalId;
  const result = await provider.ensure(spec, requestToken);
  await bindingStore.save(spec.logicalId, result.id, operationId);
  return provider.observe(result.id);
}
~~~

This is **pseudo-code to illustrate responsibilities**, not a complete production adapter. Specifically, a *find-then-create* sequence is non-atomic when two workers run concurrently. Locks/leases/reservations or provider idempotency primitives are required to handle races. If a provider does not support reliable lookups, the system must mark unknown states and allow appropriate intervention.

### 10.3. Failure Gaps and Mitigations

| Failure Point | Impact | Recovery Mechanism |
| --- | --- | --- |
| API writes operation but does not publish to queue | Orphaned job | Transactional outbox / durable handoff |
| Queue delivers twice | Same step runs multiple times | Claim/lock + checkpoint + idempotency |
| Worker dies after provider create | Unsure if resource exists | Observe external/logical ID before retrying |
| Provider returns `429` | Retry storms | Exponential backoff, jitter, concurrency limits |
| Controller misses spec change event | Prolonged drift | Level-based reconcile and resync |
| Two controllers edit same field | Oscillating state | Clear field ownership and source of truth |
| Quota changes while workflow waits | Could exceed policy | Atomic reservation and recheck |
| Catalog sync lags | User cannot see newly created resource | Separate catalog projection from operation/observed state |
| Cleanup fails | Orphaned resources | Resource bindings, bounded retries, alerts/runbooks |

### 10.4. Compensation Differs from Reconciliation

**Compensation** in a workflow offsets a failed operation, such as cleaning up a temporary unused namespace. It is not an ACID rollback across cloud/Git/Kubernetes and may be unsafe for data-bearing databases.

**Reconciliation** brings existing resources back to desired state. If desired state still requests the resource to exist, a controller should not delete it just because an old workflow `FAILED`. Only when desired state specifies removal does the controller handle deletion according to ownership, retention, and policy.

Deleting critical data requires dedicated approvals, backups, and controls. Never equate "retrying harder" with "better self-healing."

## 11. API, Status, and Developer Experience Must Align

### 11.1. What Do HTTP Status Codes Describe?

- **`200 OK` / `201 Created`**: synchronous action completed according to the endpoint's contract.
- **`202 Accepted`**: system accepted asynchronous work to proceed; returns operation ID.
- **Structured `4xx`**: invalid input, unauthorized, conflict, or policy denial.
- **`5xx` and appropriate system errors**: unable to reliably satisfy/accept the request.
- **Desired spec write succeeded**: confirms revision was saved; **does not mean the controller has converged**.

Example status response:

~~~json
{
  "operationId": "op-73b4",
  "status": "WAITING_EXTERNAL",
  "target": "commerce/orders-api",
  "currentStep": "wait-deployment-ready",
  "desiredRevision": "git:abc123",
  "conditions": [
    {
      "type": "DatabaseReady",
      "status": "True"
    },
    {
      "type": "WorkloadReady",
      "status": "False",
      "reason": "AvailableReplicasBelowExpected"
    }
  ],
  "lastUpdatedAt": "2026-12-01T03:20:00Z"
}
~~~

IDs and timestamps are illustrative only. Clients may use bounded polling, SSE/WebSockets, or authenticated callbacks. All status reading paths require authorization checks, as operations may contain resource names, external IDs, and sensitive internal links.

### 11.2. Experience Should Accurately Reflect the Model

| Displayed State | Information Helping Developers Act |
| --- | --- |
| Synchronous completed | Final result, clear version/links |
| Operation accepted | Operation ID and tracking link |
| Workflow running | Executing step, progress, partial outputs |
| Awaiting approval | Authorized person/group, deadline, and how to proceed |
| Provider provisioning | Safe resource reference, conditions, and observation timestamp |
| Controller not converged | Desired revision, observed revision, and reason |
| Operation `FAILED` | Failed step, retryability, remaining resources, and runbook |
| Resource Ready | Verification evidence, URL, dashboard, and next steps |

Never return a generic "Provision failed" when you can explain "Staging database was not created because team quota is exhausted; repository was created; you may request a quota increase or cancel per policy." Errors must be clear without leaking secrets or sensitive IAM topology.

## 12. Security, Policy, and Permission Boundaries Across the Three Models

Because an IDP provisions resources, human and workload permissions must be separated:

1. **Developer identity:** verified via identity provider, holds team/role, permitted to request specific actions.
2. **API/workflow/controller identity:** holds scoped technical permissions on providers and resource scopes to perform approved actions.
3. **Application runtime identity:** service has access to required data/secrets, not implicitly allowed to create cloud databases or modify quotas.

| Evaluation Point | Example Guardrail |
| --- | --- |
| Synchronous at API | Caller belongs to owner team, valid template/environment |
| On persisting operation | Sufficient quota, race-free reservation |
| Before sensitive async step | Production approval still valid, rights not revoked |
| Before each reconciler action | Resource owned by controller, desired spec complies with policy |
| On delete/cleanup | Retention, backups, and delete authorization verified |
| On returning outputs | Display only data/resource links caller is authorized to read |

A permission checked at button-click time is not guaranteed forever. Workflows waiting hours for approval may need to **recheck permissions/quotas/policies** before acting. Controllers also need clear ownership boundaries to avoid modifying another team's resources.

Audits should link requester, operation ID, approval/policy version, worker/controller identity, provider action, external resource ID, and outcome. Never store long-lived user tokens in queues or embed secrets in catalogs or operation logs.

## 13. Operations and Reliability Measurement by Model

Monitoring only portal HTTP `200`s can let a stuck queue sit undetected for hours. Looking only at `SUCCEEDED` operations can miss subsequent resource drift.

| Model | Metrics to Watch | Problem Reflected |
| --- | --- | --- |
| Synchronous | p50/p95/p99 latency, 4xx/5xx, timeouts, request concurrency | Slow API or inability to accept requests |
| Async | Queue age, backlog, job duration, success/failure, retry count, stuck operations | Golden paths failing to finish, worker/provider errors |
| Reconciliation | Time-to-converge, observed revision lag, drift age, reconcile errors, requeue rate | Desired state not being maintained |
| Developer experience | Submit-to-ready, time-to-first-deploy, support ticket count, abandoned actions | Is self-service making developers faster? |
| Lifecycle | Cleanup delay, orphan resources, stale quota reservations | Unnecessary costs and uncleaned state |

**Three separate SLOs** can be established:

- **API acceptance SLO:** time to accept/validate valid requests.
- **Provisioning SLO:** time from submission to committed resource Ready conditions.
- **Reconciliation SLO:** time to converge desired/observed state after changes or drift.

For example, "95% of staging preview requests Ready under 10 minutes" is only an **example of how to write an SLO**, not a default standard. Actual thresholds must be grounded in data, resource types, and experience commitments.

### Tracing from Developer to Provider

An operation should carry a **correlation ID**, linking workflow steps, resource logical IDs, external IDs, Git commits or IaC runs, conditions, and runbooks. Reconcilers additionally log desired/observed revisions, owners, and adjustment reasons.

This distinguishes whether:
- the API failed before persisting an operation;
- the operation was accepted but the queue stalled;
- workers hit cloud throttling;
- the controller has not converged due to a broken Deployment;
- or the application was Ready at creation time yet degraded later due to a runtime incident.

Each root cause has different owners and remediation steps.

## 14. Common Architectural Pitfalls

### 14.1. Running Multi-Minute Provisioning Inside an HTTP Handler

The handler creates a repo, calls IaC, waits for a database, then returns `200`. Clients time out, developers re-click create, and duplicates appear. **Fix:** durable operations, return `202`, checkpointed workers, and idempotent providers.

### 14.2. Pushing Every Short Query onto a Queue

Even looking up services or checking templates forces polling. System latency rises and UX becomes needlessly complex. **Fix:** keep bounded operations without background workflows synchronous.

### 14.3. Turning a Workflow into a Never-Ending Job

A "deploy" job stays `RUNNING` for weeks to keep watching replica counts. Deployment history becomes ambiguous. **Fix:** operations have terminal states; controllers maintain long-term desired state.

### 14.4. Relying Solely on Events in a Controller

A single dropped event leaves a resource unremediated. **Fix:** level-based reconciliation, resyncs, or equivalent recovery mechanisms.

### 14.5. Multiple Controllers Owning the Same Field

GitOps wants `replicas=3` while another script always writes `5`. Two systems fight, causing state oscillation. **Fix:** single source of truth, clear field ownership, and explicit change procedures.

### 14.6. Equating Accepted, Applied, and Ready

Cloud API returns a request ID or GitOps reports Synced, and the portal claims the app is usable while pods CrashLoop. **Fix:** completion contracts based on observed state and smoke tests where required.

### 14.7. Infinite Retries on Permanent Errors

Policy forbids deleting a database, yet the controller calls delete every few seconds. **Fix:** classify permanent vs. transient errors, apply backoff, and escalate alerts or await new decisions.

## 15. Design Exercise: Pull Request Preview Environments

**Context:** An IDP has a "Create preview environment" golden path comprising a Kubernetes namespace, trial database, deployment, DNS/TLS, and reachable URL. Each team may have at most three active preview environments; all environments expire automatically after 72 hours.

### Categorizing Operations

| Operation | Suggested Mechanism | Explanation |
| --- | --- | --- |
| Look up templates, repositories, and team permissions | Synchronous | Short read/validation |
| Reserve quota slot and persist operation | Synchronous transaction | Prevents two requests from claiming the same slot |
| Provision namespace/database/DNS | Async workflow | Multiple systems, waiting for asynchronous results |
| Wait for URL Ready and smoke test | Async workflow/observer | Completion contract of the creation action |
| Maintain desired image and replicas | Reconciliation | Runtime may drift |
| Auto-decommission upon TTL expiry | Scheduler/controller + async cleanup if complex | Independent of portal remaining open |
| Return progress in portal | Synchronous read API or stream | Returns latest authorized state |

### Student Requirements

1. Trace the flow **POST → 202 → operation store → workflow → controller → Ready → status API**.
2. Define keys for **operation ID, preview ID, logical resource ID, external ID, desired revision**.
3. Design **atomic quota reservation** when two developers submit requests simultaneously for the last slot.
4. Specify conditions **`NamespaceReady`, `DatabaseReady`, `DeploymentReady`, `TLSReady`, `SmokeTestPassed`** and per-step deadlines.
5. Explain how to avoid duplicating databases if a provider times out after receiving the create command.
6. Distinguish **TTL-expiration cleanup** from **creation-failure compensation**.
7. Decide how to handle a user manually changing replicas away from desired state.
8. Select metrics for API, workflows, reconciliation, and developer experience.

### Reference Solution Approach

The API authenticates caller and repository/PR origin, checks team ownership, reserves quota transactionally, and writes operation/outbox. Workflows execute steps using stable logical IDs and record checkpoints/external resource IDs. A desired spec stores owner, image, replicas, networking, and TTL; controllers apply and observe conditions. Workflows wait for the exact revision Ready then smoke-test the URL before reporting `SUCCEEDED`. Controllers continue reconciling throughout the preview lifecycle and handle expiration events. Cleanup workers hold scoped permissions, respect ownership/retention, and release quota only under verified rules. Measure submit-to-ready, success rate, convergence lag, cleanup delay, and cases requiring platform team intervention.

## 16. Pre-Implementation Decision Checklist

1. **Contract:** is the action considered done when accepted, created, applied, or ready?
2. **Duration:** can it finish reliably within request timeouts?
3. **Nature:** is this a bounded one-time change or an ongoing state-maintenance requirement?
4. **Dependencies:** how many providers, jobs, approvals, and timeouts sit outside a transaction?
5. **Resumability:** will closing a browser tab or restarting a worker lose work?
6. **Idempotency:** can the API, queue, and providers tolerate duplicate requests/messages?
7. **State:** are operation history, desired revisions, and observed conditions cleanly separated?
8. **Policy:** are permissions and quotas rechecked at sensitive steps?
9. **Concurrency:** how are two operations or controllers modifying the same resource handled?
10. **Cleanup:** do partial side effects and data-bearing resources have protection rules?
11. **Observability:** are there dashboards/APIs explaining failures, progress, and time-to-ready?
12. **SLOs:** are API latency, operation completion, and convergence measured separately?
13. **DevEx:** do developers know whether to wait, fix inputs, request approval, or whom to contact?

## 17. Conclusion

Within the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** architecture, the three processing mechanisms serve three distinct responsibilities:

- **Synchronous** returns immediate final results for short, bounded, and verifiable operations.
- **Asynchronous** orchestrates multi-step requests, persists durable state, recovers from failures, and concludes with an operation result.
- **Reconciliation** drives resources toward desired state when environments change, detects drift, and maintains long-lived configurations.

Many golden paths require all three: **synchronous API accepts and enforces policy → asynchronous workflow provisions and verifies → controller maintains resources after the operation finishes**. Sound design enables developers to self-serve while understanding what was accepted, what executed, when resources are ready, and how the platform will handle future changes.
