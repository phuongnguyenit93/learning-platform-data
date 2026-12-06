# Locking or Coordinating Deployments Affecting the Same Scope

> **Chapter:** CI/CD and GitOps  
> **Module:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY — compare Recreate, Rolling Update, Blue-Green, and Canary deployment strategies by downtime requirements, resources, and risk levels. Learners practice traffic shifting, health checks, release observation, data compatibility assurance, and rollback on Kubernetes or the cloud.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain why two pipelines concurrently modifying a service, cluster, database, or traffic route can cause conflicts.
2. Identify the scope requiring coordination and choose an appropriate lock granularity.
3. Distinguish mutex/exclusive locks, sequential queues, leases, optimistic concurrency, and single-writer models.
4. Design locks with owners, TTLs, heartbeats, fencing tokens, timeouts, and safe release mechanisms.
5. Detect stale locks, split-brain, deadlocks, hung pipelines, and out-of-band actions outside pipelines.
6. Coordinate CI/CD with GitOps reconcilers to avoid multiple writers editing desired state simultaneously.
7. Coordinate database migrations, service rollouts, traffic shifts, and shared dependency changes.
8. Design deployment ordering when a release requires multiple scopes and has dependencies.
9. Handle cancellations, retries, rollbacks, and emergency deployments without allowing old releases to overwrite new ones.
10. Build metrics, audit trails, runbooks, and hands-on exercises to test concurrency.

## 1. Why Lock or Coordinate Deployments?

In a system with multiple teams and pipelines, deployments can be triggered nearly simultaneously:

- One pipeline updates Catalog API.
- Another pipeline modifies a ConfigMap for the same service.
- A GitOps controller is reconciling production manifests.
- A database job runs a migration on a shared schema.
- Another release shifts traffic between stable and candidate.
- A manual operation is executed while a pipeline is still running.

If changes affect the same resource or scope, they can overwrite each other's state or produce an invalid intermediate state.

For instance, pipeline A deploys image v12 and sets the replica count to 6. Pipeline B deploys config v13 and updates the same Pod template. If both modify one Deployment, write and reconciliation ordering could drop one change or run a rollout with an untested image/config combination.

A more severe example is two pipelines running migrations on the same database simultaneously. They can contend for locks, increase load, execute DDL out of order, or cause applications to observe schemas in a transitional state.

**Deployment locking coordinates write authority over one scope at a time.** The goal is to ensure changes occur in a predictable, verifiable, and recoverable order.

Not every pipeline needs a global lock. What matters is identifying which resources truly conflict, who the authoritative writer is, and which points in the workflow must be protected.

## 2. Identifying the Scope Requiring Coordination

### 2.1. What Is a Deployment Scope?

A deployment scope is the set of resources or states that a deployment can alter and that may conflict with another deployment.

A scope can be:

- One service in one environment.
- One Deployment or StatefulSet in one namespace.
- One cluster or region.
- One shared database/schema.
- One gateway/Ingress or traffic routing rule.
- One group of feature flags or configuration bundle.
- A set of resources updated together in a single release.

Example scope keys:

```text
production/cluster-a/namespace-catalog/service-catalog-api
production/database/customer-schema
production/region-ap-southeast-1/traffic/catalog-api
production/feature-flags/checkout
```

Scope keys must be stable and constructed from normalized resource identities. Do not use arbitrary display names that can change across pipelines.

### 2.2. Overly Broad vs. Overly Narrow Locks

| Granularity | Advantages | Risks |
|---|---|---|
| Global production lock | Easy to understand, avoids most conflicts | Blocks independent services, reduces throughput |
| Cluster lock | Protects cluster-level changes | Can block unrelated namespaces/services |
| Namespace lock | Reduces conflicts within a namespace | Still overly broad if multiple independent services exist |
| Service lock | Coordinates releases for one service | Does not protect shared databases or gateways |
| Resource lock | Increases concurrency for independent resources | Must accurately identify all dependencies |
| Shared dependency lock | Protects shared databases/gateways/queues | Requires coordinating multiple consumer services |

Overly broad locks force pipelines to wait even with no conflict. Overly narrow locks miss shared dependencies and create a false sense of safety.

### 2.3. Building a Conflict Map

Before choosing scopes, list resources a release may modify:

| Change | Direct Resources | Shared Dependencies Potentially Affected |
|---|---|---|
| Deploy service image | Service Deployment/Pods | Database, cache, queue |
| Change ConfigMap | ConfigMap and Pod template | All Pods reading that config |
| Schema migration | Database/schema/tables | All services/workers reading/writing the schema |
| Traffic shift | Ingress/Gateway/Service mesh routes | Stable and candidate both receiving traffic |
| Credential rotation | Secret/credential provider | Connection pools and all consumers |
| Cluster policy change | Cluster-scoped objects | Multiple namespaces/services |

The scope should cover directly modified resources as well as operations that cannot safely run concurrently.

### 2.4. Lock Scope and Rollout Scope Can Differ

A Canary may open only 5% traffic, yet still modify a shared database or gateway route. Therefore, lock scope does not necessarily equal traffic percentage or deployed Pod group.

Conversely, two services can roll out concurrently if they use independent resources and dependencies are designed for compatibility.

