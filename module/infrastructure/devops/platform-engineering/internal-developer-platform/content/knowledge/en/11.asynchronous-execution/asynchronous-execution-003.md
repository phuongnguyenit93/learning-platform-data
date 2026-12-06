# Managing Step Dependencies and Durable Job State

An **Internal Developer Platform (IDP)** enables developers to self-serve new services, provision resources, and deploy through golden paths. On the portal, **Create service** may look like a single button; underneath, the platform must scaffold a repository from a template, register the service catalog, configure a pipeline, provision a namespace, apply policy guardrails, and wait for the application to become ready. Steps depend on one another—some run in parallel, while others wait on external systems or approvals.

If the orchestrator process restarts right after creating the repository but before recording the result, the system must answer: **which steps finished, which steps are eligible to run next, what external side effects already occurred, and how to resume without creating duplicate resources?** That is the problem of managing **step dependencies** and **durable job state**.

In the `DEVOPS_INTERNAL_DEVELOPER_PLATFORM` module, this connects directly to designing the IDP as an **internal product**: not just making tasks run, but giving users reliable status, enforcing policies at the right moment, recovering cleanly from failures, and measuring developer experience. This lesson walks through a service-creation request from dependency modeling to storage, orchestration algorithms, retries, recovery, and operations.

## 1. From a request to a dependency graph

Suppose a developer requests a new `billing-api` service in `dev`. A golden path might look like this:

| Step key | Task | Dependencies | Durable output to store |
| --- | --- | --- | --- |
| `A` | Validate request, owner, template, and policy | None | Normalized intent, template/policy versions |
| `B` | Create or look up repository from template | `A` | Repository ID/URL |
| `C` | Register service catalog | `B` | Catalog entity ID |
| `D` | Configure CI pipeline | `B` | Pipeline/project ID |
| `E` | Provision `dev` namespace and policy-compliant quota | `A` | Namespace/resource reference |
| `F` | Deploy initial image | `C`, `D`, `E` | Deployment ID and desired image |
| `G` | Verify application reaches `Ready` | `F` | Observed revision, readiness state |
| `H` | Mark onboarding complete and publish URL | `G` | URL, completion timestamp, summary result |

~~~mermaid
flowchart LR
    S["Request to create billing-api"] --> A["A. Policy and template"]
    A --> B["B. Repository"]
    A --> E["E. Namespace + quota"]
    B --> C["C. Service catalog"]
    B --> D["D. CI pipeline"]
    C --> F["F. Deploy"]
    D --> F
    E --> F
    F --> G["G. Verify Ready"]
    G --> H["H. Complete"]
~~~

This is a **Directed Acyclic Graph (DAG)**. `B` and `E` can run in parallel once `A` succeeds. `F` may run only after **all** of `C`, `D`, and `E` complete successfully. Even if `C` and `E` finish while `D` is retrying, `F` must wait.

The standard condition for a step `s` to become **READY** is:

\[
\operatorname{ready}(s)
= \bigl(\operatorname{status}(s)=\text{BLOCKED}\bigr)
\land \bigwedge_{d \in \operatorname{deps}(s)}
\bigl(\operatorname{status}(d)=\text{SUCCEEDED}\bigr)
\]

Where `deps(s)` is the set of required predecessors of `s`. For a step with no dependencies, the "all predecessors succeeded" condition is vacuously true. You must validate that the graph is **acyclic**, all referenced step keys exist, and each step's success criteria are verifiable.

### Technical dependencies vs. business dependencies

Do not confuse "the previous step finished running" with "the business prerequisite is satisfied":

- `D` configuring a pipeline may only mean the pipeline exists, **not** that an image build has completed. If `F` requires an image, the DAG needs an explicit build step or artifact-verification check.
- `E` submitting a namespace provisioning request does not mean the namespace and quota are ready. If readiness is required, `E` must wait or record explicit convergence conditions.
- Production approval is a **policy gate**, not an arbitrary client-supplied checkbox. Passing the gate must bind to the approver's identity, scope, expiration, and request version.

The graph should express **conditions required to proceed safely**, not just a sequence of HTTP calls.

## 2. Separating job state, step state, and resource state

A job may be accepted while no step has started yet. A step may report success while the resource it created is still converging. Maintain three distinct state layers:

1. **Job/operation:** the overall business progress tracked by the user.
2. **Step/attempt:** individual execution units, dependency relationships, retry schedules, and errors.
3. **Resource/desired state:** the actual state of systems created, deployed, or managed long-term.

For example, `CreateService` has job status `RUNNING`; step `F` is `SUCCEEDED` because Kubernetes accepted the Deployment spec, while step `G` stays `WAITING_EXTERNAL` because Pods are not `Ready` yet. The portal must show **"Waiting for application readiness"** rather than claiming onboarding is complete.

### Per-step state machine

