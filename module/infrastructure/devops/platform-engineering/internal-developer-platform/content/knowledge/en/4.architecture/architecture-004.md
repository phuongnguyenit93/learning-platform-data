# Flow from User Request to Created and Verified Resources

## 1. The Problem: What Does a "Create" Button Actually Trigger?

In an **Internal Developer Platform (IDP)**, developers commonly perform a simple action on a portal or CLI: select a template, fill in parameters, and click **Create Service**, **Provision Database**, or **Create Environment**. Behind that single action may lie dozens of API calls, multiple resource provisioning systems, and a verification chain that outlives a typical HTTP request.

A **golden path** delivers a reliable self-service experience only when users know:

- Has the request been **received** and made trackable?
- Is the request **permitted** under authorization, quotas, and guardrails?
- Which specific resources were **created or updated**?
- Are those resources **ready to use**, or did the target system merely accept the creation command?
- If an error occurs midway, how can it be **safely retried**, resumed, or cleaned up?
- What **data proves success**, and how is it presented to the developer?

Within the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, the **Architecture** chapter focuses on turning a user request into a **durable operation**, then sequentially authorizing, orchestrating, provisioning, verifying, and publishing outcomes. **Service catalog, templates, self-service API, policies, workflows, providers, and observability** all participate in that single journey.

> **Core principle:** An API returning success upon *receiving a request* does not mean resources have been created; a resource existing does not mean the workload is ready; a ready workload does not guarantee business transactions work properly. The IDP must define success levels matching what each action promises.

## 2. End-to-End Scenario and Completion Contract

Suppose a developer on the **logistics** team needs to create **shipping-api** in the **staging** environment. The **http-api** golden path provides an application skeleton, pipeline, Kubernetes namespace, small PostgreSQL database, and a service catalog link.

User selections:

| User Parameter | Example Value | Why Needed |
| --- | --- | --- |
| Service name | `shipping-api` | Stable logical identifier, repository and config naming |
| Owner team | `logistics` | Authorization, cost attribution, and operational contact |
| Golden path | `http-api`, version `2.3.0` | Ensures a reproducible workflow |
| Runtime | `Java` | Selects appropriate skeleton, container, and pipeline |
| Environment | `staging` | Applies environment-specific policies and resources |
| Database profile | `postgres-small` | Uses standardized config instead of low-level infrastructure details |
| Deployment region | Policy-approved region | Constrains data residency and latency if required |

The user **does not need** to supply kubeconfig, cloud admin credentials, internal IAM role names, or database passwords. The platform determines those values from templates, policies, and provider configurations.

### 2.1. Outcomes Committed by the Golden Path

Before building the workflow, the platform team must write a clear **completion contract**—the set of conditions proving the action is finished:

1. The **shipping-api** repository is created from the exact template version with an accessible link.
2. The service is attached to the right owner and environment in the catalog.
3. Namespace, workload config, runtime identity, and resource limits are valid.
4. PostgreSQL is provisioned in staging scope with a reference to an appropriate secret.
5. The workload reaches the defined **readiness condition**; essential dependencies report ready.
6. Appropriate application-level checks (such as an HTTP health endpoint or smoke test) pass the golden path's criteria.
7. The operation provides links and next-step guidance for the developer to deploy or observe the service.

In another organization, a "Create service skeleton" action might only commit to creating a repository and CI config without provisioning runtime infrastructure. Conversely, a "Create ready staging environment" action must wait for the resources it claims are ready. **Action names and completion conditions must align**, avoiding premature success reporting.

### 2.2. Do Not Confuse "Resource Created" with "Resource Verified"

| Level | Example Signal | What Can Be Concluded? |
| --- | --- | --- |
| Request accepted | API records operation and returns tracking ID | Platform accepted the task for further processing |
| Create command sent | Provider returns request ID or job ID | Target system started processing |
| Resource exists | Resource ID, namespace/DB/repo queryable | Object has been created or identified |
| Config applied | Desired revision acknowledged by target system | System received the required configuration |
| Resource Ready | `Available`/`Ready` condition or DB `available` | Resource meets technical readiness criteria |
| Usage path verified | Smoke test passes through proper endpoint/credentials | One usage path has been verified |
| Long-term operational health | Runtime SLO, error rate, data correctness | Ongoing service quality under continuous monitoring |

A completed provisioning operation cannot replace long-term monitoring. The IDP must distinguish **operation history** from **current resource health**.

## 3. End-to-End Architectural Picture

~~~mermaid
flowchart TD
    Actor["Developer: Portal / CLI"] --> UX["Form from template / service catalog"]
    UX --> API["Self-service API: AuthN, AuthZ, validation"]
    API --> Policy["Policy + quota + approval"]
    Policy -->|"Deny"| Deny["Clear denial reason, no provisioning"]
    Policy -->|"Permit"| Persist["Operation store + desired spec + outbox"]
    Persist --> Ack["202 Accepted + operationId"]
    Persist --> Queue["Durable queue / workflow trigger"]
    Queue --> WF["Orchestrator: plan, checkpoints, retries"]
    WF --> Adapter["Resource provider adapters"]
    Adapter --> Git["Git / templates / CI-CD"]
    Adapter --> Cloud["Cloud / database / network"]
    Adapter --> K8s["Kubernetes / GitOps"]
    Git --> Verify["Observer: existence / configuration / readiness"]
    Cloud --> Verify
    K8s --> Verify
    Verify -->|"Not met / transient error"| WF
    Verify -->|"Met"| Publish["Register metadata, outcomes, audit"]
    Publish --> Success["Operation SUCCEEDED + resource links"]
    WF -->|"Unrecoverable error"| Failure["FAILED / NEEDS_ATTENTION + partial outputs"]
    Ack -. "Query progress" .-> Actor
    Success -. "Report outcome" .-> Actor
    Failure -. "Actionable error" .-> Actor