Do not assume that because each pipeline deploys a different service they cannot conflict. Conflicts frequently occur in shared databases, configs, secrets, routing, or cluster resources.

## 3. Common Coordination Mechanisms

### 3.1. Exclusive Lock / Mutex

A mutex guarantees that only one owner holds authority to modify a scope at a time.

Basic flow:

1. Pipeline requests a lock by scope key.
2. Lock manager verifies the scope has no valid owner.
3. One pipeline receives the lock and an ownership token.
4. Pipeline executes protected changes.
5. Pipeline releases the lock upon completion or failure.
6. Other pipelines wait or receive a lock-busy result.

The advantage is a simple, explainable model. The limitation is that pipelines may wait a long time and locks can be held past due if the owner dies without releasing.

### 3.2. Sequential Queue

A queue accepts deployment requests and executes them in a defined order.

Options include:

- FIFO by request time.
- Priority queue for emergency fixes.
- Merge queue for Git changes.
- Per-service/environment queue.
- Queue with coalescing to skip outdated intermediate releases.

Queues prevent multiple pipelines from running concurrently on a scope. However, queues do not protect resources if another path bypasses the queue.

### 3.3. Time-Bounded Lease

A lease is temporary time-bounded ownership. The owner must renew periodically to keep holding authority.

A lease typically includes:

- Scope key.
- Owner identity.
- Lease ID or generation.
- Acquisition timestamp.
- Expiration timestamp.
- Last renewal timestamp.
- Fencing token or monotonically increasing generation if supported.
- Status and audit metadata.

Leases suit long-running pipelines because locks can auto-expire when an owner loses the ability to renew. However, a TTL alone cannot stop a stale owner from writing after the lease expires.

### 3.4. Optimistic Concurrency

Optimistic concurrency does not hold a lock for the entire duration. A writer reads the current revision, prepares changes, and commits only if the revision has not been changed by another writer.

For example:

- Read `resourceVersion` or Git commit SHA.
- Create a patch based on that revision.
- Commit conditionally if the revision still matches.
- On conflict, re-read state and recompute changes.

This mechanism suits short, retryable updates that do not require long exclusive ownership. It does not replace locks for multi-step operations with irreversible side effects.

### 3.5. Single-Writer Model

Single-writer means one designated system or controller serves as the authoritative writer for a scope. Other actors only submit desired changes to that writer.

For example:

- Developers open pull requests.
- A merge queue serializes changes.
- A single GitOps controller reconciles the cluster.
- Pipelines do not run direct apply commands concurrently with the controller.
- Out-of-GitOps changes occur via an audited break-glass procedure.

Single-writer reduces places able to write desired state. It does not automatically resolve runtime effects on databases or dependencies outside the controller's scope.

### 3.6. Quick Comparison

| Mechanism | What Does It Protect? | When Appropriate |
|---|---|---|
| Mutex | One owner modifies a scope at a time | Same-service/resource releases with long operation chains |
| Queue | Execution order across multiple requests | Multiple pipelines waiting on one environment |
| Lease | Temporary ownership with renew/expiry | Long pipelines or distributed coordinators |
| Optimistic concurrency | Rejects writes if state changed | Short revision-based updates |
| Single writer | One authoritative source writes desired state | GitOps and controller-driven deployments |

A system can combine mechanisms: a queue selects ordering, a lease grants execution authority, fencing tokens block stale owners, and optimistic concurrency protects individual writes.

## 4. Designing Safe Locks in Distributed Environments

### 4.1. Why Are Distributed Locks Harder Than Single-Process Mutexes?

In a single process, mutexes are managed by the runtime and an owner cannot continue executing on another machine after the process exits.

In distributed systems:

- A pipeline can pause indefinitely due to networking or runner suspension.
- The lock manager can lose connectivity.
- A worker may not receive notification that its lease expired.
- Two coordinators may observe different states temporarily.
- Acquire/release requests may time out even though the server processed them.
- An old pipeline can resume running after a new pipeline has acquired the lease.

Hence, distributed locks need owner identity, expiration, compare-and-set operations, and mechanisms preventing stale owners from writing further.

### 4.2. Lease TTL and Heartbeat

For example, a lease with a 60-second TTL where the owner renews every 20 seconds. If the owner fails to renew, the lease can be granted to another pipeline after expiration.

Values are examples only. TTL must consider:

- Maximum runner pause duration.
- Network latency.
- Request processing time to the lock manager.
- Ability to renew under system overload.
- Severity if the lock is reclaimed prematurely.
- Time to detect a dead owner.

Too short a TTL causes false expirations while the pipeline is active. Too long a TTL leaves the scope locked when the owner is truly dead.

### 4.3. Fencing Token

An expired lease cannot force an old process to stop immediately. For example:

1. Pipeline A acquires lease generation 41.
2. A pauses due to runner/network issues.
3. A's lease expires.
4. Pipeline B acquires lease generation 42.
5. A resumes and attempts to write changes.

If the system checks ownership only at acquire time, A could write after B. A fencing token is a monotonically increasing generation number issued each time ownership changes. Protected resources must reject operations carrying a token older than the already-accepted token.

Example logic:

```text
if incoming_fencing_token < resource.last_accepted_token:
    reject_write("stale lock owner")
else:
    accept_write()
    resource.last_accepted_token = incoming_fencing_token
```

Fencing is effective only if all critical writes pass through a resource/gateway that validates the token. A token merely logged and never checked downstream does not stop stale writers.

### 4.4. Compare-and-Set and Ownership Checks

For acquire/renew/release, use conditional operations:

- Acquire only if no lock exists or the lease has expired per policy.
- Renew only if owner ID and generation still match.
- Release only if owner ID and generation still match.
- Never delete a lock solely by scope key.
- Never allow another pipeline to release the current owner's lock.

If pipeline A times out during acquire, it must re-read state before retrying to avoid falsely assuming the previous request failed.

### 4.5. Lock Timeouts and Fail-Closed

If the lock manager cannot confirm ownership, the pipeline should not proceed with mutations inside the protected scope.

A policy can:

- Wait within bounds.
- Retry with exponential backoff and jitter.
- Cancel or re-queue the request.
- Escalate upon timeout.
- Fail closed for production/destructive changes.

Do not fall back to best-effort deploys when failing to acquire a lock unless it is a separate, approved emergency procedure.

## 5. Avoiding Stale Locks, Deadlocks, and Split-Brain

### 5.1. Stale Locks

Stale locks occur when an owner dies or can no longer proceed while the lock remains held.

Remediation:

- Use lease TTLs.
- Maintain heartbeats and last-renew timestamps.
- Display owner, pipeline URL, release ID, and acquisition time.
- Reclaim only after checking lease expiry under consistent rules.
- Log an audit event upon reclaim.
- Use fencing tokens to block old owners.
- Do not delete locks manually without verifying whether the owner is still active.

### 5.2. Deadlocks When Locking Multiple Scopes

Suppose pipeline A locks the database and waits for the service. Pipeline B locks the service and waits for the database. Both hold one lock and wait on each other.

Countermeasures:

1. Sort scope keys in a canonical order and always acquire in the same order.
2. Or ask the coordinator to grant all locks as an atomic operation.
3. If the next lock cannot be acquired, release held locks and retry the whole set.
4. Set acquisition timeouts.
5. Do not hold locks while waiting on human approvals or long deployment windows.
6. Record lock dependencies to detect wait cycles.

Example canonical order:

```text
1. production/cluster-a
2. production/database/catalog
3. production/service/catalog-api
4. production/traffic/catalog-api
```

The order must be defined consistently across every pipeline.

### 5.3. Split-Brain

Split-brain happens when two actors believe they own the same scope. Causes include an inconsistent lock service, lease expiration, network partitions, or flawed failover mechanisms.

Reduce risk via:

- A lock store with appropriate consistency for compare-and-set.
- Unique owner identities and generations.
- Fencing tokens validated at target resources.
- Blocking deploys when disconnected from the lock manager.
- Monitoring duplicate owners and lease transitions.
- Rehearsing failovers, runner pauses, and network partitions.

Do not claim a lock is safe just because it uses a Redis key with a TTL. Verify consistency, failover semantics, and downstream enforcement.

## 6. Choosing When to Acquire and Release Locks

### 6.1. Do Not Lock Too Early

If a lock is acquired before building, testing, or waiting for approvals, the pipeline may hold the scope for a long time without mutating resources.

Steps that can typically run in parallel before acquiring:

- Build immutable artifact.
- Unit tests.
- Static analysis.
- Security scans.
- Generate manifest diff.
- Prepare release plan.
- Gather approvals for a fixed scope/digest.

Before mutation starts, the pipeline acquires the lock and verifies the release still matches the revision, approvals remain valid, and evidence is not stale.

### 6.2. Do Not Release Too Early

If the lock is released immediately after apply, while rollout, traffic shifting, or migration is still underway, another pipeline might start a conflicting change.

The lock should be held through stages requiring serialization:

- Applying protected changes.
- Waiting for rollout or migration criteria.
- Checking health/guardrails.
- Traffic promotion if within the same scope.
- Completion or rollback to a defined state.

However, holding an exclusive lock across an entire long observation window is not always necessary if the candidate is running steadily and other changes can be safe. In that case, a release coordinator with a reservation/active rollout state can be used, or promotion operations locked separately. Clearly define which operations may run concurrently during observation.

### 6.3. Lock Lifetime by Stage

| Stage | Need Lock? | Reason |
|---|---|---|
| Build/test | Usually no | Not mutating production scope yet |
| Approval wait | Usually do not hold exclusive lock | Avoid blocking scope while waiting for humans |
| Production preflight | Short acquisition possible | Verify state was not altered prior to mutation |
| Apply manifest | Yes | Prevent concurrent writers |
| Database migration | Dedicated database/schema lock | Serialize conflicting DDL/backfills |
| Rollout health check | Depends on scope/policy | May hold an active rollout reservation |
| Traffic promotion | Yes if sharing route/scope | Prevent two releases changing routing simultaneously |
| Long observation | Can use reservation or coordinator state | Avoid holding hard locks unnecessarily |
| Contract/destructive change | Yes, usually strict lock | Prevent other consumers/releases from creating dependencies |
| Cleanup | Lock scope affected by cleanup | Avoid deleting resources of a newer release |

