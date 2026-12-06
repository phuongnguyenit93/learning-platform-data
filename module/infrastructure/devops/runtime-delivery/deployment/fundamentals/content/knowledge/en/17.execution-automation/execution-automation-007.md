# Locking or Serializing Changes on the Same Deployment Unit

## 1. Why Coordinate Changes to the Same Target?

A deployment unit can be modified by multiple pipelines, operators, or controllers. For example, pipeline A updates the image of `orders-api`, pipeline B changes configuration on the same deployment, while a manual operation drains a node hosting the service's replicas. If changes run concurrently without coordination, they can overwrite each other's state, break dependency order, or cause the service to lose more replicas than expected.

A deployment lock or serialization mechanism ensures conflicting changes on the same target scope do not execute concurrently. One change must acquire execution rights before mutating resources; other changes wait in a queue, are rejected, or are asked to retry later.

For example, two pipelines both deploy production for `payments-api`. Pipeline A wants to roll out image `6.2.0` to 50% of replicas; pipeline B wants to roll out image `6.3.0` to all replicas. If B starts before A finishes, controllers may continuously overwrite desired state. One pipeline could mark success based on state just altered by the other pipeline, or the final release might not match the approved one. Locking by service and environment ensures only one workflow modifies `payments-api` production at a time.

A coordination mechanism must answer:

- Which resource unit is being modified?
- Which operations conflict and require mutual exclusion?
- How long is the lock granted and how is it renewed?
- How to detect when the owner lost rights or the runner died?
- How to prevent an old owner from continuing to write after the lock expires?
- How are pending changes queued, cancelled, or prioritized?
- When a workflow fails mid-way, who is allowed to resume and which state must be reconciled?
- What evidence shows who held the lock, modified which resources, and when?

Locks coordinate write permissions; they do not guarantee change contents are valid, operations are rollback-safe, or the application is healthy. Those conditions must still be verified separately within the deployment workflow.

## 2. Defining the Deployment Unit and Conflict Scope

Locks that are too narrow may fail to prevent two conflicting changes. Locks that are too broad reduce parallel deployment throughput and force teams to wait for each other even when working on independent resources.

The locking unit (lock key or lock scope) should reflect the boundary where changes can overwrite or affect one another. Common scopes include:

| Lock Scope | Example | When Appropriate |
|---|---|---|
| Service + environment | `orders-api / production` | Multiple pipelines modify one service in one environment |
| Cluster or namespace | `cluster-a / namespace-prod` | Operations can affect multiple workloads in the same scope |
| Workload/resource | `deployment/orders-api` | Only one specific resource needs mutual exclusion |
| Host or node | `node-17` | Maintenance, draining, or upgrading the same node |
| Stateful group | `database-cluster-primary` | Changes can impact quorum, leader, or shared data |
| Global/shared dependency | `production-database` | Changes can affect multiple consuming services |
| Region or site | `ap-southeast-1 / production` | Operations modifying routing or capacity of a deployment zone |

One deployment may touch multiple resources. For instance, an `orders-api` release may update a `Deployment`, `ConfigMap`, `Secret` reference, `Service`, and a migration job. Locking only the `Deployment` still allows another pipeline to change the `ConfigMap` or run migrations concurrently. Choose a lock scope covering the full set of resources that can change within the workflow's logical transaction.

### Identifying Conflict Relationships

Not all operations in the same namespace conflict. Two independent services can deploy in parallel if they share no mutable resources or shared limits. Conversely, two differently named services can conflict if they modify the same database schema, ingress, gateway route, secret, or node pool.

Build a conflict map:

- Same resource identity: conflicts by default if both operations write.
- Parent and child resources: assess whether parent-level operations alter child state.
- Shared dependency: conflicts if schema, configuration, or capacity changes affect each other.
- Two read-only operations: typically do not require exclusion unless a consistent snapshot is needed.
- One read and one write operation: may need version checks or snapshots depending on the read's purpose.
- Two writes to independent resources: can run in parallel if no shared dependencies exist.

### Lock Keys Must Be Stable and Standardized

Pipelines must generate the exact same lock key for the same deployment unit. If one pipeline uses `production/orders-api` and another uses `orders-api/prod`, the system may issue two separate locks for the same target. Define canonical formatting for environment names, clusters, namespaces, services, and resource IDs.

