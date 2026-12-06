# Distinguishing Request Accepted, In Progress, and Resource Ready

## 1. How Can a "Success" Message Mislead Users?

Suppose a developer opens an **Internal Developer Platform (IDP)**, picks the `orders-api` service, and requests a PostgreSQL database for staging. The portal shows "Created successfully" right after the button click. The developer switches to configuring the application, only to find the connection endpoint does not exist yet; in reality, the request was only queued and the provisioning workflow has not even started.

The system may have handled **the HTTP request successfully** without completing **the job the user expected**. Those two are not synonymous.

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, the IDP is designed as an **internal product** enabling developers to self-scaffold services, provision resources, and deploy along *golden paths*, backed by a service catalog, templates, self-service APIs, guardrails, and lifecycle management. Every self-service interface must truthfully answer one question: **has the user received the capability they asked for yet?**

Three milestones must be separated:

1. **Request accepted:** the platform recorded the intent and issued an ID for tracking; this does not mean policy approved it or provisioning started.
2. **In progress:** the workflow is validating, awaiting approval, queued, executing, or verifying results; resources may exist only partially.
3. **Resource ready:** the resource meets the **published usability criteria** for that capability, including required dependencies and appropriate checks.

Without this separation, developers may submit duplicate requests, run migrations before the database is ready, hit broken endpoints, mistake a merged PR for a completed deployment, or file support tickets asking the platform team "is it done yet?"

### After This Lesson, You Will Be Able To

- Separate **request**, **operation**, **resource**, and **deployment** into distinct, meaningful entities/states.
- Define states, transition conditions, and `READY` criteria per capability.
- Design HTTP APIs, portals, CLIs, and Git workflows for asynchronous work.
- Handle approval waits, partial failures, timeouts, retries, idempotency, and delayed status updates.
- Measure time from "accepted" to "usable" and evaluate user experience.

## 2. Four Concepts to Separate Before Designing the Interface

The word "status" is easily overloaded with too many meanings. An IDP should maintain at least four clear concepts.

| Concept | Question It Answers | Example |
| --- | --- | --- |
| **Request** | What does the user want, who submitted it, was it recorded/approved? | "Create database for `orders-api` in staging" |
| **Operation** | How far has execution progressed, what is it waiting on, which step failed? | Validate → create database → configure binding → verify connectivity |
| **Resource** | Does the managed object currently exist and is it usable? | `orders-db` is `PROVISIONING`, `READY`, or `DEGRADED` |
| **Deployment/rollout** | Has the app version been applied and proven healthy in the environment? | Commit `abc123` rolled out in staging, readiness passed |

One request may spawn multiple operations; one operation may modify multiple resources; one resource may undergo many operations over its lifecycle. Never use the **HTTP response status** as the sole status for the entire system.

### Illustrating Relationships

~~~mermaid
flowchart LR
    User["Developer / CI"] --> Req["Request: create database"]
    Req --> Op["Operation: provision + verify"]
    Op --> DB["Database resource"]
    Op --> Binding["Service binding"]
    Op --> SecretRef["Secret reference"]
    DB --> Ready["Readiness evaluation"]
    Binding --> Ready
    SecretRef --> Ready
    Ready --> Catalog["Service catalog / usable status"]
~~~

In the diagram, the provider may report the database as "available" while the service binding is not yet finished. In that case, the **physical database** may be running, yet the **"application can connect to database" capability** is still not `READY`.

### Do Not Conflate Desired State With Observed State

In GitOps or Kubernetes, there are two additional layers:

- **Desired state:** configuration approved/written to Git or the control plane, e.g., `replicas: 3`.
- **Observed state:** what is actually running now, e.g., 2 ready pods and 1 unready pod.

When Git holds a new configuration before the controller syncs, desired state has changed while observed state remains old. That is normal in asynchronous models; the UI must depict it honestly.

## 3. Status Vocabulary Should Have a Shared Contract

A reference set of states for an **operation**:

| State | Meaning | What the User Can Do |
| --- | --- | --- |
| `RECEIVED` | System recorded request and issued ID; may not have passed validation yet | Monitor; do not use resource yet |
| `VALIDATING` | Checking schema, permissions, policies, quotas, or dependencies | Monitor; fix request if rejected |
| `WAITING_APPROVAL` | Valid for intake, requires an approval decision | Open review, see which person/group must act |
| `QUEUED` | Eligible and queued for execution | Monitor position/stage if reliable info exists |
| `RUNNING` | Orchestrator is executing workflow steps | View progress and current step |
| `VERIFYING` | Primary configuration/resources applied; verifying usability | Do not consider capability `READY` yet |
| `SUCCEEDED` | Operation met its specific **completion contract** | Open deliverable, resource, or deployment |
| `FAILED` | Operation failed to meet contracted outcome | Inspect errors, created resources, and retry/cleanup path |
| `REJECTED` | Validation, authorization, or approval denied the request | View reason and adjust request if permitted |
| `CANCELLED` | Cancelled per published workflow guarantees | Check cleanup extent; never assume everything was deleted |

This is an **illustrative model**, not a mandatory state set for every product. Complex systems may also need `WAITING_INPUT`, `RETRYING`, `ROLLING_BACK`, `PARTIAL`, `CANCELLING`, or `EXPIRED`. What matters is that each state has a **single definition**, clear transitions, and consistent usage across channels.

### A Basic Operation State Machine

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> VALIDATING
    VALIDATING --> REJECTED: invalid / denied
    VALIDATING --> WAITING_APPROVAL: approval needed
    VALIDATING --> QUEUED: accepted for execution
    WAITING_APPROVAL --> QUEUED: approved
    WAITING_APPROVAL --> REJECTED: reviewer denied
    QUEUED --> RUNNING
    RUNNING --> VERIFYING: provisioning completed
    VERIFYING --> SUCCEEDED: completion criteria satisfied
    RUNNING --> FAILED: unrecoverable step error
    VERIFYING --> FAILED: verification failed
    RUNNING --> RETRYING: retryable error
    RETRYING --> RUNNING: retry attempt
    SUCCEEDED --> [*]
    FAILED --> [*]
    REJECTED --> [*]
~~~