### 6.4. Release in Finally/Cleanup

Pipelines must release locks on:

- Success.
- Failure.
- Cancellation.
- Deadline expiration.
- Runner termination.
- Lease invalidation.

Use cleanup/finally blocks in workflows to release if owner/generation still match. If a process is killed and skips cleanup, TTL/lease expiry acts as a secondary recovery layer.

Do not release a lock if the pipeline can no longer prove ownership. If the lease has already passed to a new owner, the old release attempt must be rejected.

## 7. Coordinating Multiple Pipelines in CI/CD

### 7.1. Concurrency Groups

Many CI/CD platforms provide concurrency groups or environment locks. The idea is that all jobs sharing a key are serialized or only one job runs.

Example lock by service/environment:

```text
concurrency_key = "deploy:production:catalog-api"
```

Pipelines for Catalog API production sharing the key will not run mutations concurrently. Billing API pipelines have a different key and can run in parallel unless sharing a conflicting dependency scope.

Configuration names and semantics vary by CI provider. Verify:

- Do new jobs wait or cancel old jobs?
- Is it FIFO?
- Are multiple pending jobs allowed?
- Does the lock survive runner restarts?
- Does the lock cover the entire job or only one stage?
- Does cancellation execute cleanup?
- Do scope keys apply across all repositories/teams?

### 7.2. Cancel-in-Progress Can Be Dangerous

Some systems let new jobs cancel running jobs in the same concurrency group. This is helpful for build/test or preview environments, but can be dangerous if the old job is:

- Running a migration.
- Executing a traffic shift.
- Draining connections.
- Rotating shared secrets.
- Modifying resources in multiple steps.
- Recovering from a failed deploy.

Do not cancel a mutating deployment merely because a newer commit arrived. Allow the old job to stop safely, determine actual state, and hand off ownership cleanly.

### 7.3. Queues and Coalescing

If multiple consecutive commits arrive for the same service, deploying every intermediate commit is not always necessary.

Pending requests can be coalesced:

- Let the running job reach a safe point.
- Skip superseded pending releases.
- Pick the latest release that has been fully built/tested.
- Keep request history and skip reasons.
- Do not merge two migrations or side effects if business ordering is mandatory.

Coalescing does not mean deleting commits or skipping necessary migrations. The release manifest must specify the target state and dependent migrations.

## 8. GitOps: One Desired-State Source, One Authoritative Writer

### 8.1. How Does GitOps Reconciliation Work?

In GitOps, a repository stores desired state. A controller watches the repository and reconciles the cluster to bring actual state closer to desired state.

A pipeline can open a pull request or commit manifest changes. The GitOps controller then applies the merged state.

This yields a strong coordination model if:

- There is one authoritative desired-state source.
- Changes are reviewed and merged in order.
- The controller is the primary writer for resources in scope.
- Manual operations do not introduce out-of-process drift.
- Releases are tracked until controller sync and health pass.

### 8.2. Sequential Git Merges Are Not Enough for Every Runtime Conflict

Two pull requests can merge sequentially while two rollouts still overlap if the controller reconciles quickly and the first release has not finished health/promotion checks.

For example:

1. Commit A updates image v12.
2. Controller starts rolling out v12.
3. Commit B updates config or image v13.
4. Controller proceeds to reconcile the new desired state.
5. Rollout v12 can be superseded before observation completes.

If workflow policy requires v12 to clear Canary gates before v13 is promoted, a release coordinator or merge/promotion gate must preserve ordering across the full required lifecycle.

### 8.3. Avoiding Two Writers Managing the Same Resource

Avoid having:

- A GitOps controller managing a Deployment.
- Another pipeline running direct apply commands on the same Deployment.
- Another operator modifying the same fields without clear field ownership.
- Operators editing production directly and GitOps immediately reverting or overwriting it.

Choose one authoritative writer per field/resource. If emergency manual changes are needed, record the change, update the source of truth, and reconcile per procedure.

### 8.4. Merge Queues and Promotion Queues

You can use:

- Pull request reviews to validate changes.
- Merge queues to serialize repository updates.
- Release queues to serialize promotions.
- GitOps controllers to apply desired state.
- Health gates to decide whether the next revision may merge/promote.

A merge queue controls the order of Git changes; a release queue controls the order of runtime effects. The two queues solve related but distinct problems.

## 9. Kubernetes Leases and Optimistic Concurrency

### 9.1. Lease API

Kubernetes provides the `Lease` resource in the `coordination.k8s.io` API group, often used for leader election and coordination.

Important fields include:

- `holderIdentity`: identity of the holder.
- `leaseDurationSeconds`: duration of the lease.
- `acquireTime`: acquisition timestamp.
- `renewTime`: last renewal timestamp.
- `leaseTransitions`: number of holder handoffs.

Illustrative object example:

```yaml
apiVersion: coordination.k8s.io/v1
kind: Lease
metadata:
  name: deploy-catalog-api-production
  namespace: deployment-coordination
spec:
  holderIdentity: pipeline-8421
  leaseDurationSeconds: 60
  acquireTime: "2026-11-30T10:00:00Z"
  renewTime: "2026-11-30T10:00:20Z"
  leaseTransitions: 7
```