~~~

In the diagram:

- **Request path** captures developer intent through portal/CLI and API.
- **Control path** persists operations, evaluates policies, and orchestrates provisioning adapters.
- **Target systems** hold real resources: Git, Kubernetes, cloud, databases, secret managers, and pipelines.
- **Feedback path** returns observed state to operations, the catalog, and the UI.

Boundaries are **logical**; each box does not have to be a separate service. A small backend can organize clear modules using a durable database and queue. As scale grows, workflow workers and provider adapters can be separated to isolate permissions, load, and failure blast radius.

## 4. Phase 0: Preparing the Golden Path Before User Submission

A reliable flow starts with designing the **template and provisioning contract**, even before a developer clicks a button.

A golden path should include:

- **Template ID and version**: pin the version so in-flight operations do not mutate if the template is later updated.
- **Input schema**: required fields, data types, defaults, naming patterns, length limits, environment options, and resource profiles.
- **Workflow definition**: step ordering, dependencies, parallelizable steps, approval gates, timeouts, and retries.
- **Policy requirements**: who may request, valid environments, quotas, cost center, security, and data protection levels.
- **Provider mappings**: how logical resource specs map to IaC modules, GitOps manifests, Kubernetes APIs, or cloud APIs.
- **Completion conditions**: what evidence suffices to report success; which errors are tolerable; which conditions must be verified.
- **Cleanup/lifecycle**: whether temporary resources have a TTL, whether data requires retention, and behavior on partial operation failure.
- **Outputs**: service ID, repository, URL, namespace, dashboard, runbook, resource references, and permission-scoped visibility.

Illustrative golden path descriptor, **not a schema for a specific product**:

~~~yaml
id: http-api
version: 2.3.0
displayName: Create HTTP API with staging resources
inputs:
  serviceName:
    type: string
    pattern: "^[a-z][a-z0-9-]{2,39}$"
  ownerTeam:
    type: string
    source: verified-team-directory
  environment:
    type: enum
    values: [development, staging]
  databaseProfile:
    type: enum
    values: [none, postgres-small]
policy:
  requireOwner: true
  requireApprovedRegion: true
  enforceTeamQuota: true
steps:
  - validate-and-reserve
  - create-repository
  - prepare-runtime-identity
  - ensure-namespace
  - provision-database
  - submit-gitops-config
  - await-runtime-ready
  - verify-smoke-test
  - publish-catalog
completion:
  requireConditions: [RepositoryCreated, DatabaseReady, WorkloadReady, SmokeTestPassed]
~~~

In practice, dependencies can form a DAG: preparing the repository and namespace can run in parallel, whereas application checks must wait for both the deployment and database. What matters is **which step produces which piece of evidence**, so failures can resume safely.

## 5. Phase 1: Capturing Intent and Validating Inputs

### 5.1. Portal or CLI Presents an Understandable Interface

The portal pulls options from templates and the service catalog. Rather than asking users to type cluster names, networks, or provider credentials, the form exposes only decisions meaningful to development teams.

Recommended UX aids:

- Describe resources to be created, dependencies, and estimated cost impact if reliable data exists.
- Display quota rules, permitted environment types, and how to request approval.
- Suggest non-conflicting names, selected owner team, and template version.
- Warn on invalid names or parameters prior to submission.
- Clearly indicate this is an **asynchronous operation**; the user will be directed to a tracking page.

**Frontend validation only improves UX.** CLIs or other clients can call the API directly, so the API must re-validate all data and policies.

### 5.2. API Turns Input into a Structured Request

Illustrative request example:

~~~http
POST /v1/services HTTP/1.1
Authorization: Bearer <developer-access-token>
Idempotency-Key: logistics-shipping-api-staging-v1
Content-Type: application/json

{
  "serviceName": "shipping-api",
  "ownerTeam": "logistics",
  "template": {
    "id": "http-api",
    "version": "2.3.0"
  },
  "runtime": "java",
  "environment": "staging",
  "databaseProfile": "postgres-small"
}
~~~

The self-service API should handle at minimum:

1. Validate access token: issuer, audience, signature, expiration, and relevant claims.
2. Construct a **verified caller context**: subject ID, team membership, and scopes from a trusted source.
3. Validate input schema, template ID/version, naming rules, and cross-field constraints.
4. Query the service catalog or naming namespace to detect name collisions, non-existent owners, or already-owned objects.
5. Evaluate permissions and policy by **subject + action + resource + environment + context**.
6. Check quotas, required approvals, and cost risks before accepting the action.
7. Check or record the **idempotency key** so retried requests do not create two equivalent operations.

Never trust the **`ownerTeam`** field merely because it appears in JSON. The API must verify that the team exists and the user is authorized to request resources in that team's scope. On insufficient permissions, return an error with a reason code and remediation path; never provision a resource "to test" and check permissions afterward.

### 5.3. Policy Can Return Three Outcomes

| Outcome | When Used | What the API or Workflow Should Do |
| --- | --- | --- |
| `PERMIT` | Action is within allowed bounds | Proceed to create operation/provision |
| `DENY` | Permission violation, unfulfillable quota, forbidden parameter | Reject with an actionable reason |
| `REQUIRE_APPROVAL` | Action is valid but requires sign-off from an authorized person | Create operation awaiting approval, record actor and deadline |

If an action requires approval, the operation can be accepted and transition to **`WAITING_APPROVAL`** before provider execution. Once approved, conditions that may have changed—such as ownership, quota, or environment policies—must be **re-checked**.

