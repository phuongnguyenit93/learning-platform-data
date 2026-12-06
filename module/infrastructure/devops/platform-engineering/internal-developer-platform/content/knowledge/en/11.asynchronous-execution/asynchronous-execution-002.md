# Choosing a Queue, Workflow Engine, or Reconciliation Controller by Problem Type

In an **Internal Developer Platform (IDP)**, a **Create service**, **Provision database**, or **Deploy** button on the self-service portal can trigger many background tasks: creating a repository from a template, checking policies, provisioning resources, configuring pipelines, deploying applications, and waiting for target systems to converge. Because these tasks can be long-running, fail, or need retries, an IDP needs asynchronous execution mechanisms.

Within the **`DEVOPS_INTERNAL_DEVELOPER_PLATFORM`** module, the goal is not merely choosing a job-execution technology. An IDP is an **internal product**: developers must know where their request stands, when action is needed, how reliable the outcome is, and who is responsible when the system drifts out of state. The chosen model must align with the service catalog, templates, self-service API, policy guardrails, platform operations, and developer experience metrics.

Three tools are commonly considered:

- **Queue and workers (queue + worker):** transmit signals that work needs to be done, distribute load, and run relatively independent tasks.
- **Workflow engine:** manage multi-step processes, wait states, retries, timeouts, and recoverable execution history.
- **Reconciliation controller:** continuously compare **desired state** against **observed state**, then take action to close the gap.

**These three models are not mutually exclusive.** An IDP can use a queue to emit events, a workflow engine to orchestrate service onboarding, and a controller to maintain resources after creation. Making the right choice starts by identifying *the problem type and the source of truth for state* before picking a product or library.

## 1. Three questions that determine the model

Consider three requests that look similar in the UI:

1. **"Scan an image after build."** Each image digest triggers a security scan job. More workers can be added to scan many images in parallel. If a scan fails transiently, it can be retried; once results arrive, the job finishes.
2. **"Create a new service for a team."** Creating a repository, setting up CI, requesting production database approval, provisioning resources, and waiting for confirmation can span hours or days. Steps have dependencies, and the system must remember which steps finished.
3. **"Keep the application at 3 replicas with standard configuration."** After the target configuration is saved, resources may be deleted or edited manually. The system must detect and fix drift throughout the application's lifecycle, not just at request intake time.

The first case leans toward a **queue**, the second toward a **workflow**, and the third toward a **controller**. The core distinction is whether the work aims to **complete once**, **progress through a stateful sequence of steps**, or **maintain an invariant over time**.

| Criterion | Queue + worker | Workflow engine | Reconciliation controller |
| --- | --- | --- | --- |
| Core question | "Who will process this task?" | "Which step is the process on, and how should it continue?" | "Does reality match the desired state yet?" |
| Central data | Job/event and outcome | Workflow instance, step history, timers/signals | Desired state, observed state, convergence conditions |
| Best-fit workload | Independent, retryable, high-throughput | Multi-step, dependent, long-waiting, approvals | Long-lived resources needing drift correction |
| Trigger | Message, outbox event, schedule | Request, event/signal, schedule/timer | Desired state change, event/watch, resync |
| After "completion" | Job ends | Workflow instance ends | Controller keeps reconciling while the resource exists |
| Retries | In worker/broker or job store | Per step/activity with policy | Requeue or next reconciliation pass |
| Progress state | Custom job state machine | Engine stores execution history | `status`/conditions reflect convergence level |
| Watch out for | At-least-once, duplicates, DLQ, ordering | Versioning, long history, side effects, compensation | Idempotency, drift, loops, resource ownership |
| Operational complexity | Usually lower if a broker already exists | Higher due to engine, workers, history, versioning | Higher due to watch/cache, RBAC, CRDs, reconcile loops |
| Poor fit when | Encoding too many waiting steps manually | Only a single simple independent job is needed | There is no desired state to maintain |

This table reflects **design characteristics**, not absolute boundaries. A queue can chain pipelines across multiple jobs, a workflow engine can create Kubernetes resources, and a controller can coordinate multi-step logic. The real question is how much effort it takes to preserve the problem's semantics when failures happen.

## 2. Selecting by lifecycle and source of truth