This is an illustrative Lease state example. A coordinator must manage updates via API, `resourceVersion`, and ownership rules; do not copy static timestamps/generations into manifests and treat them as working locks.

The Lease API does not inherently supply fencing tokens for all protected resources. If stale owners must be blocked from writing, the coordinator must issue monotonically increasing generations and target resources/gateways must validate that token.

### 9.2. ResourceVersion and Compare-and-Set

The Kubernetes API uses `resourceVersion` to support optimistic concurrency. When updating an object, clients base updates on the read revision; if the object was modified by another writer, the update can conflict and require re-reading.

This prevents lost updates at the object level. It does not automatically serialize an entire multi-object workflow involving database migrations, traffic shifts, and health gates.

### 9.3. RBAC and Namespaces

If using Leases for coordination:

- Only the coordinator/service account may create, read, and update relevant Leases.
- Do not grant Lease write access to all workloads.
- Standardize scope names and namespaces.
- Do not let pipelines arbitrarily overwrite `holderIdentity` to seize ownership.
- Audit acquire, renew, takeover, and release events.
- Have a cleanup policy for old Leases without deleting still-valid Leases.

### 9.4. When to Use an External Coordinator?

If a release must lock multiple clusters, databases, cloud resources, or multiple GitOps controllers, a Kubernetes Lease in a single cluster may be insufficient as a global coordination source.

A release orchestration service or lock store with appropriate consistency and durability can be used. Regardless of tooling, maintain the same principles: normalized scopes, owners, leases, generations/fencing, auditing, and downstream enforcement.

## 10. Coordinating Database Migrations and Shared Dependencies

### 10.1. Why Do Migrations Need Dedicated Locks?

A service lock does not protect a database if multiple services run migrations on one schema.

Database migrations can:

- Create or drop indexes.
- Add/drop columns.
- Modify constraints.
- Backfill large datasets.
- Move data across tables.
- Alter stored procedures or views.
- Change transaction/locking behavior.

These operations can conflict or create substantial load even when pipelines deploy different services.

### 10.2. Migration Locks

Migration frameworks typically have a migration history table or dedicated locking mechanism. Some databases support advisory locks. Verify tool/engine semantics:

- Is the lock scoped to database/schema or migration set?
- Does the lock expire automatically if the connection/process dies?
- Can two migration runners execute concurrently?
- Are migrations transactional or non-transactional?
- Which DDL cannot run inside a transaction?
- What are the lock timeout and retry behaviors?

Do not rely on a pipeline lock instead of a migration lock if someone could run migrations through another path.

### 10.3. Coordinating App Releases with Migrations

A release may include:

1. Acquire service scope.
2. Acquire database/schema scope.
3. Apply expand migration.
4. Deploy compatible app.
5. Backfill via a separate checkpointed job.
6. Verify data correctness.
7. Open traffic/promotion.
8. Keep old schema during the rollback window.
9. Contract after criteria and separate approval are met.

An exclusive database lock does not necessarily need to be held for the entire rollback window. Once DDL completes, the database can operate normally if schemas are compatible. Distinguish locks for DDL/migrations from release reservations for promotion steps.

### 10.4. Other Shared Dependencies

Apply the same thinking to:

- Message broker topics/schemas.
- Shared cache namespaces.
- API gateway routes.
- TLS certificates/secrets.
- Service mesh policies.
- Cluster-wide CRDs/operators.
- DNS records.
- Feature flag namespaces.

Scopes must cover modified dependencies and potentially impacted consumers.

## 11. Coordinating Multiple Scopes and Dependency Graphs

### 11.1. One Release May Need Multiple Locks

For example, a Checkout API release may require:

- `production/cluster-a/namespace-checkout`
- `production/database/checkout-schema`
- `production/gateway/checkout-route`
- `production/secrets/payment-credentials`

If locks are acquired piecemeal, a pipeline can hold some while waiting for others. Use canonical ordering or a coordinator capable of acquiring a set of scopes.

### 11.2. Dependency Graphs

Represent dependency relationships:

```mermaid
flowchart TD
    A[Expand database schema] --> B[Deploy compatible app]
    B --> C[Backfill and reconcile]
    C --> D[Promote traffic]
    D --> E[Observe rollback window]
    E --> F[Contract old schema]
```

Independent steps can run in parallel. Dependent steps must be ordered. Locks do not replace dependency graphs; they merely prevent certain concurrent activities.

### 11.3. Deterministic Lock Ordering

If multiple releases need database and service locks, all must acquire them in the same order. For example:

1. Organization/environment scope.
2. Cluster/region scope.
3. Shared dependency scope.
4. Service scope.
5. Traffic route scope.

Define a canonical ordering in the coordinator. Do not allow each pipeline to order locks differently.

### 11.4. Priority and Fairness

If a long release continuously holds a scope, other releases could wait indefinitely. Policies are needed:

- FIFO or weighted fairness.
- Priority for emergency fixes.
- Maximum wait time limits.
- Maximum lease hold limits.
- Queue age alerts.
- Mechanism to cancel superseded pending releases.
- Preventing emergency priority from starving regular releases indefinitely.

Emergency priority must not bypass compatibility or safety checks. It only changes queue ordering and requires emergency-process approval.