## 6. Phase 2: Persisting the Operation Durably and Returning Early

Provisioning resources is often slow and has unpredictable completion times. Therefore, **do not keep an HTTP POST open waiting for dozens of steps**. The API must persist the request durably and return a tracking ID.

A reasonable response:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-8f21
Content-Type: application/json

{
  "operationId": "op-8f21",
  "status": "PENDING",
  "targetService": "logistics/shipping-api",
  "statusUrl": "/v1/operations/op-8f21"
}
~~~

**`202 Accepted`** signifies the request has been accepted into the processing system, not that resources have been created. The API may return synchronous errors immediately for invalid payloads or denied permissions before creating an operation; exact rules must be published in the API contract.

### 6.1. Data That Should Be Persisted

~~~json
{
  "operationId": "op-8f21",
  "requesterSubjectId": "user-412",
  "verifiedTeam": "logistics",
  "action": "service.create",
  "target": "logistics/shipping-api",
  "environment": "staging",
  "templateId": "http-api",
  "templateVersion": "2.3.0",
  "requestHash": "sha256:illustrative-request-digest",
  "idempotencyScope": "user-412/service.create",
  "idempotencyKey": "logistics-shipping-api-staging-v1",
  "status": "PENDING",
  "desiredRevision": "revision-1",
  "correlationId": "corr-8f21"
}
~~~

The example illustrates a **data model**; the digest value is illustrative only. Never persist access tokens, connection strings, or database passwords in the operation. Store only references needed for workers to retrieve credentials from identity/secret managers.

| Data Group | Why Needed |
| --- | --- |
| Actor, team, action, target | Verify and explain request ownership |
| Template ID/version, request hash | Reproduce the golden path behavior at submission time |
| Operation ID and correlation ID | Trace across API, workflow, queue, and providers |
| Idempotency scope/key | Protect against repeated clicks or client retries |
| Desired revision | Identify the target configuration being applied |
| Workflow status/step/checkpoint | Recover when workers restart |
| Resource bindings | Map logical IDs to actual resource IDs once created |
| Policy/approval record | Know which decision permitted or blocked the action |

### 6.2. The "Saved to DB but Not Sent to Queue" Problem

If the API commits an operation and crashes before pushing the job, the user holds an operation ID with no worker executing it. A reliable approach is the **transactional outbox**:

1. In the same transaction as the operation, write an event to an outbox table.
2. A dispatcher publishes events from the outbox to a durable queue.
3. Mark the event as dispatched only upon sufficient confirmation.
4. Workers consume the message, check state, and execute using the stable operation ID.

An outbox reduces the risk of **lost work** at the database/queue boundary. However, messages can still arrive repeatedly; never claim "exactly-once effect" solely because an outbox exists. Workers and provider adapters must be **idempotent**.

### 6.3. Reserving Quota to Prevent Race Conditions

Suppose `logistics` is limited to three small databases and currently uses two. Two users submitting requests simultaneously could both read one slot remaining. Simply "reading quota then permitting" leads to exceeding limits.

Solutions include **atomic reservations** per team/profile/environment, transactional counters, scoped locks, or provider-level enforcement. Reservations need an owning operation, expiration/lease, and release/reconciliation rules on failure or cancellation. Critical quota policies must not rely solely on a potentially lagging catalog copy.

## 7. Phase 3: Planning the Workflow and Provisioning Order

The workflow engine receives an authorized operation and builds an execution plan with checkpoints. Each step should have:

- Stable ID and dependency preconditions.
- Inputs, outputs, and logical resource ID.
- Idempotency semantics.
- Timeout, retry policy, and error classification.
- Responsible person/team when unrecoverable.
- Verifiable success criteria.
- Compensation or cleanup rules where appropriate.

### 7.1. Illustrative DAG

~~~mermaid
flowchart TD
    Start["PENDING -> RUNNING"] --> Validate["Recheck policy + quota reservation"]
    Validate --> Repo["Create repository from pinned template"]
    Validate --> Identity["Prepare workload identity"]
    Validate --> Namespace["Ensure Kubernetes namespace + quota"]
    Repo --> Config["Render deployment/CI/GitOps config"]
    Identity --> Database["Provision PostgreSQL profile"]
    Namespace --> Database
    Database --> GitOps["Submit GitOps deployment change"]
    Config --> GitOps
    GitOps --> Wait["Observe reconciliation & readiness"]
    Wait --> Smoke["Smoke test application"]
    Smoke --> Publish["Publish catalog metadata + outputs"]
    Publish --> Done["SUCCEEDED"]
~~~

Parallel branches should only be designed for steps that **do not depend on each other's outputs** and can tolerate concurrent retries. Conceptually, Repo/Identity/Namespace can be parallel preparation steps. The database requires proper resource scope and networking; deployment requires repository/config and database references. In real systems, the dependency flow must match the chosen providers.

### 7.2. Evidence-Driven Step Ordering

