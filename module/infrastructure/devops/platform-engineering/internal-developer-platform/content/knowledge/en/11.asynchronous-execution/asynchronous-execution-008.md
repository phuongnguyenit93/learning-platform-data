# Handling Partial Success and Compensating Actions Across Multiple Systems

A **Create service** button in an **Internal Developer Platform (IDP)** can trigger multiple independent systems: creating a repository from a template in a Git provider, configuring CI/CD, registering the service catalog, provisioning a Kubernetes namespace and quota, creating a cloud database, and deploying the application. Each system has its own state, permissions, latency, and retry policies. **There is no single spanning ACID transaction** ensuring either every system changes or none changes.

Suppose the repository and pipeline were created and the namespace was provisioned, yet the database is rejected by policy or the Deployment fails to reach `Ready`. The IDP must answer: *is what was already created still usable; should we fix and continue or clean up; which resources are allowed to be deleted; who owns the decision; and what state will the user see?*

This is the problem of **partial success** and **compensation** in asynchronous execution. Within the `DEVOPS_INTERNAL_DEVELOPER_PLATFORM` module, the goal is designing the platform as **an internal product**: developers self-serve services, resources, and deployments along golden paths while the service catalog, templates, self-service API, and policy guardrails maintain correctness even when a multi-system workflow only partially succeeds.

This lesson explains how to model per-step outcomes, choose between **forward recovery** and **compensation**, build a durably persisted Saga, protect data and privileges, handle failures inside compensation itself, and deliver clear UX.

## 1. Where does partial success happen?

Consider onboarding `billing-api` for `team-billing`:

| Step key | System | Effect | Outcome in scenario |
| --- | --- | --- | --- |
| `A` | Self-service API / policy | Validate requester and template | `SUCCEEDED` |
| `B` | Git provider | Create repository from template | `SUCCEEDED` |
| `C` | CI provider | Configure pipeline | `SUCCEEDED` |
| `D` | Service catalog | Register entity and owner | `SUCCEEDED` |
| `E` | Kubernetes | Provision namespace and quota | `SUCCEEDED` |
| `F` | Cloud database provider | Request DB provisioning and check `Ready` | `FAILED` due to disallowed region |
| `G` | Kubernetes / GitOps | Deploy application | `BLOCKED` due to dependency `F` |
| `H` | Portal | Publish onboarding outcome | Incomplete |

~~~mermaid
flowchart TD
    A["A. Validate & policy"] --> B["B. Repository"]
    B --> C["C. CI pipeline"]
    B --> D["D. Service catalog"]
    A --> E["E. Namespace & quota"]
    C --> F["F. Provision DB"]
    D --> F
    E --> F
    F -->|Succeeded| G["G. Deploy & await Ready"]
    G --> H["H. Onboarding complete"]
    F -->|Failed| X{"Recovery decision?"}
    X -->|Fix and continue| R["Keep valid resources, fix region"]
    X -->|Clean up reversible parts| K["Run compensation plan"]
    X -->|Cannot decide automatically| M["PARTIAL_NEEDS_ACTION"]
~~~

If the IDP merely sets `job.status=FAILED`, crucial facts are lost: the repository, pipeline, catalog entry, and namespace **already exist**. A developer clicking Create again hits name collisions or spawns duplicate resources. Platform operators also struggle to know what to clean up versus keep for remediation.

**Principle:** overall job status and per-system side-effect state must be managed separately. Step `F` failing does not turn earlier succeeded side effects into "never happened."

## 2. Local transactions vs. cross-system operations

A PostgreSQL transaction can atomically update job state, step state, and an outbox event together. It **cannot** automatically roll back a repository created on a Git provider or a database provisioned via a cloud API.

| Layer | Atomic transaction possible? | Limits |
| --- | --- | --- |
| Single IDP database | Yes, with appropriate transaction and isolation | Applies only to data within that transaction |
| Job state + outbox in same DB | Yes | Relay may publish duplicates; consumers must be idempotent |
| Git provider and Kubernetes | No shared ACID transaction in typical designs | Each commits independently |
| Cloud database and service catalog | No cross-provider atomic rollback | Deleting a DB can lose data; catalog updates may already have been read |
| Approval and permission grants | Not a single simple transaction | Permissions/policies can change over time |
| Sent notifications | Usually cannot "unsend" what recipients saw | Can only send follow-up corrections when appropriate |

Therefore **compensation is not a database rollback**. It is *a new business activity* intended to mitigate or clean up the effects of a completed step.

For instance, to "compensate" repository creation, you might:
- Delete the repository **if** no user data exists and policy permits;
- Archive or lock the repository if important commits already arrived;
- Keep the repository marked `onboarding-incomplete` if the developer should fix input and resume.

All three can be valid choices. An "exact undo" is neither always possible nor always safe.

## 3. Classifying side effects before designing compensation

Never assume every step has an `undo()` method. Assess risk and ownership for every effect:

| Side effect | How can it be compensated? | Safety conditions |
| --- | --- | --- |
| Create repository | Delete or archive/quarantine | Verify owner, `createdByOperation` marker, no retained user commits |
| Create pipeline | Disable/delete IDP-managed pipeline | Never accidentally delete a pipeline adopted by a team |
| Register catalog entry | Mark `ProvisioningFailed` or remove temporary entry | Never delete a catalog entity that predated this job |
| Create namespace | Delete namespace or retain under TTL | Check owner, PVCs, workloads, finalizers; protect stateful data |
| Reserve quota | Release exact reservation ID | Never release another job's quota |
| Provision database | Deprovision if truly empty and allowed; or retain/quarantine | Data retention, backups, cost, tenant ownership, approval |
| Create secret/credential | Revoke/rotate issued credential | Verify no other workload depends on it |
| Deploy image | Set new desired revision or controlled rollback | Use expected version; never overwrite a newer hotfix |
| Send email/notification | Send correction if needed | Cannot retract an already-read message |
| Call third-party webhook | Emit compensating event if contract supports it | No guarantee receiver treats it like a rollback |

Action categories:

- **Reversible:** has a valid inverse operation with clear verification criteria, e.g., releasing a job-owned quota reservation.
- **Conditionally reversible:** safe to clean up **while no user data or ownership transfer has occurred**, e.g., deleting a fresh, empty namespace.
- **Non-reversible:** cannot or must not be fully undone, e.g., sent emails or purged data.
- **Compensable by another business action:** does not restore prior state identically, yet takes an appropriate corrective action, e.g., revoking tokens, archiving repos, or issuing an approved refund.

**Note:** having API delete permission does not mean deletion is authorized. Record outcome state, data sensitivity, and policy decisions inside every compensation plan.

## 4. Choosing forward recovery, compensation, or keeping state for intervention

When a step fails, there are three main paths:

| Path | Description | Choose when |
| --- | --- | --- |
| **Forward recovery** | Fix the root cause and continue remaining steps, reusing what was created | Prior outputs remain valid, idempotency is solid, data should be kept, or user can fix input |
| **Compensation** | Execute appropriate compensating actions for created effects | Flow cannot proceed under policy, temporary resources need not stay, cleanup is safe and permitted |
| **Manual decision / partial state** | Preserve state, isolate/quarantine, and require an authorized decision | External outcome unknown, sensitive data present, cleanup permissions missing, or irreversible impact |

~~~mermaid
flowchart TD
    F["A step fails"] --> C{"Recoverable with same intent?"}
    C -->|Yes| R["Bounded retry / continue step"]
    C -->|No| D{"Can intent be fixed while keeping prior outputs?"}
    D -->|Yes| FR["Forward recovery: new revision + validate"]
    D -->|No| X{"Are remaining side effects safe to clean up?"}
    X -->|All safe under policy| CP["Compensate in dependency order"]
    X -->|Partial or unclear| M["PARTIAL_NEEDS_ACTION"]
    CP --> V{"Compensation verified?"}
    V -->|Yes| CC["COMPENSATED / terminal"]
    V -->|No| M
    M --> H["Owner handles via audit and runbook"]
~~~

**Forward recovery** is usually preferable when created outputs have value to developers and deletion carries risk. For example, a production DB is provisioned and populated, then deploy fails due to image config: fix the image and redeploy rather than deleting the database automatically.

**Compensation** usually fits temporary/empty resources, like an un-handed-off preview environment, when cleanup policies are clearly defined.

Never let the system automatically "delete everything to stay clean" solely because the overall job failed. Decisions must weigh **resource type, environment, data, owner, handoff state, and current policy**.

## 5. Saga: chaining local transactions and compensating actions

A **Saga** structures a multi-step process where each step performs a local change/side effect, and when needed triggers pre-designed **compensating actions**. A Saga does not provide global atomicity; it provides **explicit failure-handling workflows**.

Sequential example:

~~~text
T1: EnsureRepository      C1: ArchiveOrDeleteRepositoryIfSafe
T2: EnsurePipeline        C2: DisableOrDeletePipelineIfSafe
T3: RegisterCatalog       C3: MarkFailedOrRemoveTransientCatalogEntry
T4: ReserveNamespace      C4: CleanupNamespaceIfSafe
T5: ProvisionDatabase     C5: DeprovisionOrQuarantineDatabaseIfAllowed
T6: DeployService         C6: RestoreSafeDesiredRevision / stop rollout
~~~

When `T5` fails, check whether `T5` created a side effect, then evaluate compensating `T4, T3, T2, T1`. With sequential dependencies where each compensation assumes downstream dependents are resolved, compensation typically runs **in reverse order**.

In a DAG with parallel branches, however, **you cannot simply invert commit order**. Respect dependency graphs, ownership boundaries, and independent cleanup rules: catalog entries and pipelines may reference the repo, so resolve those references before touching the repo.

~~~mermaid
flowchart LR
    A["Create repo"] --> B["Create CI"]
    A --> C["Register catalog"]
    A --> D["Create namespace"]
    B --> E["Provision DB / deploy"]
    C --> E
    D --> E
    E -->|Cannot continue| X["Compensation plan"]
    X --> CB["Disable CI"]
    X --> CC["Mark catalog failed"]
    X --> CD["Cleanup namespace when safe"]
    CB --> CA["Archive repo after checking refs"]
    CC --> CA
    CD --> CA
~~~

Every compensating step is also **an asynchronous step that can fail**, needing its own retries, deadlines, idempotency, and potential human escalation.

## 6. Saga orchestration vs. choreography

Two Saga coordination styles are common:

| Approach | How it operates | Strengths | Limitations |
| --- | --- | --- | --- |
| **Orchestration** | A workflow coordinator decides next steps, failures, and compensation plans | Easy to track status, deadlines, approvals, and dependency order | Coordinator/history requires durability and versioning |
| **Choreography** | Services exchange events; each service reacts and emits further events | Loosely coupled services, minimal central coordination | Hard to see overall state, prone to loops and ordering bugs, hard to compensate complex flows |

For **IDP golden paths**, orchestration generally gives a much clearer product experience: the portal has an operation ID, per-step statuses, compensation progress, owners, and remediation paths. Choreography still fits loosely coupled post-onboarding reactions, such as updating catalog search, analytics, or notifications once a service is created.

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant API as Self-service API
    participant WF as Saga orchestrator
    participant Git as Git provider
    participant K8s as Kubernetes
    participant Cloud as DB provider
    participant Store as Durable saga state

    Dev->>API: Create billing-api
    API->>WF: Start saga (operationId)
    WF->>Store: Save intent/version
    WF->>Git: Ensure repository
    Git-->>WF: repoId
    WF->>Store: Commit T1 SUCCEEDED + output
    WF->>K8s: Ensure namespace
    K8s-->>WF: namespace Ready
    WF->>Store: Commit T2 SUCCEEDED + output
    WF->>Cloud: Provision database
    Cloud-->>WF: Region not allowed
    WF->>Store: T3 FAILED, choose recovery plan
    alt Forward recovery
        WF-->>API: PARTIAL_ACTION_REQUIRED: fix region
    else Approved compensation
        WF->>K8s: Cleanup namespace if safe
        WF->>Git: Archive repository if safe
        WF->>Store: Save each compensation outcome
    end
    API-->>Dev: Operation status and next actions
