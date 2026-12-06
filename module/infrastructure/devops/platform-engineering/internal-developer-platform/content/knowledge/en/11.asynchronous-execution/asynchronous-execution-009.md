# Recovering Work After a Worker or Orchestrator Restart

An **Internal Developer Platform (IDP)** helps developers self-serve new services, provision resources, register the service catalog, and deploy through golden paths. A user may only see one **Create service** request; underneath, the platform runs multiple asynchronous steps across workers, schedulers, or workflow engines, integrating with Git providers, CI, Kubernetes, and cloud APIs.

A critical challenge arises when an active component restarts: a worker Pod is replaced during a rollout, a host runs out of memory, a scheduler loses leadership, a broker redelivers a message, or the entire control plane upgrades versions. A reliable system must answer:

- **Was the request durably accepted?**
- **Which steps finished, which are waiting, and which merely sent an external call?**
- **After restart, who is allowed to continue, and can it proceed without creating duplicate resources?**
- **If a callback or approval arrived while the service was down, was that event lost?**
- **How do we stop an older still-running worker from overwriting a newer worker's outcome?**
- **What should developers see in the portal during recovery?**

This is the problem of **durable execution** and **post-restart recovery** in the **Asynchronous Execution** chapter of the `DEVOPS_INTERNAL_DEVELOPER_PLATFORM` module. This lesson treats the IDP as **an internal product**: the service catalog, templates, self-service API, policy guardrails, platform operations, and developer experience must all remain consistent when execution is interrupted.

The goal is designing for **restartability, resumption, and reconciliation**. A restart must never lose committed intent, bypass policy, blindly replay side effects, or report success when the resource is not genuinely usable.

## 1. Conditions for a job to be truly recoverable

A system can be called *resumable* when—even after all worker, scheduler, and API pods stop and restart—the platform can reconstruct the next decision solely from **durable state**.

A sample service-creation job:

| Step | Activity | State before restart | What must be known upon resume |
| --- | --- | --- | --- |
| `A` | Validate request, template, policy | `SUCCEEDED` | Recorded decision and any conditions needing recheck |
| `B` | Create repository from template | `SUCCEEDED` | Repo ID/URL, owner, template version |
| `C` | Register service catalog | `SUCCEEDED` | Entity ID, revision, and owner |
| `D` | Provision namespace and quota | `RUNNING` | May create/patch have been sent? Does namespace exist now? |
| `E` | Configure pipeline | `RETRY_WAIT` | Retry timestamp, attempt count, classified error |
| `F` | Wait for deployment `Ready` | `BLOCKED` | Which dependencies are still missing |
| `G` | Publish result | `BLOCKED` | When onboarding may be marked complete |

~~~mermaid
flowchart LR
    A["A. Validate"] --> B["B. Git repository"]
    A --> D["D. Namespace/quota"]
    B --> C["C. Service catalog"]
    B --> E["E. CI pipeline"]
    C --> F["F. Deployment Ready"]
    D --> F
    E --> F
    F --> G["G. Complete onboarding"]
    R["Worker or scheduler restart"] -.-> REC["Recover from durable store"]
    REC -.-> D
    REC -.-> E
~~~

If a worker holds `currentStep = D` only in RAM, that state disappears when the process is killed. If the worker called Kubernetes yet failed to persist the result, blindly re-running create can trigger name collisions or unintended changes. Therefore separate:

1. **Intent state:** what resources the user wants, for which tenant/service/environment, on which workflow/template version.
2. **Orchestration state:** each step and dependency edge, attempts, retry times, leases, deadlines, and approvals.
3. **Actual effect state:** whether a provider request was sent, any resource ID, and observed state.
4. **Inbound signal state:** callbacks, events, signals, or approvals received and how far they were processed.
5. **UI and audit state:** developer-facing messages, next owners, and recovery history.

**Invariant:** never mark a step `SUCCEEDED` just because code reached the end of a function; completion criteria must be verified and durably persisted.

## 2. Durable execution does not mean "a worker runs forever"

A common anti-pattern keeps an entire flow inside a single worker function:

~~~python
# Anti-pattern: state lives primarily in RAM.
def create_service(request):
    repo = git.create_repo(request.service)
    pipeline = ci.create_pipeline(repo)
    namespace = kube.create_namespace(request.service)
    wait_until_deployment_ready(namespace)
    return {"repository": repo.url}
~~~

If the Pod restarts between `create_pipeline` and `create_namespace`, the program has no reliable state to resume from. Calling `create_service` again can create a duplicate repo or pipeline. Keeping workers alive for long durations also wastes resources while waiting on providers or approvals.

A better architecture:

~~~mermaid
flowchart LR
    U["Developer / CLI"] --> API["Self-service API"]
    API --> DB[("Durable job, step, effect store")]
    DB --> O[("Transactional outbox")]
    O --> RELAY["Outbox relay"]
    RELAY --> Q[("Queue / broker")]
    Q --> W["Stateless worker pool"]
    W --> EXT["Git / CI / Kubernetes / cloud"]
    EXT --> OBS["Observe / callback"]
    OBS --> DB
    S["Scheduler / recovery reconciler"] <--> DB
    S --> O
    DB --> UI["Operation status API / portal"]
~~~

**Stateless worker** here means the worker is not the **source of truth** for progress. It can hold temporary caches or attempt data, yet every decision needed for recovery must be persisted in the database/workflow history and remain queryable.

Core components that must survive restarts:

- **Job store**: request snapshot, idempotency key, workflow version, status, requester, tenant, and deadlines.
- **Step store**: DAG dependencies, input/output references, state, attempts, leases, fencing tokens, next run time.
- **Effect journal**: operation key, resource identity, submitted/observed side-effect status.
- **Inbox/signal store**: received callbacks and approvals, deduplicated and correlated.
- **Outbox**: events to publish to the queue after state commits.
- **Audit log**: explainable changes and decisions, with retention and security controls.

If using a workflow engine with persistent execution history, the engine provides much of this. Still define explicitly which data lives inside the engine versus which data acts as the source of truth in the IDP or resource provider.

## 3. Durable write boundaries: commit, publish, and ACK

Restarts hurt most in **the gaps between actions outside a single transaction**. For example, the API returns `202 Accepted` before saving the job; immediately afterward the API restarts and the request vanishes. Or a worker commits step success and crashes before publishing the message for the next step.

A sound intake protocol:

1. Verify authentication, authorization, schema, and intake-level policies.
2. Assign `operationId`, normalize input, check `Idempotency-Key` scoped to caller/tenant and payload hash.
3. In **one transaction**, write the job, step/dependency graph, and initial outbox event.
4. Commit successfully **before** returning `202 Accepted` and the status URL.
5. The outbox relay publishes the event. If it restarts between publishing and marking sent, it may republish; consumers must tolerate duplicates.

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant API as IDP API
    participant DB as Durable store
    participant R as Outbox relay
    participant Q as Broker
    participant W as Worker

    Dev->>API: POST CreateService (idempotency key)
    API->>DB: Begin transaction: job + steps + outbox
    DB-->>API: Commit OK
    API-->>Dev: 202 Accepted + operationId
    R->>DB: Fetch unpublished outbox events
    R->>Q: Publish StepReady
    Note over R,Q: R may restart before writing published_at
    R->>Q: Republish same event ID
    Q->>W: Delivery/Redelivery
    W->>DB: Conditional claim by status + lease
~~~

**ACK rule:** after processing a message, the worker ACKs only after the result, retry plan, skip decision, or state transition is durably saved. If it crashes before ACK, redelivery hits conditional claims that determine how far processing got.

An **at-least-once** broker works cleanly when handlers tolerate duplicates. Never promise exactly-once effects against Git or cloud providers solely based on broker semantics.

## 4. Crash-point matrix: what can happen?

Test deliberately at every boundary:

| Kill/restart point | What may exist | What recovery must do |
| --- | --- | --- |
| API dies **before** job-creation commit | No durable job exists | Client checks via idempotency key, then resends once unaccepted confirmed |
| API dies **after** commit, before HTTP response | Job exists, client missed ID | Retry with same key/payload returns original job; no second job |
| Relay dies after publish, before setting `published_at` | Message is in broker, outbox still "pending" | Republish; consumer deduplicates/claims conditionally |
| Worker dies before claim | Message unprocessed | Broker redelivers or scheduler re-emits |
| Worker dies after claim, before side effect | Step is `RUNNING` with lease | Lease expires; verify effect journal, then claim/continue |
| Worker dies **after side effect**, before committing success | Provider may have created resource; DB unaware | Reconcile provider by operation key/UID; persist evidence, continue |
| Worker commits `SUCCEEDED` before ACK | DB already finished step | Redelivery does not reapply; ACK safely |
| Worker persists `RETRY_WAIT` then dies | `nextRunAt` is saved | Scheduler wakes step when due; never retries early |
| Scheduler dies after `BLOCKED → READY` before publish | Step is `READY` without queue message | Sweep `READY` and outbox to re-emit |
| Scheduler dies while waiting on approval | Job `WAITING_EXTERNAL`; callback may arrive | Signal ingress persists durably; scheduler resumes on restart |
| Callback arrives while workflow executor is down | Provider retries or ingress persists event | Process from inbox/signal store once worker returns; drop nothing |
| Two schedulers run during failover | Both may pick the same step | Transactions/CAS/unique events stop double unlocking and claiming |
| Restart after image deploy, before `Ready` | Desired config applied; readiness unconfirmed | Observe exact generation/image; do not re-patch blindly |
| DB restored from older backup | Commits newer than backup may be lost | Evaluate RPO, reconcile with provider inventory; do not claim zero data loss |

This matrix proves **there is no single generic "restart job" command** safe across all states. Depending on the crash point, recovery must republish messages, retry activities, wait for callbacks, or reconcile side effects.

## 5. Reconstructible job and step state machine

Define a durable per-step state machine:

~~~mermaid
stateDiagram-v2
    [*] --> BLOCKED
    BLOCKED --> READY: Dependencies met
    READY --> RUNNING: Claim lease + fencing
    RUNNING --> SUCCEEDED: Verify result + commit
    RUNNING --> RETRY_WAIT: Transient error, budget left
    RETRY_WAIT --> READY: nextRunAt reached
    RUNNING --> VERIFYING: Outcome uncertain
    VERIFYING --> SUCCEEDED: Provider confirms matching effect
    VERIFYING --> RETRY_WAIT: Confirmed safe to retry
    RUNNING --> WAITING_EXTERNAL: Wait for approval/callback/Ready
    WAITING_EXTERNAL --> READY: Valid signal
    WAITING_EXTERNAL --> SUCCEEDED: Completion condition verified
    RUNNING --> FAILED: Terminal error
    RUNNING --> CANCEL_PENDING: Cancel requested
    CANCEL_PENDING --> CANCELED: Remaining effects handled
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELED --> [*]
~~~

States carry different recovery rules after restart:

| State | Safe automatic action on restart? | Must never do |
| --- | --- | --- |
| `BLOCKED` | Check dependencies, unlock when satisfied | Run before dependencies |
| `READY` | Requeue/re-claim with concurrency guards | Trigger side effects without claiming |
| `RUNNING` | Respect valid leases; on expiry, classify and recover | Let a second worker commit while first still holds valid token |
| `RETRY_WAIT` | Compare `nextRunAt` and deadline; wake on schedule | Retry immediately just because scheduler restarted |
| `VERIFYING` | Query provider/resource by operation key | Issue fresh write commands while prior effect is unclear |
| `WAITING_EXTERNAL` | Check inbox/signals, deadlines, revalidate policy | Sleep worker in RAM or fabricate approvals |
| `SUCCEEDED` | Preserve result and unlock successors if unemitted | Re-run succeeded step due to duplicate message |
| `FAILED` / `CANCELED` | Keep terminal state; separate audit/cleanup operations | Silently flip back to `RUNNING` without valid revision/re-drive |

Overall job states can include `ACCEPTED`, `RUNNING`, `WAITING_APPROVAL`, `PARTIAL_ACTION_REQUIRED`, `SUCCEEDED`, `FAILED`, `CANCEL_REQUESTED`, and `CANCELED`. Multiple succeeded steps **do not imply** job success; the job completes only when business criteria and promised resource states are met.

## 6. A minimal durable schema

You can build an orchestrator on PostgreSQL or use an engine with persistent execution history. This condensed relational schema highlights what **must never live solely in RAM**:

~~~sql
CREATE TABLE platform_jobs (
    id                 UUID PRIMARY KEY,
    tenant_id          TEXT NOT NULL,
    requester_subject  TEXT NOT NULL,
    idempotency_key    TEXT NOT NULL,
    request_hash       TEXT NOT NULL,
    workflow_version   INTEGER NOT NULL,
    status             TEXT NOT NULL,
    request_snapshot   JSONB NOT NULL,
    deadline_at        TIMESTAMPTZ,
    created_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, requester_subject, idempotency_key)
);