| Step | Action | Minimum Evidence to Persist | Failures to Consider |
| --- | --- | --- | --- |
| Check preconditions | Policy, owner, version, quota/reservation | Decision/version and reservation ID | Permission changes, quota races, expired approvals |
| Create repository | Render template, create repo | Repository stable ID, URL, commit/branch | Repo already exists after timeout |
| Prepare identity | Create role/workload binding | Identity reference, scope, and policy version | Overly broad permissions, credential issues |
| Ensure namespace | Create namespace, quota/RBAC | Cluster ID, namespace UID, applied revision | Name collision, namespace owned by another team |
| Provision database | Send provider request and wait for resource | Database external ID, provider operation ID | Async response, cloud quota, network error |
| Submit GitOps config | Commit/PR/merge config per process | Commit SHA, PR ID, sync revision | PR awaiting review, merge conflicts |
| Observe readiness | Check actual conditions | Observed revision, Ready/Available conditions | CrashLoop, image pull, network, DB not Ready |
| Smoke test | Call health/test via appropriate path | Status, latency, response, and test trace | App Ready while dependency fails |
| Publish catalog | Register service/resource links | Service ID, metadata revision, links | Catalog sync lag |
| Finalize | Transition operation to terminal state | Outcome, outputs, audit, `completedAt` | Unrecorded partial completion |

This table pairs **execution commands** with **verification evidence** so developers see real progress rather than just a "creating..." spinner.

## 8. Phase 4: Calling Providers and Provisioning Real Resources

The platform should use **resource adapters** behind stable logical contracts. The workflow says "ensure a small database profile for `shipping-api` staging"; the adapter maps that to cloud APIs, Terraform/OpenTofu, operators, or the appropriate database management system.

A pseudo-code interface:

~~~ts
type ResourceSpec = {
  logicalId: string;
  ownerTeam: string;
  environment: string;
  profile: string;
  desiredRevision: string;
};

type ResourceHandle = {
  provider: string;
  externalId: string;
  phase: "CREATING" | "READY" | "FAILED";
};

interface Provisioner {
  ensure(
    spec: ResourceSpec,
    operationId: string
  ): Promise<ResourceHandle>;

  observe(
    handle: ResourceHandle
  ): Promise<{
    phase: "CREATING" | "READY" | "FAILED";
    observedRevision?: string;
    reason?: string;
  }>;
}
~~~

This is an **illustrative contract**, not a specific SDK API. The key is keeping **`logicalId`** provider-independent while capturing **`externalId`** from the provider to track and prevent duplicate provisioning.

### 8.1. Two Ways to Apply Resources

**Direct interaction via management APIs**

The workflow or adapter calls Kubernetes/cloud/database APIs. Suitable for smaller actions with clear APIs, though credentials, rate limits, timeouts, retries, eventual consistency, and drift must be managed.

**Declarative/IaC/GitOps**

The workflow creates configurations or pull requests, and Terraform/OpenTofu or a GitOps controller applies the desired state. This provides change history and reconciliation, but requires defining **when a merged PR counts as "applied"**, who owns state, and what marks a resource ready.

| Decision | Direct API Calls | GitOps/IaC |
| --- | --- | --- |
| Change trail | API audit, operation logs | Commits/PRs, plan/apply logs, state |
| Desired state control | Adapter and state store must be well organized | Git/IaC config typically holds desired state |
| Waiting for completion | Poll/listen per provider | Wait for pipeline, sync, reconcile, and readiness |
| Drift handling | Depends on provider observation mechanisms | Can use plan/sync, but requires clear ownership |
| Characteristic risks | Broad credentials, API rate limits, duplicate retries | State locks, PR conflicts, misconfig, slow sync |

Approaches can be **combined**: create repositories via Git API, infrastructure configs via IaC, applications via GitOps, and run smoke tests via workflows. There is no single universal choice for every organization.

### 8.2. Resource Bindings Bridge Intent and Resources

Logical example:

~~~yaml
logicalId: logistics/shipping-api/staging/database
operationId: op-8f21
provider: managed-postgres
externalId: db-staging-2731
ownerTeam: logistics
environment: staging
desiredRevision: revision-1
lastKnownPhase: CREATING
lastObservedAt: "2026-12-01T09:40:00Z"
~~~

This information is far more valuable than storing just a database name. If the network times out after a create request, the workflow queries by external ID or searches by logical ID/tags before issuing another command. On cancellation, cleanup accurately identifies resources belonging to that operation; for inventory, the catalog displays resources and reachable owners.

**Never automatically assume every resource sharing a name is owned by the operation.** Ownership, tags, accounts, environments, and protective rules must be verified to avoid overwriting or deleting another team's resources.

## 9. Phase 5: Verifying from Provider Acknowledgment to Readiness

This phase separates a "script-running" system from a **reliable provisioning platform**. Providers frequently operate asynchronously: a cloud returns an ID immediately while the database is still creating; Kubernetes accepts a Deployment while pods are pulling images; GitOps reports Synced while the application fails readiness checks.

### 9.1. Verification Contract by Resource Type

| Resource Type | Created / Accepted | Considered Ready When | Additional Checks as Required |
| --- | --- | --- | --- |
| Git repository | Repository ID, ownership, initial commit | Repo is queryable and template content exists | Branch protection, pipeline config |
| Kubernetes namespace | API confirms object | Required quotas/RBAC/labels applied and readable | No overly broad default permissions |
| Deployment | Manifest accepted or GitOps Synced | Observed generation matches desired, replicas available/ready per threshold | Check rollout and dependency conditions |
| Managed database | Provider accepts create request and issues external ID | Provider reports `available`, valid endpoint/access policy | Scoped connectivity check and migrations if needed |
| DNS / ingress | Record/route declared | Endpoint resolves and routes correctly per criteria | TLS, certificate, probe via entrypoint |
| Secret reference | Secret/binding ID established | Workload can retrieve secret via valid mechanism | Avoid reading/logging secret values to "verify" |
| CI/CD pipeline | Pipeline config created | First pipeline run meets criteria or resource configured properly | Tests, scans, and artifact provenance |

A **`CREATE` command returning HTTP 200/201** does not substitute for *Ready* signals on the target system. Similarly, a **GitOps `Synced`** status does not automatically guarantee the application passes smoke tests; depending on the tool, health and sync are distinct signals.