~~~

If using a workflow engine, the engine persists history and handles retries/timers; **do not assume** the engine makes external side effects exactly-once or knows how to compensate automatically. Compensation logic must still be explicitly built per provider and policy.

## 7. Action journal: knowing exactly what happened and what can be compensated

Before executing each effect, the IDP should record **the intent and stable operation key**, followed by outcome evidence and compensation decisions. Call this an *action journal*, *step ledger*, or *effect registry*.

Each step record should track at least:

| Field | Role |
| --- | --- |
| `operationId` / `stepKey` | Associates the action with its job |
| `intentVersion` / `workflowVersion` | Locks semantics and workflow version |
| `resourceKey` / `tenantId` | Identifies exact resource and owner scope |
| `operationKey` | Stable idempotency key for the side effect |
| `effectStatus` | `NOT_STARTED, SUBMITTED, VERIFYING, CONFIRMED, UNKNOWN` |
| `resourceRef` / `providerRequestId` | Looks up the effect on the target system |
| `createdByOperation` / ownership evidence | Distinguishes newly created vs. pre-existing resources |
| `compensationPolicy` / `compensatorType` | Whether and how compensation is permitted |
| `compensationStatus` | `NOT_NEEDED, PLANNED, RUNNING, SUCCEEDED, BLOCKED, FAILED` |
| `currentAttempt` / `fencingToken` | Blocks stale workers from writing old results |
| `requestedBy, approvedBy, policyDecisionRef` | Auditing and authorization |
| `lastErrorCode` / `updatedAt` | Investigation and recovery |

An action journal can live in the job store:

~~~sql
-- Illustrative PostgreSQL; add constraints and indexes for production.
CREATE TABLE saga_effects (
    operation_id         UUID NOT NULL,
    step_key             TEXT NOT NULL,
    tenant_id            TEXT NOT NULL,
    resource_key         TEXT NOT NULL,
    operation_key        TEXT NOT NULL,
    effect_status        TEXT NOT NULL,
    resource_ref         TEXT,
    provider_request_id  TEXT,
    created_by_operation BOOLEAN,
    compensation_policy  TEXT NOT NULL,
    compensation_status  TEXT NOT NULL DEFAULT 'NOT_NEEDED',
    attempt_no           INTEGER NOT NULL DEFAULT 0,
    fence                BIGINT NOT NULL DEFAULT 0,
    last_error_code      TEXT,
    updated_at           TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (operation_id, step_key),
    UNIQUE (tenant_id, operation_key)
);
~~~

**Never store credentials or secrets** in the ledger or workflow history. Persist only non-sensitive references sufficient to re-query and verify ownership. `created_by_operation` is supporting evidence, never automatic license to delete: ownership may have changed since creation.

### Why write both before and after a side effect?

If a worker creates a namespace and crashes before recording `resource_ref`, a restart without durable intent sees `NOT_STARTED` and risks creating another namespace. Recording `operation_key` prior to calling the provider enables lookup by stable name/label/idempotency key across restarts.

Yet even `SUBMITTED` does not prove the provider executed the change. Distinguish **"request submitted"** from **"effect verified."**

## 8. State machine pattern for forward steps and compensation

Workflows pass through multiple intermediate states; avoid collapsing everything into `RUNNING/FAILED`.

~~~mermaid
stateDiagram-v2
    [*] --> ACCEPTED
    ACCEPTED --> RUNNING: Start
    RUNNING --> SUCCEEDED: All required steps complete
    RUNNING --> RETRY_WAIT: Transient error with retry budget
    RETRY_WAIT --> RUNNING: Valid retry
    RUNNING --> VERIFYING: Side-effect outcome unclear
    VERIFYING --> RUNNING: Verified, safe to continue
    RUNNING --> PARTIAL_ACTION_REQUIRED: Needs fix/approval/keep partial work
    RUNNING --> COMPENSATION_PLANNING: Cannot continue, cleanup chosen
    VERIFYING --> PARTIAL_ACTION_REQUIRED: Cannot verify safely
    COMPENSATION_PLANNING --> COMPENSATING: Valid compensation plan built
    COMPENSATING --> COMPENSATED: Required compensations verified
    COMPENSATING --> COMPENSATION_BLOCKED: Compensation step failed/needs decision
    COMPENSATION_BLOCKED --> COMPENSATING: Intervened and resumed
    PARTIAL_ACTION_REQUIRED --> RUNNING: Valid continuation revision
    PARTIAL_ACTION_REQUIRED --> COMPENSATION_PLANNING: Cleanup selected with authz
    SUCCEEDED --> [*]
    COMPENSATED --> [*]
~~~

Here `COMPENSATED` **does not mean no side effect ever occurred**. It means planned compensating actions completed and their outcomes were verified. For example, a sent notification cannot be retracted; the workflow might record `notificationCorrectionSent` instead of claiming "undo succeeded."

When full recovery is impossible, terminal states can be `PARTIALLY_COMPENSATED` or `CLOSED_WITH_RETAINED_RESOURCES`, always paired with an inventory and approved decision. State names depend on your product contract; **semantics must remain consistent and verifiable**.

### Per-compensating-action state machine

~~~text
NOT_NEEDED
   -> PLANNED
   -> READY
   -> RUNNING
   -> SUCCEEDED       (compensation outcome verified)
   -> RETRY_WAIT      (transient error)
   -> VERIFYING       (compensation outcome unclear after timeout)
   -> BLOCKED_POLICY  (permissions, data, or policy no longer allow)
   -> FAILED_FINAL    (retries exhausted or permanent error)
   -> SKIPPED_SAFE    (evidence shows no compensation needed)
~~~

Never let a stale retry move `SUCCEEDED` back to `RUNNING`. If a late result conflicts with persisted state, record evidence and open reconciliation instead of using "last response wins."

## 9. Building a compensation plan from dependencies and ownership

Creating one resource may be referenced by several downstream steps. Delete a resource only after verifying dependents no longer require it.

