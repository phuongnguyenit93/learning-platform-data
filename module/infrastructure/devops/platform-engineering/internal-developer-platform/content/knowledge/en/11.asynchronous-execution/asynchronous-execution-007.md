# Preventing Two Jobs from Modifying the Same Resource in Conflicting Ways

A well-designed **Internal Developer Platform (IDP)** lets developers self-serve new services, provision resources, and deploy through golden paths without waiting on manual operations tickets. However, self-service convenience means **multiple requests can arrive almost simultaneously**: two developers click Deploy at once, CI rolls out a new build while the portal is rolling back, or an automated task adjusts quotas right as a workflow provisions a namespace.

When two jobs write to the same resource without coordination rules, the outcome can depend on **actual completion order** rather than accepted intent. A slow older job can overwrite a newer one; two steps reading the same version and updating sequentially cause lost updates; a worker whose lease expired can keep sending commands to infrastructure.

This lesson belongs to the **Asynchronous Execution** chapter of the `DEVOPS_INTERNAL_DEVELOPER_PLATFORM` module. Designing the IDP as an **internal product** means resolving contention so the service catalog, templates, self-service API, policy guardrails, and execution workers produce an outcome that is **predictable, authorized, and explainable to developers**.

The goal is not serializing the whole platform into one slow lane. The goal is **defining the exact resource scope that can conflict**, win/loss rules between competing intents, pre-execution checks, and recovery when in-flight jobs are interrupted.

## 1. Baseline scenario: two deploys on the same service

Suppose `orders-api` in `dev` is running image `v1`. Two requests arrive close together:

| Time | Operation | What happens |
| --- | --- | --- |
| 09:00 | `op-A` | Developer A requests deploying image `v2`; worker A reads current state |
| 09:01 | `op-B` | Developer B requests deploying image `v3`; IDP accepts it as the new desired version |
| 09:02 | `op-B` | Worker B updates the Deployment; `v3` rollout reaches `Ready` |
| 09:03 | `op-A` | Worker A finishes waiting, returns, and patches the Deployment with `v2` |
| 09:04 | Both | Portal may display `op-B=SUCCEEDED` while live infrastructure runs `v2` |

~~~mermaid
sequenceDiagram
    actor A as Developer A
    actor B as Developer B
    participant API as IDP API
    participant Store as Job/desired-state store
    participant WA as Worker A
    participant WB as Worker B
    participant K8s as Kubernetes

    A->>API: Deploy v2
    API->>Store: op-A, desired generation 21
    Store-->>WA: Run op-A
    B->>API: Deploy v3
    API->>Store: op-B, desired generation 22
    Store-->>WB: Run op-B
    WB->>K8s: Patch image v3
    K8s-->>WB: Ready v3
    WB->>Store: op-B complete
    WA->>K8s: Patch image v2 (stale command)
    Note over K8s: v2 overwrites v3 without controls
~~~

Here, both requests may be **fully authorized**. The issue is **concurrency**: who has the right to modify the resource at what moment, against which target version, and which result remains valid.

Distinguish three phenomena:

- **Concurrent execution:** two jobs running at the same time. Not always wrong—creating repositories for two different services can safely run in parallel.
- **Conflicting intent:** two jobs attempting to mutate the same state in incompatible ways, such as setting `spec.image` to two different digests.
- **Lost update/stale write:** a job writes based on outdated state, erasing or reverting a subsequently accepted change.

## 2. "Same resource" must be defined precisely

A lock that is too coarse bottlenecks the platform unnecessarily; a lock that is too narrow fails to stop conflicts.

| Operation | Suggested contention key | Why |
| --- | --- | --- |
| Deploy service image | `(tenant, cluster, namespace, deployment)` or resolved service/environment ID | Two images write to the same Deployment spec |
| Change service replicas | Same Deployment resource, though field ownership may separate it | Replicas and image can be independent in some mechanisms, but avoid whole-object overwrites |
| Create repository from template | `(tenant, provider, repository_name)` or global service ID | Prevents creating two repos for one service |
| Provision database | `(tenant, account, region, database_identity)` | Prevents duplicate databases or billable requests |
| Modify namespace quota | `(cluster, namespace, quota_name)` | Two jobs adjusting quota simultaneously can lose updates |
| Edit service catalog entity | `(catalog_instance, entity_id)` | Prevents overwriting metadata/owners |
| Provision preview environment | `(tenant, preview_request_id)` | Maintains one lifecycle and expiration per preview |

**Resource keys must come from trusted data.** Clients send only `service=orders-api`, `environment=dev`; the platform resolves the actual namespace/cluster/identifier from the governed catalog and policies. Never let clients supply an arbitrary `lockKey` to lock someone else's resource or evade locks.

Some conflicts span more than a single resource: provisioning a database consumes **shared tenant quota**, changing a service owner affects multiple policies, and creating namespaces competes for cluster names. These require **shared invariant** controls (atomic quota reservations, unique constraints, or aggregate transactions), not just locking one database.

