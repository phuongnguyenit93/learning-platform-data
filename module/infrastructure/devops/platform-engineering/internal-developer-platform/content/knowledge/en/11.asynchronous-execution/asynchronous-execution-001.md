# Separating Request Intake from Least-Privilege Execution Workers

In an **Internal Developer Platform (IDP)**, developers expect to create services, request resources, and deploy software through golden paths without opening tickets for the operations team. A **Deploy** button looks simple, but behind it the platform may need to check policies, read the service catalog, update a Kubernetes Deployment, wait for the rollout, and write audit logs. Some steps take minutes, can fail transiently, or need retries.

For the **`DEVOPS_INTERNAL_DEVELOPER_PLATFORM`** module, this lesson focuses on a key design principle of treating the platform as an internal product: **the request-intake component only authenticates, decides whether to accept, and records the job; a separate worker executes the task with the minimum required privileges**. The two components have different lifecycles, service accounts, scaling characteristics, and trust boundaries.

## 1. Why separate these two responsibilities?

Suppose a developer requests a new image deployment of `orders-api` to the `dev` environment. If the HTTP handler directly uses an account with permission to modify multiple namespaces and then waits for the Kubernetes rollout to complete, the system faces several problems at once:

- **Latency and durability:** the request may time out even though the deployment is still running; a dropped connection leaves the user unsure whether to click again.
- **Security boundary:** an API exposed to many users simultaneously holds infrastructure credentials. An input-handling bug or secret leak at the API layer can escalate into resource-modification access.
- **Resilience:** when an API pod restarts, in-memory processing can lose state; client-side retries easily cause duplicate operations.
- **Operability:** slow deployment tasks tie up HTTP resources, making it hard to enforce concurrency limits per team, environment, or request type.

An API returning `202 Accepted` only solves **how HTTP responds**. Reliable asynchronous execution also requires a durable job record, a handoff mechanism, least-privilege workers, observable status, and clear retry rules. Moving existing code into a background thread inside the API process still does not provide these guarantees.

### Responsibility boundaries

| Component | Allowed to do | Should not do |
| --- | --- | --- |
| Intake API (request API) | Authenticate caller, check request authorization, normalize data, apply quotas, create job, and return tracking ID | Hold high-privilege kubeconfig, run `kubectl`, or wait for rollout in the HTTP flow |
| Job store and transactional outbox | Store requests, status, deduplication keys, and events to publish to the queue | Decide on behalf of the caller whether an infrastructure change is permitted |
| Broker / queue | Deliver signals that a job needs processing; support redelivery when a worker fails | Become the source of truth for identity, permissions, or resource configuration content |
| Execution worker | Claim a stored job, re-verify conditions, use a dedicated workload identity to perform one permitted operation type, and update results | Trust message contents implicitly; use a shared admin account for all operations |
| Policy engine / service catalog | Provide approval rules, service → deployment target mappings, and governed configurations | Accept arbitrary target namespaces, clusters, or permissions just because the client put them in the payload |

## 2. Reference architecture

```mermaid
flowchart LR
    D["Developer / CI"] -->|POST request| A
    D -->|GET status| A

    subgraph CP["Control plane: intake"]
        A["API: authn, authz, validation, quota"]
        J[("Job store")]
        O[("Transactional outbox")]
        R["Outbox relay"]
        A -->|Single transaction| J
        A -->|Single transaction| O
        O --> R
        A -->|Read status| J
    end

    R --> Q[("Queue / broker")]

    subgraph EP["Execution plane: limited privilege"]
        W["Worker: claim, recheck, execute"]
        P["Policy + service catalog"]
        T["Target resource: dev namespace"]
        W -->|Verify target and policy| P
        W -->|Workload identity / RBAC| T
    end

    Q -->|job_id| W
    W -->|Status, result, audit| J
```

The critical boundary lies between **receiving requests from users** and **applying changes to infrastructure**. Even when the queue lives on an internal network, the worker must still treat messages as untrusted data and verify everything again before exercising execution privileges.