Never include confidential information in lock keys. Use stable, auditable identifiers free of tokens or credentials.

## 3. Mutual Exclusion and Common Coordination Approaches

Mutual exclusion ensures only one actor within a conflicting group executes the protected region at a time. There are multiple implementations, each with its own limitations.

### Distributed Mutex

A distributed mutex stores ownership state in a shared system accessible by multiple runners. A runner proceeds only after acquiring the lock succeeds. Other runners wait or receive a `lock-busy` response.

The lock provider must offer atomic operations so two runners cannot acquire ownership simultaneously. Mechanisms may rely on database transactions, compare-and-set, conditional writes, or platform lock primitives. Never simulate a mutex by checking file existence and creating a file separately if check-and-create is not atomic.

### Queue Serialization

Instead of having workflows contend for a lock, the system enqueues changes by lock key. A consumer processes changes for the same unit one by one; independent units still run in parallel.

Queues can provide FIFO ordering, retries, visibility timeouts, and waiting states. However, define how stuck jobs, priority jobs, cancellations, and emergency changes are handled. A global FIFO queue harms throughput; partitioning by lock key serializes only changes targeting the same unit.

### Optimistic Concurrency Control

Some systems do not hold locks throughout an operation. Instead, the workflow reads the current generation or revision and writes only if the revision remains unchanged. If another actor modified the resource, the write is rejected and the workflow must re-read, re-evaluate, and retry.

For example, a pipeline reads resource generation `42`. When writing, it requires generation to still be `42`. If someone else updated it to `43`, the API returns a conflict error and the pipeline is prevented from overwriting the newer state with a stale plan.

Optimistic concurrency fits when conflicts are rare or when the platform already supports `resourceVersion`/`ETag`. It does not automatically serialize side effects outside the checked resource, such as database migrations or notifications.

### Maintenance Windows and Manual Gates

Large changes may be scheduled into maintenance windows or require operator confirmation before execution. These are scheduling and approval mechanisms, not substitutes for mutexes if two workflows can still run simultaneously. Manual approvals also do not stop another pipeline from editing the same resource.

## 4. Lifecycle of a Deployment Lock

A lock needs a clear lifecycle from request to release or revocation. Sample states:

1. **REQUESTED:** workflow requests permission to mutate.
2. **WAITING:** target is locked by another workflow or request is queued.
3. **ACQUIRED:** system grants lock ownership to an owner.
4. **RENEWING:** owner is renewing its lease to maintain ownership.
5. **RELEASED:** owner completes work and releases the lock.
6. **EXPIRED:** lease expired due to lack of renewal.
7. **REVOKED:** system or authorized operator revokes the lock per procedure.
8. **ABANDONED/RECOVERY_REQUIRED:** workflow lost contact or ended abnormally; target state reconciliation is required.

Each lock record should contain:

- Lock key and scope.
- Owner identity: pipeline run ID, workflow ID, or actor.
- Unique lease ID or lock token.
- Acquire time, expiry time, and last renewal timestamp.
- Resource revision or generation at start time.
- Change reason and Change ID.
- Workflow status and link to execution logs.
- Fencing token, if supported by the system.
- Release, revocation, or expiration metadata.

Do not use a standalone username as the owner ID because one person can trigger multiple concurrent pipelines. Use the specific execution run ID linked to the initiating actor.

### Acquire and Release Must Be Atomic

Acquire must guarantee only one owner receives rights. Release must verify the current owner/token before deleting or releasing the lock. If runner A's lease expired and runner B acquired a new lock, runner A must never be allowed to release B's lock simply because it still holds the old lock key.

The safe pattern is associating every acquisition with a unique token. Release commands succeed only if both token and owner match the active record. Avoid deleting locks by name without ownership checks.

## 5. Leases, Heartbeats, and Fencing Tokens

An indefinite lock can get stuck if a runner crashes, loses network connectivity, or its process is killed. A lease provides time-bounded ownership. The owner must renew before the lease expires; otherwise, the system can grant the lock to another workflow.

### Leases and Heartbeats

Suppose a lease has a 90-second duration. The owner sends a heartbeat every 20 seconds requesting renewal while still executing. If the runner stops and sends no heartbeat, the lease expires after the configured duration.

Principles:

- Lease duration must exceed normal network jitter and heartbeat processing time.
- Heartbeats must run reliably and independently while the workflow executes.
- The owner must halt or invalidate itself if it cannot confirm the lease remains valid.
- Never treat the runner process still running as proof the lease is still valid.
- Systems must use reliable clocks or expiry primitives; avoid relying on unsynchronized local clocks across machines.
- Renewals must check current owner/token so an old owner cannot renew a lease already reissued to someone else.

Short leases enable faster recovery but increase heartbeat load and risk losing locks due to transient network blips. Long leases reduce renewals but force other workflows to wait longer when an owner dies. Choose durations based on runner characteristics, networking, and operation risk.

### The Stale Owner Problem

A dangerous scenario: runner A holds a lock, pauses, or loses connectivity longer than the lease duration. The system grants the lock to runner B. Later, A resumes and sends resource write commands. Now A and B concurrently mutate the target even though the lock system believes only B owns it.

Fencing tokens address this. Each time a lock is granted, the system increments a monotonically increasing sequence number. For example, A receives token `41`, its lease expires, and B receives token `42`. The resource provider or state-writing layer must reject any operation carrying a token lower than the latest accepted token. Thus, delayed writes from A cannot overwrite B's changes.

Fencing works only when every write validates the token or passes through a validating coordination layer. Issuing tokens without the target resource verifying them will not stop stale owners.

### Leases Do Not Replace Fencing or Version Checks

A lease establishes ownership for a duration. It does not guarantee the old owner stopped executing upon disconnecting. For critical side-effecting changes, combine fencing tokens, optimistic concurrency, or idempotency mechanisms at the target resource.

## 6. Queues and Serialization by Lock Key

Queue serialization fits well when multiple changes must run sequentially. For example, releases to the same production service can be queued, while independent services still deploy in parallel.

Each queued job should carry:

- Lock key or partition key.
- Change ID and workflow ID.
- Target artifact/config revision.
- Request timestamp and priority.
- Preconditions or expected resource generation.
- Timeouts, retry policy, and cancellation state.
- Owner/actor and audit metadata.

### FIFO, Priority, and Fairness

FIFO is intuitive and preserves request order. However, one long job can block short jobs behind it. Priority queues help expedite incidents or urgent changes, yet can starve normal jobs if high-priority items keep arriving.

Apply fairness by service, environment, or requester group; cap consecutive priority bursts; or allow cancelling stale queued jobs. Rules must be transparent so users know why a deployment is waiting.

### Serialize Only the Necessary Scope

Do not lock all of production for every change if only one service is affected. Queues can partition by service/environment. If two services share database migrations, add a database-level lock or dependency key to prevent conflicting migrations.

A workflow may require multiple lock keys—for instance, modifying service A and `shared-prod` database. Establish a consistent lock acquisition order to prevent deadlocks. If one workflow acquires the service lock then waits for the database lock while another acquires the database lock then waits for the service lock, both wait forever. Sort lock keys canonically and always acquire in the same order, or use a coordinator that grants multiple locks atomically.

### Cancelling Queued Jobs

Jobs in `WAITING` state can be cancelled safely if no side effects have occurred. Jobs in `RUNNING` state should only be cancelled via workflow cancellation handling with checkpoints. Never delete a queue entry and assume running operations stopped.

## 7. Optimistic Concurrency and Checking Resource Revisions

Many resource APIs expose `generation`, `resourceVersion`, `ETag`, or `revision`. Workflows can use these values to detect whether another actor modified the resource since it was read.

Sample flow:

1. Read the resource and record its current revision.
2. Build a change plan based on that snapshot.
3. Before writing, send a condition requiring the revision to still match.
4. If the revision mismatches, abort the write.
5. Read the new state, recompute the diff, and verify continuation is safe.
6. Write with the new revision once preconditions pass.

Example:

~~~text
GET resource -> revision 42
Prepare desired state based on revision 42
PATCH resource with If-Match: 42
If current revision is 43 -> reject with conflict
Read revision 43 and reconcile before retry
~~~

This prevents lost updates when two actors read the same state and overwrite each other sequentially. It is especially useful for API resources, GitOps controllers, and versioned configs.

However, optimistic concurrency does not automatically protect external side effects. If a workflow already ran a database migration and then discovers a resource revision mismatch, the migration does not automatically roll back. Place revision checks before side effects and split workflows into checkpointed steps.