### Field-level or resource-level conflict detection?

Two updates touching disjoint fields can run concurrently if there is **field ownership**, safe API merging, and no shared invariant violation—for instance, a controller owning `replicas` while a workflow updates `image`. However, two actors performing **full-object replace** can clobber each other even when editing different fields.

When uncertain, lock or version on the **entire resource**. Split locks finer only once API update semantics, field ownership, and invariants are well understood.

## 3. Decide conflict semantics before choosing a lock

At least four business policies are valid; technical coordination must implement the chosen policy.

| Policy | Meaning | IDP example | Watch out for |
| --- | --- | --- | --- |
| **Serialize (FIFO)** | Execute strictly in accepted request order | Schema migrations that must run sequentially | Slow older jobs delay later ones; queue order must truly hold |
| **Reject on conflict** | Fail fast if an equivalent operation already owns the resource | Block two concurrent destructive DB actions | Clients need to know when to retry; expose active-job API |
| **Latest desired state wins** | Newly accepted version becomes target; older job loses write rights | Deploying a new image to `dev` | Must block stale side effects on the target, not just relabel job status |
| **Merge/commutative update** | Combine changes if operations commute safely | Adding quota reservations in a conditional transaction | Does not apply to all fields; array replacements rarely commute |

**"Last write wins" is not always the right policy.** It typically reflects packet arrival order at the database rather than the order the product promised. If you want "latest accepted request wins," you need **atomically issued intent versions** and mechanisms blocking stale-version work.

For production, an IDP might choose **serialized + explicit approval**; for preview/dev, it might choose **latest desired state** and mark older jobs `SUPERSEDED`. This decision is part of the product contract and must appear in the portal/CLI and audit logs.

## 4. Four coordinated layers of protection

No single distributed lock handles timeouts, duplicate messages, and disconnected workers on its own. A reliable architecture coordinates:

1. **Admission control:** API checks permissions, policy, quota, idempotency, and conflict policy before accepting intent.
2. **Durable ordering/state:** job store persists resource key, intent version, and job state; scheduler unlocks only eligible work.
3. **Concurrency guard:** per-resource-key serialization, optimistic compare-and-set (CAS), leases, or fencing so two workers cannot overwrite state.
4. **Side-effect guard + reconciliation:** target systems accept conditional updates or a controller maintains current desired state; observe and fix stale outcomes.

~~~mermaid
flowchart LR
    D["Developer / CI"] --> API["Self-service API"]
    API --> POL["Authn, authz, policy, quota"]
    POL --> STORE[("Job store + desired version")]
    STORE --> SCHED["Per-resource-key scheduler"]
    SCHED --> W["Least-privilege worker"]
    W --> GUARD{"Verify version, lease, approval"}
    GUARD -->|Valid| TARGET["Kubernetes / cloud / Git"]
    GUARD -->|Stale| SKIP["SUPERSEDED / CONFLICT"]
    TARGET --> REC["Observe + reconcile"]
    REC --> STORE
    STORE --> UI["Portal: operation status"]
~~~

These layers may live in a workflow engine, controller, database, or dedicated orchestrator. **Capabilities matter**; a queue or framework name alone creates no correctness guarantee.

## 5. Serializing by resource key in the scheduler

For sequential operations, the IDP can establish **logical lanes** by `resourceKey`. Jobs for the same key run in deterministic order; jobs for different keys run in parallel.

~~~text
Lane: orders-api / dev
  op-101: Deploy v2   RUNNING
  op-102: Deploy v3   WAITING_RESOURCE
  op-103: Scale to 4  WAITING_RESOURCE

Lane: billing-api / dev
  op-201: Deploy v7   RUNNING  <-- Can run in parallel
~~~

A scheduler picks the oldest unfinished job per key, grants a worker lease, and unlocks the next job on completion. If the queue supports **partition keys / message group IDs** and ordering, use them to reduce contention. Still remember:

- Multiple producers can publish out of commit order.
- Messages can be redelivered or retried; provider callbacks do not necessarily match queue order.
- A worker can run past its visibility timeout.
- A job at the head of a lane waiting days for approval can block everything behind it.
- Queue ordering alone cannot stop a stale worker that already started sending a side effect.

Therefore **the job store must remain the source of truth on which job holds execution authority**. Never rely solely on queue delivery order.

### Lock by resource, not globally

A `global mutex` across all deploys forces unrelated services to wait on each other. Coordinate per resource key, with separate global and per-tenant concurrency quotas. For shared resources (like cloud account quotas), use transactional reservations to protect shared invariants.

### When is a lane "released"?

An API call returning success may only mean the target **accepted desired config**, not that it reached `Ready`. The operation contract must state whether the lane releases on:

- **Submitted:** the desired-state write committed; a controller handles convergence later; or
- **Converged:** the resource reached `Ready` for the exact generation; or
- **Safe checkpoint:** ownership handed off cleanly to another component with no competing writers.

Holding the lane until a database finishes provisioning may block related jobs for minutes. Releasing immediately on submit requires blocking stale writes at the desired-state/controller layer. Choose release points based on invariants and developer experience.

## 6. Optimistic concurrency: conditional updates with versions

**Optimistic concurrency control** fits when contention is infrequent or retrying conflicts is safe: read a record with its `version`, and require that same version on update.

If two jobs both read `version=7` and one updates to `version=8`, the second job must receive a conflict with `expectedVersion=7` instead of silently overwriting.

~~~sql
-- Example source-of-truth table for desired state.
CREATE TABLE service_desired_state (
  tenant_id       TEXT NOT NULL,
  service_id      TEXT NOT NULL,
  environment     TEXT NOT NULL,
  desired_image   TEXT NOT NULL,
  version         BIGINT NOT NULL DEFAULT 1,
  updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (tenant_id, service_id, environment)
);

-- Compare-and-set: returns 0 rows if version changed.
UPDATE service_desired_state
SET desired_image = :new_image,
    version = version + 1,
    updated_at = now()
WHERE tenant_id = :tenant_id
  AND service_id = :service_id
  AND environment = :environment
  AND version = :expected_version
RETURNING version;
~~~

If `RETURNING` yields no rows, the worker must **re-read current state** and re-evaluate intent and conflict policy. Never blindly increment `expected_version` and force the write through; that can overwrite a newer decision the user never approved.

### APIs using If-Match/ETag

A self-service API can expose desired-state versions via ETag:

~~~http
GET /v1/services/orders-api/environments/dev HTTP/1.1
Authorization: Bearer <user-token>
~~~

~~~http
HTTP/1.1 200 OK
ETag: "service-dev-v7"
Content-Type: application/json

{
  "service": "orders-api",
  "environment": "dev",
  "desiredImage": "registry.example.internal/orders@sha256:<digest-v1>",
  "version": 7
}
~~~

Client submits changes against the version it read:

~~~http
PUT /v1/services/orders-api/environments/dev/desired-image HTTP/1.1
Authorization: Bearer <user-token>
If-Match: "service-dev-v7"
Idempotency-Key: deploy-orders-v2
Content-Type: application/json

{"image": "registry.example.internal/orders@sha256:<digest-v2>"}
~~~

If the version changed, return `412 Precondition Failed` or `409 Conflict` per contract. If an endpoint requiring a precondition lacks one, return `428 Precondition Required`. ETag here illustrates API structure; `"service-dev-v7"` must be server-generated and managed. **ETag does not replace authorization:** the API still checks caller rights, service catalog mapping, image policy, and approvals.

### CAS protects only where CAS executes

A database CAS proves **who owned the desired-state version at commit time**. If a worker read stale intent and called Kubernetes outside the transaction, DB CAS cannot stop the late patch. Add **pre-side-effect version checks** and target-level stale-write guards.

## 7. Lease claims: one worker owns an attempt for a finite window

With multi-worker queues or schedulers, prevent two workers from executing one job/step at the same time using a **time-bounded lease** stored in the database:

~~~sql
-- PostgreSQL example, granting execution rights to a READY step.
UPDATE platform_steps
SET status = 'RUNNING',
    lease_owner = :worker_id,
    lease_until = now() + interval '90 seconds',
    fencing_token = fencing_token + 1,
    attempt_count = attempt_count + 1
WHERE id = :step_id
  AND status = 'READY'
RETURNING id, job_id, fencing_token, lease_until;
~~~

Zero returned rows means a duplicate message or an already-claimed step. Active workers must **renew leases** via conditional updates; the scheduler allows re-claiming only after expiration while the job remains eligible.

### Why lease timeouts alone are not enough

Suppose:

1. Worker A acquires a lease and calls a cloud API.
2. A pauses for 120 seconds due to a network stall; its 90-second lease expires.
3. Worker B acquires a new lease and sends an update.
4. A unfreezes and continues sending commands from stale state.

Both A and B believed they had permission to act at different moments. Leases bound **orchestrator-level authorization duration**, yet cannot retract in-flight commands from A or halt A outside the database.

## 8. Fencing tokens: preventing stale workers from overwriting newer state

A **fencing token** is a monotonically increasing number issued on each ownership claim. Newer workers get higher tokens; all durable state writes must verify the active token.

~~~mermaid
sequenceDiagram
    participant A as Worker A
    participant DB as Job store
    participant B as Worker B
    participant Target as Resource API

    A->>DB: Claim: fence=41
    A->>Target: Start action, slow request
    Note over DB: Worker A lease expires
    B->>DB: Reclaim: fence=42
    B->>Target: Act using current version
    B->>DB: Commit with fence=42
    A->>DB: Commit result with fence=41
    DB-->>A: REJECT stale fencing token