A compensation plan needs:

1. **Inventory:** exact list of created, modified, or reused resources; distinguish `created` vs. `adopted/existing`.
2. **Dependency graph:** safe ordering; pipelines reference repos, workloads use secrets/databases.
3. **Data classification:** does the resource hold user data, backups, retention rules, legal holds, or handoff status?
4. **Compensation policy:** delete, archive, disable, revoke, release, retain/quarantine, or manual approval.
5. **Preconditions:** expected generation/version, owner/tag, operation key, resource status.
6. **Execution and verification:** persist planned action, invoke idempotent compensator, observe terminal state, update ledger.
7. **Handoff:** when compensation is blocked, preserve inventory, owner, and remaining actions in the portal/runbook.

Example durably persisted compensation plan:

~~~json
{
  "operationId": "op_create_billing_71",
  "reason": "DATABASE_REGION_NOT_ALLOWED",
  "planVersion": 3,
  "mode": "COMPENSATE_WHEN_SAFE",
  "actions": [
    {
      "step": "disable_pipeline",
      "resourceRef": "ci/pipeline-204",
      "dependsOn": [],
      "policy": "AUTO_IF_OWNED",
      "status": "PLANNED"
    },
    {
      "step": "mark_catalog_incomplete",
      "resourceRef": "catalog/billing-api",
      "dependsOn": [],
      "policy": "SAFE_STATUS_UPDATE",
      "status": "PLANNED"
    },
    {
      "step": "cleanup_namespace",
      "resourceRef": "k8s/team-billing-dev",
      "dependsOn": ["disable_pipeline"],
      "policy": "ONLY_IF_EMPTY_AND_OWNED",
      "status": "PLANNED"
    },
    {
      "step": "archive_repository",
      "resourceRef": "git/billing-api",
      "dependsOn": ["disable_pipeline", "mark_catalog_incomplete"],
      "policy": "MANUAL_IF_USER_COMMITS",
      "status": "PLANNED"
    }
  ]
}
~~~

Identifiers and policies in this JSON are **examples**, not built-in config of any specific tool. Real plans must check whether catalog entries, CI, or namespaces are referenced by other workloads. If `archive_repository` is blocked by new commits, earlier compensating actions can still remain `SUCCEEDED` while the overall operation reports **partial compensation**.

## 10. Never delete pre-existing or adopted resources

For example, `EnsureRepository` may find `billing-api` already created by an earlier operation. That step returns `SUCCEEDED` because ownership matches, yet **does not grant this operation the right to delete it** if later steps fail.

Similarly, a namespace might be shared by multiple services while the new job only added quota. On failure, proper compensation **reverts only this job's quota reservation** rather than deleting the whole namespace.

~~~python
async def compensate_repository(effect, policy):
    repo = await git_provider.get(effect.resource_ref)

    if repo is None:
        return "SUCCEEDED_ALREADY_ABSENT"

    if not await policy.can_compensate(
        tenant=effect.tenant,
        requester=effect.requester,
        resource=repo,
        action="ARCHIVE_OR_DELETE",
    ):
        return "BLOCKED_POLICY"

    if not ownership_matches(repo, effect.operation_id):
        return "SKIPPED_NOT_OWNED"

    if has_user_commits_or_external_consumers(repo):
        await git_provider.disable_auto_changes_if_allowed(repo)
        return "MANUAL_DECISION_REQUIRED"

    await git_provider.archive_if_version_matches(
        repo, expected_version=effect.expected_resource_version
    )
    return await verify_repository_archived(repo.id)
~~~

This is **pseudocode**. Real implementations must verify version/owner atomicity at the target API, handle races, and use provider-supported primitives. Saving an owner tag at creation helps, yet is insufficient if the resource was handed off to a team or repurposed afterward.

**Critical invariant:** compensation may only mitigate effects of **the exact operation and scoped resources**, never deleting data or changing unrelated configs just to "clean up quickly."

## 11. Durability: persisting compensation steps and decisions transactionally

Suppose a worker runs `DisablePipeline`, succeeds at the CI provider, and dies before saving state. On restart, the orchestrator must know **what is being compensated and under which operation key**, rather than restarting the whole Saga.

A local transaction persists compensation step state and outbox events for downstream actions:

~~~sql
BEGIN;

UPDATE saga_compensation_actions
SET status = 'SUCCEEDED',
    evidence_ref = :verified_resource_ref,
    updated_at = now()
WHERE operation_id = :operation_id
  AND action_key = :action_key
  AND status = 'RUNNING'
  AND current_attempt = :attempt_id
  AND fencing_token = :fence;

-- Only after confirming UPDATE modified exactly one row:
-- check dependencies of subsequent actions, transition PLANNED -> READY.
-- Write CompensationActionReady events to outbox in the SAME transaction.

COMMIT;
~~~

This SQL is a sketch. Real implementations check modified row counts, transaction isolation, and atomic unlocking of dependent actions. The outbox relay may republish; consumers must claim conditionally by state, attempt, and fence.

Recovery sweeps should check:
- `RUNNING` with expired leases;
- `RETRY_WAIT` past `nextRunAt`;
- `VERIFYING` past verification deadline;
- `READY` whose queue signal dropped;
- `BLOCKED_POLICY` with new decisions or needing reminders;
- Operations in `COMPENSATING` with no active or waiting actions remaining.

**Never** run a privileged admin cron script cleaning up resources while bypassing the action journal and policies. Recovery must follow the exact same state machine, least privilege, and audit trail as normal flows.

## 12. Compensating actions must be idempotent, yet "re-deleting" is not always safe

Because brokers redeliver and workers can crash right after side effects, every compensator must be safely repeatable under **its own semantics**.

Example `ReleaseQuotaReservation(reservationId)`:

~~~python
async def release_quota_reservation(reservation_id, operation_id):
    reservation = await quota_store.get(reservation_id)

    if reservation is None:
        return "SUCCEEDED_ALREADY_RELEASED"

    if reservation.operation_id != operation_id:
        return "BLOCKED_WRONG_OWNER"

    return await quota_store.release_once(
        reservation_id=reservation_id,
        expected_status="ACTIVE",
    )