## 8. Combining Locks with Idempotency and Checkpoints

Locks prevent two workflows from concurrently changing a target; idempotency enables one workflow to retry without duplicating side effects. These two mechanisms solve different problems.

For example, a pipeline holds a lock and sends a release creation command. The server creates the release, but the response is lost. The pipeline times out and retries. Without an idempotency key or state check, it might create a second release. The lock does not prevent this because both calls come from the same lock owner.

Every side-effecting step should have a stable execution ID or idempotency key. On retry, the system checks whether the result already exists and resumes from verified state.

Checkpoints should store:

- Active lock key, owner, and fencing token.
- Last completed step ID.
- Before/after resource revisions.
- Executed side effects and reconciliation outcomes.
- Modified resources.
- Pending steps.
- Cancellation or recovery state.

When a runner restarts, it must verify its lease is still valid, reconcile target state, and resume per checkpoint. If the lease expired or the token is no longer current, the workflow must stop writing, re-acquire through the standard flow, and reconcile.

## 9. Interacting with Autoscalers, GitOps, and Controllers

Pipeline locks do not automatically block other controllers or actors. An autoscaler, GitOps controller, operator, or human operator can still modify resources while a pipeline holds a lock.

Distinguish between:

- **Human/pipeline changes:** intentional deployments, configuration updates, or maintenance.
- **Reconciliation controllers:** controllers continuously converging actual state toward desired state.
- **Autoscalers:** adjusting replica or node counts based on metrics.
- **Platform maintenance:** node drains, replacements, or control plane upgrades.
- **Emergency operations:** urgent fixes that may need to bypass queues.

A lock is effective only among actors that participate in or honor the lock mechanism. To coordinate with controllers, designate clear resource/field ownership and avoid two actors managing the same field. For example, if HPA manages replica counts, the pipeline should update the image template without overwriting replica counts unless explicitly coordinated.

### GitOps Reconciliation

When Git is the source of desired state, pipelines may create commits or pull requests modifying manifests, and GitOps controllers reconcile afterward. Two pipelines modifying the same manifest still require conflict control in Git or per-application queues. A lock solely inside a deploy pipeline does not stop someone else from merging a commit or editing the cluster directly.

Use branch protection, required checks, per-app/environment concurrency groups, and resource revisions to ensure changes are reviewed and reconciled in order. Define the source of truth per field so pipelines and controllers do not continuously overwrite each other.

### Emergency Overrides

During incidents, an urgent change may need priority. Overrides require an authorized actor, reason, scope, expiration, and audit trail. If an override takes over a lock held by another workflow, the system should stop or transition the current owner to a safe state rather than merely deleting the lock and starting a new operation.

## 10. Deadlocks, Starvation, and Coordination Failures

Locking can introduce new failure modes if poorly designed.

| Issue | Cause | Mitigation |
|---|---|---|
| Deadlock | Workflow holds lock A waiting for B; another holds B waiting for A | Enforce consistent acquisition order or multi-lock coordinator |
| Starvation | Regular jobs are continuously bypassed by priority jobs | Fairness, priority burst caps, and wait-time tracking |
| Stale lock | Runner dies without releasing lock | Leases, heartbeats, and recovery procedures |
| Stale owner | Old runner keeps writing after lease expires | Fencing tokens and resource version checks |
| Overly broad lock scope | Independent changes wait on each other | Narrow scope using a conflict map |
| Overly narrow lock scope | Conflicting workflows run concurrently | Cover all mutated resources and shared dependencies |
| Duplicate execution | Retries duplicate side effects | Idempotency keys and checkpoints |
| Premature release | Releasing lock before async operations finish | Hold ownership until final state is reconciled or explicitly handed off |
| Manual bypass | Operators edit directly outside the mechanism | RBAC, auditing, and emergency override procedures |
| Queue backlog | Long workflows or low runner capacity | Concurrency limits, runner scaling, and pruning stale jobs |

### Multi-Lock Deadlocks

If a workflow must lock multiple resources, avoid inconsistent acquisition ordering. Standardize order by sorted lock keys. If all required locks cannot be acquired within a timeout, release already-acquired locks and retry with backoff. Never hold one lock indefinitely while waiting for another.

### Starvation and Emergency Changes