### 9.2. Structured Verification Conditions

For traceability, persist structured status rather than just a string `"done"`:

~~~json
{
  "operationId": "op-8f21",
  "status": "WAITING_EXTERNAL",
  "target": "logistics/shipping-api",
  "conditions": [
    {
      "type": "RepositoryCreated",
      "status": "True",
      "evidence": "repo-842"
    },
    {
      "type": "DatabaseReady",
      "status": "True",
      "evidence": "db-staging-2731"
    },
    {
      "type": "WorkloadReady",
      "status": "False",
      "reason": "AvailableReplicasBelowExpected",
      "observedRevision": "revision-1"
    },
    {
      "type": "SmokeTestPassed",
      "status": "Unknown",
      "reason": "WaitingForWorkloadReady"
    }
  ]
}
~~~

An operation that has not satisfied required conditions **must not transition to `SUCCEEDED`**. The interface can display completed portions alongside reasons for waiting.

### 9.3. Distinguishing Desired State and Observed State

- **Desired state:** template/version/policy specifies what image, replicas, database, and network profile the service should have.
- **Operation state:** which step the request is on and what retries/approvals are pending.
- **Observed state:** what cloud/Kubernetes/GitOps currently confirms about actual resources.
- **Service health:** whether the application is healthy or degraded *after* the action ends.

For instance, an environment creation operation may have **SUCCEEDED** at 10:00, yet the service suffers a runtime outage at 11:00. Never rewrite historical operation status to `FAILED` due to subsequent incidents; current health must be displayed separately through observability.

### 9.4. Verify Behavior, Not Just Metadata

A new environment might have Ready pods with a misconfigured database string, or an endpoint with valid TLS routing to the wrong service. For golden paths requiring usable runtimes, perform:

1. Check workload **rollout/readiness**.
2. Check critical dependencies are **available** per provider.
3. Run a minimal **smoke test** through the entrypoint along the expected access path.
4. Confirm response, status code, safe business conditions, and execution timestamp.
5. Persist structured evidence on the operation; never write secrets or sensitive data into logs.

**Never run destructive smoke tests or use production privileges** unless explicitly defined and controlled. For a new database, verify connectivity and a harmless query via a dedicated principal; never read customer data to prove provisioning.

## 10. Phase 6: Finalizing the Operation and Publishing Results to Developers

Once required conditions are met, the orchestrator must **commit completion status** consistently and queryably. Outputs may include:

~~~json
{
  "operationId": "op-8f21",
  "status": "SUCCEEDED",
  "target": "logistics/shipping-api",
  "result": {
    "serviceCatalogRef": "logistics/shipping-api",
    "repositoryUrl": "https://git.example.internal/logistics/shipping-api",
    "environment": "staging",
    "namespace": "logistics-staging",
    "applicationUrl": "https://shipping-api.staging.example.internal",
    "databaseRef": "logistics/shipping-api/staging/database",
    "documentationUrl": "https://docs.example.internal/logistics/shipping-api"
  },
  "verifiedConditions": [
    "RepositoryCreated",
    "DatabaseReady",
    "WorkloadReady",
    "SmokeTestPassed"
  ]
}
~~~

URLs and resource references are **examples only**. Outputs must be permission-filtered and free of credentials.

The service catalog may be updated asynchronously via events or a dedicated API. If catalog synchronization lags, workflows must explicitly define whether that is a **required condition** for operation success or an independently retriable post-processing step. Never create an extra repository or database just because the catalog has not finished indexing yet.

The Portal/CLI should display:

- Results and verified conditions.
- Links to repository, pipeline, runtime, documentation, runbooks, and dashboards.
- Next steps: configure code, open a pull request, try deploying, or request another environment.
- Owner, resource scope, and cost/TTL where applicable.
- Operation ID so support can trace back after the user closes the browser.

"Success" is only helpful when developers **can immediately get to work** without asking the platform team where their resources live.

## 11. State Model and Asynchronous Updates

### 11.1. Reference Operation States

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> RUNNING
    RUNNING --> WAITING_APPROVAL
    WAITING_APPROVAL --> RUNNING: Approved
    WAITING_APPROVAL --> FAILED: Denied or expired
    RUNNING --> WAITING_EXTERNAL
    WAITING_EXTERNAL --> RUNNING: Event or retry
    RUNNING --> SUCCEEDED: All required checks pass
    RUNNING --> FAILED: Terminal error
    RUNNING --> NEEDS_ATTENTION: Manual intervention
    PENDING --> CANCELLED
    RUNNING --> CANCELLED: Safe cancellation
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
    NEEDS_ATTENTION --> [*]
~~~

State names depend on design. **`NEEDS_ATTENTION`** may be intermediate or terminal; some workflows disallow `CANCELLED` once provisioning steps have hard-to-reverse side effects. Never assume "cancel operation" immediately deletes all created resources.

### 11.2. Status Query API

~~~http
GET /v1/operations/op-8f21 HTTP/1.1
Authorization: Bearer <developer-access-token>
~~~

~~~json
{
  "operationId": "op-8f21",
  "status": "WAITING_EXTERNAL",
  "progress": {
    "completedSteps": 6,
    "totalSteps": 9,
    "currentStep": "await-workload-ready"
  },
  "lastUpdatedAt": "2026-12-01T09:45:00Z",
  "message": "Waiting for workload to reach desired ready replica count.",
  "resources": [
    {
      "logicalId": "logistics/shipping-api/staging/database",
      "phase": "READY"
    }
  ]
}
~~~