~~~mermaid
stateDiagram-v2
    [*] --> BLOCKED: Step created
    BLOCKED --> READY: All predecessors succeeded
    READY --> RUNNING: Worker claim + lease
    RUNNING --> SUCCEEDED: Result verified and persisted
    RUNNING --> RETRY_WAIT: Transient error, retry budget remaining
    RETRY_WAIT --> READY: nextRunAt reached
    RUNNING --> WAITING_EXTERNAL: Wait condition registered
    WAITING_EXTERNAL --> READY: Valid signal requests continuation
    WAITING_EXTERNAL --> SUCCEEDED: External condition completed and verified
    RUNNING --> FAILED: Permanent error or retries exhausted
    RETRY_WAIT --> FAILED: Overall deadline exceeded
    BLOCKED --> SKIPPED: Unchosen branch
    READY --> CANCELED: Not yet executed and canceled
    WAITING_EXTERNAL --> CANCELED: Wait condition canceled
    SUCCEEDED --> [*]
    FAILED --> [*]
    SKIPPED --> [*]
    CANCELED --> [*]
~~~

This is a **state pattern**, not a rigid mandate for every workflow. Step states should carry consistent semantics:

| Step state | Meaning | Is a worker actively working? |
| --- | --- | --- |
| `BLOCKED` | Dependency preconditions not yet met | No |
| `READY` | Preconditions met and eligible to be claimed | No |
| `RUNNING` | Active attempt with valid lease | Yes, or worker lost connectivity |
| `RETRY_WAIT` | Transient error, waiting until `nextRunAt` | No |
| `WAITING_EXTERNAL` | Waiting for approval, callback, or resource condition | No worker needs to be held |
| `SUCCEEDED` | Step success criteria verified and persisted | No |
| `FAILED` | Step ended with an error requiring intervention or no further retries | No |
| `SKIPPED` | Conditional branch did not need to run | No |
| `CANCELED` | Step stopped under cancellation flow | No |

At the job level, you can use `ACCEPTED`, `RUNNING`, `WAITING_APPROVAL`, `CANCEL_REQUESTED`, `SUCCEEDED`, `FAILED`, and `CANCELED`. Job status **must not be derived simplistically** from "one step succeeded": evaluate all required steps, chosen branches, failures, and cancellation state.

**Consistency rule:** transition the job to `SUCCEEDED` only when all steps on required paths meet their success criteria and final checks remain valid. Some `SKIPPED` steps are valid when a workflow takes another branch; a skipped step must not automatically satisfy a dependency expecting `SUCCEEDED` unless the graph explicitly defines it.

## 3. Durable data design: storing intent, dependencies, attempts, and outcomes

A clean design uses a relational database as the **source of truth**. Queues, schedulers, and workers can stop and restart without losing committed state. Condensed PostgreSQL schema example:

~~~sql
CREATE TABLE platform_jobs (
    id                UUID PRIMARY KEY,
    tenant_id         TEXT NOT NULL,
    requester_subject TEXT NOT NULL,
    idempotency_key   TEXT NOT NULL,
    request_hash      TEXT NOT NULL,
    workflow_version  INTEGER NOT NULL,
    status            TEXT NOT NULL,
    request_snapshot  JSONB NOT NULL,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, requester_subject, idempotency_key)
);

CREATE TABLE platform_steps (
    id              UUID PRIMARY KEY,
    job_id          UUID NOT NULL REFERENCES platform_jobs(id),
    step_key        TEXT NOT NULL,
    step_type       TEXT NOT NULL,
    status          TEXT NOT NULL,
    input_snapshot  JSONB NOT NULL,
    output_snapshot JSONB,
    attempts        INTEGER NOT NULL DEFAULT 0,
    next_run_at     TIMESTAMPTZ,
    lease_owner     TEXT,
    lease_expires_at TIMESTAMPTZ,
    fence           BIGINT NOT NULL DEFAULT 0,
    error_code      TEXT,
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (job_id, step_key)
);

CREATE TABLE step_dependencies (
    step_id       UUID NOT NULL REFERENCES platform_steps(id),
    predecessor_id UUID NOT NULL REFERENCES platform_steps(id),
    PRIMARY KEY (step_id, predecessor_id),
    CHECK (step_id <> predecessor_id)
);

CREATE TABLE outbox_events (
    id           UUID PRIMARY KEY,
    job_id       UUID NOT NULL REFERENCES platform_jobs(id),
    event_type   TEXT NOT NULL,
    payload      JSONB NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ
);
~~~

This is an **illustrative schema**, not a production-ready migration. Production requires state check constraints/enums, indexes on `READY` steps and `next_run_at`, retention/partitioning, attempt history, foreign-key/same-`job_id` enforcement in the dependency table, and data access controls. DAG cycle detection should happen at workflow compilation/instantiation time, not via a simple `CHECK` constraint.