**Note:** `SUCCEEDED` belongs to an **operation**; `READY` usually describes a **resource/capability**. A "create PR" operation may be `SUCCEEDED` as soon as the PR opens, while the "deploy change" operation has not started. Therefore, never read `SUCCEEDED` while ignoring **operation type and completion criteria**.

## 4. Separating Request State, Operation State, and Resource State

To prevent misunderstandings, store these states in **separate fields** and explain their relationships.

| Moment | Request | Operation | Resource | Accurate UX |
| --- | --- | --- | --- | --- |
| Just received submit | `RECEIVED` | May not exist yet or `RECEIVED` | Does not exist | "Request received; validating" |
| Validating | `PENDING` | `VALIDATING` | Does not exist | "Validating inputs and permissions" |
| Needs review | `PENDING_APPROVAL` | `WAITING_APPROVAL` | Does not exist | "Waiting for approval" |
| Queued | `ACCEPTED` | `QUEUED` | Does not exist | "Queued for provisioning" |
| Provider creating DB | `ACCEPTED` | `RUNNING` | `PROVISIONING` | "Creating database" |
| DB created, binding unfinished | `ACCEPTED` | `RUNNING` | `PROVISIONING` or `PARTIAL` | "Not usable yet; configuring access" |
| Verifying usability | `ACCEPTED` | `VERIFYING` | `PROVISIONING` | "Verifying connectivity and health" |
| Completion criteria met | `COMPLETED` | `SUCCEEDED` | `READY` | "Database ready for service" |
| Binding step failed | `COMPLETED_WITH_ERROR` per contract | `FAILED` | `PARTIAL` or detailed state | "Recovery or cleanup required" |

Labels like `PENDING`, `ACCEPTED`, and `COMPLETED_WITH_ERROR` are examples only. A system may use a simpler request status and keep detailed stages in the operation. However, **never create a generic `SUCCESS` label** used simultaneously for "request recorded," "PR created," and "resource `READY`."

### When a Resource Is Already READY While a New Operation Runs

A database may have been `READY` for months, then receive an upgrade request. During the upgrade:

- The existing resource may remain `READY`, serving traffic normally.
- The upgrade operation may be `RUNNING`.
- Desired state is the new configuration; observed state is the old configuration.
- If the upgrade fails, the resource might stay `READY` on the old config or become `DEGRADED` depending on the failure.

Thus, **a running operation does not automatically make a resource unready**; the converse is equally true: a succeeded "update manifest" operation does not guarantee the new resource is healthy.

## 5. Choosing READY Criteria Aligned With the Capability's Promise

`READY` should not be an arbitrary technical milestone like "Terraform apply exit code 0." It must reflect **the capability the user requested**.

| Provisioned Capability | Checks Potentially Needed Before `READY` | What Is Usually Insufficient |
| --- | --- | --- |
| **REST service from template** | Repository/pipeline usable, workload deployed to target env, endpoint and health passing | Only creating the repository or merging the PR |
| **Managed database for app** | DB in valid state; network/IAM/secret binding complete; connection path verified within allowed scope | Cloud provider reporting instance "available" |
| **Queue/topic** | Queue/topic created; owner and publish/consume ACLs valid; service binding/metadata ready | Resource appearing in cloud console |
| **Preview environment** | Target commit deployed, URL working, workload healthy, access rules and TTL recorded | Namespace or ingress object created |
| **Release deployment** | Rollout meets service criteria; mandatory health/smoke checks passed | Green CI build or PR merged |
| **Access permission grant** | Policy applied, principal/resource scope exact; access verified per policy | Approval signed or config file edited |
| **Catalog entry creation** | Metadata valid and discoverable per permissions in catalog | API accepted the payload |

Not every organization can or needs to run full end-to-end checks for every capability. What matters is stating **exactly how far verification went**. For instance, if only readiness probes ran without business smoke tests, say "workload healthy per readiness checks" rather than promising all business features work.

### Readiness Differs From Availability and Liveness

- **Provisioned/Created:** resource exists in the control plane.
- **Configured:** required policies, bindings, and dependencies applied.
- **Ready:** passed published readiness conditions for use.
- **Healthy/Available:** observed operational state at a moment in time; can degrade after becoming `READY`.
- **Degraded:** partial capacity impaired, though not necessarily total outage.
- **Unavailable:** usability interrupted.

In Kubernetes, readiness probes govern when a container receives traffic; **liveness probes** primarily detect and restart wedged processes. Never rely on liveness alone as proof that APIs, database connections, or business dependencies are ready.

### Defining a "Completion Contract"

Every operation type should publish:

~~~yaml
# Illustrative example, not an actual IDP config
operationType: managed-database.provision
version: v1
completion:
  required:
    - provider-resource-created
    - storage-encryption-enabled
    - authorized-service-binding-applied
    - connection-check-passed
    - catalog-entry-published
  result:
    operationState: SUCCEEDED
    capabilityState: READY
  timeoutPolicy:
    onTimeout: FAILED_WITH_RESOURCE_INSPECTION_REQUIRED
~~~

This is a hypothetical architectural model. In real products, **timeouts** can apply to a single step, the whole operation, or the client's wait limit; do not conflate all three under one number. When a timeout occurs with unknown external outcomes, status must indicate **reconciliation required** rather than asserting no resource was created.

## 6. Designing Async APIs: HTTP 202 Is the Beginning, Not the End

HTTP `202 Accepted` means the server **accepted the request for processing**, without guaranteeing completion. API docs must specify which checks run before `202` and how subsequent checks can still reject the work.

Database creation example:

~~~http
POST /v1/capability-requests
Authorization: Bearer <access-token>
Idempotency-Key: team-commerce-orders-db-staging-001
Content-Type: application/json

{
  "capability": "managed-relational-database",
  "serviceRef": "team-commerce/orders-api",
  "environment": "staging",
  "name": "orders-db",
  "profile": "standard"
}
~~~

Hypothetical response when the API has only **recorded and queued** the request:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/operations/op-2042
Retry-After: 3

{
  "requestId": "req-2042",
  "operationId": "op-2042",
  "state": "RECEIVED",
  "message": "Request accepted; resource is not ready yet.",
  "links": {
    "status": "/v1/operations/op-2042",
    "service": "/v1/services/team-commerce/orders-api"
  }
}
~~~