~~~mermaid
flowchart TD
    A["Start: an IDP self-service capability"] --> B{"Must the resource continuously converge to desired state?"}
    B -->|Yes| C["Choose a reconciliation controller to maintain state"]
    B -->|No| D{"Are there dependent steps, approvals, or long timers?"}
    D -->|Yes| E["Choose a workflow engine for orchestration"]
    D -->|No| F{"Independent, retryable task needing load distribution?"}
    F -->|Yes| G["Choose queue + worker"]
    F -->|No| H["Re-examine problem: is async really needed?"]
    C --> I{"Are onboarding/approval steps needed before creating desired state?"}
    I -->|Yes| J["Combine workflow to create/update desired state; controller maintains it"]
    I -->|No| K["API writes desired state; controller reconciles"]
~~~

Answer four questions before creating a repository or choosing tools:

- **What defines success?** A job returning a one-off result, a process completing, or a resource staying converged?
- **How long can state last?** Seconds/minutes, days waiting for approvers, or the entire service lifecycle?
- **Who is the source of truth?** A job record, workflow history, or a desired-state declaration in Git/CRD/database?
- **What happens when the target changes out-of-band?** Do nothing, trigger a new request, or reconcile automatically?

Duration alone does not decide. A 30-minute image scan still fits a queue if it is independent and safe to rerun. A process waiting 2 days for approval must not hold a worker slot idle the entire time. A Deployment that converges in 15 seconds still needs a controller if the goal is to **keep** that state for months.

## 3. Queue and workers: distributing independent work

### When to choose it?

A queue is a good fit for tasks with **clear inputs and clear outputs**, relatively independent of one another, and retryable under straightforward policies:

- Scanning images by digest; checking licenses or SBOMs after build.
- Generating nightly per-namespace cost reports; syncing a service catalog record.
- Running a pre-approved configuration task whose outcome can be verified.
- Sending job notifications or building artifacts, with appropriate deduplication.

~~~mermaid
sequenceDiagram
    actor Developer
    participant API as Self-service API
    participant DB as Job store / outbox
    participant Queue as Broker
    participant Worker as Least-privilege worker
    participant Target as Target system

    Developer->>API: POST /scans (image digest, idempotency key)
    API->>DB: Transaction: write job + outbox
    API-->>Developer: 202 Accepted + jobId
    DB-->>Queue: Outbox relay publishes jobId
    Queue->>Worker: Deliver jobId
    Worker->>DB: Claim lease, read job
    Worker->>Target: Scan image per policy
    Target-->>Worker: Result
    Worker->>DB: Persist SUCCEEDED / FAILED
    Worker-->>Queue: Ack after durable write
    Developer->>API: GET /jobs/{jobId}
    API->>DB: Read job with authz check
    API-->>Developer: Status and result
~~~

**Note:** a broker typically guarantees message **delivery** under its contract; it does not guarantee external side effects execute exactly once. Application design must account for duplicate deliveries, worker crashes, or target completion before ack. Retry policies must reflect both error category and operation safety.

### Job store and transactional outbox

A solid design keeps the **job store as the source of truth** while the queue carries `jobId` references. The API writes the job and outbox event **in a single transaction** so work is never lost if the API process crashes between writing the database and publishing the message.

~~~sql
BEGIN;

INSERT INTO jobs
  (id, tenant_id, kind, payload, status, request_idempotency_key)
VALUES
  (:job_id, :tenant_id, 'SCAN_IMAGE', :validated_payload,
   'QUEUED', :idempotency_key);

INSERT INTO outbox_events
  (id, job_id, event_type)
VALUES
  (:event_id, :job_id, 'JobRequested');

COMMIT;
~~~

This SQL is illustrative; a real implementation needs a unique constraint scoped by tenant/subject and idempotency key, appropriate transaction isolation, indexes, and cleanup. The relay reads the outbox to publish; if publishing succeeds before the relay marks it sent, the message may reappear, and workers must tolerate that.

Messages should stay minimal:

~~~json
{"schemaVersion": 1, "jobId": "job_scan_73d"}
~~~

Workers fetch normalized data from the job store and validate job type, policy conditions, and tenant permissions before executing. **Never** put user tokens, kubeconfigs, or arbitrary shell commands inside messages.

### Claim, retry, and dead-letter

Workers should *claim* via conditional storage operations and use leases/fencing tokens so multiple workers do not overwrite state concurrently. Pseudocode:

~~~python
async def consume(message):
    ref = parse_versioned_job_reference(message)
    lease = await jobs.try_claim(ref.job_id)
    if not lease:
        return  # Job already completed or another worker holds the lease.

    try:
        job = lease.job
        await policy.recheck(job.requester, job.tenant, job.kind)
        result = await scan_approved_image(job.payload.image_digest)
        await jobs.succeed_if_lease_owner(job.id, lease.token, result)
    except TransientDependencyError as exc:
        await jobs.schedule_retry(job.id, lease.token, exc, backoff=True)
    except (InvalidRequest, PolicyDenied) as exc:
        await jobs.fail_if_lease_owner(job.id, lease.token, exc.safe_code)
~~~

Errors must be classified: transient network errors can retry with exponential backoff and jitter; `POLICY_DENIED`, invalid payloads, or forbidden resources should stop. Jobs exceeding their deadline or attempt limit must move to a terminal state/DLQ with ownership and controlled re-drive. An API call timeout **does not prove** the side effect did not occur; workers must inspect the target system before retrying.

**Queue limits:** if a flow has 12 steps, 3 callbacks, 2 approvals, and compensation logic, wiring multiple queues, state tables, and timers manually turns the application into a homegrown workflow engine. At that point, consider the second model.

## 4. Workflow engine: orchestrating multi-step and long-waiting processes

### When to choose it?

A workflow engine fits when the IDP needs to **remember where a process is**, wait for events, execute dependent steps, retry per step, and recover across worker/process restarts.

A **Create service from template** request might involve:

1. Validating service creation permission for the team and service name.
2. Scaffolding a repository from a standard template.
3. Registering the service catalog entry and owner.
4. Setting up the pipeline or GitOps configuration.
5. Waiting for production database approval, which can take days.
6. Once approved, submitting a resource provisioning request.
7. Waiting for the resource to reach `Ready`.
8. Exposing the repository URL, pipeline, and environment details back to the portal.

Steps have different timeouts and failure modes. A workflow engine separates **orchestration logic** from **side-effect activities**. Activities run on workers with dedicated permissions; workflows must not embed secrets or arbitrary user-supplied API calls.

~~~mermaid
flowchart TD
    S["CreateService workflow"] --> V["Check policy and template"]
    V --> R["Activity: create repository"]
    R --> C["Activity: register catalog"]
    C --> A{"Production DB needs approval?"}
    A -->|Yes| H["Wait for bounded approval signal"]
    A -->|No| P["Activity: submit resource request"]
    H -->|Approved| P
    H -->|Rejected / expired| F["Close workflow, store status and remediation"]
    P --> W["Wait for resource Ready"]
    W --> D["Complete and return access details"]
~~~

### Pseudocode for a durable workflow

The example below is **technology-agnostic pseudocode**. `workflow.call_activity`, `workflow.wait_for_signal`, and `workflow.wait_for_condition` represent capabilities that must be mapped to the chosen engine's API.

~~~python
async def create_service_workflow(request):
    await workflow.call_activity(
        "check_template_and_policy",
        request,
        retry="bounded",
    )

    repository = await workflow.call_activity(
        "ensure_repository_exists",
        {
            "service_id": request.service_id,
            "template_version": request.template_version,
        },
        idempotency_key=f"{request.request_id}:repository",
    )

    await workflow.call_activity(
        "ensure_catalog_record_exists",
        {"service_id": request.service_id, "repo": repository},
        idempotency_key=f"{request.request_id}:catalog",
    )

    if request.needs_production_database:
        approval = await workflow.wait_for_signal(
            "approval_decision",
            timeout="P3D",
        )
        if not approval.is_approved:
            return {"status": "REJECTED"}

        await workflow.call_activity(
            "verify_approval_and_policy",
            {"request_id": request.request_id, "approval": approval},
        )

    resource_id = await workflow.call_activity(
        "submit_managed_resource_request",
        {"service_id": request.service_id},
        idempotency_key=f"{request.request_id}:database",
    )
    await workflow.wait_for_condition(
        resource_id=resource_id,
        status="Ready",
        timeout="PT30M",
    )
    return {"status": "SUCCEEDED", "repository": repository}
~~~

Request inputs use stable identifiers; each activity has a safe way to repeat. Policy and approval validity must be checked **immediately before** high-privilege steps because permissions can change while the workflow waits. Approval signals must authenticate the approver, verify approval authority, and bind to the exact workflow; never accept signals from a caller that only knows the workflow ID.