**Timestamps and IDs are illustrative only.** Clients may use bounded polling, SSE/WebSockets, or authenticated callbacks if supported. Any method requires authentication and read authorization on operations: someone outside a team must not automatically view secret references or internal operations of another team.

### 11.3. Failure Experiences Must Be Actionable

Unhelpful message: "Provision failed."

More helpful message: "Could not create staging PostgreSQL because the logistics team's database quota is full. Repository was created; database was not created. View operation op-8f21 to request quota or cancel per policy."

A good error includes a **stable reason code**, failed step, partial resource state, retryability, and runbook links. Sensitive implementation details such as credentials, secret contents, or detailed IAM structures must not appear in user-facing errors.

## 12. Safeguards for Errors, Timeouts, and Duplicate Submissions

### 12.1. Classify Errors Properly Before Retrying

| Error Type | Example | Handling |
| --- | --- | --- |
| Validation/policy | Invalid name, unauthorized caller, forbidden profile | Stop before provisioning; return clear message |
| Quota/approval | Out of quota, awaiting approval | Wait or deny per policy; do not retry blindly |
| Transient | Cloud API returns 429/503, brief network glitch | Bounded retry, exponential backoff + jitter |
| Unknown state | Client timed out after create request | Look up by stable ID/external ID before resending |
| Conflict | Repo name already exists under another owner | Stop and escalate; do not hijack/overwrite |
| Provider permanent error | Region does not support profile, invalid provider permissions | `FAILED` or `NEEDS_ATTENTION` with cause |
| Readiness timeout | Pod crash loop, database not ready within deadline | Record condition, evidence, and created resources |
| Metadata sync lag | Catalog does not yet show ready resource | Retry sync separately, avoid recreating resources |
| Partial failure | Repo exists, namespace exists, database failed | Save resource bindings; selective compensation |

**Principle:** retrying an action is only safe when you know the effect of the previous attempt. If a create request was accepted by a provider without returning a response, blindly sending a new command without checking state can create duplicate resources and increase costs.

### 12.2. Three Layers of Idempotency

1. **API request:** the same idempotency key within a defined scope and with the same payload must return the same logical result; the same key with a different payload must be rejected.
2. **Workflow step:** a queue may deliver a message more than once or a worker may restart; step IDs and checkpoints identify already-completed work.
3. **Provider ensure:** rely on logical IDs, external IDs, tags, and observed state to "ensure exists with right config" rather than always "create new."

Do not rely solely on an API-level idempotency key; downstream commands can still repeat because queues typically provide *at-least-once* delivery semantics.

### 12.3. Compensation Is Not Absolute Rollback

Suppose the repository is created, namespace is created, and database is provisioned, but GitOps deployment fails. Some steps can be compensated by removing an unused trial namespace; however, databases holding data, distributed secrets, emitted events, or external systems that sent emails cannot always be undone like a single-database transaction.

Define rules per step:

- Can it be cleaned up immediately when **safe**?
- Has another owner already started using the resource?
- Are there retention/data-loss policies?
- Who gets alerted if cleanup fails?
- Must the resource be kept for investigation or recovery?
- When is the quota reservation released, and based on what evidence?

A **`FAILED`** operation may still leave **existing resources behind**. The API and portal must state this clearly; never claim "fully rolled back" without verification.

### 12.4. Crash Recovery

Workflows should persist checkpoints as steps finish and save external IDs immediately upon receipt. When a new worker resumes, it:

1. Reads operation state and holds an appropriate lock/lease.
2. Checks how far the last step progressed.
3. Observes resources via logical ID/external ID.
4. Compares desired with observed state.
5. Continues missing steps or marks as needing attention.

If two workers pick up the same operation, concurrency controls (leases, optimistic locking, compare-and-swap, or equivalent) are needed to prevent overlapping mutations. **Never wipe checkpoints and restart from the beginning** just because a worker restarted.

## 13. Security and Policy Throughout the Entire Flow

A secure self-service flow requires **defense in depth**:

| Point in Flow | Control |
| --- | --- |
| Portal/CLI | Suggest valid profiles, avoid requesting unnecessary secrets |
| Self-service API | AuthN, AuthZ, schema validation, rate limiting, tenant isolation |
| Policy preflight | Team ownership, quotas, environment, budget, approved templates |
| Workflow | Check approvals, recheck policies before sensitive steps, durable audit |
| Provider adapter | Least-privilege workload identity, scoped by environment/cluster/account |
| Target cloud/Kubernetes | IAM/RBAC, network isolation, quotas, and admission policies |
| Verification | Observe with least privilege, never print secrets to logs |
| Catalog/outputs | Publish metadata/links only per permissions, mark data freshness |
| Cleanup | Verify owner, retention, resource ID, controlled deletion rules |

### 13.1. Distinguishing Three Identity Types

- **Developer identity:** the requester of the operation, carrying team, role, and service permissions.
- **Workflow/adapter identity:** a workload service account delegated to execute specific steps on target infrastructure; never hold long-lived user tokens in queues.
- **Application runtime identity:** the created application uses its own identity to connect to databases, queues, or secret managers within required scope.

The platform holding permission to provision a database does not mean applications receive cloud admin rights; a developer permitted to create staging does not mean they may read production database data. Separating these principals keeps the portal from becoming an admin-privilege distributor.

### 13.2. Audits Must Link "Who Requested" with "What the Provider Did"

Record key events with:

- **actor**, team, action, target, and environment;
- **`operationId`**, `correlationId`, `stepId`, and timestamp;
- template/policy version, approval decision, and approver identity;
- provider action, external resource reference, outcome, and categorized error;
- desired/observed revision upon verification;
- cleanup state if the operation was cancelled or failed.