### Why is each field group needed?

- `workflow_version` and `request_snapshot` capture the approved plan at job creation. Future template or workflow code changes must not silently rewrite steps of in-flight jobs.
- `step_key` is a stable business identifier (`repo`, `pipeline`, `deploy`) scoped to the job. Never use array index as a durable identifier.
- `input_snapshot` holds normalized inputs sufficient to reproduce the step. Store only references to secrets—never embed tokens or passwords in the table.
- `output_snapshot` holds results needed by downstream steps, such as `repository_id`, `namespace`, `deployment_ref`. Apply authorization and limit sensitive fields.
- `lease_owner`, `lease_expires_at`, and `fence` support worker claims and prevent stale-lease workers from overwriting state.
- `attempts`, `next_run_at`, `error_code` support retries, error visibility, and alerting.
- `outbox_events` enables dispatching queue signals without depending on the API/worker staying alive after commit.

Event sourcing can be chosen instead of current-state tables, but requires state reconstruction, duplicate-event handling, event schema versioning, and snapshots. **Durable storage guarantees progress recording**, not that every external effect executes exactly once.

### Persist the entire graph upfront or expand dynamically?

- **Static DAG:** persist all steps and dependencies in the job-creation transaction. Easy to validate, report progress on, and compare across versions.
- **Dynamic DAG:** steps may be added after a step returns results, such as creating scan steps per discovered image. DAG expansion must be committed **atomically**, guarded against duplicate creation, checked for cycles, and versioned.
- **Conditional branches:** branching decisions are persisted as historical data rather than re-evaluated arbitrarily on every restart if doing so could alter an approved path.

A useful principle: any decision changing job structure must be **committed before** the scheduler can dispatch new steps.

## 4. Performing atomic state transitions

Suppose a worker finishes `D` (CI setup). When recording `D=SUCCEEDED`, the scheduler must check whether `F` now has all three predecessors `C`, `D`, and `E`. If updating step state and emitting the message are two unlinked operations, a crash in between can drop the notification or violate ordering.

The design uses a **database transaction** for state transitions and a **transactional outbox** to emit signals:

~~~mermaid
sequenceDiagram
    participant W as Worker step D
    participant DB as Job/step store
    participant Relay as Outbox relay
    participant Q as Queue
    participant S as Scheduler/worker step F

    W->>DB: Begin transaction, verify lease and fence
    W->>DB: D = SUCCEEDED, save pipelineId
    W->>DB: Check all deps(F) succeeded
    W->>DB: If met: F BLOCKED -> READY, insert outbox
    W->>DB: Commit
    DB-->>Relay: Unpublished events
    Relay->>Q: Publish StepReady(F)
    Q->>S: Deliver jobId, stepKey
    S->>DB: Claim F conditionally on READY + version
    DB-->>S: Lease/fencing token if claim succeeded
~~~

In the database, "check all dependencies and transition `BLOCKED → READY`" requires **proper concurrency control**. Two workers can finish `C` and `E` simultaneously. Lock the job or target step row, use appropriate transaction isolation, or serialize scheduling per job. Avoid separate check-then-write outside a transaction.

Pseudocode for the step-completion transaction:

~~~python
async def finish_step(job_id, step_key, lease_fence, output):
    async with db.transaction() as tx:
        changed = await tx.mark_succeeded_if_running_and_fenced(
            job_id=job_id,
            step_key=step_key,
            fence=lease_fence,
            output=output,
        )
        if not changed:
            return "STALE_OR_DUPLICATE_RESULT"

        newly_ready = await tx.unlock_successors_if_all_deps_succeeded(
            job_id=job_id,
            completed_step=step_key,
        )
        for step in newly_ready:
            await tx.add_outbox_event(
                kind="StepReady",
                job_id=job_id,
                step_key=step.key,
            )

        if await tx.all_required_steps_succeeded(job_id):
            await tx.mark_job_succeeded(job_id)
            await tx.add_outbox_event(kind="JobSucceeded", job_id=job_id)

    return "COMMITTED"
~~~

These functions are **illustrative adapters**; marking a job succeeded must also verify final conditions and cancellation status inside the same transaction. `StepReady` may be published multiple times when the relay retries, so consumers must claim conditionally against state/lease in the database. **Messages grant permission to attempt work; the database decides who has authority to execute.**

### Commit and acknowledgment rules

1. Confirm the actual side effect meets the step's success criteria.
2. Commit `step=SUCCEEDED`, output, and successor transitions in a single transaction.
3. Publish from the outbox; messages may be delivered multiple times.
4. Acknowledge the message only after durably persisting the outcome or retry/stop decision.

If using a full-featured workflow engine, the engine provides equivalent persistence, timers, and step transitions. External activities still require the same idempotency and failure-handling contracts.

## 5. Scheduler and workers: claiming work without uncontrolled duplicates