### Characteristics to understand before adopting

- **Durable progress:** the engine persists enough state/history for execution to resume after restarts. Execution mechanics vary by engine; do not assume a single worker stays continuously running.
- **Timers and signals:** workflows can wait hours/days without holding an HTTP connection or occupying a live worker; signal sources must be authenticated.
- **Per-activity retries:** creating a repository and polling `Ready` can have different timeouts, attempt caps, and compensation logic.
- **History, versioning, and replay:** many engines reconstruct progress from event history; incompatible changes in workflow code can break in-flight instances. You need a versioning, patching/migration, or worker-compatibility strategy.
- **Compensation:** when side effects span multiple systems outside a single transaction, Sagas may be needed. For example, failing to create a pipeline might mark a repository for cleanup, though deleting a repository is not always safe compensation if users have already pushed commits.
- **Cancellation and deadlines:** a cancel request does not erase already succeeded actions. You must define which actions can stop and which states still require reconciliation.

**Common misconception:** "durable workflow" does not mean "every activity is exactly-once". An activity can still rerun if a worker dies at the result-commit boundary. Every external effect must be idempotent, locked by operation key, or detectable as already done.

### When should you avoid a workflow engine?

If every request is an independent scan job with a single output, adding an engine, event history, versioning, and separate runtime can cost more than it returns. Conversely, if the ultimate source of truth is a long-lived declaration like "keep 3 replicas," a one-shot workflow only achieves the initial state and **will not automatically resolve drift after the instance completes**.

## 5. Reconciliation controller: keeping resources converged to desired state

### When to choose it?

A controller fits when the IDP manages a **long-lived resource**, such as:

- `AppService`: a service must keep its namespace, Deployment, Service, policies, and quotas properly configured.
- `ManagedDatabase`: a database must maintain its tier, version, limits, and readiness according to an allowed declaration.
- `PreviewEnvironment`: an ephemeral environment must exist while valid and be cleaned up upon expiration.

A user or workflow writes **desired state**; the controller reads actual state, computes the diff, and acts to converge. When someone manually edits a controller-owned field or deletes a resource, the controller can restore the desired configuration on the next reconciliation pass.

~~~mermaid
flowchart LR
    U["Developer / GitOps / Workflow"] --> S["Desired state: CRD or database"]
    S --> C["Reconcile loop"]
    O["Observed state: K8s / cloud API"] --> C
    C --> P{"Any drift?"}
    P -->|Yes| X["Apply allowed changes idempotently"]
    X --> O
    P -->|No| K["Update status / Ready condition"]
    K --> S
    O -. watch / resync .-> C
~~~

In Kubernetes, this pattern is commonly implemented with **Custom Resource Definitions (CRDs) and controllers/operators**. However, reconciliation is not limited to Kubernetes: a resource-management service backed by a database as the source of truth can run the same reconciliation loop principles.

### Example declarative resource for an IDP

~~~yaml
apiVersion: platform.example.internal/v1alpha1
kind: AppService
metadata:
  name: orders-api
  namespace: team-orders-dev
spec:
  templateVersion: "2.1"
  image: "registry.example.internal/orders-api@sha256:<digest>"
  replicas: 3
  exposure: internal
~~~

This is an **illustrative** CRD, not a built-in Kubernetes resource. The API server only accepts it if the platform has registered the corresponding CRD. Production setups require schema validation, defaulting, and appropriate admission/policy controls, preventing users from bypassing tenant limits.

The controller can write `status` like this:

~~~yaml
status:
  observedGeneration: 7
  conditions:
    - type: Ready
      status: "True"
      reason: DependenciesReady
      message: "Deployment and Service have converged"
      observedGeneration: 7
  observedImage: "registry.example.internal/orders-api@sha256:<digest>"
~~~

`metadata.generation` increments whenever desired state changes; `status.observedGeneration` shows which configuration version the controller has processed. Consumers must compare the **Ready condition and observedGeneration** against the current generation instead of treating an old `Ready=True` as proof the new configuration was deployed.

### Reconciliation loop pattern