~~~

For quotas, releasing by **reservation ID** is far safer than an unlocked "subtract 2 CPUs from total used," where duplicate callbacks subtract twice.

For databases, re-running `DeleteDatabase(dbName)` is dangerous if the database name was reused by a **different UID/owner** in between. Always check **resource UID, owner, expected generation**, and current contents. Never treat "`404`" as sole proof that backups, snapshots, and billing stopped per policy.

### Forward and compensation idempotency keys differ

A forward step uses `op71:provision-db`. Its compensation needs its own key, such as `op71:compensate-db`, kept stable across retries. **Never** vary keys per attempt, and never reuse the forward key for an opposite action.

When a provider supports idempotency keys, know their scope, TTL, and payload-immutability constraints. Otherwise, rely on resource identity, lookups, and preconditions.

## 13. Timeouts, unknown outcomes, and the risk of "compensating prematurely"

A particularly dangerous failure mode:

1. Worker sends `CreateDatabase`.
2. Provider accepts and begins provisioning.
3. Client times out; worker never receives `databaseId`.
4. Saga treats the step as failed and begins compensating prior resources.
5. Provider finishes creating the DB **after** the IDP already deleted the namespace and pipeline.

The result can be an **orphan billable database**, or a later workflow reusing the name and getting wiped out by stale cleanup.

~~~mermaid
flowchart TD
    S["CreateDB sent, response timed out"] --> U["EFFECT_UNKNOWN / VERIFYING"]
    U --> Q["Query provider by operation key and owner"]
    Q --> R{"Outcome verified?"}
    R -->|DB exists matching intent| C["CONFIRMED: save resourceRef"]
    R -->|Provider confirms no side effect| N["NOT_APPLIED: choose forward retry or compensate prior steps"]
    R -->|Still unclear| W["Bounded wait, callback/resync"]
    W --> D{"Verification deadline expired?"}
    D -->|No| Q
    D -->|Yes| M["PARTIAL_NEEDS_ACTION; preserve inventory"]
    C --> P{"Current policy allows keep or deprovision?"}
    P -->|Keep| K["Retain/quarantine, continue or escalate"]
    P -->|Allowed to clean| X["Run compensator with UID/version/owner"]
~~~

**Never infer from a timeout that "nothing happened."** Use stable operation keys, provider lookups, webhook correlation, idempotency, and verification deadlines. Uncertain outcomes may force the platform to hold `PARTIAL_NEEDS_ACTION` instead of running risky automatic cleanup.

### Late success after compensation started

If a `ProvisionSucceeded` callback arrives late, the handler must:

- Authenticate source and provider request ID.
- Correlate to the exact operation, step, and attempt.
- Never automatically flip `COMPENSATING` back to `SUCCEEDED`.
- Record evidence of the created resource, check ownership, and reconcile inventory.
- Evaluate whether a **new compensating action** is needed for the late effect or whether to retain for manual handling.
- Never issue deletes on callback without verifying current policy, ownership, and generation.

Every late outcome must reconcile against **current state**, never treating callback arrival time as business ordering.

## 14. Compensation can fail too: handling "errors while fixing errors"

Suppose `DisablePipeline` succeeds, yet `DeleteNamespace` fails because a PVC still holds data or a Kubernetes finalizer stalls. The Saga cannot declare a clean rollback.

| Compensator failure | Category | Appropriate action |
| --- | --- | --- |
| Brief Kubernetes API `503` | `TRANSIENT` | Retry with backoff, jitter, and deadline |
| Worker RBAC lacks delete in target namespace | `PLATFORM_DEFECT` or intended policy block | Check expected permissions; never escalate to cluster-admin |
| Namespace contains data-bearing PVC | `UNSAFE_TO_DELETE` | Retain, notify owner and link runbook |
| Developer already pushed commits to repo | `OWNERSHIP_CHANGED` | Archive/disable or request decision; never auto-delete |
| Delete request times out | `UNKNOWN_OUTCOME` | Observe resource UID and deletion/finalizer state |
| Provider rate limit | `TRANSIENT` | Honor `Retry-After`, quotas, and retry budget |
| Backup/retention requires keeping DB | `POLICY_DENIED` for delete | Quarantine/retain per policy |
| Callback contradicts persisted evidence | `CONFLICTING_EVIDENCE` | Pause, reconcile against provider, audit |

**Never try to "roll back compensation" by blindly re-running forward steps.** When a compensating action fails, focus on completing that compensation safely, escalating, or recording partial compensation. Recreating deleted resources can spawn duplicates, lose data, or corrupt ownership.

### Completion criteria for compensation

Distinguish two milestones:

- **Submitted:** delete/disable/revoke request was accepted by the provider.
- **Verified:** target system reached the defined compensated state—e.g., pipeline disabled, quota reservation released, resource UID gone or archived at the right version.

In Kubernetes, deletion can take time due to finalizers and garbage collection. HTTP `200/202` on delete does not prove the resource and its dependents are gone. If policy allows **best-effort cleanup**, the contract must explicitly report what remains.

## 15. Protecting data, privileges, and policies during compensation

Compensating actions often require **more dangerous permissions** than forward actions: a worker creating namespaces may be forbidden from deleting PVCs; a workflow creating credentials may need revoke privileges. Never grant cluster-admin or cloud admin to all workers just to simplify cleanup.

Required controls:

1. **Separate workload identities or least privilege:** provisioning workers and cleanup workers can use distinct roles, each scoped to namespace/account and allowed actions.
2. **Recheck policy right before compensating:** a once-temporary resource may have been handed off; current permissions govern deletion.
3. **Verify tenant/owner via trusted sources:** never trust client-supplied `resourceRef` or `createdByOperation=true`.
4. **Data classification and retention:** DBs, PVCs, backups, logs, and artifacts may carry mandatory retention policies.
5. **Human approval on data-loss risk:** default to retain/quarantine or require destructive approval rather than auto-deleting.
6. **Expected version/UID:** stop a stale compensator from altering a resource adopted by another operation.
7. **Separate audit trail:** who requested, who approved, why compensated, policy version, resource/evidence, and timestamps.
8. **Zero secret exposure:** ledgers, logs, and status hold only safe references and normalized error codes.