The scheduler picks `READY` steps that are due, applies quotas and concurrency limits, and emits signals. Some systems push events directly through a queue; others scan `READY` rows to recover missed events. Either approach needs a single source of truth.

### Conditional claims and leases

One implementation uses `UPDATE ... WHERE status='READY' ... RETURNING` or selects rows with `SELECT ... FOR UPDATE SKIP LOCKED` inside a transaction and updates the lease. Transaction/locking semantics must match the specific database.

~~~sql
-- PostgreSQL example for a step with a known id.
UPDATE platform_steps
SET status = 'RUNNING',
    lease_owner = :worker_id,
    lease_expires_at = now() + interval '2 minutes',
    fence = fence + 1,
    attempts = attempts + 1,
    updated_at = now()
WHERE id = :step_id
  AND status = 'READY'
  AND (next_run_at IS NULL OR next_run_at <= now())
RETURNING job_id, step_key, input_snapshot, fence;
~~~

If zero rows are returned, the message was a duplicate, the step is not `READY`, or another worker claimed it. Long-running work needs lease renewal; recovery processes may re-claim only after lease expiration and appropriate precondition checks. Increment `fence` on every ownership transfer.

### What fencing tokens protect—and what they do not

Suppose worker `W1` loses connectivity and its lease expires. Worker `W2` claims the step with `fence=12`. Later `W1` wakes up and tries to write its result with `fence=11`. The conditional update `WHERE fence=11` fails, preventing `W1` from overwriting **job-store state**.

However, database fencing **does not stop** `W1` from calling the Kubernetes API or creating a repository. Target systems need their own protections: resource locks/versions, supported idempotency keys, resource versions, owner markers, or serialization by `(tenant, service, environment)`. For operations without target-side fencing, accept the risk of overlap and design steps to **inspect actual state** before acting.

### Workers are not the sole keepers of state

Pseudocode for executing a step:

~~~python
async def run_step(message):
    ref = parse_message(message)  # Only jobId/stepKey/schemaVersion.
    claim = await job_store.claim_if_ready(ref.job_id, ref.step_key)
    if claim is None:
        return  # Already claimed, completed, or stale message.

    try:
        await policy.authorize_execution(
            requester=claim.job.requester,
            tenant=claim.job.tenant,
            step_type=claim.step.type,
            target=claim.step.input.target,
        )
        result = await activity_runner.ensure_effect(
            step_type=claim.step.type,
            input=claim.step.input,
            operation_key=f"{claim.job.id}:{claim.step.key}",
            deadline=claim.step.deadline,
        )
        await job_store.finish_step_if_fenced(
            claim.job.id, claim.step.key, claim.fence, result
        )
    except RetryableError as err:
        await job_store.schedule_retry_if_fenced(
            claim.job.id, claim.step.key, claim.fence, err.safe_code
        )
    except (PolicyDenied, InvalidInput) as err:
        await job_store.fail_step_if_fenced(
            claim.job.id, claim.step.key, claim.fence, err.safe_code
        )
~~~

These functions are **pseudocode**, not a concrete SDK. Workers must use least-privilege workload identities tailored to each activity type; never retain user infrastructure credentials or run arbitrary commands taken directly from payloads.

## 6. Side effects and the "done before committed" problem

The most important real-world failure mode:

1. A worker calls the API to create a repository.
2. The Git provider **creates** the repository successfully.
3. The worker is killed before writing `B=SUCCEEDED` and `repository_id`.
4. After the lease expires, another worker retries `B`.

If the activity blindly calls "Create repository" again, the IDP may create two repositories or hit a name-collision error. The right goal is **safe repeatable execution**, not promising exactly-once across systems without a shared transaction.

### The `ensure` pattern instead of blind `create`

~~~python
async def ensure_repository(service_id, template_version, operation_key):
    existing = await git_provider.find_repository_by_service_id(service_id)
    if existing:
        validate_owner_and_template_policy(existing, service_id)
        return {"repository_id": existing.id, "url": existing.url}

    try:
        created = await git_provider.create_from_template(
            service_id=service_id,
            template_version=template_version,
            request_key=operation_key,  # Use only if provider supports it.
        )
        return {"repository_id": created.id, "url": created.url}
    except AlreadyExists:
        existing = await git_provider.find_repository_by_service_id(service_id)
        if not existing:
            raise RetryableError("REPOSITORY_VISIBILITY_DELAY")
        validate_owner_and_template_policy(existing, service_id)
        return {"repository_id": existing.id, "url": existing.url}
~~~

If the provider lacks idempotency keys and find-then-create is non-atomic, a race condition remains; enforce **unique resource naming/identifiers with provider-side constraints** or serialize by `service_id`. When a step has an uncertain outcome after a timeout, the worker must **re-observe the resource** before retrying.