~~~python
async def reconcile(key):
    desired = await api.get_app_service(key)
    if desired is None:
        return  # Resource no longer exists, handle cleanup as configured.

    if desired.metadata.deletion_timestamp:
        await cleanup_managed_resources_safely(desired)
        await remove_finalizer_after_cleanup(desired)
        return

    target = validate_and_resolve_owned_target(desired)
    await ensure_namespace_policy(target)
    await ensure_service(target)
    await ensure_deployment(
        target,
        image=desired.spec.image,
        replicas=desired.spec.replicas,
    )

    observed = await observe_managed_resources(target)
    await update_status_conditions(
        desired,
        observed,
        observed_generation=desired.metadata.generation,
    )
~~~

`ensure_*` functions must be **idempotent**: running again with unchanged desired state must not create extra unintended resources. The controller should attach appropriate labels/owner references, follow field-ownership rules, and avoid overwriting fields managed by other controllers.

A controller may be invoked repeatedly, receive duplicate events, read a slightly stale cache, or hit transient network errors. Therefore each reconcile pass must read sufficient current state and be safe to re-run. Watches enable fast reaction; **periodic resyncs or requeues** cover missed events and drift checks at a frequency tuned to avoid overload.

### Finalizers, deletion, and privilege boundaries

When deleting an `AppService`, cleanup policies must decide which resources belong to the IDP and which must be preserved to protect data. **Finalizers** let the controller finish necessary cleanup before the API server removes the CR, but a stuck finalizer can block users from deleting resources. Timeouts, troubleshooting guidance, and clear visibility into blockers are essential.

Controllers are long-running and hold resource-modification rights, so Kubernetes RBAC, namespaces, cloud roles, and network access must be strictly scoped. Admission/policy at desired-state write time blocks dangerous configurations; the controller must still verify tenant boundaries at execution time. A CRD must never become a backdoor letting users ask a privileged controller to create arbitrary objects.

**Common misconception:** controllers do not guarantee instant convergence. Convergence is typically **eventual consistency**. If two actors continuously overwrite the spec, the controller will thrash; if the target system fails persistently, status must clearly report `Progressing`/`Degraded` rather than promising imminent success.

## 6. Decision matrix for IDP capabilities

| Self-service capability | Usually suitable model | Why | Implementation notes |
| --- | --- | --- | --- |
| Scan image after build | **Queue + worker** | Single task, high volume, easy to distribute | Deduplicate by digest, bound retries |
| Generate nightly cost reports | **Queue + worker** with scheduler | Jobs have independent inputs and outputs | Clear data window, control re-runs |
| Initialize repo from template | **Queue** if single-step; **workflow** if paired with CI/catalog/approval | Complexity depends on step count and wait states | Use stable `service_id` to prevent duplicate repos |
| Onboard service: repo → CI → secret policy → environment | **Workflow engine** | Multiple dependent steps, rollback/compensation, progress visibility | Give each activity its own idempotency and retries |
| Wait for production DB approval | **Workflow engine** | Waits for external signal with deadline | Verify approver permissions when signal arrives |
| Maintain Kubernetes Deployment, Service, and policies | **Reconciliation controller** | Long-lived resources subject to post-creation drift | CRD/status, ownership, RBAC, finalizers |
| Maintain managed database configuration | **Controller**, optionally with workflow at initialization | Must keep configuration aligned with desired state | Distinguish safe changes from data-destructive actions |
| Provision preview environment with expiration date | **Controller** for lifecycle/cleanup; **workflow** if onboarding has many steps | Has desired lifecycle and expiration timestamp | Clear TTL, cleanup, and data-retention rules |
| Production deploy requiring approval, canary, and SLO wait | **Workflow** for rollout; **controller** for target state | Has checkpoints/signals plus ongoing post-rollout convergence | Establish a single owner for mutable fields |
| Notify developer when job finishes | **Queue + worker** | Independent fan-out task | Deduplicate sends, never fail the main job |

**Note:** the word "deploy" alone is not enough to decide. *Deploying one version, waiting for the outcome, and finishing* can be a workflow. *Maintaining a service at a declared version over time* requires a controller/GitOps reconciler. A good IDP product can combine both if the ownership contract is explicit.

## 7. Combining the three models without creating two sources of truth