### Do not turn compensation into a guardrail bypass

If production DB provisioning is denied by policy, the Saga may clean up temporary resources it created. It must **never** use cleanup privileges to delete another tenant's production database or alter policies to force provisioning through.

If a resource is already used by another workflow, check active references and ownership status—never rely merely on resource age or name prefixes.

## 16. Races between a new workflow and stale compensation

Suppose:

- `op-A` creates `billing-api/dev`, fails later, and begins compensating.
- The developer fixes the config and launches `op-B` to continue.
- `op-B` successfully provisions the namespace with the same name.
- `op-A`'s compensator runs late and attempts to delete that namespace.

This is a **race between forward recovery and cleanup**. Prevent it using:

- Resource keys/UIDs and monotonically increasing desired generations.
- Ownership/lease/fencing per compensation action.
- Policy rule: "once ownership transfers, never auto-delete."
- Target-API preconditions (`resourceVersion`, ETags) or single-writer reconcilers.
- Never letting two workflows provision and clean up the same resource concurrently without an explicit handoff decision.
- Reusable resource names identified by **stable UID**, not just `namespace/name`.

~~~mermaid
sequenceDiagram
    participant A as Saga A compensator
    participant Store as Resource/operation store
    participant B as Saga B
    participant K as Kubernetes

    A->>Store: Planned cleanup namespace UID-1
    B->>Store: Acquire handoff ownership, generation 12
    B->>K: Ensure namespace/desired generation12
    A->>Store: Check owner + expected UID/generation
    Store-->>A: Ownership/generation changed
    A->>Store: SKIPPED_TRANSFERRED / NEEDS_REVIEW
    Note over A,K: A does not delete B's resource
~~~

A job-store lock reduces contention, yet **cannot guarantee** a delete sent before lock expiry will not strike afterward. Where destructive APIs lack preconditions/transactions, prefer manual gates, strict serialization, and policies against rapid name/UID reuse.

## 17. Choosing between workflows and reconciliation for long-lived resources

Sagas excel at managing **provisioning sequences** and business decisions. Reconciliation controllers excel at **maintaining desired state** for long-lived resources. Combining them requires clear ownership boundaries:

~~~mermaid
flowchart LR
    DEV["Developer/Portal"] --> WF["Onboarding Saga"]
    WF --> P["Approval + policy"]
    P --> DS[("Desired state / CRD / Git")]
    DS --> CTRL["Controller / GitOps reconciler"]
    CTRL --> INF["Kubernetes / Cloud"]
    INF --> OBS["Observed state"]
    OBS --> CTRL
    OBS --> WF
    WF -->|Onboarding failed| PLAN["Recovery decision"]
    PLAN -->|Keep / fix| DS
    PLAN -->|Approved cleanup| DEL["Update desired state / deletion intent"]
    DEL --> CTRL
~~~

When a controller owns a Deployment/namespace, the Saga **should not patch/delete controller-owned fields directly** while the controller enforces an opposite desired state. Instead, the Saga writes the **approved change or deletion intent** to the source of truth and waits for the controller to verify cleanup.

When deleting a CRD with finalizers, the controller handles policy-compliant cleanup. The Saga watches `Deleting/Removed` or equivalent conditions rather than equating a delete call with finished cleanup.

### Distinguishing deleting resources vs. unmanaging them

- **Delete:** request deleting the resource and its data per policy.
- **Orphan/retain:** keep the resource while removing it from a specific workflow's management.
- **Transfer ownership:** formally hand the resource to another service or team.
- **Quarantine:** isolate network/access and await decision, recognizing billing may continue.

Surface these states clearly in inventory and the service catalog. Deleting a catalog entry while a database still exists severs billing/management tracking; keep a tombstone or resource record for traceability instead of erasing metadata.

## 18. API contract and UX for partial success

Developers do not need to know internal Saga mechanics, yet must clearly see what was created and what action is needed.

Intake example:

~~~http
POST /v1/services HTTP/1.1
Authorization: Bearer <user-access-token>
Idempotency-Key: create-billing-dev-71
Content-Type: application/json

{"serviceName":"billing-api","template":"http-service","environment":"dev"}
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_create_billing_71
Content-Type: application/json

{"operationId":"op_create_billing_71","status":"ACCEPTED"}
~~~

`202 Accepted` only means **the request was durably recorded**, not that all resources exist. If the HTTP response drops, repeating the same idempotency key and payload within scope must return the original operation rather than spawning a second Saga.

On partial success, return clear status:

~~~json
{
  "operationId": "op_create_billing_71",
  "type": "CREATE_SERVICE",
  "status": "PARTIAL_ACTION_REQUIRED",
  "phase": "Database provisioning",
  "failure": {
    "code": "DATABASE_REGION_NOT_ALLOWED",
    "category": "POLICY_DENIED",
    "message": "The requested database region is not permitted for this environment.",
    "action": "EDIT_REQUEST"
  },
  "resources": [
    {
      "kind": "Repository",
      "ref": "git/billing-api",
      "state": "RETAINED",
      "ownership": "CREATED_BY_OPERATION"
    },
    {
      "kind": "Pipeline",
      "ref": "ci/pipeline-204",
      "state": "READY",
      "ownership": "CREATED_BY_OPERATION"
    },
    {
      "kind": "Namespace",
      "ref": "k8s/team-billing-dev",
      "state": "READY",
      "ownership": "CREATED_BY_OPERATION"
    }
  ],
  "availableActions": [
    "EDIT_AND_CONTINUE",
    "REQUEST_SAFE_CLEANUP"
  ],
  "links": {
    "self": "/v1/operations/op_create_billing_71"
  }
}
~~~

This is an illustrative schema, not a universal product contract. APIs must enforce tenant/team/resource authorization and never expose another tenant's `resourceRef`. Displayed actions must reflect real policy: `REQUEST_SAFE_CLEANUP` does not guarantee deletion will always be approved.

### States to distinguish in the portal