| Side effect | Duplication mitigation | Completion verification criteria |
| --- | --- | --- |
| Create repository | Fixed service ID, lookup with owner check, handle `AlreadyExists` | Repository belongs to the right service/template policy |
| Register catalog | Upsert by service ID or resource version | Entity exists and reflects approved owner/metadata |
| Create namespace | Stable desired resource name, create-or-patch | Namespace and quota match target configuration |
| Deploy image | Immutable digest, compare-and-set/resource version | Deployment has observed the desired image |
| Send email | Delivery idempotency key if supported, sent-marker table | Delivery recorded; accept provider deduplication limits |
| Provision database | Stable provider request ID, lookup existing resource | DB matches owner, tier, region, and ready state |

Never store full responses containing tokens or credentials in `output_snapshot`. Store non-sensitive references and use a secret manager or workload identity to retrieve credentials when needed.

## 7. Handling approvals, callbacks, and long-waiting conditions

Never keep a worker running for 48 hours just waiting for a team lead's approval. When hitting a wait step, the workflow records **`WAITING_EXTERNAL` with wakeup criteria, correlation ID, and deadline**, then returns the worker to the pool.

Example production database provisioning step:

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    actor Approver as Approver
    participant API as IDP API
    participant Store as Durable job store
    participant Scheduler as Scheduler
    participant Worker as Least-privilege worker

    Dev->>API: POST /database-requests
    API->>Store: Save job, DAG, approval step
    API-->>Dev: 202 Accepted + operationId
    Worker->>Store: Approval step = WAITING_EXTERNAL
    Approver->>API: Approve request
    API->>API: Authenticate identity, policy, request/version
    API->>Store: Transaction: record approval + wake step
    Store-->>Scheduler: Outbox ApprovalRecorded
    Scheduler->>Worker: Run DB provisioning step once deps met
    Worker->>API: Recheck permission/approval before acting
    Worker->>Store: Persist result durably
    API-->>Dev: GET /operations/{id} to track
~~~

Key design requirements:

- **Early signals:** if a callback arrives before the step is marked `WAITING_EXTERNAL`, persist the event with its correlation key and apply it once the wait state appears. Never drop signals just because no worker is waiting yet.
- **Duplicate or late signals:** record `event_id` with a unique constraint, verify workflow/job version and current state; one approval must not wake the step twice.
- **Authentication and authorization:** knowing `operationId` does not grant approval rights; verify signer identity and team/service/environment scope.
- **Recoverable timeouts:** store `deadline_at` in the database/engine so the scheduler handles expirations across restarts; never rely solely on in-memory timers.
- **Policy changes while waiting:** recheck approval validity, requester permissions, and policy immediately before privileged actions.
- **No hanging resources:** external waits have deadlines and clear escalation or terminal-failure paths.

Even with a workflow engine offering persistent signals and timers, the same authentication, idempotency, timeout, and versioning principles apply.

## 8. Retries, timeouts, and cascading failures across dependencies

Each step should declare an explicit **retry policy** matched to its operation type rather than sharing one attempt count across the whole DAG.

Example:

~~~yaml
steps:
  - key: repo
    type: ensure_repository
    dependsOn: [validate]
    timeout: 90s
    retry:
      maxAttempts: 4
      initialBackoff: 2s
      maxBackoff: 30s
      jitter: true

  - key: await_deployment_ready
    type: await_condition
    dependsOn: [deploy]
    timeout: 15m
    retry:
      maxAttempts: 1
    waiting:
      condition: DeploymentReady
      deadline: 15m
~~~

This is **illustrative workflow syntax**, not a claim that any specific tool natively parses this YAML. Per-attempt `timeout` and overall step `deadline` can be two separate concepts. For callbacks/waiting, timeouts should be backed by durable timestamps rather than sleeping a process.

| Case | Handling | Impact on dependent steps |
| --- | --- | --- |
| Network error to Git provider | Retry with backoff and jitter | Next step remains `BLOCKED` |
| `429 Too Many Requests` | Respect `Retry-After` if present, shared rate limits | Avoid running many steps that amplify load |
| Invalid template input | `FAILED` with stable error code | Do not unlock dependent steps |
| User loses resource-creation permission | Reject at execution time, audit with reason code | Do not unlock privileged steps |
| Deploy API times out after receiving command | Observe target state before retrying | Transition to success only with evidence |
| Approval wait expires | `FAILED`/`EXPIRED` per contract, notify | Downstream steps must not execute |
| Worker dies after side effect | Lease expires, re-claim, run `ensure_*` | Unlock successors only after verification |
| One parallel branch fails permanently | Decide fail-fast vs. wait for in-flight branches safely | Join steps remain blocked; job records reason |

### Failure propagation must be explicit

When `D` fails permanently, `F` cannot run. There are three distinct business choices:

- **Fail-fast:** mark the job failed, stop launching new steps, and signal running steps to stop at a safe checkpoint.
- **Collect failures:** allow remaining independent branches to finish and aggregate errors, suited for fan-out reporting tasks.
- **Partial success:** if the product permits a created repository to remain usable even if pipeline setup failed, surface `PARTIAL` with concrete resume/fix actions; never label it onboarding complete.

Do not automatically mark all `BLOCKED` steps as `FAILED` as if they ran and errored: use a code like **`BLOCKED_BY_DEPENDENCY`** or `SKIPPED` with a clear reason showing they never ran.

### Retries are not compensation

Suppose namespace creation succeeded, then deployment failed. Retrying deployment attempts **the same intent** again; compensation handles already-created side effects when the overall business flow cannot continue, such as cleaning up the newly created namespace. Compensation can itself be another DAG with its own permissions, idempotency, and audit:

~~~mermaid
flowchart TD
    X["B. Repository succeeded"] --> Y["E. Namespace succeeded"]
    Y --> Z["F. Deploy permanently failed"]
    Z --> P{"Cleanup policy?"}
    P -->|Keep to fix| R["PARTIAL: keep resources, guide remediation"]
    P -->|Allowed to clean up| C["Compensation: clean up allowed resources"]
    C --> V["Verify cleanup + write audit"]
~~~

**Data warning:** never delete a database or repository containing user data just for a "clean rollback" without explicit policy and consent. Some effects are irreversible; status must accurately reflect what remains.

## 9. Canceling jobs and modifying in-flight requests

A `Cancel` command cannot necessarily abort an API call already sent. The IDP needs **controlled cancellation**:

1. The API verifies cancellation permission and records `CANCEL_REQUESTED` with actor and timestamp.
2. The scheduler stops unlocking new steps; `BLOCKED`, `READY`, or `WAITING_EXTERNAL` steps can transition to `CANCELED` per policy.
3. Running workers check cancellation at checkpoints; if an external call cannot be safely interrupted, wait for its response or reconcile the outcome.
4. Account for what was already created: retain, clean up via compensation, or hand over to the user. Persist a final state faithful to actual side effects.
5. The portal displays any remaining managed resources; never label `CANCELED` as a promise of full rollback.

If a developer changes the image, template, or environment mid-flight, **never silently mutate `request_snapshot` on the running job**. Significant changes should launch a new operation, a new desired-state version, or a workflow branch with recorded transitions—avoiding irreproducible outcomes.

Two concurrent requests on the same `(tenant, service, environment)` also need a concurrency policy: FIFO queuing, "last request wins" with explicit versions, or `409 Conflict`. Without one, a slow older job can overwrite a newer deployment.

## 10. Process recovery and upgrades during active workflows

"Durable" must pass a concrete test: **if all API pods, scheduler pods, and worker pods restart simultaneously right now, can the system determine the next step solely from persisted data?**

A recovery component should handle:

- `RUNNING` steps with expired leases: reconcile external side effects, then retry or re-claim per policy.
- `RETRY_WAIT` steps whose `next_run_at` has arrived: transition back to `READY` and emit outbox events.
- `READY` steps whose queue events were lost: republish signals or let the scheduler scan and claim directly.
- `WAITING_EXTERNAL` steps past deadline: end wait, record error or escalate.
- Jobs still `RUNNING` with no active steps and no valid wait condition: flag anomaly and alert to prevent "orphan" jobs.
- Unpublished outbox events: relay republishes; consumers handle duplicates.

### Fault-recovery flow

~~~mermaid
flowchart LR
    A["Recover from job store"] --> B["Read job/version and graph"]
    B --> C{"Which steps need progress repair?"}
    C --> D["Expired lease → verify side effect"]
    C --> E["Retry due → READY"]
    C --> F["Wait deadline → timeout/escalate"]
    C --> G["READY missing signal → republish"]
    D --> H["Conditional state transition + outbox"]
    E --> H
    F --> H
    G --> H
~~~

Recovery must not become a **second execution path that bypasses policy**, such as a cron script fixing steps with admin rights. Recovery must follow the exact same state machine, privilege constraints, idempotency, and transition conditions as normal execution.

### Versioning workflows, templates, and data

A workflow can remain active for hours while newer software versions deploy. To resume safely, distinguish:

| Version | Why store it? | Risk if omitted |
| --- | --- | --- |
| `workflow_version` | Identifies step structure, activity names, transition semantics | Running jobs reference steps removed from new code |
| `template_version` or commit SHA | Identifies exact template content used | Retries generate a repository from a different template than earlier attempts |
| `policy_decision` and timestamp | Preserves audit of intake/approval decision | Cannot explain why the job was originally admitted |
| Current policy at execution time | Blocks revoked permissions or locked environments | Long-waiting jobs execute operations no longer permitted |
| `schemaVersion` of events and outputs | Allows decoding older messages/snapshots | New consumers fail to parse legacy data |