Not all jobs need the same worker. You can separate workers that deploy to `dev`, workers that create repositories, workers that provision databases, and workers that handle high-privilege requests. Each type is granted permissions tailored strictly to its API, environment, and resource scope.

## 3. How does a request flow through the system?

Suppose a user wants to deploy a new version of `orders-api`:

1. **The user calls the API.** The gateway/API authenticates the user or CI token and extracts `subject`, `team`, and organization from verified identity sources—not from self-declared fields in JSON.
2. **Conditional intake.** The API checks whether the caller is permitted to request a deploy of `orders-api` to `dev`, and validates the image digest, quotas, golden path, and current policies. If approval is needed, the job remains in an awaiting-approval state and is not yet granted execution permission.
3. **Durable persistence.** In a single transaction, the API creates the job with normalized data and writes a `JobRequested` outbox event. This is the intake commit boundary.
4. **Fast response.** The API returns `202 Accepted`, `job_id`, and the status endpoint URL. `Accepted` does not mean the deployment has succeeded.
5. **Signal dispatch.** The outbox relay publishes the event to the queue; it may send duplicates if the relay fails after publishing but before marking the event as sent.
6. **Worker claims execution.** The worker reads `job_id`, acquires a lease via a conditional update, and loads the job from the job store. The message carries no kubeconfig, user access token, or shell commands.
7. **Worker pre-execution checks.** The worker verifies the job type, approval state, current policies, catalog mapping, and target permissions. If the user's permissions were revoked while waiting in the queue, the job can be rejected according to platform policy.
8. **Execute and confirm.** The worker uses its workload identity and scoped Kubernetes permissions to patch the image on the resolved Deployment, monitors the rollout with an explicit deadline, and persists the status and result.
9. **User tracking.** The portal or CLI reads the status, timestamps, safe error messages, and authorized log/audit links; it can display the final notification without holding open the initial HTTP connection.

### A small, clear API contract

Example request sent by a user:

```http
POST /v1/deployments HTTP/1.1
Authorization: Bearer <user-access-token>
Idempotency-Key: deploy-orders-20261201-a17
Content-Type: application/json

{
  "service": "orders-api",
  "environment": "dev",
  "image": "registry.example.com/orders/orders-api@sha256:<digest>"
}
```

`<digest>` stands for a valid image hash; the real API must validate the full digest format and registry policy. Callers **must not** specify `cluster_admin`, `service_account`, `namespace`, or shell commands in the request. The IDP resolves these values from the catalog and governed configuration.

Response when the job is recorded successfully:

```http
HTTP/1.1 202 Accepted
Location: /v1/jobs/job_8f2c
Retry-After: 3
Content-Type: application/json

{
  "jobId": "job_8f2c",
  "status": "QUEUED",
  "links": { "self": "/v1/jobs/job_8f2c" }
}
```

Tracking progress:

```http
GET /v1/jobs/job_8f2c HTTP/1.1
Authorization: Bearer <user-access-token>
```

```json
{
  "jobId": "job_8f2c",
  "operation": "DEPLOY_IMAGE",
  "service": "orders-api",
  "environment": "dev",
  "status": "SUCCEEDED",
  "attempts": 1,
  "result": { "deployment": "orders-api", "observedImage": "sha256:<digest>" },
  "finishedAt": "2026-12-01T09:03:12Z"
}
```

The job-read API must enforce **per-job view authorization**. Knowing a `jobId` must not grant read access to another tenant's job details. With the same `Idempotency-Key` within the same caller scope and payload, the API returns the same job; if the key is reused for a different payload, it returns a conflict error (such as `409 Conflict`).

## 4. Storing jobs and handing off without losing requests

If the API writes to the database and the process crashes right before publishing the message, the job gets stuck unless there is a recovery mechanism. Conversely, publishing first and then failing the database write can cause a worker to receive a job that does not exist. The **transactional outbox** closes this gap when the job store and outbox reside in the same transactional database:

```sql
BEGIN;

INSERT INTO platform_jobs
    (id, tenant_id, requester_subject, operation, payload,
     status, idempotency_key, request_hash)
VALUES
    (:job_id, :tenant_id, :subject, 'DEPLOY_IMAGE', :validated_payload,
     'QUEUED', :idempotency_key, :request_hash);

INSERT INTO outbox_events (id, aggregate_id, event_type, payload)
VALUES (:event_id, :job_id, 'JobRequested', :event_payload);

COMMIT;
```

This SQL illustrates the transactional flow, assuming tables and constraints are already designed. A production implementation also needs a unique key for the idempotency scope, indexes on status/deadline, appropriate transaction isolation, and data access policies. The relay reads unpublished outbox events, publishes them, and marks them sent; missed jobs or unpublished outbox events can be detected and reprocessed.

**Choosing the source of truth:** the job store manages accepted intent and state; the queue only transports a **signal** such as `{ "jobId": "job_8f2c", "schemaVersion": 1 }`. If the queue is wiped, signals can be reconstructed from jobs/outbox. Do not put tokens, passwords, kubeconfigs, or sensitive configuration payloads into the queue; keeping messages minimal also makes schema versioning easier.

If using a queue service with transactions alongside separate storage, verify the exact transactional guarantees of each system. Never assume two writes across two independent systems will always succeed together.

## 5. How is a least-privilege worker designed?

### Separating three identities

| Identity | Role | Appropriate permissions |
| --- | --- | --- |
| **Caller** (`developer`/CI) | Proposes intent; authorized per service and environment | `request deploy` permission scoped by team and service; no direct infrastructure access |
| **API service identity** | Writes jobs, outbox, and reads policies for intake | Read/write access to required control-plane data; no permission to patch Kubernetes Deployments |
| **Worker workload identity** | Executes one specific operation type | Only permissions on the scoped target, short-lived tokens; does not receive caller tokens for reuse |

Workers should be organized by **privilege tier**. For example, a worker deploying to a `dev` namespace only needs `get` and `patch` on a single Deployment; a database provisioning worker has its own credential-granting mechanism; creating a new namespace requires a separate governed administrative flow. Combining everything into a `platform-admin` worker defeats most of the value of separating the execution plane.

### RBAC example for a specific Deployment