| Status | Meaning for developers | Action |
| --- | --- | --- |
| `RUNNING` | Executing golden-path steps | Monitor progress |
| `RETRY_WAIT` | Transient error; retry scheduled | Monitor; avoid duplicate requests |
| `VERIFYING` | Verifying side effects that may have occurred | Do not resend creation requests |
| `PARTIAL_ACTION_REQUIRED` | Partially created; needs input fix/approval/retention choice | Inspect inventory and valid actions |
| `COMPENSATION_PLANNING` | Evaluating policy and building cleanup plan | Review plan; approve if required |
| `COMPENSATING` | Running compensating actions | Watch individual actions and verification |
| `COMPENSATION_BLOCKED` | Cleanup halted by data/permissions/infra failure | Route to right owner; never report clean |
| `COMPENSATED` | Required compensating actions verified | Review audit and legitimately retained resources |
| `SUCCEEDED` | Golden path met completion criteria | Use the service |

If policy chooses **forward recovery**, provide `Continue with corrected configuration` and link the operation/revision history. If cleanup is blocked by existing data, explicitly report **which resources remain**, why they could not be deleted, and who has authority to decide.

Never display "Rollback complete" just because the scheduler enqueued 4 cleanup tasks.

## 19. Retries, deadlines, and recoverability of compensation

Compensation is itself an asynchronous workload. It also requires:

- Retrying **only transient errors**; never infinitely retrying policy denials, data retention blocks, or owner mismatches.
- Exponential backoff, jitter, `Retry-After`, and per-provider concurrency limits.
- Attempt timeouts, action deadlines, overall compensation deadline, and operation age caps.
- Durable `nextRunAt` so workers never hold slots idle while waiting.
- Conditional claims, leases/fencing, and idempotency to avoid duplicate runs.
- `VERIFYING` state after timed-out delete/revoke calls.
- Alerts and runbooks when resources remain past deadlines.

Orchestration pseudocode:

~~~python
async def run_compensation_action(message):
    claim = await store.claim_compensation_if_ready(
        message.operation_id, message.action_key
    )
    if claim is None:
        return  # Duplicate message or action already transitioned.

    action = claim.action
    try:
        # Never trust policy/ownership that was valid at forward-step time.
        ownership = await inventory.resolve_current_owner(action.resource_ref)
        decision = await policy.authorize_compensation(
            operation=claim.operation,
            action=action,
            current_owner=ownership,
        )

        if not decision.allowed:
            await store.block_compensation_if_fenced(
                claim, "CURRENT_POLICY_OR_OWNERSHIP_DENIED"
            )
            return

        effect = await provider.ensure_compensated(
            action=action.kind,
            resource_ref=action.resource_ref,
            expected_uid=action.expected_uid,
            operation_key=action.compensation_key,
            timeout=action.attempt_timeout,
        )
        verified = await provider.verify_compensation(effect, action)
        if not verified:
            await store.mark_verifying_if_fenced(claim)
            return

        await store.complete_compensation_if_fenced(claim, effect.evidence)
    except AmbiguousWriteTimeout:
        await store.mark_verifying_if_fenced(claim)
    except TransientDependencyFailure as exc:
        await store.schedule_bounded_retry_if_fenced(
            claim, safe_error_code=exc.code
        )
    except UnsafeToCompensate as exc:
        await store.block_compensation_if_fenced(
            claim, safe_error_code=exc.code
        )
~~~

These functions are **pseudocode**. Naming a function `ensure_compensated` does not make it idempotent; adapters must enforce target API preconditions and contracts. `verify_compensation` only checks policy-defined cleanup criteria rather than claiming the entire world returned to pre-Saga state.

**Never hold database transactions open across slow HTTP/provider calls.** Persist intent and attempt/lease first, execute the external call, then commit the outcome using compare-and-set/fencing. If the process crashes in between, recovery reads durable state and reconciles.

## 20. Metrics, auditing, and operational ownership

A high "Create service success" rate can mask partial-success costs: orphan namespaces, duplicate DBs, or growing cleanup tickets. Track both **forward execution** and **remediation**.

| Metric | Question | Analysis direction |
| --- | --- | --- |
| `idp_saga_partial_success_total{operation}` | How many flows stopped incomplete with side effects? | Template/dependency quality |
| `idp_compensation_started_total{resource_type}` | How often is compensation triggered? | Fragile steps |
| `idp_compensation_succeeded_total` | Rate of verified compensating actions? | Cleanup reliability |
| `idp_compensation_blocked_total{reason}` | How many actions were blocked by policy/data/owner? | Improve guardrails and runbooks |
| `idp_compensation_age_seconds` | How long do resources wait for cleanup? | Cost and security exposure |
| `idp_orphan_resources_detected` | How many provider resources lack a valid operation owner? | Reconciliation/inventory |
| `idp_recovery_forward_total` | How many cases fixed and continued instead of cleaning up? | Developer experience |
| `idp_unknown_effect_jobs` | How many side effects remain unverified? | Risk of duplicates or wrong cleanup |
| `idp_manual_intervention_total{reason}` | How often is a human decision required? | Operational friction |
| `idp_time_to_first_service_seconds` | How long until developers get a usable service? | Product value metric |

Keep `operationId`, resource UID, and user IDs out of high-cardinality metric labels; put them in access-controlled logs and traces. Audits must include `correlationId` and record **decisions, preconditions, verification results, approvers, and `resourceRef`**.

### Runbook when compensation gets stuck

1. Verify operation and resource inventory; never start with manual delete commands.
2. Check whether the Saga is in forward, verifying, compensating, or manual state.
3. Read the action journal, evidence, and provider requests; avoid re-running already-applied side effects.
4. Check owner, data, retention, generation, and policy.
5. Pick the valid path: bounded retry, fix input and forward recover, archive/quarantine, request cleanup approval, or transfer ownership.
6. Record the intervention and result on the same operation/audit record.
7. Verify terminal state on the provider; never close a ticket solely because a delete request was sent.

## 21. Testing failures at system boundaries