Endpoint names, IDs, TTLs, and states above are **examples only**, not a specific platform's API. `Retry-After` here hints when to poll next if the server offers guidance; it is never a guarantee that the resource will be `READY` in 3 seconds.

### Status Lookup Endpoint

~~~http
GET /v1/operations/op-2042
Authorization: Bearer <access-token>
Accept: application/json
~~~

Result during execution:

~~~json
{
  "operationId": "op-2042",
  "requestId": "req-2042",
  "type": "managed-database.provision",
  "state": "RUNNING",
  "step": {
    "id": "configure-service-binding",
    "label": "Configuring connection access for orders-api",
    "state": "RUNNING"
  },
  "resource": {
    "id": "team-commerce/staging/orders-db",
    "provisioningState": "CONFIGURING",
    "readinessState": "NOT_READY"
  },
  "createdAt": "2026-12-01T08:00:00Z",
  "updatedAt": "2026-12-01T08:04:30Z",
  "links": {
    "portal": "/operations/op-2042",
    "resource": "/resources/team-commerce/staging/orders-db"
  }
}
~~~

Once criteria are satisfied:

~~~json
{
  "operationId": "op-2042",
  "requestId": "req-2042",
  "type": "managed-database.provision",
  "state": "SUCCEEDED",
  "resource": {
    "id": "team-commerce/staging/orders-db",
    "provisioningState": "COMPLETED",
    "readinessState": "READY"
  },
  "completedAt": "2026-12-01T08:08:00Z",
  "links": {
    "resource": "/resources/team-commerce/staging/orders-db",
    "runbook": "/docs/databases/connect"
  }
}
~~~

### Designing a Consistent API Contract

- **Every request has a tracking ID:** unique operation ID usable across all channels.
- **Separate operation `state` from resource `readinessState`:** prevent ambiguity.
- **Persistent state:** remains queryable even if the client disconnects or exits.
- **Structured errors:** code, stage, target, retryability, remediation, and correlation ID.
- **Authorization on status endpoints:** never expose another team's resources, secrets, or logs.
- **Versioned contract:** rules for safely adding states/fields so CLI and automation do not break.
- **Polling guidance:** backoff advice, rate limits, webhooks, or event streams where appropriate.
- **Terminal semantics:** `SUCCEEDED`/`FAILED`/`REJECTED`/`CANCELLED` may end an operation, while the resource continues its own lifecycle.

**Strictly avoid returning HTTP `200` and concluding "resource ready" simply because HTTP transport succeeded.** Status codes reflect request handling; operation and resource payloads reflect contracted progress.

## 7. Designing Two Types of Information: Operation Progress and Resource Health

In the UI, users care about two distinct questions:

1. **Where is my request?** Provisioning, deployment, or change execution progress.
2. **Is the resource usable right now?** Post-provisioning, operational, and incident observation.

An operation screen can close once finished, whereas the **resource page** must keep tracking health and availability.

| Data | Recommended Source | How Long Retained |
| --- | --- | --- |
| Request ID, actor, payload version | Request/audit store | Per audit retention policy |
| Approval and review decisions | Workflow/approval store or PR review | Per change/audit lifecycle |
| Operation steps, retries, errors | Workflow engine/event store | Long enough for lookup and investigation |
| Resource ID, desired spec | Resource registry or Git | For resource lifecycle |
| Observed state, health, metrics | Runtime control plane/observability | Updated continuously |
| Deployment version and rollout | Deployment controller/CI-CD | Per deployment history |
| Capability usability | Readiness evaluator combining signals | Recomputed per published criteria |

**Key example:** a database reached `READY`, then later lost connectivity due to a network outage. The creation operation stays `SUCCEEDED`; **current health** of the database must transition to `DEGRADED` or `UNAVAILABLE` based on evidence. Never rewrite historical operations as failed because of a later incident.

### Status Source Architecture

~~~mermaid
flowchart TD
    Portal["Portal"] --> StatusAPI["Operation & Resource Status API"]
    CLI["CLI / CI clients"] --> StatusAPI
    Git["Git checks / PR status"] --> StatusAPI
    StatusAPI --> OperationStore["Operation event/history store"]
    StatusAPI --> ResourceIndex["Resource registry/catalog"]
    StatusAPI --> RuntimeRead["Runtime observation / health"]
    Workflow["Workflow orchestrator"] --> OperationStore
    Workflow --> Provisioner["Resource provisioner"]
    Provisioner --> Runtime["Cloud / cluster / database"]
    Runtime --> RuntimeRead
    RuntimeRead --> ResourceIndex
~~~

This can be implemented via event-driven updates, polling, or reconciliation. Regardless of pattern, the status API must expose **source and freshness** for critical statuses. Never store `READY` once and fail to update when health degrades.

## 8. Portal Journey: Post-Submit Feedback

Users rarely care how many internal microservices a pipeline traverses; they want to see **an ordered, trackable job they initiated**.

### Step 1 — Confirm Acceptance

Immediately after successful submit:

> **Database creation request accepted.** Tracking ID: `op-2042`. We are verifying provisioning preconditions. The database is not ready for connections yet.

Provide actions to **View progress**, **Return to service**, and where helpful **Copy request ID**. Do not show a celebratory "success" modal that tricks users into thinking provisioning finished.

### Step 2 — Show Meaningful Progress

Illustrative timeline:

| Milestone | Status | User-Friendly Explanation |
| --- | --- | --- |
| Request recorded | Completed | Saved request and operation ID |
| Validation & policy | Completed | Permissions, quota, and configuration valid |
| Approval | Not required | Request falls within golden path |
| Create database | Completed | Provider provisioned DB |
| Bind to service | Running | Configuring access/binding |
| Usability check | Not started | Not usable yet |
| Handover | Not started | Endpoint, dashboard, and docs will appear once `READY` |

Displayed steps must mirror the **real workflow**; avoid fake percentages like "80%" derived from elapsed time, or a generic "installing..." spinner for minutes on end.

### Step 3 — Progress Independent of Keeping the Tab Open

Developers may close the browser, switch tabs, or query via CLI. Upon returning via the service catalog or operation ID, status and history remain intact. If approval or extra input is needed, the portal shows **who needs to do what**.