Suppose a worker only updates the `orders-api` Deployment in the existing `team-orders-dev` namespace. The Role below provides one layer of privilege restriction on the Kubernetes side:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: deploy-orders-dev
  namespace: team-orders-dev
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: patch-orders-api
  namespace: team-orders-dev
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    resourceNames: ["orders-api"]
    verbs: ["get", "patch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: deploy-orders-dev
  namespace: team-orders-dev
subjects:
  - kind: ServiceAccount
    name: deploy-orders-dev
    namespace: team-orders-dev
roleRef:
  kind: Role
  name: patch-orders-api
  apiGroup: rbac.authorization.k8s.io
```

This Role does **not** allow creating namespaces, reading Secrets, modifying other Deployments, or acting cluster-wide. This is an infrastructure permission example and cannot replace business-level authorization: the worker must still verify that `orders-api` and `dev` are approved targets, and the worker's account should only be used by the workload for the corresponding team/environment.

Depending on the architecture, you can use Kubernetes ServiceAccount tokens projected into the Pod with appropriate expiration/audience or cloud workload identity. You must control Pod-to-ServiceAccount binding, restrict network egress, isolate tenants, avoid untrusted images, and avoid mounting host sockets or shared cluster credentials. RBAC does not restrict all network, container, or application behavior; it only constrains Kubernetes API calls according to the configured permissions.

### Boundaries that must be checked twice

**At intake**, the API checks what operations the user can *request*. **At execution**, the worker checks whether the job is still *permitted to execute*. Rechecking is especially important when a job can wait for minutes or hours: team permissions may be revoked, environments locked, or approvals expired.

Workers must use strongly typed inputs and an allowlist of operations (`DEPLOY_IMAGE`, `PROVISION_DEV_DB`, ...), resolving actual targets from a trusted catalog. Never translate queue payloads directly into shell commands or arbitrary-field Kubernetes manifests. For image deployments, the worker may only be allowed to patch `spec.template.spec.containers[name].image`, and must verify the image digest, allowed registry, and provenance policies.

## 6. Processing logic: claim, verify, execute, confirm

The pseudocode below expresses the responsibility boundaries; `store`, `catalog`, `policy`, and `k8s` are platform adapters, not off-the-shelf libraries:

```python
async def handle_message(message):
    # Queue contains references, not credentials or arbitrary manifests.
    job_id = parse_job_reference(message)

    # Claim via conditional update; one worker receives a lease/fencing token.
    claim = await store.claim_if_runnable(job_id, lease_seconds=120)
    if claim is None:
        return  # Job already finished, currently running, or no longer valid.

    job = claim.job
    try:
        intent = validate_typed_intent(job.operation, job.payload)
        if intent.operation != "DEPLOY_IMAGE":
            raise PermanentError("Unsupported operation for this worker")

        target = await catalog.resolve_target(
            tenant_id=job.tenant_id,
            service=intent.service,
            environment=intent.environment,
        )
        await policy.authorize_execution(
            requester=job.requester_subject,
            tenant_id=job.tenant_id,
            approval=job.approval_record,
            intent=intent,
            target=target,
        )
        validate_immutable_image(intent.image, target.allowed_registries)

        # Kubernetes client uses the worker's workload identity.
        # Adapter only supports updating the image of an allowed Deployment.
        await k8s.deploy_approved_image(
            namespace=target.namespace,
            deployment=target.deployment,
            container=target.container,
            image=intent.image,
            deadline_seconds=90,
        )
        await store.succeed_if_lease_owner(job_id, claim.fencing_token)

    except TemporaryError as exc:
        await store.retry_with_backoff(job_id, claim.fencing_token, exc)
    except (PolicyDenied, PermanentError) as exc:
        await store.fail_if_lease_owner(job_id, claim.fencing_token, exc.safe_code)
```

In a real system, long-running work needs **lease renewal** or checkpointed steps so another worker does not hijack the job while the first worker is still executing. `fencing_token` prevents a worker with an expired lease from overwriting state; for effects outside the database, you still need stale-operation guards (such as checking deployment generation, `resourceVersion`, or serializing per service/environment).

The worker acknowledges (acks) a message only after the outcome or retry decision has been durably persisted. If the worker crashes after Kubernetes accepted the patch but before updating the job, the queue may redeliver; the design must allow **inspecting target state and retrying safely**.

## 7. Idempotency, redelivery, and concurrency coordination

Most real-world queues provide **at-least-once delivery**: messages may arrive multiple times. Therefore **do not assume** "one message = one execution". Distinguish three deduplication layers:

1. **Request idempotency:** an `Idempotency-Key` scoped to tenant/subject and payload hash ensures repeated browser/CLI requests return the same job.
2. **Job claim:** only one worker holds a valid lease at a time; state updates require conditions on version or fencing token.
3. **Side-effect idempotency:** the target operation can be safely repeated, such as applying the same image digest to the same Deployment. Before retrying, the worker reconciles against actual state rather than assuming the prior step did not occur.

Operations like "provision an additional database", "send notification", or "create repository" may **not be naturally idempotent**. In those cases, you need external idempotency keys, fixed resource keys, lookup-existing-resource steps, or appropriate compensation mechanisms. For two deploy jobs with different images targeting the same service/environment, you need ordering rules: locking by `(service, environment)`, desired version, or contention checks; otherwise, an older job can overwrite a newer version.

Example state machine:

```mermaid
stateDiagram-v2
    [*] --> QUEUED: Valid intake
    QUEUED --> RUNNING: Worker claim
    RUNNING --> SUCCEEDED: Result verified
    RUNNING --> RETRY_WAIT: Transient error
    RETRY_WAIT --> RUNNING: Backoff elapsed, re-claim
    RUNNING --> FAILED: Unrecoverable error
    RETRY_WAIT --> FAILED: Retry/deadline exceeded
    QUEUED --> CANCELED: Not started, cancelable
    RUNNING --> CANCEL_REQUESTED: Cancel requested
    CANCEL_REQUESTED --> CANCELED: Safely stopped/reclaimed
    CANCEL_REQUESTED --> SUCCEEDED: Effect already completed
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELED --> [*]
```

State names may vary by platform. The core principles are conditional transitions, preserved audit history, and ensuring a **canceled** state does not implicitly claim infrastructure effects were undone. If Kubernetes already completed the deployment before cancellation, the IDP must reflect the true outcome or run a separate controlled rollback request.

## 8. Which errors should retry, and which should stop?

| Situation | Recommended decision | Reason |
| --- | --- | --- |
| Broker redelivers the same message | Check job/lease and ignore if already completed | Avoid unconditionally running twice |
| Brief Kubernetes API server connection drop | Retry with exponential backoff + jitter | Recoverable error; avoid synchronized load spikes |
| `403 Forbidden` from Kubernetes RBAC | Stop and report permission error, alert ops | Retrying does not grant missing permissions; configuration or policy fix required |
| Caller permissions revoked or approval expired | Stop with `POLICY_DENIED` | Policy state at execution time is no longer satisfied |
| Image digest does not exist or unapproved registry | Stop with `INVALID_ARTIFACT` | Retrying the same payload will not fix bad input |
| Worker hits rollout timeout | Inspect Deployment before deciding to retry | The patch may have succeeded; rollout may continue after timeout |
| Retries or deadline exceeded | Move to terminal failure / monitored dead-letter | Avoid infinite loops while preserving investigation data |

Set **retry limits, total deadlines, concurrency caps, and quotas** per operation type. Separate limits per tenant or environment are required so one team sending many requests does not starve the entire platform. You can apply rate limiting at intake and bulkheads at workers. A dead-letter queue is not a "trash bin": it must have an owner, alerts, root-cause inspection tools, and an idempotency-checked re-drive process.

## 9. Protecting data paths and privileges

Several common mistakes appear even when an architecture already separates the API and queue:

| Mistake | Consequence | Design fix |
| --- | --- | --- |
| Putting user tokens or kubeconfigs in job payloads | Secrets linger in databases, brokers, and logs | Store intent and references; workers obtain short-lived credentials via workload identity |
| Trusting client-supplied `namespace`, `cluster` | Users can point jobs at out-of-scope resources | Catalog maps from allowed service and environment; worker verifies mapping |
| One worker using cluster-admin for all jobs | A single worker bug can impact the entire cluster | Split workers by operation type/tenant or environment; dedicated Kubernetes RBAC and policies |
| Checking permissions only on `POST` | Queued jobs still execute even after permissions change | Recheck policy, approval, and environment lock status right before applying effects |
| Allowing arbitrary `command` or manifests | Turns the self-service API into arbitrary code execution | Strict business-schema API, allowlisted operations and editable fields |
| Returning full exceptions and stdout/stderr to all callers | Leaks internal paths, resource names, or secrets | Stable error codes, safe messages; detailed logs with access control |

Never treat the broker as the final line of defense. Messages can be misrouted, malformed, or replayed. Workers must authenticate broker connections, validate schema/version, load jobs from a trusted source, check tenant permissions, and reject invalid states. If supporting user-supplied webhooks/callbacks, validate allowed endpoints and protect against SSRF; many systems are safer when sending events only to destinations registered through platform configuration.

## 10. Developer experience and observability

Separating workers must not turn workflows into "click a button and wonder what happened". The IDP should provide developers with:

- **Clear job ID and progress:** `QUEUED`, `RUNNING`, `SUCCEEDED`, `FAILED`; while running, show steps like `policy-check`, `patch`, `rollout`.
- **Actionable error messages:** e.g., `IMAGE_NOT_APPROVED` with guidance to use a supported registry, instead of a stack trace.
- **Traceable history and audit:** who requested, tenant/team, service, environment, image digest, applied policy/approval, worker identity, outcome, timestamp; without logging secrets.
- **Self-service recovery:** retry button shown only when safe, links to authorized logs, rollback instructions, or creating a new request if needed.

Propagate `correlation_id` / `trace_id` from the request through the job, outbox, message, worker, and target system. In logs and metrics, use job ID as a trace correlation key; never attach tokens or sensitive data to spans. To measure both platform stability and user experience, track these metrics:

| Metric | Question answered |
| --- | --- |
| `queue_wait_seconds` (p50/p95/p99) | How long do users wait before a worker starts? |
| `job_duration_seconds` by operation/environment | How long does executing the operation take? |
| Job success, failure, and timeout rates | Is the golden path reliable? |
| Retry count, DLQ depth, oldest job age | Is the queue stuck or repeatedly failing? |
| `POLICY_DENIED` / `RBAC_FORBIDDEN` counts | Are permissions and policies misconfigured or being abused? |
| Time from `request deploy` to `ready` | Are developers actually getting value faster? |

An *illustrative* SLO example: "95% of `dev` deploys are accepted within 2 seconds; 95% of valid jobs start processing within 30 seconds." These numbers are for discussion, **not mandatory standards**; thresholds must be chosen based on system capacity, priorities, and user expectations. Queue wait time, worker execution time, and application rollout time should be broken out separately when analyzing slowness.

## 11. Step-by-step implementation roadmap

1. **Pick one concrete self-service operation.** For example, deploying an image by digest to a Deployment in an existing `dev` namespace; define the API schema, business permissions, and catalog mapping source.
2. **Build the job state machine and idempotency.** Define states, DB constraints, status read API, job retention/TTL, view permissions, and public error codes.
3. **Decouple job persistence from HTTP execution.** Write job/outbox in one transaction, run the relay, queue, and worker; test API crashes right after commit.
4. **Restrict worker privileges before opening self-service.** Provision ServiceAccounts by operation type and environment; verify Roles by testing both allowed and forbidden actions; configure network, workload identity, and secret handling.
5. **Add durability controls.** Leases, timeouts, categorized retries, reconciliation, side-effect idempotency, dead-lettering, and multi-job target coordination.
6. **Polish the product for developers.** Show progress, understandable errors, audit trails, safe cancel/retry actions, and dashboards tracking request-to-outcome time.

### Mandatory verification scenarios

Before expanding to service creation, resource provisioning, or production deployments, test at least these scenarios: resending with the same idempotency key; reusing the same key with a different image; API crash after commit; duplicate relay publish; worker crash after patching but before ack; lease loss mid-rollout; two competing deploys on the same environment; permission revocation while queued; tenant A's job attempting to access tenant B; worker attempting to modify a differently named Deployment. The expected outcome is **no privilege escalation, no unauthorized overwrite, no loss of status visibility, and no uncontrolled duplicate side effects**.

## 12. Design self-assessment

**Question 1.** If the queue delivers the same message three times, what guarantees that three infrastructure changes are not made?  
**Hint:** request idempotency is not enough; you need claim/lease combined with target state inspection and side-effect idempotency.

**Question 2.** If a user had deploy permission at 09:00 but it was revoked at 09:05, what should a job starting at 09:10 do?  
**Hint:** decide according to platform policy at execution time; the safe default is to recheck and deny when permissions/approvals are no longer valid.

**Question 3.** A worker only has permission to patch one Deployment, yet the code allows the client to pass any Deployment name. What stops the bug and what still needs fixing?  
**Hint:** RBAC blocks effects outside the allowed resource; the code must still resolve targets from the catalog and verify tenant, service, and policy to prevent processing unintended requests even within the Role's scope.

**Question 4.** Why are `202 Accepted` and a queue not enough to guarantee an operation has been safely accepted?  
**Hint:** you must prove the job was durably persisted, has a signal-replay path, status retrieval, error/duplication handling, and privilege boundaries when the worker executes.

### Key takeaways

A good Internal Developer Platform delivers **predictable and governed golden paths**. The API captures user intent and commits to tracking the work; workers turn valid intent into action within least-privilege bounds. Transactional outbox, a job state machine, idempotency, and auditing ensure asynchronous tasks are recoverable and observable, while policy rechecks and workload identity limit blast radius when failures or exploits occur.