A "happy path all steps succeed" test cannot prove Saga safety. Test **earlier steps succeeding followed by a later failure**, plus crashes right around side effects.

| Scenario | Required outcome |
| --- | --- |
| Repo and pipeline succeed, DB denied by policy | Operation reports `PARTIAL`, retains inventory and valid fix/cleanup actions |
| Repo already existed before job started | Compensator does not delete a repo not owned by this job |
| Developer pushes commits right after repo creation | Delete blocked or routed to archive/manual per policy |
| Namespace contains data-bearing PVC | No auto-delete; surfaces retention reason |
| Quota reservation released, then duplicate callback arrives | Never releases twice or drives quota negative |
| Worker creates DB then crashes before saving result | Recovery queries key/owner; no second DB created |
| DeleteNamespace times out | `VERIFYING` state; never assumes deleted |
| Provider finishes creating DB after Saga starts compensating | Late callback updates inventory with dedicated keep/cleanup flow |
| Old compensation worker loses lease, new worker takes over | Fencing blocks stale state write; side effect has preconditions |
| Job B adopts resource created by job A | Job A's compensator does not delete B's resource |
| Outbox compensation event published twice | Consumer claim/idempotency blocks duplicate compensation |
| Queue drops compensation message | Scheduler recovers from ledger and `nextRunAt` |
| Cleanup needs approval, yet approval expired | Worker rechecks and blocks destructive action |
| Compensation partly succeeds then hits permanent failure | Operation reports `COMPENSATION_BLOCKED`, never "rollback complete" |
| Old image rollback completes after newer hotfix | Expected generation prevents overwriting hotfix |
| GitOps controller and Saga manage the same namespace | Single source of desired state/owner; no thrashing |
| Worker lacks RBAC delete permission | Reports platform/policy error; never elevates privileges |
| Cleanup deadline expires with resources remaining | Alert/runbook with owner and inventory |
| User retries creation with same idempotency key | Does not silently spawn a new Saga |
| Tenant A knows Tenant B's operation ID | Cannot read, delete, or compensate cross-tenant resources |

### Scenario exercises

**Exercise 1 — Repository has new user data.** The IDP creates a repo and CI, then DB provisioning fails. Meanwhile, the developer already pushed code to the repo. Should the repo be auto-deleted for a "full rollback"?  
**Hint:** No. That side effect has been adopted by the user. Keep/archive/disable if allowed; report partial success and offer DB config fixes for forward recovery, or require authorized approval before deleting.

**Exercise 2 — DB creation timeout.** The cloud API times out on `CreateDatabase`, and the Saga starts compensating prior steps. One minute later, the provider sends `DatabaseReady`. What design prevents an orphan DB?  
**Hint:** Persist operation key before calling the provider; enter `VERIFYING` instead of treating timeout as definitive failure; correlate callbacks to operation/attempt, update inventory, verify owner, and choose keep/deprovision per policy.

**Exercise 3 — Duplicate quota release.** The broker delivers `ReleaseReservation` three times. What happens if the handler runs `usedCpu -= 2` every time?  
**Hint:** Quota shrinks three times, corrupting accounting. Use reservation IDs, conditional `ACTIVE → RELEASED` transitions inside transactions, and inbox/idempotency.

**Exercise 4 — Compensation blocked by retention.** A DB was created with backup retention required. When deploy fails, the cleanup worker gets `POLICY_DENIED`. Should it retry?  
**Hint:** Do not auto-retry destructive deletes. Retain/quarantine the resource, mark `COMPENSATION_BLOCKED` or `PARTIAL_NEEDS_ACTION`, route to owner and audit; clean up only under a new valid approval/scope.

**Exercise 5 — Parallelism and compensation order.** Repo is created first; CI and catalog register in parallel; then namespace is provisioned. Deploy fails. Can the repo be deleted right away since it was created first?  
**Hint:** No. Check whether CI/catalog still reference the repo, respect action dependencies and ownership, and archive/delete the repo only after references are safely handled and policy permits.

## 22. Saga design checklist for Internal Developer Platforms

1. **Define per-step success:** `submitted`, `created`, and `Ready` are not synonymous.
2. **Durably record each side effect:** intent, operation key, result/evidence, owner, status, and compensation policy.
3. **Separate retries, forward recovery, and compensation:** retry same intent when safe; fix via audited revisions; compensate only when valid.
4. **Classify reversibility:** deletable, conditionally deletable, retain-only, or irreversible.
5. **Build a compensation DAG:** follow dependencies and ownership instead of naively reversing callback timestamps.
6. **Make both directions idempotent:** distinct stable keys for forward vs. compensation, conditional state transitions.
7. **Reconcile uncertain outcomes:** post-side-effect timeouts enter `VERIFYING` before retrying or compensating.
8. **Authorize at compensation execution time:** old approvals never grant permanent deletion rights.
9. **Protect data and adopted resources:** UID/version/owner checks, retention/backup/secret policies.
10. **Single desired-state owner:** workflows handle business flows; controllers/GitOps maintain or delete resources per intent.
11. **Bounded compensation with exits:** finite retries, `COMPENSATION_BLOCKED`, operators/approvers, and runbooks.
12. **UX reflecting partial success:** resource inventory, retain/clean status, valid actions, per-compensator states.
13. **Guard against races and late callbacks:** generations, fencing, idempotency, reconciliation, and audits.
14. **Measure recovery cost:** orphan counts, compensation duration, manual intervention rate, time-to-ready.
15. **Test failures at every boundary:** provider succeeds then worker crashes, duplicate retries, policy shifts, cleanup timeouts, and ownership changes.

## Key takeaways

**Partial success is not a state you can erase with a single rollback command.** In an IDP, multiple systems commit independently, requiring accurate tracking of every side effect to choose **forward recovery**, **compensation**, or **controlled retention awaiting a decision**.

Sagas coordinate those decisions, yet never replace **idempotency, durable state, policies, ownership checks, expected versions, reconciliation, and data protection**. A solid design always answers: *what was done, what resources exist, how far compensation went, who must act next, and what evidence proves completion*. That keeps self-service convenient for developers while staying safe and operable at scale.