### Step 4 — Hand Over Only When Truly READY

When all criteria pass:

> **Database is ready for `orders-api` in staging.** Resource ID: `team-commerce/staging/orders-db`. Open the connection guide, dashboard, and secret reference in the managed store.

Never print plaintext passwords/secrets on the success screen or in URLs. If policy restricts direct developer connections, explain how the app receives its workload identity or service binding.

## 9. CLI Experience: Submit and Wait Commands Need Distinct Meanings

The CLI is fast for experienced developers and automation, yet easily causes bugs if exit code `0` gets interpreted as "resource ready."

~~~bash
# Illustrative command syntax, not an existing CLI
idp databases request --service orders-api --environment staging --profile standard
idp operations get op-2042 --output json
idp operations wait op-2042 --until succeeded --timeout 15m
idp databases describe team-commerce/staging/orders-db
~~~

### Two Modes to Separate

**Submission mode:** `request` succeeds when the API accepts a valid request and returns an operation ID. Exit code `0` on **submission** means only that sending succeeded per CLI docs; it **does not prove the database is ready**. Output must state "accepted / queued" and how to check next.

**Wait mode:** `wait` actively polls until a terminal state and returns an exit code reflecting the observed operation outcome. For provisioning operations, it can additionally enforce the readiness contract; for PR-creation operations, it only confirms PR creation.

Post-submit output example:

~~~text
Request accepted.
Operation: op-2042
State: QUEUED
Database ready: no

Follow progress:
  idp operations get op-2042
  idp operations wait op-2042 --until succeeded --timeout 15m
~~~

### Three Timeouts Commonly Confused

| Timeout | What Actually Happened? | What Cannot Be Inferred |
| --- | --- | --- |
| **HTTP connection timeout** | Client unsure whether request reached server | Cannot conclude server never received it |
| **CLI wait timeout** | CLI stopped waiting at user-specified limit | Does not mean the operation was cancelled |
| **Workflow/provision timeout** | A step or workflow exceeded internal deadline | Cannot assume external resource does not exist; needs reconciliation |

The CLI should print the operation ID and lookup instructions on wait timeouts. In CI, combine `--output json`, documented exit codes, and status checks instead of parsing human prose.

## 10. Automation and Webhooks: Never Treat 202 as Readiness

A pipeline wants to run database migrations right after requesting DB creation. If code calls the API, sees `202`, and runs migrations immediately, the pipeline will fail intermittently and be painful to debug.

### Proper Automation Flow

~~~mermaid
sequenceDiagram
    participant CI as CI Pipeline
    participant API as Platform API
    participant WF as Workflow
    participant DB as Database
    CI->>API: POST capability request + idempotency key
    API-->>CI: 202 + operationId
    CI->>API: GET operation status
    API-->>CI: RUNNING
    WF->>DB: Provision database
    WF->>DB: Configure access
    WF->>DB: Verify readiness
    API-->>CI: SUCCEEDED + resource READY
    CI->>DB: Start migration (authorized connection)
~~~

In the diagram, CI polls once for brevity; in practice, apply bounded retry/backoff and launch dependent tasks only when exact readiness criteria pass.

### Event-Driven Webhooks Instead of Polling

For long pipelines, the platform can emit events:

~~~json
{
  "eventType": "platform.operation.completed",
  "eventId": "evt-2042",
  "operationId": "op-2042",
  "operationType": "managed-database.provision",
  "state": "SUCCEEDED",
  "resourceId": "team-commerce/staging/orders-db",
  "resourceReadiness": "READY",
  "occurredAt": "2026-12-01T08:08:00Z"
}
~~~

**Safe event design:**

- Verify signature or sender identity; authorize payload content per consumer.
- Give events an ID for deduplication; never assume exactly-once delivery.
- Consumers must tolerate late or out-of-order events; fall back to the status API when needed.
- Provide retries, dead-letter handling, and delivery-failure diagnostics.
- Never include secrets or sensitive metadata in payloads.
- Distinguish "operation completed" events from "resource health changed" events.
- If a consumer misses a webhook, status remains queryable from a durable store.

When event sources lack global ordering, correlate using operation ID, version, or per-entity sequence. Never let an older event overwrite a newer UI snapshot.

## 11. Git/PR and GitOps: At Least Three Completion Milestones

In a GitOps-based IDP, a change may start in the portal or CLI and produce a PR modifying a manifest.

**Three easily confused milestones:**

1. **PR created:** intent opened for review. No production change yet.
2. **PR merged:** desired state accepted in Git. No guarantee the reconciler has applied it.
3. **Reconcile + rollout + verify succeeded:** runtime reaches the completion contract; only then report deployment `READY`.

### Illustrative GitOps Journey

~~~mermaid
flowchart TD
    Submit["Developer submits change request"] --> PR["PR_CREATED"]
    PR --> Checks["Schema + policy + plan checks"]
    Checks --> Review["WAITING_REVIEW"]
    Review --> Merge["PR_MERGED"]
    Merge --> Sync["RECONCILING"]
    Sync --> Rollout["ROLLING_OUT"]
    Rollout --> Verify["VERIFYING"]
    Verify --> Healthy["READY / HEALTHY"]
    Checks --> Reject["REJECTED / FIX_REQUIRED"]
    Review --> Reject
    Sync --> Failed["FAILED / DRIFT"]
    Rollout --> Failed
    Verify --> Failed
~~~

A single operation need not span every milestone. You can separate **Change Request** (up to PR merge) and **Deployment Operation** (from reconcile to `READY`), provided they link together cleanly so users can trace the full journey. If a "create PR" operation finishes as `SUCCEEDED`, the portal must say "PR created," never "production change completed."

### Information to Surface

| Information | Why Needed |
| --- | --- |
| Service/environment/commit | Identifies exact version deploying |
| PR ID and review status | Shows who still needs to approve |
| Desired revision | Confirms declared version was merged |
| Observed/applied revision | Shows which version controller actually synced |
| Rollout and health | Confirms new version is usable |
| Variance/drift | Highlights mismatch between actual and desired |
| Operation ID, timestamps, log links | Traceability when slow or failing |
| Rollback/revert path | Shows how to recover per policy |