## 12. Sample Orchestration Pipeline

### 12.1. Overall Flow

1. Build immutable artifact and run tests.
2. Create release manifest containing digest, config revision, and scope set.
3. Classify risk and complete required approvals.
4. Identify all conflicting scopes.
5. Acquire locks/leases in canonical order.
6. Verify owner/generation and that desired state has not changed.
7. Execute mutations.
8. Monitor rollout, migration, and health gates.
9. Record deployment results and actual state.
10. Release locks/reservations with verified ownership.
11. On failure, execute rollback/forward recovery per plan before admitting the next release to the scope.

### 12.2. Acquire/Renew/Release Pseudocode

```text
release = load_immutable_release_manifest()
scopes = canonical_sort(release.mutation_scopes)

assert automated_checks_pass(release)
assert approvals_valid_for(release)

leases = []

try:
    for scope in scopes:
        lease = acquire_lease(
            scope = scope,
            owner = release.pipeline_id,
            ttl = 60
        )
        leases.append(lease)

    assert all_leases_owned_by_current_pipeline(leases)
    assert desired_state_revision_matches(release)

    start_lease_renewal(leases)

    apply_release_changes(release)
    wait_for_rollout_and_health_gates(release)

    record_release_success(release)
finally:
    stop_lease_renewal()
    for lease in reverse(leases):
        release_if_still_owned(lease)
```

This is pseudocode illustrating policy. Implementations must handle failures when acquiring a second scope fails: release already-held leases and retry the full set with backoff. Do not proceed with mutations when only a subset of scopes is protected.

### 12.3. Handling Mid-Flight Lease Loss

If heartbeats fail or the coordinator confirms the lease is lost:

- Stop initiating new mutations.
- Do not proceed with traffic promotions.
- Check fencing generation.
- Transition the pipeline to an `ownership-lost` state.
- Record completed vs. incomplete mutations.
- Resume only after acquiring new authority and verifying actual state.
- Do not assume the job can continue from the next line.

For committed DDL or irreversible side effects, record state and follow the recovery plan. Do not attempt automatic rollbacks before knowing which effects occurred.

## 13. Rollback, Cancellation, and Newer Releases

### 13.1. Rollback Must Also Be Coordinated

Rollback modifies the same scope as deploy. If an older pipeline rolls back while a newer pipeline deploys, states can overwrite back and forth.

Procedure:

1. Stop promotion of the failing release.
2. Determine which release is currently the owner and actual state.
3. Acquire or hold the scope lock per policy.
4. Check whether a newer release has already been applied.
5. Roll back to the chosen revision or execute a forward fix.
6. Verify health and data compatibility.
7. Record rollback event and release lineage.
8. Release the lock only when the scope is in a verified state.

Do not let a rollback job using an old manifest overwrite an approved newer release.

### 13.2. Cancellation Does Not Mean No Mutation Occurred

A canceled pipeline may already have:

- Applied partial manifests.
- Created a migration.
- Changed traffic weights.
- Rotated part of a credential.
- Drained some Pods.
- Updated feature flags.

Upon cancellation, check actual state before yielding the scope. Never simply mark the job canceled and delete the lock immediately.

### 13.3. Superseded Releases

If release R2 supersedes R1 in the queue:

- If R1 has not mutated yet, it can be canceled and marked superseded.
- If R1 is mid-mutation, allow it to reach a safe point and then stop or finish recovery.
- If R1 partially promoted, R2 must build on R1's actual state and dependencies.
- Do not delete R1's evidence/audits.
- Record the `supersedes` relationship for traceability.

### 13.4. Rollback May Need High Priority

An incident may require rolling back ahead of queued releases. The queue can permit emergency priority, provided checks verify:

- Current lock owner.
- Whether an uninterruptible operation is underway.
- Whether the rollback target is compatible with current state.
- Whether writers must be stopped or traffic drained first.
- Whether an authorized person approved the emergency action.

Never seize a lock by deleting an active owner record.

## 14. Observability and Auditing for Deployment Coordination

Track lock and queue state as part of the deployment system:

| Metric/Event | Meaning |
|---|---|
| Active locks by scope | Which scopes are currently locked |
| Lock wait duration | How long pipelines wait |
| Lease renew success/failure | Whether owners maintain leases |
| Lease expiry/takeover count | How often leases expire or switch owners |
| Duplicate owner attempt | Multiple actors requesting the same scope |
| Fencing rejection count | Writes rejected due to stale tokens |
| Queue depth/age | Number and age of waiting requests |
| Lock hold duration | How long locks are held |
| Lock acquisition timeout | Pipelines failing to acquire locks |
| Ownership lost | Pipelines losing authority mid-run |
| Deployment overlap prevented | Number of times the coordinator blocked conflicts |
| Reconcile lag | Desired state not yet converged |
| Rollout superseded count | Releases superseded while waiting/running |
| Manual override count | Operations outside standard flows |

### 14.1. Audit Records

Every lock event should record:

- Scope key.
- Owner identity and pipeline/run ID.
- Release ID and artifact digest.
- Acquire/renew/release/expire/reclaim event.
- Lease generation/fencing token.
- Timestamp.
- Result and reason.
- Before/after resource revision.
- Approval/change/incident ID if applicable.