A hybrid model often makes sense for golden paths that have both **an approval process** and **resources to maintain**:

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant API as Portal/API
    participant WF as Workflow engine
    participant Policy as Policy & catalog
    participant Desired as Desired state/CRD
    participant Ctrl as Reconciliation controller
    participant Infra as Kubernetes/Cloud

    Dev->>API: Request new service
    API->>WF: Start workflow with idempotency key
    WF->>Policy: Check permissions and template
    WF-->>Dev: Pending approval status on portal
    Dev->>API: Approval decision from authorized approver
    API->>WF: Authenticated signal
    WF->>Policy: Recheck permissions and validity
    WF->>Desired: Write approved desired state
    Desired-->>Ctrl: Watch / reconcile
    Ctrl->>Infra: Provision/update scoped resources
    Infra-->>Ctrl: Observed state
    Ctrl->>Desired: Status Ready, observedGeneration
    WF->>Desired: Monitor condition for corresponding generation
    Desired-->>WF: Ready and new generation observed
    WF-->>API: Onboarding complete
    API-->>Dev: URL, catalog entry, outcome
~~~

In this example:

- **Workflow engine** owns the onboarding sequence, approvals, deadlines, and the business concept of "completed."
- **Controller** owns deploying/configuring the declared resources, including after onboarding finishes.
- **Desired state** is the source of truth for maintained configuration. The workflow **must not directly patch** the Deployment once ownership belongs to the controller.
- **Queue/outbox** can carry signals like `ServiceRequested`, `ReadyConditionChanged`, or notifications, without replacing durable state records.

Two design mistakes commonly cause conflicts:

1. Workflow and controller **modify the same field** of a Deployment. The workflow rolls out image `A` while the controller sees desired spec `B` and continuously reverts it to `B`. Establish clear ownership: the workflow updates desired state, and the controller executes the infrastructure change.
2. Workflow waits for "`Ready=True`" without checking generation. A condition from a previous version can trick the workflow into declaring success before the newly requested version is applied.

When managing configuration with GitOps, Git can declare desired state while a GitOps controller reconciles down to Kubernetes. You must decide whether the workflow opens a PR and waits for merge or edits a custom resource directly. Avoid two competing update paths lacking ordering and write-permission controls.

## 8. Designing a unified status contract for users

Regardless of the underlying model, the portal and CLI need a consistent contract so users know what is happening. An intake API typically returns:

~~~http
POST /v1/service-requests HTTP/1.1
Authorization: Bearer <user-access-token>
Idempotency-Key: service-orders-a3
Content-Type: application/json

{"serviceName":"orders-api","template":"http-service","environment":"dev"}
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_41e
Content-Type: application/json

{"operationId":"op_41e","status":"ACCEPTED"}
~~~

`202 Accepted` means **the request has been accepted for processing**, not that the resource is ready. Return 202 only after a durable request record or equivalent intake commit exists in the system design.

One status contract can map across all three models:

~~~json
{
  "operationId": "op_41e",
  "serviceId": "orders-api",
  "state": "WAITING_FOR_RESOURCE",
  "phase": "Provisioning",
  "reasonCode": "RESOURCE_NOT_READY",
  "resourceRef": "AppService/team-orders-dev/orders-api",
  "requestedGeneration": 7,
  "links": {
    "self": "/v1/operations/op_41e",
    "resource": "/v1/services/orders-api"
  }
}
~~~

This is an illustrative schema, not a universal standard. Public states should be few, consistent, paired with stable error codes, and never leak secrets. Percentage progress may be added **only if** backed by a meaningful measurement; showing 80% on a branching workflow often misleads users.

Example mapping:

| Portal status | Queue | Workflow | Controller |
| --- | --- | --- | --- |
| `ACCEPTED` / `QUEUED` | Job persisted, awaiting worker | Instance created, awaiting first step | Desired state written, no new observed status yet |
| `RUNNING` | Worker holds lease | Activity executing | `Progressing=True` for current generation |
| `WAITING_FOR_APPROVAL` | Requires custom logic | Waiting for signal with timeout | Not a core controller capability |
| `SUCCEEDED` / `READY` | Job persisted result | Workflow finished successfully | `Ready=True` and `observedGeneration` matches |
| `FAILED` / `DEGRADED` | Job exhausted retries / permanent error | Workflow failed or step blocked | Condition reports non-convergence; may continue reconciling |

For a controller, **`Ready` is the resource state at observation time**, not necessarily a permanent outcome. An API finishing a "create service request" may close the operation when Ready, while the service page continues showing live health and subsequent changes.

APIs reading operations/resources must authorize by **tenant, team, and individual resource**; never treat hard-to-guess IDs as access control. Logs and events must carry a correlation ID linking requests, workflows/jobs, controllers, and infrastructure changes.