CREATE TABLE platform_steps (
    id                 UUID PRIMARY KEY,
    job_id             UUID NOT NULL REFERENCES platform_jobs(id),
    step_key           TEXT NOT NULL,
    status             TEXT NOT NULL,
    attempt_count      INTEGER NOT NULL DEFAULT 0,
    lease_owner        TEXT,
    lease_until        TIMESTAMPTZ,
    fencing_token      BIGINT NOT NULL DEFAULT 0,
    next_run_at        TIMESTAMPTZ,
    deadline_at        TIMESTAMPTZ,
    external_op_key    TEXT NOT NULL,
    effect_status      TEXT NOT NULL DEFAULT 'NOT_SUBMITTED',
    input_snapshot     JSONB NOT NULL,
    output_snapshot    JSONB,
    resource_ref       TEXT,
    last_error_code    TEXT,
    updated_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (job_id, step_key),
    UNIQUE (job_id, external_op_key)
);

CREATE TABLE step_dependencies (
    step_id            UUID NOT NULL REFERENCES platform_steps(id),
    predecessor_id     UUID NOT NULL REFERENCES platform_steps(id),
    PRIMARY KEY (step_id, predecessor_id),
    CHECK (step_id <> predecessor_id)
);

CREATE TABLE outbox_events (
    id                 UUID PRIMARY KEY,
    job_id             UUID NOT NULL REFERENCES platform_jobs(id),
    event_type         TEXT NOT NULL,
    payload            JSONB NOT NULL,
    created_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at       TIMESTAMPTZ
);

CREATE TABLE external_signals (
    source             TEXT NOT NULL,
    event_id           TEXT NOT NULL,
    job_id             UUID NOT NULL REFERENCES platform_jobs(id),
    step_key           TEXT NOT NULL,
    provider_request_id TEXT,
    payload            JSONB NOT NULL,
    received_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    processed_at       TIMESTAMPTZ,
    PRIMARY KEY (source, event_id)
);
~~~

This schema is **illustrative**, not a production-ready migration. Add indexes on `status/next_run_at/lease_until`, status checks, same-job integrity on `step_dependencies`, partitioning/retention, optimistic CAS versions, audit/attempt history, and row-level permissions or tenant isolation.

Field design rules:

- `request_snapshot` and `workflow_version` freeze intent and semantics at job creation; never let updated template defaults silently alter running jobs.
- `external_op_key` must remain **stable across attempts** for the same side effect so post-crash lookups work.
- `effect_status` separates `NOT_SUBMITTED`, `SUBMITTED`, `VERIFYING`, and `CONFIRMED`; never equate timeouts with "nothing happened."
- `output_snapshot` keeps only data needed by downstream steps; store secret references from a secret manager, never raw tokens.
- `external_signals` captures callbacks arriving while executors are down; deduplicate by `source/event_id` while retaining version/attempt checks.
- `fencing_token` increments on ownership handoff and guards every state write.
- Durable `next_run_at` and `deadline_at` let schedulers restore schedules without in-memory timers.

## 7. Safe claiming with leases and fencing across worker restarts

The broker may redeliver a message to a new worker if the old worker paused or disconnected. Ensure only one attempt can commit state via **conditional claiming** against the source of truth.

~~~sql
-- PostgreSQL illustration: claim only a READY step, issuing a new token.
UPDATE platform_steps
SET status = 'RUNNING',
    attempt_count = attempt_count + 1,
    lease_owner = :worker_id,
    lease_until = now() + interval '90 seconds',
    fencing_token = fencing_token + 1,
    updated_at = now()
WHERE id = :step_id
  AND status = 'READY'
  AND (next_run_at IS NULL OR next_run_at <= now())
RETURNING job_id, step_key, external_op_key,
          attempt_count, fencing_token, lease_until;
~~~

Zero returned rows means a duplicate delivery, an unready/not-yet-due step, or an active claim elsewhere. Workers must **never** call providers without a valid claim.

On completion:

~~~sql
UPDATE platform_steps
SET status = 'SUCCEEDED',
    effect_status = 'CONFIRMED',
    output_snapshot = :verified_output,
    resource_ref = :resource_ref,
    lease_owner = NULL,
    lease_until = NULL,
    updated_at = now()
WHERE id = :step_id
  AND status = 'RUNNING'
  AND lease_owner = :worker_id
  AND fencing_token = :issued_fence
  AND lease_until > now()
RETURNING id;
~~~

In a real transaction, check the updated row count, unlock dependencies, and insert outbox events atomically. `lease_until > now()` rejects expired commits; if supporting lease renewals or commit grace windows, apply a consistent policy instead of dropping the check carelessly.

### Restart does not always mean the old worker is dead

During a network partition, Worker A can lose contact with the DB while **continuing to send API calls** to a cloud provider. The scheduler sees A's lease expire and assigns Worker B. When A reconnects, it tries committing with its stale fence.

Monotonically increasing fencing tokens stop A from overwriting **the job store**. If the provider ignores fencing, A can still cause external side effects. Layer idempotency keys, resource versions/preconditions, serialized resource writers, or a single desired-state controller.

**Leases bound execution rights in time; fencing orders owner generations; idempotency and reconciliation protect external effects.** All three complement one another.

## 8. Recovering a `RUNNING` step: never reset blindly to `READY`

A dangerous mistake is running on scheduler startup:

~~~sql
-- ANTI-PATTERN: risks duplicating side effects.
UPDATE platform_steps SET status = 'READY'
WHERE status = 'RUNNING';
~~~

This treats every `RUNNING` step as never started—even though some workers are still alive and others already sent database or repository creation calls.

Proper recovery requires at least **lease expiration + side-effect status + permission rechecks**:

~~~mermaid
flowchart TD
    A["Detect RUNNING step after restart"] --> L{"Lease still valid?"}
    L -->|Yes| W["Do not claim; wait for renewal or expiry"]
    L -->|Expired| S{"Side-effect evidence?"}
    S -->|Confirmed not submitted| R["READY if deadline/policy still valid"]
    S -->|Submitted or unclear| V["VERIFYING: reconcile with provider"]
    S -->|Already verified succeeded| C["Commit SUCCEEDED via allowed transition"]
    V --> E{"Provider observation"}
    E -->|Matches resource and intent| C
    E -->|Confirmed not applied, safe to retry| R
    E -->|Unclear or unsafe| M["NEEDS_PLATFORM_ACTION / preserve state"]
~~~

Example:

- Repo creation has `external_op_key=op71:repo` and status `SUBMITTED`.
- The worker restarts and loses the Git provider response.
- Recovery calls `FindRepository(serviceId)` and checks owner, template, and version.
- If the expected repo exists, record `repositoryId` and complete the step.
- If the provider returns `AlreadyExists` with a different owner, **do not** mark succeeded; raise a conflict for investigation.
- If the provider is eventually consistent, an early `404` does not prove absence; respect the provider contract before retrying.

A **successfully submitted** request does not mean the resource is `Ready`. For databases or Kubernetes Deployments, recovery must also verify resource conditions per step criteria—potentially entering `WAITING_EXTERNAL` to keep observing.