Do not store secrets or authentication tokens. Owner identity should be a traceable service or pipeline identity.

### 14.2. Alerts

Alert when:

- Locks are held beyond policy thresholds.
- Consecutive lease renewal failures occur.
- Duplicate owners are detected.
- A pipeline loses its lease during mutations.
- Queue age exceeds SLA.
- Stale lock reclaims occur frequently.
- GitOps drift persists.
- Production operations occur outside the coordinator.
- Rollbacks or migrations are blocked by locks with unknown owners.

### 14.3. Scope-Based Dashboard

A good dashboard should answer:

- Which scopes are locked?
- Who holds them?
- Which release is running?
- Which stage is it in?
- How long is the lease still valid?
- Which releases are waiting?
- Are there emergency requests?
- Does actual state match desired state?
- Is it safe to cancel or is recovery required?

## 15. Practical Example: Two Pipelines Simultaneously Updating Catalog API

### 15.1. Context

Production contains:

- Catalog API Deployment in the `catalog` namespace.
- Shared ConfigMap across 5 Pods.
- Catalog database used by the API and workers.
- Gateway route for stable/candidate.
- GitOps controller reconciling the Deployment and ConfigMap.

Two pipelines start nearly simultaneously:

- **Pipeline A:** releases image v12 and changes the ConfigMap timeout.
- **Pipeline B:** updates the ConfigMap log level and increases Canary traffic to 25%.
- Another migration job is creating an index in the database.

### 15.2. Identifying Conflicts

| Resource | Pipeline A | Pipeline B | Migration |
|---|---|---|---|
| Catalog API Deployment | Writes image | Potentially affected via promotion | — |
| ConfigMap | Writes timeout | Writes log level | — |
| Gateway route | — | Writes traffic weight | — |
| Catalog database | Runtime usage | Runtime usage | DDL/index |
| Git desired state | Edits manifest | Edits manifest | Possibly unrelated |

If A and B both write to the ConfigMap, one patch can overwrite the other's field or revision depending on update method. If B opens traffic before A's rollout finishes, candidate/stable may run with inconsistent configurations.

### 15.3. Coordination Design

- Service scope `production/catalog-api` serializes image/config rollouts.
- Config scope `production/config/catalog-api` protects the shared revision.
- Traffic scope `production/gateway/catalog-api` protects promotion.
- Database scope `production/database/catalog` locks only conflicting DDL/migrations.
- GitOps is the sole writer for Deployment/ConfigMap; pipelines open PRs/commits instead of applying directly.
- Release coordinator holds an active rollout reservation until health/promotion gates conclude.
- Migration runner uses a dedicated database migration lock.

### 15.4. Processing Order

1. Both pipelines build/test in parallel.
2. Pipeline A enters the service/config scope queue first.
3. A merges desired state via the merge queue; GitOps reconciles image v12 and the new config revision.
4. A waits for rollout Ready and health gates.
5. If A requires Canary, A holds the traffic reservation during promotion steps.
6. Pipeline B waits until the scope is released or the coordinator allows independent stages.
7. The migration runner acquires the database scope and verifies app compatibility before running DDL.
8. Once the migration completes, dependent releases can proceed.
9. Every step records release/config/database revisions for reconciliation.

If B only changes log levels and policy permits independent dynamic updates, the log-level scope can be separated from the rollout scope. However, if the ConfigMap is read as a shared snapshot or Pod template checksums change, it will still trigger a rollout and must be coordinated as a service change.

### 15.5. When A Loses Its Runner Mid-Flight

- A's lease expires after failing to renew.
- The coordinator checks generation and grants a new lease to the recovery pipeline.
- Pipeline B must not proceed simply because the lock expired; actual Deployment, ConfigMap, Git revision, and rollout state must be inspected.
- If A already applied the image but had not finished health gates, recovery decides whether to continue health checks, roll back, or supersede.
- The new fencing token/generation blocks the old A from writing further if it recovers, provided all write paths check the token.

## 16. Common Pitfalls

1. **One global lock for all production services.** Unnecessarily reduces concurrency; choose scopes based on a conflict map.
2. **Locking by service but forgetting shared databases.** Two services can still run conflicting migrations; create dedicated database/schema scopes.
3. **Using only CI concurrency groups when deploy paths exist outside CI.** Manual changes or GitOps still write concurrently; unify writers and govern all entry points.
4. **Lease TTL expires while the old owner still runs.** Can cause stale writes; use fencing tokens and verify at target resources.
5. **Releasing a lock by scope key without verifying owner.** Can delete another pipeline's lock; compare owner ID and generation.
6. **Acquiring multiple locks in arbitrary order.** Causes deadlocks; use canonical ordering or atomic acquisition.
7. **Holding locks while waiting for approvals.** Human wait times block the scope; complete approvals before acquiring exclusive locks.
8. **Releasing locks immediately after apply.** Rollout/traffic shifts are still underway; hold reservations across conflicting stages.
9. **Cancel-in-progress for jobs running migrations.** Can halt mid-side-effect; use graceful cancellation and state recovery.
10. **Two writers editing resources managed by GitOps.** Controller and pipeline overwrite each other; use single-writer.
11. **Assuming a Git merge queue guarantees sequential runtime rollouts.** Commits can merge while an older rollout is still running; use a release/promotion coordinator.
12. **Manually deleting stale locks without verification.** Owners might still be active; inspect leases/generations and audit before reclaiming.
13. **Lacking queue fairness.** Regular releases can wait indefinitely; define FIFO/priority and queue SLAs.
14. **Emergency bypasses without audit trails.** Changes become untraceable; attach incidents, scopes, and authorized actors.
15. **Rolling back without acquiring locks.** Rollbacks and new deploys can overwrite each other; coordinate rollbacks like mutations.
16. **Pipeline times out without knowing whether mutation occurred.** Retries can duplicate side effects; use idempotency and actual-state reconciliation.
17. **Not observing lock owner/age.** Hung pipelines are hard to debug; expose owners, releases, stages, and lease expiries.
18. **Treating locks as a substitute for compatibility.** Serialization does not make schemas/protocols compatible; expand-contract and version skew policies are still needed.