**Never treat green CI or `Synced` alone as a substitute for health verification**, unless the capability contract explicitly defines it as sufficient and informs the user.

## 12. Waiting for Approval Is a Valid State, Not a Failure

Sensitive requests affecting production, data, or IAM may require review. `WAITING_APPROVAL` is **a state awaiting a decision**, never to be lumped into `FAILED` or contextless `RUNNING`.

| Situation | Expected Behavior |
| --- | --- |
| Policy requires review | Accepts request, shows `WAITING_APPROVAL` |
| Approver approves | Request advances to `QUEUED` or next step |
| Approver denies | `REJECTED` with shareable reason |
| Request expires | `EXPIRED` or equivalent, with resubmit guidance |
| Reviewer asks for info | `WAITING_INPUT` with clear question and action |
| PR approved but payload changed | Review/validation re-evaluated per policy |

Sample message:

> **Request accepted, awaiting production approval.** No resources have been changed yet. Review group: service owners. Request ID: `req-2042`. Open PR to follow the decision.

If users ask "how much longer?", display historical median durations or published SLA/SLO targets—**never fabricate a specific ETA** purely from remaining step count.

Approvals must not be bypassable by calling API/CLI directly or writing to the provider. Enforce guardrails in the backend and reconciler while auditing every decision.

## 13. Partial Failure: Existing Resource Does Not Mean Usable Resource

Database provisioning spans multiple steps:

1. Create database at cloud provider.
2. Enable encryption/backups per policy.
3. Create or reference a secure secret.
4. Grant workload identity and network access to the service.
5. Verify connectivity within permitted scope.
6. Register catalog metadata and hand over guides.

If step 4 fails, the database may still be running and accruing charges, yet the application cannot connect.

### Step-by-Step Status Map

| Step | Status | Conclusion |
| --- | --- | --- |
| Database physical resource | `CREATED` | Resource exists |
| Policy/encryption | `APPLIED` | Infrastructure guardrails applied |
| Secret reference | `CREATED` | Reference registered |
| Workload binding | `FAILED` | No valid access path yet |
| Connection check | `NOT_RUN` | Cannot claim `READY` |
| Catalog publication | `PENDING` | Handover incomplete |
| **Overall operation** | **`FAILED/PARTIAL`** | Capability has not met completion contract |

**Never show "Database created successfully" as the final summary** when the user asked for a "database usable by `orders-api`." Instead:

> Database was created, but granting connection access failed. Capability is **not ready**. Existing resource: `db-2042`. Open operation `op-2042` to view the failing step and recovery procedure.

### Three Ways to Handle Partial Failure

- **Retry failed step:** suitable when the operation is idempotent and the dependency issue is fixed.
- **Compensation/cleanup:** delete or revert created resources if safe and permitted.
- **Escalate to operator:** when provider state is uncertain or data-protection decisions are required.

Never auto-delete a stateful database holding data purely to keep UI status tidy. Enforce retention, backup, and permission policies.

### Recording Detailed Audit Trails

Workflows should store step IDs, attempts, timestamps, resource IDs, error codes, retryability, and compensating actions. This serves both developers and operators, with detail visibility gated by role so secrets or sensitive topologies never leak.

## 14. Timeouts and Retries: Do Not Duplicate Resources Due to Missing Feedback

A dangerous scenario: a developer clicks Create Database, the network times out before a response arrives, and they click three more times. If the backend treats each as a fresh request, three databases get created.

**Principle:** a client timeout **does not tell you whether the server received the request**.

### Idempotency Keys for Creation Operations

~~~http
POST /v1/capability-requests
Authorization: Bearer <access-token>
Idempotency-Key: team-commerce-orders-db-staging-001
Content-Type: application/json

{
  "serviceRef": "team-commerce/orders-api",
  "name": "orders-db",
  "environment": "staging",
  "capability": "managed-relational-database"
}
~~~

With the same key and payload within the published scope and TTL, the backend returns the already-recorded operation instead of provisioning a duplicate. If the same key arrives with a different payload, return an explanatory conflict error.

| Case | Expected Outcome |
| --- | --- |
| First request received, response lost | Lookup or retry by key returns original operation |
| First request never reached backend | Retry creates new operation exactly once |
| Same key, changed payload | Reject key reuse or require a new key per contract |
| Operation `FAILED` with partial resource | Never create a second resource; inspect/retry or clean up old state |
| User intentionally wants a second resource | Use a new intent/ID; validate naming and policy |

Idempotency must define **key scope (actor/team/operation type), retention window, payload hash, concurrency locking, and replay output**. Disabling the Submit button in the UI helps, but is insufficient if the user reloads or two runners submit concurrently.

### Workflow Step Retry vs. Submit Retry

- **Submit retry:** resending the same intent when HTTP outcome is unknown; deduplicates.
- **Step retry:** workflow retrying a transient step error; requires limits, backoff, and idempotency.
- **Operation retry:** authorized user initiating a recovery operation linked to the failed one.

Never use an ambiguous "Retry" button that blurs these three. For steps with side effects, retries must reconcile live state before re-executing.

## 15. Delayed Status: Eventual Consistency Must Be Explicit

IDPs span many systems: workflow stores, cloud providers, GitOps controllers, runtimes, service catalogs, and observability. Each updates on its own cadence. The portal may receive a new event while catalog cache lags.

### Two Common Sources of Truth

- **Source of truth for operations:** workflow/event store recording which steps ran and request outcomes.
- **Source of truth for live resource state:** cloud/runtime/control plane, often aggregated into a registry or resource status API.

If an operation says `SUCCEEDED` while the catalog has not yet indexed the resource, decide **whether catalog publication is inside the completion contract**. If yes, do not finish before it completes. If not, the UI should note that the catalog may lag and offer a direct authorized link to the resource.

### Useful Timestamps

~~~json
{
  "operationId": "op-2042",
  "state": "SUCCEEDED",
  "stateUpdatedAt": "2026-12-01T08:08:00Z",
  "resource": {
    "readinessState": "READY",
    "observedAt": "2026-12-01T08:07:55Z",
    "source": "resource-readiness-controller"
  },
  "catalog": {
    "published": true,
    "observedAt": "2026-12-01T08:08:02Z"
  }
}
~~~