A priority queue can prevent normal jobs from ever running if emergency jobs arrive continuously. Track wait durations and enforce fairness. After an emergency override, re-evaluate skipped jobs so they do not execute outdated plans against altered state.

## 11. Securing Locks and Mutation Permissions

The lock manager is part of the deployment control plane and must be secured. If any pipeline can delete another pipeline's lock, coordination loses all guarantees.

Enforce:

- Authentication for every acquire, renew, release, and revoke operation.
- Authorization scoped by service, environment, and target.
- Owner identity tied to workflow run and initiating actor.
- Audit logging for every lock state transition.
- Restrict release/revoke to the current owner or authorized admin roles per policy.
- Prevent clients from choosing their own fencing tokens or altering owner metadata.
- Enforce bounds on lease duration and heartbeat rates.
- Protect the lock store from out-of-band edits/deletions.
- Monitor anomalous access and override actions.

Never store credentials in lock metadata or logs. Store only identifiers and secret manager references when needed.

### Audit Trail

Every event should record:

- Lock key and scope.
- Owner/workflow ID and initiating actor.
- Action: requested, acquired, renewed, released, expired, revoked.
- Lease ID, fencing token, and resource revision.
- Timestamp, duration, and reason.
- Change ID and link to execution logs.
- Result or rejection code.

Audits answer why a pipeline waited, who held the lock, who overrode it, and whether a workflow attempted writes after lease expiry.

## 12. Example: Serializing Two Deployments to the Same Production Service

A team has two pipelines capable of releasing `catalog-api` to production. Pipeline A deploys version `7.4.0`; pipeline B deploys `7.5.0`. Both update the Deployment image, update config references, and run post-release checks.

The team defines the lock key as `production/catalog-api`. When pipeline A requests the lock, the system issues a lease owned by `run-A` with fencing token `105`. Pipeline B enters `WAITING`. A deploys its batch, verifies readiness, shifts traffic, and completes checks. After reconciling final state, A releases the lock.

B is granted a new lock with token `106`. Before executing, B re-reads the resource revision and current version state. Because the revision changed relative to B's earlier plan, the pipeline recomputes the diff and runs preflight checks. Only then does B deploy version `7.5.0`.

| Time | Pipeline A | Pipeline B | Lock State |
|---|---|---|---|
| T0 | Request lock | Request lock | Granted to A, B waiting |
| T1 | Deploy 7.4.0 | WAITING | Owner A, token 105 |
| T2 | Verify and post-release checks | WAITING | A still holds lock |
| T3 | Reconcile and release | WAITING | Lock released |
| T4 | Done | Acquire lock and re-read revision | Owner B, token 106 |
| T5 | Finished | Deploy 7.5.0 and verify | B holds lock |
| T6 | Finished | Release and record audit | No owner |

If A disconnects and its lease expires, B receives the lock only after the system confirms lease expiry using a reliable clock/store. B gets a new token. If A returns, any write attempts from A must be rejected by fencing/resource revision checks. B must reconcile actual state since A may have completed part of its changes before disconnecting.

If B is cancelled while `WAITING`, the job is marked `CANCELLED` with zero side effects. If B is cancelled after acquiring the lock, the workflow runs its cancellation handler, stops subsequent steps, saves checkpoints, and releases the lock only after target state is safe.

## 13. Handling Stuck Locks or Disconnected Workflows

Never delete a lock solely because it has existed for a long time. Before revoking, verify owner, lease, heartbeat, runner state, and already-applied changes.

Recovery procedure:

1. Read lock record, owner ID, lease expiry, token, and Change ID.
2. Check heartbeats and workflow/runner status.
3. Confirm the lease truly expired according to the lock store's clock.
4. Check whether the old runner could still be executing or has pending requests at the target system.
5. Read resource state and reconcile against the latest checkpoint.
6. If the owner is still active, ask the owner to finish or release per procedure.
7. If the owner is dead, revoke per policy and increment the fencing token for the new owner.
8. Run reconciliation/preflight before continuing any changes.
9. Record an audit entry with recovery reason, actor, and final state.

If you cannot prove the old runner lost write access, do not grant a new lock and let two workflows proceed concurrently. You may need to invalidate the old runner, credentials, or session, or wait for in-flight requests to finish before proceeding.

### When the Lock Store Is Unreachable