## 9. Multi-instance scheduler recovery algorithm

A scheduler typically has two responsibilities:

1. **Dispatching work:** picking `READY` steps, due timers, and newly unlocked successors, emitting outbox events.
2. **Repairing stuck states:** detecting expired leases, orphan jobs, unpublished outbox events, or unprocessed callbacks.

After restarts, recovery runs **periodically and at startup**. Never let 20 Pods wake up and scan and process the entire table uncoordinatedly.

### Conditional distributed scanning

One option uses PostgreSQL `SELECT ... FOR UPDATE SKIP LOCKED` so multiple instances split rows cleanly. Illustrative example:

~~~sql
BEGIN;

SELECT id, job_id, status, lease_until, next_run_at,
       effect_status, external_op_key
FROM platform_steps
WHERE
      (status = 'RUNNING' AND lease_until < now())
   OR (status = 'RETRY_WAIT' AND next_run_at <= now())
   OR (status = 'READY')
ORDER BY updated_at, id
FOR UPDATE SKIP LOCKED
LIMIT 100;

-- Per row: check eligibility, deadlines, effect status,
-- job state, policy, resource concurrency; run conditional updates,
-- insert outbox, or mark VERIFYING inside the transaction.

COMMIT;
~~~

This is a **SQL sketch**, not copy-paste production code: `OR` predicates can scan broadly, so add targeted indexes, bounded batches, and keep transactions short. Never call provider APIs **inside** a DB transaction or hold row locks across network I/O.

For expired `RUNNING` steps, the transaction should only **claim recovery rights or transition to `VERIFYING`**; actual provider verification runs afterward as an activity with its own lease/fence. If two schedulers inspect the same step during failover, conditional updates and fresh tokens ensure only one recovery claimant commits.

### Recovery loop pseudocode

~~~python
async def recovery_tick():
    # Illustrative adapters; state transitions require transactions/CAS.
    candidates = await store.claim_recovery_batch(
        max_items=100,
        lease_duration_seconds=60,
    )

    for item in candidates:
        if item.job.is_terminal:
            await store.record_noop_if_current(item)
            continue

        if item.status == "RETRY_WAIT":
            if item.next_run_at <= utc_now() and not item.deadline_expired:
                await store.make_ready_with_outbox_if_current(item)
            continue

        if item.status == "READY":
            await store.ensure_dispatch_outbox_if_current(item)
            continue

        if item.status == "RUNNING" and item.lease_expired:
            if item.effect_status == "NOT_SUBMITTED":
                await store.make_ready_if_safe_and_current(item)
            else:
                await store.mark_verifying_if_current(item)
                await store.schedule_effect_reconciliation(item)
            continue

    await outbox_relay.publish_pending_batch()
~~~

`claim_recovery_batch` must prevent two schedulers from owning the same candidate simultaneously, or every `*_if_current` call must check version/fence on commit. Production implementations also handle `WAITING_EXTERNAL`, approval deadlines, signal inboxes, orphan jobs, cancellations, policy rechecks, and load shedding.

**Leader election is an optimization, not a sole correctness guarantee.** If split-brain leaves two schedulers believing they are leader, DB transactions/CAS and idempotency preserve correctness. Never rely solely on an in-memory leader flag.

## 10. Retries, timers, and deadlines must outlive processes

Suppose a worker hits registry `503` at `09:00` and schedules a retry in 20 seconds. If the scheduler restarts at `09:05`, it must not treat this as **attempt 1 from scratch** or dump all steps into the queue immediately.

Persist:

- `attempt_count` — attempts **started** per consistent rules.
- `next_run_at` — earliest eligible retry timestamp.
- `deadline_at` for both step and operation.
- `last_error_code`, retry policy/version, provider `Retry-After` if given.
- `effect_status` to prevent blind write retries.
- Computed `jitter/backoff` or enough inputs to keep schedules consistent.

Example state:

~~~json
{
  "operationId": "op_719",
  "step": "resolve_image",
  "status": "RETRY_WAIT",
  "attemptsStarted": 2,
  "maxAttempts": 5,
  "nextRunAt": "2026-12-01T09:00:20Z",
  "stepDeadlineAt": "2026-12-01T09:02:00Z",
  "lastError": "REGISTRY_UNAVAILABLE"
}
~~~

If current time passed `nextRunAt` while the scheduler was down, the step is **eligible to run**, not exempt from system limits. Apply batching, concurrency caps, rate limits, and deadline checks. If the deadline already expired, transition to failed/needs action rather than launching an expired attempt.

### Clocks and deadlines

Within one process, use a **monotonic clock** for local durations and timeouts; persist durable deadlines in UTC in the database. Across nodes, synchronize clocks and avoid trusting client-supplied timestamps. Using DB `now()` in SQL reduces worker-to-worker skew, while requiring awareness of database transaction timestamp semantics.

Never call `sleep(86400)` in a worker to wait a day for approval. Persist `WAITING_EXTERNAL + deadlineAt` and wake via durable timers or signals, returning workers to the pool meanwhile.

## 11. Callbacks and approvals arriving while the executor is down

A production database workflow may be awaiting approval. While the workflow executor restarts, an authorized approver clicks Approve, or the provider delivers a `DatabaseReady` webhook. If signals target a specific old Pod IP and vanish, jobs hang forever.

Durable ingress design:

~~~mermaid
sequenceDiagram
    actor Approver as Approver / Provider
    participant Ingress as API/Webhook ingress
    participant DB as Signal inbox + job store
    participant WF as Workflow executor
    participant Worker as Step worker

    Approver->>Ingress: Approval/callback with correlation
    Ingress->>Ingress: Authn, authz/signature check, schema
    Ingress->>DB: Commit eventId, jobId, safe payload
    DB-->>Ingress: Durable commit
    Ingress-->>Approver: ACK per contract
    Note over WF: Executor may be restarting
    WF->>DB: After restart: read pending signals
    WF->>DB: Validate state/version/attempt, mark processed
    WF->>Worker: Wake step if preconditions met
~~~

Rules:

1. **Early signals:** callbacks may arrive before a step enters `WAITING_EXTERNAL`. Store the correlated event and apply it once ready.
2. **Duplicate signals:** deduplicate callbacks using `source + eventId`. For approvals, use versioned decisions bound to approver identity.
3. **Late signals:** stale attempts/generations must never close active attempts directly; record evidence and reconcile side effects as needed.
4. **Spoofed callbacks:** verify HMAC/mTLS/tokens per contract, match stored provider requests and tenant—never trust self-declared job IDs.
5. **Policy shifts:** prior approvals are not permanent licenses; recheck permissions before privileged side effects.
6. **Never ACK before commit:** returning ACK prior to durable persistence risks losing the signal permanently.
7. **Minimize sensitive payloads:** store references and minimal fields; restrict retention and read access on workflow history.