Values are examples only. Critical statuses should expose `observedAt`/`updatedAt` and `source`, especially across caches or read replicas.

### When Status Sources Are Unreachable

Never turn a status API failure into `FAILED` on the operation or assume `READY`. Better message:

> **Temporarily unable to verify latest status.** Last update for operation `op-2042` was at 15:08. The request may still be running. Refresh status or open the operations view if authorized.

Never overwrite real state with client-side guesses. For destructive actions or permission grants, the backend must still inspect live preconditions before execution.

## 16. Show Percentage Progress or Only Milestones?

Users appreciate visibility, yet **fake progress bars** erode trust faster than having none.

A multi-step workflow has wildly uneven step durations: provisioning a VPC endpoint can take longer than all validation and metadata steps combined. Assigning 20% per step means "80% complete" says nothing about remaining time.

### Recommendations

- **Use milestones/timelines** for discrete stages: validating, approval, queued, provisioning, verifying, ready.
- **Use spinners with descriptive text** for active steps without measurable ratios.
- **Use percentages only** when total work is deterministic and measurable (e.g., uploading 100 MiB, migrating N verified records).
- **Show elapsed time and last-updated timestamp** where helpful instead of fabricated ETAs.
- **Distinguish "no updates yet" from "running normally"** once operational heartbeat/timeout thresholds pass.

| Task Type | Appropriate Indicator | Avoid |
| --- | --- | --- |
| Managed database creation | Step timeline and current state | "99%" stuck for 20 minutes |
| Waiting on reviewer | Pending group, PR link, wait duration | Progress bar saying "50% approved" |
| Canary deploy | Rollout milestones and healthy target counts | Declaring success when manifest applied |
| Artifact upload | `%` based on actual bytes sent | `%` estimated from elapsed clock time |
| Health verification | Check status and last observation time | Countdown timer to `READY` without a real ETA |

If historical medians or SLOs exist, display them clearly labeled as "typical" or "target duration"—never imply a binding SLA for an individual live request.

## 17. Authorization and Security on Status Screens

Operation status can expose sensitive details about teams, repos, clusters, databases, or runtime errors. Knowing an operation ID does not grant viewing rights.

Separate:

1. **Permission to submit:** which requests an actor can initiate.
2. **Permission to view operations:** whether actor can read status and which fields.
3. **Permission to view resources:** which metadata/health/resource links actor can open.
4. **Permission to retry/cancel/rollback:** which recovery actions actor can trigger.
5. **Permission to read deep logs:** which diagnostics operators/service owners can access.

A developer may see their own operation while lacking rights to read raw provider logs containing sensitive network topology. The UI must still give them an **error code, actionable message, and support reference**.

**Never return secrets inside `READY` results.** Return secret references or connections protected by workload identity, IAM, and auditing. Webhooks must verify sender authenticity and minimize payloads. Activity feeds and telemetry must never record tokens or credentialed connection strings.

When a user switches teams or loses permissions, the status API must enforce current policy rather than granting permanent access simply because they originally submitted the request.

## 18. Channel Experiences Must Stay Semantically Consistent

Portal, CLI, API, and Git offer different affordances while conveying **the exact same truth**.

| Event | Portal | CLI | API | Git/PR |
| --- | --- | --- | --- | --- |
| Request accepted | "Accepted" banner + tracking ID | `Request accepted; op-id` | `202` + `operationId` | PR/change request created |
| Validating | `VALIDATING` on timeline | `operations get` | `state: VALIDATING` | Checks running |
| Awaiting approval | Reviewer/link/decision | `WAITING_APPROVAL` + link | Review state and link | Required reviewer/check |
| Provisioning | Current step and permitted logs | `operations get/wait` | `RUNNING` + step status | Reconcile/rollout checks |
| Checking readiness | "Not ready" + remaining criteria | `VERIFYING` | `readinessState: NOT_READY` | Health/rollout checks |
| Ready | Resource links, secure connection | Resource ID + `READY` status | `SUCCEEDED` + `READY` per contract | Rollout healthy, applied revision |
| Partial failure | Failed step + recovery path | Structured error + ID | `FAILED/PARTIAL` + resource refs | Failed check + operation link |

### A Cross-Channel Story

A developer starts in the portal, receives `op-2042`, closes their laptop, opens a terminal, and runs `idp operations get op-2042`. Both channels point to the same database request for `orders-api`, the same active step, and the same resource ID. After `READY`, the service catalog links to the resource; when health degrades hours later, the creation operation stays `SUCCEEDED` while the resource page reflects the new outage.

Consistency lies in **concepts, states, error codes, and canonical IDs**, not copying portal layouts into the terminal.

## 19. Implementing Reliable Operation Tracking

A provisioning backend must preserve state across controller restarts, worker crashes, flaky networks, or late callbacks. Thus **status must be durable with strict update rules**.

### Minimal Operation Data Model

~~~yaml
# Illustrative example of an operation record
operationId: op-2042
requestId: req-2042
type: managed-database.provision
target: team-commerce/staging/orders-db
requestedBy: team-commerce/developer
requestVersion: v1
state: RUNNING
currentStep: configure-service-binding
attempt: 2
createdAt: "2026-12-01T08:00:00Z"
updatedAt: "2026-12-01T08:04:30Z"
correlationId: trace-abc
result: null
error: null
~~~

Every transition can append an immutable event (or equivalent state-change log). When investigating slowness or failure, event history explains what occurred. Never write secrets or credentials into logs or events.

### Essential Controller Capabilities

- **Durable workflow state:** restarts do not lose operations or completed steps.
- **Idempotent steps:** reruns do not duplicate resources already created at the provider.
- **Concurrency control:** prevents conflicting concurrent operations on one resource via versioning/locks.
- **Timeout/retry policy:** separates client, step, and workflow timeouts with bounded retries.
- **Reconciliation:** reconciles desired vs. observed state after crashes, timeouts, or missed callbacks.
- **Event/log correlation:** tags every step with operation ID and correlation ID end-to-end.
- **Audit:** records actor, input version, approvals, policy decisions, and outcomes.
- **Dead-letter/escalation:** handles stalled or unrecoverable operations cleanly.
- **Readiness evaluation:** aggregates dependency states and active checks where required.
- **Cleanup/compensation:** controlled recovery for partially created resources.