## 17. Deployment Coordination Design Checklist

| Item | Verification Question | Evidence |
|---|---|---|
| Conflict map | Are resources and shared dependencies listed? | Scope inventory |
| Scope granularity | Are locks narrow enough yet cover conflicts? | Scope design |
| Canonical keys | Do all pipelines build the same key for the same resource? | Key specification |
| Coordination mode | Mutex, queue, lease, or optimistic concurrency? | Architecture decision |
| Owner identity | Are release/pipeline/run IDs unique? | Lock metadata |
| TTL/heartbeat | Do leases have TTL and renewal policies? | Coordinator config |
| Fencing | Are stale owners rejected downstream? | Fencing test |
| CAS | Do acquire/renew/release check owner/generation? | Concurrency test |
| Timeouts | Are acquisition timeouts and fail-closed configured? | Pipeline policy |
| Multi-lock | Is there canonical ordering or atomic acquisition? | Lock-order spec |
| GitOps writer | Is there one authoritative writer per resource? | GitOps ownership map |
| Database lock | Do migrations have dedicated locks? | Migration tool config |
| Queue policy | Are fairness, priority, and supersession defined? | Queue policy |
| Cancellation | Are already-occurred mutations handled? | Recovery runbook |
| Rollback | Are rollbacks also coordinated? | Rollback test |
| Observability | Are lock age, owner, queue, and renew metrics tracked? | Dashboards/alerts |
| Audit | Are acquire/release/reclaim events recorded? | Audit log |
| Emergency | Do bypasses have scopes, authority, and incident IDs? | Break-glass policy |
| Rehearsal | Have two concurrent same-scope pipelines and runner disconnect been tested? | Concurrency test report |

## 18. Self-Check Questions

**Question 1.** Why can two pipelines deploying two different services still conflict?

*Answer hint:* They may both alter shared databases, gateways, ConfigMaps, Secrets, queues, cluster policies, or shared dependencies.

**Question 2.** When should a service lock be used versus a dedicated database lock?

*Answer hint:* Service locks coordinate service changes. Database locks are needed when multiple services or migration runners alter a shared schema/database.

**Question 3.** Does a lease TTL alone prevent an old pipeline from continuing to write after expiration?

*Answer hint:* No. The old owner can resume. A fencing token/generation checked by the target resource or an equivalent mechanism is required.

**Question 4.** Why is canonical ordering needed when acquiring multiple locks?

*Answer hint:* So pipelines do not hold locks in reverse orders and wait on each other indefinitely, causing deadlocks.

**Question 5.** How do a GitOps merge queue and a release queue differ?

*Answer hint:* A merge queue serializes changes in the repository. A release queue serializes runtime effects across rollouts, health gates, and promotions.

**Question 6.** Should an exclusive lock be held for the entire rollback window?

*Answer hint:* Usually not if other changes can run safely. A reservation can be held or promotion stages coordinated separately; clearly define which operations still conflict.

**Question 7.** If a pipeline is canceled after partial apply, can the lock be released immediately?

*Answer hint:* Not by default. Actual state, side effects, and recovery must be assessed; yield the scope only when state is recorded and safe.

**Question 8.** Why must rollbacks also go through coordination?

*Answer hint:* Rollback is a mutation on the same scope and can overwrite a newer release. Owner, actual state, and rollback target must be verified prior to execution.

## Conclusion

Deployment coordination begins with accurately identifying potentially conflicting resources. Choose lock scopes by service, cluster, database, traffic route, or shared dependency; use mutexes/queues/leases when serialization is needed, optimistic concurrency for short updates, and single-writer for GitOps desired state.

A distributed lock requires owner identity, TTL, heartbeat, compare-and-set, and fencing to block stale owners. Across multiple scopes, use canonical ordering or atomic acquisition to prevent deadlocks. A GitOps merge queue does not guarantee sequential runtime rollouts; database migrations need dedicated locks; rollbacks and cancellations must also check actual state before yielding authority.

Hold locks across truly conflicting operations, release when owner/generation remain valid, and observe lock age, queues, renewals, takeovers, and audit trails. When the lock service cannot confirm ownership, halt production mutations per policy. Sound coordination lets multiple teams deploy concurrently across independent scopes while changes to shared resources proceed in controlled order.