~~~

Conditional update example:

~~~sql
UPDATE platform_steps
SET status = 'SUCCEEDED',
    output = :verified_output,
    lease_owner = NULL,
    lease_until = NULL
WHERE id = :step_id
  AND status = 'RUNNING'
  AND fencing_token = :issued_token
  AND lease_owner = :worker_id
  AND lease_until > now()
RETURNING id;
~~~

Checking `lease_until > now()` conservatively rejects expired workers; coordinate commit policy with lease renewal. **Fencing tokens in the job store do not automatically protect external resources.** Target APIs must either understand tokens/versions, or workers must use conditional updates, versions, and proper coordination.

Holding a valid lease when **starting** a provider call cannot prove the command will still be valid when the provider **applies** it. For high-risk operations, protect **at the target system's commit point** or route writes through a single desired-state controller.

## 9. Are distributed locks needed? Conditions and limits

You can use database row locks, Redis locks, advisory locks, or lease-supporting coordination services. Each has limits:

| Mechanism | Strengths | Limits to understand |
| --- | --- | --- |
| **DB transaction / row lock** | Atomic with same-DB data; easy CAS | Never hold transactions open across slow cloud API calls |
| **Unique constraint** | Blocks duplicate rows/reservations | Does not coordinate multi-step flows or active workers |
| **Logical lock record + lease** | Holds ownership across steps without holding DB transactions | Must handle expiry, takeover, stale workers, and fencing |
| **Redis `SET NX PX`** | Short-lived coordination / contention reduction | Does not make side effects exactly-once; must handle owner, safe release, failover, fencing |
| **Per-resource queue partition** | Reduces concurrency and preserves order where queue guarantees | Does not guard callbacks/providers or already-sent stale worker calls |
| **Optimistic CAS/ETag** | Stops lost updates on versioned resources | Conflicts need business handling; does not lock multi-step workflows |
| **Reconciliation controller** | Maintains desired state from source of truth | Eventual consistency; needs field ownership, RBAC, generation/version |

**Rule of thumb:** enforce **constraints/compare-and-set as close to the source of truth and side-effect point as possible**, using queues/locks to reduce contention and shape load. A lock that merely tries to "make one worker run at a time" without target-side version enforcement breaks under worker pauses, timeouts, and takeovers.

### Avoiding deadlocks when a job needs multiple locks

A service-creation workflow may need locks on both **service** and **tenant quota**. Job X holds the service A lock and waits for quota while Job Y holds quota and waits for service A—deadlock.

Common solutions: reserve quota in a **short separate transaction**, holding resource locks only for the protected change window; if multiple locks are strictly necessary, acquire them in a **consistent global order** with timeouts, backoff retries, and owner-checked releases. Never hold locks across long approval or rollout waits without compelling necessity.

## 10. Using desired state and reconciliation to stop stale jobs from overwriting

For long-lived resources like Deployments, namespaces, managed databases, or preview environments, a stronger pattern than arbitrary patch sequences separates:

- **Approved intent:** desired state (Git, CRD, or database) and its version.
- **Execution component:** controller/reconciler reading **the latest version** and driving target resources toward it.
- **Observed state:** observed state, conditions, and generation for developer status.

~~~mermaid
flowchart LR
    R1["Deploy v2 → generation 21"] --> D[("Desired state")]
    R2["Deploy v3 → generation 22"] --> D
    D --> C["Controller: read latest generation"]
    C --> K8S["Kubernetes Deployment"]
    K8S --> O["Observed state / status"]
    O --> C
    O --> UI["Portal: Ready for generation 22?"]
~~~

In this model, `op-A` may finish **submitting** generation 21, yet once generation 22 is accepted, **the controller must never use stale messages to revert desired state back to generation 21**. It may receive duplicate or out-of-order events, but every reconcile reads the latest desired state.

### Three conditions to report a Deploy succeeded

1. **Accepted:** API receives request, authorizes it, and durably persists intent.
2. **Applied:** target system observed/applied the desired generation.
3. **Ready:** application passes readiness criteria for **that exact image and generation** per contract.

An old `Ready=True` from an earlier generation does not prove the new request succeeded. Kubernetes CRDs typically use `metadata.generation` and `status.observedGeneration`; for native Deployments, interpret `status.observedGeneration` and rollout status accurately rather than trusting stale conditions.

### Beware dual ownership

If a workflow patches a Deployment directly **while** a GitOps controller continuously syncs from Git, the two will fight. Establish **a single source of truth per field/resource**: the workflow updates desired config (or opens a PR and waits for merge), and the controller updates infrastructure. For fields managed by Horizontal Pod Autoscaler, never let pipelines overwrite `replicas` without respecting ownership.

## 11. Updating Kubernetes with versions and field ownership