**Anti-pattern example:** a controller marks `SUCCEEDED` right after enqueuing a job, and the background worker fails later without updating the operation. Users receive false assurances and cannot trace accountability.

## 20. Resource Lifecycles Outlive Initial Creation Operations

After provisioning, resources get upgraded, change policies, degrade, expire, and get decommissioned. Separate **lifecycle state** from **readiness/health state**.

| Lifecycle | Readiness/Health | Scenario |
| --- | --- | --- |
| `CREATING` | `NOT_READY` | Resource provisioning incomplete |
| `ACTIVE` | `READY` | Capability usable |
| `ACTIVE` | `DEGRADED` | Partial dependency failure |
| `ACTIVE` | `UNAVAILABLE` | Resource cannot serve requests |
| `UPDATING` | `READY` or `DEGRADED` | Configuration change running; service may keep serving |
| `DELETING` | May be unready or draining | Decommission workflow running |
| `DELETED` | Not applicable | Resource reclaimed per policy |

You do not need these exact enum names; the core rule is **never force one status axis to describe both lifecycle and usability**.

### TTL and Ephemeral Resources

For a 24-hour TTL preview environment:

1. Creation operation marks `SUCCEEDED` when preview hits `READY`.
2. Environment runs within its allowed lifetime.
3. At TTL expiration, a separate teardown operation starts.
4. Resource enters `DELETING` during cleanup.
5. Only once policy-defined deletion completes does it report `DELETED`.

If cleanup fails, the resource may keep incurring charges. The portal must surface the cleanup failure and owner; never report "deleted" merely because the TTL clock expired.

## 21. Measuring Time "From Request to Usable Capability"

Counting `202` API responses or merged PRs **does not measure self-service quality**. Metrics must track the journey from user request until the capability delivers its promised outcome.

| Metric | Suggested Measurement | What It Reflects |
| --- | --- | --- |
| **Request acceptance rate** | Ratio of valid requests accepted per published rules | Intake reliability |
| **Time in validation** | Duration spent in `VALIDATING` | Are schema/policy/catalog lookups slow? |
| **Approval wait time** | Total time in `WAITING_APPROVAL` | Is review slowing the journey? |
| **Queue wait time** | Time in `QUEUED` | Are schedulers or capacity congested? |
| **Provisioning duration** | From `RUNNING` to `VERIFYING` | Provider and provisioner responsiveness |
| **Readiness verification time** | Duration of post-provision checks | Dependency or health-check bottlenecks |
| **Time to usable resource** | From request start to resource `READY` | End-to-end UX latency |
| **Completion success rate** | Share of operations meeting completion criteria, by capability | Golden-path reliability |
| **Partial failure / recovery rate** | Partial error count and retry/cleanup success | Recovery workflow effectiveness |
| **Duplicate submission rate** | Duplicate requests caused by retries | Submit feedback and idempotency clarity |
| **Status freshness** | Lag between observed event and displayed status | Does UI reflect reality? |
| **Developer satisfaction** | Post-journey interviews/surveys | Do users trust and understand statuses? |

### Avoid Vague Time Aggregation

If a request takes 12 minutes—7 minutes awaiting approval, 1 minute queued, 3 minutes provisioning, and 1 minute verifying—dashboards must separate all four segments. That drives targeted fixes: adding controller CPU does not speed up reviewers; adding reviewers does not fix provider timeouts.

SLOs per capability should be grounded in real telemetry and developer needs. Never invent per-request ETAs. When publishing targets, specify scope and percentiles (e.g., dev vs. production targets and agreed exclusions).

### Key Segmentation

Break metrics down by capability, environment, size, team, channel, approval tier, template version, and error group. Never judge the platform by overall averages when complex production changes behave completely differently from short-lived dev previews.

## 22. Acceptance Matrix for UI and Backend

| Scenario | Outcome to Verify |
| --- | --- |
| API returns `202` for async task | Response includes operation ID; does not claim `READY` |
| Workflow starts after validation | Operation transitions accurately; history survives refresh |
| Pending review | Shows `WAITING_APPROVAL` and permitted reviewer/link |
| Physical DB created, binding unfinished | Capability stays `NOT_READY` despite provider resource existing |
| Health verification fails | Never shows `READY`; shows error code, step, and remediation |
| Retry after worker crash | Idempotent steps prevent duplicate resources |
| Client times out after submit | Safely queryable/retriable via idempotency key |
| CLI `wait` times out | Returns operation ID and uncertain status; does not auto-cancel |
| PR merged, controller not yet synced | Status stays `RECONCILING` or equivalent |
| GitOps synced, rollout unhealthy | Never claims deployment `READY` |
| Resource `READY` then degrades later | Creation operation stays `SUCCEEDED`; current resource health updates |
| Status API disconnected | UI shows "unable to verify" with last timestamp, never guesses |
| Partial resource creation | Reports created resource IDs, cleanup/recovery per permissions |
| Preview TTL expired, cleanup failed | Never claims deleted; exposes operation and error handling |
| User unauthorized to view resource | Status/diagnostics filtered; zero secret leakage |
| Same operation tracked across portal/CLI/API | IDs, status semantics, and outcomes stay consistent |
| Operation cancelled mid-flight | Publishes remaining side effects; never promises total rollback unless verified |
| Concurrent operations update same resource | Conflict/versioning or proper serialization enforced |

### Given–When–Then Criteria

**Given** a developer submits a database request, **when** the API returns `202 Accepted`, **then** the portal displays "Accepted" and the operation ID, without exposing connection endpoints as if `READY`.

**Given** the provider reports the database `available` while service binding has not run, **when** checking capability status, **then** the platform reports `NOT_READY` and shows remaining steps.

**Given** a PR has merged while rollout fails readiness, **when** checked from portal or CLI, **then** status separates Git merge from runtime health and links diagnostics.

**Given** a client loses connectivity after submit, **when** resending the same idempotency key and payload within validity bounds, **then** the system creates no duplicate operation or resource.

**Given** yesterday's DB creation operation is `SUCCEEDED`, **when** today's runtime loses connectivity, **then** operation history stays `SUCCEEDED` while resource health shifts to `DEGRADED`/`UNAVAILABLE` per evidence.