An event being **successfully received** does not guarantee the step transition was applied. When ingress and executor are decoupled, track `RECEIVED → PROCESSED/IGNORED` and recover stuck inbox signals too.

## 12. Reconciliation after restart: verifying external side effects

Recovering solely from the job store fails when a provider completed an operation right before a worker crashed without committing. Include **effect reconciliation** in recovery.

Kubernetes Deployment example:

- IDP records the desired generation and approved image digest.
- Worker patches or controller applies desired state.
- Worker restarts while waiting for `Ready`.
- Recovery inspects `metadata.generation`, `status.observedGeneration`, desired image, and rollout conditions.
- Complete the step only once **matching generation/image and readiness** are verified; if still progressing, keep observing rather than re-patching.

For Git providers or cloud DBs:

| Side effect | Facts to reconcile | What not to do |
| --- | --- | --- |
| Repository | Stable ID/name, owner/team, template commit, existence | Create a new randomly named repo after timeout |
| CI pipeline | Pipeline/project ID, config revision, enabled status | Create multiple pipelines if prior request succeeded |
| Namespace/quota | Namespace UID, owner labels, quota/resource version | Delete/overwrite a same-named namespace owned by another tenant |
| Database | Provider request ID, resource UID, tenant/account/region, `Ready` status | Blindly create a second DB when response drops |
| Deployment | Desired image/generation and observed readiness | Declare success from an older generation's condition |
| Credential/secret | Reference, granted scope, validity, owner | Store raw secrets in event/job history for "easy resume" |
| Service catalog | Entity ID, owner, revision, repo/resource links | Overwrite newer metadata with stale snapshots |

### Pseudocode for a resumable write step

~~~python
async def ensure_namespace(intent, external_op_key):
    current = await kube.find_namespace(
        cluster=intent.cluster,
        namespace=intent.namespace,
    )

    if current is not None:
        require_matching_owner(current, intent.tenant, intent.service)
        require_compatible_configuration(current, intent)
        return {
            "namespace_uid": current.uid,
            "status": "CONFIRMED",
        }

    # Creation must use stable name/owner; races resolved via conflict.
    try:
        created = await kube.create_namespace(
            name=intent.namespace,
            labels=owner_labels(intent),
            operation_key=external_op_key,
        )
        return {"namespace_uid": created.uid, "status": "CONFIRMED"}
    except AlreadyExists:
        current = await kube.find_namespace(
            cluster=intent.cluster,
            namespace=intent.namespace,
        )
        require_matching_owner(current, intent.tenant, intent.service)
        return {"namespace_uid": current.uid, "status": "CONFIRMED"}
    except AmbiguousWriteTimeout:
        return {"status": "VERIFYING"}
~~~

This pseudocode is illustrative. Not all Kubernetes APIs accept `operation_key`; real code uses metadata/labels/annotations, field ownership, and actual API semantics. Since check-then-create is non-atomic, enforce unique names/preconditions, serialization, or conflict-aware reconcilers.

**Reconciliation does not mean re-running every operation.** It starts by **observing** the source of truth and mutates only after confirming intent remains valid, permissions still hold, and repeating the side effect is safe.

## 13. Scheduler failover and avoiding a "recovery storm"

When a scheduler restarts, a backlog of thousands of `READY` jobs, due timers, and expired leases may await it. An unbounded recovery sweep can spike queues, overload providers, and trigger a fresh outage right as the control plane comes back.

Practical limits:

| Control | Role | Illustrative example |
| --- | --- | --- |
| Bounded batch scans | Avoid long DB locks | 100 candidates per sweep |
| Per-provider rate limit | Respect cloud/Git/CI quotas | Token bucket per account |
| Per-tenant fairness | Prevent one team from starving others | Per-tenant concurrency caps |
| Catch-up jitter | Spread retries after downtime | Avoid synchronized startup bursts |
| Global concurrency cap | Protect worker pools, DB, and providers | Cap concurrent effect reconciliations |
| Deadline checks | Drop expired attempts | Expired jobs do not replay endlessly |
| Priority | Order steps by impact and urgency | Avoid starving low-priority jobs indefinitely |
| Circuit breaker | Shed load while dependencies recover | Pause callbacks/polls to failing providers |
| Backpressure | Slow new intake when backlog grows too large | API returns clear status and policy limits |

**Never blindly "retry everything" when the control plane returns.** Classify first: `READY` dispatches normally; due `RETRY_WAIT` schedules; stale `RUNNING` reconciles; `WAITING_EXTERNAL` checks signals/deadlines; `SUCCEEDED` never reruns.

### A predictable recovery sequence

Suppose the platform suffered a 10-minute outage. On recovery:

1. Verify DB/schema health, read/write capability, and workflow-version compatibility.
2. Start the outbox relay to flush already-committed unpublished events.
3. Begin bounded scans, prioritizing side-effect verifications and urgent deadlines.
4. Pace due jobs into queues within quotas and provider health limits.
5. Process saved callbacks, timers, and approvals.
6. Reconcile resource states before updating developer-facing job statuses.
7. Monitor backlog, orphan jobs, and recovery lag; never close the incident solely because Pods show `Running`.

Exact ordering varies by architecture, yet **DB/schema compatibility and safety guards must be verified before initiating any new side effects**.

## 14. Graceful shutdown is an optimization; durable recovery is the guarantee

During Kubernetes rollouts, Pods receive a termination signal and `terminationGracePeriodSeconds`. A worker should:

- Stop accepting new claims.
- Let short in-flight attempts finish if time allows.
- Renew or release leases **transactionally**, recording checkpoints/`VERIFYING` when side-effect outcomes are uncertain.
- Flush pending state updates cleanly without pretending perfection in all cases.
- Close connections cleanly, avoiding lost ACKs after commits whenever possible.

Condensed Deployment example:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: idp-worker
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
  selector:
    matchLabels:
      app: idp-worker
  template:
    metadata:
      labels:
        app: idp-worker
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: worker
          image: registry.example.internal/idp-worker:<version>
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
          livenessProbe:
            httpGet:
              path: /live
              port: 8080
~~~

This manifest is an architectural example and omits production resource requests, security contexts, NetworkPolicies, ServiceAccounts, PDBs, and tuned liveness probes.

**Never rely on graceful shutdown for correctness.** Pods still suffer `SIGKILL`, nodes lose power, and containers OOM before cleanup hooks run. If `kill -9` loses a job, the architecture is not truly durable.

### Readiness vs. liveness