Kubernetes provides built-in optimistic concurrency controls. Reading an object yields `metadata.resourceVersion`; updates can include this version as a precondition to detect concurrent changes.

Illustrative read-modify-write logic:

~~~python
async def update_deployment_image(kube, namespace, name, image):
    for attempt in range(3):
        current = await kube.get_deployment(namespace, name)
        updated = deepcopy(current)
        updated.spec.template.spec.containers["app"].image = image

        try:
            # Update/replace carries resourceVersion read from current.
            return await kube.replace_deployment(
                namespace,
                name,
                updated,
            )
        except KubernetesConflict409:
            if attempt == 2:
                raise
            # Re-read latest and re-evaluate permissions/version before retrying.

    raise RuntimeError("Unreachable")
~~~

This snippet is **pseudocode**: real Python clients represent `containers` as a list matched by `name`. In production, on `409`, do not blindly force the old image over the newer one: check **the IDP's desired generation** and conflict policy before retrying. Full-object `replace` can affect fields not owned by the worker; use conditional patches or Server-Side Apply with a governed field manager where appropriate.

### Technical conflicts vs. business conflicts

- **Technical `409` conflict:** the Kubernetes object version changed between read and write. Re-reading and recomputing the update is valid **only if the intent is still permitted**.
- **Business conflict:** intent `v2` was already superseded by `v3`. Re-reading and writing `v2` is still wrong, even if the API call avoids a `409`.

Kubernetes `resourceVersion` prevents low-level lost updates, yet does not know "newest portal deploy wins." The IDP must bring **generation/operation policy** into deciding which writer remains authoritative.

## 12. GitOps and service catalog: syncing against one source of truth

An IDP may store desired config in Git. If two workflows open pull requests modifying `orders-api/dev` manifests concurrently, Git detects commit/merge conflicts, yet **does not define which business intent is approved**.

A sound flow:

1. API authenticates the requester and resolves mappings in the service catalog.
2. Allocates `operationId`, `resourceKey`, and expected desired version; persists the request durably.
3. Worker creates a PR against the observed commit SHA/branch, modifying only allowed fields.
4. If main changed, rebase/merge with **business conflict** and policy checks rather than force-pushing stale manifests.
5. Only after the PR is approved/merged and the new desired version is recognized does the GitOps controller deploy.
6. The portal reconciles the merged revision and application `Ready` state; superseded older jobs must never report having deployed the current version.

The service catalog also needs versions/ETags/transactions when multiple workflows update metadata like owner, repository URL, or environment. A late `ServiceUpdated` event must never overwrite an entity with a stale snapshot; use versioned projections or re-read latest catalog state.

## 13. Job lifecycle and explicit conflict states

An operation state machine should distinguish infrastructure failures from intent conflicts:

~~~mermaid
stateDiagram-v2
    [*] --> ACCEPTED
    ACCEPTED --> WAITING_RESOURCE: Key owned by active operation
    ACCEPTED --> READY: No conflict
    WAITING_RESOURCE --> READY: Lane released per policy
    READY --> RUNNING: Worker claims and checks version
    RUNNING --> SUCCEEDED: Outcome matches generation
    RUNNING --> VERIFYING: Side effect unclear after timeout
    VERIFYING --> SUCCEEDED: Verified via reconciliation
    VERIFYING --> RETRY_WAIT: Safe to retry
    RETRY_WAIT --> READY: Scheduled and policy still valid
    RUNNING --> SUPERSEDED: Newer generation wins
    WAITING_RESOURCE --> REJECTED: Policy rejects contention
    RUNNING --> CONFLICT: Unresolvable precondition failure
    RUNNING --> FAILED: Terminal error
    SUPERSEDED --> [*]
    REJECTED --> [*]
    CONFLICT --> [*]
    FAILED --> [*]
    SUCCEEDED --> [*]
~~~

This model is illustrative: align state names with your IDP API. **`SUPERSEDED` does not mean rolled back:** if an older job created resources or sent writes, continue reconciliation/cleanup per ownership and policy before declaring the system safe.

### When a user clicks Cancel

If a developer cancels `op-A` while Worker A is patching resources, the API records `CANCEL_REQUESTED` and prevents launching new steps. The worker checks cancellation at checkpoints, yet cannot assume an already-sent Kubernetes/cloud command halted. Observe actual outcomes, protect newer desired generations, and report `CANCELED` strictly per contract. Canceling an operation must never silently delete stateful databases or repositories.

### When an older job is superseded

The portal should explain: "Deploy request v2 was superseded by request v3 for the same service/environment; final state will follow v3." History must retain requester, timestamp, version, and the superseding operation. For tightly reviewed environments, reject B or queue B behind A rather than auto-superseding.

## 14. Example API contract preventing lost updates

The API can return `409 Conflict` when a resource already has an incompatible active operation, or `412 Precondition Failed` when the caller supplies a stale version.