Two seemingly conflicting requirements must both hold: preserve **original intent data** so jobs remain reproducible, and **re-evaluate mandatory safety checks** before using elevated privileges. Define clear policy rules for mid-flight policy changes: stop, require re-approval, or continue under a verified active grant.

In workflow engines using event-history replay, orchestration code changes may require workflow versioning, patch markers, or backward-compatible workers. In custom DB-backed orchestrators, migrations must keep supporting older `step_type` and output schemas; never remove handlers while active jobs still rely on them.

## 11. Least privilege, tenant isolation, and auditing

Durable state introduces another risk: **a job accepted under a caller's identity executes later under a worker with infrastructure privileges**. Apply three control layers:

- **At intake:** the API authenticates the caller and checks team/service, schema, quota, and template eligibility. `tenant_id` and `requester_subject` must come from verified identity—never trust self-declared payload fields.
- **At step unlock and execution:** the scheduler only dispatches steps valid in the DAG; the worker rechecks policy, approvals, catalog mappings, and target bounds. Repo-creation workers do not need Kubernetes permissions, and `dev` deploy workers do not need `cluster-admin`.
- **At status reads and state mutations:** the API enforces per-operation/tenant read authorization; callbacks/approvals and cancellations require proper authorization. Workers can update only steps for which they hold the active lease/fence and cannot mark arbitrary jobs succeeded.

Never put access tokens, kubeconfigs, database credentials, or webhook secrets into events, step inputs/outputs, or logs. Use a secret manager and workload identity; restrict retention and read access to workflow history, as metadata like repository URLs, resource names, and approvers can also be sensitive.

Minimum audit records should capture **requester**, **service/environment**, **intent version**, **step and attempt**, **policy evaluations**, **approver**, **worker identity**, **result/side-effect references**, and **timestamps**. Propagate `correlation_id`/`operation_id` across the API, outbox, queue, workers, and target systems.

## 12. Designing the status UI and measuring developer experience

Users do not need to know whether internals use a queue or workflow engine. They need answers to: **Was my request accepted? Which step is it on? Why is it blocked? What should I do? Is the result usable yet?**

Illustrative API response:

~~~http
POST /v1/services HTTP/1.1
Authorization: Bearer <user-access-token>
Idempotency-Key: create-billing-api-2026-12-01
Content-Type: application/json

{
  "serviceName": "billing-api",
  "template": "http-service",
  "environment": "dev"
}
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_a82d
Content-Type: application/json

{"operationId":"op_a82d","status":"ACCEPTED"}
~~~

`202 Accepted` must correspond to a **durable intake commit**, such as committed job/outbox rows. It does **not** mean the service is finished provisioning.

Status API:

~~~json
{
  "operationId": "op_a82d",
  "type": "CREATE_SERVICE",
  "serviceName": "billing-api",
  "status": "RUNNING",
  "currentPhase": "Setting up CI",
  "completedRequiredSteps": 4,
  "totalRequiredSteps": 8,
  "steps": [
    {"key": "validate", "status": "SUCCEEDED"},
    {"key": "repository", "status": "SUCCEEDED"},
    {"key": "catalog", "status": "SUCCEEDED"},
    {"key": "namespace", "status": "SUCCEEDED"},
    {"key": "pipeline", "status": "RETRY_WAIT", "reasonCode": "PROVIDER_RATE_LIMIT"},
    {"key": "deploy", "status": "BLOCKED", "blockedBy": ["pipeline"]},
    {"key": "verify_ready", "status": "BLOCKED", "blockedBy": ["deploy"]},
    {"key": "complete", "status": "BLOCKED", "blockedBy": ["verify_ready"]}
  ],
  "nextAction": "Automatic retry scheduled",
  "links": {"self": "/v1/operations/op_a82d"}
}
~~~

This is an **illustrative contract**, not a fixed standard. Completed step counts help orient users but do **not necessarily** reflect percentage of time remaining; a deploy step can take longer than every other step combined. In dynamic DAGs, total step counts can also change; portals should prioritize step names, wait reasons, retry times, and next actions over misleading percentages.

### Layered metrics

| Measurement layer | Useful metrics | Question answered |
| --- | --- | --- |
| Intake | `request_accept_latency`, valid rejection rate | Do developers get fast, clear responses? |
| Orchestration | `ready_queue_age`, long-`BLOCKED` step count, oldest job age | Are eligible steps sitting unclaimed? |
| Execution | Attempt duration, retry count, lease expiry, error codes | Are failures in workers, infrastructure, or providers? |
| Dependency waits | `dependency_wait_seconds` per step, approval wait time | Which step lengthens onboarding most? |
| Recovery | Outbox lag, orphan jobs, duplicate events ignored | Are restarts and duplicate events handled properly? |
| Product | Time-to-first-deploy, success rate, manual intervention | Is self-service genuinely saving developer time? |