## 9. Durability, safety, and privilege controls

### Characteristic failure modes

| Scenario | Queue + worker | Workflow engine | Controller |
| --- | --- | --- | --- |
| Process crashes mid-work | Redeliver and re-claim; verify side effects | Engine recovers progress; activity may still rerun | Reconcile continues on latest observed state |
| Duplicate message/event | Job/idempotency/fencing | Signals/commands need deduplication keys | Reconcile is idempotent; duplicate events are benign |
| Target times out after accepting request | Re-read target before deciding retry | Activity checks outcome before repeating | Next loop compares desired/observed |
| User loses permission while waiting | Worker rechecks before execution | Recheck before privileged activity | Policy on desired-state write plus boundary check on reconcile |
| Two requests modify the same service | Lock/version by service/environment | Serialize or version-control workflows | Resource version/field ownership/generation |
| No workers/controllers running | Queue backlog grows | Workflows wait on workers; activities/timers stall | Drift persists until controller returns |
| Prolonged failure | DLQ, alerts, controlled re-drive | Timeout, escalation, manual-intervention state | Degraded conditions, alerts, backoff requeue |

**No model replaces access control.** The IDP must separate identities for requesters, APIs, workflows/workers, and controllers. When a workflow activity writes a CRD, it should only have permission to create/update that specific resource; the controller holds permission to act on target infrastructure within a scoped namespace/account. For cloud infrastructure, use workload identity and short-lived tokens where possible—never pass credentials through queues or store them in workflow history.

Policies must be evaluated at **execution time** for privileged operations, especially after long approval waits. Retain audit records of requester, approver, template/policy versions, target resource, approval decision, and outcome—without logging secrets. Workflow history and custom resource status can also contain sensitive data and must have appropriate read permissions and retention.

### Choosing retry behavior by failure nature

- **Transient failures:** network blips, target API `429`, or `5xx` can retry with backoff, jitter, and deadlines.
- **Permanent or policy failures:** missing permissions, invalid schema, or expired approvals should stop or transition to an intervention state—never retry endlessly.
- **Irreversible effects:** deleting databases, sending emails, or creating billable accounts require confirmation steps, idempotency keys, and explicit compensation plans where allowed.
- **Continuous drift:** controllers keep converging when safe; if a resource is locked or paused by an operator, surface `Paused`/`Degraded` with a reason rather than creating a loop that unexpectedly clobbers manual fixes.

Enforce per-tenant quotas, per-target concurrency limits, circuit breakers where appropriate, and job/workflow age limits. Prevent a burst creating thousands of environments from saturating infrastructure APIs and impacting other teams.

## 10. Operational cost and measuring developer experience

Choosing the right model is also a decision about **platform complexity**. Operating a queue, workflow engine, or controller requires matching observability, failure handling, and upgrade management.

| Dimension | Queue | Workflow engine | Controller |
| --- | --- | --- | --- |
| Observability | Queue depth, lag, DLQ, retries, job duration | Waiting instances, per-step duration, timeouts/signals | Reconcile duration, error rate, drift, conditions |
| Bottleneck risks | Backlog, hot partitions, under-provisioned workers | Activity worker capacity, history/timer growth | Watch/cache pressure, API rate limits, reconcile loops |
| State storage cost | Job store, broker retention | Workflow history and instance metadata | Desired/observed resources, events, status |
| Upgrade challenges | Message schemas, producer/consumer compatibility | Workflow versioning for long-lived instances | CRD schema conversion, controller/field ownership |
| Developer experience | Start time and job outcome | Which step is running/waiting, who must approve | Current convergence level and why not Ready |

Metrics worth tracking across the IDP product:

- **Time to first useful result:** from service creation request until the developer has a working repository, pipeline, or URL.
- **Queue wait / workflow wait / reconcile latency:** break down waiting times to fix the real bottleneck.
- **Self-service success rate:** percentage of valid requests completing without manual intervention.
- **Policy-denied and manual-intervention rates:** distinguish valid policy rejections from unclear process failures.
- **Drift and convergence:** percentage of Ready resources, drift age, and recovery time.
- **Developer feedback:** request cancellation reasons, clarity of statuses/errors, ticket deflection rate.