If the lock manager fails, workflows cannot confirm ownership. For high-risk write operations, the safe default is fail-closed: stop before mutating and retry once the lock service recovers. Never default to deploying without a lock when acquisition fails, as that breaks mutual exclusion.

Systems may have controlled emergency modes, but must enforce fencing or guarantee no other owner is running. Bypassing locks must be audited and reviewed post-incident.

## 14. Designing Lock Durations and Holding Boundaries

Holding locks too long delays other changes; releasing too early allows another workflow to modify resources while prior operations still produce side effects.

Hold locks across the entire conflicting region:

- Final preflight and revision verification.
- Target resource mutations.
- Migrations or config updates within the same scope.
- Traffic shifting and final state reconciliation.
- Asynchronous operations that may continue altering the same resources.

You do not necessarily need to hold a lock during long manual approvals if no writes have begun. Acquire approval first, then acquire the lock right before final preflight and execution. If state changed while waiting for approval, resource revision checks detect it and force the workflow to replan.

For multi-hour phased operations, consider splitting into smaller checkpointed transactions. Each phase acquires the lock, applies changes, persists state, and releases; the next phase re-reads state and verifies preconditions. This improves parallelism but is safe only if gaps between phases do not leave intermediate states vulnerable to interference by other workflows.

### Timeouts and Renewals

Configure three separate bounds:

- **Acquire timeout:** how long a workflow waits to obtain the lock.
- **Lease duration:** how long ownership stays valid without renewal.
- **Execution deadline:** maximum time allowed for the entire protected region.

Acquire timeouts prevent jobs from waiting forever. Lease durations enable recovery when runners crash. Execution deadlines bound abnormally long changes. These serve different purposes and should not be used interchangeably.

## 15. Deployment Lock Design and Operations Checklist

**Scope and Conflicts:**

- [ ] Identify affected services, environments, clusters, namespaces, and shared dependencies.
- [ ] Build a conflict map for write operations and controllers.
- [ ] Standardize lock keys so identical targets always use the exact same key.
- [ ] Lock only the scope requiring mutual exclusion; avoid unnecessary system-wide locks.
- [ ] Define acquisition order if a workflow needs multiple locks.

**Acquire, Renew, and Release:**

- [ ] Acquire is an atomic operation.
- [ ] Owner is bound to workflow run ID and actor.
- [ ] Leases have expiration and heartbeat/renewal.
- [ ] Renew and release verify the current owner/token.
- [ ] Fencing tokens or resource revision checks block stale owners.
- [ ] Acquire timeout, lease duration, and execution deadline are configured separately.
- [ ] Fail-safe behavior is defined when the lock store is unavailable.

**Queues and Concurrency:**

- [ ] Jobs with the same lock key are serialized.
- [ ] Independent jobs can run in parallel when non-conflicting.
- [ ] Rules exist for FIFO, priority, fairness, and cancellation.
- [ ] Retries do not duplicate side effects; idempotency keys are used.
- [ ] Workflows persist checkpoints and reconcile on resume.
- [ ] Coordination exists with autoscalers, GitOps, and resource-mutating controllers.

**Recovery and Security:**

- [ ] Procedures exist to inspect stale locks before revocation.
- [ ] Actual state is reconciled before granting continuation rights.
- [ ] Old owners cannot write after lease expiry or revocation.
- [ ] RBAC restricts acquire, release, revoke, and emergency overrides.
- [ ] Full audits capture actor, lock key, token, revision, timestamps, and reason.
- [ ] No secrets or credentials are written to lock records.
- [ ] Dashboards monitor active locks, wait times, lease expirations, and queue backlogs.

## 16. Connecting Deployment Locks to Automation and Reliability

Locking or serializing changes prevents multiple workflows from writing to the same target concurrently and creating inconsistent states. To be effective, coordination must align with real conflict boundaries, use atomic acquisition, leases, owner identities, fencing or revision checks, and include recovery and audit procedures.

In a pipeline, acquire the lock right before the side-effecting region, hold it until conflicting mutations are reconciled, and release it with verification. Jobs targeting the same unit can be queued while independent changes proceed in parallel. When a runner disconnects, block stale owners from writing and require the new workflow to reconcile state before continuing.

Locks do not replace idempotency, checkpoints, health checks, or rollbacks. Combining these mechanisms prevents conflicts among multiple actors while enabling recovery from failures without duplicating side effects or overwriting newer changes.