Experience-driven SLOs might look like: "95% of valid service creation requests complete without tickets" or "95% of `READY` steps are claimed within 30 seconds under normal load." These numbers are **illustrative target-setting examples**, and must be derived from real measurements and platform commitments.

Watch the **critical path** closely: adding workers to branch `E` will not reduce total duration if `D` is always the bottleneck before `F`. With a DAG, measuring per-step duration and dependency wait time directs platform investment to the real bottleneck.

## 13. Pre-release verification scenarios

Instead of only testing "Create service succeeds," build scenarios that break state-recording boundaries. Expected results are consistent state, no privilege escalation, and clear recovery.

| Test scenario | Required behavior |
| --- | --- |
| API dies right after job-creation commit | Job remains queryable; outbox is republished |
| Two workers receive `StepReady(B)` simultaneously | At most one valid lease; stale fence cannot commit results |
| `B` creates repo, then worker dies before commit | Next attempt detects existing repo with matching owner and records output |
| `C` and `E` finish simultaneously | `F` transitions to `READY` only after `D` also succeeds |
| Queue drops `StepReady(F)` signal | Scheduler/recovery re-emits from durable state |
| Worker loses lease and late result arrives | Does not overwrite results from the worker holding the new lease |
| Approval callback arrives before wait step | Event is persisted, authenticated, and processed once semantically |
| Duplicate or expired approval | Does not unlock twice; does not execute when no longer valid |
| `D` fails permanently | `F` has not run; job clearly surfaces failed step and next action |
| Job canceled during deploy | No new steps dispatched; actual resource state still reflected |
| Two jobs modify the same service/environment | Older job cannot overwrite newer config violating concurrency rules |
| Engine upgraded while workflow is waiting | Old job resumes under compatible version/handlers |
| Tenant A guesses Tenant B's operation ID | API denies reading, modifying, and approving unauthorized jobs |
| Worker's Kubernetes permissions reduced | Step stops with proper error code; no silent privilege escalation or infinite retry |

### Production readiness checklist

1. **Clear success criteria:** each step has verifiable completion conditions, outputs, and an owner.
2. **Valid DAG:** acyclic, accurate dependencies, conditional branch states persisted.
3. **Explicit durability:** requests, steps, dependencies, attempts, outcomes, and outbox committed at clean transaction boundaries.
4. **Safe concurrency:** conditional claims, leases/fencing, idempotency, and same-resource concurrency control.
5. **Failure exits:** bounded retries, deadlines, error classification, compensation, and manual intervention paths.
6. **Durable long waits:** approvals/signals/timers persisted, authenticated, and re-awakened after restarts.
7. **Timely authorization:** policy rechecked before privileged side effects; workers use least-privilege identities.
8. **Observability:** portal/CLI show progress, blocked steps, error codes, and results; logs/audits carry correlation IDs.
9. **Safe upgrades:** workflow/template/schema versions and backward-compatible resumption defined.
10. **Tested recovery:** crash, duplicate, timeout, lost-signal, and stale-lease tests pass cleanly.

## 14. Self-assessment

**Question 1.** In the sample graph, `C` and `E` succeeded while `D` is waiting to retry. Can `F` run yet?  
**Answer:** Not yet. `F` depends on **all** of `C`, `D`, and `E`; `D` must be verified succeeded before unlocking `F`.

**Question 2.** Why is committing `step=SUCCEEDED` and publishing `StepReady` as two independent operations risky?  
**Answer:** The process can crash in between, leaving the job stuck without a signal. Use a single transaction for state and outbox so the relay can republish safely.

**Question 3.** A worker acquires a new lease with `fence=12`. Can an older worker with `fence=11` accidentally create another repository?  
**Answer:** Yes, if the target system lacks idempotency or corresponding fencing. The job-store fence only blocks stale state writes; activities must guard and verify external effects.

**Question 4.** An approval takes 2 days; should a worker stay in `RUNNING` the whole time?  
**Answer:** No. Persist `WAITING_EXTERNAL`, correlation/deadline, and a signal handler, then return the worker to the pool; verify authorization on signal intake and before privileged execution.

**Question 5.** If namespace creation succeeded but deployment failed, can the portal show the job as fully rolled back once the user clicks Cancel?  
**Answer:** Only when cleanup/compensation has actually completed and been verified. Otherwise, clearly report which namespace or resources still exist.

## Takeaways

**Dependencies determine when a step may run; durable state determines how far the system got after a failure.** For reliable self-service, an IDP must store the DAG and step transitions as recoverable data, commit state and outbox transactionally, apply leases and idempotency to activities, verify permissions at execution time, and surface meaningful progress to developers. The ultimate goal is not merely running tasks, but completing a golden path **in the right order, within policy, without uncontrolled duplicate effects, and with an explainable outcome**.