**Given** a user lacks permission to view secrets, **when** the operation becomes `READY`, **then** the payload returns authorized references only and never plaintext secrets.

## 23. Case Study: "Environment Created" Yet URL Still Returns Errors

A team spins up a preview environment for `orders-api` PR `#184`. Actual log:

- 10:00: Developer clicks "Create preview environment."
- 10:00: API returns `202 Accepted` with `op-3105`.
- 10:01: Workflow creates namespace.
- 10:02: GitOps manifest committed.
- 10:03: Reconciler reports synced.
- 10:05: Container image pull fails; pods stay unready.
- 10:06: Portal still shows "Preview created successfully" with a URL returning `503`.

### Analysis

1. **Request accepted at 10:00**; no usable preview existed yet.
2. **Namespace and manifest created**, which are merely intermediate steps.
3. **GitOps synced** does not ensure a healthy deployment.
4. **Image pull failed** is a rollout error; preview capability is not `READY`.
5. Portal declared success prematurely because its completion contract stopped at manifest or namespace creation.

### Redesign

A trustworthy timeline:

| Timestamp | Display |
| --- | --- |
| 10:00 | `RECEIVED` — Request accepted |
| 10:01 | `RUNNING` — Namespace created |
| 10:02 | `RUNNING` — Manifest committed |
| 10:03 | `VERIFYING` — GitOps synced, waiting for workload health |
| 10:05 | `FAILED` or `WAITING_RETRY` — Image pull failed |
| After fix and passing verification | `SUCCEEDED`, preview `READY`, usable URL displayed |

If the platform auto-retries image pulls, status can show `RETRYING` with current attempt and retry limit. Users need **actionable causes** (missing image tag, registry credential error, quota, etc.) within permission bounds, not merely "Deployment error."

### Self-Assessment Questions

1. At which milestone did the API accept the request? At which milestone was the preview actually usable?
2. Should the manifest-creation operation mark `SUCCEEDED` before rollout? If so, what operation should link to it so users are not misled?
3. How does `GitOps Synced` differ from `Ready`?
4. If pods exist yet readiness probes fail, what should the portal screen display?
5. If the user clicks Create again due to the `503` URL, what mechanism stops duplicate provisioning?
6. When image pull fails, should the namespace be deleted immediately? What criteria decide?
7. If after 30 minutes of healthy operation the preview temporarily degrades, how do the initial creation operation and resource health change?

## 24. Implementation Roadmap for Platform Teams

To turn these principles into a product, implement in sequence:

1. **Pick one high-demand journey:** service from template, database provisioning, or preview environment.
2. **Define `READY` from the developer's perspective:** which components must work, mandatory dependencies, and sufficient verification checks.
3. **Standardize request/operation/resource IDs and schemas:** prevent portal, CLI, and Git from inventing separate statuses.
4. **Build durable operation storage and status API:** persist transitions, steps, errors, timestamps, resource refs, and audit trails.
5. **Design idempotent controllers:** workflows with retries, timeouts, reconciliation, concurrency control, and cleanup.
6. **Build a readiness evaluator:** combine provider state, bindings, health, and catalog publication per completion contract.
7. **Integrate approvals and GitOps if needed:** link reviews, commits, reconciles, and rollouts to the same journey.
8. **Design UX around the three milestones:** "Accepted" → "In Progress" → "Ready"; place wait/error states accurately.
9. **Add API/CLI/webhooks for automation:** idempotency, polling, event delivery, and authorized access.
10. **Test and measure end-to-end:** partial failures, crashes, timeouts, stale caches, PR merged before healthy rollout.
11. **Iterate from live telemetry:** inspect wait times, failure causes, duplicate submissions, and support tickets.

**Assign clear ownership:** the IDP product owner owns end-to-end journey quality; the platform team owns workflow/operation states; capability owners define readiness; security/identity owns policies; resource ops teams supply health signals and runbooks. One team may cover multiple roles, but accountability for publishing `READY` criteria must be unambiguous.

## 25. Pre-Release Checklist for Self-Service Capabilities

- [ ] Clearly separates request accepted, operation processing, and resource `READY` using unambiguous terms.
- [ ] Assigns request ID, operation ID, and resource ID (when created), traceable across channels.
- [ ] Each operation type defines explicit completion contracts and terminal states.
- [ ] Separates desired, applied, and observed states for GitOps/deployment changes.
- [ ] `READY` reflects real usability criteria, not merely provider API creation success.
- [ ] Portal never says "Created successfully" purely because the API returned `202`.
- [ ] CLI separates submit commands from wait commands; wait timeouts never auto-cancel workflows.
- [ ] Automation has reliable ways to wait/check readiness before starting dependent steps.
- [ ] Includes approval wait states, denial reasons, and next actions.
- [ ] Async operations persist durable status, timeline, steps, and error codes.
- [ ] Uses idempotency keys and reconciliation when submit/retry responses are lost.
- [ ] Partial failures list created resources and valid retry/cleanup/rollback paths.
- [ ] Resource health continues updating after the creation operation finishes as `SUCCEEDED`.
- [ ] When status lags or fails to load, UI shows timestamps/sources and avoids guessing.
- [ ] Status endpoints, events, logs, and recovery actions enforce authorization.
- [ ] Never leaks secrets or unauthorized infrastructure details in responses.
- [ ] Tests cover worker crashes, provider timeouts, PRs merged before rollout, stale caches, and health degradation.
- [ ] Metrics track acceptance, queueing, approvals, provisioning, readiness, and time to usable resource.

## 26. Conclusion

An IDP designed as an **internal product** must keep its promise at the level of **outcomes developers can actually use**. An accepted request is the starting line. A running workflow is progress. A `READY` resource is the result after meeting usability criteria.

By separating **request**, **operation**, **resource health**, and **deployment state**, defining completion contracts, exposing operation IDs, verifying readiness, handling failures/timeouts cleanly, and maintaining consistency across portal, CLI, API, and Git, the platform tells developers what happened, what is still waiting, and when it is safe to proceed. This also lays the foundation for measuring **time from request to usable capability**, rather than counting Submit clicks or HTTP responses.