- **Readiness** stops new deliveries while draining or when core dependencies are down.
- **Liveness** restarts wedged processes, though overly aggressive settings cause crash loops that interrupt jobs.
- **Startup probes** help workers with slow initialization.
- Passing health checks alone never proves queue/DB recovery finished.

Consider deploying **workers** and **schedulers/recovery** separately with distinct quotas, permissions, and scaling policies so resource execution stays decoupled from global orchestration.

## 15. Scheduler leader election and split-brain

Some architectures elect one scheduler leader to avoid duplicate dispatches. When the leader loses network or restarts, another instance takes over. The hazard is **two instances believing they are leader simultaneously**, especially under coordination partitions.

Safe pattern:

- Leader election hints which instance **should** drive work to cut contention.
- Every critical state change still relies on **transactions/CAS/unique constraints/fencing**.
- A `READY` step permits at most one valid claim.
- Outbox events carry stable IDs and consumers tolerate duplicates.
- Resource-level side effects still enforce idempotency and version checks.

Never rely on an in-memory `isLeader=true` flag as your sole data guard. When coordinating via TTL locks, design for stale-owner hazards and monotonic tokens.

### Controlling concurrent schedulers unlocking successors

Suppose independent steps `CreateRepo` and `CreateNamespace` finish concurrently, and two schedulers inspect `Deploy`. Ensure `Deploy` transitions from `BLOCKED` to `READY` **only once all dependencies are SUCCEEDED**, and outbox events unlocking it cannot trigger duplicate side effects.

In PostgreSQL, lock the job/successor row or use conditional updates in the same transaction. Even if two schedulers emit `StepReady`, conditional worker claims prevent duplicate execution. Never evaluate dependencies in one process and write state in another without a version guard.

## 16. Recovering across workflow, template, or schema upgrades

A job started yesterday on workflow version 3 may be awaiting approval today when the platform team rolls out version 4. If the new coordinator recognizes only v4 step names and outputs, in-flight v3 jobs stall or fail.

Versions to persist:

| Version/reference | Why preserve it | Risk if omitted |
| --- | --- | --- |
| `workflow_version` | DAG, transition rules, activity types | Removed old handlers break resuming jobs |
| `template_commit` / `template_version` | Repository or manifest content to reproduce | Restart scaffolds service from a mismatched template |
| `step_input_schema_version` | Decode legacy step inputs | New workers misparse or drop fields |
| `output_schema_version` | Read legacy step outputs | Successors fail to read outputs |
| `event_schema_version` | Consume callbacks/outbox emitted by old versions | New consumers crash on or drop messages |
| `policy_decision_ref` | Audit why job was admitted | Cannot explain historical approval decisions |
| **Current policy** | Recheck authorization at execution time | Continues executing newly forbidden actions |

Handle two requirements simultaneously:

1. **Preserve historical intent and data** as committed so jobs remain deterministic/reproducible.
2. **Enforce current safety checks** before privileged side effects because permissions and policies evolve while jobs wait.

In deterministic-replay workflow engines, altering branch or activity order breaks replay of older histories. Use engine versioning/patching/migration rather than mutating orchestration code under active jobs. In custom orchestrators, retain legacy handlers or tested migrations for active `step_type`s.

### Upgrades must not strand in-flight jobs

During rolling upgrades, old and new workers coexist. Database schemas need **expand → migrate → contract** phases or verified backward compatibility. Remove old fields/handlers only once zero active jobs depend on them, or after explicit migration/auditing.

## 17. Security when recovered workers run with fresh credentials

A job accepted under yesterday's user permissions should not retain unconditional execution rights today merely because it sits in the database. Upon restart, a fresh worker obtains new workload identity credentials. Recheck:

- **Current tenant/service owner** from the catalog/trusted source.
- **Current policy/environment rules** for production, registries, quotas, and cloud accounts.
- **Approval** still unexpired, matching scope and authorized approver.
- **Resource mapping** still resolves to the expected cluster/namespace/account.
- **Worker identity** holds only least privilege for that activity type.
- **Secret references** resolved fresh from the secret manager; never cache tokens in workflow history.
- **Re-drives** of old jobs run only after re-authorization and side-effect state checks.

If the policy engine is unreachable, workers must never infer `ALLOW` merely because the job exists. The platform contract should fail closed with bounded retries on the policy check itself, keeping privileged actions protected.

### Tenant isolation across restores and replays

A late callback or queue message may carry a valid `jobId` yet point to a resource whose ownership changed. Workers must never trust self-declared tenant fields in messages; verify against the job store, catalog, and provider correlation. Operation status APIs must also enforce authorization; knowing an ID never grants access to another tenant's logs, secret references, or resources.

## 18. Distinguishing worker recovery, scheduler recovery, and disaster recovery

Different failures affect different layers and guarantees:

| Failure tier | What likely survives | Recovery approach |
| --- | --- | --- |
| **Worker process restart** | DB, broker, scheduler, and providers stay up | Lease expiry/reclaim, side-effect reconciliation, continue attempt |
| **Scheduler restart / leader failover** | Workers and DB may keep running | Reconcile `READY/RETRY_WAIT`, outbox, orphan jobs, leader fencing |
| **Broker restart/outage** | DB still holds jobs/outbox | Recover relay/dispatch, tolerate redelivery, monitor queue backlog |
| **API/control plane restart** | Durable job store | Resume via idempotency keys, read operation state, scheduler continues |
| **Brief DB failover** | Committed data survives per replication config | Controlled transaction retries; never guess commit outcome blindly |
| **DB data loss requiring backup restore** | Recent commits after backup may be gone | Apply real RPO/RTO, reconcile provider inventory, outbox/inbox, handle orphans |
| **Region/cluster outage** | May lose broker/DB or target systems | DR plan, replication, runbooks, recovery ordering, ownership |

**Restart recovery is not disaster recovery.** If the database loses committed rows, restarting workers cannot fulfill a "zero lost jobs" promise. You need backups, replication, tested restores, provider inventory reconciliation, and an explicit Recovery Point Objective (RPO).

Two reference targets:

- **RTO (Recovery Time Objective):** target time to restore orchestration/service functionality after an outage.
- **RPO (Recovery Point Objective):** maximum acceptable committed data/time loss when restoring from backups/replicas.

An IDP might target a few minutes for scheduler recovery and low RPO on the job store, grounded in org requirements, replication topology, and real drills—not default promises.

## 19. Developer-facing status during restarts

Users should never see "Create service failed" just because a worker Pod restarted. The status API should communicate that work remains durably persisted and show which step is progressing.

Intake example:

~~~http
POST /v1/services HTTP/1.1
Authorization: Bearer <user-access-token>
Idempotency-Key: create-billing-71
Content-Type: application/json