SLOs must match task types and realistic expectations. An *illustrative* example for discussion might set "95% of image scan jobs start within 1 minute" and "95% of valid `AppService` instances reach `Ready` within 5 minutes under normal infrastructure conditions." These are **not** default tool thresholds; tune them to volume, quotas, environment tier, and measured baselines.

## 11. Pre-implementation decision checklist

Use these questions when designing a new self-service capability:

| Question | If the answer is… | Design implication |
| --- | --- | --- |
| Does the task run once and finish? | Yes; easily repeatable without complex wait steps | Start with queue + worker |
| Must multiple steps remember progress? | Yes; needs to wait for callbacks/approvals/timers | Workflow engine is the primary candidate |
| Is there desired state to maintain long-term? | Yes; needs automatic drift remediation | Controller/reconciler is the primary candidate |
| Both approvals and long-lived resource maintenance? | Yes | Workflow sets desired state; controller maintains it |
| Can multiple requests modify the same resource? | Yes | Define resource ownership and concurrency/versioning upfront |
| Are external effects safe to repeat? | Not yet | Design idempotency/reconciliation before scaling workers |
| What status do users need to see? | Step progress vs. current convergence | Align API status with the actual execution model |
| Who operates stuck jobs/controllers? | Unclear | Add alerts, runbooks, and controlled re-drive or unstick procedures |

**Rule against unnecessary complexity:** start with the simplest mechanism that satisfies the exact semantics. For instance, if there is only one independent activity, a queue + job store suffices for v1; introduce workflows when genuine multi-step waits and dependencies emerge. When long-term state maintenance is needed, give ownership to a proper controller instead of running a cron job that "redeploys everything" without desired state and convergence conditions.

### Scenario exercise: "Create preview environment"

The portal has a **Create preview** button. The system must prepare a temporary namespace, deploy an approved image, expose a URL, self-heal if a Pod is deleted, and delete the environment after 48 hours. Occasionally, approval is required when exceeding quota.

A sound design:

1. The API receives the request, authenticates the team, checks quota, and writes a durable operation.
2. **Workflow** handles the approval branch if quota is exceeded, enforces a pre-defined timeout, and tracks the environment creation request.
3. The workflow (or API when no workflow is needed) creates a **`PreviewEnvironment`** declaration containing the image digest, owner, `expiresAt`, and approved limits.
4. **Controller** provisions the permitted Kubernetes resources and reports `Ready/Degraded` with `observedGeneration`; it also ensures the environment returns to desired state if drift occurs.
5. Upon expiration, the controller executes cleanup per data policy and completes deletion; the portal reflects true state. A **queue** can send expiration-warning or deletion notifications with deduplication against duplicate sends.

If the system only needed to run a one-off creation script and forget it, a queue could create initial resources but would fail the requirements for **self-healing drift and lifecycle management through expiration**. Using a workflow with a 48-hour delete timer without a controller would still require adding drift detection, cleanup on workflow failure, and orphan-resource prevention. The choice depends on the IDP's actual operational obligations.

### Self-check

**Question 1.** An image scan task takes 40 minutes and is safe to rerun. Is a workflow engine mandatory just because it runs long?  
**Answer:** No. Duration alone is insufficient; a queue with workers, deadlines, retries, and a state store can fit well.

**Question 2.** After a workflow reports database provisioning succeeded, what ensures the database configuration is not altered without authorization the next day?  
**Answer:** You need a desired-state source and corresponding reconciliation/drift control; a completed workflow does not continuously maintain configuration.

**Question 3.** A controller sees `Ready=True` after a user upgrades the image. Can the UI immediately report the new deploy succeeded?  
**Answer:** Not yet. You must check that the current condition corresponds to the new `metadata.generation` and observed state.

**Question 4.** A workflow waited three days for approval; the requester's permissions were revoked during that time. Should the resource provisioning activity still run?  
**Answer:** Permissions and approval/policy validity must be rechecked immediately before taking action; if no longer valid, stop or transition to an intervention state per policy.

## Takeaways

- **Queue + worker** solves *distributing and executing work*.
- **Workflow engine** solves *orchestrating multi-step processes and durable waits*.
- **Reconciliation controller** solves *maintaining resources according to desired state*.

IDPs typically layer these models: an API accepts intent, a workflow manages business processes when needed, a controller maintains resources, and a queue carries signals or independent tasks. Design quality is determined by **transparent state and ownership, least privilege, idempotency, recoverability, and developer visibility** far more than by the name of the chosen orchestration product.