Audits are protected against tampering and have appropriate retention. Never copy access tokens, passwords, kubeconfigs, private keys, or customer data into audits.

## 14. Technical Observability and Measuring Developer Experience

The IDP itself is a product needing SLOs. An API that always returns `202` while workers stall for hours is **not** good self-service.

| Goal | Metric/Signal | Explanation |
| --- | --- | --- |
| Stable API responses | Accepted/rejected requests, p95 latency, 5xx | Separate system errors from valid policy rejections |
| Operation completion | Success rate by action/template/environment | Identify unreliable golden paths |
| Self-service lead time | Submit-to-ready latency percentiles | Measure outcomes developers actually receive |
| Healthy queues | Queue depth, oldest message age, dead-letter | Detect stuck jobs before workers pick them up |
| Healthy workflows | Step duration, retry count, stuck operations | Find steps causing frequent delays/errors |
| Healthy providers | API latency, throttling, quota errors, drift | Pinpoint errors in cloud, GitOps, CI, or databases |
| Reliable verification | Time-to-ready, readiness timeouts, smoke-test failures | Catch "created but unusable" cases |
| Useful metadata | Catalog registration lag, missing owners/links | Reduce time spent hunting for created resources |
| User experience | Ticket rate, abandoned requests, CSAT | Know if self-service truly reduces manual work |
| Cost and lifecycle | Orphan resources, cleanup lag, quota reservations | Avoid leftover resources from partial failures |

A sample experimental target could be **95% of valid staging environment creation requests reach Ready within 12 minutes** when providers operate normally. This is merely an example of SLO structure; real thresholds must be chosen from measured data, profile complexity, and platform team commitments.

### 14.1. Tracing a Request Across Multiple Components

From an operation page, it should be possible to navigate to:

- Request and policy decision.
- Workflow graph, step statuses, retries, and timestamps.
- Queue/job identifier.
- Repo/PR/commit or Terraform plan/apply run.
- Kubernetes/cloud/database external IDs.
- Final conditions/observed state.
- Application dashboards, logs, and runbooks.

Links use **correlation IDs** and **resource bindings**, without forcing every business request of the application to call the IDP to look up metadata.

## 15. A Sample Trace: From 202 to Ready

Below are **illustrative** milestones, not SLA figures or default deployment times:

| Relative Milestone | Event | Operation Status | Evidence |
| --- | --- | --- | --- |
| T+0s | Developer submits POST | - | Request ID, caller context |
| T+0.2s | API authenticates, policy permits, persists operation | `PENDING` | Operation ID, policy/version, outbox event |
| T+2s | Worker picks up job | `RUNNING` | Workflow ID, step checkpoint |
| T+12s | Repository created | `RUNNING` | Repo ID, commit SHA |
| T+25s | Namespace/identity applied | `RUNNING` | UID, policy binding |
| T+30s | Database create accepted | `WAITING_EXTERNAL` | Provider request ID |
| T+2m | Database reports available | `RUNNING` | DB external ID, Ready condition |
| T+2.5m | GitOps config reconciled | `WAITING_EXTERNAL` | Desired/observed revision |
| T+3m | Deployment reaches readiness, smoke test passes | `RUNNING` | Workload condition, test result |
| T+3.1m | Service appears in catalog, operation completes | `SUCCEEDED` | Service link, audit event, completion conditions |

Suppose at **T+30s** the provider fails to respond due to a timeout. The workflow should switch to observing whether the database was already created; do not immediately send a brand-new database creation request. If the state remains indeterminable after a defined deadline, the operation should report **`NEEDS_ATTENTION`** or an equivalent status, preserving references and remediation guidance.

### Detailed Sequence Diagram

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant Portal
    participant API as Self-service API
    participant Policy as Identity / Policy
    participant Store as Operation Store
    participant Q as Queue
    participant WF as Workflow
    participant P as Provider Adapter
    participant Target as Cloud / Kubernetes / Git
    participant O as Observer
    participant Catalog

    Dev->>Portal: Select shipping-api staging template
    Portal->>API: POST /v1/services + Idempotency-Key
    API->>Policy: Verify principal + evaluate rules
    Policy-->>API: Permit + constraints
    API->>Store: Persist desired state, operation and outbox
    API-->>Portal: 202 Accepted + operationId
    Store-->>Q: Durable work event
    Q->>WF: Deliver operation
    WF->>Store: Claim operation + RUNNING
    WF->>Policy: Recheck at sensitive step
    Policy-->>WF: Permit
    WF->>P: Ensure resource by logical ID
    P->>Target: Submit create/update
    Target-->>P: External resource ID or job ID
    P-->>WF: Handle + phase PENDING
    WF->>Store: Save checkpoint + resource binding
    loop Bounded, with backoff or events
        WF->>O: Observe resource readiness
        O->>Target: Read observed conditions
        Target-->>O: Pending / Ready / Failed
        O-->>WF: Structured condition + timestamp
    end
    WF->>P: Verify smoke test / required conditions
    P-->>WF: Verification result
    WF->>Catalog: Publish metadata and resource links
    WF->>Store: SUCCEEDED + outputs + audit
    Dev->>API: GET /v1/operations/{id}
    API->>Store: Read progress and outcome
    Store-->>API: Operation + conditions
    API-->>Dev: Permission-scoped status and links
~~~

For complex actions, the diagram cannot depict every approval, parallel branch, and compensation path. Yet it captures the core principle: **requests are persisted durably first, resources are provisioned via workflows, actual state is observed, and only then are results published**.

## 16. Checklist for Implementing a Verifiable Golden Path

Before rolling out a self-service action broadly, the platform team can verify:

1. **Contract:** action clearly specifies what it creates, its outputs, and its success criteria.
2. **Template:** version pinned per operation, clear input schema, parameters do not expose unnecessary infrastructure.
3. **Identity:** subject/team verified from trusted sources with separated user, worker, and runtime permissions.
4. **Policy:** protects quotas, environments, cost, security, and approvals at both the API and critical execution steps.
5. **Idempotency:** request/queue/provider retries do not duplicate resources; same key with different payload is rejected.
6. **Persistence:** operation, checkpoints, outbox/events, and resource bindings are durably recoverable.
7. **Provider:** scoped permissions, rate-limit handling, timeouts, external IDs, and asynchronous state tracking.
8. **Verification:** only marks `SUCCEEDED` after committed conditions pass; distinguishes created, applied, ready, and smoke-test passed.
9. **Partial failure:** retains created resources, defines clear cleanup/compensation and remediation owners.
10. **Output:** portal returns usable outcomes, documentation, links, and actionable errors without exposing secrets.
11. **Observability:** logs/traces/metrics per operation and step; runbooks exist for critical actions.
12. **Lifecycle:** accounts for drift, cleanup, ownership transfers, and long-term health display.

### Test Scenario Matrix

| Scenario to Verify | Expected Outcome |
| --- | --- |
| Caller lacks permission to create staging | API rejects, zero infrastructure side effects |
| Same request and idempotency key sent multiple times | No duplicate resources/operations violating contract |
| Same key with different payload | Rejected as conflict or requires new key |
| Two operations race for last quota slot | Only allowed count secures reservation |
| API crashes after persisting operation, before sending to queue | Outbox/dispatcher delivers job on recovery |
| Queue delivers duplicate job | Idempotent worker steps and checkpoints prevent duplicate effects |
| Cloud times out after create | Observes external/logical ID, no duplicate creation |
| Database provisioned, GitOps fails | Partial state clearly shown, policy-driven cleanup |
| Deployment manifest exists but pods not Ready | Operation keeps waiting or fails with reason |
| Pods Ready but smoke test fails | Action does not report complete if smoke test is required |
| Catalog sync lags | No resource recreation; sync status queryable |
| Developer closes browser tab mid-flight | Operation continues, queryable by ID |
| Worker restarts mid-workflow | Resumes from checkpoint and observed state |
| Permissions/quota change while awaiting approval | Rechecks policy before sensitive provisioning |
| Cancel after database already created | Does not auto-delete data unless guaranteed safe |
| User from another team queries operation | API enforces read authorization, hides sensitive info |

These scenarios should become **acceptance tests for golden paths** in staging/test environments. This article focuses on design; test implementation and tooling depend on the actual system.

## 17. Practical Exercise: Creating a Pull Request Preview Environment

**Context:** An IDP enables creating preview environments from pull requests. Each team may have at most three active preview environments; each environment includes a namespace, container, trial database, DNS, and TLS certificate, auto-cleaned after 72 hours.

Requirements:

1. Draw the **end-to-end path** from clicking "Create Preview" to an accessible URL; mark AuthN, AuthZ, policy, queue, workflow, provider, and observer points.
2. Define the **request schema** including repository/PR reference, owner, TTL, and idempotency key; identify which fields must be verified from trusted sources.
3. Define the **completion contract** with conditions `NamespaceReady`, `DatabaseReady`, `DeploymentReady`, `DNSResolved`, `TLSReady`, and `SmokeTestPassed`; specify which conditions can be checked in parallel.
4. Design the **provisioning step DAG**, external resource IDs, checkpoints, retries, and cleanup.
5. Handle two requests racing for the third quota slot, duplicate queue job delivery, DNS timeouts, and database created while pipeline fails.
6. Design the **`202 Accepted`** response, operation read API, and an example `FAILED`/`NEEDS_ATTENTION` response with actionable error details.
7. Select **three developer experience metrics** and two operational signals for workers/providers; explain how to confirm previews are genuinely usable and cleaned up on schedule.

### Reference Solution Approach

- **Intake:** authenticate user or bot, look up repository/team owner, atomically reserve quota slot, create operation and outbox event.
- **Orchestration:** create resources using stable logical IDs, workflow steps with timeouts/retries, and resource bindings.
- **Provisioning:** provider adapters create namespace, database, deployment, DNS/cert, and return handles for observer queries.
- **Verification:** wait for Kubernetes Deployment Ready, database available, valid DNS/TLS, and smoke test through the preview URL.
- **Completion:** publish URL, TTL, owner, and repository/PR link in catalog; operation status becomes `SUCCEEDED` only when mandatory conditions pass.
- **Lifecycle cleanup:** scheduler/cleanup worker runs independently of the portal; verifies owner and TTL then decommissions per policy, releasing quota after sufficient evidence.
- **Partial failure:** retain external IDs, describe remaining resources, and execute safe cleanup; if state cannot be determined, transition to needing attention.
- **Measurement:** submit-to-ready latency, completion rate, support tickets; monitor queue age, provider errors, and cleanup lag.

## 18. Summary

A reliable Internal Developer Platform must track the complete journey **from developer intent to created and verified resources**:

**Developer selects golden path → API checks identity and policy → operation persisted durably → workflow orchestrates → adapters provision → observer verifies actual state → catalog and API publish outcomes.**

What determines quality is not merely the number of templates or self-service buttons, but **clear success contracts, readiness evidence, failure recovery, safe authorization, and understandable feedback**. When these elements are thoroughly designed, developers can self-serve services, provision resources, and deploy while knowing precisely what has finished, what is waiting, and who is responsible if support is needed.