{"serviceName":"billing-api","template":"http-service","environment":"dev"}
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_billing_71
Content-Type: application/json

{"operationId":"op_billing_71","status":"ACCEPTED"}
~~~

During service recovery, the operation can return:

~~~json
{
  "operationId": "op_billing_71",
  "status": "RUNNING",
  "phase": "Verifying namespace provisioning",
  "currentStep": "ensure_namespace",
  "recovery": {
    "inProgress": true,
    "reasonCode": "WORKER_RESTARTED",
    "userAction": "NONE"
  },
  "resources": [
    {
      "type": "Repository",
      "ref": "git/billing-api",
      "status": "CONFIRMED"
    }
  ],
  "links": {"self": "/v1/operations/op_billing_71"}
}
~~~

This is an **illustrative contract**, not a mandatory standard. Technical details like `fencing_token` do not need to be exposed to developers, yet the UI should show whether the platform is **verifying, auto-retrying, or awaiting user/platform action**.

### Helpful public status semantics

| Public status | Meaning | What developers should do |
| --- | --- | --- |
| `ACCEPTED` | Request durably committed | Track operation ID |
| `QUEUED` | Waiting for worker/slot | Do not submit a new request |
| `RUNNING` | A valid step is executing | Monitor active step |
| `RECOVERING` / `VERIFYING` | Reconciling state after interruption | Monitor; avoid creating duplicate resources |
| `RETRY_WAIT` | Transient retry scheduled | Check `nextRetryAt` |
| `WAITING_APPROVAL` | Awaiting valid decision | Authorized approver approves per workflow |
| `PARTIAL_ACTION_REQUIRED` | Side effects exist, needs input/decision | Review inventory and guidance |
| `NEEDS_PLATFORM_ACTION` | Recovery paths exhausted or outcome unclear | Track investigation ID / runbook |
| `SUCCEEDED` | Promised final conditions verified | Use the repository/service/URL |

Never show "99% complete" just because prior steps finished; one provisioning step can outweigh all earlier steps combined. Never regress `SUCCEEDED` back to `RUNNING` on a stale post-restart callback; guard transitions by event/attempt/version.

## 20. Recovery-focused observability and alerting

A platform that survives restarts without losing jobs still gives poor UX if resuming takes hours. Measure **recovery speed and quality**, not just Pod `Ready` counts.

| Metric | Operational question | Anomaly signal |
| --- | --- | --- |
| `worker_restarts_total` | Are workers restarting frequently? | OOMs, liveness crash loops |
| `recovery_candidates_total{state}` | How many steps need recovery per state? | Growing backlog post-incident |
| `expired_leases_total` | How many attempts lost leases mid-work? | Slow workers, pauses/network partitions |
| `lease_takeover_total` | How often do new workers take over? | Pod churn or overly tight lease timeouts |
| `stale_results_rejected_total` | How many stale fence/attempt commits were blocked? | Races and delayed responses |
| `outbox_publish_lag_seconds` | Delay from DB commit to broker publish? | Stalled relay or congested broker |
| `ready_step_age_seconds` | How long do `READY` steps sit waiting? | Under-provisioned scheduler |
| `retry_due_age_seconds` | How long do due timers sit unprocessed? | Slow recovery sweeps |
| `orphan_jobs_detected_total` | `RUNNING` jobs with zero active steps? | Dropped signals or stuck logic |
| `ambiguous_side_effects_total` | How many effects are stuck in `VERIFYING`? | Duplicate/orphan resource risk |
| `signal_inbox_age_seconds` | How long do valid callbacks sit unapplied? | Down executor or schema incompatibility |
| `workflow_recovery_duration_seconds` | Time from disruption until job resumes? | Missing recovery SLO |
| `time_to_first_deploy_seconds` | When do developers get usable output? | End-product impact |

Keep metric labels low-cardinality (`step_type`, `source`, `environment`, `error_code`); omit `jobId`, `operationId`, and usernames from labels. Put detailed IDs in access-controlled logs and traces.

Structured logs should capture `correlationId`, `jobId`, `stepKey`, `attemptId`, `fence`, `previousState`, `newState`, `recoveryReason`, `resourceRef`, `policyDecisionRef`, and timestamps. Never log tokens, kubeconfigs, credentials, or sensitive payloads.

### Alerts must reflect genuinely stuck jobs

A single Pod restart need not page on-call if jobs resume smoothly within SLO. Better alert signals include:

- Jobs stuck `RUNNING` with no active lease, pending step, or recovery progress.
- `READY`/`RETRY_WAIT` steps past due without dispatch.
- Signal inbox backing up while executors appear healthy.
- Long-running `VERIFYING` states on costly or privileged side effects.
- Growing outbox lag stalling job progress.
- Mismatches between the job store and resource inventory.

This prioritizes **self-service completion reliability** over raw container uptime.

## 21. Runbook for verifying state after a disruptive restart

A practical runbook starts by **reading durable state and evidence**, never "retry all."

### Step 1: Confirm blast scope

Determine whether the outage was a single worker restart, scheduler failover, broker outage, or DB failover. Check affected job count and backlog age rather than assuming every job died.

### Step 2: Verify the source of truth

Confirm the DB/workflow history is readable, writable, and schema-compatible. For a specific operation, inspect its request snapshot, versions, job status, step statuses, attempts/leases, and `external_op_key`.

### Step 3: Triage steps by state

- `SUCCEEDED`: preserve outcome, do not re-run.
- `READY`: dispatch via conditional claim.
- `RETRY_WAIT`: resume once due if policy and budget still permit.
- `RUNNING` with valid lease: avoid premature takeover.
- `RUNNING` with expired lease: initiate recovery and reconciliation.
- `WAITING_EXTERNAL`: check pending signals, approvals, and deadlines.
- `VERIFYING`: inspect provider state; do not blindly recreate.
- `FAILED` or `PARTIAL`: re-drive only with valid business authorization.

### Step 4: Inspect side effects and permissions

Verify resource IDs, owners, generations, and live state in Git/CI/cloud/Kubernetes. Confirm tenant, current approval, quota, and privilege bounds. Never delete data-bearing resources just to "clear stuck jobs."

### Step 5: Resume cleanly

Use official scheduler/inbox/outbox flows rather than firing ad-hoc privileged scripts bypassing authorization. Process only eligible steps within batch/rate caps, committing via fencing.

### Step 6: Verify from the developer's perspective

Check that the operation API reports accurate current steps, wait reasons, and next actions. If `SUCCEEDED`, verify the URL/resource works per contract. If manual intervention is required, provide resource inventory, correlation ID, and owner.

### Step 7: Capture lessons learned

Review restart root cause, recovered job count, late callbacks, recovery duration, idempotency gaps, and updates needed for runbooks or chaos tests.