~~~http
POST /v1/deployments HTTP/1.1
Authorization: Bearer <user-token>
Idempotency-Key: deploy-orders-op-b
If-Match: "orders-dev-v21"
Content-Type: application/json

{
  "service": "orders-api",
  "environment": "dev",
  "image": "registry.example.internal/orders@sha256:<digest-v3>"
}
~~~

When an un-supersedable conflict occurs:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://platform.example.internal/problems/resource-busy",
  "title": "Resource has a conflicting operation",
  "status": 409,
  "code": "RESOURCE_OPERATION_CONFLICT",
  "resource": "orders-api/dev",
  "conflictingOperationId": "op-A",
  "action": "WAIT_OR_REVIEW"
}
~~~

`code`, `resource`, `conflictingOperationId`, and `action` are illustrative IDP extensions. **Never expose `operationId` or resource names of another tenant** when the caller lacks access; authorize before returning details.

If policy permits queuing, the API can return `202 Accepted` with `WAITING_RESOURCE`, queue position, or meaningful unlock criteria. If policy permits latest desired state, return the new generation and reference the superseded operation. **`202`** only means the request was durably accepted; never that the deploy is Ready.

### Request idempotency vs. concurrency control

`Idempotency-Key` ensures one client retrying **the exact same request** does not spawn extra jobs. It does not stop **two valid requests with different keys** from colliding on the same Deployment. You need both:

- Request deduplication by scoped idempotency key and payload hash.
- Conflict policies and state versioning across distinct intents on the same resource.

## 15. Atomic reservations instead of check-then-insert

A common API bug looks like:

~~~text
1. SELECT whether any RUNNING job exists for resourceKey?
2. If none → INSERT RUNNING job.
~~~

Two concurrent requests can both read "none" before either inserts. Application-level checks alone are insufficient.

A clean pattern is an **active resource claim** table with a unique key:

~~~sql
CREATE TABLE resource_claims (
    resource_key    TEXT PRIMARY KEY,
    operation_id    UUID NOT NULL,
    fencing_token   BIGINT NOT NULL,
    lease_until     TIMESTAMPTZ NOT NULL,
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Inside the job-creation transaction, attempt to place a claim.
INSERT INTO resource_claims
    (resource_key, operation_id, fencing_token, lease_until)
VALUES
    (:resource_key, :operation_id, 1, now() + interval '90 seconds')
ON CONFLICT (resource_key) DO NOTHING
RETURNING resource_key;
~~~

If the insert returns no row, follow the **conflict policy**: queue, return `409`, or bump desired generation to supersede. This schema is **illustrative** and does not yet show full lease-expiry takeover, monotonically increasing fencing tokens across ownership transfers, cleanup, or delete/reinsert behavior.

In production, fencing tokens must come from a **durably monotonic counter** that never resets to 1 when a claim is deleted/reinserted. One approach keeps a resource-state table with `next_fence` incremented transactionally, retaining version history needed to reject stale writers.

### Preserving invariants on shared quotas

If two jobs provision CPU for different services drawing from the same team quota, they do not collide on `serviceId` yet can still breach the overall cap. Reserve atomically on the **tenant quota aggregate**:

~~~sql
-- SQL pseudocode: run inside a transaction and inspect RETURNING rows.
UPDATE tenant_quotas
SET reserved_cpu = reserved_cpu + :requested_cpu,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND reserved_cpu + :requested_cpu <= cpu_limit
RETURNING version;
~~~

Zero returned rows means quota is exhausted or contended; never "retry until it fits" past limits. Reservations need owners, expirations, and cleanup/compensation so failed jobs do not leak quota forever.

## 16. Handing off job ownership durably

A job model might store:

~~~json
{
  "operationId": "op-B",
  "resourceKey": "tenant-a/cluster-dev/team-orders-dev/orders-api",
  "desiredGeneration": 22,
  "status": "RUNNING",
  "currentAttempt": "attempt-2",
  "leaseOwner": "worker-17",
  "fencingToken": 42,
  "leaseUntil": "2026-12-01T09:04:30Z",
  "requesterSubject": "developer-subject-from-identity",
  "policyDecisionRef": "policy-dec-108",
  "requestedImage": "registry.example.internal/orders@sha256:<digest-v3>"
}
~~~

The job store must commit state transitions alongside outbox events so schedulers/workers recover from crashes. On completion:

~~~sql
UPDATE platform_jobs
SET status = 'SUCCEEDED',
    result_ref = :verified_ref,
    updated_at = now()
WHERE id = :operation_id
  AND resource_key = :resource_key
  AND status = 'RUNNING'
  AND fencing_token = :fencing_token
  AND desired_generation = :expected_generation
  AND lease_owner = :worker_id;
~~~

In a real transaction, check **row count** and synchronize desired-state status if updated—specifically comparing `expected_generation` against **the resource's current generation** inside the same transaction or CAS. Comparing only against `desired_generation` stored on the job could let an old job record success even after the resource accepted a newer generation.

### Outbox and duplicate message delivery

After a job transitions `WAITING_RESOURCE → READY`, write a `JobReady` outbox event in the same transaction. Outbox relays can republish and brokers can redeliver; workers must claim conditionally against both the resource claim and job version. Duplicate messages must never grant fresh execution rights if the operation already moved states.

## 17. Never hold locks long while waiting for approvals or readiness

A production deploy job may wait 2 days for approval. Holding a resource lock for that entire wait stalls every other job on the service even though no side effect has occurred.

Instead, separate:

1. **Intent reservation / approval:** job sits in `WAITING_APPROVAL`; surface business-level conflicts without holding worker or transaction locks.
2. **Execution admission:** once approved, recheck permissions, quota, desired generation, and conflict policy; only then grant an execution claim.
3. **Submit desired state:** commit approved config via CAS/PR/CRD; establish clear ownership.
4. **Reconciliation/readiness:** wait via durable timers/events; never hold DB transactions across rollout.
5. **Release/transition:** release claim at a safe contract checkpoint; the job may keep observing `Ready` without acting as a competing writer.

With a workflow engine, long waits use **durable signals/timers**. With queue + workers, persist `WAITING_EXTERNAL` and wake on events/resyncs. Both must recheck policy before any new side effect.

## 18. Managing cancellations, retries, and late outcomes as conflicts

### Retries of an older job

Worker A lost its lease and the scheduler handed work to Worker B. Later A wakes up and returns success. **Never use "first/last to return wins."** When writing job state, match `attemptId`, fencing token, and expected version. If A already created a resource, record evidence for reconciliation rather than letting A overwrite desired state.

### Rollbacks are also change requests

Rolling back image `v3 → v2` must not mean "blindly restore old state regardless of current version." It is **a new operation** with an expected version, requester, authorization, approval, and new generation. That keeps a pending rollback from accidentally clobbering a `v4` hotfix deployed while waiting.

### Canceling does not mean the resource was untouched

A job canceled right after sending a database-creation call can still receive a success callback. The IDP must reconcile the resource, plan retention/cleanup per policy, and write audit records. If deletion is required, run an idempotent, separately authorized cleanup action—never delete a resource already adopted by another user.

## 19. Observability: measuring contention and wait times

Concurrency management does more than prevent bugs; it directly affects self-service speed and platform predictability.

| Metric | Meaning | How to use |
| --- | --- | --- |
| `resource_conflicts_total{operation,type}` | How many operations hit contention? | Review conflict policies and serialization needs |
| `resource_lane_wait_seconds` | How long do jobs wait for a resource key? | Spot head-of-line blocking |
| `optimistic_conflict_total{resource_type}` | How many CAS/ETag updates fail? | Identify hot resources; improve retry/rebase |
| `stale_worker_write_rejected_total` | How many stale fence/version writes were blocked? | Tune worker timeouts/leases |
| `superseded_operations_total{environment}` | How many old jobs were replaced by newer generations? | Analyze rapid-deploy UX |
| `resource_reconcile_drift_seconds` | How long do resources stay drifted from desired state? | Catch stale writes causing drift |
| `resource_claim_age_seconds` | How long are claims held? | Detect orphan/stuck claims |
| `quota_reservation_expired_total` | Orphan reservations released | Investigate failing workflows |
| `time_to_ready_seconds` | When do developers get a usable result? | Balance correctness and latency |

Keep metric labels low-cardinality (operation type, environment, resource type)—never put `resourceKey`, `jobId`, or user subjects into metric labels. Keep those identifiers in access-controlled logs and traces.

Audit trails should retain `operationId`, `resourceKey`, `requester`, `expectedVersion`, `desiredGeneration`, `attemptId`, `fencingToken`, conflict policy decision, claim/release timestamps, and resource references. Never log tokens, kubeconfigs, or secrets. The portal should explain **whether a job is waiting on a resource, rejected for conflict, or superseded**, instead of simply saying "Deploy failed."

## 20. Pre-release testing for staleness and contention

| Test scenario | Required outcome |
| --- | --- |
| Two requests read version 7 and both update | At most one CAS succeeds; the other gets conflict |
| Two concurrent requests claim the same resource key | Unique constraint/transaction prevents two valid owners |
| Two services with different resource keys deploy together | Can execute in parallel within quota |
| Slow job A vs. job B writing a newer desired generation | A does not overwrite B; result matches active generation |
| Worker A lease expires, B takes over | A cannot commit job state with stale fence |
| A sends side effect then loses lease | B checks outcome and idempotency before retrying |
| Outbox publishes `JobReady` twice | Claim/inbox blocks duplicate processing |
| Queue redelivers message after commit | Operation state never regresses |
| API returns 409 when resource busy | Caller gets error code, authorized job reference, and guidance |
| API returns 412 on stale If-Match | Resource untouched; caller can fetch latest version |
| Canceled after deploy command was sent | Status reflects actual side effect and valid cleanup |
| Older rollback completes after a hotfix deploy | Does not overwrite newer hotfix when expected version changed |
| Long approval wait on workflow | Holds no DB transaction or worker lease; still handles conflicts when approved |
| Two jobs allocate CPU from same team quota | Reservation transaction prevents exceeding limit |
| GitOps and workflow both edit Deployment | Single owner enforced; no overwrite thrashing |
| Webhook callback arrives from older generation | Does not update projection for newer generation |
| Tenant A guesses Tenant B's resource key | Cannot seize lock, read job, or mutate unauthorized resources |
| Resource claim expires while old worker stays alive | Target system or reconciler blocks/repairs stale side effect |
| Stuck job leaves claim unreleased | Bounded recovery with timeout, fencing, and runbook—never blind release |
| Cloud provider lacks CAS | Use stable resource key, ID/idempotency, and serialization/reconciliation; document limits |

### Exercises: choosing mechanisms per workload

**Scenario A — Two competing images.** Developer A deploys image A; a minute later Developer B deploys image B. B is accepted as the new desired state, and A finishes late. How do you design this?  
**Hint:** issue monotonically increasing desired generations when accepting B and forbid A from rewriting desired config; the controller converges to generation B, marks A `SUPERSEDED` (or equivalent historical state), and verifies observed image.

**Scenario B — Two jobs increasing quota.** Each job wants to reserve 4 CPUs for a different service while tenant quota has 6 CPUs left. If both read "6 available" and write independently, what happens?  
**Hint:** race leads to quota overrun. Perform reservations atomically in the DB or quota service via CAS/transaction so only one request gets 4 CPUs.

**Scenario C — Distributed lock expires.** A holds a 60-second lock, yet an API call takes 90 seconds. B takes over. Can A still cause errors without the lock?  
**Hint:** Yes. A can still emit a late side effect or receive a delayed response. DB fencing blocks stale state writes, while target APIs need preconditions/idempotency or a reconciler tracking latest desired state.

**Scenario D — GitOps and portal editing the same manifest.** The portal patches the Deployment directly while the GitOps controller continuously syncs from Git. Users see images flapping back and forth. How do you fix it?  
**Hint:** unify ownership. Portal/workflow updates desired state/PR, GitOps controller applies manifests; wait for the new revision to converge instead of two writers mutating the same field.

**Scenario E — Rollback after a hotfix.** A rollback was queued while image was v3, yet by the time it is approved, hotfix v4 is deployed. Should the rollback to v2 apply immediately?  
**Hint:** Not automatically. Approval and expected desired version must be rechecked; surface a conflict, require confirming the new intent, and record a new valid operation/generation.

## 21. Design checklist for Internal Developer Platforms

1. **Define resource identity:** keys come from the catalog/trusted source, scoped by tenant, service, environment, and cloud account.
2. **Define conflict policies:** serialize, reject, latest desired state, or merge; expose clearly in the self-service API.
3. **Guard admission:** authn, authz, quota, approval, idempotency, and expected version.
4. **Update durably via transactions/CAS:** never rely on separate `SELECT then INSERT` under contention.
5. **Block stale workers:** leases + fencing + attempt/version checks, not TTL locks alone.
6. **Guard external side effects:** idempotency keys, external versions/preconditions, or single-writer reconciliation.
7. **Keep one owner per desired state:** prevent workflows, GitOps, HPAs, and controllers from fighting over the same fields.
8. **Avoid locks during long waits:** separate reservation, approval, execution, and readiness with checkpoints and recovery.
9. **Assign generations per new intent:** never let old jobs/callbacks mark a newer generation Ready.
10. **Treat rollbacks/cancels as governed operations:** never mutate live resources implicitly from stale snapshots.
11. **Protect shared quotas and invariants:** use transactional reservations rather than per-service locks alone.
12. **Observe contention:** track conflicts, lane wait, stale writes, drift, and time-to-ready; give actionable messages to developers.
13. **Test real races:** concurrent intake, lost leases, duplicate messages, late callbacks, GitOps drift, retries, and provider timeouts.

## Key takeaways

**Two jobs running concurrently are not inherently wrong; the danger is two jobs mutating the same resource without rules for intent, versioning, and write authority.** An IDP must define resource keys and conflict policies, guard state with transactions/CAS, manage workers with leases/fencing, and enforce idempotency and target-side reconciliation. For long-lived resources, versioned desired state driven by a converging controller prevents most conflicts across asynchronous jobs.

When the portal clearly explains why a job is queued, rejected for conflict, superseded, or converged to the intended generation, the platform delivers **safe, predictable, and operable** self-service for developers.