## 22. Chaos testing and fault injection at boundaries

To prove recoverability, **deliberately inject failures** in safe test environments rather than testing only happy paths.

| Test scenario | Required outcome |
| --- | --- |
| Kill API right before job-creation commit | No phantom accepted job; client idempotency behaves cleanly |
| Kill API after commit, before HTTP response | Retry with same key/payload returns original operation |
| Kill relay after publish, before `published_at` | Event republishes without duplicating side effects |
| Kill worker after claim, before provider call | Lease expires and step recovers cleanly |
| Kill worker after repo creation, before commit | Recovery detects existing repo; no duplicate created |
| Kill worker after `SUCCEEDED` commit, before ACK | Broker redelivery does not re-execute step |
| Kill worker while step is in `RETRY_WAIT` | Retry never fires earlier than `nextRunAt` |
| Kill scheduler right after marking successor `READY` | Outbox/sweep restores dispatch |
| Stop all workers and schedulers while DB/broker stay up | Restart resumes exact steps from durable state |
| Provider/approver sends approval while executor is stopped | Event persists and applies on restart without loss |
| Callback arrives before step enters `WAITING_EXTERNAL` | Ingress persists durably and applies once ready |
| Duplicate or stale-attempt callback | Inbox/version blocks bad writes; evidence kept |
| Lease A expires while A stays alive; B takes over | A cannot commit to job store with stale fence; side effect guarded/reconciled |
| Kubernetes patch succeeds then response times out | Recovery observes matching generation; no blind re-patch |
| DB restart/failover during outbox commit | Distinguishes committed vs. rolled back; no duplicate business intent |
| Two schedulers act as leader briefly | Conditional transitions/unique keys preserve correctness |
| Workflow code upgraded while job waits | In-flight job resumes via compatible handler/schema |
| Policy revoked before worker resumes | Refuses privileged side effect despite existing job |
| Large queue backlog after restart | Recovery paces dispatch; no provider retry storm |
| Canceled mid-recovery | No new actions post-cancel; prior effects reconciled |
| Backup restore drops recent job state | Detects RPO gap, reconciles resource inventory; never claims zero data loss |

**PASS criteria** must assert real job and provider state—not merely "Pods restarted" or "no exceptions." Every test should verify created resource counts, versions/owners, processed events, audits, and operation UX.

### Self-assessment

**Question 1.** A worker commits `step=SUCCEEDED` and dies before ACKing the message. When the broker redelivers, should the step run again?  
**Answer:** No. Consumers check durable state/inbox; if the step already succeeded for that intent, ACK the duplicate without repeating side effects.

**Question 2.** A worker loses network after calling `CreateDatabase`. Its lease expires and a new worker takes over. Should the new worker call `CreateDatabase` immediately?  
**Answer:** No. Outcome is uncertain. Reconcile using operation key/provider request ID, and retry only when confirmed safe or covered by provider idempotency.

**Question 3.** A scheduler restarts after 10 minutes of downtime and sees 5,000 `RETRY_WAIT` steps past due. Should it dispatch all 5,000 retries immediately?  
**Answer:** No. Apply batch limits, per-provider rate limits, per-tenant fairness, jitter, deadline checks, and dependency health checks; handle expired jobs appropriately instead of blindly retrying.

**Question 4.** A user approves a request while the workflow executor is down. How do you ensure the approval is not lost?  
**Answer:** Ingress authenticates, authorizes, and commits the signal to a durable inbox before ACKing; the executor processes pending signals after restart with deduplication, version, and approval checks.

**Question 5.** Why is leader election alone insufficient to guarantee only one scheduler processes a job?  
**Answer:** Split-brain or overlapping failovers can still produce two concurrent schedulers; use database transactions/CAS/fencing and downstream idempotency.

**Question 6.** A DB is restored from an older backup while the cloud provider created resources after the backup timestamp. Will restarting workers automatically fix everything?  
**Answer:** Not reliably. That is a disaster recovery / RPO scenario requiring provider inventory and operation-key reconciliation to detect missing commits and orphan resources before resuming.

## 23. Operational readiness checklist for recovery

1. **Durable intake:** return `202` only after committing job and outbox; idempotency keys handle client retries.
2. **Persist everything needed to resume:** request snapshot, workflow version, DAG, step statuses, attempts, leases/fencing, deadlines, retry times, effect keys, and outputs.
3. **Never depend on RAM:** workers hold no sole state; timers, approvals/callbacks, and retries are durably persisted.
4. **Conditional claims:** state and lease/fencing decide write authority; redeliveries never blindly spawn new attempts.
5. **Classify post-crash side effects:** not submitted, confirmed applied, or unclear; `UNKNOWN_OUTCOME` reconciles before retrying.
6. **Transactional state/outbox boundaries:** commit step completion alongside unlocking successors; relays and consumers tolerate duplicates.
7. **Inbox and signal recovery:** support early, duplicate, and late callbacks with correlation/tenant/attempt/version checks.
8. **Scheduler reconciliation:** sweep `READY, RETRY_WAIT, expired RUNNING, WAITING_EXTERNAL, VERIFYING`, detect orphans, and process in batches.
9. **Bounded catch-up:** quotas, rate limits, backoff, jitter, deadlines, and circuit breakers keep restarts from triggering new outages.
10. **HA without sacrificing correctness:** leader election assists, never replaces DB CAS/unique constraints and fencing.
11. **Graceful shutdown plus crash tolerance:** draining optimizes rollouts; sudden `kill -9` must still resume safely.
12. **Versioning and migrations:** keep workflow/template/input/output/event schemas compatible with active jobs.
13. **Recheck policy on resume:** verify permissions, approvals, resource mappings, and tenant isolation before privileged effects.
14. **Observe recovery:** monitor lag, lease takeovers, stale writes, orphan jobs, ambiguous effects, RTO/RPO, and time-to-ready.
15. **Regular chaos tests:** kill at every commit/ACK/provider boundary, test callbacks during downtime, split-brain, restart storms, and DB failovers.

## Key takeaways

**Recovery does not mean "start over from scratch."** An IDP survives worker or orchestrator restarts when intents, step states, retry schedules, pending signals, and side-effect evidence are all durably persisted. After an outage, the scheduler identifies eligible steps; workers claim via leases/fencing; activities reconcile uncertain provider states; outbox/inbox preserve signals without loss; and policies and intent versions are rechecked before privileged actions.

A sound design does not promise every message arrives once or every process shuts down gracefully. It guarantees **you can verify how far work got, resume the exact remaining work, prevent uncontrolled duplicate resources, and explain progress to developers**. That makes Internal Developer Platform golden paths both resilient to crashes and safe in daily operations.
